"""Write the small retrieval fixture that CI evaluates on every pull request.

    uv run python scripts/make_ci_fixture.py

Picks tuning-split questions (never report questions) with a fixed seed, and keeps, per filing,
the chunks of the gold pages plus a seeded sample of other pages as distractors. The output is
small enough to commit and to embed on a CI runner in a few minutes:

    tests/fixtures/ci/questions.jsonl   raw FinanceBench lines for the chosen questions
    tests/fixtures/ci/chunks.jsonl      v1 chunks of those filings (gold + distractor pages)
"""

import argparse
import json
import random
from collections import defaultdict
from pathlib import Path

from finrag.evaluation.download import QUESTIONS_FILE
from finrag.evaluation.financebench import load_questions
from finrag.evaluation.split import load_split
from finrag.jsonl import read_jsonl, write_jsonl
from finrag.schemas import Chunk
from finrag.settings import get_settings

FIXTURE_DIR = Path("tests/fixtures/ci")
SEED = 2026


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument("--questions", type=int, default=10)
    parser.add_argument("--distractor-pages", type=int, default=40, help="per filing")
    args = parser.parse_args()

    settings = get_settings()
    raw_path = settings.data_dir / "raw" / "financebench" / QUESTIONS_FILE
    tune, _ = load_split()
    questions = [q for q in load_questions(raw_path) if q.financebench_id in tune]
    rng = random.Random(SEED)
    rng.shuffle(questions)

    chosen = []
    docs: set[str] = set()
    for question in sorted(questions, key=lambda q: q.financebench_id):
        if question.doc_name not in docs:  # one question per filing keeps the fixture small
            chosen.append(question)
            docs.add(question.doc_name)
    rng.shuffle(chosen)
    chosen = chosen[: args.questions]
    wanted_ids = {q.financebench_id for q in chosen}

    chunks = read_jsonl(settings.data_dir / "processed" / "chunks.jsonl", Chunk)
    pages_by_doc: dict[str, set[int]] = defaultdict(set)
    for chunk in chunks:
        pages_by_doc[chunk.doc_name].add(chunk.page)
    keep: set[tuple[str, int]] = set()
    for question in chosen:
        gold = {page for doc, page in question.evidence_pages if doc == question.doc_name}
        others = sorted(pages_by_doc[question.doc_name] - gold)
        sample = rng.sample(others, min(args.distractor_pages, len(others)))
        keep |= {(question.doc_name, page) for page in gold | set(sample)}

    FIXTURE_DIR.mkdir(parents=True, exist_ok=True)
    with (
        raw_path.open(encoding="utf-8") as raw,
        (FIXTURE_DIR / "questions.jsonl").open("w", encoding="utf-8") as out,
    ):
        for line in raw:
            if line.strip() and json.loads(line)["financebench_id"] in wanted_ids:
                out.write(line if line.endswith("\n") else line + "\n")
    fixture_chunks = [c for c in chunks if (c.doc_name, c.page) in keep]
    write_jsonl(FIXTURE_DIR / "chunks.jsonl", fixture_chunks)
    print(
        f"{len(chosen)} questions, {len(docs & {q.doc_name for q in chosen})} filings, "
        f"{len(keep)} pages, {len(fixture_chunks)} chunks -> {FIXTURE_DIR}"
    )


if __name__ == "__main__":
    main()
