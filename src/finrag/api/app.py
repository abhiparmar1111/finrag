"""FastAPI application factory.

    uv run uvicorn finrag.api.app:create_app --factory --port 8000

A factory instead of a module-level `app` means importing this module builds nothing: no
Qdrant connection or model download happens until the server actually starts.
"""

import logging
import time
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

import openai
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from finrag.api import answering
from finrag.api.answering import provider_error, stream_answer
from finrag.api.limits import Refusal
from finrag.api.schemas import (
    AnswerRequest,
    AnswerResponse,
    DocumentInfo,
    Documents,
    Health,
    Readiness,
    SearchRequest,
    SearchResponse,
    StreamError,
)
from finrag.api.services import Services, load_services
from finrag.generation.answer import prepare
from finrag.ingest.enrich import filing_label
from finrag.settings import get_settings

logger = logging.getLogger(__name__)

API_VERSION = "1"
STATIC_DIR = Path(__file__).parent / "static"

# The page loads only its own files and talks only to this server. frame-ancestors lets a
# Hugging Face Space show it in its iframe, and nothing else.
PAGE_HEADERS = {
    "Content-Security-Policy": (
        "default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; "
        "img-src 'self' data:; base-uri 'none'; form-action 'self'; "
        "frame-ancestors 'self' https://huggingface.co https://*.hf.space"
    ),
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
}


def _default_load() -> Services:
    return load_services(get_settings())


def services(request: Request) -> Services:
    """The Services built at startup."""
    built: Services = request.app.state.services
    return built


def known_doc(svc: Services, doc_name: str | None) -> None:
    """404 for a filing we do not have, before any retrieval or model call is spent on it."""
    try:
        answering.check_filing(svc, doc_name)
    except answering.UnknownFilingError:
        raise HTTPException(404, f"unknown doc_name {doc_name!r}; see /v1/documents") from None


def client_of(request: Request) -> str:
    """The caller's address; behind Cloud Run this needs uvicorn's --proxy-headers."""
    return request.client.host if request.client else "unknown"


def admit(svc: Services, request: Request, is_answer: bool) -> None:
    """429 when the public demo's limits refuse the request; nothing happens when they are off."""
    if svc.limits is None:
        return
    refusal: Refusal | None = svc.limits.check(client_of(request), is_answer)
    if refusal is not None:
        error = StreamError(
            code="demo_limit", message=refusal.message, retry_after_s=refusal.retry_after_s
        )
        raise HTTPException(
            429, error.model_dump(), headers={"Retry-After": str(round(error.retry_after_s or 1))}
        )


def http_error(error: StreamError) -> HTTPException:
    """429 with Retry-After for provider limits, 503 when it is down, 500 otherwise."""
    status = {"rate_limited": 429, "provider_unavailable": 503}.get(error.code, 500)
    headers = {"Retry-After": str(round(error.retry_after_s))} if error.retry_after_s else None
    return HTTPException(status, error.model_dump(), headers=headers)


def rounded(timings: dict[str, float]) -> dict[str, float]:
    return {name: round(ms, 1) for name, ms in timings.items()}


ERRORS: dict[int | str, dict[str, object]] = {
    404: {"description": "Unknown doc_name"},
    429: {"description": "Demo limit or LLM provider rate limit; see Retry-After"},
    503: {"description": "LLM provider unavailable"},
}


def create_app(load: Callable[[], Services] = _default_load) -> FastAPI:
    """Build the app; `load` creates the Services at startup (tests pass fakes)."""

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.services = load()
        logger.info("services ready: collection %r", app.state.services.collection)
        try:
            yield
        finally:
            app.state.services.close()

    app = FastAPI(
        title="FinRAG",
        version=API_VERSION,
        summary="Cited answers from SEC filings",
        lifespan=lifespan,
    )

    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
    index_html = (STATIC_DIR / "index.html").read_text(encoding="utf-8")

    @app.get("/", include_in_schema=False)
    def index() -> HTMLResponse:
        """The web page: pick a filing, ask, and watch the cited answer stream in."""
        return HTMLResponse(index_html, headers=PAGE_HEADERS)

    @app.get("/health", response_model=Health, tags=["ops"])
    def health() -> Health:
        """Liveness: the process is up. Touches no dependency, so it fails only if we are down."""
        return Health()

    @app.get("/ready", response_model=Readiness, tags=["ops"])
    def ready(request: Request) -> JSONResponse:
        """Readiness: the collection can be searched. 503 tells a load balancer to wait."""
        svc = services(request)
        try:
            points = svc.count_points()
        except Exception as exc:  # any failure means not ready; the reason goes to the body
            body = Readiness(
                status="not_ready", collection=svc.collection, points=None, detail=str(exc)
            )
            return JSONResponse(body.model_dump(), status_code=503)
        status: Literal["ready", "not_ready"] = "ready" if points > 0 else "not_ready"
        body = Readiness(
            status=status,
            collection=svc.collection,
            points=points,
            detail=None if points > 0 else "collection is empty",
        )
        return JSONResponse(body.model_dump(), status_code=200 if points > 0 else 503)

    @app.get("/v1/documents", response_model=Documents, tags=["documents"])
    def documents(request: Request) -> Documents:
        """The filings that can be asked about, sorted by name."""
        svc = services(request)
        return Documents(
            documents=[
                DocumentInfo(doc_name=name, company=company, filing=filing_label(name))
                for name, company in sorted(svc.documents.items())
            ]
        )

    @app.post("/v1/search", response_model=SearchResponse, responses=ERRORS, tags=["answers"])
    def search(body: SearchRequest, request: Request) -> SearchResponse:
        """Retrieval only: the ranked chunks the answer would be built from."""
        svc = services(request)
        known_doc(svc, body.doc_name)
        admit(svc, request, is_answer=False)
        return answering.search(svc, body.question, body.doc_name, body.limit)

    @app.post("/v1/answer", response_model=AnswerResponse, responses=ERRORS, tags=["answers"])
    def answer(body: AnswerRequest, request: Request) -> AnswerResponse:
        """A complete answer with checked, page-level citations."""
        svc = services(request)
        known_doc(svc, body.doc_name)
        admit(svc, request, is_answer=True)
        try:
            return answering.answer(svc, body.question, body.doc_name, body.k)
        except openai.OpenAIError as exc:
            raise http_error(provider_error(exc)) from exc

    @app.post(
        "/v1/answer/stream",
        responses={**ERRORS, 200: {"content": {"text/event-stream": {}}}},
        tags=["answers"],
    )
    def answer_stream(body: AnswerRequest, request: Request) -> StreamingResponse:
        """The same answer as Server-Sent Events: `sources`, `token`..., then `done` or `error`."""
        svc = services(request)
        known_doc(svc, body.doc_name)
        admit(svc, request, is_answer=True)
        started = time.perf_counter()
        result = svc.retriever.search(body.question, svc.config, doc_name=body.doc_name)
        context, messages = prepare(body.question, result.hits, body.k or svc.k)
        events = stream_answer(
            body.question,
            body.doc_name,
            context,
            messages,
            svc.model,
            result.timings_ms["total"],
            started,
        )
        return StreamingResponse(
            events,
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    return app
