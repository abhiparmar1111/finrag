"""Unit tests for chunk enrichment, built from real page tops seen in the FinanceBench filings."""

import pytest

from finrag.ingest.enrich import (
    caps_heading,
    chunk_context,
    coverage,
    enrich,
    filing_label,
    header_parts,
    item_heading,
    note_heading,
    page_section,
    statement_title,
    units,
)
from finrag.schemas import Chunk, PageText

MICROSOFT_INCOME = """Table of Contents

PART II
Item 8

ITEM 8. FINANCIAL STATEMENTS AND SUPPLEMENTARY DATA
INCOME STATEMENTS

(In millions, except per share amounts)
"""
CVS_BALANCE = """Index to Consolidated Financial Statements
Consolidated Balance Sheets
At December 31,
In millions, except per share amounts
2022
"""
ADOBE_CASH_FLOWS = """Table of Contents
61
ADOBE SYSTEMS INCORPORATED
CONSOLIDATED STATEMENTS OF CASH FLOWS
(In thousands)
Years Ended
"""
ADOBE_NOTE = """Table of Contents
ADOBE SYSTEMS INCORPORATED
NOTES TO CONSOLIDATED FINANCIAL STATEMENTS (Continued)
85
NOTE 9.  INCOME TAXES
Income before income taxes for fiscal 2016, 2015 and 2014 consisted of the following:
"""
NIKE_RESULTS = """Table of Contents
RESULTS OF OPERATIONS
(Dollars in millions, except per share data)
FISCAL 2019
"""
MICROSOFT_RISK = """Table of Contents

PART I
Item 1, 1A

Competition among platforms, ecosystems, and devices
"""
ULTA_EXHIBITS = "Item 15. Exhibits and Financial Statement Schedules\n(In thousands)\n"
JPM_SENTENCE = "Consolidated statements of income as the related hedged item\n"
CONTENTS = "TABLE OF CONTENTS\nItem 1. Business\nItem 1A. Risk Factors\nItem 7. MD&A\nItem 8.\n"
PLAIN = "Our ability to remain competitive depends on our success in making products.\n"


def chunk(text: str = "| Total revenue | 85,320 |", kind: str = "table", page: int = 3) -> Chunk:
    return Chunk(
        chunk_id=f"c{page}-{kind}",
        doc_name="MICROSOFT_2016_10K",
        company="Microsoft",
        page=page,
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
        ("FOOTLOCKER_2022_8K_dated_2022-08-19", "8-K 2022-08-19"),
        ("JOHNSON_JOHNSON_2023_8K_dated-2023-08-30", "8-K 2023-08-30"),
        ("AMCOR_2023Q4_EARNINGS", "earnings release Q4 FY2023"),
        ("ODD_NAME", "ODD NAME"),
    ],
)
def test_filing_label(doc_name: str, label: str) -> None:
    assert filing_label(doc_name) == label


@pytest.mark.parametrize(
    ("page", "title"),
    [
        (MICROSOFT_INCOME, "INCOME STATEMENTS"),
        (CVS_BALANCE, "Consolidated Balance Sheets"),
        (ADOBE_CASH_FLOWS, "CONSOLIDATED STATEMENTS OF CASH FLOWS"),
        (
            "Condensed Consolidated Statements of Operations (Unaudited)\n",
            "Condensed Consolidated Statements of Operations (Unaudited)",
        ),
        (
            "Consolidated Statements of Changes in Equity\n",
            "Consolidated Statements of Changes in Equity",
        ),
        (JPM_SENTENCE, None),
        (ADOBE_NOTE, None),
        ("line\n" * 8 + "Consolidated Balance Sheets\n", None),
    ],
)
def test_statement_title_is_a_whole_line_near_the_top(page: str, title: str | None) -> None:
    assert statement_title(page) == title


def test_note_heading() -> None:
    assert note_heading(ADOBE_NOTE) == "NOTE 9. INCOME TAXES"
    unnumbered = "ADOBE SYSTEMS INCORPORATED\nNOTES TO CONSOLIDATED FINANCIAL STATEMENTS\n"
    assert note_heading(unnumbered) == "NOTES TO CONSOLIDATED FINANCIAL STATEMENTS"
    assert note_heading(PLAIN) is None


def test_caps_heading_skips_company_names_and_furniture() -> None:
    assert caps_heading(NIKE_RESULTS, "Nike") == "RESULTS OF OPERATIONS"
    assert caps_heading("ADOBE SYSTEMS INCORPORATED\nTABLE OF CONTENTS\nPART II\n", "Adobe") is None
    assert caps_heading("FISCAL 2019\nASSETS\n", "Nike") is None


def test_item_heading_ignores_exhibits_and_contents_pages() -> None:
    assert item_heading(MICROSOFT_INCOME) == "ITEM 8. FINANCIAL STATEMENTS AND SUPPLEMENTARY DATA"
    assert item_heading(MICROSOFT_RISK) == "Item 1, 1A"
    assert item_heading(ULTA_EXHIBITS) is None
    assert item_heading(CONTENTS) is None


def test_page_section_prefers_the_most_precise_rule() -> None:
    assert page_section(MICROSOFT_INCOME, "Microsoft") == ("statement", "INCOME STATEMENTS")
    assert page_section(ADOBE_NOTE, "Adobe") == ("note", "NOTE 9. INCOME TAXES")
    assert page_section(NIKE_RESULTS, "Nike") == ("caps", "RESULTS OF OPERATIONS")
    assert page_section(MICROSOFT_RISK, "Microsoft") == ("item", "Item 1, 1A")
    assert page_section(ULTA_EXHIBITS, "Ulta Beauty") is None
    assert page_section(JPM_SENTENCE, "JPMorgan") is None


def test_units_with_and_without_brackets() -> None:
    assert units(MICROSOFT_INCOME) == "in millions, except per share amounts"
    assert units(NIKE_RESULTS) == "dollars in millions, except per share data"
    assert units(CVS_BALANCE) == "in millions, except per share amounts"
    assert units("26\nCash Flows from Operations\nFiscal Year\nIn Millions\n") == "in millions"
    assert units(PLAIN) is None


def test_context_skips_units_the_chunk_already_states() -> None:
    full = "Microsoft | 10-K FY2016 | INCOME STATEMENTS | in millions, except per share amounts"
    stated = chunk("| (In millions, except per share amounts) | 2016 |")

    assert chunk_context(chunk(), "INCOME STATEMENTS", units(MICROSOFT_INCOME)) == full
    assert chunk_context(stated, "INCOME STATEMENTS", units(MICROSOFT_INCOME)) == (
        "Microsoft | 10-K FY2016 | INCOME STATEMENTS"
    )
    assert chunk_context(chunk(), None, None) == "Microsoft | 10-K FY2016"


def test_enrich_uses_only_the_chunks_own_page_and_changes_only_the_context() -> None:
    pages = [
        PageText(doc_name="MICROSOFT_2016_10K", page=1, text=MICROSOFT_RISK),
        PageText(doc_name="MICROSOFT_2016_10K", page=2, text=PLAIN),
        PageText(doc_name="MICROSOFT_2016_10K", page=3, text=MICROSOFT_INCOME),
    ]
    chunks = [chunk(page=3), chunk("Our ability ...", kind="text", page=2)]

    enriched = enrich(chunks, pages)

    for before, after in zip(chunks, enriched, strict=True):
        assert after.model_dump(exclude={"context"}) == before.model_dump(exclude={"context"})
    assert enriched[0].context.startswith("Microsoft | 10-K FY2016 | INCOME STATEMENTS")
    assert enriched[1].context == "Microsoft | 10-K FY2016"  # nothing carried over from page 1
    stats = coverage(chunks, header_parts(chunks, pages))
    assert stats["table chunks, section from statement"] == 1.0
    assert stats["text chunks, no section"] == 1.0


def test_v1_chunks_still_load_without_context() -> None:
    raw = chunk().model_dump(exclude={"context"})
    assert Chunk.model_validate(raw).context == ""
