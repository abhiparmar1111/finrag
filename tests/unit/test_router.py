"""Unit tests for numeric question routing."""

import pytest

from finrag.retrieval.router import is_numeric


@pytest.mark.parametrize(
    ("question", "expected"),
    [
        # number signals
        ("Did revenue grow by more than 5%?", True),
        ("Was the amount $3bn?", True),
        ("Was the reported amount 1.6?", True),
        ("Was the amount 1,234?", True),
        # quantities, comparisons and change in any word form
        ("How much did the company pay?", True),
        ("What is the number of stores?", True),
        ("Which region had the highest contribution?", True),
        ("How much has the tax rate changed?", True),
        ("Did the risk decrease compared to last year?", True),
        # ratios, rates and line items
        ("What is the operating ratio?", True),
        ("What is the operating margin?", True),
        ("What is the return on assets?", True),
        ("What is the FY2022 COGS for Microsoft?", True),
        ("What is the unadjusted EBITDA?", True),
        ("Has the company paid dividends?", True),
        # accepted false positive: favour recall, no exceptions fitted to a few questions
        ("Which debt securities are registered to trade on an exchange?", True),
        # years and periods alone are not numeric
        ("Describe the company's FY2023 strategy", False),
        ("What happened in 2022?", False),
        ("Describe the Q2 strategy", False),
        ("What happened during H1 FY2023?", False),
        # word boundaries
        ("Describe operations", False),
        ("Describe the marginal strategy", False),
        # text facts
        ("What industry does AMCOR operate in?", False),
        ("Who are the primary customers?", False),
    ],
)
def test_is_numeric(question: str, expected: bool) -> None:
    assert is_numeric(question) is expected
