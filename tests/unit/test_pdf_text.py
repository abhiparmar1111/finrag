"""Unit tests for finrag.ingest.pdf_text, using small PDFs built in the test."""

from pathlib import Path

import pymupdf

from finrag.ingest.pdf_text import extract_pages, write_pages
from finrag.jsonl import read_jsonl
from finrag.schemas import PageText


def make_pdf(path: Path, page_texts: list[str]) -> Path:
    """Create a PDF with one page per string (an empty string gives a blank page)."""
    doc = pymupdf.open()
    for text in page_texts:
        page = doc.new_page()
        if text:
            page.insert_text((72, 72), text)
    doc.save(path)
    doc.close()
    return path


def test_extract_pages_numbers_from_zero_and_keeps_blank_pages(tmp_path: Path) -> None:
    pdf = make_pdf(tmp_path / "ACME_2022_10K.pdf", ["Revenue 100", ""])

    pages = extract_pages(pdf)

    assert [p.page for p in pages] == [0, 1]
    assert {p.doc_name for p in pages} == {"ACME_2022_10K"}
    assert "Revenue 100" in pages[0].text
    assert pages[1].text == ""


def test_write_pages_combines_files_and_leaves_no_part_file(tmp_path: Path) -> None:
    pdfs = [
        make_pdf(tmp_path / "A.pdf", ["a1", "a2"]),
        make_pdf(tmp_path / "B.pdf", ["", "b2"]),
    ]
    output = tmp_path / "pages.jsonl"

    n_pages, n_empty = write_pages(pdfs, output)

    assert (n_pages, n_empty) == (4, 1)
    assert [(p.doc_name, p.page) for p in read_jsonl(output, PageText)] == [
        ("A", 0),
        ("A", 1),
        ("B", 0),
        ("B", 1),
    ]
    assert not output.with_name("pages.jsonl.part").exists()
