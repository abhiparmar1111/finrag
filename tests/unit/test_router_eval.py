"""Unit tests for the router evaluation."""

import pytest

from finrag.evaluation.router_eval import RouterMetrics, calculate_metrics


def row(question: str, numeric: str) -> dict[str, str]:
    return {"question_id": question, "split": "tune", "question": question, "numeric": numeric}


def test_calculate_metrics_counts_each_outcome() -> None:
    rows = [row("tp", "1"), row("fp", "0"), row("tn", "0"), row("fn", "1")]

    metrics = calculate_metrics(rows, classify=lambda q: q in {"tp", "fp"})

    assert metrics == RouterMetrics(tp=1, fp=1, tn=1, fn=1)
    assert metrics.precision == pytest.approx(0.5)
    assert metrics.recall == pytest.approx(0.5)


def test_empty_predictions_give_zero_not_division_error() -> None:
    assert RouterMetrics(tp=0, fp=0, tn=3, fn=0).precision == 0.0
