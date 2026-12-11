"""Unit tests for finrag.ingest.chunking (window arithmetic and IDs; no tokenizer download)."""

import pytest

from finrag.ingest.chunking import compact_markdown, make_chunk_id, split_table_rows, token_windows


@pytest.mark.parametrize(
    ("n_tokens", "size", "overlap", "expected"),
    [
        (0, 4, 1, []),
        (3, 4, 1, [(0, 3)]),
        (4, 4, 1, [(0, 4)]),
        (10, 4, 1, [(0, 4), (3, 7), (6, 10)]),
        (10, 4, 0, [(0, 4), (4, 8), (6, 10)]),
        (5, 4, 1, [(0, 4), (1, 5)]),
    ],
)
def test_token_windows(
    n_tokens: int, size: int, overlap: int, expected: list[tuple[int, int]]
) -> None:
    assert token_windows(n_tokens, size, overlap) == expected


@pytest.mark.parametrize(("size", "overlap"), [(4, 4), (4, 5), (4, -1)])
def test_token_windows_rejects_bad_overlap(size: int, overlap: int) -> None:
    with pytest.raises(ValueError):
        token_windows(10, size, overlap)


def test_chunk_id_is_stable_and_distinct() -> None:
    first = make_chunk_id("ACME", "text", 3, 0)

    assert first == make_chunk_id("ACME", "text", 3, 0)
    assert first != make_chunk_id("ACME", "text", 3, 1)
    assert make_chunk_id("A1", "text", 23, 0) != make_chunk_id("A12", "text", 3, 0)


def word_count(text: str) -> int:
    return len(text.split())


TABLE = "\n".join(["| Item | 2018 |", "|---|---|"] + [f"| row{i} | {i} |" for i in range(10)])


def test_small_table_stays_whole() -> None:
    assert split_table_rows(TABLE, max_tokens=1000, count=word_count) == [TABLE]


def test_long_table_split_repeats_header_and_keeps_every_row_once() -> None:
    pieces = split_table_rows(TABLE, max_tokens=30, count=word_count)

    assert len(pieces) > 1
    assert all(p.splitlines()[:2] == ["| Item | 2018 |", "|---|---|"] for p in pieces)
    rows = [line for p in pieces for line in p.splitlines()[2:]]
    assert rows == TABLE.splitlines()[2:]
    assert all(word_count(p) <= 30 for p in pieces)


def test_oversized_single_row_is_its_own_piece() -> None:
    big_row = "| " + "word " * 50 + "| 1 |"
    table = "\n".join(["| A | B |", "|---|---|", "| a | 1 |", big_row, "| c | 3 |"])

    pieces = split_table_rows(table, max_tokens=20, count=word_count)

    assert any(big_row in p for p in pieces)
    assert sum(big_row in p for p in pieces) == 1


def test_compact_markdown_removes_padding_keeps_cells() -> None:
    padded = "| Item      | 2018    |\n|-----------|---------|\n| Capex     | (1,577) |"

    assert compact_markdown(padded) == "| Item | 2018 |\n|---|---|\n| Capex | (1,577) |"
