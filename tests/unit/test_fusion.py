"""Unit tests for reciprocal rank fusion."""

import pytest

from finrag.retrieval.fusion import reciprocal_rank_fusion as rrf


def ids(fused: list[tuple[str, float]]) -> list[str]:
    return [item_id for item_id, _ in fused]


def test_single_list_keeps_its_order() -> None:
    assert ids(rrf([["a", "b", "c"]])) == ["a", "b", "c"]


def test_item_in_both_lists_wins() -> None:
    assert ids(rrf([["x", "y"], ["y", "z"]]))[0] == "y"


def test_scores_follow_the_formula() -> None:
    scores = dict(rrf([["x", "y"], ["y", "z"]], k=60))

    assert scores["y"] == pytest.approx(1 / 62 + 1 / 61)
    assert scores["x"] == pytest.approx(1 / 61)
    assert scores["z"] == pytest.approx(1 / 62)


def test_ties_are_broken_by_id() -> None:
    assert ids(rrf([["q"], ["p"]])) == ["p", "q"]


def test_duplicate_in_one_list_counts_once() -> None:
    scores = dict(rrf([["a", "b", "a"]]))

    assert scores["a"] == pytest.approx(1 / 61)


def test_small_k_favours_top_ranks_large_k_favours_agreement() -> None:
    lists = [["a", "b", "c", "d", "e", "f", "g", "h", "i", "j"], ["x", "y", "z", "c"]]

    assert ids(rrf(lists, k=1))[0] == "a"
    assert ids(rrf(lists, k=60))[0] == "c"


@pytest.mark.parametrize("rankings", [[], [[]], [[], []]])
def test_empty_input_gives_empty_output(rankings: list[list[str]]) -> None:
    assert rrf(rankings) == []


@pytest.mark.parametrize("bad_k", [0, -5])
def test_invalid_k_rejected(bad_k: int) -> None:
    with pytest.raises(ValueError):
        rrf([["a"]], k=bad_k)
