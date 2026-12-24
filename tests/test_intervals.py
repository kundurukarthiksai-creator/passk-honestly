"""Known-value and behaviour tests for the confidence intervals."""

import pytest

from passk import bootstrap_mean_interval, mean_pass_at_k, wilson_interval


def test_wilson_centred_case():
    # 50 successes in 100 trials, 95% confidence.
    # Hand-computed Wilson interval: approximately (0.4038, 0.5962).
    low, high = wilson_interval(50, 100)
    assert low == pytest.approx(0.4038, abs=1e-3)
    assert high == pytest.approx(0.5962, abs=1e-3)


def test_wilson_zero_successes_is_not_a_point():
    # 0 successes in 10 trials: the low end is 0, but the high end must
    # not be. Hand-computed: approximately 0.2775.
    low, high = wilson_interval(0, 10)
    assert low == 0.0
    assert high == pytest.approx(0.2775, abs=1e-3)


def test_wilson_all_successes():
    low, high = wilson_interval(10, 10)
    assert high == pytest.approx(1.0)
    assert low > 0.6  # 10/10 is evidence, not certainty


def test_wilson_invalid_inputs_raise():
    with pytest.raises(ValueError):
        wilson_interval(11, 10)
    with pytest.raises(ValueError):
        wilson_interval(1, 0)
    with pytest.raises(ValueError):
        wilson_interval(1, 10, confidence=1.0)


def test_bootstrap_all_success_is_degenerate():
    counts = [(10, 10)] * 5
    # Every resample has the same value, so the interval is a point at 1.
    assert bootstrap_mean_interval(counts, 2, "pass@k") == (1.0, 1.0)
    assert bootstrap_mean_interval(counts, 2, "pass^k") == (1.0, 1.0)


def test_bootstrap_contains_point_estimate_and_is_seeded():
    counts = [(10, 5), (10, 6), (10, 4), (10, 5), (10, 7), (10, 3)]
    point = mean_pass_at_k(counts, 1)
    low, high = bootstrap_mean_interval(counts, 1, "pass@k", seed=42)
    assert low <= point <= high
    # Same seed, same interval: published numbers must be reproducible.
    again = bootstrap_mean_interval(counts, 1, "pass@k", seed=42)
    assert (low, high) == again


def test_bootstrap_rejects_unknown_estimator():
    with pytest.raises(ValueError):
        bootstrap_mean_interval([(10, 5)], 1, "pass@j")
