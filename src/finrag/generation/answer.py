"""Answer a question from retrieved context, with citations checked against that context."""

import re
import time
from dataclasses import dataclass, replace

from openai.types.chat import ChatCompletionMessageParam

from finrag.generation.cache import CachedModel, DiskCache
from finrag.generation.llm import ChatModel, OpenAICompatible
from finrag.generation.prompt import NOT_FOUND, build_messages, context_blocks
from finrag.generation.rate_limit import RateLimiter, ThrottledModel
from finrag.retrieval.pipeline import RetrievalConfig, Retriever
from finrag.schemas import SearchHit
from finrag.settings import Settings

_CITATION_RE = re.compile(r"\[(\d+(?:\s*,\s*\d+)*)\]")

_LENTICULAR_RE = re.compile(r"【(\d+)(?:†[^】]*)?】")


@dataclass(frozen=True)
class Citation:
    """One [n] in an answer, resolved to the page it points at."""

    number: int
    doc_name: str
    page: int


@dataclass(frozen=True)
class Answer:
    """The model's reply, its checked citations, and the context it was given."""

    question: str
    text: str
    citations: list[Citation]
    invalid_citations: list[int]
    refused: bool
    context: list[SearchHit]
    timings_ms: dict[str, float]
    reformatted_citations: int = 0


def normalize_citations(text: str) -> str:
    """Rewrite 【3†L1-L4】-style references, which some models emit, as [3]."""
    return _LENTICULAR_RE.sub(lambda m: f"[{m.group(1)}]", text)


def parse_citations(text: str, context: list[SearchHit]) -> tuple[list[Citation], list[int]]:
    """Unique [n] references in first-seen order; numbers with no block are returned as invalid."""
    numbers: list[int] = []
    for group in _CITATION_RE.findall(text):
        numbers.extend(int(n) for n in group.split(","))
    unique = list(dict.fromkeys(numbers))
    citations = [
        Citation(n, context[n - 1].chunk.doc_name, context[n - 1].chunk.page)
        for n in unique
        if 1 <= n <= len(context)
    ]
    invalid = [n for n in unique if not 1 <= n <= len(context)]
    return citations, invalid


def is_refusal(text: str) -> bool:
    """True if the model used the exact not-found reply the prompt asks for."""
    return text.strip().startswith(NOT_FOUND.rstrip("."))


def prepare(
    question: str, hits: list[SearchHit], k: int
) -> tuple[list[SearchHit], list[ChatCompletionMessageParam]]:
    """The top k hits as numbered context, and the messages that ask the model about them."""
    context = hits[:k]
    return context, build_messages(question, context_blocks(context, k))


def finish(
    question: str, raw: str, context: list[SearchHit], timings_ms: dict[str, float]
) -> Answer:
    """Turn the model's raw reply into an Answer: normalise and check citations, detect refusal.

    Shared by the batch path (`generate`) and the API's streaming path, so both apply exactly
    the same rules.
    """
    text = normalize_citations(raw)
    citations, invalid = parse_citations(text, context)
    return Answer(
        question=question,
        text=text,
        citations=citations,
        invalid_citations=invalid,
        refused=is_refusal(text),
        context=context,
        timings_ms=timings_ms,
        reformatted_citations=len(_LENTICULAR_RE.findall(raw)),
    )


def generate(question: str, hits: list[SearchHit], model: ChatModel, k: int) -> Answer:
    """Ask the model with the top k hits as context and check its citations."""
    context, messages = prepare(question, hits, k)
    start = time.perf_counter()
    raw = model.complete(messages)
    llm_ms = (time.perf_counter() - start) * 1000
    return finish(question, raw, context, {"llm": llm_ms})


def answer_question(
    question: str,
    retriever: Retriever,
    model: ChatModel,
    config: RetrievalConfig,
    k: int,
    doc_name: str | None = None,
) -> Answer:
    """Retrieve, then generate; doc_name restricts retrieval to one filing."""
    result = retriever.search(question, config, doc_name=doc_name)
    answer = generate(question, result.hits, model, k)
    return replace(
        answer, timings_ms={"retrieval": result.timings_ms["total"], **answer.timings_ms}
    )


def build_chat_model(settings: Settings, limiter: RateLimiter | None = None) -> CachedModel:
    """The configured provider and model, optionally rate-limited, wrapped in the disk cache.

    The limiter sits inside the cache, so only calls that miss the cache wait for it.
    """
    model: ChatModel = OpenAICompatible(
        base_url=str(settings.llm_base_url),
        api_key=settings.llm_api_key,
        model=settings.llm_model,
        timeout_s=settings.llm_timeout_s,
        max_retries=settings.llm_max_retries,
    )
    if limiter is not None:
        model = ThrottledModel(model, limiter)
    return CachedModel(model, DiskCache(settings.data_dir / "cache" / "llm"))
