"""Evaluate the numeric router against hand-labelled questions (tuning split by default)."""

import argparse
import csv
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from finrag.evaluation.provenance import git_revision
from finrag.retrieval.router import is_numeric

RESULTS_DIR = Path("results")
LABELS_FILE = RESULTS_DIR / "numeric_labels.csv"
OUTPUT_FILE = RESULTS_DIR / "router_eval.md"

REQUIRED_COLUMNS = {"question_id", "split", "question", "numeric"}
VALID_SPLITS = ("tune", "report")


@dataclass(frozen=True)
class RouterMetrics:
    """Confusion counts for one split, with precision and recall."""

    tp: int
    fp: int
    tn: int
    fn: int

    @property
    def precision(self) -> float:
        return self.tp / (self.tp + self.fp) if self.tp + self.fp else 0.0

    @property
    def recall(self) -> float:
        return self.tp / (self.tp + self.fn) if self.tp + self.fn else 0.0


def load_labels(path: Path) -> list[dict[str, str]]:
    """Load the hand labels and check every row."""
    with path.open(newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)
        if reader.fieldnames is None:
            raise ValueError("labels CSV has no header")
        missing = REQUIRED_COLUMNS - set(reader.fieldnames)
        if missing:
            raise ValueError(f"labels CSV is missing columns: {sorted(missing)}")
        rows = list(reader)

    if not rows:
        raise ValueError("labels CSV contains no questions")

    seen: set[str] = set()
    for line, row in enumerate(rows, start=2):
        qid = row["question_id"].strip()
        if not qid:
            raise ValueError(f"missing question_id on line {line}")
        if qid in seen:
            raise ValueError(f"duplicate question_id {qid}")
        seen.add(qid)
        if row["split"].strip() not in VALID_SPLITS:
            raise ValueError(f"invalid split {row['split']!r} on line {line}")
        if not row["question"].strip():
            raise ValueError(f"empty question on line {line}")
        if row["numeric"].strip() not in {"0", "1"}:
            raise ValueError(f"invalid numeric label {row['numeric']!r} on line {line}")
    return rows


def calculate_metrics(
    rows: list[dict[str, str]], classify: Callable[[str], bool] = is_numeric
) -> RouterMetrics:
    """Compare the classifier's decisions with the hand labels."""
    tp = fp = tn = fn = 0
    for row in rows:
        actual = row["numeric"].strip() == "1"
        predicted = classify(row["question"])
        if actual and predicted:
            tp += 1
        elif predicted:
            fp += 1
        elif actual:
            fn += 1
        else:
            tn += 1
    return RouterMetrics(tp=tp, fp=fp, tn=tn, fn=fn)


def format_metrics(split: str, m: RouterMetrics) -> str:
    """One split's results as a Markdown table."""
    return "\n".join(
        [
            f"### {split.title()} split",
            "",
            "| Metric | Value |",
            "| --- | ---: |",
            f"| TP | {m.tp} |",
            f"| FP | {m.fp} |",
            f"| TN | {m.tn} |",
            f"| FN | {m.fn} |",
            f"| Precision | {m.precision:.3f} |",
            f"| Recall | {m.recall:.3f} |",
        ]
    )


def write_results(results: dict[str, RouterMetrics], revision: str, path: Path) -> None:
    """Write the results with the commit that produced them."""
    sections = [
        "# Numeric router evaluation",
        "",
        f"Commit `{revision}`; labels `results/numeric_labels.csv`; "
        "rules `finrag.retrieval.router`.",
        "",
    ]
    sections += [format_metrics(split, metrics) + "\n" for split, metrics in results.items()]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(sections).rstrip() + "\n", encoding="utf-8")


def show_errors(rows: list[dict[str, str]]) -> None:
    """Print misrouted questions (only ever called with the tuning split)."""
    errors = [
        (row, predicted)
        for row in rows
        if (predicted := is_numeric(row["question"])) != (row["numeric"].strip() == "1")
    ]
    print("\nNo tuning errors." if not errors else "\nTuning errors:")
    for row, predicted in errors:
        print(f"\n{'FP' if predicted else 'FN'} | {row['question_id']}\n{row['question']}")


def main(argv: list[str] | None = None) -> None:
    """Score the router on the tuning split, or on both splits with --final."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--show-errors", action="store_true", help="list misrouted tuning questions"
    )
    parser.add_argument(
        "--final",
        action="store_true",
        help="also score the report split (frozen rules, committed code only)",
    )
    args = parser.parse_args(argv)

    revision = git_revision()
    if args.final and revision.endswith("-dirty"):
        parser.error("commit the router before the final report-split evaluation")

    rows = load_labels(LABELS_FILE)
    splits = VALID_SPLITS if args.final else ("tune",)
    results = {
        split: calculate_metrics([row for row in rows if row["split"].strip() == split])
        for split in splits
    }

    for split, metrics in results.items():
        print(format_metrics(split, metrics) + "\n")
    write_results(results, revision, OUTPUT_FILE)
    print(f"Results written to {OUTPUT_FILE}")

    if args.show_errors:
        show_errors([row for row in rows if row["split"].strip() == "tune"])


if __name__ == "__main__":
    main()
