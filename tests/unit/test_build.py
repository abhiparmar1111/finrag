"""Unit tests for finrag.indexing.build helpers."""

from finrag.indexing.build import embedding_text
from finrag.schemas import Chunk

CHUNK = Chunk(
    chunk_id="x",
    doc_name="3M_2018_10K",
    company="3M",
    page=59,
    kind="table",
    text="| Capex | (1,577) |",
    n_tokens=8,
)


def test_embedding_text_adds_filing_header() -> None:
    assert embedding_text(CHUNK, with_header=True) == "3M | 3M 2018 10K\n| Capex | (1,577) |"


def test_embedding_text_without_header_is_the_chunk() -> None:
    assert embedding_text(CHUNK, with_header=False) == CHUNK.text
