"""Answer evaluation: generate answers, judge them, resumably, as JSONL files in results/."""

import argparse
import logging
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Literal

from openai import RateLimitError
from pydantic import BaseModel

from finrag.evaluation.download import QUESTIONS_FILE
from finrag.evaluation.financebench import Question, load_questions
from finrag.evaluation.judge import JUDGE_VERSION, JudgeError, build_judge_model, judge
from finrag.evaluation.provenance import git_revision
from finrag.evaluation.retrieval_eval import numeric_labels
from finrag.evaluation.split import load_split
from finrag.generation.answer import Answer, answer_question, build_chat_model
from finrag.generation.llm import ChatModel
from finrag.generation.prompt import PROMPT_VERSION
from finrag.generation.rate_limit import RateLimiter
from finrag.indexing.qdrant_store import check_ready, open_client
from finrag.retrieval.pipeline import SETUPS, build_retriever
from finrag.settings import get_settings

logger = logging.getLogger(__name__)

RESULTS_DIR = Path("results")
SCOPES = ("single", "all")
EXIT_RATE_LIMITED = 3


class KeyedRecord(BaseModel):
    """Fields that identify one answer: the same key in the answer and judgement files."""

    question_id: str
    scope: str
    setup: str
    k: int

    def key(self) -> tuple[str, str, str, int]:
        return (self.question_id, self.scope, self.setup, self.k)


class AnswerRecord(KeyedRecord):
    """One generated answer with everything needed to judge and analyse it later."""

    split: str
    model: str
    prompt_version: str
    revision: str
    numeric: bool
    question: str
    reference: str
    text: str
    refused: bool
    citations: list[tuple[int, str, int]]  # (number, doc_name, 0-based page)
    invalid_citations: list[int]
    reformatted_citations: int
    context_pages: list[tuple[str, int]]
    evidence_in_context: bool
    tokens: int | None
    cached: bool
    retrieval_ms: float
    llm_ms: float


Verdict = Literal["correct", "incorrect", "refused", "judge_error"]


class JudgementRecord(KeyedRecord):
    """The judge's verdict on one answer; refusals are decided by code, not by the judge."""

    verdict: Verdict
    reason: str
    judge_model: str
    judge_version: str


def answers_path(split: str, tag: str) -> Path:
    return RESULTS_DIR / f"answers_{split}_{tag}.jsonl"


def judgements_path(split: str, tag: str) -> Path:
    return RESULTS_DIR / f"judgements_{split}_{tag}.jsonl"


def review_path(split: str, tag: str) -> Path:
    return RESULTS_DIR / f"judge_review_{split}_{tag}.md"


_FILLED_LABEL_RE = re.compile(r"^\*\*Agree\? \(yes/no\):\*\* *\S", re.MULTILINE)


def has_hand_labels(path: Path) -> bool:
    """True if a review sheet already holds at least one yes/no written by hand."""
    return path.exists() and _FILLED_LABEL_RE.search(path.read_text(encoding="utf-8")) is not None


def stale_judges(
    judged: list[JudgementRecord], judge_model: str, version: str
) -> set[tuple[str, str]]:
    """(judge model, rubric version) pairs in a judgement file that differ from the current ones."""
    return {(j.judge_model, j.judge_version) for j in judged} - {(judge_model, version)}


def read_records[RecordT: KeyedRecord](path: Path, record_type: type[RecordT]) -> list[RecordT]:
    """All records in a JSONL file (an empty list if it does not exist yet)."""
    if not path.exists():
        return []
    with path.open(encoding="utf-8") as f:
        return [record_type.model_validate_json(line) for line in f if line.strip()]


def done_keys(
    path: Path, record_type: type[KeyedRecord] = KeyedRecord
) -> set[tuple[str, str, str, int]]:
    """Keys already in an output file, so a stopped run resumes where it left off."""
    return {record.key() for record in read_records(path, record_type)}


def to_record(
    q: Question,
    split: str,
    scope: str,
    setup: str,
    k: int,
    answer: Answer,
    *,
    model: str,
    revision: str,
    numeric: bool,
    tokens: int | None,
    cached: bool,
) -> AnswerRecord:
    """Flatten one Answer into a record; evidence_in_context is computed from the gold pages."""
    given = [(h.chunk.doc_name, h.chunk.page) for h in answer.context]
    return AnswerRecord(
        question_id=q.financebench_id,
        split=split,
        scope=scope,
        setup=setup,
        k=k,
        model=model,
        prompt_version=PROMPT_VERSION,
        revision=revision,
        numeric=numeric,
        question=q.question,
        reference=q.answer,
        text=answer.text,
        refused=answer.refused,
        citations=[(c.number, c.doc_name, c.page) for c in answer.citations],
        invalid_citations=answer.invalid_citations,
        reformatted_citations=answer.reformatted_citations,
        context_pages=given,
        evidence_in_context=bool(set(given) & q.evidence_pages),
        tokens=None if cached else tokens,
        cached=cached,
        retrieval_ms=answer.timings_ms.get("retrieval", 0.0),
        llm_ms=answer.timings_ms["llm"],
    )


def generate(args: argparse.Namespace) -> int:
    """Answer every (question, scope, setup) not yet in the output file; stop cleanly on limits."""
    revision = git_revision()
    if args.split == "report" and revision.endswith("-dirty"):
        logger.error("commit your changes before generating report-split answers")
        return 2

    settings = get_settings()
    tune, report = load_split()
    wanted = tune if args.split == "tune" else report
    path_q = settings.data_dir / "raw" / "financebench" / QUESTIONS_FILE
    questions = [q for q in load_questions(path_q) if q.financebench_id in wanted]
    labels = numeric_labels()
    k = args.k or settings.answer_context_chunks

    out = answers_path(args.split, args.tag)
    done = done_keys(out, AnswerRecord)
    todo = [
        (q, scope, setup)
        for q in questions
        for scope in args.scopes
        for setup in args.setups
        if (q.financebench_id, scope, setup, k) not in done
    ]
    logger.info("%d answers already in %s; %d to go", len(done), out, len(todo))
    if not todo:
        return 0

    model = build_chat_model(settings, RateLimiter(settings.llm_rpm, settings.llm_tpm))
    client = open_client(settings.data_dir / "qdrant", settings.qdrant_url)
    out.parent.mkdir(parents=True, exist_ok=True)
    try:
        check_ready(client, settings.collection)
        retriever = build_retriever(settings, client)
        with out.open("a", encoding="utf-8") as f:
            for i, (q, scope, setup) in enumerate(todo, start=1):
                doc_name = q.doc_name if scope == "single" else None
                try:
                    answer = answer_question(
                        q.question, retriever, model, SETUPS[setup], k, doc_name
                    )
                except RateLimitError as exc:
                    logger.warning("provider limit reached after %d answers: %s", i - 1, exc)
                    logger.warning("progress is saved; run the same command later to resume")
                    return EXIT_RATE_LIMITED
                record = to_record(
                    q,
                    args.split,
                    scope,
                    setup,
                    k,
                    answer,
                    model=settings.llm_model,
                    revision=revision,
                    numeric=labels[q.financebench_id],
                    tokens=getattr(model.inner, "last_tokens", None),
                    cached=model.last_hit,
                )
                f.write(record.model_dump_json() + "\n")
                f.flush()
                logger.info(
                    "[%d/%d] %s %s %s refused=%s cached=%s",
                    i,
                    len(todo),
                    q.financebench_id,
                    scope,
                    setup,
                    record.refused,
                    record.cached,
                )
    finally:
        client.close()
    return 0


def judge_one(model: ChatModel, answer: AnswerRecord, judge_model: str) -> JudgementRecord:
    """A refusal is recorded without a call; anything else goes to the judge."""
    verdict: Verdict
    if answer.refused:
        verdict, reason = "refused", "refusal detected by code"
    else:
        try:
            judgement = judge(model, answer.question, answer.reference, answer.text)
            verdict, reason = judgement.verdict, judgement.reason
        except JudgeError as exc:
            verdict, reason = "judge_error", str(exc)
    return JudgementRecord(
        question_id=answer.question_id,
        scope=answer.scope,
        setup=answer.setup,
        k=answer.k,
        verdict=verdict,
        reason=reason,
        judge_model=judge_model,
        judge_version=JUDGE_VERSION,
    )


def write_review(split: str, tag: str) -> Path | None:
    """A Markdown sheet of every verdict next to its question, reference and answer.

    A sheet that already holds hand labels is never overwritten (returns None).
    """
    path = review_path(split, tag)
    if has_hand_labels(path):
        return None
    answers = {a.key(): a for a in read_records(answers_path(split, tag), AnswerRecord)}
    judged = read_records(judgements_path(split, tag), JudgementRecord)
    counts = Counter(j.verdict for j in judged)
    lines = [
        f"# Judge review: {split} {tag}",
        "",
        "  ".join(f"{v}={counts[v]}" for v in ("correct", "incorrect", "refused", "judge_error")),
        "",
    ]
    for j in sorted(judged, key=lambda j: j.key()):
        a = answers[j.key()]
        quoted = "\n".join(f"> {line}" for line in a.text.splitlines())
        lines += [
            f"## {a.question_id} | {a.setup} | {a.scope} | judge: **{j.verdict}**",
            "",
            f"**Question:** {a.question}",
            "",
            f"**Reference:** {a.reference}",
            "",
            "**Answer:**",
            "",
            quoted,
            "",
            f"**Judge's reason:** {j.reason}",
            "",
            "**Agree? (yes/no):** ",
            "",
        ]
    path.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
    return path


def judge_run(args: argparse.Namespace) -> int:
    """Judge every answer in the answer file that has no verdict yet; stop cleanly on limits."""
    revision = git_revision()
    if args.split == "report" and revision.endswith("-dirty"):
        logger.error(
            "commit your changes (including the judge prompt) before judging report answers"
        )
        return 2

    settings = get_settings()
    answers = read_records(answers_path(args.split, args.tag), AnswerRecord)
    out = judgements_path(args.split, args.tag)
    existing = read_records(out, JudgementRecord)
    stale = stale_judges(existing, str(settings.judge_model), JUDGE_VERSION)
    if stale:
        logger.error(
            "%s holds verdicts from %s, not %s/%s; move it (and its review sheet) aside first",
            out,
            sorted(stale),
            settings.judge_model,
            JUDGE_VERSION,
        )
        return 2
    done = {j.key() for j in existing}
    todo = [a for a in answers if a.key() not in done]
    logger.info("%d verdicts already in %s; %d to go", len(done), out, len(todo))

    if todo:
        model = build_judge_model(settings, RateLimiter(settings.judge_rpm, settings.judge_tpm))
        with out.open("a", encoding="utf-8") as f:
            for i, answer in enumerate(todo, start=1):
                try:
                    record = judge_one(model, answer, str(settings.judge_model))
                except RateLimitError as exc:
                    logger.warning("judge limit reached after %d verdicts: %s", i - 1, exc)
                    logger.warning("progress is saved; run the same command later to resume")
                    return EXIT_RATE_LIMITED
                f.write(record.model_dump_json() + "\n")
                f.flush()
                # report verdicts stay hidden until the blind hand labels are done (8.5)
                shown = record.verdict if args.split == "tune" else "judged"
                logger.info(
                    "[%d/%d] %s %s -> %s",
                    i,
                    len(todo),
                    answer.question_id,
                    answer.setup,
                    shown,
                )

    if args.split == "report":
        logger.info("no review sheet for report answers: hand labels must be blind (step 8.5)")
        return 0
    sheet = write_review(args.split, args.tag)
    if sheet is None:
        logger.warning(
            "%s has your hand labels, so it was not overwritten",
            review_path(args.split, args.tag),
        )
    else:
        logger.info("review sheet: %s", sheet)
    return 0


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    gen = sub.add_parser(
        "generate", help="answer questions into results/answers_<split>_<tag>.jsonl"
    )
    gen.add_argument("--split", choices=["tune", "report"], required=True)
    gen.add_argument("--setups", nargs="+", choices=list(SETUPS), required=True)
    gen.add_argument("--scopes", nargs="+", choices=SCOPES, default=["single"])
    gen.add_argument("--tag", required=True, help="name of this run's answer file")
    gen.add_argument("--k", type=int, default=None, help="context chunks (default: settings)")
    jud = sub.add_parser("judge", help="judge answers into results/judgements_<split>_<tag>.jsonl")
    jud.add_argument("--split", choices=["tune", "report"], required=True)
    jud.add_argument("--tag", required=True, help="the answer file's tag")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    commands = {"generate": generate, "judge": judge_run}
    sys.exit(commands[args.command](args))


if __name__ == "__main__":
    main()
