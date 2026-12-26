"""Unit tests for answer-evaluation records and resuming."""

from pathlib import Path

from openai.types.chat import ChatCompletionMessageParam

from finrag.evaluation.answer_eval import AnswerRecord, done_keys, judge_one, to_record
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
        Evidence(evidence_text="e", doc_name="D", evidence_page_num=5, evidence_text_full_page="e"),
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
