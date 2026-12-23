import csv
from argparse import ArgumentTypeError
from pathlib import Path

import pytest

from finrag.evaluation import compare
from finrag.evaluation.compare import compare_rows, group_metrics, parse_pair

VALUES = {"q1": (1.0, 0.0), "q2": (1.0, 0.0), "q3": (0.0, 1.0)}  # (dense, bm25)


def fake_rows(scopes: tuple[str, ...] = ("all",)) -> list[dict[str, str]]:
    """Per-question rows for dense and bm25 with the same value for both metrics."""
    return [
        {
            "question_id": qid,
            "scope": scope,
            "setup": setup,
            "recall_at_5": str(value),
            "mrr_at_10": str(value),
        }
        for scope in scopes
        for qid, (dense, bm25) in VALUES.items()
        for setup, value in (("dense", dense), ("bm25", bm25))
    ]


def write_fake_run(results_dir: Path, run: str) -> None:
    """The two files compare.main reads: the per-question CSV and the run's Markdown header."""
    rows = fake_rows(scopes=("all", "single"))
    with (results_dir / f"retrieval_{run}_per_question.csv").open(
        "w", newline="", encoding="utf-8"
    ) as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    (results_dir / f"retrieval_{run}.md").write_text(
        "Commit `abc1234`; test run\n", encoding="utf-8"
    )


def test_comparison_counts_wins_and_losses() -> None:
    comparisons = compare_rows(
        group_metrics(fake_rows()), pairs=(("dense", "bm25"),), scopes=("all",)
    )

    recall = next(row for row in comparisons if row.metric == "recall_at_5")
    assert recall.result.diff == pytest.approx(1 / 3)
    assert (recall.result.wins, recall.result.losses) == (2, 1)
    assert len(comparisons) == 2


def test_parse_pair_valid_input() -> None:
    assert parse_pair("a:b") == ("a", "b")


def test_parse_pair_invalid_input() -> None:
    with pytest.raises(ArgumentTypeError):
        parse_pair("ab")


def test_cli_accepts_run_and_pairs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(compare, "RESULTS_DIR", tmp_path)
    monkeypatch.setattr(compare, "git_revision", lambda: "def5678")
    write_fake_run(tmp_path, "t")

    compare.main(["--run", "t", "--pairs", "dense:bm25"])

    text = (tmp_path / "retrieval_t_comparisons.md").read_text(encoding="utf-8")
    assert "Data from commit `abc1234`; comparisons computed at `def5678`" in text
    assert "| all | dense - bm25 |" in text and "| single | dense - bm25 |" in text
