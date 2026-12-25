"""Run retrieval setups on a question split; write per-question rows and a summary table."""

import argparse
import csv
import logging
import math
import statistics as st
from collections import defaultdict
from dataclasses import asdict, dataclass, replace
from pathlib import Path

from finrag.evaluation.download import QUESTIONS_FILE
from finrag.evaluation.financebench import Question, load_questions
from finrag.evaluation.provenance import git_revision
from finrag.evaluation.retrieval_metrics import Page, recall_at_k, reciprocal_rank, unique_pages
from finrag.evaluation.router_eval import LABELS_FILE, load_labels
from finrag.evaluation.split import load_split
from finrag.indexing.qdrant_store import check_ready, open_client
from finrag.retrieval.pipeline import SETUPS, RetrievalResult, build_retriever
from finrag.schemas import SearchHit
from finrag.settings import get_settings

logger = logging.getLogger(__name__)

RESULTS_DIR = Path("results")
SCOPES = ("single", "all")


@dataclass(frozen=True)
class EvalRow:
    """Metrics for one question, in one scope (single filing / all filings), for one setup."""

    question_id: str
    question_type: str
    scope: str
    setup: str
    recall_at_5: float
    recall_at_10: float
    mrr_at_10: float
    pool_recall: float
    latency_ms: float
    top_pages: str
    routed: bool
    numeric: bool


def pages_of(hits: list[SearchHit]) -> list[Page]:
    """Unique (doc_name, page) pairs in rank order."""
    return unique_pages((hit.chunk.doc_name, hit.chunk.page) for hit in hits)


def score(
    question: Question,
    scope: str,
    setup: str,
    result: RetrievalResult,
    numeric: bool,
) -> EvalRow:
    """Score one retrieval result against the question's evidence pages."""

    gold = question.evidence_pages
    ranked = pages_of(result.hits)
    pool = pages_of(result.candidates)

    return EvalRow(
        question_id=question.financebench_id,
        question_type=question.question_type,
        scope=scope,
        setup=setup,
        recall_at_5=recall_at_k(ranked, gold, 5),
        recall_at_10=recall_at_k(ranked, gold, 10),
        mrr_at_10=reciprocal_rank(ranked, gold, 10),
        pool_recall=recall_at_k(pool, gold, len(pool)),
        latency_ms=result.timings_ms["total"],
        top_pages=";".join(f"{doc}:{page}" for doc, page in ranked[:5]),
        routed=result.routed,
        numeric=numeric,
    )


def p95(values: list[float]) -> float:
    """95th percentile by the nearest-rank method."""
    ordered = sorted(values)
    return ordered[math.ceil(0.95 * len(ordered)) - 1]


def numeric_labels() -> dict[str, bool]:
    """Hand labels (evaluation only; the pipeline never sees them)."""
    return {
        row["question_id"].strip(): row["numeric"].strip() == "1"
        for row in load_labels(LABELS_FILE)
    }


def summarize(rows: list[EvalRow]) -> list[dict[str, str | float | int]]:
    """Mean metrics and latency percentiles per (scope, setup), in first-seen order."""
    groups: dict[tuple[str, str], list[EvalRow]] = defaultdict(list)
    for row in rows:
        groups[(row.scope, row.setup)].append(row)
    return [
        {
            "scope": scope,
            "setup": setup,
            "n": len(group),
            "recall@5": st.mean(r.recall_at_5 for r in group),
            "recall@10": st.mean(r.recall_at_10 for r in group),
            "mrr@10": st.mean(r.mrr_at_10 for r in group),
            "pool_recall": st.mean(r.pool_recall for r in group),
            "routed": st.mean(r.routed for r in group),
            "latency_p50_ms": st.median(r.latency_ms for r in group),
            "latency_p95_ms": p95([r.latency_ms for r in group]),
        }
        for (scope, setup), group in groups.items()
    ]


def table_lines(summary: list[dict[str, str | float | int]]) -> list[str]:
    """One results table in Markdown."""
    lines = [
        (
            "| Scope | Setup | Recall@5 | Recall@10 | MRR@10 | Pool recall "
            "| Routed | p50 ms | p95 ms |"
        ),
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]

    for s in summary:
        lines.append(
            f"| {s['scope']} | {s['setup']} | {s['recall@5']:.3f} | "
            f"{s['recall@10']:.3f} | {s['mrr@10']:.3f} | "
            f"{s['pool_recall']:.3f} | {s['routed']:.2f} | "
            f"{s['latency_p50_ms']:.0f} | {s['latency_p95_ms']:.0f} |"
        )

    return lines


def write_results(
    name: str,
    rows: list[EvalRow],
    summary: list[dict[str, str | float | int]],
    numeric_summary: list[dict[str, str | float | int]],
    revision: str,
    reranker_model: str,
    candidates: str,
) -> Path:
    """Per-question CSV, summary CSV and a Markdown table. Return the Markdown path."""
    RESULTS_DIR.mkdir(exist_ok=True)
    with (RESULTS_DIR / f"retrieval_{name}_per_question.csv").open(
        "w", newline="", encoding="utf-8"
    ) as f:
        writer = csv.DictWriter(f, fieldnames=list(asdict(rows[0])))
        writer.writeheader()
        writer.writerows(asdict(row) for row in rows)
    with (RESULTS_DIR / f"retrieval_{name}_summary.csv").open(
        "w", newline="", encoding="utf-8"
    ) as f:
        writer = csv.DictWriter(f, fieldnames=list(summary[0]))
        writer.writeheader()
        writer.writerows(summary)
    with (RESULTS_DIR / f"retrieval_{name}_summary_numeric.csv").open(
        "w", newline="", encoding="utf-8"
    ) as f:
        writer = csv.DictWriter(f, fieldnames=list(numeric_summary[0]))
        writer.writeheader()
        writer.writerows(numeric_summary)

    lines = [
        f"# Retrieval results: {name}",
        "",
        f"Commit `{revision}`; page-level metrics.",
        f"Reranker `{reranker_model}`; candidate pool {candidates}.",
        "",
        f"## All questions ({summary[0]['n']} per row)",
        "",
        *table_lines(summary),
        "",
        f"## Numeric questions, hand-labelled ({numeric_summary[0]['n']} per row)",
        "",
        *table_lines(numeric_summary),
    ]
    path = RESULTS_DIR / f"retrieval_{name}.md"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def main() -> None:
    """Evaluate the chosen setups on the tuning or reporting split."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", choices=["tune", "report"], required=True)
    parser.add_argument("--setups", nargs="+", choices=list(SETUPS), default=list(SETUPS))
    parser.add_argument("--tag", default="baseline", help="name for this run's result files")
    parser.add_argument(
        "--candidates", type=int, default=None, help="override the candidate pool size"
    )
    parser.add_argument(
        "--table-candidates", type=int, default=None, help="override the table route's pool size"
    )
    args = parser.parse_args()
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s"
    )
    logging.getLogger("httpx").setLevel(logging.WARNING)
    revision = git_revision()
    if args.split == "report" and revision.endswith("-dirty"):
        parser.error("commit your changes before the report run")

    settings = get_settings()
    tune, report = load_split()
    wanted = tune if args.split == "tune" else report
    questions = [
        q
        for q in load_questions(settings.data_dir / "raw" / "financebench" / QUESTIONS_FILE)
        if q.financebench_id in wanted
    ]
    labels = numeric_labels()
    configs = {name: SETUPS[name] for name in args.setups}
    if args.candidates is not None:
        configs = {n: replace(c, candidates=args.candidates) for n, c in configs.items()}
    if args.table_candidates is not None:
        configs = {
            n: replace(c, table_candidates=args.table_candidates) if c.table_route != "off" else c
            for n, c in configs.items()
        }
    pool_sizes = ", ".join(sorted({str(c.candidates) for c in configs.values()}))
    client = open_client(settings.data_dir / "qdrant", settings.qdrant_url)
    try:
        n_points = check_ready(client, settings.collection)
        logger.info("collection %r has %d points", settings.collection, n_points)
        retriever = build_retriever(settings, client)
        retriever.search("warm-up query", SETUPS["hybrid_rerank"])
        rows: list[EvalRow] = []
        for i, question in enumerate(questions, start=1):
            for scope in SCOPES:
                doc_name = question.doc_name if scope == "single" else None
                for setup in args.setups:
                    result = retriever.search(question.question, configs[setup], doc_name=doc_name)
                    rows.append(
                        score(
                            question,
                            scope,
                            setup,
                            result,
                            labels[question.financebench_id],
                        )
                    )
            logger.info("[%d/%d] %s", i, len(questions), question.financebench_id)
    finally:
        client.close()

    path = write_results(
        f"{args.split}_{args.tag}",
        rows,
        summarize(rows),
        summarize([row for row in rows if row.numeric]),
        revision,
        reranker_model=settings.reranker_model,
        candidates=pool_sizes,
    )
    print(path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
