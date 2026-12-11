"""Unit tests for finrag.ingest.chunking (window arithmetic and IDs; no tokenizer download)."""

import pytest

from finrag.ingest.chunking import make_chunk_id, token_windows


@pytest.mark.parametrize(
    ("n_tokens", "size", "overlap", "expected"),
    [
        (0, 4, 1, []),
        (3, 4, 1, [(0, 3)]),
        (4, 4, 1, [(0, 4)]),
        (10, 4, 1, [(0, 4), (3, 7), (6, 10)]),
        (10, 4, 0, [(0, 4), (4, 8), (8, 10)]),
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
