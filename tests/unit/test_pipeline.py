"""Unit tests for the retrieval pipeline, with fake embedders and a fake reranker."""

from collections.abc import Callable, Iterable

import pytest
from qdrant_client import QdrantClient, models
from tests.unit.conftest import SMALL_INDEX

from finrag.retrieval.pipeline import SETUPS, RetrievalConfig, Retriever, add_new
from finrag.schemas import Chunk, SearchHit


class PreferDocB:
    """Fake cross-encoder: documents from filing B score 1, others 0."""

    def rerank(self, query: str, documents: Iterable[str], batch_size: int = 16) -> Iterable[float]:
        return [1.0 if doc.startswith("B ") else 0.0 for doc in documents]


def make_retriever(
    client: QdrantClient,
    reranker: PreferDocB | None = None,
    router: Callable[[str], bool] = lambda question: False,
) -> Retriever:
    return Retriever(
        client=client,
        collection=SMALL_INDEX,
        embed_dense=lambda question: [1.0, 0.0, 0.0, 0.0],
        embed_sparse=lambda question: models.SparseVector(indices=[2], values=[1.0]),
        reranker=reranker,
        with_header=False,
        router=router,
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


def hit(chunk_id: str) -> SearchHit:
    chunk = Chunk(
        chunk_id=chunk_id, doc_name="A", company="C", page=0, kind="table", text="t", n_tokens=12
    )
    return SearchHit(chunk=chunk, score=1.0)


def test_add_new_keeps_pool_order_and_skips_duplicates() -> None:
    merged = add_new([hit("a"), hit("b")], [hit("b"), hit("c"), hit("c")])

    assert [h.chunk.chunk_id for h in merged] == ["a", "b", "c"]


@pytest.mark.parametrize(
    ("setup", "router_says", "expected"),
    [
        ("dense_rerank", True, False),  # route off: the router is never asked
        ("dense_rerank_table", False, False),  # router says text
        ("dense_rerank_table", True, True),  # router says numeric
        ("dense_rerank_table_all", False, True),  # always: the router is ignored
    ],
)
def test_table_route_decision(
    small_index: tuple[QdrantClient, list[Chunk]], setup: str, router_says: bool, expected: bool
) -> None:
    client, _ = small_index
    retriever = make_retriever(client, PreferDocB(), router=lambda question: router_says)

    result = retriever.search("q", SETUPS[setup])

    assert result.routed is expected
    assert ("table" in result.timings_ms) is expected


def test_table_route_requires_reranking() -> None:
    with pytest.raises(ValueError):
        RetrievalConfig(
            "invalid",
            bm25=False,
            dense=True,
            table_route="router",
        )


def test_table_candidates_must_be_positive() -> None:
    with pytest.raises(ValueError):
        RetrievalConfig(
            "invalid",
            bm25=False,
            dense=True,
            rerank=True,
            table_candidates=0,
        )
