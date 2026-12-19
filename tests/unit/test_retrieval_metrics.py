"""Unit tests for the page-level retrieval metrics."""

import pytest

from finrag.evaluation.retrieval_metrics import recall_at_k, reciprocal_rank, unique_pages

A, B, C, D = ("doc", 1), ("doc", 2), ("doc", 3), ("doc", 4)


def test_unique_pages_keeps_first_position() -> None:
    assert unique_pages([A, B, A, C, B, D]) == [A, B, C, D]


@pytest.mark.parametrize(
    ("ranked", "gold", "k", "expected"),
    [
        ([A, B, C], {B}, 5, 1.0),
        ([A, B, C], {C}, 2, 0.0),
        ([A, B, C], {A, D}, 5, 0.5),
        ([A, B, C], {A, B, C}, 2, 2 / 3),
    ],
)
def test_recall_at_k(
    ranked: list[tuple[str, int]], gold: set[tuple[str, int]], k: int, expected: float
) -> None:
    assert recall_at_k(ranked, gold, k) == pytest.approx(expected)


@pytest.mark.parametrize(
    ("ranked", "gold", "expected"),
    [([B, A], {A}, 0.5), ([A], {A}, 1.0), ([B, C], {A}, 0.0), ([B, C, D, A], {A}, 0.25)],
)
def test_reciprocal_rank(
    ranked: list[tuple[str, int]], gold: set[tuple[str, int]], expected: float
) -> None:
    assert reciprocal_rank(ranked, gold, k=10) == pytest.approx(expected)


def test_reciprocal_rank_respects_cutoff() -> None:
    assert reciprocal_rank([B, C, A], {A}, k=2) == 0.0


def test_recall_rejects_empty_gold() -> None:
    with pytest.raises(ValueError):
        recall_at_k([A], set(), 5)
