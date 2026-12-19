"""Unit tests for finrag.indexing.build helpers."""

from finrag.indexing.build import embedding_text, sync_plan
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


def chunk_with_id(chunk_id: str) -> Chunk:
    return CHUNK.model_copy(update={"chunk_id": chunk_id})


def test_sync_plan_indexes_missing_and_finds_stale() -> None:
    chunks = [chunk_with_id("a"), chunk_with_id("b"), chunk_with_id("c")]

    to_index, stale = sync_plan(chunks, stored={"a", "old"})

    assert [c.chunk_id for c in to_index] == ["b", "c"]
    assert stale == {"old"}


def test_sync_plan_nothing_to_do_when_in_sync() -> None:
    chunks = [chunk_with_id("a")]

    assert sync_plan(chunks, stored={"a"}) == ([], set())
