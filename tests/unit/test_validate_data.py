"""Unit tests for finrag.evaluation.validate_data helpers."""

import pytest

from finrag.evaluation.validate_data import EvidenceCheck, score_at
from finrag.text import overlap, tokenize


def make_check(prev: float, same: float, next_: float) -> EvidenceCheck:
    """An EvidenceCheck where only the three overlaps matter."""
    return EvidenceCheck(
        financebench_id="fb_test",
        doc_name="ACME_2022_10K",
        evidence_page_num=5,
        n_pages=10,
        overlap_prev=prev,
        overlap_same=same,
        overlap_next=next_,
    )


def test_tokenize_lowercases_and_drops_punctuation() -> None:
    assert tokenize("Net Sales: $1,577 (2018)") == {"net", "sales", "1", "577", "2018"}


@pytest.mark.parametrize(
    ("evidence", "page", "expected"),
    [
        ({"a", "b"}, {"a", "b", "c"}, 1.0),
        ({"a", "b"}, {"a"}, 0.5),
        ({"a"}, {"z"}, 0.0),
        (set(), {"a"}, 0.0),
    ],
)
def test_overlap(evidence: set[str], page: set[str], expected: float) -> None:
    assert overlap(evidence, page) == pytest.approx(expected)


def test_score_at_ignores_pages_outside_the_document() -> None:
    pages = [{"first"}, {"last"}]

    assert score_at(pages, 1, {"last"}) == 1.0
    assert score_at(pages, -1, {"last"}) == 0.0
    assert score_at(pages, 2, {"first"}) == 0.0


@pytest.mark.parametrize(
    ("prev", "same", "next_", "expected"),
    [
        (0.2, 0.9, 0.3, 0),
        (0.9, 0.2, 0.3, -1),
        (0.1, 0.2, 0.8, 1),
        (0.5, 0.5, 0.5, 0),
    ],
)
def test_best_offset(prev: float, same: float, next_: float, expected: int) -> None:
    check = make_check(prev, same, next_)

    assert check.best_offset == expected
    assert check.best_overlap == max(prev, same, next_)
