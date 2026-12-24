#!/usr/bin/env python3
"""Regenerate every number in studies/first-reproduction.md.

Inputs (in studies/data/, extracted from the cited upstream source; see
the study for provenance):

    gpt-4o-retail.csv              115 tasks x 4 trials
    claude-3.5-sonnet-retail.csv   115 tasks x 8 trials
    gpt-4o-airline.csv              50 tasks x 4 trials
    claude-3.5-sonnet-airline.csv   50 tasks x 8 trials

Each CSV is in the passk runs format (problem_id,n,c): n trials of one
task, c of them successful (reward == 1.0 upstream).

Usage:
    python studies/reproduce.py              # print the full results block
    python studies/reproduce.py --from-raw DIR
        Rebuild the CSVs from the four upstream trajectory JSON files in
        DIR (gpt-4o-retail.json, sonnet-35-new-retail.json,
        gpt-4o-airline.json, sonnet-35-new-airline.json, downloaded from
        the pinned commit named in the study), then run the analysis.

All statistics come from the passk library itself (src/passk), with the
bootstrap seed fixed at 0 everywhere, so the output is deterministic.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import os
import sys
from collections import defaultdict

sys.path.insert(
    0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src")
)

from passk import (  # noqa: E402
    bootstrap_mean_interval,
    mean_pass_at_k,
    mean_pass_pow_k,
    paired_comparison,
)
from passk.estimators import pass_at_k, pass_pow_k  # noqa: E402
from passk.runs import RunRecord, load_runs  # noqa: E402

DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
SEED = 0
Z_975 = 1.959964  # 97.5th percentile of the standard normal

CELLS = {
    ("gpt-4o", "retail"): "gpt-4o-retail.csv",
    ("claude-3.5-sonnet", "retail"): "claude-3.5-sonnet-retail.csv",
    ("gpt-4o", "airline"): "gpt-4o-airline.csv",
    ("claude-3.5-sonnet", "airline"): "claude-3.5-sonnet-airline.csv",
}

# Published figures the extraction is validated against, before any new
# analysis is trusted. Pass^1 values are the tau-bench repository README
# figures for these trajectory files; the pass^k spot checks are the
# README's published pass^k values for the same runs.
PUBLISHED_PASS1 = {
    ("gpt-4o", "retail"): 0.604,
    ("claude-3.5-sonnet", "retail"): 0.692,
    ("gpt-4o", "airline"): 0.420,
    ("claude-3.5-sonnet", "airline"): 0.460,
}
PUBLISHED_PASSK_SPOTCHECKS = {
    (("claude-3.5-sonnet", "retail"), 4): 0.462,
    (("gpt-4o", "airline"), 4): 0.200,
    (("gpt-4o", "retail"), 4): 0.383,
    (("claude-3.5-sonnet", "airline"), 4): 0.225,
}

RAW_FILES = {
    "gpt-4o-retail.csv": "gpt-4o-retail.json",
    "claude-3.5-sonnet-retail.csv": "sonnet-35-new-retail.json",
    "gpt-4o-airline.csv": "gpt-4o-airline.json",
    "claude-3.5-sonnet-airline.csv": "sonnet-35-new-airline.json",
}


def extract_counts(trajectories: list[dict]) -> dict[str, tuple[int, int]]:
    """Per-task (n, c) counts from raw tau-bench trajectory records.

    A trajectory counts as a success only when its reward is exactly
    1.0, matching how the benchmark itself scores a task as passed.
    """
    by_task: dict[str, list[float]] = defaultdict(list)
    for record in trajectories:
        by_task[str(record["task_id"])].append(float(record["reward"]))
    return {
        task_id: (len(rewards), sum(1 for r in rewards if r == 1.0))
        for task_id, rewards in by_task.items()
    }


def tasks_needed(diff_mean: float, diff_sd: float) -> float:
    """Tasks at which a paired gap of this size would clear zero.

    Normal approximation on the per-task paired differences: the 95%
    interval on the mean difference excludes zero once
    m >= (z * sd / |mean|)^2. Returns math.inf for a zero gap: no task
    count rescues a difference that is not there.
    """
    if diff_mean == 0.0:
        return math.inf
    return (Z_975 * diff_sd / abs(diff_mean)) ** 2


def rebuild_csvs(raw_dir: str) -> None:
    for csv_name, raw_name in RAW_FILES.items():
        with open(os.path.join(raw_dir, raw_name), encoding="utf-8") as fh:
            counts = extract_counts(json.load(fh))
        out_path = os.path.join(DATA_DIR, csv_name)
        with open(out_path, "w", newline="", encoding="utf-8") as fh:
            writer = csv.writer(fh)
            writer.writerow(["problem_id", "n", "c"])
            for task_id in sorted(counts, key=lambda t: int(t)):
                n, c = counts[task_id]
                writer.writerow([task_id, n, c])
        print(f"rebuilt {csv_name} from {raw_name}: {len(counts)} tasks")


def _paired_diffs(
    runs_a: list[RunRecord], runs_b: list[RunRecord], k: int, estimator: str
) -> list[float]:
    fn = pass_pow_k if estimator == "pass^k" else pass_at_k
    by_id_b = {r.problem_id: r for r in runs_b}
    return [
        fn(by_id_b[r.problem_id].n, by_id_b[r.problem_id].c, k)
        - fn(r.n, r.c, k)
        for r in runs_a
    ]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--from-raw",
        metavar="DIR",
        help="rebuild studies/data/*.csv from raw trajectory JSONs first",
    )
    args = parser.parse_args()
    if args.from_raw:
        rebuild_csvs(args.from_raw)

    runs = {
        cell: load_runs(os.path.join(DATA_DIR, filename))
        for cell, filename in CELLS.items()
    }

    print("== Validation against the published figures ==")
    ok = True
    for cell, published in PUBLISHED_PASS1.items():
        records = runs[cell]
        got = mean_pass_pow_k([(r.n, r.c) for r in records], 1)
        match = abs(got - published) < 0.001
        ok = ok and match
        print(
            f"{cell[0]} / {cell[1]}: recomputed pass^1 = {got:.3f}, "
            f"published = {published:.3f} -> {'MATCH' if match else 'MISMATCH'}"
        )
    for (cell, k), published in PUBLISHED_PASSK_SPOTCHECKS.items():
        records = runs[cell]
        got = mean_pass_pow_k([(r.n, r.c) for r in records], k)
        match = abs(got - published) < 0.0015
        ok = ok and match
        print(
            f"{cell[0]} / {cell[1]}: recomputed pass^{k} = {got:.3f}, "
            f"published = {published:.3f} -> {'MATCH' if match else 'MISMATCH'}"
        )
    if not ok:
        print("VALIDATION FAILED: the extraction does not reproduce the "
              "published figures; no analysis below should be trusted.")
        raise SystemExit(1)

    print("\n== Per-model estimates with 95% bootstrap intervals over tasks ==")
    for (model, domain), records in runs.items():
        counts = [(r.n, r.c) for r in records]
        parts = [f"{model} / {domain} ({len(records)} tasks, "
                 f"n={records[0].n} trials each)"]
        for k in (1, 2, 4, 8):
            if k > records[0].n:
                continue
            value = mean_pass_pow_k(counts, k)
            low, high = bootstrap_mean_interval(
                counts, k, estimator="pass^k", seed=SEED
            )
            parts.append(f"pass^{k} = {value:.3f} [{low:.3f}, {high:.3f}]")
        for k in (2, 4):
            value = mean_pass_at_k(counts, k)
            low, high = bootstrap_mean_interval(
                counts, k, estimator="pass@k", seed=SEED
            )
            parts.append(f"pass@{k} = {value:.3f} [{low:.3f}, {high:.3f}]")
        print("  " + "\n  ".join(parts))

    print("\n== Paired comparisons: claude-3.5-sonnet (B) minus gpt-4o (A) ==")
    for domain in ("retail", "airline"):
        runs_a = runs[("gpt-4o", domain)]
        runs_b = runs[("claude-3.5-sonnet", domain)]
        for estimator, k in (
            ("pass^k", 1),
            ("pass^k", 2),
            ("pass^k", 4),
            ("pass@k", 2),
            ("pass@k", 4),
        ):
            result = paired_comparison(
                runs_a, runs_b, k=k, estimator=estimator, seed=SEED
            )
            print(result.summary())
            diffs = _paired_diffs(runs_a, runs_b, k, estimator)
            mean = sum(diffs) / len(diffs)
            sd = (
                sum((d - mean) ** 2 for d in diffs) / (len(diffs) - 1)
            ) ** 0.5
            needed = tasks_needed(mean, sd)
            needed_txt = (
                f"~{math.ceil(needed)} tasks"
                if math.isfinite(needed)
                else "no finite task count (gap is zero)"
            )
            print(
                f"    tasks needed for a gap this size to exclude zero: "
                f"{needed_txt} (have {len(diffs)})"
            )


if __name__ == "__main__":
    main()
