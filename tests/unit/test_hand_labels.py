"""Unit tests for blind hand-label sampling and judge agreement."""

from pathlib import Path

import pytest

from finrag.evaluation.answer_eval import AnswerRecord, JudgementRecord, Verdict
from finrag.evaluation.hand_labels import (
    Comparison,
    agreement,
    agreement_report,
    cohen_kappa,
    compare,
    has_labels,
    read_labels,
    sample_answers,
    write_label_csv,
    write_sheet,
)

SETUPS = ("dense", "dense_rerank", "hybrid_rerank")


def answer(question_id: str, setup: str, refused: bool = False) -> AnswerRecord:
    return AnswerRecord(
        question_id=question_id,
        scope="single",
        setup=setup,
        k=8,
        split="report",
        model="m",
        prompt_version="v2",
        revision="abc",
        numeric=True,
        question="Q?",
        reference="R",
        text="Not found in the filing." if refused else "A [1]",
        refused=refused,
        citations=[],
        invalid_citations=[],
        reformatted_citations=0,
        context_pages=[],
        evidence_in_context=False,
        tokens=None,
        cached=False,
        retrieval_ms=1.0,
        llm_ms=1.0,
    )


def answers(n_questions: int) -> list[AnswerRecord]:
    return [answer(f"q{i:02d}", s) for i in range(n_questions) for s in SETUPS]


def test_sample_is_reproducible_and_one_per_question() -> None:
    first = sample_answers(answers(20), n=10, seed=7)
    again = sample_answers(answers(20), n=10, seed=7)
    other = sample_answers(answers(20), n=10, seed=8)

    assert [a.key() for a in first] == [a.key() for a in again]
    assert [a.key() for a in first] != [a.key() for a in other]
    assert len({a.question_id for a in first}) == 10


def test_refusals_are_never_sampled() -> None:
    pool = [answer(f"q{i}", s, refused=(s != "dense")) for i in range(5) for s in SETUPS]
    pool += [answer("all_refused", s, refused=True) for s in SETUPS]

    picks = sample_answers(pool, n=5, seed=1)

    assert all(not a.refused for a in picks)
    assert "all_refused" not in {a.question_id for a in picks}


def test_too_few_answerable_questions_raise() -> None:
    with pytest.raises(ValueError, match="only 3"):
        sample_answers(answers(3), n=4, seed=1)


def test_csv_round_trip_and_label_detection(tmp_path: Path) -> None:
    path = tmp_path / "labels.csv"
    picks = sample_answers(answers(3), n=2, seed=1)
    write_label_csv(path, picks)
    assert not has_labels(path)

    text = path.read_text(encoding="utf-8").replace(",8,,", ",8,correct,", 1)
    text = text.replace(",8,,", ',8,Incorrect,"wrong year, see p. 4"', 1)
    path.write_text(text, encoding="utf-8")

    labels = read_labels(path)
    assert has_labels(path)
    assert sorted(label for label, _ in labels.values()) == ["correct", "incorrect"]
    assert "wrong year, see p. 4" in {note for _, note in labels.values()}


def test_unlabelled_or_invalid_rows_raise(tmp_path: Path) -> None:
    path = tmp_path / "labels.csv"
    write_label_csv(path, sample_answers(answers(2), n=2, seed=1))
    with pytest.raises(ValueError, match="2 rows have no label"):
        read_labels(path)

    path.write_text(path.read_text(encoding="utf-8").replace(",8,,", ",8,partly,"), "utf-8")
    with pytest.raises(ValueError, match="not one of"):
        read_labels(path)


def test_sheet_hides_the_verdict_and_shows_1_based_pages(tmp_path: Path) -> None:
    path = tmp_path / "sheet.md"
    picks = sample_answers(answers(1), n=1, seed=1)
    write_sheet(path, picks, {"q00": [("DOC_2022_10K", 41)]})
    text = path.read_text(encoding="utf-8")

    assert "DOC_2022_10K p. 42" in text
    assert "judge:" not in text.lower()


def test_kappa_matches_the_formula() -> None:
    pairs = [("correct", "correct")] * 4 + [("incorrect", "incorrect")] * 4
    pairs += [("correct", "incorrect")] * 2
    assert cohen_kappa(pairs) == pytest.approx(0.32 / 0.52)
    assert cohen_kappa([("correct", "correct")] * 3) is None
    assert cohen_kappa([]) is None


def test_agreement_counts_and_table() -> None:
    a = agreement([("correct", "correct"), ("correct", "incorrect"), ("incorrect", "incorrect")])

    assert (a.n, a.agree) == (3, 2)
    assert a.rate == pytest.approx(2 / 3)
    assert a.table[("correct", "incorrect")] == 1


def verdict(question_id: str, setup: str, label: Verdict) -> JudgementRecord:
    return JudgementRecord(
        question_id=question_id,
        scope="single",
        setup=setup,
        k=8,
        verdict=label,
        reason=f"judge says {label}",
        judge_model="judge",
        judge_version="v2",
    )


def test_compare_requires_a_verdict_for_every_label() -> None:
    key = ("q1", "single", "dense", 8)
    with pytest.raises(ValueError, match="no verdict"):
        compare({key: ("correct", "")}, {}, {key: True})


def test_report_lists_disagreements_and_splits_by_type() -> None:
    labels = {
        ("q1", "single", "dense", 8): ("correct", "matches p. 3"),
        ("q2", "single", "dense", 8): ("correct", ""),
        ("q3", "single", "dense", 8): ("incorrect", ""),
    }
    given: tuple[Verdict, ...] = ("correct", "incorrect", "judge_error")
    verdicts = {k: verdict(k[0], k[2], v) for k, v in zip(labels, given, strict=True)}
    numeric = dict(zip(labels, (True, False, True), strict=True))

    rows = compare(labels, verdicts, numeric)
    report = agreement_report(rows, "report", "main")

    assert isinstance(rows[0], Comparison)
    assert "1 judge errors excluded" in report
    assert "| all | 2 | 1 | 50.0% |" in report
    assert "| numeric | 1 | 1 | 100.0% |" in report
    assert "**q2** (dense, non-numeric): human **correct**, judge **incorrect**" in report
    assert "note: matches p. 3" not in report
