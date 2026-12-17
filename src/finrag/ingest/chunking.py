"""Split page text and tables into page-bounded chunks for indexing."""

import logging
import math
import re
import statistics as st
import time
import uuid
from collections.abc import Callable
from functools import partial

from tokenizers import Tokenizer

from finrag.evaluation.download import DOCUMENTS_FILE
from finrag.evaluation.financebench import load_documents
from finrag.jsonl import read_jsonl, write_jsonl
from finrag.schemas import Chunk, PageText, TableBlock
from finrag.settings import get_settings

logger = logging.getLogger(__name__)

CHUNK_NAMESPACE = uuid.UUID("5f0c6f1e-6a4b-4c1e-9a53-3f3c3b0c2a10")

SEPARATOR_LINE = re.compile(r"^\|(\s*:?-+:?\s*\|)+$")
MULTI_SPACE = re.compile(r" {2,}")


def drop_tiny(chunks: list[Chunk], min_tokens: int) -> tuple[list[Chunk], int]:
    """Remove chunks shorter than `min_tokens` (page numbers, 'RESERVED' pages).
    Return the kept chunks and how many were dropped."""
    kept = [chunk for chunk in chunks if chunk.n_tokens >= min_tokens]
    return kept, len(chunks) - len(kept)


def compact_markdown(markdown: str) -> str:
    """Remove alignment padding from a Markdown table: minimal separator, single spaces."""
    lines = []
    for line in markdown.splitlines():
        if SEPARATOR_LINE.match(line):
            line = "|" + "---|" * (line.count("|") - 1)
        lines.append(MULTI_SPACE.sub(" ", line))
    return "\n".join(lines)


def make_chunk_id(doc_name: str, kind: str, page: int, position: int | str) -> str:
    """Same inputs always give the same UUID, so re-indexing overwrites instead of duplicating."""
    return str(uuid.uuid5(CHUNK_NAMESPACE, f"{doc_name}|{kind}|{page}|{position}"))


def token_windows(n_tokens: int, size: int, overlap: int) -> list[tuple[int, int]]:
    """(start, end) token positions, end exclusive: the fewest equal-width windows
    covering n_tokens, each at most `size` and overlapping by at least `overlap`."""
    if not 0 <= overlap < size:
        raise ValueError(f"need 0 <= overlap < size, got overlap={overlap}, size={size}")
    if n_tokens <= size:
        return [(0, n_tokens)] if n_tokens else []
    k = math.ceil((n_tokens - overlap) / (size - overlap))
    width = math.ceil((n_tokens + (k - 1) * overlap) / k)
    return [
        (start, start + width)
        for start in (round(i * (n_tokens - width) / (k - 1)) for i in range(k))
    ]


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
    pieces = split_table_rows(
        compact_markdown(block.markdown), size, partial(count_tokens, tokenizer)
    )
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


def main() -> None:
    """Chunk every page and table into data/processed/chunks.jsonl, with sanity checks."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    settings = get_settings()
    processed = settings.data_dir / "processed"
    pages = read_jsonl(processed / "pages.jsonl", PageText)
    tables = read_jsonl(processed / "tables.jsonl", TableBlock)
    documents = load_documents(settings.data_dir / "raw" / "financebench" / DOCUMENTS_FILE)
    company = {doc.doc_name: doc.company for doc in documents}
    tokenizer = load_tokenizer(settings.embed_model)
    size, overlap = settings.chunk_tokens, settings.chunk_overlap

    start = time.perf_counter()
    text_chunks = [
        chunk
        for page in pages
        for chunk in chunk_page(page, company[page.doc_name], tokenizer, size, overlap)
    ]
    per_table = [
        chunk_table(table, company[table.doc_name], tokenizer, size, overlap) for table in tables
    ]
    table_chunks = [chunk for pieces in per_table for chunk in pieces]
    chunks, n_tiny = drop_tiny(text_chunks + table_chunks, settings.min_chunk_tokens)
    n_text = sum(chunk.kind == "text" for chunk in chunks)
    logger.info("dropped %d chunks under %d tokens", n_tiny, settings.min_chunk_tokens)

    logger.info(
        "text: %d chunks from %d pages | table: %d chunks from %d tables (%d tables split)",
        n_text,
        len(pages),
        len(chunks) - n_text,
        len(tables),
        sum(len(pieces) > 1 for pieces in per_table),
    )

    ids = [chunk.chunk_id for chunk in chunks]
    if len(set(ids)) != len(ids):
        raise RuntimeError(f"{len(ids) - len(set(ids))} duplicate chunk IDs")
    tokens = [chunk.n_tokens for chunk in chunks]
    if max(tokens) > size:
        raise RuntimeError(f"a chunk has {max(tokens)} tokens, above the limit of {size}")

    write_jsonl(processed / "chunks.jsonl", chunks)
    logger.info(
        "tokens per chunk: min %d, median %d, max %d (limit %d, overlap %d)",
        min(tokens),
        int(st.median(tokens)),
        max(tokens),
        size,
        overlap,
    )
    logger.info("wrote %s in %.1fs", processed / "chunks.jsonl", time.perf_counter() - start)


if __name__ == "__main__":
    main()
