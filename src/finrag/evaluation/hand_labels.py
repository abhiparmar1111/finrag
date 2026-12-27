"""Blind hand labels that validate the LLM judge: a sampled label sheet, then agreement.

    python -m finrag.evaluation.hand_labels sheet --split report --tag main
    python -m finrag.evaluation.hand_labels agreement --split report --tag main

The sheet shows question, reference and answer but never the judge's verdict, so the labels
are independent of the judge. Labels go in a CSV (correct / incorrect, same rubric as the judge).
"""

import argparse
import csv
import logging
import random
import sys
from collections import Counter, defaultdict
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
from finrag.evaluation.download import QUESTIONS_FILE
from finrag.evaluation.financebench import load_questions
from finrag.evaluation.split import load_split
from finrag.settings import get_settings

logger = logging.getLogger(__name__)

LABELS = ("correct", "incorrect")
CSV_FIELDS = ("question_id", "setup", "scope", "k", "label", "note")
DEFAULT_N = 30
DEFAULT_SEED = 2026

Key = tuple[str, str, str, int]


def labels_path(split: str, tag: str) -> Path:
    return answer_eval.RESULTS_DIR / f"hand_labels_{split}_{tag}.csv"


def sheet_path(split: str, tag: str) -> Path:
    return answer_eval.RESULTS_DIR / f"label_sheet_{split}_{tag}.md"


def agreement_path(split: str, tag: str) -> Path:
    return answer_eval.RESULTS_DIR / f"judge_agreement_{split}_{tag}.md"


def sample_answers(answers: list[AnswerRecord], n: int, seed: int) -> list[AnswerRecord]:
    """n answers from n different questions, refusals excluded, reproducible from the seed.

    Questions are shuffled with the seed; for each, one non-refused setup is picked at random.
    Refusals are skipped because code, not the judge, decides them: there is nothing to validate.
    """
    by_question: dict[str, list[AnswerRecord]] = defaultdict(list)
    for answer in answers:
        by_question[answer.question_id].append(answer)

    rng = random.Random(seed)
    order = sorted(by_question)
    rng.shuffle(order)
    picked: list[AnswerRecord] = []
    for question_id in order:
        options = sorted(
            (a for a in by_question[question_id] if not a.refused), key=lambda a: a.key()
        )
        if options:
            picked.append(rng.choice(options))
        if len(picked) == n:
            return picked
    raise ValueError(f"only {len(picked)} questions have a non-refused answer; asked for {n}")


def has_labels(path: Path) -> bool:
    """True if a label CSV exists and at least one label is filled in."""
    if not path.exists():
        return False
    with path.open(encoding="utf-8", newline="") as f:
        return any(row["label"].strip() for row in csv.DictReader(f))


def write_label_csv(path: Path, picks: list[AnswerRecord]) -> None:
    """One row per sampled answer, label and note empty."""
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_FIELDS)
        writer.writeheader()
        for a in picks:
            writer.writerow(
                {"question_id": a.question_id, "setup": a.setup, "scope": a.scope, "k": a.k}
                | {"label": "", "note": ""}
            )


def write_sheet(
    path: Path, picks: list[AnswerRecord], gold_pages: dict[str, list[tuple[str, int]]]
) -> None:
    """The reading sheet: question, reference, answer and the gold pages. No judge verdict."""
    lines = [
        "# Hand-label sheet (blind: no judge verdicts)",
        "",
        "Write `correct` or `incorrect` in the CSV's `label` column, using the judge's rubric",
        "(`JUDGE_PROMPT` in `src/finrag/evaluation/judge.py`). Pages are 1-based, as in the PDF.",
        "",
    ]
    for i, a in enumerate(picks, start=1):
        pages = ", ".join(f"{doc} p. {page + 1}" for doc, page in gold_pages.get(a.question_id, []))
        quoted = "\n".join(f"> {line}" for line in a.text.splitlines())
        lines += [
            f"## {i}. {a.question_id} | {a.setup}",
            "",
            f"**Gold evidence:** {pages or 'none listed'}",
            "",
            f"**Question:** {a.question}",
            "",
            f"**Reference:** {a.reference}",
            "",
            "**Answer:**",
            "",
            quoted,
            "",
        ]
    path.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")


def read_labels(path: Path) -> dict[Key, tuple[str, str]]:
    """(label, note) per answer key; every row must have a valid label."""
    labels: dict[Key, tuple[str, str]] = {}
    missing: list[str] = []
    with path.open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            label = row["label"].strip().lower()
            if not label:
                missing.append(row["question_id"])
                continue
            if label not in LABELS:
                raise ValueError(f"{row['question_id']}: label {label!r} is not one of {LABELS}")
            key = (row["question_id"], row["scope"], row["setup"], int(row["k"]))
            labels[key] = (label, row["note"].strip())
    if missing:
        raise ValueError(f"{len(missing)} rows have no label yet: {', '.join(missing)}")
    return labels


def cohen_kappa(pairs: list[tuple[str, str]]) -> float | None:
    """Agreement corrected for chance: (p_observed - p_chance) / (1 - p_chance).

    None when it is undefined: no pairs, or both raters used a single class (p_chance = 1).
    """
    n = len(pairs)
    if n == 0:
        return None
    observed = sum(a == b for a, b in pairs) / n
    first, second = Counter(a for a, _ in pairs), Counter(b for _, b in pairs)
    chance = sum(first[c] * second[c] for c in LABELS) / (n * n)
    if chance == 1:
        return None
    return (observed - chance) / (1 - chance)


@dataclass(frozen=True)
class Agreement:
    """Human-vs-judge agreement on one group of answers."""

    n: int
    agree: int
    kappa: float | None
    table: Counter[tuple[str, str]]

    @property
    def rate(self) -> float:
        return self.agree / self.n if self.n else 0.0


def agreement(pairs: list[tuple[str, str]]) -> Agreement:
    """Pairs are (human label, judge verdict)."""
    return Agreement(
        n=len(pairs),
        agree=sum(h == j for h, j in pairs),
        kappa=cohen_kappa(pairs),
        table=Counter(pairs),
    )


@dataclass(frozen=True)
class Comparison:
    """One labelled answer next to the judge's verdict."""

    key: Key
    numeric: bool
    human: str
    judge: str
    note: str
    reason: str


def compare(
    labels: dict[Key, tuple[str, str]],
    verdicts: dict[Key, JudgementRecord],
    numeric: dict[Key, bool],
) -> list[Comparison]:
    """Join labels with verdicts; every labelled answer must have a verdict."""
    unjudged = [key for key in labels if key not in verdicts]
    if unjudged:
        raise ValueError(f"{len(unjudged)} labelled answers have no verdict yet: {unjudged[:5]}")
    return [
        Comparison(key, numeric[key], human, verdicts[key].verdict, note, verdicts[key].reason)
        for key, (human, note) in sorted(labels.items())
    ]


def _fmt_kappa(kappa: float | None) -> str:
    return "undefined" if kappa is None else f"{kappa:.2f}"


def agreement_report(rows: list[Comparison], split: str, tag: str) -> str:
    """Markdown: agreement overall and by question type, the 2x2 table, every disagreement."""
    graded = [r for r in rows if r.judge in LABELS]
    errors = len(rows) - len(graded)
    groups = {
        "all": graded,
        "numeric": [r for r in graded if r.numeric],
        "non-numeric": [r for r in graded if not r.numeric],
    }
    lines = [
        f"# Judge agreement: {split} {tag}",
        "",
        f"{len(rows)} hand-labelled answers; {errors} judge errors excluded.",
        "",
        "| Questions | n | Agree | Agreement | Cohen's kappa |",
        "|---|---|---|---|---|",
    ]
    for name, group in groups.items():
        a = agreement([(r.human, r.judge) for r in group])
        lines.append(f"| {name} | {a.n} | {a.agree} | {a.rate:.1%} | {_fmt_kappa(a.kappa)} |")

    table = agreement([(r.human, r.judge) for r in graded]).table
    lines += [
        "",
        "| Human \\ Judge | correct | incorrect |",
        "|---|---|---|",
        *(f"| {h} | {table[(h, 'correct')]} | {table[(h, 'incorrect')]} |" for h in LABELS),
        "",
        "## Disagreements",
        "",
    ]
    disagreements = [r for r in rows if r.human != r.judge]
    if not disagreements:
        lines.append("None.")
    for r in disagreements:
        question_id, _, setup, _ = r.key
        lines += [
            f"- **{question_id}** ({setup}, {'numeric' if r.numeric else 'non-numeric'}): "
            f"human **{r.human}**, judge **{r.judge}**",
            f"  - judge: {r.reason}",
            *([f"  - note: {r.note}"] if r.note else []),
        ]
    return "\n".join(lines).rstrip() + "\n"


def sheet_command(args: argparse.Namespace) -> int:
    csv_out, sheet_out = labels_path(args.split, args.tag), sheet_path(args.split, args.tag)
    if has_labels(csv_out):
        logger.error("%s already holds labels; it is never overwritten", csv_out)
        return 2

    answers = read_records(answers_path(args.split, args.tag), AnswerRecord)
    tune, report = load_split()
    expected = len(tune if args.split == "tune" else report)
    answered = len({a.question_id for a in answers})
    if answered < expected and not args.allow_incomplete:
        logger.error(
            "only %d of %d questions have answers; sampling now would favour the first "
            "companies (use --allow-incomplete only for testing)",
            answered,
            expected,
        )
        return 2

    picks = sample_answers(answers, args.n, args.seed)
    settings = get_settings()
    questions = load_questions(settings.data_dir / "raw" / "financebench" / QUESTIONS_FILE)
    gold = {q.financebench_id: sorted(q.evidence_pages) for q in questions}
    write_label_csv(csv_out, picks)
    write_sheet(sheet_out, picks, gold)
    logger.info(
        "%d answers sampled (seed %d): fill %s, read %s", len(picks), args.seed, csv_out, sheet_out
    )
    return 0


def agreement_command(args: argparse.Namespace) -> int:
    labels = read_labels(labels_path(args.split, args.tag))
    verdicts = {
        j.key(): j for j in read_records(judgements_path(args.split, args.tag), JudgementRecord)
    }
    numeric = {
        a.key(): a.numeric for a in read_records(answers_path(args.split, args.tag), AnswerRecord)
    }
    report = agreement_report(compare(labels, verdicts, numeric), args.split, args.tag)
    out = agreement_path(args.split, args.tag)
    out.write_text(report, encoding="utf-8")
    print(report)
    logger.info("written to %s", out)
    return 0


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    sub = parser.add_subparsers(dest="command", required=True)
    sheet = sub.add_parser("sheet", help="sample answers into a blind label sheet and CSV")
    sheet.add_argument("--split", choices=["tune", "report"], required=True)
    sheet.add_argument("--tag", required=True)
    sheet.add_argument("--n", type=int, default=DEFAULT_N)
    sheet.add_argument("--seed", type=int, default=DEFAULT_SEED)
    sheet.add_argument("--allow-incomplete", action="store_true", help="testing only")
    agree = sub.add_parser("agreement", help="compare filled labels with the judge's verdicts")
    agree.add_argument("--split", choices=["tune", "report"], required=True)
    agree.add_argument("--tag", required=True)
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    commands = {"sheet": sheet_command, "agreement": agreement_command}
    sys.exit(commands[args.command](args))


if __name__ == "__main__":
    main()
