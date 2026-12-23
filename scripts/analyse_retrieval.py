"""Error analysis of one retrieval evaluation run (its per-question CSV)."""

import argparse
import csv
from collections import Counter, defaultdict
from collections.abc import Set
from pathlib import Path
from statistics import mean

import pymupdf

from finrag.evaluation.download import DOCUMENTS_FILE, QUESTIONS_FILE
from finrag.evaluation.financebench import Question, load_documents, load_questions
from finrag.evaluation.retrieval_metrics import Page
from finrag.settings import get_settings

LABEL_ORDER = {"A": 0, "P": 1, "B": 2, "C": 3}  # best first
PAGES_PER_CASE = 5  # every far-miss case is reviewed on its top-5 pages


def read_rows(path: Path) -> list[dict[str, str]]:
    """Read all rows of a per-question CSV as dictionaries of strings."""
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def top_docs(top_pages: str) -> list[str]:
    """Extract document names from packed top_pages."""
    return [doc for doc, _ in top_pairs(top_pages)]


def top_pairs(top_pages: str) -> list[Page]:
    """'A_2019_10K:12;B_2020_10K:3' -> [('A_2019_10K', 12), ('B_2020_10K', 3)]."""
    pairs = []
    for item in top_pages.split(";"):
        if item:
            doc, page = item.rsplit(":", 1)
            pairs.append((doc, int(page)))
    return pairs


def nearest_distance(retrieved: list[Page], gold: Set[Page]) -> int | None:
    """Smallest page gap between a retrieved page and a gold page in the same doc."""
    gaps = [abs(rp - gp) for rd, rp in retrieved for gd, gp in gold if rd == gd]
    return min(gaps) if gaps else None


def recall_by_type(rows: list[dict[str, str]]) -> None:
    """Q1: Mean Recall@5 per (scope, setup, question_type), with sample count."""
    groups: dict[tuple[str, str, str], list[float]] = defaultdict(list)

    for row in rows:
        key = (row["scope"], row["setup"], row["question_type"])
        groups[key].append(float(row["recall_at_5"]))

    print("\n=== Q1: Recall@5 by question type ===")
    print(f"{'scope':<10} {'setup':<14} {'question_type':<22} {'n':>5} {'recall@5':>10}")

    for (scope, setup, question_type), recalls in sorted(groups.items()):
        print(
            f"{scope:<10} {setup:<14} {question_type:<22} {len(recalls):>5} {mean(recalls):>10.3f}"
        )


def miss_kinds(
    rows: list[dict[str, str]],
    question_doc: dict[str, str],
    question_company: dict[str, str],
    doc_company: dict[str, str],
) -> dict[str, Counter[str]]:
    """Q2: Classify all-filings Recall@5 misses by retrieval error type."""
    counts: dict[str, Counter[str]] = defaultdict(Counter)
    misses: Counter[str] = Counter()

    for row in rows:
        if row["scope"] != "all" or float(row["recall_at_5"]) != 0:
            continue

        qid = row["question_id"]
        setup = row["setup"]
        docs = top_docs(row["top_pages"])

        misses[setup] += 1

        if question_doc[qid] in docs:
            kind = "right filing"
        elif any(doc_company[doc] == question_company[qid] for doc in docs):
            kind = "right company, other filing"
        else:
            kind = "other companies"

        counts[setup][kind] += 1

    print("\n=== Q2: All-filings Recall@5 misses ===")
    print(
        f"{'setup':<14} {'misses':>7} "
        f"{'right filing':>14} "
        f"{'same company':>14} "
        f"{'other companies':>17}"
    )

    setups = sorted({row["setup"] for row in rows if row["scope"] == "all"})

    for setup in setups:
        c = counts[setup]
        print(
            f"{setup:<14} {misses[setup]:>7} "
            f"{c['right filing']:>14} "
            f"{c['right company, other filing']:>14} "
            f"{c['other companies']:>17}"
        )

    return counts


def page_distance(
    rows: list[dict[str, str]],
    gold_pages: dict[str, Set[Page]],
    right_filing: dict[str, Counter[str]],
) -> dict[str, Counter[str]]:
    """E0b: Measure nearest page distance for right-filing misses."""
    setups = ("dense", "hybrid_rerank")
    buckets = ("1", "2-3", "4-10", ">10")

    counts: dict[str, Counter[str]] = {setup: Counter() for setup in setups}

    for row in rows:
        setup = row["setup"]

        if row["scope"] != "all" or float(row["recall_at_5"]) != 0 or setup not in setups:
            continue

        qid = row["question_id"]
        distance = nearest_distance(
            top_pairs(row["top_pages"]),
            gold_pages[qid],
        )

        if distance is None:
            continue

        if distance < 1:
            raise RuntimeError(f"{qid}: distance 0 on a miss; check the inputs")

        if distance == 1:
            bucket = "1"
        elif distance <= 3:
            bucket = "2-3"
        elif distance <= 10:
            bucket = "4-10"
        else:
            bucket = ">10"

        counts[setup][bucket] += 1

    print("\n=== E0b: Page distance for right-filing misses ===")
    print(f"{'setup':<14} {'right filing':>13} {'1':>6} {'2-3':>6} {'4-10':>6} {'>10':>6}")

    for setup in setups:
        c = counts[setup]
        total = sum(c[bucket] for bucket in buckets)
        q2_right_filing = right_filing[setup]["right filing"]

        if total != q2_right_filing:
            raise RuntimeError(f"{setup}: E0b total {total} != Q2 right-filing {q2_right_filing}")

        print(f"{setup:<14} {total:>13} {c['1']:>6} {c['2-3']:>6} {c['4-10']:>6} {c['>10']:>6}")

    return counts


def list_far_misses(
    rows: list[dict[str, str]],
    questions: dict[str, Question],
    expected_count: int,
    verbose: bool = True,
) -> list[tuple[Question, list[Page]]]:
    """E0c: List dense all-filings misses with right filing and distance >= 4."""
    cases: list[tuple[str, int, Question, list[Page]]] = []

    for row in rows:
        if row["setup"] != "dense" or row["scope"] != "all" or float(row["recall_at_5"]) != 0:
            continue

        qid = row["question_id"]
        q = questions[qid]
        retrieved = top_pairs(row["top_pages"])

        distance = nearest_distance(retrieved, q.evidence_pages)

        if distance is not None and distance >= 4:
            cases.append((qid, distance, q, retrieved[:5]))

    cases.sort(key=lambda item: item[0])

    if len(cases) != expected_count:
        raise RuntimeError(
            f"E0c found {len(cases)} cases, but E0b reports {expected_count} dense far misses"
        )

    export_cases = [(q, retrieved) for _, _, q, retrieved in cases]
    if not verbose:
        return export_cases

    print("\n=== E0c: Dense far misses (distance >= 4) ===")
    print(f"Total cases: {len(cases)}")

    for index, (qid, distance, q, retrieved) in enumerate(cases, start=1):
        gold = sorted(q.evidence_pages)

        print(f"\n{'=' * 80}")
        print(f"Case {index}/{len(cases)} | {qid}")
        print(f"Filing: {q.doc_name}")
        print(f"Nearest page distance: {distance}")

        print("\nQuestion:")
        print(q.question)

        print("\nReference answer:")
        print(q.answer)

        print(f"\nGold pages (0-based PyMuPDF indexes): {gold}")

        print("\nTop-5 retrieved pages (rank order):")
        for rank, (doc, page) in enumerate(retrieved, start=1):
            print(f"  {rank}. {doc} | page index: {page} | PDF viewer page: {page + 1}")

    return export_cases


def export_pages(
    cases: list[tuple[Question, list[Page]]],
    pdf_dir: Path,
    out: Path,
) -> None:
    """Export one manual-review PDF with a cover and relevant pages per case."""
    combined = pymupdf.open()

    try:
        for q, retrieved in cases:
            gold = sorted(q.evidence_pages)

            cover = combined.new_page()
            text = (
                f"{q.financebench_id}\n\n"
                f"Question: {q.question}\n\n"
                f"Reference answer: {q.answer}\n\n"
                f"Next pages: gold {gold}, then retrieved {retrieved} "
                "(0-based PyMuPDF indexes)"
            )

            remaining = cover.insert_textbox(
                pymupdf.Rect(50, 50, 550, 800),
                text,
                fontsize=10,
            )

            if remaining < 0:
                raise RuntimeError(f"{q.financebench_id}: cover text does not fit on one page")

            for doc, page in [*gold, *retrieved]:
                source_path = pdf_dir / f"{doc}.pdf"

                with pymupdf.open(source_path) as src:
                    if page < 0 or page >= src.page_count:
                        raise ValueError(
                            f"{q.financebench_id}: page index {page} "
                            f"is out of range for {source_path} "
                            f"({src.page_count} pages)"
                        )

                    combined.insert_pdf(
                        src,
                        from_page=page,
                        to_page=page,
                    )

        n_pages = combined.page_count
        out.parent.mkdir(parents=True, exist_ok=True)
        combined.save(out, garbage=4, deflate=True)

    finally:
        combined.close()

    print(f"\nExported manual-review PDF: {out} ({n_pages} pages)")


def case_labels(rows: list[dict[str, str]]) -> dict[str, str]:
    """Best page label per question (A > P > B > C), after validating the rows."""
    pages: dict[str, list[str]] = defaultdict(list)
    for row in rows:
        label = row["label"]
        if label not in LABEL_ORDER:
            raise ValueError(f"{row['question_id']} rank {row['rank']}: unknown label {label!r}")
        pages[row["question_id"]].append(label)
    for qid, labels in pages.items():
        if len(labels) != PAGES_PER_CASE:
            raise ValueError(f"{qid}: expected {PAGES_PER_CASE} labelled pages, got {len(labels)}")
    return {qid: min(labels, key=LABEL_ORDER.__getitem__) for qid, labels in pages.items()}


def review_summary(path: Path, expected_ids: set[str], second: Path | None = None) -> None:
    """E0c: case labels and counts; agreement with a second labeller if given."""
    labels = case_labels(read_rows(path))
    if set(labels) != expected_ids:
        raise ValueError(f"review ids differ from far-miss cases: {set(labels) ^ expected_ids}")

    counts = Counter(labels.values())
    print("\n=== E0c: Manual review (case = best page label) ===")
    print("  ".join(f"{label}={counts[label]}" for label in LABEL_ORDER))
    for qid in sorted(labels):
        print(f"  {qid}  {labels[qid]}")

    if second is not None:
        other = case_labels(read_rows(second))
        agree = sum(labels[q] == other.get(q) for q in labels)
        print(f"\nAgreement with second labeller: {agree}/{len(labels)}")
        for q in sorted(labels):
            if labels[q] != other.get(q):
                print(f"  {q}: first={labels[q]} second={other.get(q)}")


def bm25_gaps(
    rows: list[dict[str, str]],
    question_text: dict[str, str],
) -> None:
    """Q3: Five largest dense-minus-BM25 Recall@5 gaps for all filings."""
    recalls: dict[str, dict[str, float]] = defaultdict(dict)

    for row in rows:
        if row["scope"] != "all":
            continue

        recalls[row["question_id"]][row["setup"]] = float(row["recall_at_5"])

    gaps: list[tuple[float, str]] = []

    for qid, setups in recalls.items():
        if "dense" not in setups or "bm25" not in setups:
            continue

        gap = setups["dense"] - setups["bm25"]
        gaps.append((gap, qid))

    dense_better = sum(gap > 0 for gap, _ in gaps)
    bm25_better = sum(gap < 0 for gap, _ in gaps)
    tied = sum(gap == 0 for gap, _ in gaps)

    gaps.sort(key=lambda item: (-item[0], item[1]))

    print("\n=== Q3: Dense vs BM25 Recall@5 gaps (all filings) ===")
    print(f"Questions compared: {len(gaps)}")
    print(f"Dense > BM25:       {dense_better}")
    print(f"BM25 > Dense:       {bm25_better}")
    print(f"Tied:               {tied}")

    print("\n=== Five largest dense-minus-BM25 gaps ===")

    for rank, (gap, qid) in enumerate(gaps[:5], start=1):
        setups = recalls[qid]
        print(f"\n{rank}. {qid} | gap={gap:+.3f}")
        print(f"   Dense Recall@5: {setups['dense']:.3f}")
        print(f"   BM25 Recall@5:  {setups['bm25']:.3f}")
        print(f"   Question: {question_text.get(qid, '[question text unavailable]')}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv_path", type=Path)
    parser.add_argument(
        "--far-misses",
        action="store_true",
        help="Print dense all-filings misses with page distance >= 4",
    )
    parser.add_argument(
        "--export-pages",
        type=Path,
        default=None,
        metavar="PATH",
        help="Export far-miss gold and retrieved pages into one PDF",
    )
    parser.add_argument("--review", type=Path, default=None, metavar="PATH", help="Labels CSV")
    parser.add_argument(
        "--second-review", type=Path, default=None, metavar="PATH", help="Second labeller's CSV"
    )
    args = parser.parse_args()

    settings = get_settings()
    raw = settings.data_dir / "raw" / "financebench"

    questions = {q.financebench_id: q for q in load_questions(raw / QUESTIONS_FILE)}

    documents = load_documents(raw / DOCUMENTS_FILE)

    doc_company = {doc.doc_name: doc.company for doc in documents}

    rows = read_rows(args.csv_path)

    recall_by_type(rows)

    right_filing = miss_kinds(
        rows,
        question_doc={qid: q.doc_name for qid, q in questions.items()},
        question_company={qid: q.company for qid, q in questions.items()},
        doc_company=doc_company,
    )

    bm25_gaps(
        rows,
        question_text={qid: q.question for qid, q in questions.items()},
    )

    distance_counts = page_distance(
        rows,
        gold_pages={qid: q.evidence_pages for qid, q in questions.items()},
        right_filing=right_filing,
    )

    if args.far_misses or args.export_pages is not None or args.review is not None:
        dense = distance_counts["dense"]
        expected_count = dense["4-10"] + dense[">10"]

        cases = list_far_misses(
            rows,
            questions=questions,
            expected_count=expected_count,
            verbose=args.far_misses,
        )

        if args.review is not None:
            review_summary(
                args.review,
                expected_ids={q.financebench_id for q, _ in cases},
                second=args.second_review,
            )

        if args.export_pages is not None:
            export_pages(
                cases,
                pdf_dir=settings.data_dir / "raw" / "pdfs",
                out=args.export_pages,
            )


if __name__ == "__main__":
    main()
