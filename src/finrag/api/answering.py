"""From internal results to API bodies, provider errors to HTTP errors, and the SSE stream.

Kept apart from the routes so each piece can be tested without a server.
"""

import json
import logging
import time
from collections.abc import Iterator

import openai

from finrag.api.schemas import (
    AnswerResponse,
    Citation,
    Figure,
    SearchResponse,
    Source,
    StreamError,
)
from finrag.api.services import Services
from finrag.generation.answer import Answer, finish, prepare
from finrag.generation.llm import StreamingChatModel
from finrag.generation.prompt import PROMPT_VERSION, display_page
from finrag.generation.support import check_support
from finrag.schemas import SearchHit

logger = logging.getLogger(__name__)

SOURCE_TEXT_CHARS = 600


def readable(text: str, kind: str) -> str:
    """Page text with PDF layout spaces collapsed; table Markdown keeps its line breaks."""
    return text if kind == "table" else " ".join(text.split())


def split_timings(
    retrieval_ms: float, llm_elapsed_ms: float, wait_s: float, started: float
) -> dict[str, float]:
    """Retrieval, rate-limit wait and generation as separate parts, plus the total."""
    wait_ms = wait_s * 1000
    return {
        "retrieval": retrieval_ms,
        "rate_limit_wait": wait_ms,
        "llm": max(llm_elapsed_ms - wait_ms, 0.0),
        "total": (time.perf_counter() - started) * 1000,
    }


def to_sources(hits: list[SearchHit]) -> list[Source]:
    """Hits as numbered sources with 1-based pages; numbers match the prompt's [n] blocks."""
    return [
        Source(
            number=i,
            doc_name=hit.chunk.doc_name,
            page=display_page(hit.chunk.page),
            kind=hit.chunk.kind,
            score=round(hit.score, 4),
            text=readable(hit.chunk.text, hit.chunk.kind)[:SOURCE_TEXT_CHARS],
        )
        for i, hit in enumerate(hits, start=1)
    ]


def to_response(answer: Answer, doc_name: str, model: str, cached: bool) -> AnswerResponse:
    support = check_support(
        answer.text,
        {i: hit.chunk.text for i, hit in enumerate(answer.context, start=1)},
        cited={c.number for c in answer.citations},
    )
    return AnswerResponse(
        question=answer.question,
        doc_name=doc_name,
        answer=answer.text,
        citations=[
            Citation(number=c.number, doc_name=c.doc_name, page=display_page(c.page))
            for c in answer.citations
        ],
        invalid_citations=answer.invalid_citations,
        figures=[
            Figure(text=f.text, status=f.status, sources=list(f.sources)) for f in support.figures
        ],
        support=None if support.cited_share is None else round(support.cited_share, 3),
        refused=answer.refused,
        sources=to_sources(answer.context),
        model=model,
        prompt_version=PROMPT_VERSION,
        cached=cached,
        timings_ms={name: round(ms, 1) for name, ms in answer.timings_ms.items()},
    )


class UnknownFilingError(LookupError):
    """The doc_name is not one of the filings in the index."""


def check_filing(svc: Services, doc_name: str | None) -> None:
    """Fail before any retrieval or model call is spent on a filing we do not have."""
    if doc_name is not None and doc_name not in svc.documents:
        raise UnknownFilingError(f"unknown doc_name {doc_name!r}; list the filings first")


def search(svc: Services, question: str, doc_name: str | None, limit: int) -> SearchResponse:
    """Retrieval only: the ranked chunks an answer would be built from."""
    check_filing(svc, doc_name)
    result = svc.retriever.search(question, svc.config, doc_name=doc_name)
    return SearchResponse(
        hits=to_sources(result.hits[:limit]),
        timings_ms={name: round(ms, 1) for name, ms in result.timings_ms.items()},
    )


def answer(svc: Services, question: str, doc_name: str, k: int | None) -> AnswerResponse:
    """Retrieve, ask the model once, check the citations. Provider errors propagate
    (openai.OpenAIError); each caller maps them to its own protocol."""
    check_filing(svc, doc_name)
    started = time.perf_counter()
    result = svc.retriever.search(question, svc.config, doc_name=doc_name)
    context, messages = prepare(question, result.hits, k or svc.k)
    llm_start = time.perf_counter()
    raw = svc.model.complete(messages)
    timings = split_timings(
        result.timings_ms["total"],
        (time.perf_counter() - llm_start) * 1000,
        float(getattr(svc.model, "last_wait_s", 0.0)),
        started,
    )
    checked = finish(question, raw, context, timings)
    return to_response(
        checked, doc_name, svc.model.name, bool(getattr(svc.model, "last_hit", False))
    )


def provider_error(exc: Exception) -> StreamError:
    """What went wrong with the LLM provider, in terms a client can act on."""
    if isinstance(exc, openai.RateLimitError):
        retry = exc.response.headers.get("retry-after")
        return StreamError(
            code="rate_limited",
            message="The language model's rate limit was reached; try again later.",
            retry_after_s=float(retry) if retry and retry.replace(".", "", 1).isdigit() else None,
        )
    if isinstance(exc, openai.APIConnectionError | openai.InternalServerError):
        return StreamError(
            code="provider_unavailable", message="The language model provider is unavailable."
        )
    return StreamError(code="internal", message="Unexpected error while generating the answer.")


def sse(event: str, payload: object) -> str:
    """One Server-Sent Event: an event name and a single line of JSON."""
    return f"event: {event}\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n"


def stream_answer(
    question: str,
    doc_name: str,
    context: list[SearchHit],
    messages: list[openai.types.chat.ChatCompletionMessageParam],
    model: StreamingChatModel,
    retrieval_ms: float,
    started: float,
) -> Iterator[str]:
    """`sources`, then `token` pieces, then `done` with the checked answer; `error` on failure.

    Citations are only checked in `done`: an [n] can be validated once the whole text exists.
    """
    yield sse("sources", {"sources": [s.model_dump() for s in to_sources(context)]})
    llm_start = time.perf_counter()
    first_token_ms: float | None = None
    parts: list[str] = []
    try:
        for piece in model.stream(messages):
            if first_token_ms is None:
                first_token_ms = (time.perf_counter() - started) * 1000
            parts.append(piece)
            yield sse("token", {"text": piece})
    except Exception as exc:
        error = provider_error(exc)
        logger.warning("stream failed (%s): %s", error.code, exc)
        yield sse("error", error.model_dump())
        return
    llm_ms = (time.perf_counter() - llm_start) * 1000
    wait_s = float(getattr(model, "last_wait_s", 0.0))
    timings = split_timings(retrieval_ms, llm_ms, wait_s, started)
    # what the user experienced, and the same without our own rate-limit queue
    timings["first_token"] = first_token_ms or timings["total"]
    timings["first_token_excl_wait"] = timings["first_token"] - wait_s * 1000
    answer = finish(question, "".join(parts), context, timings)
    cached = bool(getattr(model, "last_hit", False))
    response = to_response(answer, doc_name, model.name, cached)
    logger.info(
        "answer doc=%s chars=%d cached=%s refused=%s support=%s wait=%.0fms first_token=%.0fms "
        "total=%.0fms",
        doc_name,
        len(question),
        cached,
        answer.refused,
        response.support,
        timings["rate_limit_wait"],
        timings["first_token"],
        timings["total"],
    )
    yield sse("done", response.model_dump())
