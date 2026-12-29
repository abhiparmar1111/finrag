"""Citation support: does each figure in an answer appear in a source the answer cites?

Deterministic and cheap (no LLM). A figure is compared by value, not by spelling, so
"$32,780 million", "32,780" and "32780.0" match, and "(2,544)" matches "2,544".

Statuses:
- `cited`: the figure is in the text of a source the answer cites;
- `other_source`: it is only in a source the answer did not cite (the citation points at the
  wrong block);
- `not_found`: in no source. Usually a calculated value (a ratio, a sum), sometimes an error.

Only verbatim figures can be confirmed: a calculated ratio is never on the page, so
`not_found` means "check by hand", not "wrong".
"""

import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Literal

Status = Literal["cited", "other_source", "not_found"]

# A number with optional thousands separators and decimals, not glued to letters or digits
# (so "FY2016", "Q2", "10-K" and "[3]" are not figures).
_NUMBER_RE = re.compile(
    r"(?<![\w.,])\d{1,3}(?:,\d{3})+(?:\.\d+)?(?![\w,])|(?<![\w.,])\d+(?:\.\d+)?(?![\w])"
)
_CITATION_RE = re.compile(r"\[\d+(?:\s*,\s*\d+)*\]")
_YEAR_RANGE = range(1900, 2101)
MIN_PLAIN_INTEGER = 10  # "3 years", "2 segments": too ambiguous to check


@dataclass(frozen=True)
class FigureCheck:
    """One figure from the answer and where it was found."""

    text: str  # as written in the answer
    value: str  # canonical form used for matching
    status: Status
    sources: tuple[int, ...]  # source numbers whose text contains it


@dataclass(frozen=True)
class SupportReport:
    figures: tuple[FigureCheck, ...]

    @property
    def cited_share(self) -> float | None:
        """Share of the answer's figures found in a cited source; None if it has no figures."""
        if not self.figures:
            return None
        return sum(f.status == "cited" for f in self.figures) / len(self.figures)


def canonical(number: str) -> str | None:
    """'32,780' -> '32780'; '0.80' -> '0.8'; '1,000.50' -> '1000.5'; None if not a number."""
    try:
        value = Decimal(number.replace(",", ""))
    except InvalidOperation:
        return None
    text = format(value.normalize(), "f")
    return text.rstrip("0").rstrip(".") if "." in text else text


def numbers_in(text: str) -> set[str]:
    """Every number in a source text, canonical."""
    return {value for match in _NUMBER_RE.findall(text) if (value := canonical(match))}


def answer_figures(text: str) -> list[tuple[str, str]]:
    """(as written, canonical) for each figure worth checking, in order, without repeats.

    Skipped: citation markers, years written alone (2016), and small plain integers.
    """
    text = _CITATION_RE.sub(" ", text)
    seen: set[str] = set()
    figures: list[tuple[str, str]] = []
    for match in _NUMBER_RE.finditer(text):
        written = match.group()
        value = canonical(written)
        if value is None or value in seen:
            continue
        plain_integer = "," not in written and "." not in written
        if plain_integer and (int(written) in _YEAR_RANGE or int(written) < MIN_PLAIN_INTEGER):
            continue
        seen.add(value)
        percent = text[match.end() : match.end() + 1] == "%"
        figures.append((f"{written}%" if percent else written, value))
    return figures


def check_support(answer: str, sources: dict[int, str], cited: set[int]) -> SupportReport:
    """Check each figure in `answer` against the numbered `sources` (number -> text)."""
    found = {number: numbers_in(text) for number, text in sources.items()}
    checks = []
    for written, value in answer_figures(answer):
        where = tuple(sorted(n for n, values in found.items() if value in values))
        if any(n in cited for n in where):
            status: Status = "cited"
        elif where:
            status = "other_source"
        else:
            status = "not_found"
        checks.append(FigureCheck(written, value, status, where))
    return SupportReport(tuple(checks))
