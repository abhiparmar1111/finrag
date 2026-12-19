"""Unit tests for finrag.evaluation.split."""

from collections import Counter

from finrag.evaluation.financebench import Evidence, Question
from finrag.evaluation.split import stratified_split


def make_questions() -> list[Question]:
    evidence = (
        Evidence(evidence_text="x", doc_name="D", evidence_page_num=0, evidence_text_full_page="x"),
    )
    return [
        Question(
            financebench_id=f"{kind}_{i:02d}",
            question="q",
            answer="a",
            question_type=kind,
            company="C",
            doc_name="D",
            evidence=evidence,
        )
        for kind in ("metrics", "domain", "novel")
        for i in range(50)
    ]


def test_split_sizes_disjoint_and_complete() -> None:
    tune, report = stratified_split(make_questions(), n_tune=50, seed=1)

    assert len(tune) == 50 and len(report) == 100
    assert not set(tune) & set(report)
    assert len(set(tune) | set(report)) == 150


def test_split_is_stratified() -> None:
    tune, _ = stratified_split(make_questions(), n_tune=50, seed=1)

    counts = Counter(qid.split("_")[0] for qid in tune)
    assert sorted(counts.values()) == [16, 17, 17]


def test_split_is_reproducible_and_order_independent() -> None:
    questions = make_questions()

    assert stratified_split(questions, 50, seed=1) == stratified_split(questions[::-1], 50, seed=1)
