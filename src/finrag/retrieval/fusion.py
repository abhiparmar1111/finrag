"""Reciprocal rank fusion of several ranked lists."""

from collections import defaultdict
from collections.abc import Sequence


def reciprocal_rank_fusion(
    rankings: Sequence[Sequence[str]], k: int = 60
) -> list[tuple[str, float]]:
    """Fuse ranked lists of IDs into one list of (id, score), best first.

    score(id) = sum over the lists containing id of 1 / (k + rank), rank starting at 1.
    """

    if k < 1:
        raise ValueError(f"k must be at least 1, got {k}")

    scores: dict[str, float] = defaultdict(float)

    for ranking in rankings:
        seen: set[str] = set()
        for rank, item_id in enumerate(ranking, start=1):
            if item_id in seen:
                continue
            seen.add(item_id)
            scores[item_id] += 1 / (k + rank)

    return sorted(scores.items(), key=lambda item: (-item[1], item[0]))
