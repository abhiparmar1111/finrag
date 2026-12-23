"""Create a blank CSV template for manual numeric question labels."""

import csv
from pathlib import Path

from finrag.evaluation.download import QUESTIONS_FILE
from finrag.evaluation.financebench import load_questions
from finrag.evaluation.split import load_split
from finrag.settings import get_settings

OUTPUT = Path("results/numeric_labels.csv")


def main() -> None:
    settings = get_settings()
    tune, report = load_split()

    split_by_id = {qid: split for split, ids in (("tune", tune), ("report", report)) for qid in ids}

    questions = load_questions(settings.data_dir / "raw" / "financebench" / QUESTIONS_FILE)

    rows = sorted(
        (
            {
                "question_id": q.financebench_id,
                "split": split_by_id[q.financebench_id],
                "question": q.question,
                "numeric": "",
                "note": "",
            }
            for q in questions
            if q.financebench_id in split_by_id
        ),
        key=lambda row: (row["split"], row["question_id"]),
    )

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)

    with OUTPUT.open("x", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(
            file,
            fieldnames=["question_id", "split", "question", "numeric", "note"],
        )
        writer.writeheader()
        writer.writerows(rows)

    print(f"Wrote {len(rows)} questions to {OUTPUT}")


if __name__ == "__main__":
    main()
