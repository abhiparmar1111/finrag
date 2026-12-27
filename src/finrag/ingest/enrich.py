"""Add a retrieval header to every chunk: filing, section and units, read from the page.

    python -m finrag.ingest.enrich                       # chunks.jsonl -> chunks_v2.jsonl

A table chunk holds only its rows; the words a question uses to find it ("Microsoft",
"FY2016", "income statement", "in millions") usually sit above it on the page. The header
puts them back, deterministically and without an LLM:

    Microsoft | 10-K FY2016 | Income Statements | in millions, except per share amounts

Chunk boundaries, ids and text stay exactly as they are; only `Chunk.context` is filled.
"""

import argparse
import logging
import re
import statistics as st
from collections import defaultdict
from collections.abc import Callable, Iterable

from finrag.ingest.chunking import count_tokens, load_tokenizer
from finrag.jsonl import read_jsonl, write_jsonl
from finrag.schemas import Chunk, PageText
from finrag.settings import get_settings

logger = logging.getLogger(__name__)

MODEL_MAX_TOKENS = 512  # bge-small and the MiniLM reranker both read at most 512 tokens
TOP_LINES = 25  # titles sit at the top of a page; deeper lines are body text
MAX_TITLE_CHARS = 90  # longer lines are sentences that mention a statement, not titles
TOC_MIN_ITEMS = 4  # a page with this many "Item N" lines is a table of contents

_DOC_RE = re.compile(
    r"_(?P<year>\d{4})(?P<quarter>Q[1-4])?_(?P<form>10K|10Q|8K|EARNINGS)"
    r"(?:_dated[-_](?P<date>\d{4}-\d{2}-\d{2}))?$"
)
_STATEMENT_RE = re.compile(
    r"^(?:condensed\s+)?(?:consolidated\s+)?(?:"
    r"statements?\s+of\s+(?:consolidated\s+)?(?:"
    r"income|operations|earnings|comprehensive\s+(?:income|loss)|cash\s+flows?"
    r"|financial\s+(?:position|condition)|(?:changes\s+in\s+)?(?:stock|share)holders['\u2019]?\s+equity"
    r"|equity)"
    r"|balance\s+sheets?|income\s+statements?|cash\s+flows?\s+statements?"
    r")\b",
    re.IGNORECASE,
)
_ITEM_RE = re.compile(r"^item\s+\d+[a-z]?\b", re.IGNORECASE)
_UNITS_RE = re.compile(
    r"\(\s*((?:in|dollars\s+in|amounts\s+in)\s+(?:millions|thousands|billions)[^)]{0,60})\)",
    re.IGNORECASE,
)
_SPACES_RE = re.compile(r"\s+")


def filing_label(doc_name: str) -> str:
    """'MICROSOFT_2016_10K' -> '10-K FY2016'; '3M_2023Q2_10Q' -> '10-Q Q2 FY2023'.

    Unknown patterns fall back to the doc name with spaces, so nothing is lost.
    """
    match = _DOC_RE.search(doc_name)
    if match is None:
        return doc_name.replace("_", " ")
    year, quarter, form, date = match.group("year", "quarter", "form", "date")
    if form == "10K":
        return f"10-K FY{year}"
    if form == "10Q":
        return f"10-Q {quarter or ''} FY{year}".replace("  ", " ")
    if form == "8K":
        return f"8-K {date or year}"
    return f"earnings release {quarter + ' ' if quarter else ''}FY{year}"


def _clean(line: str) -> str:
    line = _SPACES_RE.sub(" ", line).strip(" .:")
    return line.title() if line.isupper() else line


def _top_lines(text: str) -> list[str]:
    lines = [_SPACES_RE.sub(" ", line).strip() for line in text.splitlines()]
    return [line for line in lines if line][:TOP_LINES]


def statement_title(text: str) -> str | None:
    """A financial-statement title near the top of the page, e.g. 'Income Statements'."""
    for line in _top_lines(text):
        if len(line) <= MAX_TITLE_CHARS and _STATEMENT_RE.match(line):
            return _clean(line)
    return None


def item_heading(text: str) -> str | None:
    """The page's 'Item N' heading (the longest if several); None on a contents page."""
    items = [
        line for line in _top_lines(text) if len(line) <= MAX_TITLE_CHARS and _ITEM_RE.match(line)
    ]
    if not items or len(items) >= TOC_MIN_ITEMS:
        return None
    return _clean(max(items, key=len))


def units(text: str) -> str | None:
    """'in millions, except per share amounts' from '(In millions, except per share amounts)'."""
    match = _UNITS_RE.search(text)
    return _SPACES_RE.sub(" ", match.group(1)).strip().lower() if match else None


def page_sections(pages: Iterable[PageText]) -> dict[int, str | None]:
    """Section per page of ONE document, in page order.

    A statement title on the page wins. Otherwise the last 'Item N' heading carries forward
    until the next one, because most pages of a section repeat no heading.
    """
    sections: dict[int, str | None] = {}
    current_item: str | None = None
    for page in sorted(pages, key=lambda p: p.page):
        current_item = item_heading(page.text) or current_item
        sections[page.page] = statement_title(page.text) or current_item
    return sections


def chunk_context(chunk: Chunk, section: str | None, page_units: str | None) -> str:
    """The header for one chunk; units only when the chunk does not already state them."""
    parts = [chunk.company, filing_label(chunk.doc_name)]
    if section:
        parts.append(section)
    if page_units and page_units.split(",")[0] not in chunk.text.lower():
        parts.append(page_units)
    return " | ".join(parts)


def header_parts(chunks: list[Chunk], pages: list[PageText]) -> list[tuple[str | None, str | None]]:
    """(section, units) for each chunk, read from its page and its document's earlier pages."""
    by_doc: dict[str, list[PageText]] = defaultdict(list)
    for page in pages:
        by_doc[page.doc_name].append(page)
    sections = {doc: page_sections(doc_pages) for doc, doc_pages in by_doc.items()}
    page_units = {(p.doc_name, p.page): units(p.text) for p in pages}
    return [
        (
            sections.get(c.doc_name, {}).get(c.page),
            page_units.get((c.doc_name, c.page)),
        )
        for c in chunks
    ]


def enrich(chunks: list[Chunk], pages: list[PageText]) -> list[Chunk]:
    """Every chunk with `context` filled; order, ids and text unchanged."""
    return [
        chunk.model_copy(update={"context": chunk_context(chunk, section, page_units)})
        for chunk, (section, page_units) in zip(chunks, header_parts(chunks, pages), strict=True)
    ]


def coverage(chunks: list[Chunk], parts: list[tuple[str | None, str | None]]) -> dict[str, float]:
    """Share of chunks, by kind, whose page gave a section and units."""
    stats: dict[str, float] = {}
    for kind in ("text", "table"):
        found = [part for c, part in zip(chunks, parts, strict=True) if c.kind == kind]
        if found:
            stats[f"{kind} chunks with a section"] = sum(s is not None for s, _ in found) / len(
                found
            )
            stats[f"{kind} chunks with units"] = sum(u is not None for _, u in found) / len(found)
    return stats


def longest_input(chunks: list[Chunk], count: Callable[[str], int]) -> int:
    """Tokens in the longest header + chunk text, as the embedder will read it."""
    return max(count(f"{c.context}\n{c.text}") for c in chunks)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument("--input", default="chunks.jsonl")
    parser.add_argument("--output", default="chunks_v2.jsonl")
    args = parser.parse_args(argv)
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s"
    )

    settings = get_settings()
    processed = settings.data_dir / "processed"
    out = processed / args.output
    if out.resolve() == (processed / args.input).resolve():
        raise SystemExit("--output must differ from --input: the v1 chunks file stays untouched")

    chunks = read_jsonl(processed / args.input, Chunk)
    pages = read_jsonl(processed / "pages.jsonl", PageText)
    enriched = enrich(chunks, pages)
    parts = header_parts(chunks, pages)

    unparsed = sorted({c.doc_name for c in chunks if _DOC_RE.search(c.doc_name) is None})
    if unparsed:
        logger.warning(
            "%d doc names kept as-is (no form/period parsed): %s", len(unparsed), unparsed
        )
    for name, share in coverage(chunks, parts).items():
        logger.info("%s: %.1f%%", name, 100 * share)

    tokenizer = load_tokenizer(settings.embed_model)
    header_tokens = [count_tokens(tokenizer, c.context) for c in enriched]
    longest = longest_input(enriched, lambda text: count_tokens(tokenizer, text))
    logger.info(
        "header tokens: median %d, max %d; longest header + chunk: %d (model limit %d)",
        int(st.median(header_tokens)),
        max(header_tokens),
        longest,
        MODEL_MAX_TOKENS,
    )
    if longest > MODEL_MAX_TOKENS:
        raise SystemExit(f"a header + chunk has {longest} tokens; the model would truncate it")

    write_jsonl(out, enriched)
    logger.info("wrote %d chunks to %s", len(enriched), out)
    for example in (next(c for c in enriched if c.kind == k) for k in ("table", "text")):
        logger.info("example %s header: %s", example.kind, example.context)


if __name__ == "__main__":
    main()
