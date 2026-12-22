"""Paired bootstrap confidence intervals for comparing two setups on the same questions."""

import random
from dataclasses import dataclass


@dataclass(frozen=True)
class Comparison:
    """Mean of A - B over questions, its bootstrap interval, and per-question wins/losses."""

    diff: float
    low: float
    high: float
    wins: int
    losses: int


def paired_bootstrap(
    a: list[float],
    b: list[float],
    n_resamples: int = 10_000,
    confidence: float = 0.95,
    seed: int = 2026,
) -> Comparison:
    """Percentile bootstrap CI for mean(a - b); a[i] and b[i] are the same question."""
    if len(a) != len(b) or not a:
        raise ValueError(f"need two equal, non-empty lists, got {len(a)} and {len(b)}")
    diffs = [x - y for x, y in zip(a, b, strict=True)]
    n = len(diffs)
    rng = random.Random(seed)
    means = sorted(sum(rng.choices(diffs, k=n)) / n for _ in range(n_resamples))
    tail = (1 - confidence) / 2
    return Comparison(
        diff=sum(diffs) / n,
        low=means[int(tail * n_resamples)],
        high=means[int((1 - tail) * n_resamples) - 1],
        wins=sum(d > 0 for d in diffs),
        losses=sum(d < 0 for d in diffs),
    )
