"""Parse every table with Docling into page-numbered Markdown, one atomic file per filing."""

import logging
import time
from pathlib import Path
from typing import TYPE_CHECKING

import pymupdf

from finrag.jsonl import read_jsonl, write_jsonl
from finrag.schemas import TableBlock
from finrag.settings import get_settings
from finrag.text import overlap, tokenize

if TYPE_CHECKING:
    from docling.document_converter import DocumentConverter

logger = logging.getLogger(__name__)

LOW_OVERLAP = 0.5

BATCH_PAGE = 50


def page_batches(n_pages: int, size: int = BATCH_PAGE) -> list[tuple[int, int]]:
    """1-based inclusive page ranges covering pages 1..n_pages (Docling's page_range form)."""
    return [(start, min(start + size - 1, n_pages)) for start in range(1, n_pages + 1, size)]


def build_converter(fast: bool = False) -> "DocumentConverter":
    """Docling with TableFormer and OCR off. Production uses ACCURATE (ADR 0003);
    `fast=True` exists only for timing experiments."""
    from docling.datamodel.base_models import InputFormat
    from docling.datamodel.pipeline_options import (
        PdfPipelineOptions,
        TableFormerMode,
        TableStructureOptions,
    )
    from docling.document_converter import DocumentConverter, PdfFormatOption

    mode = TableFormerMode.FAST if fast else TableFormerMode.ACCURATE
    options = PdfPipelineOptions(
        do_ocr=False,
        do_table_structure=True,
        table_structure_options=TableStructureOptions(mode=mode),
    )
    return DocumentConverter(
        format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=options)}
    )


def page_tokens(pdf_path: Path) -> list[set[str]]:
    """PyMuPDF token set for every page, indexed 0-based (ADR 0001)."""
    with pymupdf.open(pdf_path) as doc:
        return [tokenize(page.get_text()) for page in doc]


def to_block(
    doc_name: str,
    table_index: int,
    page_no: int,
    markdown: str,
    n_rows: int,
    n_cols: int,
    pages: list[set[str]],
) -> TableBlock:
    """Build a TableBlock from Docling's 1-based `page_no` (ADR 0002) and score it
    against PyMuPDF's text on that page."""
    page = page_no - 1
    score = overlap(tokenize(markdown), pages[page]) if 0 <= page < len(pages) else 0.0
    return TableBlock(
        doc_name=doc_name,
        page=page,
        table_index=table_index,
        markdown=markdown,
        n_rows=n_rows,
        n_cols=n_cols,
        page_overlap=score,
    )


def pending(pdf_paths: list[Path], out_dir: Path) -> list[Path]:
    """PDFs whose per-filing table file does not exist yet."""
    return [pdf for pdf in pdf_paths if not (out_dir / f"{pdf.stem}.jsonl").exists()]


def combine(out_dir: Path, output: Path) -> list[TableBlock]:
    """Concatenate every per-filing file, in name order, into `output` (atomic).dropping
    tables Docling detected but extracted no cells from."""
    blocks = [
        block for path in sorted(out_dir.glob("*.jsonl")) for block in read_jsonl(path, TableBlock)
    ]
    kept = [block for block in blocks if block.markdown.strip()]
    if dropped := len(blocks) - len(kept):
        logger.info("dropped %d empty tables (detected, but no cells etracted)", dropped)
    write_jsonl(output, kept)
    return kept


def parse_tables(pdf_path: Path, converter: "DocumentConverter") -> list[TableBlock]:
    """All tables in one PDF, converted in page batches so memory stays bounded."""
    pages = page_tokens(pdf_path)
    blocks: list[TableBlock] = []
    for first, last in page_batches(len(pages)):
        result = converter.convert(pdf_path, page_range=(first, last))
        for table in result.document.tables:
            if not table.prov:
                logger.warning(
                    "%s: a table on pages %d-%d has no page; skipped", pdf_path.stem, first, last
                )
                continue
            blocks.append(
                to_block(
                    doc_name=pdf_path.stem,
                    table_index=len(blocks),
                    page_no=table.prov[0].page_no,
                    markdown=table.export_to_markdown(doc=result.document),
                    n_rows=table.data.num_rows,
                    n_cols=table.data.num_cols,
                    pages=pages,
                )
            )
    return blocks


def main() -> None:
    """Parse tables for every PDF not done yet, then combine them into tables.jsonl."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    for noisy in ("docling", "httpx", "huggingface_hub"):
        logging.getLogger(noisy).setLevel(logging.WARNING)

    settings = get_settings()
    pdf_paths = sorted((settings.data_dir / "raw" / "pdfs").glob("*.pdf"))
    out_dir = settings.data_dir / "processed" / "tables"
    todo = pending(pdf_paths, out_dir)
    logger.info("%d of %d filings left to parse", len(todo), len(pdf_paths))

    if todo:
        converter = build_converter()
        for i, pdf_path in enumerate(todo, start=1):
            start = time.perf_counter()
            blocks = parse_tables(pdf_path, converter)
            write_jsonl(out_dir / f"{pdf_path.stem}.jsonl", blocks)
            low = sum(block.page_overlap < LOW_OVERLAP for block in blocks)
            logger.info(
                "[%d/%d] %s: %d tables, %d low-overlap, %.0fs",
                i,
                len(todo),
                pdf_path.stem,
                len(blocks),
                low,
                time.perf_counter() - start,
            )

    blocks = combine(out_dir, settings.data_dir / "processed" / "tables.jsonl")
    low = sum(block.page_overlap < LOW_OVERLAP for block in blocks)
    logger.info("tables.jsonl: %d tables; %d below overlap %.1f", len(blocks), low, LOW_OVERLAP)


if __name__ == "__main__":
    main()
