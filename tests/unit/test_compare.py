from argparse import ArgumentTypeError

import pytest

from finrag.evaluation.compare import (
    compare_rows,
    group_metrics,
    parse_pair,
)


def test_comparison_counts_wins_and_losses() -> None:
    rows = []

    values = {
        "q1": (1.0, 0.0),
        "q2": (1.0, 0.0),
        "q3": (0.0, 1.0),
    }

    for question_id, (dense, bm25) in values.items():
        for setup, recall in (
            ("dense", dense),
            ("bm25", bm25),
        ):
            rows.append(
                {
                    "question_id": question_id,
                    "scope": "all",
                    "setup": setup,
                    "recall_at_5": str(recall),
                    "mrr_at_10": str(recall),
                }
            )

    groups = group_metrics(rows)

    comparisons = compare_rows(
        groups,
        pairs=(("dense", "bm25"),),
        scopes=("all",),
    )

    recall = next(result for result in comparisons if result.metric == "recall_at_5")

    assert recall.result.diff == pytest.approx(1 / 3)
    assert recall.result.wins == 2
    assert recall.result.losses == 1

    assert len(comparisons) == 2


def test_parse_pair_valid_input() -> None:
    assert parse_pair("a:b") == ("a", "b")


def test_parse_pair_invalid_input() -> None:
    with pytest.raises(ArgumentTypeError):
        parse_pair("ab")
