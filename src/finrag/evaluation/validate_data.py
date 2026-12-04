"""Check that FinanceBench evidence pages line up with PDF page indexes."""

import csv
import logging
import re
from collections import Counter
from dataclasses import asdict, dataclass
from pathlib import Path

import pymupdf

from finrag.evaluation.download import QUESTIONS_FILE
from finrag.evaluation.financebench import load_questions
from finrag.settings import get_settings

logger = logging.getLogger(__name__)

TOKEN_RE = re.compile(r"[a-z0-9]+")
MIN_OVERLAP = 0.5
OUTPUT_PATH = Path("results/data_validation.csv")


def tokenize(text: str) -> set[str]:
    """Lowercase word and number tokens, ignoring punctuation and whitespace."""
    return set(TOKEN_RE.findall(text.lower()))


def overlap(evidence: set[str], page: set[str]) -> float:
    """Share of evidence tokens that also appear on the page, from 0.0 to 1.0."""
    if not evidence:
        return 0.0
    return len(evidence & page) / len(evidence)


def load_page_tokens(pdf_path: Path) -> list[set[str]]:
    """Token set for every page of a PDF, indexed exactly as PyMuPDF numbers pages."""
    with pymupdf.open(pdf_path) as doc:
        return [tokenize(page.get_text()) for page in doc]


def score_at(pages: list[set[str]], index: int, evidence: set[str]) -> float:
    """Overlap with page `index`, or 0.0 if that page does not exist."""
    if 0 <= index < len(pages):
        return overlap(evidence, pages[index])
    return 0.0


@dataclass(frozen=True)
class EvidenceCheck:
    """How well one evidence passage matches the PDF page before, at and after its page number."""

    financebench_id: str
    doc_name: str
    evidence_page_num: int
    n_pages: int
    overlap_prev: float
    overlap_same: float
    overlap_next: float

    @property
    def best_offset(self) -> int:
        """-1, 0 or +1: which page matched best. Ties go to 0."""
        scores = {0: self.overlap_same, -1: self.overlap_prev, 1: self.overlap_next}
        return max(scores, key=scores.__getitem__)

    @property
    def best_overlap(self) -> float:
        """The highest of the three overlaps."""
        return max(self.overlap_prev, self.overlap_same, self.overlap_next)


def main() -> None:
    """Score every evidence passage against its page and neighbours; write a CSV and a summary."""

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    settings = get_settings()
    raw_dir = settings.data_dir / "raw" / "financebench"
    pdf_dir = settings.data_dir / "raw" / "pdfs"

    questions = load_questions(raw_dir / QUESTIONS_FILE)
    page_cache: dict[str, list[set[str]]] = {}
    checks: list[EvidenceCheck] = []

    for question in questions:
        for evidence in question.evidence:
            if evidence.doc_name not in page_cache:
                page_cache[evidence.doc_name] = load_page_tokens(
                    pdf_dir / f"{evidence.doc_name}.pdf"
                )
            pages = page_cache[evidence.doc_name]
            tokens = tokenize(evidence.evidence_text)
            page = evidence.evidence_page_num
            checks.append(
                EvidenceCheck(
                    financebench_id=question.financebench_id,
                    doc_name=evidence.doc_name,
                    evidence_page_num=page,
                    n_pages=len(pages),
                    overlap_prev=score_at(pages, page - 1, tokens),
                    overlap_same=score_at(pages, page, tokens),
                    overlap_next=score_at(pages, page + 1, tokens),
                )
            )

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with OUTPUT_PATH.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=[*asdict(checks[0]), "best_offset"])
        writer.writeheader()
        for check in checks:
            writer.writerow({**asdict(check), "best_offset": check.best_offset})

    offsets = Counter(check.best_offset for check in checks)
    weak = [check for check in checks if check.best_overlap < MIN_OVERLAP]
    out_of_range = sum(check.evidence_page_num >= check.n_pages for check in checks)

    logger.info("evidence entries checked: %d", len(checks))
    logger.info(
        "best match at page-1: %d, page: %d, page+1: %d", offsets[-1], offsets[0], offsets[1]
    )
    logger.info("page number beyond the PDF's last page: %d", out_of_range)
    logger.info("weak matches (best overlap < %.1f): %d", MIN_OVERLAP, len(weak))
    for check in weak[:5]:
        logger.info(
            "  weak: %s %s page %d (best %.2f)",
            check.financebench_id,
            check.doc_name,
            check.evidence_page_num,
            check.best_overlap,
        )
    logger.info("wrote %s", OUTPUT_PATH)


if __name__ == "__main__":
    main()
