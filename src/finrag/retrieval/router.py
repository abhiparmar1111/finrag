"""Rule-based routing for questions that need numbers from a filing (no labels, no API)."""

import re

# Years and period names ("FY2022", "2023", "Q2", "H1") appear in almost every question,
# so they are removed before looking for number signals.
_PERIOD_RE = re.compile(
    r"\bFY\s*\d{2,4}\b|\b(?:19|20)\d{2}\b|\bQ[1-4]\b|\bH[12]\b",
    re.IGNORECASE,
)

_SYMBOL_RE = re.compile(r"[%$]")

_AMOUNT_RE = re.compile(r"(?<![\w.])(?:\d{1,3}(?:,\d{3})+|\d+\.\d+)(?![\w.])")

_KEYWORD_RE = re.compile(
    r"\b(?:"
    # quantities and comparisons
    r"how\s+much|how\s+many|number\s+of|total|average|amount"
    r"|highest|lowest|largest|biggest|smallest|most|least"
    # change over time (all word forms)
    r"|chang(?:e|es|ed|ing)|increas\w*|decreas\w*|grow(?:th|n|s|ing)?|drop\w*|declin\w*|cagr"
    # ratios and rates
    r"|ratio|margins?|rate|percent(?:age)?|return\s+on|turnover|coverage"
    # financial statement line items
    r"|revenues?|sales|income|earnings|eps|ebitda\w*|ebit|profit\w*"
    r"|cash|capex|capital|assets?|liabilit\w*|debt|inventor\w*|receivables?|payables?"
    r"|expenses?|costs?|cogs|dividends?|ppn?e"
    r")\b",
    re.IGNORECASE,
)


def is_numeric(question: str) -> bool:
    """True if the question needs numbers from the filing (rule-based, no labels, no API)."""
    text = _PERIOD_RE.sub(" ", question)
    return bool(_SYMBOL_RE.search(text) or _AMOUNT_RE.search(text) or _KEYWORD_RE.search(text))
