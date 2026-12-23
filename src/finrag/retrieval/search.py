"""Single-vector searches over the chunk collection (dense or BM25), with optional filters."""

from collections.abc import Sequence

from qdrant_client import QdrantClient, models

from finrag.indexing.qdrant_store import DENSE, SPARSE
from finrag.schemas import Chunk, ChunkKind, SearchHit


def build_filter(
    doc_name: str | None = None, kind: ChunkKind | None = None
) -> models.Filter | None:
    """Restrict a search to one filing and/or one chunk kind; None means no restriction."""
    conditions: list[models.Condition] = []
    if doc_name is not None:
        conditions.append(
            models.FieldCondition(key="doc_name", match=models.MatchValue(value=doc_name))
        )
    if kind is not None:
        conditions.append(models.FieldCondition(key="kind", match=models.MatchValue(value=kind)))
    return models.Filter(must=conditions) if conditions else None


def to_hits(points: Sequence[models.ScoredPoint]) -> list[SearchHit]:
    """Qdrant points back into typed search hits."""
    return [
        SearchHit(chunk=Chunk.model_validate(point.payload), score=point.score) for point in points
    ]


def search_dense(
    client: QdrantClient,
    collection: str,
    vector: list[float],
    limit: int,
    query_filter: models.Filter | None = None,
) -> list[SearchHit]:
    """Top `limit` chunks by cosine similarity to the dense query vector."""
    response = client.query_points(
        collection_name=collection,
        query=vector,
        using=DENSE,
        query_filter=query_filter,
        limit=limit,
        with_payload=True,
    )
    return to_hits(response.points)


def search_bm25(
    client: QdrantClient,
    collection: str,
    vector: models.SparseVector,
    limit: int,
    query_filter: models.Filter | None = None,
) -> list[SearchHit]:
    """Top `limit` chunks by BM25 (term frequency from the index, IDF from Qdrant)."""
    response = client.query_points(
        collection_name=collection,
        query=vector,
        using=SPARSE,
        query_filter=query_filter,
        limit=limit,
        with_payload=True,
    )
    return to_hits(response.points)
