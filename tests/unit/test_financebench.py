"""Unit tests for finrag.evaluation.financebench."""

from pathlib import Path

import pytest
from pydantic import ValidationError

from finrag.evaluation.financebench import load_questions

FIXTURE = Path(__file__).parent.parent / "fixtures" / "financebench_sample.jsonl"


def test_load_questions_parses_every_record() -> None:
    questions = load_questions(FIXTURE)

    assert [q.financebench_id for q in questions] == ["fb_001", "fb_002"]
    assert questions[0].answer == "$100"
    assert len(questions[0].evidence) == 2
    assert isinstance(questions[0].evidence, tuple)


def test_optional_reasoning_accepts_null() -> None:
    questions = load_questions(FIXTURE)

    assert questions[0].question_reasoning == "Information extraction"
    assert questions[1].question_reasoning is None


def test_evidence_pages_collects_every_doc_page_pair() -> None:
    questions = load_questions(FIXTURE)

    assert questions[0].evidence_pages == {("ACME_2022_10K", 3), ("ACME_2022_10K", 7)}
    assert questions[1].evidence_pages == {("ACME_2022_10K", 0)}


def test_question_is_frozen() -> None:
    question = load_questions(FIXTURE)[0]

    with pytest.raises(ValidationError):
        question.answer = "changed"  # type: ignore[misc]


def test_invalid_record_reports_file_and_line(tmp_path: Path) -> None:
    good_line = FIXTURE.read_text(encoding="utf-8").splitlines()[0]
    bad_file = tmp_path / "broken.jsonl"
    bad_file.write_text(f'{good_line}\n\n{{"financebench_id": "fb_bad"}}\n', encoding="utf-8")

    with pytest.raises(ValueError, match=r"broken\.jsonl:3: invalid Question record") as excinfo:
        load_questions(bad_file)

    assert isinstance(excinfo.value.__cause__, ValidationError)
