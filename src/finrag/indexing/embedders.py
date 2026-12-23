"""Dense (bge-small) and BM25 sparse embedders, with separate document and query paths."""

from collections.abc import Iterator
from dataclasses import dataclass

from fastembed import SparseTextEmbedding, TextEmbedding
from qdrant_client import models

BM25_MODEL = "Qdrant/bm25"


@dataclass(frozen=True)
class Embedders:
    """Both models, loaded once and shared by indexing and search."""

    dense: TextEmbedding
    sparse: SparseTextEmbedding


def load_embedders(dense_model: str) -> Embedders:
    """Load the dense model and the BM25 model (downloaded once, then cached)."""
    return Embedders(
        dense=TextEmbedding(model_name=dense_model),
        sparse=SparseTextEmbedding(model_name=BM25_MODEL),
    )


def embed_documents(
    embedders: Embedders, texts: list[str], batch_size: int
) -> Iterator[tuple[list[float], models.SparseVector]]:
    """(dense, sparse) document vectors for each text, in order, one pair at a time."""
    dense = embedders.dense.embed(texts, batch_size=batch_size)
    sparse = embedders.sparse.embed(texts, batch_size=batch_size)
    for dense_vector, sparse_vector in zip(dense, sparse, strict=True):
        yield (
            dense_vector.tolist(),
            models.SparseVector(
                indices=sparse_vector.indices.tolist(), values=sparse_vector.values.tolist()
            ),
        )


def dense_query(embedders: Embedders, query: str) -> list[float]:
    """Dense query vector."""
    return next(iter(embedders.dense.query_embed(query))).tolist()


def sparse_query(embedders: Embedders, query: str) -> models.SparseVector:
    """BM25 query vector: each query term weighs 1; IDF is applied by Qdrant."""
    vector = next(iter(embedders.sparse.query_embed(query)))
    return models.SparseVector(indices=vector.indices.tolist(), values=vector.values.tolist())


def embed_query(embedders: Embedders, query: str) -> tuple[list[float], models.SparseVector]:
    """(dense, sparse) query vectors."""
    return dense_query(embedders, query), sparse_query(embedders, query)
