"""Rule-based routing for questions requiring numerical filing information."""

import re

_PERIOD_RE = re.compile(
    r"\bFY\s*\d{2,4}\b"
    r"|\b(?:19|20)\d{2}\b"
    r"|\bQ[1-4]\b"
    r"|\bH[12]\b",
    re.IGNORECASE,
)

_SYMBOL_RE = re.compile(r"[%$]")

_AMOUNT_RE = re.compile(r"(?<![\w.])(?:\d{1,3}(?:,\d{3})+|\d+\.\d+)(?![\w.])")

_KEYWORD_RE = re.compile(
    r"\b(?:ratio|margin|total|change|growth)\b"
    r"|\bhow\s+much\b",
    re.IGNORECASE,
)


def is_numeric(question: str) -> bool:
    """True if the question needs numbers from the filing (rule-based, no labels, no API)."""
    question = _PERIOD_RE.sub(" ", question)

    return bool(
        _SYMBOL_RE.search(question) or _AMOUNT_RE.search(question) or _KEYWORD_RE.search(question)
    )
