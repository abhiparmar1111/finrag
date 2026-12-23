"""Copy the chunk collection from local-mode Qdrant to a Qdrant server, vectors included."""

import sys

from qdrant_client import QdrantClient, models

from finrag.indexing.qdrant_store import ensure_collection, open_client
from finrag.settings import get_settings

PAGE = 256


def copy_collection(src: QdrantClient, dst: QdrantClient, name: str) -> int:
    """Upsert every point (id, vectors, payload) from src into dst. Return how many."""
    ensure_collection(dst, name)
    copied = 0
    offset = None
    while True:
        points, offset = src.scroll(
            collection_name=name, limit=PAGE, offset=offset, with_payload=True, with_vectors=True
        )
        batch = []
        for point in points:
            if point.vector is None:
                raise RuntimeError(f"point {point.id} has no vectors")
            batch.append(
                models.PointStruct(id=point.id, vector=point.vector, payload=point.payload)
            )
        if batch:
            dst.upsert(collection_name=name, points=batch, wait=True)
            copied += len(batch)
        if offset is None:
            return copied


def main() -> None:
    """Copy local -> server and check the counts match."""
    settings = get_settings()
    if not settings.qdrant_url:
        sys.exit("set FINRAG_QDRANT_URL (e.g. http://localhost:6333) for the destination")
    src = open_client(settings.data_dir / "qdrant")
    dst = QdrantClient(url=settings.qdrant_url)
    try:
        copied = copy_collection(src, dst, settings.collection)
        stored = dst.count(collection_name=settings.collection, exact=True).count
        print(f"copied {copied} points; server has {stored}")
        if stored != copied:
            sys.exit("count mismatch")
    finally:
        src.close()
        dst.close()


if __name__ == "__main__":
    main()
