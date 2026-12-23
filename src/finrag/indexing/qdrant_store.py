"""Qdrant collection: a dense and a BM25 vector per chunk, with the chunk as payload."""

import logging
from pathlib import Path

from qdrant_client import QdrantClient, models
from qdrant_client.http.exceptions import ResponseHandlingException

from finrag.schemas import Chunk

logger = logging.getLogger(__name__)

DENSE = "dense"
SPARSE = "bm25"
DENSE_DIM = 384
KEYWORD_FIELDS = ("doc_name", "company", "kind")


def open_client(path: Path, url: str | None = None) -> QdrantClient:
    """A Qdrant server when `url` is set, otherwise local mode stored in `path`."""
    if url:
        logger.info("Qdrant: server at %s", url)
        return QdrantClient(url=url)
    logger.info("Qdrant: local mode in %s", path)
    path.mkdir(parents=True, exist_ok=True)
    return QdrantClient(path=str(path))


def ensure_collection(client: QdrantClient, name: str, dense_dim: int = DENSE_DIM) -> None:
    """Create the collection with named dense + BM25 (IDF) vectors if it doesn't exist."""
    if client.collection_exists(name):
        return
    client.create_collection(
        collection_name=name,
        vectors_config={
            DENSE: models.VectorParams(size=dense_dim, distance=models.Distance.COSINE)
        },
        sparse_vectors_config={SPARSE: models.SparseVectorParams(modifier=models.Modifier.IDF)},
    )
    for field in KEYWORD_FIELDS:
        client.create_payload_index(
            name, field_name=field, field_schema=models.PayloadSchemaType.KEYWORD
        )


def upsert_chunks(
    client: QdrantClient,
    name: str,
    chunks: list[Chunk],
    vectors: list[tuple[list[float], models.SparseVector]],
) -> None:
    """Insert or overwrite chunks by their stable IDs; the payload is the full chunk."""
    points = [
        models.PointStruct(
            id=chunk.chunk_id,
            vector={DENSE: dense, SPARSE: sparse},
            payload=chunk.model_dump(),
        )
        for chunk, (dense, sparse) in zip(chunks, vectors, strict=True)
    ]
    client.upsert(collection_name=name, points=points, wait=True)


def existing_ids(client: QdrantClient, name: str) -> set[str]:
    """IDs already stored, read page by page without payloads or vectors."""
    ids: set[str] = set()
    offset = None
    while True:
        points, offset = client.scroll(
            collection_name=name, limit=1000, offset=offset, with_payload=False, with_vectors=False
        )
        ids.update(str(point.id) for point in points)
        if offset is None:
            return ids


def check_ready(client: QdrantClient, collection: str) -> int:
    """Number of points in `collection`; fail fast with a clear message if it can't be searched."""
    try:
        exists = client.collection_exists(collection)
    except ResponseHandlingException as exc:
        raise RuntimeError(
            "cannot reach Qdrant; is Docker running? Try: docker compose up -d qdrant"
        ) from exc
    if not exists:
        raise RuntimeError(
            f"collection {collection!r} not found; build the index or run scripts/copy_to_server.py"
        )
    return client.count(collection_name=collection, exact=True).count
