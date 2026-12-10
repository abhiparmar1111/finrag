"""Unit tests for the Docling-free helpers in finrag.ingest.pdf_tables."""

from pathlib import Path

import pytest
from pydantic import ValidationError

from finrag.ingest.pdf_tables import combine, page_batches, pending, to_block
from finrag.jsonl import write_jsonl


def test_to_block_converts_page_and_scores_overlap() -> None:
    pages = [{"cover"}, {"revenue", "100", "costs"}]

    block = to_block(
        "ACME", 0, page_no=2, markdown="| Revenue | 100 |", n_rows=1, n_cols=2, pages=pages
    )

    assert block.page == 1
    assert block.page_overlap == pytest.approx(1.0)


def test_to_block_out_of_range_page_scores_zero() -> None:
    block = to_block("ACME", 0, page_no=9, markdown="| a |", n_rows=1, n_cols=1, pages=[{"a"}])

    assert block.page_overlap == 0.0


def test_to_block_rejects_double_conversion() -> None:
    with pytest.raises(ValidationError):
        to_block("ACME", 0, page_no=0, markdown="| a |", n_rows=1, n_cols=1, pages=[{"a"}])


def test_pending_skips_filings_with_a_file(tmp_path: Path) -> None:
    out_dir = tmp_path / "tables"
    write_jsonl(out_dir / "A.jsonl", [])

    todo = pending([Path("A.pdf"), Path("B.pdf")], out_dir)

    assert todo == [Path("B.pdf")]


def test_combine_includes_zero_table_filings(tmp_path: Path) -> None:
    out_dir = tmp_path / "tables"
    block = to_block("A", 0, page_no=1, markdown="| x |", n_rows=1, n_cols=1, pages=[{"x"}])
    write_jsonl(out_dir / "A.jsonl", [block])
    write_jsonl(out_dir / "B.jsonl", [])

    blocks = combine(out_dir, tmp_path / "tables.jsonl")

    assert blocks == [block]
    assert (out_dir / "B.jsonl").exists()


@pytest.mark.parametrize(
    ("n_pages", "expected"),
    [
        (120, [(1, 50), (51, 100), (101, 120)]),
        (50, [(1, 50)]),
        (1, [(1, 1)]),
        (0, []),
    ],
)
def test_page_batches_cover_every_page_once(n_pages: int, expected: list[tuple[int, int]]) -> None:
    assert page_batches(n_pages, size=50) == expected


def test_combine_drops_empty_tables(tmp_path: Path) -> None:
    out_dir = tmp_path / "tables"
    real = to_block("A", 0, page_no=1, markdown="| x |", n_rows=1, n_cols=1, pages=[{"x"}])
    empty = to_block("A", 1, page_no=1, markdown="", n_rows=0, n_cols=0, pages=[{"x"}])
    write_jsonl(out_dir / "A.jsonl", [real, empty])

    assert combine(out_dir, tmp_path / "tables.jsonl") == [real]
