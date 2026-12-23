"""Cross-encoder reranking of retrieved candidates."""

from collections.abc import Iterable, Sequence
from typing import Protocol

from fastembed.rerank.cross_encoder import TextCrossEncoder

from finrag.indexing.build import embedding_text
from finrag.schemas import SearchHit

RERANK_BATCH = 16


class CrossEncoder(Protocol):
    """Anything that scores (query, document) pairs, like fastembed's TextCrossEncoder."""

    def rerank(
        self, query: str, documents: Iterable[str], batch_size: int = ...
    ) -> Iterable[float]: ...


def load_reranker(model_name: str) -> TextCrossEncoder:
    """Load the cross-encoder (downloaded once, then cached)."""
    return TextCrossEncoder(model_name=model_name)


def rerank(
    reranker: CrossEncoder, question: str, hits: Sequence[SearchHit], with_header: bool
) -> list[SearchHit]:
    """Re-score every hit against the question and return them best first.
    The new score is the cross-encoder's relevance score."""
    if not hits:
        return []
    texts = [embedding_text(hit.chunk, with_header) for hit in hits]
    scores = list(reranker.rerank(question, texts, batch_size=RERANK_BATCH))
    rescored = [
        SearchHit(chunk=hit.chunk, score=float(score))
        for hit, score in zip(hits, scores, strict=True)
    ]
    return sorted(rescored, key=lambda hit: (-hit.score, hit.chunk.chunk_id))
