"""Unit tests for numeric question routing."""

import pytest

from finrag.retrieval.router import is_numeric


@pytest.mark.parametrize(
    ("question", "expected"),
    [
        ("What is the operating ratio?", True),
        ("What is the operating margin?", True),
        ("What is the total amount?", True),
        ("What caused the change?", True),
        ("What was the growth rate?", True),
        ("How much did the company pay?", True),
        ("Did revenue grow by more than 5%?", True),
        ("Was the amount $3bn?", True),
        ("Was the reported amount 1.6?", True),
        ("Was the amount 1,234?", True),
        ("Describe the company's FY2023 strategy", False),
        ("What happened in 2022?", False),
        ("Describe the Q2 strategy", False),
        ("What happened during H1 FY2023?", False),
        ("What is the operating ratio?", True),
        ("Describe operations", False),
        ("Describe the marginal strategy", False),
        ("What industry does AMCOR operate in?", False),
        ("What is the FY2022 COGS for Microsoft?", False),
    ],
)
def test_is_numeric(question: str, expected: bool) -> None:
    assert is_numeric(question) is expected
