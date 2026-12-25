"""Unit tests for scoring and summarising evaluation rows."""

from pathlib import Path

import pytest

import finrag.evaluation.retrieval_eval as retrieval_eval
from finrag.evaluation.financebench import Evidence, Question
from finrag.evaluation.retrieval_eval import EvalRow, p95, score, summarize, write_results
from finrag.retrieval.pipeline import RetrievalResult
from finrag.schemas import Chunk, SearchHit


def hit(page: int) -> SearchHit:
    chunk = Chunk(
        chunk_id=f"c{page}",
        doc_name="D",
        company="C",
        page=page,
        kind="text",
        text="t",
        n_tokens=12,
    )
    return SearchHit(chunk=chunk, score=1.0)


QUESTION = Question(
    financebench_id="q1",
    question="?",
    answer="a",
    question_type="metrics-generated",
    company="C",
    doc_name="D",
    evidence=(
        Evidence(
            evidence_text="e",
            doc_name="D",
            evidence_page_num=3,
            evidence_text_full_page="e",
        ),
    ),
)


def test_score_uses_deduplicated_pages_and_pool() -> None:
    result = RetrievalResult(
        hits=[hit(1), hit(1), hit(2), hit(3)],
        candidates=[hit(3), hit(1)],
        timings_ms={"total": 12.5},
    )

    row = score(QUESTION, "single", "hybrid", result, numeric=True)

    assert row.mrr_at_10 == pytest.approx(1 / 3)
    assert row.recall_at_5 == 1.0
    assert row.pool_recall == 1.0
    assert row.top_pages == "D:1;D:2;D:3"
    assert row.routed is False
    assert row.numeric is True


def test_p95_nearest_rank() -> None:
    assert p95([float(v) for v in range(1, 21)]) == 19.0


def test_summarize_groups_by_scope_and_setup() -> None:
    def row(setup: str, recall: float) -> EvalRow:
        return EvalRow(
            "q",
            "t",
            "single",
            setup,
            recall,
            recall,
            recall,
            recall,
            10.0,
            "",
            False,
            False,
        )

    summary = summarize([row("bm25", 1.0), row("bm25", 0.0), row("dense", 1.0)])

    assert [(s["setup"], s["n"], s["recall@5"]) for s in summary] == [
        ("bm25", 2, 0.5),
        ("dense", 1, 1.0),
    ]
    assert all(s["routed"] == 0.0 for s in summary)


def test_write_results_records_given_revision(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(retrieval_eval, "RESULTS_DIR", tmp_path)

    rows = [
        EvalRow(
            "q",
            "t",
            "single",
            "bm25",
            1.0,
            1.0,
            1.0,
            1.0,
            10.0,
            "D:1",
            False,
            False,
        )
    ]

    summary = summarize(rows)

    path = write_results(
        "tune_test",
        rows,
        summary,
        summary,
        "abc1234",
        reranker_model="model-x",
        candidates="30",
    )

    text = path.read_text(encoding="utf-8")
    assert text.count("| Scope | Setup |") == 2

    assert "Commit `abc1234`" in text
    assert text.rstrip().endswith("| 10 | 10 |")
    assert (tmp_path / "retrieval_tune_test_per_question.csv").exists()
    assert (tmp_path / "retrieval_tune_test_summary.csv").exists()
    assert (tmp_path / "retrieval_tune_test_summary_numeric.csv").exists()
    assert "Reranker `model-x`; candidate pool 30." in text
    assert "| Scope | Setup | Recall@5 |" in text
    assert "Routed" in text
    assert "## All questions" in text
    assert "## Numeric questions" in text
    assert "| --- | --- |" in text
