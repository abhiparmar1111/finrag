"""Everything the API needs at run time, built once at startup (the composition root).

Routes receive a `Services` object and never build clients themselves, so tests can hand the
app fakes for the retriever and the model and run without Qdrant or a network.
"""

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Protocol

from finrag.api.limits import DemoLimits
from finrag.evaluation.download import DOCUMENTS_FILE
from finrag.evaluation.financebench import load_documents
from finrag.generation.answer import build_chat_model
from finrag.generation.llm import StreamingChatModel
from finrag.generation.rate_limit import RateLimiter
from finrag.indexing.qdrant_store import check_ready, open_client
from finrag.retrieval.pipeline import SETUPS, RetrievalConfig, RetrievalResult, build_retriever
from finrag.settings import Settings


class Searcher(Protocol):
    """The one retriever method the API uses."""

    def search(
        self, question: str, config: RetrievalConfig, doc_name: str | None = None
    ) -> RetrievalResult: ...


@dataclass
class Services:
    """Long-lived objects shared by all requests."""

    retriever: Searcher
    model: StreamingChatModel
    config: RetrievalConfig  # the evaluated answer setup (ADR 0008: dense_rerank)
    k: int  # context chunks per answer
    documents: dict[str, str]  # doc_name -> company
    collection: str
    count_points: Callable[[], int]  # raises if the collection cannot be searched
    close: Callable[[], None] = field(default=lambda: None)
    limits: DemoLimits | None = None  # set only for the public demo


def load_services(settings: Settings) -> Services:
    """Open Qdrant, load the embedders, reranker and LLM client, and read the filing list."""
    client = open_client(settings.data_dir / "qdrant", settings.qdrant_url)
    try:
        retriever = build_retriever(settings, client)
        model = build_chat_model(settings, RateLimiter(settings.llm_rpm, settings.llm_tpm))
        documents = load_documents(settings.data_dir / "raw" / "financebench" / DOCUMENTS_FILE)
    except Exception:
        client.close()
        raise
    return Services(
        retriever=retriever,
        model=model,
        config=SETUPS[settings.answer_setup],
        k=settings.answer_context_chunks,
        documents={doc.doc_name: doc.company for doc in documents},
        collection=settings.collection,
        count_points=lambda: check_ready(client, settings.collection),
        close=client.close,
        limits=demo_limits(settings),
    )


def demo_limits(settings: Settings) -> DemoLimits | None:
    """The public demo's limits, or None when both are 0 (the default everywhere else)."""
    if not (settings.demo_requests_per_minute or settings.demo_answers_per_day):
        return None
    return DemoLimits(
        per_client_per_minute=settings.demo_requests_per_minute,
        answers_per_day=settings.demo_answers_per_day,
    )
