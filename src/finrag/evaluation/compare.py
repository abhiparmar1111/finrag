"""Paired statistical comparisons between retrieval setups."""

import argparse
import csv
import re
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

from finrag.evaluation.bootstrap import Comparison, paired_bootstrap
from finrag.evaluation.provenance import git_revision

RESULTS_DIR = Path("results")

PAIRS = (
    ("dense", "bm25"),
    ("hybrid", "dense"),
    ("hybrid_rerank", "hybrid"),
    ("hybrid_rerank", "dense"),
)

METRICS = ("recall_at_5", "mrr_at_10")
SCOPES = ("all", "single")


@dataclass(frozen=True)
class PairResult:
    """Paired comparison results for one scope, setup pair, and metric."""

    scope: str
    a: str
    b: str
    metric: str
    result: Comparison


def read_rows(path: Path) -> list[dict[str, str]]:
    """Read per-question evaluation results."""
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def run_commit(run: str) -> str:
    """Read the commit recorded in the run's Markdown header."""
    path = RESULTS_DIR / f"retrieval_{run}.md"
    text = path.read_text(encoding="utf-8")

    match = re.search(r"Commit `([^`]+)`", text)
    if match is None:
        raise ValueError(f"no commit found in retrieval_{run}.md")

    return match.group(1)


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
) -> list[PairResult]:
    """Calculate paired bootstrap comparisons."""
    comparisons: list[PairResult] = []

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
                a_values = [values_a[qid][metric] for qid in question_ids]
                b_values = [values_b[qid][metric] for qid in question_ids]

                comparisons.append(
                    PairResult(
                        scope=scope,
                        a=setup_a,
                        b=setup_b,
                        metric=metric,
                        result=paired_bootstrap(a_values, b_values),
                    )
                )

    return comparisons


def against_rows(
    rows: list[dict[str, str]], other: list[dict[str, str]], other_run: str
) -> tuple[list[dict[str, str]], tuple[tuple[str, str], ...]]:
    """Rows of both runs, the other run's setups renamed 'setup@run', and one pair per setup
    that both runs have: (setup, setup@other_run). Used to compare two indexes or configs."""
    renamed = [{**row, "setup": f"{row['setup']}@{other_run}"} for row in other]
    ours = {row["setup"] for row in rows}
    theirs = {row["setup"] for row in other}
    shared = sorted(ours & theirs)
    if not shared:
        raise ValueError(f"no setup is in both runs: {sorted(ours)} vs {sorted(theirs)}")
    return [*rows, *renamed], tuple((setup, f"{setup}@{other_run}") for setup in shared)


def parse_pair(text: str) -> tuple[str, str]:
    """'dense_rerank:dense' -> ('dense_rerank', 'dense')."""
    a, sep, b = text.partition(":")
    if not (sep and a and b):
        raise argparse.ArgumentTypeError(f"expected A:B, got {text!r}")
    return a, b


def render_markdown(
    comparisons: list[PairResult],
    data_commit: str,
    comparison_commit: str,
    run_name: str,
    subset: str,
) -> str:
    """Render comparisons as a Markdown report."""
    lines = [
        f"# Retrieval comparisons: {run_name} ({subset} questions)",
        "",
        f"Data from commit `{data_commit}`; comparisons computed at `{comparison_commit}`.",
        "",
        "Positive differences favour setup A; negative differences favour setup B.",
        "",
        "| Scope | A - B | Metric | Diff | 95% CI | Wins / losses |",
        "|---|---|---|---:|---:|---:|",
    ]

    for row in comparisons:
        result = row.result

        lines.append(
            f"| {row.scope} "
            f"| {row.a} - {row.b} "
            f"| {row.metric} "
            f"| {result.diff:+.4f} "
            f"| [{result.low:+.4f}, {result.high:+.4f}] "
            f"| {result.wins} / {result.losses} |"
        )

    lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> None:
    """Run paired comparisons for an evaluation run."""
    parser = argparse.ArgumentParser(description="Compare retrieval setups using paired bootstrap.")
    parser.add_argument("--run", required=True, help="Evaluation run name, e.g. tune_baseline")
    parser.add_argument(
        "--pairs",
        nargs="+",
        type=parse_pair,
        default=list(PAIRS),
        metavar="A:B",
        help="setup pairs to compare (default: the baseline pairs)",
    )
    parser.add_argument(
        "--against",
        metavar="RUN",
        help="compare each setup with the same setup in another run (replaces --pairs)",
    )
    parser.add_argument(
        "--subset",
        choices=("all", "numeric"),
        default="all",
        help="Question subset to compare.",
    )

    args = parser.parse_args(argv)

    input_path = RESULTS_DIR / f"retrieval_{args.run}_per_question.csv"

    if not input_path.exists():
        raise FileNotFoundError(f"Evaluation CSV not found: {input_path}")

    rows = read_rows(input_path)
    pairs = tuple(args.pairs)
    data_commit = run_commit(args.run)
    run_name = args.run
    if args.against:
        other_path = RESULTS_DIR / f"retrieval_{args.against}_per_question.csv"
        if not other_path.exists():
            raise FileNotFoundError(f"Evaluation CSV not found: {other_path}")
        rows, pairs = against_rows(rows, read_rows(other_path), args.against)
        data_commit = f"{data_commit}` vs `{run_commit(args.against)}"
        run_name = f"{args.run} vs {args.against}"

    if args.subset == "numeric":
        if not rows or "numeric" not in rows[0]:
            raise ValueError(f"{input_path} has no numeric column; rerun the evaluation")

        rows = [row for row in rows if row["numeric"] == "True"]

        if not rows:
            raise ValueError(f"No numeric questions found in {input_path}")

    groups = group_metrics(rows)
    comparisons = compare_rows(groups, pairs=pairs)

    comparison_commit = git_revision()

    markdown = render_markdown(
        comparisons,
        data_commit,
        comparison_commit,
        run_name,
        args.subset,
    )

    suffix = "" if args.subset == "all" else f"_{args.subset}"
    versus = f"_vs_{args.against}" if args.against else ""
    output_path = RESULTS_DIR / f"retrieval_{args.run}{versus}_comparisons{suffix}.md"

    output_path.write_text(markdown, encoding="utf-8")

    print(f"Comparisons written to: {output_path}")


if __name__ == "__main__":
    main()
