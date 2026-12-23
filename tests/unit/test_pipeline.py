"""Unit tests for the retrieval pipeline, with fake embedders and a fake reranker."""

from collections.abc import Iterable

import pytest
from qdrant_client import QdrantClient, models
from tests.unit.conftest import SMALL_INDEX

from finrag.retrieval.pipeline import SETUPS, RetrievalConfig, Retriever
from finrag.schemas import Chunk


class PreferDocB:
    """Fake cross-encoder: documents from filing B score 1, others 0."""

    def rerank(self, query: str, documents: Iterable[str], batch_size: int = 16) -> Iterable[float]:
        return [1.0 if doc.startswith("B ") else 0.0 for doc in documents]


def make_retriever(client: QdrantClient, reranker: PreferDocB | None = None) -> Retriever:
    return Retriever(
        client=client,
        collection=SMALL_INDEX,
        embed_dense=lambda question: [1.0, 0.0, 0.0, 0.0],
        embed_sparse=lambda question: models.SparseVector(indices=[2], values=[1.0]),
        reranker=reranker,
        with_header=False,
    )


def test_config_needs_at_least_one_retriever() -> None:
    with pytest.raises(ValueError):
        RetrievalConfig("none", bm25=False, dense=False)


def test_bm25_only_returns_chunks_sharing_terms(
    small_index: tuple[QdrantClient, list[Chunk]],
) -> None:
    client, chunks = small_index

    result = make_retriever(client).search("q", SETUPS["bm25"])

    assert [h.chunk for h in result.hits] == [chunks[1]]
    assert "dense" not in result.timings_ms


def test_hybrid_ranks_chunk_found_by_both_first(
    small_index: tuple[QdrantClient, list[Chunk]],
) -> None:
    client, chunks = small_index

    result = make_retriever(client).search("q", SETUPS["hybrid"])

    assert result.hits[0].chunk == chunks[1]
    assert {h.chunk.chunk_id for h in result.hits} == {c.chunk_id for c in chunks}


def test_rerank_reorders_but_keeps_candidates(
    small_index: tuple[QdrantClient, list[Chunk]],
) -> None:
    client, chunks = small_index

    result = make_retriever(client, PreferDocB()).search("q", SETUPS["hybrid_rerank"])

    assert result.hits[0].chunk.doc_name == "B"
    assert result.candidates[0].chunk == chunks[1]
    assert {"bm25", "dense", "fuse", "rerank", "total"} <= result.timings_ms.keys()


def test_doc_filter_restricts_results(small_index: tuple[QdrantClient, list[Chunk]]) -> None:
    client, _ = small_index

    result = make_retriever(client).search("q", SETUPS["dense"], doc_name="B")

    assert {h.chunk.doc_name for h in result.hits} == {"B"}


def test_rerank_without_model_raises(small_index: tuple[QdrantClient, list[Chunk]]) -> None:
    client, _ = small_index

    with pytest.raises(ValueError):
        make_retriever(client).search("q", SETUPS["hybrid_rerank"])
