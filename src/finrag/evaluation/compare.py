"""Paired statistical comparisons between retrieval setups."""

import argparse
import csv
from collections import defaultdict
from pathlib import Path
from typing import cast

from finrag.evaluation.bootstrap import paired_bootstrap
from finrag.evaluation.retrieval_eval import git_revision

RESULTS_DIR = Path("results")

PAIRS = (
    ("dense", "bm25"),
    ("hybrid", "dense"),
    ("hybrid_rerank", "hybrid"),
    ("hybrid_rerank", "dense"),
)

METRICS = ("recall_at_5", "mrr_at_10")
SCOPES = ("all", "single")


def read_rows(path: Path) -> list[dict[str, str]]:
    """Read per-question evaluation results."""
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def group_metrics(
    rows: list[dict[str, str]],
) -> dict[tuple[str, str], dict[str, dict[str, float]]]:
    """Group metric values by (scope, setup), indexed by question_id."""
    groups: dict[tuple[str, str], dict[str, dict[str, float]]] = defaultdict(dict)

    for row in rows:
        key = (row["scope"], row["setup"])
        question_id = row["question_id"]

        if question_id in groups[key]:
            raise ValueError(
                f"Duplicate question_id {question_id!r} "
                f"for scope={row['scope']!r}, setup={row['setup']!r}"
            )

        groups[key][question_id] = {metric: float(row[metric]) for metric in METRICS}

    return groups


def compare_rows(
    groups: dict[tuple[str, str], dict[str, dict[str, float]]],
    pairs: tuple[tuple[str, str], ...] = PAIRS,
    scopes: tuple[str, ...] = SCOPES,
) -> list[dict[str, object]]:
    """Calculate paired bootstrap comparisons."""
    comparisons: list[dict[str, object]] = []

    for scope in scopes:
        for setup_a, setup_b in pairs:
            values_a = groups.get((scope, setup_a))
            values_b = groups.get((scope, setup_b))

            if values_a is None or values_b is None:
                raise ValueError(f"Missing comparison data for {scope}: {setup_a} vs {setup_b}")

            ids_a = set(values_a)
            ids_b = set(values_b)

            if ids_a != ids_b:
                raise ValueError(
                    f"Question IDs differ for {scope}: "
                    f"{setup_a} vs {setup_b}. "
                    f"Missing from {setup_b}: {sorted(ids_a - ids_b)}; "
                    f"missing from {setup_a}: {sorted(ids_b - ids_a)}"
                )

            question_ids = sorted(ids_a)

            for metric in METRICS:
                a = [values_a[qid][metric] for qid in question_ids]
                b = [values_b[qid][metric] for qid in question_ids]

                result = paired_bootstrap(a, b)

                comparisons.append(
                    {
                        "scope": scope,
                        "a": setup_a,
                        "b": setup_b,
                        "metric": metric,
                        "diff": result.diff,
                        "low": result.low,
                        "high": result.high,
                        "wins": result.wins,
                        "losses": result.losses,
                    }
                )

    return comparisons


def format_ci(result: dict[str, object]) -> str:
    """Format bootstrap confidence interval."""
    low = cast(float, result["low"])
    high = cast(float, result["high"])
    return f"[{low:+.4f}, {high:+.4f}]"


def render_markdown(
    comparisons: list[dict[str, object]],
    commit: str,
    run_name: str,
) -> str:
    """Render comparisons as a Markdown report."""
    lines = [
        f"# Retrieval comparisons: {run_name}",
        "",
        f"Commit: `{commit}`",
        "",
        "Positive differences favour setup A; negative differences favour setup B.",
        "",
        "| Scope | A - B | Metric | Diff | 95% CI | Wins / losses |",
        "|---|---|---|---:|---:|---:|",
    ]

    for result in comparisons:
        lines.append(
            f"| {result['scope']} "
            f"| {result['a']} - {result['b']} "
            f"| {result['metric']} "
            f"| {cast(float, result['diff']):+.4f} "
            f"| {format_ci(result)} "
            f"| {result['wins']} / {result['losses']} |"
        )

    lines.append("")
    return "\n".join(lines)


def main() -> None:
    """Run paired comparisons for an evaluation run."""
    parser = argparse.ArgumentParser(description="Compare retrieval setups using paired bootstrap.")
    parser.add_argument(
        "--run",
        required=True,
        help="Evaluation run name, e.g. tune_baseline",
    )
    args = parser.parse_args()

    input_path = RESULTS_DIR / f"retrieval_{args.run}_per_question.csv"
    output_path = RESULTS_DIR / f"retrieval_{args.run}_comparisons.md"

    if not input_path.exists():
        raise FileNotFoundError(f"Evaluation CSV not found: {input_path}")

    rows = read_rows(input_path)
    groups = group_metrics(rows)
    comparisons = compare_rows(groups)

    commit = git_revision()
    markdown = render_markdown(comparisons, commit, args.run)

    output_path.write_text(markdown, encoding="utf-8")

    print(f"Comparisons written to: {output_path}")


if __name__ == "__main__":
    main()
