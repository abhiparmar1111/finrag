"""FastAPI application factory.

    uv run uvicorn finrag.api.app:create_app --factory --port 8000

A factory instead of a module-level `app` means importing this module builds nothing: no
Qdrant connection or model download happens until the server actually starts.
"""

import logging
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from finrag.api.schemas import DocumentInfo, Documents, Health, Readiness
from finrag.api.services import Services, load_services
from finrag.ingest.enrich import filing_label
from finrag.settings import get_settings

logger = logging.getLogger(__name__)

API_VERSION = "1"


def _default_load() -> Services:
    return load_services(get_settings())


def services(request: Request) -> Services:
    """The Services built at startup."""
    built: Services = request.app.state.services
    return built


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

    return app
