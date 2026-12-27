"""Embed chunks (dense + BM25) and upsert them into Qdrant, resumably."""

import itertools
import logging
import time

from qdrant_client import QdrantClient, models

from finrag.indexing.embedders import Embedders, embed_documents, load_embedders
from finrag.indexing.qdrant_store import ensure_collection, existing_ids, open_client, upsert_chunks
from finrag.jsonl import read_jsonl
from finrag.schemas import Chunk
from finrag.settings import get_settings

logger = logging.getLogger(__name__)

UPSERT_BATCH = 256
EMBED_BATCH = 32


def embedding_text(chunk: Chunk, with_header: bool) -> str:
    """The text that is embedded, BM25-indexed and reranked, optionally behind a header.

    v2 chunks carry their own header (`context`: filing, section, units); v1 chunks fall back
    to company and doc name, exactly as before. The stored payload keeps the original text.
    """
    if not with_header:
        return chunk.text
    header = chunk.context or f"{chunk.company} | {chunk.doc_name.replace('_', ' ')}"
    return f"{header}\n{chunk.text}"


def sync_plan(chunks: list[Chunk], stored: set[str]) -> tuple[list[Chunk], set[str]]:
    """Chunks not yet in the index, and stored IDs that are no longer in the chunks file."""
    current = {chunk.chunk_id for chunk in chunks}
    to_index = [chunk for chunk in chunks if chunk.chunk_id not in stored]
    return to_index, stored - current


def index_chunks(
    client: QdrantClient, name: str, chunks: list[Chunk], embedders: Embedders, with_header: bool
) -> None:
    """Embed and upsert chunks in batches, logging progress and an estimated time left."""
    start = time.perf_counter()
    done = 0
    for batch in itertools.batched(chunks, UPSERT_BATCH):
        texts = [embedding_text(chunk, with_header) for chunk in batch]
        vectors = list(embed_documents(embedders, texts, EMBED_BATCH))
        upsert_chunks(client, name, list(batch), vectors)
        done += len(batch)
        rate = done / (time.perf_counter() - start)
        logger.info(
            "%d/%d chunks, %.1f chunks/s, about %.0f min left",
            done,
            len(chunks),
            rate,
            (len(chunks) - done) / rate / 60,
        )


def main() -> None:
    """Make the Qdrant collection match data/processed/chunks.jsonl exactly."""
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s"
    )
    logging.getLogger("httpx").setLevel(logging.WARNING)
    settings = get_settings()
    chunks = read_jsonl(settings.data_dir / "processed" / settings.chunks_file, Chunk)
    name = settings.collection

    client = open_client(settings.data_dir / "qdrant", settings.qdrant_url)
    try:
        ensure_collection(client, name)
        to_index, stale = sync_plan(chunks, existing_ids(client, name))
        if stale:
            client.delete(
                collection_name=name,
                points_selector=models.PointIdsList(points=sorted(stale)),
                wait=True,
            )
            logger.info(f"deleted %d stale points not in {settings.chunks_file}", len(stale))
        logger.info(
            "%d of %d chunks to embed (header=%s)",
            len(to_index),
            len(chunks),
            settings.embed_header,
        )
        if to_index:
            embedders = load_embedders(settings.embed_model)
            index_chunks(client, name, to_index, embedders, settings.embed_header)

        stored = client.count(collection_name=name, exact=True).count
        if stored != len(chunks):
            raise RuntimeError(
                f"collection has {stored} points but {settings.chunks_file} has {len(chunks)}"
            )
        logger.info(f"collection %r: %d points, matching {settings.chunks_file}", name, stored)
    finally:
        client.close()


if __name__ == "__main__":
    main()
