"""Embed chunks (dense + BM25) and upsert them into Qdrant, resumably."""

import logging

from finrag.schemas import Chunk

logger = logging.getLogger(__name__)


def embedding_text(chunk: Chunk, with_header: bool) -> str:
    """The text that gets embedded: optionally prefixed with the filing it comes from.
    The stored payload keeps the original chunk text."""
    if not with_header:
        return chunk.text
    return f"{chunk.company} | {chunk.doc_name.replace('_', ' ')}\n{chunk.text}"
