"""Known-value tests for the core estimators.

Every expected number here is computed by hand in the test comments, not
copied from the implementation's output.
"""

import pytest

from passk import mean_pass_at_k, mean_pass_pow_k, pass_at_k, pass_pow_k


def test_all_success_is_one():
    # Every attempt succeeded: any draw of k attempts contains a success,
    # and every draw is all successes.
    for k in (1, 2, 5, 10):
        assert pass_at_k(10, 10, k) == 1.0
        assert pass_pow_k(10, 10, k) == 1.0


def test_all_failure_is_zero():
    # No attempt succeeded: no draw contains a success.
    for k in (1, 2, 5, 10):
        assert pass_at_k(10, 0, k) == 0.0
        assert pass_pow_k(10, 0, k) == 0.0


def test_k1_is_the_raw_rate_for_both():
    # k = 1 collapses both metrics to c / n.
    assert pass_at_k(4, 1, 1) == 0.25
    assert pass_pow_k(4, 1, 1) == 0.25
    assert pass_at_k(8, 6, 1) == 0.75
    assert pass_pow_k(8, 6, 1) == 0.75


def test_hand_computed_mid_case():
    # n = 10, c = 5, k = 2. C(10, 2) = 45 equally likely pairs.
    # Pairs with no success: C(5, 2) = 10, so pass@2 = 1 - 10/45 = 35/45.
    # Pairs that are all successes: C(5, 2) = 10, so pass^2 = 10/45.
    assert pass_at_k(10, 5, 2) == pytest.approx(35 / 45)
    assert pass_pow_k(10, 5, 2) == pytest.approx(10 / 45)


def test_hand_computed_asymmetric_case():
    # n = 6, c = 4, k = 3. C(6, 3) = 20 triples.
    # Triples with no success: impossible (only 2 failures), so pass@3 = 1.
    # All-success triples: C(4, 3) = 4, so pass^3 = 4/20 = 0.2.
    assert pass_at_k(6, 4, 3) == 1.0
    assert pass_pow_k(6, 4, 3) == pytest.approx(0.2)


def test_pass_at_k_dominates_pass_pow_k():
    # At least one success is never less likely than all successes.
    for n, c in [(10, 3), (10, 7), (20, 11), (5, 2)]:
        for k in (1, 2, 3):
            assert pass_at_k(n, c, k) >= pass_pow_k(n, c, k)


def test_means_over_problems():
    counts = [(10, 10), (10, 0)]
    # One always-solved and one never-solved problem: both means are 0.5.
    assert mean_pass_at_k(counts, 2) == 0.5
    assert mean_pass_pow_k(counts, 2) == 0.5


def test_invalid_inputs_raise():
    with pytest.raises(ValueError):
        pass_at_k(5, 3, 6)  # k > n
    with pytest.raises(ValueError):
        pass_pow_k(5, 6, 1)  # c > n
    with pytest.raises(ValueError):
        pass_at_k(5, 3, 0)  # k < 1
    with pytest.raises(ValueError):
        mean_pass_at_k([], 1)  # no problems
