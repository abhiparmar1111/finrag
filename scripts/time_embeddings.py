"""Measure dense and BM25 embedding throughput on a sample of chunks."""

import logging
import random
import time

from fastembed import SparseTextEmbedding, TextEmbedding

from finrag.jsonl import read_jsonl
from finrag.schemas import Chunk
from finrag.settings import get_settings

logger = logging.getLogger(__name__)

SAMPLE_SIZE = 1000
SEED = 42


def sample_texts(chunks: list[Chunk], n: int, seed: int) -> list[str]:
    """A reproducible random sample of chunk texts."""
    rng = random.Random(seed)
    return [chunk.text for chunk in rng.sample(chunks, n)]


def chunks_per_second(
    model: TextEmbedding | SparseTextEmbedding,
    texts: list[str],
    batch_size: int,
    parallel: int | None,
) -> float:
    """Embed `texts` and return throughput. Model loading is excluded from the timing."""
    start = time.perf_counter()
    n = sum(1 for _ in model.embed(texts, batch_size=batch_size, parallel=parallel))
    return n / (time.perf_counter() - start)


def main() -> None:
    """Time dense embedding at two batch sizes, with and without multiprocessing, then BM25."""
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s"
    )
    settings = get_settings()
    chunks = read_jsonl(settings.data_dir / "processed" / "chunks.jsonl", Chunk)
    texts = sample_texts(chunks, SAMPLE_SIZE, SEED)
    total = len(chunks)

    dense = TextEmbedding(model_name=settings.embed_model)
    for batch_size in (32, 128):
        for parallel in (None, 0):
            rate = chunks_per_second(dense, texts, batch_size, parallel)
            logger.info(
                "dense batch=%d parallel=%s: %.0f chunks/s -> %.1f min for %d chunks",
                batch_size,
                parallel,
                rate,
                total / rate / 60,
                total,
            )

    sparse = SparseTextEmbedding(model_name="Qdrant/bm25")
    rate = chunks_per_second(sparse, texts, batch_size=128, parallel=None)
    logger.info("bm25: %.0f chunks/s -> %.1f min for %d chunks", rate, total / rate / 60, total)

    example = next(iter(sparse.embed(texts[:1])))
    logger.info("bm25 vector example: %d non-zero terms", len(example.indices))


if __name__ == "__main__":
    main()
