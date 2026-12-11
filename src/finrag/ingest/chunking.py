"""Split page text and tables into page-bounded chunks for indexing."""

import logging
import uuid

from tokenizers import Tokenizer

from finrag.schemas import Chunk, PageText

logger = logging.getLogger(__name__)

CHUNK_NAMESPACE = uuid.UUID("5f0c6f1e-6a4b-4c1e-9a53-3f3c3b0c2a10")


def make_chunk_id(doc_name: str, kind: str, page: int, position: int) -> str:
    """Same inputs always give the same UUID, so re-indexing overwrites instead of duplicating."""
    return str(uuid.uuid5(CHUNK_NAMESPACE, f"{doc_name}|{kind}|{page}|{position}"))


def token_windows(n_tokens: int, size: int, overlap: int) -> list[tuple[int, int]]:
    """(start, end) token positions, end exclusive, of overlapping windows covering n_tokens."""
    if not 0 <= overlap < size:
        raise ValueError(f"need 0 <= overlap < size, got overlap={overlap}, size={size}")
    windows: list[tuple[int, int]] = []
    start = 0
    while start < n_tokens:
        end = min(start + size, n_tokens)
        windows.append((start, end))
        if end == n_tokens:
            break
        start += size - overlap
    return windows


def load_tokenizer(model_name: str) -> Tokenizer:
    """The embedding model's own tokenizer, with truncation and padding turned off."""
    tokenizer = Tokenizer.from_pretrained(model_name)
    tokenizer.no_truncation()
    tokenizer.no_padding()
    return tokenizer


def chunk_page(
    page: PageText, company: str, tokenizer: Tokenizer, size: int, overlap: int
) -> list[Chunk]:
    """Overlapping token windows over one page; chunk text is sliced from the original page."""
    encoding = tokenizer.encode(page.text, add_special_tokens=False)
    offsets = encoding.offsets
    chunks: list[Chunk] = []
    for position, (start, end) in enumerate(token_windows(len(offsets), size, overlap)):
        text = page.text[offsets[start][0] : offsets[end - 1][1]]
        chunks.append(
            Chunk(
                chunk_id=make_chunk_id(page.doc_name, "text", page.page, position),
                doc_name=page.doc_name,
                company=company,
                page=page.page,
                kind="text",
                text=text,
                n_tokens=end - start,
            )
        )
    return chunks
