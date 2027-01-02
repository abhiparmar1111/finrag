"""The CI gate's comparison logic (the evaluation itself runs in the CI job)."""

from finrag.evaluation.ci_eval import regressions, report

BASELINE = {"dense_rerank": {"recall_at_5": 0.6, "mrr_at_10": 0.5}}


def test_equal_or_better_passes() -> None:
    assert regressions({"dense_rerank": {"recall_at_5": 0.6, "mrr_at_10": 0.55}}, BASELINE) == []


def test_mrr_within_tolerance_passes_but_any_recall_drop_fails() -> None:
    assert regressions({"dense_rerank": {"recall_at_5": 0.6, "mrr_at_10": 0.49}}, BASELINE) == []
    failures = regressions({"dense_rerank": {"recall_at_5": 0.5, "mrr_at_10": 0.47}}, BASELINE)
    assert failures == [
        "dense_rerank recall_at_5: 0.500 < baseline 0.600",
        "dense_rerank mrr_at_10: 0.470 < baseline 0.500",
    ]


def test_a_missing_setup_fails() -> None:
    assert regressions({}, BASELINE) == [
        "dense_rerank recall_at_5: missing (baseline 0.600)",
        "dense_rerank mrr_at_10: missing (baseline 0.500)",
    ]


def test_report_shows_changes() -> None:
    text = report({"dense_rerank": {"recall_at_5": 0.7, "mrr_at_10": 0.5}}, BASELINE)
    assert "| dense_rerank | recall_at_5 | 0.600 | 0.700 | +0.100 |" in text
