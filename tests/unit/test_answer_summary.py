"""Unit tests for the answer-accuracy summary."""

from pathlib import Path

import pytest

from finrag.evaluation.answer_eval import AnswerRecord, JudgementRecord, Verdict
from finrag.evaluation.answer_summary import (
    build_report,
    by_setup,
    changed_revisions,
    compare_accuracy,
    join,
    label_issue_ids,
    percentile,
    single_value,
    summarize_setup,
)


def answer(
    question_id: str,
    setup: str,
    *,
    refused: bool = False,
    numeric: bool = True,
    gold: bool = True,
    cached: bool = False,
    llm_ms: float = 1000.0,
    revision: str = "abc1234",
) -> AnswerRecord:
    return AnswerRecord(
        question_id=question_id,
        scope="single",
        setup=setup,
        k=8,
        split="report",
        model="openai/gpt-oss-120b",
        prompt_version="v2",
        revision=revision,
        numeric=numeric,
        question="Q?",
        reference="R",
        text="Not found in the filing." if refused else "A [1]",
        refused=refused,
        citations=[],
        invalid_citations=[],
        reformatted_citations=0,
        context_pages=[],
        evidence_in_context=gold,
        tokens=None if cached else 3000,
        cached=cached,
        retrieval_ms=100.0,
        llm_ms=llm_ms,
    )


def verdict_for(a: AnswerRecord, verdict: Verdict) -> JudgementRecord:
    return JudgementRecord(
        question_id=a.question_id,
        scope=a.scope,
        setup=a.setup,
        k=a.k,
        verdict=verdict,
        reason="r",
        judge_model="qwen/qwen3.8-27b",
        judge_version="v2",
    )


def test_join_requires_a_verdict_for_every_answer() -> None:
    a = answer("q1", "dense")
    with pytest.raises(ValueError, match="no verdict"):
        join([a], [])
    assert join([a], [verdict_for(a, "correct")])[0].correct


def test_rates_count_refusals_as_wrong_and_skip_judge_errors() -> None:
    answers = [
        answer("q1", "dense"),
        answer("q2", "dense", numeric=False),
        answer("q3", "dense", refused=True, gold=False),
        answer("q4", "dense", refused=True, gold=True),
        answer("q5", "dense"),
    ]
    given: list[Verdict] = ["correct", "correct", "refused", "refused", "judge_error"]
    rows = join(answers, [verdict_for(a, v) for a, v in zip(answers, given, strict=True)])

    s = summarize_setup("dense", rows)

    assert (s.n, s.judge_errors) == (5, 1)
    assert s.accuracy == pytest.approx(2 / 4)
    assert s.answered_accuracy == pytest.approx(2 / 2)
    assert s.numeric_accuracy == pytest.approx(1 / 3)
    assert s.refusal_rate == pytest.approx(2 / 5)
    assert (s.refused_with_gold, s.refused_without_gold) == (1, 1)


def test_llm_latency_uses_uncached_calls_only() -> None:
    answers = [
        answer("q1", "dense", llm_ms=2000.0),
        answer("q2", "dense", llm_ms=4000.0),
        answer("q3", "dense", cached=True, llm_ms=1.0),
    ]
    rows = join(answers, [verdict_for(a, "correct") for a in answers])

    assert summarize_setup("dense", rows).llm_p50_ms == pytest.approx(3000.0)
    assert percentile([], 50) is None
    assert percentile([7.0], 95) == 7.0


def test_paired_accuracy_uses_common_graded_questions() -> None:
    a_answers = [answer(f"q{i}", "a") for i in range(4)]
    b_answers = [answer(f"q{i}", "b") for i in range(4)]
    a_verdicts: list[Verdict] = ["correct", "correct", "correct", "judge_error"]
    b_verdicts: list[Verdict] = ["correct", "incorrect", "incorrect", "correct"]
    verdicts = [verdict_for(x, v) for x, v in zip(a_answers, a_verdicts, strict=True)]
    verdicts += [verdict_for(x, v) for x, v in zip(b_answers, b_verdicts, strict=True)]
    groups = by_setup(join(a_answers + b_answers, verdicts))

    (pair,) = compare_accuracy(groups, [("a", "b")])

    assert pair.n == 3  # q3 has a judge error for a
    assert pair.result.diff == pytest.approx(2 / 3)
    assert (pair.result.wins, pair.result.losses) == (2, 0)
    with pytest.raises(ValueError, match="no answers"):
        compare_accuracy(groups, [("a", "missing")])


def test_label_issue_ids_reads_the_table(tmp_path: Path) -> None:
    path = tmp_path / "issues.md"
    path.write_text(
        "# Issues\n\n| Question | Page |\n| --- | --- |\n"
        "| financebench_id_00080 | PAYPAL_2022_10K:60 |\n",
        encoding="utf-8",
    )
    assert label_issue_ids(path) == {"financebench_id_00080"}
    assert label_issue_ids(tmp_path / "missing.md") == set()


def test_mixed_runs_and_code_changes_are_caught() -> None:
    with pytest.raises(ValueError, match="several prompt versions"):
        single_value(["v1", "v2"], "prompt versions")
    assert changed_revisions(["b", "a", "a"], lambda x, y: False) == []
    assert changed_revisions(["a", "b", "c"], lambda x, y: y == "c") == ["c"]
    with pytest.raises(ValueError, match="uncommitted"):
        changed_revisions(["a", "b-dirty"], lambda x, y: False)


def test_report_has_every_section_and_the_sensitivity_line() -> None:
    answers = [answer(q, s) for q in ("financebench_id_00080", "q2") for s in ("a", "b")]
    verdicts = [verdict_for(a, "correct") for a in answers]

    report = build_report(
        "report",
        "main",
        answers,
        verdicts,
        [("a", "b")],
        {"financebench_id_00080"},
        lambda x, y: False,
        "def5678",
    )

    assert "4 answers on 2 questions" in report
    assert "| Judge rubric | `v2` |" in report
    assert "identical across 1 commit(s)" in report
    assert "| all | a - b | 2 |" in report
    assert "| numeric | a - b | 2 |" in report
    assert "Accuracy without financebench_id_00080" in report
