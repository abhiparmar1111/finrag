"""Copy the server collection into Qdrant local mode, for a container with no Qdrant server.

    uv run python scripts/export_local_index.py              # writes <data_dir>/qdrant

Copies the stored vectors and payloads as they are (no re-embedding), with the collection's own
vector configuration, into the folder `open_client` uses when FINRAG_QDRANT_URL is not set. So
the same code serves from either: a server locally, local mode in the demo container.
"""

import argparse
import logging
import shutil
from pathlib import Path
from typing import Any

from qdrant_client import QdrantClient, models

from finrag.settings import get_settings

logger = logging.getLogger(__name__)

BATCH = 512


def point_of(record: models.Record) -> models.PointStruct:
    """The record as a point to upsert; FinRAG collections always use named vectors."""
    if not isinstance(record.vector, dict):
        raise ValueError(f"point {record.id} has no named vectors")
    vector: dict[str, Any] = dict(record.vector)
    return models.PointStruct(id=record.id, vector=vector, payload=record.payload)


def copy_collection(source: QdrantClient, target: QdrantClient, name: str) -> int:
    """Create `name` in target with the source's vector config, then copy every point."""
    params = source.get_collection(name).config.params
    target.create_collection(
        name,
        vectors_config=params.vectors,
        sparse_vectors_config=params.sparse_vectors,
    )
    copied = 0
    offset: models.ExtendedPointId | None = None
    while True:
        records, offset = source.scroll(
            name, limit=BATCH, offset=offset, with_payload=True, with_vectors=True
        )
        if records:
            target.upsert(name, points=[point_of(r) for r in records])
            copied += len(records)
            logger.info("%d points copied", copied)
        if offset is None:
            return copied


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument("--out", type=Path, help="target folder (default: <data_dir>/qdrant)")
    parser.add_argument("--force", action="store_true", help="replace an existing local index")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    settings = get_settings()
    if not settings.qdrant_url:
        parser.error("FINRAG_QDRANT_URL must point at the server to copy from")
    out: Path = args.out or settings.data_dir / "qdrant"
    if out.exists() and any(out.iterdir()):
        if not args.force:
            parser.error(f"{out} is not empty; pass --force to replace it")
        shutil.rmtree(out)
    out.mkdir(parents=True, exist_ok=True)

    source = QdrantClient(url=settings.qdrant_url)
    target = QdrantClient(path=str(out))
    try:
        expected = source.count(settings.collection, exact=True).count
        copied = copy_collection(source, target, settings.collection)
        stored = target.count(settings.collection, exact=True).count
    finally:
        target.close()
        source.close()
    if not expected == copied == stored:
        raise SystemExit(f"count mismatch: server {expected}, copied {copied}, stored {stored}")
    size_mb = sum(f.stat().st_size for f in out.rglob("*") if f.is_file()) / 1e6
    print(f"{stored} points in {settings.collection} -> {out} ({size_mb:.0f} MB)")


if __name__ == "__main__":
    main()
