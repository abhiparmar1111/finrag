"""Text normalisation shared by ingestion and evaluation."""

import re

TOKEN_RE = re.compile(r"[a-z0-9]+")


def tokenize(text: str) -> set[str]:
    """Lowercase word and number tokens, ignoring punctuation and whitespace."""
    return set(TOKEN_RE.findall(text.lower()))


def overlap(evidence: set[str], page: set[str]) -> float:
    """Share of `evidence` tokens that also appear in `page`, from 0.0 to 1.0."""
    if not evidence:
        return 0.0
    return len(evidence & page) / len(evidence)
