"""Evaluate numeric question routing against manually labeled questions."""

import argparse
import csv
import subprocess
from collections import defaultdict
from pathlib import Path

from finrag.retrieval.router import is_numeric

ROOT = Path(__file__).resolve().parents[3]
LABELS_FILE = ROOT / "results" / "numeric_labels.csv"
OUTPUT_FILE = ROOT / "results" / "router_eval.md"

REQUIRED_COLUMNS = {"question_id", "split", "question", "numeric"}
VALID_SPLITS = {"tune", "report"}


def load_labels(path: Path) -> list[dict[str, str]]:
    """Load and validate manually labeled questions."""
    with path.open(newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)

        if reader.fieldnames is None:
            raise ValueError("Labels CSV has no header.")

        missing = REQUIRED_COLUMNS - set(reader.fieldnames)
        if missing:
            raise ValueError(f"Labels CSV is missing columns: {sorted(missing)}")

        rows = list(reader)

    if not rows:
        raise ValueError("Labels CSV contains no questions.")

    seen_ids: set[str] = set()

    for line_number, row in enumerate(rows, start=2):
        question_id = row["question_id"].strip()
        split = row["split"].strip()
        question = row["question"].strip()
        numeric = row["numeric"].strip()

        if not question_id:
            raise ValueError(f"Missing question_id on CSV line {line_number}.")

        if question_id in seen_ids:
            raise ValueError(f"Duplicate question_id: {question_id}")

        seen_ids.add(question_id)

        if split not in VALID_SPLITS:
            raise ValueError(f"Invalid split {split!r} on CSV line {line_number}.")

        if not question:
            raise ValueError(f"Empty question on CSV line {line_number}.")

        if numeric not in {"0", "1"}:
            raise ValueError(f"Invalid numeric label {numeric!r} on CSV line {line_number}.")

    return rows


def calculate_metrics(
    rows: list[dict[str, str]],
) -> dict[str, int | float]:
    """Calculate confusion-matrix counts and precision/recall."""
    tp = fp = tn = fn = 0

    for row in rows:
        actual = row["numeric"] == "1"
        predicted = is_numeric(row["question"])

        if actual and predicted:
            tp += 1
        elif not actual and predicted:
            fp += 1
        elif not actual and not predicted:
            tn += 1
        else:
            fn += 1

    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0

    return {
        "tp": tp,
        "fp": fp,
        "tn": tn,
        "fn": fn,
        "precision": precision,
        "recall": recall,
    }


def get_commit() -> str:
    """Return the current short Git commit."""
    try:
        result = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=ROOT,
            check=True,
            capture_output=True,
            text=True,
        )
    except (subprocess.CalledProcessError, FileNotFoundError):
        return "unknown"

    return result.stdout.strip()


def format_metrics(
    split: str,
    metrics: dict[str, int | float],
) -> str:
    """Format one split's metrics as Markdown."""
    return (
        f"### {split.title()} split\n\n"
        "| Metric | Value |\n"
        "|---|---:|\n"
        f"| TP | {metrics['tp']} |\n"
        f"| FP | {metrics['fp']} |\n"
        f"| TN | {metrics['tn']} |\n"
        f"| FN | {metrics['fn']} |\n"
        f"| Precision | {metrics['precision']:.4f} |\n"
        f"| Recall | {metrics['recall']:.4f} |\n"
    )


def write_results(
    results: dict[str, dict[str, int | float]],
    path: Path,
) -> None:
    """Write evaluation metrics to a Markdown file."""
    sections = [
        "# Numeric Router Evaluation",
        "",
        f"Git commit: `{get_commit()}`",
        "",
        "Labels: `results/numeric_labels.csv`",
        "",
        "Predictions: `is_numeric(question)`",
        "",
    ]

    for split in ("tune", "report"):
        sections.append(format_metrics(split, results[split]))

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(sections) + "\n", encoding="utf-8")


def show_tune_errors(rows: list[dict[str, str]]) -> None:
    """Print misrouted tuning questions only."""
    errors = []

    for row in rows:
        actual = row["numeric"] == "1"
        predicted = is_numeric(row["question"])

        if actual != predicted:
            errors.append((row, predicted))

    if not errors:
        print("\nNo tuning errors.")
        return

    print("\nTuning errors:")

    for row, predicted in errors:
        error_type = "FP" if predicted else "FN"
        print(f"\n{error_type} | {row['question_id']}")
        print(row["question"])


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate the numeric question router.")
    parser.add_argument(
        "--show-errors",
        action="store_true",
        help="Show misrouted tuning questions only.",
    )
    args = parser.parse_args()

    rows = load_labels(LABELS_FILE)

    rows_by_split: dict[str, list[dict[str, str]]] = defaultdict(list)
    for row in rows:
        rows_by_split[row["split"]].append(row)

    results = {split: calculate_metrics(rows_by_split[split]) for split in ("tune", "report")}

    for split in ("tune", "report"):
        print(format_metrics(split, results[split]))

    write_results(results, OUTPUT_FILE)
    print(f"\nResults written to {OUTPUT_FILE.relative_to(ROOT)}")

    if args.show_errors:
        show_tune_errors(rows_by_split["tune"])


if __name__ == "__main__":
    main()
