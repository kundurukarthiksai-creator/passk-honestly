"""Tests for the second reproduction study's core computations.

The study script lives outside the package (studies/reproduce_second.py);
these tests load it by path and pin the three computations every number
in the study depends on: the exact pass^k / pass@k bounds implied by a
headline mean, the discordance range implied by two headlines, and the
exact McNemar p-value at the ends of that range. A fourth group checks
the shipped leaderboard snapshot's internal consistency, so a corrupted
or swapped data file fails loudly here rather than silently in the
study.
"""

from __future__ import annotations

import csv
import importlib.util
import os

import pytest

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_SCRIPT = os.path.join(_REPO_ROOT, "studies", "reproduce_second.py")
_DATA = os.path.join(
    _REPO_ROOT, "studies", "data", "swebench-verified-top.csv"
)

_spec = importlib.util.spec_from_file_location("reproduce_second", _SCRIPT)
reproduce_second = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(reproduce_second)


def test_pass_pow_bounds_known_values():
    # p = 0.792 (the Verified leader's headline): pass^4 can be
    # anything from 0.792^4 = 0.3936... up to the headline itself.
    low, high = reproduce_second.pass_pow_bounds(0.792, 4)
    assert low == pytest.approx(0.3936, abs=0.001)
    assert high == pytest.approx(0.792)


def test_pass_pow_bounds_k1_collapses_to_the_headline():
    # With one run there is nothing hidden: pass^1 is the headline.
    assert reproduce_second.pass_pow_bounds(0.6, 1) == (0.6, 0.6)


def test_pass_pow_bounds_endpoints_are_attainable_shapes():
    # All tasks equal gives the low end; tasks split between certain
    # success and certain failure gives the high end, at the same mean.
    p, k = 0.5, 2
    assert reproduce_second.pass_pow_bounds(p, k) == (0.25, 0.5)


def test_pass_at_bounds_known_values():
    # p = 0.5, k = 2: pass@2 lies in [0.5, 1 - 0.5^2] = [0.5, 0.75].
    assert reproduce_second.pass_at_bounds(0.5, 2) == (0.5, 0.75)
    low, high = reproduce_second.pass_at_bounds(0.792, 2)
    assert low == pytest.approx(0.792)
    assert high == pytest.approx(0.9567, abs=0.001)


def test_bounds_reject_bad_inputs():
    with pytest.raises(ValueError):
        reproduce_second.pass_pow_bounds(1.5, 2)
    with pytest.raises(ValueError):
        reproduce_second.pass_at_bounds(0.5, 0)


def test_discordance_range_top_of_board():
    # 396 vs 394 of 500: the overlap can be as large as 394 (discordant
    # 2) or as small as 290 (discordant 210).
    assert reproduce_second.discordance_range(396, 394, 500) == (2, 210)


def test_discordance_range_twelve_instance_gap():
    assert reproduce_second.discordance_range(396, 384, 500) == (12, 220)


def test_discordance_range_tie_can_hide_the_most():
    # Identical headlines, maximal hidden disagreement: 208 of 500.
    assert reproduce_second.discordance_range(396, 396, 500) == (0, 208)


def test_discordance_range_perfect_scores_cannot_disagree():
    assert reproduce_second.discordance_range(500, 500, 500) == (0, 0)


def test_mcnemar_exact_known_values():
    # 12 discordant instances all one way: 2 * (1/2)^12 = 0.000488...
    assert reproduce_second.mcnemar_exact_p(12, 0) == pytest.approx(
        0.0005, abs=0.0001
    )
    # 2 all one way is no evidence at all: p = 0.5.
    assert reproduce_second.mcnemar_exact_p(2, 0) == pytest.approx(0.5)
    # A dead-even split is p = 1.
    assert reproduce_second.mcnemar_exact_p(104, 104) == pytest.approx(1.0)
    assert reproduce_second.mcnemar_exact_p(0, 0) == 1.0


def _board_rows():
    with open(_DATA, newline="") as fh:
        return list(csv.DictReader(fh))


def test_shipped_board_shape():
    rows = _board_rows()
    assert len(rows) == 8
    pcts = [float(r["resolved_pct"]) for r in rows]
    assert pcts == sorted(pcts, reverse=True)
    assert pcts[0] == pytest.approx(79.2)


def test_shipped_board_counts_reproduce_headlines():
    for r in _board_rows():
        count = int(r["resolved_count"])
        n = int(r["instances"])
        assert n == 500
        assert count / n * 100 == pytest.approx(
            float(r["resolved_pct"]), abs=1e-9
        )


def test_shipped_board_coverage_facts():
    rows = _board_rows()
    with_details = [r for r in rows if r["per_instance_details"] == "yes"]
    # Exactly one of the top eight carries per-instance details, and
    # it is not one of the top six.
    assert len(with_details) == 1
    assert int(with_details[0]["rank"]) == 7
    # None of the top eight is marked team-checked.
    assert all(r["team_checked"] != "true" for r in rows)
    # Half the top eight are multi-attempt systems.
    multi = [r for r in rows if r["attempts"] != "1"]
    assert len(multi) == 4
