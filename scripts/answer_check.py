"""Step 7 check: answer a few tuning questions (single filing); write a sheet to review by hand."""

import argparse
import time
from collections import defaultdict
from collections.abc import Iterable
from itertools import zip_longest
from pathlib import Path

from finrag.evaluation.download import QUESTIONS_FILE
from finrag.evaluation.financebench import Question, load_questions
from finrag.evaluation.provenance import git_revision
from finrag.evaluation.split import load_split
from finrag.generation.answer import Answer, answer_question, build_chat_model
from finrag.generation.prompt import PROMPT_VERSION, display_page
from finrag.indexing.qdrant_store import check_ready, open_client
from finrag.retrieval.pipeline import SETUPS, build_retriever
from finrag.settings import get_settings

OUTPUT = Path("results/answer_check_step7.md")


def pick(questions: list[Question], n: int) -> list[Question]:
    """n questions spread over question types: take one of each type in turn, ids sorted."""
    by_type: dict[str, list[Question]] = defaultdict(list)
    for q in sorted(questions, key=lambda q: q.financebench_id):
        by_type[q.question_type].append(q)
    rounds = zip_longest(*(by_type[t] for t in sorted(by_type)))
    return [q for group in rounds for q in group if q is not None][:n]


def show_pages(pages: Iterable[tuple[str, int]]) -> str:
    """{('PAYPAL_2022_10K', 60)} -> 'PAYPAL_2022_10K p. 61' (viewer page numbers)."""
    return "; ".join(f"{doc} p. {display_page(page)}" for doc, page in sorted(pages))


def details(q: Question, answer: Answer) -> list[str]:
    """One question's full record, for checking against the PDF."""
    context = ", ".join(
        f"[{i}] p. {display_page(h.chunk.page)} ({h.chunk.kind})"
        for i, h in enumerate(answer.context, start=1)
    )
    citations = (
        ", ".join(f"[{c.number}] p. {display_page(c.page)}" for c in answer.citations) or "none"
    )
    quoted = "\n".join(f"> {line}" for line in answer.text.splitlines())
    lines = [
        f"### {q.financebench_id} ({q.question_type})",
        "",
        f"**Question:** {q.question}",
        "",
        f"**Reference answer:** {q.answer}",
        "",
        f"**Evidence pages:** {show_pages(q.evidence_pages)}",
        "",
        f"**Context given ({q.doc_name}):** {context}",
        "",
        "**Answer:**",
        "",
        quoted,
        "",
        f"**Citations:** {citations}",
    ]
    if answer.invalid_citations:
        lines += ["", f"**Invalid citations (no such block):** {answer.invalid_citations}"]
    return [*lines, ""]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--n", type=int, default=10, help="number of tuning questions")
    parser.add_argument(
        "--pause", type=float, default=40.0, help="seconds to wait after each uncached LLM call"
    )
    parser.add_argument("--force", action="store_true", help="overwrite an existing sheet")
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    if args.output.exists() and not args.force:
        parser.error(
            f"{args.output} exists and may hold your hand labels; "
            "choose another --output path or use --force to replace it"
        )

    settings = get_settings()
    tune, _ = load_split()
    path = settings.data_dir / "raw" / "financebench" / QUESTIONS_FILE
    questions = pick([q for q in load_questions(path) if q.financebench_id in tune], args.n)

    config = SETUPS[settings.answer_setup]
    k = settings.answer_context_chunks
    revision = git_revision()
    model = build_chat_model(settings)
    client = open_client(settings.data_dir / "qdrant", settings.qdrant_url)
    rows: list[str] = []
    blocks: list[str] = []
    try:
        check_ready(client, settings.collection)
        retriever = build_retriever(settings, client, with_reranker=config.rerank)
        for i, q in enumerate(questions, start=1):
            answer = answer_question(q.question, retriever, model, config, k, q.doc_name)
            given = {(h.chunk.doc_name, h.chunk.page) for h in answer.context}
            in_context = "yes" if given & q.evidence_pages else "no"
            tokens = "cached" if model.last_hit else getattr(model.inner, "last_tokens", None)
            rows.append(
                f"| {q.financebench_id} | {q.question_type} | {'yes' if answer.refused else 'no'} "
                f"| {in_context} | {tokens} |  |  |  |"
            )
            blocks += details(q, answer)
            print(
                f"[{i}/{len(questions)}] {q.financebench_id}: refused={answer.refused} "
                f"evidence_in_context={in_context} tokens={tokens}"
            )
            if not model.last_hit and i < len(questions):
                time.sleep(args.pause)
    finally:
        client.close()

    header = [
        "# Step 7 answer check",
        "",
        f"Setup `{settings.answer_setup}`, k={k}, model `{settings.llm_model}`, "
        f"prompt {PROMPT_VERSION}, commit `{revision}`; tuning questions, single-filing retrieval.",
        "Open each cited page in the PDF (viewer page = the p. number), "
        "then fill the last three columns.",
        "",
        "| Question | Type | Refused | Evidence in context | Tokens "
        "| Correct (yes/partly/no) | Citations right (yes/no) | Note |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        "\n".join([*header, *rows, "", "## Details", "", *blocks]).rstrip() + "\n", encoding="utf-8"
    )
    print(f"\nWrote {args.output}")


if __name__ == "__main__":
    main()
