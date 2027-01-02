"""Retrieval regression gate for CI: a small real evaluation against a committed baseline.

    uv run python -m finrag.evaluation.ci_eval                    # compare; exit 1 on a drop
    uv run python -m finrag.evaluation.ci_eval --update-baseline  # after an intended change

Indexes the fixture (`scripts/make_ci_fixture.py`) into an in-memory Qdrant with the real
embedding and reranker models, runs the gated setups in single-filing scope, and compares the
mean Recall@5 and MRR@10 with `tests/fixtures/ci/baseline.json`. Unit tests check that code
runs; this checks that retrieval quality did not silently get worse.
"""

import argparse
import json
import logging
import statistics
import sys
from pathlib import Path

from qdrant_client import QdrantClient

from finrag.evaluation.financebench import load_questions
from finrag.evaluation.retrieval_eval import score
from finrag.indexing.build import index_chunks
from finrag.indexing.embedders import load_embedders
from finrag.indexing.qdrant_store import ensure_collection
from finrag.jsonl import read_jsonl
from finrag.retrieval.pipeline import SETUPS, build_retriever
from finrag.schemas import Chunk
from finrag.settings import get_settings

logger = logging.getLogger(__name__)

FIXTURE_DIR = Path("tests/fixtures/ci")
BASELINE = FIXTURE_DIR / "baseline.json"
COLLECTION = "ci_fixture"
SETUPS_GATED = ("dense", "dense_rerank")
METRICS = ("recall_at_5", "mrr_at_10")
# Allowed drop per metric. Recall@5 moves in steps of about 0.1 on 10 questions, so any lost
# question fails; MRR gets a little room for ties broken differently on another CPU.
TOLERANCE = {"recall_at_5": 0.0, "mrr_at_10": 0.02}

Metrics = dict[str, dict[str, float]]


def evaluate(fixture: Path = FIXTURE_DIR) -> Metrics:
    """Mean metrics per gated setup on the fixture, with an in-memory index."""
    settings = get_settings().model_copy(update={"collection": COLLECTION})
    questions = load_questions(fixture / "questions.jsonl")
    chunks = read_jsonl(fixture / "chunks.jsonl", Chunk)
    client = QdrantClient(":memory:")
    try:
        ensure_collection(client, COLLECTION)
        index_chunks(
            client, COLLECTION, chunks, load_embedders(settings.embed_model), settings.embed_header
        )
        retriever = build_retriever(settings, client)
        metrics: Metrics = {}
        for setup in SETUPS_GATED:
            rows = [
                score(
                    question,
                    "single",
                    setup,
                    retriever.search(question.question, SETUPS[setup], doc_name=question.doc_name),
                    numeric=False,
                )
                for question in questions
            ]
            metrics[setup] = {
                metric: round(statistics.fmean(getattr(row, metric) for row in rows), 4)
                for metric in METRICS
            }
        return metrics
    finally:
        client.close()


def regressions(current: Metrics, baseline: Metrics) -> list[str]:
    """One line per metric that fell below its baseline by more than the tolerance."""
    failures = []
    for setup, values in baseline.items():
        for metric, expected in values.items():
            got = current.get(setup, {}).get(metric)
            if got is None:
                failures.append(f"{setup} {metric}: missing (baseline {expected:.3f})")
            elif got < expected - TOLERANCE.get(metric, 0.0):
                failures.append(f"{setup} {metric}: {got:.3f} < baseline {expected:.3f}")
    return failures


def report(current: Metrics, baseline: Metrics) -> str:
    lines = ["| Setup | Metric | Baseline | Now | Change |", "|---|---|---:|---:|---:|"]
    for setup, values in current.items():
        for metric, got in values.items():
            expected = baseline.get(setup, {}).get(metric)
            change = "" if expected is None else f"{got - expected:+.3f}"
            base = "" if expected is None else f"{expected:.3f}"
            lines.append(f"| {setup} | {metric} | {base} | {got:.3f} | {change} |")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument("--update-baseline", action="store_true")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    current = evaluate()
    if args.update_baseline:
        BASELINE.write_text(json.dumps(current, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(report(current, {}))
        print(f"baseline written to {BASELINE}")
        return
    baseline: Metrics = json.loads(BASELINE.read_text(encoding="utf-8"))
    print(report(current, baseline))
    failures = regressions(current, baseline)
    if failures:
        print("\nRetrieval regression:\n" + "\n".join(f"- {f}" for f in failures))
        sys.exit(1)
    print("\nNo regression against the baseline.")


if __name__ == "__main__":
    main()
