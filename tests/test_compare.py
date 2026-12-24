"""Paired comparison, variance decomposition, and cost-adjusted success."""

import pytest

from passk.compare import (
    cost_adjusted_success,
    paired_comparison,
    variance_decomposition,
)
from passk.runs import RunRecord


def rec(pid, n, c, cost=None, tokens=None):
    return RunRecord(pid, n, c, cost, tokens)


def test_paired_identical_systems_zero_difference():
    runs = [rec(f"p{i}", 10, c) for i, c in enumerate([7, 3, 9, 5, 6, 2])]
    result = paired_comparison(runs, list(runs), k=2, n_boot=500, seed=1)
    assert result.difference == 0.0
    assert result.ci_low == 0.0 and result.ci_high == 0.0
    assert not result.excludes_zero


def test_paired_clear_gap_excludes_zero():
    a = [rec(f"p{i}", 10, 2) for i in range(8)]
    b = [rec(f"p{i}", 10, 9) for i in range(8)]
    result = paired_comparison(a, b, k=1, n_boot=500, seed=1)
    assert result.mean_a == pytest.approx(0.2)
    assert result.mean_b == pytest.approx(0.9)
    assert result.difference == pytest.approx(0.7)
    # Every problem differs by exactly +0.7, so every resample does too.
    assert result.ci_low == pytest.approx(0.7)
    assert result.excludes_zero


def test_paired_matches_by_id_not_position():
    a = [rec("p1", 10, 5), rec("p2", 10, 5)]
    b = [rec("p2", 10, 6), rec("p1", 10, 4)]
    result = paired_comparison(a, b, k=1, n_boot=200, seed=0)
    assert result.difference == pytest.approx(0.0)


def test_paired_mismatched_problem_sets_error():
    a = [rec("p1", 10, 5), rec("p2", 10, 5)]
    b = [rec("p1", 10, 5), rec("p3", 10, 5)]
    with pytest.raises(ValueError, match="identical problem sets"):
        paired_comparison(a, b, k=1, n_boot=200)


def test_paired_single_trial_data():
    a = [rec("p1", 1, 0), rec("p2", 1, 1), rec("p3", 1, 0), rec("p4", 1, 1)]
    b = [rec("p1", 1, 1), rec("p2", 1, 1), rec("p3", 1, 0), rec("p4", 1, 1)]
    result = paired_comparison(a, b, k=1, n_boot=500, seed=3)
    assert result.mean_a == pytest.approx(0.5)
    assert result.mean_b == pytest.approx(0.75)
    assert result.ci_low <= result.difference <= result.ci_high


def test_paired_all_success_both_systems():
    a = [rec(f"p{i}", 5, 5) for i in range(4)]
    b = [rec(f"p{i}", 5, 5) for i in range(4)]
    result = paired_comparison(a, b, k=2, estimator="pass^k", n_boot=200, seed=0)
    assert result.mean_a == 1.0 and result.mean_b == 1.0
    assert not result.excludes_zero


def test_paired_k_above_n_errors():
    a = [rec("p1", 2, 1)]
    b = [rec("p1", 2, 2)]
    with pytest.raises(ValueError, match="cannot exceed"):
        paired_comparison(a, b, k=3, n_boot=200)


def test_decomposition_all_success_no_variance():
    runs = [rec(f"p{i}", 10, 10) for i in range(5)]
    d = variance_decomposition(runs)
    assert d.observed_variance == 0.0
    assert d.within_problem_variance == 0.0
    assert d.across_problem_variance == 0.0
    assert "no variance" in d.summary()


def test_decomposition_hand_computed():
    # Rates 0.0 and 1.0 with n=10 each: sample variance (ddof=1) is 0.5,
    # within-problem binomial variance is 0 at both rates, so all of the
    # observed spread is across-problem.
    runs = [rec("p1", 10, 0), rec("p2", 10, 10)]
    d = variance_decomposition(runs)
    assert d.observed_variance == pytest.approx(0.5)
    assert d.within_problem_variance == pytest.approx(0.0)
    assert d.across_problem_variance == pytest.approx(0.5)
    assert d.across_share == pytest.approx(1.0)


def test_decomposition_single_trial_problems():
    # n=1: rates are 0 or 1, p(1-p)/n is 0, so the split attributes
    # everything to across-problem. The summary still reports shares;
    # the module docstring documents why n=1 splits are uninformative.
    runs = [rec("p1", 1, 0), rec("p2", 1, 1), rec("p3", 1, 0), rec("p4", 1, 1)]
    d = variance_decomposition(runs)
    assert d.observed_variance == pytest.approx(1 / 3)
    assert d.within_problem_variance == 0.0


def test_decomposition_single_problem_undefined():
    d = variance_decomposition([rec("p1", 10, 5)])
    assert d.across_problem_variance is None
    assert d.observed_variance is None
    assert "at least" in d.summary() and "two problems" in d.summary()


def test_cost_unavailable_without_cost_data():
    runs = [rec("p1", 10, 5), rec("p2", 10, 6)]
    result = cost_adjusted_success(runs, k=1)
    assert not result.available
    assert result.successes_per_dollar is None
    assert "no cost_usd values" in result.reason


def test_cost_unavailable_with_partial_data():
    runs = [rec("p1", 10, 5, cost=1.0), rec("p2", 10, 6)]
    result = cost_adjusted_success(runs, k=1)
    assert not result.available
    assert "only 1 of 2" in result.reason


def test_cost_hand_computed():
    # Two problems, n=10 each, c=5 and c=10: total successes 15.
    # Costs 1.00 and 3.00 dollars (total 4.00, mean 2.00).
    # Tokens 1000 and 3000 (total 4000, mean 2000).
    # pass@1 mean = (0.5 + 1.0) / 2 = 0.75.
    runs = [
        rec("p1", 10, 5, cost=1.0, tokens=1000),
        rec("p2", 10, 10, cost=3.0, tokens=3000),
    ]
    result = cost_adjusted_success(runs, k=1)
    assert result.available
    assert result.successes_per_dollar == pytest.approx(15 / 4.0)
    assert result.estimate_per_dollar == pytest.approx(0.75 / 2.0)
    assert result.successes_per_1k_tokens == pytest.approx(15 / 4.0)
    assert result.estimate_per_1k_tokens == pytest.approx(0.75 / 2.0)


def test_cost_zero_total_unavailable():
    runs = [rec("p1", 10, 5, cost=0.0), rec("p2", 10, 6, cost=0.0)]
    result = cost_adjusted_success(runs, k=1)
    assert not result.available
    assert "zero" in result.reason


def test_cost_tokens_only_block():
    runs = [
        rec("p1", 10, 5, tokens=2000),
        rec("p2", 10, 5, tokens=2000),
    ]
    result = cost_adjusted_success(runs, k=1)
    assert result.available
    assert result.successes_per_dollar is None
    assert result.successes_per_1k_tokens == pytest.approx(10 / 4.0)
