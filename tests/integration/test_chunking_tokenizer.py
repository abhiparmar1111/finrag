"""Integration tests that need the real tokenizer (downloaded once from Hugging Face)."""

import pytest

from finrag.ingest.chunking import chunk_page, load_tokenizer
from finrag.schemas import PageText

pytestmark = pytest.mark.integration


def test_chunk_page_respects_limit_and_keeps_original_text() -> None:
    tokenizer = load_tokenizer("BAAI/bge-small-en-v1.5")
    text = " ".join(f"Revenue{i} grew" for i in range(600))
    page = PageText(doc_name="ACME", page=3, text=text)

    chunks = chunk_page(page, "Acme", tokenizer, size=100, overlap=20)

    assert len(chunks) > 1
    assert all(chunk.n_tokens <= 100 for chunk in chunks)
    assert all(chunk.text in text for chunk in chunks)
    assert {chunk.page for chunk in chunks} == {3}
