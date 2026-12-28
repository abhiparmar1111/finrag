from pathlib import Path

import pytest

from finrag.evaluation import compare
from finrag.evaluation.compare import against_rows


def _row(setup: str, qid: str, recall: float, scope: str = "single") -> dict[str, str]:
    return {
        "scope": scope,
        "setup": setup,
        "question_id": qid,
        "recall_at_5": str(recall),
        "mrr_at_10": str(recall),
        "numeric": "True",
    }


def test_against_rows_pairs_each_shared_setup_with_the_other_run() -> None:
    ours = [_row("dense", "q1", 1.0), _row("bm25", "q1", 0.0)]
    theirs = [_row("dense", "q1", 0.0), _row("hybrid", "q1", 1.0)]

    rows, pairs = against_rows(ours, theirs, "tune_v1")

    assert pairs == (("dense", "dense@tune_v1"),)
    assert {r["setup"] for r in rows} == {"dense", "bm25", "dense@tune_v1", "hybrid@tune_v1"}
    with pytest.raises(ValueError, match="no setup is in both runs"):
        against_rows([_row("bm25", "q1", 0.0)], theirs, "tune_v1")


def test_cli_against_writes_a_versus_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(compare, "RESULTS_DIR", tmp_path)
    monkeypatch.setattr(compare, "git_revision", lambda: "now123")
    for run, recall in (("tune_v2", 1.0), ("tune_v1", 0.0)):
        rows = [
            _row("dense", f"q{i}", recall, scope) for i in range(5) for scope in ("all", "single")
        ]
        header = "scope,setup,question_id,recall_at_5,mrr_at_10,numeric\n"
        body = "".join(",".join(r.values()) + "\n" for r in rows)
        (tmp_path / f"retrieval_{run}_per_question.csv").write_text(header + body)
        (tmp_path / f"retrieval_{run}.md").write_text(f"Commit `{run}c`\n")

    compare.main(["--run", "tune_v2", "--against", "tune_v1"])

    text = (tmp_path / "retrieval_tune_v2_vs_tune_v1_comparisons.md").read_text()
    assert "tune_v2 vs tune_v1" in text
    assert "`tune_v2c` vs `tune_v1c`" in text
    assert "| single | dense - dense@tune_v1 | recall_at_5 | +1.0000 |" in text
