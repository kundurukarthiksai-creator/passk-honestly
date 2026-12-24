"""Tests for the first reproduction study's core computations.

The study script lives outside the package (studies/reproduce.py); these
tests load it by path and pin the two computations every number in the
study depends on: per-task count extraction from raw trajectories, and
the tasks-needed planning approximation. A third test runs the
extraction over the study's shipped data files and checks the totals
against the published run counts, so a corrupted or swapped data file
fails loudly here rather than silently in the study.
"""

from __future__ import annotations

import csv
import importlib.util
import math
import os

import pytest

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_SCRIPT = os.path.join(_REPO_ROOT, "studies", "reproduce.py")
_DATA_DIR = os.path.join(_REPO_ROOT, "studies", "data")

_spec = importlib.util.spec_from_file_location("reproduce", _SCRIPT)
reproduce = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(reproduce)


def test_extract_counts_groups_by_task():
    trajectories = [
        {"task_id": 7, "trial": 0, "reward": 1.0},
        {"task_id": 7, "trial": 1, "reward": 0.0},
        {"task_id": 7, "trial": 2, "reward": 1.0},
        {"task_id": 9, "trial": 0, "reward": 0.0},
    ]
    assert reproduce.extract_counts(trajectories) == {
        "7": (3, 2),
        "9": (1, 0),
    }


def test_extract_counts_partial_reward_is_not_a_success():
    # Only an exact 1.0 counts as passed, matching the benchmark's own
    # scoring; a fractional reward must not be rounded up into one.
    trajectories = [
        {"task_id": 1, "trial": 0, "reward": 0.5},
        {"task_id": 1, "trial": 1, "reward": 1.0},
    ]
    assert reproduce.extract_counts(trajectories) == {"1": (2, 1)}


def test_tasks_needed_known_value():
    # diff = 0.1, sd = 0.5: (1.959964 * 0.5 / 0.1)^2 = 96.03...
    assert reproduce.tasks_needed(0.1, 0.5) == pytest.approx(96.03, abs=0.01)


def test_tasks_needed_zero_gap_is_infinite():
    assert reproduce.tasks_needed(0.0, 0.5) == math.inf


def test_tasks_needed_scales_quadratically():
    base = reproduce.tasks_needed(0.1, 0.5)
    assert reproduce.tasks_needed(0.05, 0.5) == pytest.approx(4 * base)
    assert reproduce.tasks_needed(0.1, 1.0) == pytest.approx(4 * base)


@pytest.mark.parametrize(
    "filename,tasks,trials_per_task,total_successes",
    [
        ("gpt-4o-retail.csv", 115, 4, 278),
        ("claude-3.5-sonnet-retail.csv", 115, 8, 637),
        ("gpt-4o-airline.csv", 50, 4, 84),
        ("claude-3.5-sonnet-airline.csv", 50, 8, 184),
    ],
)
def test_shipped_data_matches_published_run_counts(
    filename, tasks, trials_per_task, total_successes
):
    with open(os.path.join(_DATA_DIR, filename), newline="") as fh:
        rows = list(csv.DictReader(fh))
    assert len(rows) == tasks
    assert all(int(r["n"]) == trials_per_task for r in rows)
    assert sum(int(r["c"]) for r in rows) == total_successes
