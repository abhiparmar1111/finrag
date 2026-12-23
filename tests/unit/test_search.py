"""Unit tests for the search functions and filters, on an in-memory Qdrant."""

from qdrant_client import QdrantClient, models

from finrag.indexing.qdrant_store import ensure_collection, upsert_chunks
from finrag.ingest.chunking import make_chunk_id
from finrag.retrieval.search import build_filter, search_bm25, search_dense
from finrag.schemas import Chunk

NAME = "test_search"


def make_chunk(doc: str, kind: str, page: int) -> Chunk:
    return Chunk(
        chunk_id=make_chunk_id(doc, kind, page, 0),
        doc_name=doc,
        company=doc,
        page=page,
        kind=kind,
        text=f"{doc} {kind} {page}",
        n_tokens=12,
    )


def build_client() -> tuple[QdrantClient, list[Chunk]]:
    client = QdrantClient(":memory:")
    ensure_collection(client, NAME, dense_dim=4)
    chunks = [make_chunk("A", "text", 0), make_chunk("A", "table", 1), make_chunk("B", "text", 0)]
    vectors = [
        ([1.0, 0.0, 0.0, 0.0], models.SparseVector(indices=[1], values=[1.0])),
        ([0.0, 1.0, 0.0, 0.0], models.SparseVector(indices=[2], values=[1.0])),
        ([0.9, 0.1, 0.0, 0.0], models.SparseVector(indices=[1], values=[1.0])),
    ]
    upsert_chunks(client, NAME, chunks, vectors)
    return client, chunks


def test_dense_ranks_by_similarity() -> None:
    client, chunks = build_client()

    hits = search_dense(client, NAME, [1.0, 0.0, 0.0, 0.0], limit=3)

    assert [h.chunk for h in hits[:2]] == [chunks[0], chunks[2]]


def test_filters_restrict_by_doc_and_kind() -> None:
    client, chunks = build_client()

    only_b = search_dense(
        client, NAME, [1.0, 0.0, 0.0, 0.0], limit=3, query_filter=build_filter("B")
    )
    tables = search_dense(
        client, NAME, [1.0, 0.0, 0.0, 0.0], limit=3, query_filter=build_filter(kind="table")
    )

    assert [h.chunk for h in only_b] == [chunks[2]]
    assert [h.chunk for h in tables] == [chunks[1]]


def test_bm25_matches_shared_terms_only() -> None:
    client, chunks = build_client()

    hits = search_bm25(client, NAME, models.SparseVector(indices=[2], values=[1.0]), limit=3)

    assert [h.chunk for h in hits] == [chunks[1]]


def test_no_filter_when_nothing_given() -> None:
    assert build_filter() is None
