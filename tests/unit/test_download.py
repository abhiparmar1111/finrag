"""Unit tests for finrag.evaluation.download (no network: httpx.MockTransport)."""

from pathlib import Path

import httpx
import pytest

from finrag.evaluation.download import (
    BASE_URL,
    download_file,
    is_pdf,
    pdf_url,
    required_doc_names,
)
from finrag.evaluation.financebench import load_questions

FIXTURE = Path(__file__).parent.parent / "fixtures" / "financebench_sample.jsonl"
URL = "https://example.com/doc.pdf"


def test_required_doc_names_deduplicates_and_sorts() -> None:
    questions = load_questions(FIXTURE)
    other = questions[0].model_copy(update={"doc_name": "ZETA_2021_10K"})

    names = required_doc_names([other, *questions])

    assert names == ["ACME_2022_10K", "ZETA_2021_10K"]


def test_pdf_url_escapes_special_characters() -> None:
    assert pdf_url("A B&C") == f"{BASE_URL}/pdfs/A%20B%26C.pdf"


def test_download_file_writes_content_atomically(tmp_path: Path) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=b"%PDF-1.7 fake")

    dest = tmp_path / "pdfs" / "doc.pdf"
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        downloaded = download_file(client, URL, dest)

    assert downloaded is True
    assert dest.read_bytes() == b"%PDF-1.7 fake"
    assert not dest.with_name("doc.pdf.part").exists()


def test_download_file_skips_existing_file(tmp_path: Path) -> None:
    requested: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requested.append(str(request.url))
        return httpx.Response(200, content=b"new content")

    dest = tmp_path / "doc.pdf"
    dest.write_bytes(b"%PDF existing")
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        downloaded = download_file(client, URL, dest)

    assert downloaded is False
    assert requested == []
    assert dest.read_bytes() == b"%PDF existing"


def test_download_file_raises_on_http_error(tmp_path: Path) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(404, content=b"404: Not Found")

    dest = tmp_path / "doc.pdf"
    with (
        httpx.Client(transport=httpx.MockTransport(handler)) as client,
        pytest.raises(httpx.HTTPStatusError),
    ):
        download_file(client, URL, dest)

    assert not dest.exists()
    assert not dest.with_name("doc.pdf.part").exists()


@pytest.mark.parametrize(
    ("content", "expected"),
    [
        (b"%PDF-1.7\n...", True),
        (b"version https://git-lfs.github.com/spec/v1\noid sha256:abc", False),
        (b"<html>404</html>", False),
        (b"", False),
    ],
)
def test_is_pdf(tmp_path: Path, content: bytes, expected: bool) -> None:
    path = tmp_path / "file.pdf"
    path.write_bytes(content)

    assert is_pdf(path) is expected
