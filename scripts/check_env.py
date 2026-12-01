"""Smoke test: settings, the embedding model and local Qdrant all run on this machine."""

import logging
import tempfile
import time

from fastembed import TextEmbedding
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, PointStruct, VectorParams

from finrag.settings import get_settings

logger = logging.getLogger(__name__)

EMBED_MODEL = "BAAI/bge-small-en-v1.5"
EMBED_DIM = 384
COLLECTION = "smoke_test"
SAMPLE_TEXT = "What was the company's operating margin in fiscal 2022?"


def check_settings() -> None:
    """Load settings and report whether the LLM key is present, without revealing it."""
    settings = get_settings()
    key_set = settings.llm_api_key.get_secret_value() != ""
    logger.info("settings loaded: base_url=%s api_key_set=%s", settings.llm_base_url, key_set)


def check_embeddings() -> list[float]:
    """Embed one sentence on CPU and confirm the vector has the expected size."""
    start = time.perf_counter()
    model = TextEmbedding(model_name=EMBED_MODEL)
    vector: list[float] = next(iter(model.embed([SAMPLE_TEXT]))).tolist()
    elapsed = time.perf_counter() - start

    if len(vector) != EMBED_DIM:
        raise RuntimeError(f"expected {EMBED_DIM} dimensions, got {len(vector)}")
    logger.info("embedding ok: dim=%d time=%.2fs", len(vector), elapsed)
    return vector


def check_qdrant(vector: list[float]) -> None:
    """Store one vector in a throwaway local Qdrant and search for it."""
    start = time.perf_counter()
    with tempfile.TemporaryDirectory() as tmp_dir:
        client = QdrantClient(path=tmp_dir)
        try:
            client.create_collection(
                collection_name=COLLECTION,
                vectors_config=VectorParams(size=EMBED_DIM, distance=Distance.COSINE),
            )
            client.upsert(
                collection_name=COLLECTION,
                points=[PointStruct(id=1, vector=vector, payload={"text": SAMPLE_TEXT})],
            )
            result = client.query_points(collection_name=COLLECTION, query=vector, limit=1)
            score = result.points[0].score
        finally:
            client.close()
        elapsed = time.perf_counter() - start

        if score < 0.99:
            raise RuntimeError(f"expected a self-match score near 1.0, got {score:.4f}")
        logger.info("qdrant ok: self-match score=%.4f time=%.2fs", score, elapsed)


def main() -> None:
    """Run every check in order; any failure raises and stops the script."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    check_settings()
    vector = check_embeddings()
    check_qdrant(vector)
    logger.info("environment OK")


if __name__ == "__main__":
    main()
