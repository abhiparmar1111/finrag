"""Download FinanceBench questions, document metadata and the PDFs the questions use."""

import logging
from pathlib import Path
from urllib.parse import quote

import httpx

from finrag.evaluation.financebench import Question, load_questions
from finrag.settings import get_settings

logger = logging.getLogger(__name__)

BASE_URL = "https://raw.githubusercontent.com/patronus-ai/financebench/main"
QUESTIONS_FILE = "financebench_open_source.jsonl"
DOCUMENTS_FILE = "financebench_document_information.jsonl"
PDF_MAGIC = b"%PDF"
TIMEOUT = httpx.Timeout(60.0, connect=10.0)


def required_doc_names(questions: list[Question]) -> list[str]:
    """Unique filing names the questions refer to, sorted for a stable order."""
    return sorted({q.doc_name for q in questions})


def pdf_url(doc_name: str) -> str:
    """Raw GitHub URL of one FinanceBench PDF."""
    return f"{BASE_URL}/pdfs/{quote(doc_name)}.pdf"


def download_file(client: httpx.Client, url: str, dest: Path) -> bool:
    """Stream `url` to `dest` unless it already exists. Return True if a download happened."""
    if dest.exists() and dest.stat().st_size > 0:
        return False

    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(dest.name + ".part")
    with client.stream("GET", url) as response:
        response.raise_for_status()
        with tmp.open("wb") as file:
            for chunk in response.iter_bytes():
                file.write(chunk)
    tmp.replace(dest)
    return True


def is_pdf(path: Path) -> bool:
    """True if the file starts with the PDF magic bytes."""
    with path.open("rb") as file:
        return file.read(len(PDF_MAGIC)) == PDF_MAGIC


def main() -> None:
    """Download the JSONL files and every PDF the questions need, skipping what exists."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    settings = get_settings()
    raw_dir = settings.data_dir / "raw" / "financebench"
    pdf_dir = settings.data_dir / "raw" / "pdfs"

    transport = httpx.HTTPTransport(retries=3)
    with httpx.Client(transport=transport, timeout=TIMEOUT, follow_redirects=True) as client:
        for name in (QUESTIONS_FILE, DOCUMENTS_FILE):
            download_file(client, f"{BASE_URL}/data/{name}", raw_dir / name)

        questions = load_questions(raw_dir / QUESTIONS_FILE)
        doc_names = required_doc_names(questions)

        downloaded = 0
        for i, doc_name in enumerate(doc_names, start=1):
            dest = pdf_dir / f"{doc_name}.pdf"
            if download_file(client, pdf_url(doc_name), dest):
                downloaded += 1
                logger.info("[%d/%d] downloaded %s", i, len(doc_names), doc_name)
            if not is_pdf(dest):
                raise RuntimeError(f"{dest} is not a PDF; it may be a Git LFS pointer")

    logger.info(
        "done: %d PDFs required, %d downloaded, %d already present",
        len(doc_names),
        downloaded,
        len(doc_names) - downloaded,
    )


if __name__ == "__main__":
    main()
