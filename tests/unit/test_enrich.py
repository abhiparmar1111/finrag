"""Unit tests for chunk enrichment: filing labels, sections, units and the header."""

import pytest

from finrag.ingest.enrich import (
    chunk_context,
    coverage,
    enrich,
    filing_label,
    header_parts,
    item_heading,
    page_sections,
    statement_title,
    units,
)
from finrag.schemas import Chunk, PageText

INCOME_PAGE = """Table of Contents

PART II
Item 8

ITEM 8. FINANCIAL STATEMENTS AND SUPPLEMENTARY DATA
INCOME STATEMENTS

(In millions, except per share amounts)
"""
RISK_PAGE = """Table of Contents

PART I
Item 1, 1A

Competition among platforms, ecosystems, and devices
"""
PLAIN_PAGE = "Our ability to remain competitive depends on our success in making products.\n"
CONTENTS_PAGE = "\n".join(
    ["TABLE OF CONTENTS", "Item 1. Business", "Item 1A. Risk Factors", "Item 7. MD&A", "Item 8."]
)


def page(n: int, text: str, doc: str = "MICROSOFT_2016_10K") -> PageText:
    return PageText(doc_name=doc, page=n, text=text)


def chunk(n: int, text: str = "| Total revenue | 85,320 |", kind: str = "table") -> Chunk:
    return Chunk(
        chunk_id=f"c{n}-{kind}",
        doc_name="MICROSOFT_2016_10K",
        company="Microsoft",
        page=n,
        kind=kind,  # type: ignore[arg-type]
        text=text,
        n_tokens=12,
    )


@pytest.mark.parametrize(
    ("doc_name", "label"),
    [
        ("MICROSOFT_2016_10K", "10-K FY2016"),
        ("3M_2023Q2_10Q", "10-Q Q2 FY2023"),
        ("PEPSICO_2023_8K_dated-2023-05-30", "8-K 2023-05-30"),
        ("JOHNSON_JOHNSON_2023_8K_dated-2023-08-30", "8-K 2023-08-30"),
        ("AMCOR_2023Q4_EARNINGS", "earnings release Q4 FY2023"),
        ("ODD_NAME", "ODD NAME"),
        ("FOOTLOCKER_2022_8K_dated_2022-08-19", "8-K 2022-08-19"),
    ],
)
def test_filing_label(doc_name: str, label: str) -> None:
    assert filing_label(doc_name) == label


def test_statement_title_found_at_the_top_only() -> None:
    assert statement_title(INCOME_PAGE) == "Income Statements"
    assert statement_title("CONSOLIDATED BALANCE SHEETS\n") == "Consolidated Balance Sheets"
    assert statement_title("Consolidated Statements of Cash Flows\n") == (
        "Consolidated Statements of Cash Flows"
    )
    sentence = "Consolidated statements of income are presented on page 52 together with the notes."
    assert statement_title(sentence + " " * 10 + "and more words to make it long") is None
    assert statement_title("\n" * 3 + "filler\n" * 30 + "INCOME STATEMENTS\n") is None


def test_item_heading_prefers_the_descriptive_line_and_skips_contents_pages() -> None:
    assert item_heading(INCOME_PAGE) == "Item 8. Financial Statements And Supplementary Data"
    assert item_heading(RISK_PAGE) == "Item 1, 1A"
    assert item_heading(CONTENTS_PAGE) is None
    assert item_heading(PLAIN_PAGE) is None


def test_units() -> None:
    assert units(INCOME_PAGE) == "in millions, except per share amounts"
    assert units("(Dollars in thousands)") == "dollars in thousands"
    assert units(PLAIN_PAGE) is None


def test_sections_carry_forward_until_the_next_heading() -> None:
    pages = [
        page(0, CONTENTS_PAGE),
        page(1, RISK_PAGE),
        page(2, PLAIN_PAGE),
        page(3, INCOME_PAGE),
        page(4, PLAIN_PAGE),
    ]
    sections = page_sections(reversed(pages))  # order of input must not matter

    assert sections[0] is None
    assert sections[1] == sections[2] == "Item 1, 1A"
    assert sections[3] == "Income Statements"
    assert sections[4] == "Item 8. Financial Statements And Supplementary Data"


def test_context_skips_units_the_chunk_already_states() -> None:
    bare = chunk(3)
    with_units = chunk(3, text="| (In millions, except per share amounts) | 2016 |")
    full = "Microsoft | 10-K FY2016 | Income Statements | in millions, except per share amounts"

    assert chunk_context(bare, "Income Statements", units(INCOME_PAGE)) == full
    assert chunk_context(with_units, "Income Statements", units(INCOME_PAGE)) == (
        "Microsoft | 10-K FY2016 | Income Statements"
    )
    assert chunk_context(bare, None, None) == "Microsoft | 10-K FY2016"


def test_enrich_changes_only_the_context() -> None:
    chunks = [chunk(3), chunk(2, text="Our ability ...", kind="text")]
    pages = [page(1, RISK_PAGE), page(2, PLAIN_PAGE), page(3, INCOME_PAGE)]

    enriched = enrich(chunks, pages)

    for before, after in zip(chunks, enriched, strict=True):
        assert after.model_dump(exclude={"context"}) == before.model_dump(exclude={"context"})
    assert enriched[0].context.startswith("Microsoft | 10-K FY2016 | Income Statements")
    assert enriched[1].context == "Microsoft | 10-K FY2016 | Item 1, 1A"
    stats = coverage(chunks, header_parts(chunks, pages))
    assert stats["table chunks with a section"] == 1.0
    assert stats["text chunks with units"] == 0.0


def test_v1_chunks_still_load_without_context() -> None:
    raw = chunk(1).model_dump(exclude={"context"})
    assert Chunk.model_validate(raw).context == ""
