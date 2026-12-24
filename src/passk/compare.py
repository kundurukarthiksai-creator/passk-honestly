"""The comparison layer: paired comparisons, variance decomposition,
and cost-adjusted success.

Three questions a single-system number cannot answer:

- :func:`paired_comparison` — is system B actually better than system A
  *on the same problems*, or is the gap inside the noise? Problems are
  resampled in pairs, so a problem that is hard for both systems does not
  inflate the interval the way an unpaired comparison would.

- :func:`variance_decomposition` — where does the observed spread in
  per-problem success rates come from: genuine differences between
  problems (some problems are just harder), or sampling noise from
  running each problem only ``n`` times?

- :func:`cost_adjusted_success` — what does a success cost? Reported only
  when the runs file actually carries cost data. Absent cost data is
  reported as unavailable, never estimated or invented.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .estimators import pass_at_k, pass_pow_k
from .runs import RunRecord

__all__ = [
    "ComparisonResult",
    "DecompositionResult",
    "CostResult",
    "paired_comparison",
    "variance_decomposition",
    "cost_adjusted_success",
]

_ESTIMATORS = {"pass@k": pass_at_k, "pass^k": pass_pow_k}


def _per_problem(
    records: list[RunRecord], k: int, estimator: str
) -> np.ndarray:
    if estimator not in _ESTIMATORS:
        raise ValueError(
            f"estimator must be one of {sorted(_ESTIMATORS)}, "
            f"got {estimator!r}"
        )
    fn = _ESTIMATORS[estimator]
    return np.array([fn(r.n, r.c, k) for r in records], dtype=float)


@dataclass(frozen=True)
class ComparisonResult:
    """A paired comparison of two systems over the same problems.

    ``difference`` is mean(B) - mean(A). ``ci_low``/``ci_high`` are the
    percentile bootstrap interval on that difference, and
    ``excludes_zero`` says whether the interval lies entirely on one
    side of zero.
    """

    estimator: str
    k: int
    n_problems: int
    mean_a: float
    mean_b: float
    difference: float
    ci_low: float
    ci_high: float
    confidence: float
    excludes_zero: bool

    def summary(self) -> str:
        verdict = (
            "the interval excludes zero, so the gap is distinguishable "
            "from problem-set noise at this confidence level"
            if self.excludes_zero
            else "the interval includes zero, so the gap is NOT "
            "distinguishable from problem-set noise at this confidence "
            "level"
        )
        return (
            f"{self.estimator} (k={self.k}) over {self.n_problems} shared "
            f"problems: A = {self.mean_a:.3f}, B = {self.mean_b:.3f}, "
            f"B - A = {self.difference:+.3f} "
            f"[{self.ci_low:+.3f}, {self.ci_high:+.3f}] "
            f"({self.confidence:.0%} paired bootstrap): {verdict}."
        )


def paired_comparison(
    runs_a: list[RunRecord],
    runs_b: list[RunRecord],
    k: int,
    estimator: str = "pass@k",
    confidence: float = 0.95,
    n_boot: int = 2000,
    seed: int = 0,
) -> ComparisonResult:
    """Paired bootstrap comparison of two systems on identical problems.

    Both runs must cover exactly the same set of ``problem_id`` values;
    a mismatch raises ``ValueError`` naming the offending ids, because an
    unpaired comparison dressed as paired is a false claim. Records are
    matched by id, not by position, so row order may differ.
    """
    if not runs_a or not runs_b:
        raise ValueError("both runs must contain at least one problem")
    if not 0.0 < confidence < 1.0:
        raise ValueError(f"confidence must be in (0, 1), got {confidence}")
    if n_boot < 100:
        raise ValueError(f"n_boot must be at least 100, got {n_boot}")
    by_id_a = {r.problem_id: r for r in runs_a}
    by_id_b = {r.problem_id: r for r in runs_b}
    only_a = sorted(set(by_id_a) - set(by_id_b))
    only_b = sorted(set(by_id_b) - set(by_id_a))
    if only_a or only_b:
        parts = []
        if only_a:
            parts.append(f"only in A: {only_a[:5]}")
        if only_b:
            parts.append(f"only in B: {only_b[:5]}")
        raise ValueError(
            "paired comparison needs identical problem sets; "
            + "; ".join(parts)
        )
    ids = sorted(by_id_a)
    vals_a = _per_problem([by_id_a[i] for i in ids], k, estimator)
    vals_b = _per_problem([by_id_b[i] for i in ids], k, estimator)
    diffs = vals_b - vals_a
    m = len(ids)
    rng = np.random.default_rng(seed)
    stats = np.empty(n_boot)
    for b in range(n_boot):
        idx = rng.integers(0, m, size=m)
        stats[b] = diffs[idx].mean()
    alpha = 1.0 - confidence
    low, high = np.percentile(
        stats, [100.0 * alpha / 2.0, 100.0 * (1.0 - alpha / 2.0)]
    )
    return ComparisonResult(
        estimator=estimator,
        k=k,
        n_problems=m,
        mean_a=float(vals_a.mean()),
        mean_b=float(vals_b.mean()),
        difference=float(diffs.mean()),
        ci_low=float(low),
        ci_high=float(high),
        confidence=confidence,
        excludes_zero=bool(low > 0.0 or high < 0.0),
    )


@dataclass(frozen=True)
class DecompositionResult:
    """Split of observed variance in per-problem success rates.

    ``observed_variance`` is the sample variance (ddof=1) of the
    per-problem rates ``c/n``. ``within_problem_variance`` is the average
    binomial sampling variance ``p(1-p)/n``: the spread you would see
    even if every problem were truly identical, just from finite runs.
    ``across_problem_variance`` is what remains, floored at zero: the
    spread attributable to problems genuinely differing.
    ``across_problem_variance`` is ``None`` with fewer than two problems,
    where a variance across problems is not defined.
    """

    n_problems: int
    mean_rate: float
    single_trial: bool
    observed_variance: float | None
    within_problem_variance: float
    across_problem_variance: float | None
    within_share: float | None
    across_share: float | None

    def summary(self) -> str:
        if self.across_problem_variance is None:
            return (
                f"Only {self.n_problems} problem(s): a split between "
                "problem differences and sampling noise needs at least "
                "two problems, so no decomposition is reported."
            )
        if self.observed_variance == 0.0:
            return (
                "Every problem has the same observed success rate "
                f"({self.mean_rate:.3f}), so there is no variance to "
                "explain: nothing separates the problems, and no sampling "
                "spread is visible either."
            )
        if self.single_trial:
            return (
                "Every problem was run exactly once, so each observed "
                "rate is 0 or 1 and the binomial sampling term is 0 by "
                "construction. The split cannot be estimated from "
                "single-trial data: run each problem several times "
                "before reading anything into a decomposition."
            )
        return (
            f"Of the observed spread in per-problem success rates, about "
            f"{self.across_share:.0%} comes from problems genuinely "
            f"differing in difficulty and about {self.within_share:.0%} "
            f"is sampling noise from finite runs per problem. "
            + (
                "Running each problem more times would shrink the noise "
                "share; adding more problems would pin down the "
                "difficulty spread."
                if self.within_share >= 0.5
                else "The spread is mostly real difficulty differences, "
                "so more runs per problem would change the picture "
                "little; more problems would."
            )
        )


def variance_decomposition(runs: list[RunRecord]) -> DecompositionResult:
    """Decompose the variance of per-problem success rates ``c/n``.

    Uses the standard random-effects identity:
    Var_observed(p_i) ~= Var_true(p_i) + mean(p_i (1 - p_i) / n_i).
    The across-problem component is floored at zero: sampling noise can
    exceed the observed spread in small samples, and a negative variance
    is not a thing.
    """
    if not runs:
        raise ValueError("runs must contain at least one problem")
    rates = np.array([r.c / r.n for r in runs], dtype=float)
    ns = np.array([r.n for r in runs], dtype=float)
    within = float(np.mean(rates * (1.0 - rates) / ns))
    single_trial = bool(np.all(ns == 1))
    if len(runs) < 2:
        return DecompositionResult(
            n_problems=len(runs),
            mean_rate=float(rates.mean()),
            single_trial=single_trial,
            observed_variance=None,
            within_problem_variance=within,
            across_problem_variance=None,
            within_share=None,
            across_share=None,
        )
    observed = float(np.var(rates, ddof=1))
    across = max(0.0, observed - within)
    if observed > 0.0:
        across_share = across / observed
        within_share = 1.0 - across_share
    else:
        across_share = 0.0
        within_share = 0.0
    return DecompositionResult(
        n_problems=len(runs),
        mean_rate=float(rates.mean()),
        single_trial=single_trial,
        observed_variance=observed,
        within_problem_variance=within,
        across_problem_variance=across,
        within_share=within_share,
        across_share=across_share,
    )


@dataclass(frozen=True)
class CostResult:
    """Cost-adjusted success, or an explicit statement of unavailability.

    When ``available`` is false, every numeric field is ``None`` and
    ``reason`` says why. Numbers are never filled in from guesses.
    ``successes_per_dollar`` is raw observed successes (sum of ``c``)
    divided by total recorded dollars. ``estimate_per_dollar`` is the
    mean estimator value divided by the mean cost per problem: expected
    pass probability bought per dollar spent on one problem. The token
    pair is the same pair of quantities per 1,000 tokens.
    """

    available: bool
    reason: str
    estimator: str
    k: int
    successes_per_dollar: float | None = None
    estimate_per_dollar: float | None = None
    successes_per_1k_tokens: float | None = None
    estimate_per_1k_tokens: float | None = None

    def summary(self) -> str:
        if not self.available:
            return f"Cost-adjusted success unavailable: {self.reason}."
        parts = []
        if self.successes_per_dollar is not None:
            parts.append(
                f"{self.successes_per_dollar:.2f} observed successes per "
                f"dollar, {self.estimate_per_dollar:.3f} mean "
                f"{self.estimator} (k={self.k}) per dollar per problem"
            )
        if self.successes_per_1k_tokens is not None:
            parts.append(
                f"{self.successes_per_1k_tokens:.2f} observed successes "
                f"per 1k tokens, {self.estimate_per_1k_tokens:.3f} mean "
                f"{self.estimator} (k={self.k}) per 1k tokens per problem"
            )
        return "Cost-adjusted success: " + "; ".join(parts) + "."


def _cost_block(
    runs: list[RunRecord], field: str
) -> tuple[list[float] | None, str | None]:
    values = [getattr(r, field) for r in runs]
    missing = sum(1 for v in values if v is None)
    if missing == len(values):
        return None, f"no {field} values recorded in the runs file"
    if missing:
        return (
            None,
            f"{field} is recorded for only {len(values) - missing} of "
            f"{len(values)} problems; partial cost data would bias the "
            "ratio, so it is not computed",
        )
    total = sum(values)  # type: ignore[arg-type]
    if total <= 0:
        return None, f"total {field} is zero, so a per-cost ratio is undefined"
    return [float(v) for v in values], None  # type: ignore[arg-type]


def cost_adjusted_success(
    runs: list[RunRecord],
    k: int,
    estimator: str = "pass@k",
) -> CostResult:
    """Success per dollar and per 1k tokens, when cost data exists.

    A block (dollars or tokens) is computed only when that column is
    recorded for every problem and its total is positive. If neither
    block can be computed, the result is explicitly unavailable with the
    reasons joined.
    """
    if not runs:
        raise ValueError("runs must contain at least one problem")
    vals = _per_problem(runs, k, estimator)
    mean_est = float(vals.mean())
    total_c = sum(r.c for r in runs)
    reasons: list[str] = []
    out: dict[str, float] = {}
    costs, reason = _cost_block(runs, "cost_usd")
    if costs is not None:
        out["successes_per_dollar"] = total_c / sum(costs)
        out["estimate_per_dollar"] = mean_est / float(np.mean(costs))
    else:
        reasons.append(reason or "")
    tokens, reason = _cost_block(runs, "tokens")
    if tokens is not None:
        total_tokens = sum(tokens)
        out["successes_per_1k_tokens"] = total_c / (total_tokens / 1000.0)
        out["estimate_per_1k_tokens"] = mean_est / (
            float(np.mean(tokens)) / 1000.0
        )
    else:
        reasons.append(reason or "")
    if not out:
        return CostResult(
            available=False,
            reason="; ".join(reasons),
            estimator=estimator,
            k=k,
        )
    return CostResult(
        available=True,
        reason="",
        estimator=estimator,
        k=k,
        successes_per_dollar=out.get("successes_per_dollar"),
        estimate_per_dollar=out.get("estimate_per_dollar"),
        successes_per_1k_tokens=out.get("successes_per_1k_tokens"),
        estimate_per_1k_tokens=out.get("estimate_per_1k_tokens"),
    )
