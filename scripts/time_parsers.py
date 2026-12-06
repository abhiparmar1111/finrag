"""Time PyMuPDF and Docling on one filing, to decide where table parsing runs."""

import difflib
import logging
import resource
import sys
import time
from pathlib import Path

import pymupdf
from docling.datamodel.base_models import InputFormat
from docling.datamodel.pipeline_options import (
    PdfPipelineOptions,
    TableFormerMode,
    TableStructureOptions,
)
from docling.document_converter import DocumentConverter, PdfFormatOption

from finrag.settings import get_settings

logger = logging.getLogger(__name__)

DEFAULT_DOC = "3M_2018_10K"
PROBE_TEXT = "purchases of property, plant and equipment"


def time_pymupdf(pdf_path: Path) -> int:
    """Extract plain text from every page and return the page count."""
    start = time.perf_counter()
    with pymupdf.open(pdf_path) as doc:
        pages = [page.get_text() for page in doc]
    elapsed = time.perf_counter() - start
    logger.info("pymupdf: %d pages in %.2fs", len(pages), elapsed)
    return len(pages)


def build_converter(fast: bool = False) -> DocumentConverter:
    """Docling for digital PDFs: TableFormer table structure, OCR off, optional FAST mode."""
    mode = TableFormerMode.FAST if fast else TableFormerMode.ACCURATE
    options = PdfPipelineOptions(
        do_ocr=False,
        do_table_structure=True,
        table_structure_options=TableStructureOptions(mode=mode),
    )
    return DocumentConverter(
        format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=options)}
    )


def time_docling(pdf_path: Path, n_pages: int) -> None:
    """Convert one PDF with Docling, report timing, and locate the probe table."""
    converter = build_converter()
    start = time.perf_counter()
    result = converter.convert(pdf_path)
    elapsed = time.perf_counter() - start

    tables = result.document.tables
    logger.info(
        "docling: %d tables in %.1fs (%.2fs per page)", len(tables), elapsed, elapsed / n_pages
    )

    for table in tables:
        markdown = table.export_to_markdown(doc=result.document)
        if PROBE_TEXT in markdown.lower():
            logger.info("probe table found: docling page_no=%d", table.prov[0].page_no)
            print(markdown[:1500])
            break
    else:
        logger.warning("probe table not found in any Docling table")


SAMPLE_PAGES = (41, 60)


def time_docling_sample(pdf_path: Path) -> None:
    """Time ACCURATE vs FAST table mode on a table-heavy page range."""
    first, last = SAMPLE_PAGES
    n_pages = last - first + 1
    for fast in (False, True):
        converter = build_converter(fast=fast)
        start = time.perf_counter()
        result = converter.convert(pdf_path, page_range=SAMPLE_PAGES)
        elapsed = time.perf_counter() - start
        logger.info(
            "docling %s: %d tables, %.2fs per page",
            "FAST" if fast else "ACCURATE",
            len(result.document.tables),
            elapsed / n_pages,
        )


def compare_modes(pdf_path: Path) -> None:
    """Convert the sample pages in both modes and diff the tables' Markdown."""
    tables: dict[bool, list[tuple[int, str]]] = {}
    for fast in (False, True):
        result = build_converter(fast=fast).convert(pdf_path, page_range=SAMPLE_PAGES)
        tables[fast] = [
            (t.prov[0].page_no, t.export_to_markdown(doc=result.document))
            for t in result.document.tables
        ]

    accurate, fast_tables = tables[False], tables[True]
    identical = 0
    for (page, acc_md), (_, fast_md) in zip(accurate, fast_tables, strict=True):
        if acc_md == fast_md:
            identical += 1
            continue
        print(f"--- page_no {page}: ACCURATE vs FAST differ ---")
        diff = difflib.unified_diff(
            acc_md.splitlines(), fast_md.splitlines(), "accurate", "fast", lineterm=""
        )
        print("\n".join(diff))
    logger.info("identical tables: %d of %d", identical, len(accurate))


def main() -> None:
    """Time both parsers on one filing (default 3M_2018_10K) and report peak memory."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    args = [arg for arg in sys.argv[1:] if not arg.startswith("--")]
    doc_name = args[0] if args else DEFAULT_DOC
    pdf_path = get_settings().data_dir / "raw" / "pdfs" / f"{doc_name}.pdf"

    n_pages = time_pymupdf(pdf_path)

    if "--compare" in sys.argv:
        compare_modes(pdf_path)
    elif "--sample" in sys.argv:
        time_docling_sample(pdf_path)
    else:
        time_docling(pdf_path, n_pages)

    peak_mb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
    logger.info("peak memory: %.0f MB", peak_mb)


if __name__ == "__main__":
    main()
