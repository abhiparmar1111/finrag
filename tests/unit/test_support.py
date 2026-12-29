"""Citation support check: figures matched by value against cited sources."""

import pytest

from finrag.generation.support import answer_figures, canonical, check_support, numbers_in

INCOME = "| Total revenue | 85,320 | 93,580 |\n| Total cost of revenue | 32,780 | 33,038 |"
QUARTERS = "Revenue $ 20,379 $ 23,796 ... Total $ 85,320 Net income 16,798"
DEBT = "Total debt 47,237 49,781 Change (2,544)"


@pytest.mark.parametrize(
    ("written", "value"),
    [("32,780", "32780"), ("0.80", "0.8"), ("1,000.50", "1000.5"), ("24.26", "24.26"), ("7", "7")],
)
def test_canonical(written: str, value: str) -> None:
    assert canonical(written) == value


def test_numbers_in_a_table_and_parentheses() -> None:
    assert {"85320", "32780", "2544"} <= numbers_in(INCOME + " " + DEBT)


def test_answer_figures_skip_citations_years_and_small_integers() -> None:
    text = (
        "In FY2016 (fiscal 2016) revenue was $85,320 million [1], up 3 points; margin 0.83 [2, 7]."
    )
    assert answer_figures(text) == [("85,320", "85320"), ("0.83", "0.83")]


def test_figures_are_matched_by_value_and_deduplicated() -> None:
    assert answer_figures("$32,780 million, i.e. 32780 again") == [("32,780", "32780")]


def test_statuses() -> None:
    answer = "Revenue was $85,320 million [2]; cost of revenue $32,780 million; margin 61.6% [2]."
    report = check_support(answer, {1: INCOME, 2: QUARTERS}, cited={2})

    by_value = {f.value: f for f in report.figures}
    assert by_value["85320"].status == "cited"
    assert by_value["85320"].sources == (1, 2)
    assert by_value["32780"].status == "other_source"  # only in source 1, which is not cited
    assert by_value["61.6"].status == "not_found"  # calculated: never on the page
    assert by_value["61.6"].text == "61.6%"
    assert report.cited_share == pytest.approx(1 / 3)


def test_negative_written_as_minus_matches_parentheses() -> None:
    report = check_support("Debt fell by -$2,544 million [1].", {1: DEBT}, cited={1})
    assert [f.status for f in report.figures] == ["cited"]


def test_no_figures_means_no_share() -> None:
    assert check_support("Yes, it decreased [1].", {1: DEBT}, cited={1}).cited_share is None
