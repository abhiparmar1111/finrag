"""Shared fixtures for unit tests."""

import pytest
from qdrant_client import QdrantClient, models

from finrag.indexing.qdrant_store import ensure_collection, upsert_chunks
from finrag.ingest.chunking import make_chunk_id
from finrag.schemas import Chunk

SMALL_INDEX = "test_small_index"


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


@pytest.fixture
def small_index() -> tuple[QdrantClient, list[Chunk]]:
    """In-memory Qdrant with 3 chunks and hand-made 4-d dense + 1-term sparse vectors."""
    client = QdrantClient(":memory:")
    ensure_collection(client, SMALL_INDEX, dense_dim=4)
    chunks = [make_chunk("A", "text", 0), make_chunk("A", "table", 1), make_chunk("B", "text", 0)]
    vectors = [
        ([1.0, 0.0, 0.0, 0.0], models.SparseVector(indices=[1], values=[1.0])),
        ([0.0, 1.0, 0.0, 0.0], models.SparseVector(indices=[2], values=[1.0])),
        ([0.9, 0.1, 0.0, 0.0], models.SparseVector(indices=[1], values=[1.0])),
    ]
    upsert_chunks(client, SMALL_INDEX, chunks, vectors)
    return client, chunks
