"""Core estimators: pass@k and pass^k from per-problem success counts.

Setup: a problem (task) is attempted ``n`` times and succeeds ``c`` times.
Both estimators below are computed from those counts alone, using exact
integer combinatorics, and both are unbiased for their population quantity
under independent trials.

pass@k (Chen et al., 2021, "Evaluating Large Language Models Trained on
Code"): the probability that at least one of k attempts succeeds. The
unbiased estimator draws k of the n attempts without replacement:

    pass@k = 1 - C(n - c, k) / C(n, k)

pass^k (tau-bench, Sierra Research, 2024): the probability that *all* k
repeated trials of the same task succeed. Its natural unbiased analogue
draws k of the n attempts without replacement and asks that every drawn
attempt succeeded:

    pass^k = C(c, k) / C(n, k)

The two metrics answer different questions. pass@k rewards a system that
*can* succeed once; pass^k measures whether it succeeds *reliably*. A
system can have pass@10 near 1.0 and pass^10 near 0. Reporting only the
first number is how single-run leaderboards mislead.
"""

from __future__ import annotations

from math import comb

__all__ = ["pass_at_k", "pass_pow_k", "mean_pass_at_k", "mean_pass_pow_k"]


def _validate(n: int, c: int, k: int) -> None:
    if n < 1:
        raise ValueError(f"n must be at least 1, got {n}")
    if not 0 <= c <= n:
        raise ValueError(f"c must satisfy 0 <= c <= n, got c={c}, n={n}")
    if k < 1:
        raise ValueError(f"k must be at least 1, got {k}")
    if k > n:
        raise ValueError(
            f"k ({k}) cannot exceed n ({n}): the without-replacement "
            "estimator needs at least k attempts per problem"
        )


def pass_at_k(n: int, c: int, k: int) -> float:
    """Unbiased estimate of pass@k for one problem.

    ``n`` attempts, ``c`` successes. Returns the probability that at least
    one of k attempts drawn without replacement succeeded.
    """
    _validate(n, c, k)
    if n - c < k:
        # Fewer failures than k: every draw of k attempts contains a success.
        return 1.0
    return 1.0 - comb(n - c, k) / comb(n, k)


def pass_pow_k(n: int, c: int, k: int) -> float:
    """Unbiased estimate of pass^k for one problem.

    ``n`` attempts, ``c`` successes. Returns the probability that all k
    attempts drawn without replacement succeeded.
    """
    _validate(n, c, k)
    if c < k:
        # Fewer successes than k: no draw of k attempts is all successes.
        return 0.0
    return comb(c, k) / comb(n, k)


def _mean(counts: list[tuple[int, int]], k: int, fn) -> float:
    if not counts:
        raise ValueError("counts must contain at least one problem")
    return sum(fn(n, c, k) for n, c in counts) / len(counts)


def mean_pass_at_k(counts: list[tuple[int, int]], k: int) -> float:
    """Mean pass@k over a set of problems given as ``(n, c)`` pairs."""
    return _mean(counts, k, pass_at_k)


def mean_pass_pow_k(counts: list[tuple[int, int]], k: int) -> float:
    """Mean pass^k over a set of problems given as ``(n, c)`` pairs."""
    return _mean(counts, k, pass_pow_k)
