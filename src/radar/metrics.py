"""Ranking metrics and a paired bootstrap, used for the search evaluation."""

from __future__ import annotations

import math
import random
from collections.abc import Sequence


def dcg(gains: Sequence[float]) -> float:
    return sum((2**g - 1) / math.log2(i + 2) for i, g in enumerate(gains))


def ndcg_at_k(ranked: Sequence[str], grades: dict[str, int], k: int = 10) -> float:
    """Graded nDCG. A document missing from `grades` counts as 0 (not relevant): that is why labels are pooled from all methods."""
    ideal = sorted(grades.values(), reverse=True)[:k]
    best = dcg(ideal)
    if best == 0:
        return 0.0
    return dcg([grades.get(d, 0) for d in ranked[:k]]) / best


def paired_bootstrap(a: Sequence[float], b: Sequence[float], n: int = 2000, seed: int = 0) -> dict[str, float]:
    """Mean difference a-b over queries with a 95% percentile interval (resampling queries)."""
    if len(a) != len(b) or not a:
        raise ValueError("need two equal, non-empty score lists")
    rng = random.Random(seed)
    diffs = [x - y for x, y in zip(a, b, strict=True)]
    means = sorted(sum(diffs[rng.randrange(len(diffs))] for _ in diffs) / len(diffs) for _ in range(n))
    return {"mean_diff": sum(diffs) / len(diffs), "lo": means[int(0.025 * n)], "hi": means[int(0.975 * n) - 1]}


def bootstrap_mean(x: Sequence[float], n: int = 2000, seed: int = 0) -> dict[str, float]:
    rng = random.Random(seed)
    means = sorted(sum(x[rng.randrange(len(x))] for _ in x) / len(x) for _ in range(n))
    return {"mean": sum(x) / len(x), "lo": means[int(0.025 * n)], "hi": means[int(0.975 * n) - 1]}
