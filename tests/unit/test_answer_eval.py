"""Unit tests for answer-evaluation records and resuming."""

from pathlib import Path

import pytest
from openai.types.chat import ChatCompletionMessageParam

from finrag.evaluation import answer_eval
from finrag.evaluation.answer_eval import (
    AnswerRecord,
    JudgementRecord,
    done_keys,
    has_hand_labels,
    judge_one,
    stale_judges,
    to_record,
    write_review,
)
from finrag.evaluation.financebench import Evidence, Question
from finrag.generation.answer import Answer, Citation
from finrag.schemas import Chunk, SearchHit

QUESTION = Question(
    financebench_id="q1",
    question="Is it positive?",
    answer="Yes",
    question_type="t",
    company="C",
    doc_name="D",
    evidence=(
        Evidence(
            evidence_text="e",
            doc_name="D",
            evidence_page_num=5,
            evidence_text_full_page="e",
        ),
    ),
)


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


def answer(pages: list[int]) -> Answer:
    return Answer(
        question="Is it positive?",
        text="Yes [1]",
        citations=[Citation(1, "D", pages[0])],
        invalid_citations=[],
        refused=False,
        context=[hit(p) for p in pages],
        timings_ms={"retrieval": 10.0, "llm": 20.0},
    )


def record(pages: list[int], cached: bool = False) -> AnswerRecord:
    return to_record(
        QUESTION,
        "tune",
        "single",
        "dense_rerank",
        8,
        answer(pages),
        model="m",
        revision="abc",
        numeric=True,
        tokens=3500,
        cached=cached,
    )


def test_evidence_in_context_comes_from_gold_pages() -> None:
    assert record([5, 9]).evidence_in_context is True
    assert record([8, 9]).evidence_in_context is False


def test_cached_answers_record_no_tokens() -> None:
    assert record([5], cached=False).tokens == 3500
    assert record([5], cached=True).tokens is None


def test_done_keys_reads_back_what_was_written(tmp_path: Path) -> None:
    path = tmp_path / "answers.jsonl"
    path.write_text(record([5]).model_dump_json() + "\n", encoding="utf-8")

    assert done_keys(path) == {("q1", "single", "dense_rerank", 8)}
    assert done_keys(tmp_path / "missing.jsonl") == set()


class Grader:
    """Fake judge model with a set reply; counts calls."""

    name = "judge"

    def __init__(self, reply: str) -> None:
        self.reply = reply
        self.calls = 0

    @property
    def params(self) -> dict[str, object]:
        return {}

    def complete(self, messages: list[ChatCompletionMessageParam]) -> str:
        self.calls += 1
        return self.reply


def test_refusals_are_judged_by_code_without_a_call() -> None:
    refused = record([5]).model_copy(update={"refused": True})
    grader = Grader('{"verdict": "correct", "reason": "x"}')

    verdict = judge_one(grader, refused, "judge")

    assert verdict.verdict == "refused"
    assert grader.calls == 0


def test_judge_verdict_and_unreadable_replies() -> None:
    ok = judge_one(
        Grader('```json\n{"verdict": "incorrect", "reason": "wrong year"}\n```'),
        record([5]),
        "judge",
    )
    bad = judge_one(Grader("I think it is right."), record([5]), "judge")

    assert (ok.verdict, ok.reason) == ("incorrect", "wrong year")
    assert bad.verdict == "judge_error"
    assert ok.key() == record([5]).key()


def verdict(judge_model: str = "judge", version: str = "v2") -> JudgementRecord:
    return JudgementRecord(
        question_id="q1",
        scope="single",
        setup="dense_rerank",
        k=8,
        verdict="correct",
        reason="r",
        judge_model=judge_model,
        judge_version=version,
    )


def test_stale_judges_flags_another_rubric_or_model() -> None:
    assert stale_judges([verdict()], "judge", "v2") == set()
    assert stale_judges([], "judge", "v2") == set()
    assert stale_judges([verdict(version="v1")], "judge", "v2") == {("judge", "v1")}
    assert stale_judges([verdict(judge_model="other")], "judge", "v2") == {("other", "v2")}


def test_review_sheet_with_hand_labels_is_not_overwritten(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(answer_eval, "RESULTS_DIR", tmp_path)
    (tmp_path / "answers_tune_t.jsonl").write_text(record([5]).model_dump_json() + "\n")
    (tmp_path / "judgements_tune_t.jsonl").write_text(verdict().model_dump_json() + "\n")

    sheet = write_review("tune", "t")
    assert sheet is not None
    assert not has_hand_labels(sheet)

    labelled = sheet.read_text().replace("**Agree? (yes/no):**", "**Agree? (yes/no):** no")
    sheet.write_text(labelled)
    assert has_hand_labels(sheet)
    assert write_review("tune", "t") is None
    assert sheet.read_text() == labelled
