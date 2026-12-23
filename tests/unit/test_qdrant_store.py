"""Unit tests for finrag.indexing.qdrant_store using an in-memory Qdrant and fake vectors."""

import pytest
from qdrant_client import QdrantClient, models
from qdrant_client.http.exceptions import ResponseHandlingException

from finrag.indexing.qdrant_store import check_ready, ensure_collection, existing_ids, upsert_chunks
from finrag.ingest.chunking import make_chunk_id
from finrag.schemas import Chunk

NAME = "test_chunks"


def make_chunk(page: int) -> Chunk:
    return Chunk(
        chunk_id=make_chunk_id("ACME", "text", page, 0),
        doc_name="ACME",
        company="Acme",
        page=page,
        kind="text",
        text=f"page {page} text",
        n_tokens=12,
    )


def fake_vectors(n: int) -> list[tuple[list[float], models.SparseVector]]:
    return [
        ([1.0, 0.0, 0.0, float(i)], models.SparseVector(indices=[i], values=[1.0]))
        for i in range(n)
    ]


def test_upsert_is_idempotent_and_ids_are_listed() -> None:
    client = QdrantClient(":memory:")
    ensure_collection(client, NAME, dense_dim=4)
    ensure_collection(client, NAME, dense_dim=4)
    chunks = [make_chunk(0), make_chunk(1)]

    upsert_chunks(client, NAME, chunks, fake_vectors(2))
    upsert_chunks(client, NAME, chunks, fake_vectors(2))

    assert client.count(NAME, exact=True).count == 2
    assert existing_ids(client, NAME) == {c.chunk_id for c in chunks}


def test_payload_round_trips_to_chunk() -> None:
    client = QdrantClient(":memory:")
    ensure_collection(client, NAME, dense_dim=4)
    chunk = make_chunk(7)
    upsert_chunks(client, NAME, [chunk], fake_vectors(1))

    stored = client.retrieve(NAME, ids=[chunk.chunk_id], with_payload=True)[0]

    assert Chunk.model_validate(stored.payload) == chunk


def test_check_ready_returns_point_count() -> None:
    client = QdrantClient(":memory:")
    ensure_collection(client, "c")
    assert check_ready(client, "c") == 0


def test_check_ready_missing_collection() -> None:
    with pytest.raises(RuntimeError, match="not found"):
        check_ready(QdrantClient(":memory:"), "missing")


class Unreachable:
    def collection_exists(self, name: str) -> bool:
        raise ResponseHandlingException(ConnectionError("refused"))


def test_check_ready_unreachable_server() -> None:
    with pytest.raises(RuntimeError, match="cannot reach Qdrant"):
        check_ready(Unreachable(), "c")  # type: ignore[arg-type]
