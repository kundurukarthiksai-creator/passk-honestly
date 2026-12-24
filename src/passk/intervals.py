"""Confidence intervals: because a point estimate without one is a claim.

Two tools, for two different units of variation:

- :func:`wilson_interval` — an analytic interval for a single proportion
  (for example, one problem's raw success rate c/n, or an overall pooled
  success rate). Wilson's score interval behaves correctly at the edges
  (c = 0 or c = n) where the normal approximation collapses to a point.

- :func:`bootstrap_mean_interval` — a percentile bootstrap over *problems*
  for a mean estimator such as mean pass@k or mean pass^k. Problems are
  resampled with replacement, the estimator is recomputed each time, and
  the spread of those recomputations is the interval. This captures the
  variation that actually matters for leaderboard comparisons: how much of
  the gap between two systems is just which problems happened to be in the
  set. The seed is explicit so a published interval is reproducible.
"""

from __future__ import annotations

from collections.abc import Callable

import numpy as np
from scipy.stats import norm

from .estimators import mean_pass_at_k, mean_pass_pow_k

__all__ = ["wilson_interval", "bootstrap_mean_interval"]

_ESTIMATORS: dict[str, Callable[[list[tuple[int, int]], int], float]] = {
    "pass@k": mean_pass_at_k,
    "pass^k": mean_pass_pow_k,
}


def wilson_interval(
    successes: int, trials: int, confidence: float = 0.95
) -> tuple[float, float]:
    """Wilson score interval for a binomial proportion.

    Returns ``(low, high)`` clipped to [0, 1]. With zero successes the low
    end is exactly 0 but the high end is not: absence of successes in n
    trials does not prove the true rate is 0, and the interval says so.
    """
    if trials < 1:
        raise ValueError(f"trials must be at least 1, got {trials}")
    if not 0 <= successes <= trials:
        raise ValueError(
            f"successes must satisfy 0 <= successes <= trials, "
            f"got successes={successes}, trials={trials}"
        )
    if not 0.0 < confidence < 1.0:
        raise ValueError(f"confidence must be in (0, 1), got {confidence}")
    z = float(norm.ppf(0.5 + confidence / 2.0))
    p = successes / trials
    denom = 1.0 + z * z / trials
    centre = (p + z * z / (2.0 * trials)) / denom
    half = z * float(np.sqrt(p * (1.0 - p) / trials + z * z / (4.0 * trials**2))) / denom
    return (max(0.0, centre - half), min(1.0, centre + half))


def bootstrap_mean_interval(
    counts: list[tuple[int, int]],
    k: int,
    estimator: str = "pass@k",
    confidence: float = 0.95,
    n_boot: int = 2000,
    seed: int = 0,
) -> tuple[float, float]:
    """Percentile bootstrap interval for a mean pass@k / pass^k estimate.

    ``counts`` is a list of ``(n, c)`` pairs, one per problem. Problems are
    resampled with replacement ``n_boot`` times; the mean estimator is
    recomputed on each resample; the returned interval covers the central
    ``confidence`` mass of those recomputations.
    """
    if estimator not in _ESTIMATORS:
        raise ValueError(
            f"estimator must be one of {sorted(_ESTIMATORS)}, got {estimator!r}"
        )
    if not counts:
        raise ValueError("counts must contain at least one problem")
    if not 0.0 < confidence < 1.0:
        raise ValueError(f"confidence must be in (0, 1), got {confidence}")
    if n_boot < 100:
        raise ValueError(f"n_boot must be at least 100, got {n_boot}")
    fn = _ESTIMATORS[estimator]
    rng = np.random.default_rng(seed)
    m = len(counts)
    stats = np.empty(n_boot)
    for b in range(n_boot):
        idx = rng.integers(0, m, size=m)
        stats[b] = fn([counts[i] for i in idx], k)
    alpha = 1.0 - confidence
    low, high = np.percentile(stats, [100.0 * alpha / 2.0, 100.0 * (1.0 - alpha / 2.0)])
    return (float(low), float(high))
