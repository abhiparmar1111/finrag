"""Split page text and tables into page-bounded chunks for indexing."""

import logging
import uuid
from collections.abc import Callable
from functools import partial

from tokenizers import Tokenizer

from finrag.schemas import Chunk, PageText, TableBlock

logger = logging.getLogger(__name__)

CHUNK_NAMESPACE = uuid.UUID("5f0c6f1e-6a4b-4c1e-9a53-3f3c3b0c2a10")


def make_chunk_id(doc_name: str, kind: str, page: int, position: int | str) -> str:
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
    return [
        Chunk(
            chunk_id=make_chunk_id(page.doc_name, "text", page.page, position),
            doc_name=page.doc_name,
            company=company,
            page=page.page,
            kind="text",
            text=text,
            n_tokens=n_tokens,
        )
        for position, (text, n_tokens) in enumerate(
            window_texts(page.text, tokenizer, size, overlap)
        )
    ]


def window_texts(text: str, tokenizer: Tokenizer, size: int, overlap: int) -> list[tuple[str, int]]:
    """(text, n_tokens) for each token window, sliced from the original text."""
    offsets = tokenizer.encode(text, add_special_tokens=False).offsets
    return [
        (text[offsets[start][0] : offsets[end - 1][1]], end - start)
        for start, end in token_windows(len(offsets), size, overlap)
    ]


def count_tokens(tokenizer: Tokenizer, text: str) -> int:
    """Number of model tokens in `text`, without special tokens."""
    return len(tokenizer.encode(text, add_special_tokens=False).ids)


def split_table_rows(markdown: str, max_tokens: int, count: Callable[[str], int]) -> list[str]:
    """Split a Markdown table between rows so each piece fits `max_tokens`,
    repeating the header row and separator line on top of every piece."""
    lines = markdown.splitlines()
    if len(lines) <= 3 or count(markdown) <= max_tokens:
        return [markdown]
    header, rows = lines[:2], lines[2:]
    pieces: list[str] = []
    current: list[str] = []
    for row in rows:
        if current and count("\n".join([*header, *current, row])) > max_tokens:
            pieces.append("\n".join([*header, *current]))
            current = [row]
        else:
            current.append(row)
    pieces.append("\n".join([*header, *current]))
    return pieces


def chunk_table(
    block: TableBlock, company: str, tokenizer: Tokenizer, size: int, overlap: int
) -> list[Chunk]:
    """One chunk per table; long tables split by rows with the header repeated;
    a piece still over the limit (e.g. a one-cell table) falls back to token windows."""
    pieces = split_table_rows(block.markdown, size, partial(count_tokens, tokenizer))
    texts: list[tuple[str, int]] = []
    for piece in pieces:
        n_tokens = count_tokens(tokenizer, piece)
        if n_tokens <= size:
            texts.append((piece, n_tokens))
        else:
            texts.extend(window_texts(piece, tokenizer, size, overlap))
    return [
        Chunk(
            chunk_id=make_chunk_id(block.doc_name, "table", block.page, f"{block.table_index}-{i}"),
            doc_name=block.doc_name,
            company=company,
            page=block.page,
            kind="table",
            text=text,
            n_tokens=n_tokens,
        )
        for i, (text, n_tokens) in enumerate(texts)
    ]
