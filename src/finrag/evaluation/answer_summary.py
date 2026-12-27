"""Answer accuracy per setup, paired comparisons and provenance checks for one answer run.

    python -m finrag.evaluation.answer_summary --split report --tag main

Reads results/answers_<split>_<tag>.jsonl and results/judgements_<split>_<tag>.jsonl and writes
results/answer_summary_<split>_<tag>.md. Refusals count as not correct; judge errors are left out
of every rate and reported as a count.
"""

import argparse
import logging
import re
import statistics
import subprocess
import sys
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path

from finrag.evaluation import answer_eval
from finrag.evaluation.answer_eval import (
    AnswerRecord,
    JudgementRecord,
    answers_path,
    judgements_path,
    read_records,
)
from finrag.evaluation.bootstrap import Comparison, paired_bootstrap
from finrag.evaluation.compare import parse_pair
from finrag.evaluation.provenance import git_revision

logger = logging.getLogger(__name__)

LABEL_ISSUES_FILE = Path("results/financebench_label_issues.md")

PAIRS = (
    ("hybrid_rerank", "dense"),
    ("dense_rerank", "dense"),
    ("hybrid_rerank_table", "hybrid_rerank"),
    ("dense_rerank", "hybrid_rerank"),
)

_ISSUE_ROW_RE = re.compile(r"^\|\s*(financebench_id_\d+)\s*\|", re.MULTILINE)


@dataclass(frozen=True)
class Graded:
    """One answer joined with its verdict."""

    answer: AnswerRecord
    verdict: str

    @property
    def correct(self) -> bool:
        return self.verdict == "correct"

    @property
    def graded(self) -> bool:
        return self.verdict != "judge_error"


def join(answers: list[AnswerRecord], verdicts: list[JudgementRecord]) -> list[Graded]:
    """Every answer with its verdict; an answer without one is an error, not a silent gap."""
    by_key = {v.key(): v for v in verdicts}
    missing = [a.key() for a in answers if a.key() not in by_key]
    if missing:
        raise ValueError(f"{len(missing)} answers have no verdict yet, e.g. {missing[:3]}")
    return [Graded(a, by_key[a.key()].verdict) for a in answers]


def single_value(values: Iterable[str], what: str) -> str:
    """The one value a run must share (model, prompt, rubric); several mean a mixed run."""
    distinct = sorted(set(values))
    if len(distinct) != 1:
        raise ValueError(f"the run mixes several {what}: {distinct}")
    return distinct[0]


# ---------------------------------------------------------------- per-setup metrics


def _rate(part: int, whole: int) -> float | None:
    return part / whole if whole else None


def percentile(values: list[float], pct: int) -> float | None:
    """Inclusive percentile (pct in 1..99); None without data."""
    if not values:
        return None
    if len(values) == 1:
        return values[0]
    return statistics.quantiles(values, n=100, method="inclusive")[pct - 1]


@dataclass(frozen=True)
class SetupSummary:
    """Accuracy, refusals, citations and latency for one setup."""

    setup: str
    n: int
    judge_errors: int
    accuracy: float | None
    answered_accuracy: float | None
    numeric_accuracy: float | None
    refusal_rate: float | None
    refused_with_gold: int
    refused_without_gold: int
    gold_in_context: float | None
    invalid_citation_answers: int
    reformatted_citations: int
    retrieval_p50_ms: float | None
    retrieval_p95_ms: float | None


def summarize_setup(setup: str, rows: list[Graded]) -> SetupSummary:
    graded = [r for r in rows if r.graded]
    answered = [r for r in graded if not r.answer.refused]
    numeric = [r for r in graded if r.answer.numeric]
    refused = [r for r in rows if r.answer.refused]
    retrieval = [r.answer.retrieval_ms for r in rows]
    return SetupSummary(
        setup=setup,
        n=len(rows),
        judge_errors=len(rows) - len(graded),
        accuracy=_rate(sum(r.correct for r in graded), len(graded)),
        answered_accuracy=_rate(sum(r.correct for r in answered), len(answered)),
        numeric_accuracy=_rate(sum(r.correct for r in numeric), len(numeric)),
        refusal_rate=_rate(len(refused), len(rows)),
        refused_with_gold=sum(r.answer.evidence_in_context for r in refused),
        refused_without_gold=sum(not r.answer.evidence_in_context for r in refused),
        gold_in_context=_rate(sum(r.answer.evidence_in_context for r in rows), len(rows)),
        invalid_citation_answers=sum(bool(r.answer.invalid_citations) for r in rows),
        reformatted_citations=sum(r.answer.reformatted_citations for r in rows),
        retrieval_p50_ms=percentile(retrieval, 50),
        retrieval_p95_ms=percentile(retrieval, 95),
    )


def by_setup(rows: list[Graded]) -> dict[str, list[Graded]]:
    groups: dict[str, list[Graded]] = {}
    for r in rows:
        groups.setdefault(r.answer.setup, []).append(r)
    return dict(sorted(groups.items()))


# ---------------------------------------------------------------- paired comparisons


@dataclass(frozen=True)
class AccuracyPair:
    a: str
    b: str
    subset: str
    n: int
    result: Comparison


def compare_accuracy(
    groups: dict[str, list[Graded]], pairs: Iterable[tuple[str, str]], subset: str = "all"
) -> list[AccuracyPair]:
    """Paired bootstrap of per-question correctness (1/0) on questions both setups have graded."""
    results = []
    for a, b in pairs:
        if a not in groups or b not in groups:
            raise ValueError(f"no answers for {a if a not in groups else b}")

        def correct(setup: str) -> dict[str, float]:
            return {
                r.answer.question_id: float(r.correct)
                for r in groups[setup]
                if r.graded and (subset == "all" or r.answer.numeric)
            }

        values_a, values_b = correct(a), correct(b)
        common = sorted(set(values_a) & set(values_b))
        if not common:
            raise ValueError(f"{a} and {b} share no graded questions")
        result = paired_bootstrap([values_a[q] for q in common], [values_b[q] for q in common])
        results.append(AccuracyPair(a, b, subset, len(common), result))
    return results


# ---------------------------------------------------------------- label issues and provenance


def label_issue_ids(path: Path) -> set[str]:
    """Question ids listed in the label-issues table (an empty set if the file is missing)."""
    if not path.exists():
        return set()
    return set(_ISSUE_ROW_RE.findall(path.read_text(encoding="utf-8")))


def src_differs(a: str, b: str) -> bool:
    """True if src/ differs between two commits (git diff exit code 1)."""
    done = subprocess.run(["git", "diff", "--quiet", a, b, "--", "src"], check=False)
    if done.returncode not in (0, 1):
        raise RuntimeError(f"git diff failed for {a}..{b}")
    return done.returncode == 1


def changed_revisions(revisions: Iterable[str], differs: Callable[[str, str], bool]) -> list[str]:
    """Revisions whose src/ differs from the first one; empty means one code version."""
    ordered = sorted(set(revisions))
    if any(r.endswith("-dirty") for r in ordered):
        raise ValueError(
            f"answers from uncommitted code: {[r for r in ordered if r.endswith('-dirty')]}"
        )
    return [r for r in ordered[1:] if differs(ordered[0], r)]


# ---------------------------------------------------------------- report


def _pct(value: float | None) -> str:
    return "-" if value is None else f"{value:.1%}"


def _ms(value: float | None) -> str:
    return "-" if value is None else f"{value:,.0f}"


def render(
    *,
    split: str,
    tag: str,
    rows: list[Graded],
    summaries: list[SetupSummary],
    pairs: list[AccuracyPair],
    issues_present: set[str],
    issue_summaries: list[SetupSummary],
    provenance: dict[str, str],
    code_note: str,
) -> str:
    n_questions = len({r.answer.question_id for r in rows})
    lines = [
        f"# Answer accuracy: {split} {tag}",
        "",
        f"{len(rows)} answers on {n_questions} questions. Summary computed at "
        f"`{provenance['summary_commit']}`.",
        "",
        "| Setting | Value |",
        "|---|---|",
        *(f"| {k} | `{v}` |" for k, v in provenance.items() if k != "summary_commit"),
        f"| Code (src/) across answer commits | {code_note} |",
        "",
        "## By setup",
        "",
        "Accuracy counts refusals as not correct; answered accuracy leaves refusals out.",
        "Judge errors are left out of every rate. LLM latency is not reported here: in a",
        "rate-limited batch run the limiter's waits fall inside the timed call. Serving",
        "latency is measured on the API instead.",
        "",
        "| Setup | n | Accuracy | Answered acc. | Numeric acc. | Refusals "
        "| Refused, gold in context | Refused, gold missing | Gold in context "
        "| Answers with invalid citations | Reformatted citations "
        "| Retrieval p50 (ms) | Retrieval p95 (ms) | Judge errors |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for s in summaries:
        lines.append(
            f"| {s.setup} | {s.n} | {_pct(s.accuracy)} | {_pct(s.answered_accuracy)} "
            f"| {_pct(s.numeric_accuracy)} | {_pct(s.refusal_rate)} | {s.refused_with_gold} "
            f"| {s.refused_without_gold} | {_pct(s.gold_in_context)} "
            f"| {s.invalid_citation_answers} | {s.reformatted_citations} "
            f"| {_ms(s.retrieval_p50_ms)} | {_ms(s.retrieval_p95_ms)} "
            f"| {s.judge_errors} |"
        )
    lines += [
        "",
        "## Paired comparisons (accuracy, A - B)",
        "",
        "Per-question correctness (1 or 0), paired bootstrap with 10,000 resamples.",
        "Positive differences favour A. Wins / losses count questions only one setup got right.",
        "",
        "| Questions | A - B | n | Diff | 95% CI | Wins / losses |",
        "|---|---|---:|---:|---:|---:|",
    ]
    if not pairs:
        lines.append("| - | no pairs compared | | | | |")
    for p in pairs:
        r = p.result
        lines.append(
            f"| {p.subset} | {p.a} - {p.b} | {p.n} | {r.diff:+.3f} "
            f"| [{r.low:+.3f}, {r.high:+.3f}] | {r.wins} / {r.losses} |"
        )
    lines += ["", "## Label-issue sensitivity", ""]
    if not issues_present:
        lines.append("No question listed in `financebench_label_issues.md` is in this run.")
    else:
        lines += [
            f"Accuracy without {', '.join(sorted(issues_present))}, whose reference answers "
            "disagree with their evidence:",
            "",
            "| Setup | Accuracy | Without label issues |",
            "|---|---:|---:|",
            *(
                f"| {s.setup} | {_pct(s.accuracy)} | {_pct(t.accuracy)} |"
                for s, t in zip(summaries, issue_summaries, strict=True)
            ),
        ]
    return "\n".join(lines).rstrip() + "\n"


def build_report(
    split: str,
    tag: str,
    answers: list[AnswerRecord],
    verdicts: list[JudgementRecord],
    pairs: Iterable[tuple[str, str]],
    issues: set[str],
    differs: Callable[[str, str], bool],
    summary_commit: str,
) -> str:
    """Everything except file I/O, so it can be tested with plain records."""
    rows = join(answers, verdicts)
    provenance = {
        "summary_commit": summary_commit,
        "Answer model": single_value((a.model for a in answers), "answer models"),
        "Prompt version": single_value((a.prompt_version for a in answers), "prompt versions"),
        "Context chunks (k)": single_value((str(a.k) for a in answers), "k values"),
        "Judge model": single_value((v.judge_model for v in verdicts), "judge models"),
        "Judge rubric": single_value((v.judge_version for v in verdicts), "rubric versions"),
    }
    revisions = {a.revision for a in answers}
    changed = changed_revisions(revisions, differs)
    code_note = (
        f"identical across {len(revisions)} commit(s)"
        if not changed
        else f"**differs** in {', '.join(changed)}"
    )

    groups = by_setup(rows)
    summaries = [summarize_setup(setup, group) for setup, group in groups.items()]
    pair_list = list(pairs)
    compared = compare_accuracy(groups, pair_list) + compare_accuracy(groups, pair_list, "numeric")

    present = issues & {r.answer.question_id for r in rows}
    issue_summaries = [
        summarize_setup(setup, [r for r in group if r.answer.question_id not in present])
        for setup, group in groups.items()
    ]
    return render(
        split=split,
        tag=tag,
        rows=rows,
        summaries=summaries,
        pairs=compared,
        issues_present=present,
        issue_summaries=issue_summaries,
        provenance=provenance,
        code_note=code_note,
    )


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument("--split", choices=["tune", "report"], required=True)
    parser.add_argument("--tag", required=True)
    parser.add_argument(
        "--pairs",
        nargs="*",
        type=parse_pair,
        default=list(PAIRS),
        metavar="A:B",
        help="setup pairs to compare (default: the pre-registered pairs; none: --pairs alone)",
    )
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    report = build_report(
        args.split,
        args.tag,
        read_records(answers_path(args.split, args.tag), AnswerRecord),
        read_records(judgements_path(args.split, args.tag), JudgementRecord),
        args.pairs,
        label_issue_ids(LABEL_ISSUES_FILE),
        src_differs,
        git_revision(),
    )
    out = answer_eval.RESULTS_DIR / f"answer_summary_{args.split}_{args.tag}.md"
    out.write_text(report, encoding="utf-8")
    print(report)
    logger.info("written to %s", out)
    sys.exit(0)


if __name__ == "__main__":
    main()
