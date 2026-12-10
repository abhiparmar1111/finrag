"""Extract the plain text of every PDF page with PyMuPDF."""

import logging
import time
from pathlib import Path

import pymupdf

from finrag.jsonl import append_jsonl
from finrag.schemas import PageText
from finrag.settings import get_settings

logger = logging.getLogger(__name__)


def extract_pages(pdf_path: Path) -> list[PageText]:
    """Every page of one PDF, in order, with 0-based page numbers (ADR 0001)."""
    doc_name = pdf_path.stem
    with pymupdf.open(pdf_path) as doc:
        return [
            PageText(doc_name=doc_name, page=index, text=page.get_text().strip())
            for index, page in enumerate(doc)
        ]


def write_pages(pdf_paths: list[Path], output: Path) -> tuple[int, int]:
    """Extract every PDF into `output` (replaced atomically). Return (pages, empty pages)."""
    tmp = output.with_name(output.name + ".part")
    tmp.unlink(missing_ok=True)
    n_pages = n_empty = 0
    for pdf_path in pdf_paths:
        pages = extract_pages(pdf_path)
        append_jsonl(tmp, pages)
        n_pages += len(pages)
        n_empty += sum(not page.text for page in pages)
    tmp.replace(output)
    return n_pages, n_empty


def main() -> None:
    """Extract page text from every downloaded PDF into data/processed/pages.jsonl."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    settings = get_settings()
    pdf_paths = sorted((settings.data_dir / "raw" / "pdfs").glob("*.pdf"))
    if not pdf_paths:
        raise RuntimeError("no PDFs found; run `python -m finrag.evaluation.download` first")
    output = settings.data_dir / "processed" / "pages.jsonl"
    output.parent.mkdir(parents=True, exist_ok=True)

    start = time.perf_counter()
    n_pages, n_empty = write_pages(pdf_paths, output)
    logger.info(
        "wrote %s: %d filings, %d pages (%d empty) in %.1fs",
        output,
        len(pdf_paths),
        n_pages,
        n_empty,
        time.perf_counter() - start,
    )


if __name__ == "__main__":
    main()
