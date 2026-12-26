"""Answer evaluation, stage 1: generate answers for a split and setups, resumably, into JSONL."""

import argparse
import logging
import sys
from pathlib import Path

from openai import RateLimitError
from pydantic import BaseModel

from finrag.evaluation.download import QUESTIONS_FILE
from finrag.evaluation.financebench import Question, load_questions
from finrag.evaluation.provenance import git_revision
from finrag.evaluation.retrieval_eval import numeric_labels
from finrag.evaluation.split import load_split
from finrag.generation.answer import Answer, answer_question, build_chat_model
from finrag.generation.prompt import PROMPT_VERSION
from finrag.generation.rate_limit import RateLimiter
from finrag.indexing.qdrant_store import check_ready, open_client
from finrag.retrieval.pipeline import SETUPS, build_retriever
from finrag.settings import get_settings

logger = logging.getLogger(__name__)

RESULTS_DIR = Path("results")
SCOPES = ("single", "all")
EXIT_RATE_LIMITED = 3


class AnswerRecord(BaseModel):
    """One generated answer with everything needed to judge and analyse it later."""

    question_id: str
    split: str
    scope: str
    setup: str
    k: int
    model: str
    prompt_version: str
    revision: str
    numeric: bool
    question: str
    reference: str
    text: str
    refused: bool
    citations: list[tuple[int, str, int]]
    invalid_citations: list[int]
    reformatted_citations: int
    context_pages: list[tuple[str, int]]
    evidence_in_context: bool
    tokens: int | None
    cached: bool
    retrieval_ms: float
    llm_ms: float

    def key(self) -> tuple[str, str, str, int]:
        return (self.question_id, self.scope, self.setup, self.k)


def answers_path(split: str, tag: str) -> Path:
    return RESULTS_DIR / f"answers_{split}_{tag}.jsonl"


def done_keys(path: Path) -> set[tuple[str, str, str, int]]:
    """Keys already in the output file, so a stopped run resumes where it left off."""
    if not path.exists():
        return set()
    with path.open(encoding="utf-8") as f:
        return {AnswerRecord.model_validate_json(line).key() for line in f if line.strip()}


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
    done = done_keys(out)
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
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    sys.exit(generate(args))


if __name__ == "__main__":
    main()
