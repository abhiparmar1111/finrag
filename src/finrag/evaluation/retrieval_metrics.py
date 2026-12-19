"""Page-level retrieval metrics: recall@k and MRR@k over de-duplicated pages."""

from collections.abc import Iterable, Sequence

Page = tuple[str, int]


def unique_pages(pages: Iterable[Page]) -> list[Page]:
    """Pages in rank order with duplicates removed; each keeps its first (best) position."""
    seen: set[Page] = set()
    ranked: list[Page] = []
    for page in pages:
        if page not in seen:
            seen.add(page)
            ranked.append(page)
    return ranked


def recall_at_k(ranked: Sequence[Page], gold: set[Page], k: int) -> float:
    """Fraction of gold pages that appear in the first k ranked pages."""
    if not gold:
        raise ValueError("a question must have at least one evidence page")
    return len(gold & set(ranked[:k])) / len(gold)


def reciprocal_rank(ranked: Sequence[Page], gold: set[Page], k: int) -> float:
    """1 / rank of the first gold page within the first k, or 0.0 if none."""
    for rank, page in enumerate(ranked[:k], start=1):
        if page in gold:
            return 1.0 / rank
    return 0.0
