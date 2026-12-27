"""Add a retrieval header to every chunk: filing, section and units, read from the page.

    python -m finrag.ingest.enrich                       # chunks.jsonl -> chunks_v2.jsonl

A table chunk holds only its rows; the words a question uses to find it ("Microsoft",
"FY2016", "income statement", "in millions") usually sit above it on the page. The header
puts them back, deterministically and without an LLM:

    Microsoft | 10-K FY2016 | Income Statements | in millions, except per share amounts

The section comes from the top of the chunk's own page, in this order: a financial-statement
title, a note heading, an all-caps heading (MD&A style), an "Item N" heading. A wrong section
is worse than none, so nothing carries over from earlier pages and Items 15-16 (exhibits) are
ignored. Chunk boundaries, ids and text stay exactly as they are; only `Chunk.context` changes.
"""

import argparse
import logging
import re
import statistics as st
from collections.abc import Callable

from finrag.ingest.chunking import count_tokens, load_tokenizer
from finrag.jsonl import read_jsonl, write_jsonl
from finrag.schemas import Chunk, PageText
from finrag.settings import get_settings

logger = logging.getLogger(__name__)

MODEL_MAX_TOKENS = 512  # bge-small and the MiniLM reranker both read at most 512 tokens
TOP_LINES = 8  # page furniture, company name and title all sit in the first few lines
MAX_TITLE_CHARS = 90  # longer lines are sentences, not headings
TOC_MIN_ITEMS = 4  # a page with this many "Item N" lines is a table of contents
EXHIBIT_ITEMS = {"15", "16"}  # financial-statement pages often sit under these: not informative

_DOC_RE = re.compile(
    r"_(?P<year>\d{4})(?P<quarter>Q[1-4])?_(?P<form>10K|10Q|8K|EARNINGS)"
    r"(?:_dated[-_](?P<date>\d{4}-\d{2}-\d{2}))?$"
)
_STATEMENT_RE = re.compile(
    r"(?:condensed\s+)?(?:consolidated\s+)?(?:"
    r"statements?\s+of\s+(?:consolidated\s+)?(?:"
    r"income|operations|earnings|comprehensive\s+(?:income|loss)|cash\s+flows?"
    r"|financial\s+(?:position|condition)"
    r"|(?:changes\s+in\s+)?(?:(?:stock|share)holders['\u2019]?\s+)?equity)"
    r"|balance\s+sheets?|income\s+statements?|cash\s+flows?\s+statements?"
    r")(?:\s*\((?:unaudited|continued)\))?",
    re.IGNORECASE,
)
_NOTE_RE = re.compile(r"note\s+\d+[a-z]?\b.*\w", re.IGNORECASE)
_NOTES_PAGE_RE = re.compile(r"notes\s+to\s+(?:condensed\s+)?consolidated\s+financial", re.I)
_ITEM_RE = re.compile(r"item\s+(\d+)[a-z]?\b", re.IGNORECASE)
_CAPS_STOP = {"TABLE OF CONTENTS", "INDEX", "PART I", "PART II", "PART III", "PART IV"}
_UNITS_RE = re.compile(
    r"\(\s*((?:in|dollars\s+in|amounts\s+in)\s+(?:millions|thousands|billions)[^)]{0,60})\)",
    re.IGNORECASE,
)
_UNITS_LINE_RE = re.compile(
    r"(?:dollars\s+|amounts\s+)?in\s+(?:millions|thousands|billions)(?:\s*,.{0,60})?",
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


def _top_lines(text: str) -> list[str]:
    lines = [_SPACES_RE.sub(" ", line).strip() for line in text.splitlines()]
    return [line for line in lines if line and len(line) <= MAX_TITLE_CHARS][:TOP_LINES]


def statement_title(text: str) -> str | None:
    """A statement title filling a whole top line, e.g. 'Consolidated Balance Sheets'."""
    for line in _top_lines(text):
        if _STATEMENT_RE.fullmatch(line):
            return line
    return None


def note_heading(text: str) -> str | None:
    """'NOTE 9. INCOME TAXES'; else 'Notes to Consolidated Financial Statements' if present."""
    lines = _top_lines(text)
    for line in lines:
        if _NOTE_RE.fullmatch(line):
            return line
    for line in lines:
        if _NOTES_PAGE_RE.match(line):
            return line
    return None


def caps_heading(text: str, company: str) -> str | None:
    """An all-caps heading like 'RESULTS OF OPERATIONS'; not the company name or furniture."""
    first_word = company.split()[0].lower() if company.split() else ""
    for line in _top_lines(text):
        words = line.split()
        if (
            line.isupper()
            and 2 <= len(words) <= 8
            and not any(ch.isdigit() for ch in line)
            and line not in _CAPS_STOP
            and not _ITEM_RE.match(line)
            and first_word not in line.lower()
        ):
            return line
    return None


def item_heading(text: str) -> str | None:
    """The page's own 'Item N' heading (longest if several); not exhibits or contents pages."""
    items = [line for line in _top_lines(text) if _ITEM_RE.match(line)]
    all_items = [line for line in text.splitlines() if _ITEM_RE.match(line.strip())]
    if not items or len(all_items) >= TOC_MIN_ITEMS:
        return None
    best = max(items, key=len)
    match = _ITEM_RE.match(best)
    return None if match and match.group(1) in EXHIBIT_ITEMS else best


def page_section(text: str, company: str) -> tuple[str, str] | None:
    """(rule, heading) for one page, by precision: statement, note, all-caps, item."""
    for rule, heading in (
        ("statement", statement_title(text)),
        ("note", note_heading(text)),
        ("caps", caps_heading(text, company)),
        ("item", item_heading(text)),
    ):
        if heading:
            return rule, heading
    return None


def units(text: str) -> str | None:
    """'in millions, except per share amounts' from '(In millions, …)' anywhere on the page,
    or from a top line that is only a units statement ('In Millions')."""
    match = _UNITS_RE.search(text)
    if match:
        return _SPACES_RE.sub(" ", match.group(1)).strip().lower()
    for line in _top_lines(text):
        if _UNITS_LINE_RE.fullmatch(line):
            return line.lower()
    return None


def chunk_context(chunk: Chunk, section: str | None, page_units: str | None) -> str:
    """The header for one chunk; units only when the chunk does not already state them."""
    parts = [chunk.company, filing_label(chunk.doc_name)]
    if section:
        parts.append(section)
    if page_units and page_units.split(",")[0] not in chunk.text.lower():
        parts.append(page_units)
    return " | ".join(parts)


def header_parts(
    chunks: list[Chunk], pages: list[PageText]
) -> list[tuple[tuple[str, str] | None, str | None]]:
    """((rule, section) or None, units) for each chunk, read from its own page."""
    by_page = {(p.doc_name, p.page): p.text for p in pages}
    company = {c.doc_name: c.company for c in chunks}
    sections = {key: page_section(text, company.get(key[0], "")) for key, text in by_page.items()}
    page_units = {key: units(text) for key, text in by_page.items()}
    return [
        (sections.get((c.doc_name, c.page)), page_units.get((c.doc_name, c.page))) for c in chunks
    ]


def enrich(chunks: list[Chunk], pages: list[PageText]) -> list[Chunk]:
    """Every chunk with `context` filled; order, ids and text unchanged."""
    return [
        chunk.model_copy(
            update={"context": chunk_context(chunk, section[1] if section else None, page_units)}
        )
        for chunk, (section, page_units) in zip(chunks, header_parts(chunks, pages), strict=True)
    ]


def coverage(
    chunks: list[Chunk], parts: list[tuple[tuple[str, str] | None, str | None]]
) -> dict[str, float]:
    """Share of chunks, by kind, whose section came from each rule, and with units."""
    stats: dict[str, float] = {}
    for kind in ("text", "table"):
        found = [part for c, part in zip(chunks, parts, strict=True) if c.kind == kind]
        if not found:
            continue
        for rule in ("statement", "note", "caps", "item"):
            hits = sum(section is not None and section[0] == rule for section, _ in found)
            stats[f"{kind} chunks, section from {rule}"] = hits / len(found)
        stats[f"{kind} chunks, no section"] = sum(s is None for s, _ in found) / len(found)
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
