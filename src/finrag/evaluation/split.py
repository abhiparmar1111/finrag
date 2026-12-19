"""A fixed, stratified tuning/reporting split of the FinanceBench questions."""

import json
import random
from collections import defaultdict
from itertools import zip_longest
from pathlib import Path

from finrag.evaluation.download import QUESTIONS_FILE
from finrag.evaluation.financebench import Question, load_questions
from finrag.settings import get_settings

SEED = 2026
N_TUNE = 50
SPLIT_PATH = Path("results/question_split.json")


def stratified_split(
    questions: list[Question], n_tune: int, seed: int
) -> tuple[list[str], list[str]]:
    """IDs for tuning and reporting; each question type keeps the same share in both."""
    by_type: dict[str, list[str]] = defaultdict(list)
    for question in questions:
        by_type[question.question_type].append(question.financebench_id)

    rng = random.Random(seed)
    groups = []
    for question_type in sorted(by_type):
        ids = sorted(by_type[question_type])
        rng.shuffle(ids)
        groups.append(ids)

    interleaved = [qid for row in zip_longest(*groups) for qid in row if qid is not None]
    return sorted(interleaved[:n_tune]), sorted(interleaved[n_tune:])


def write_split(path: Path = SPLIT_PATH) -> None:
    """Create the split file. Run once; the committed file is the source of truth."""
    settings = get_settings()
    questions = load_questions(settings.data_dir / "raw" / "financebench" / QUESTIONS_FILE)
    tune, report = stratified_split(questions, N_TUNE, SEED)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps({"seed": SEED, "tune": tune, "report": report}, indent=2) + "\n",
        encoding="utf-8",
    )


def load_split(path: Path = SPLIT_PATH) -> tuple[set[str], set[str]]:
    """(tuning IDs, reporting IDs) from the committed split file."""
    data = json.loads(path.read_text(encoding="utf-8"))
    tune, report = set(data["tune"]), set(data["report"])
    if tune & report:
        raise ValueError("tuning and reporting questions overlap")
    return tune, report


if __name__ == "__main__":
    if SPLIT_PATH.exists():
        raise SystemExit(f"{SPLIT_PATH} already exists; the split is fixed once created")
    write_split()
