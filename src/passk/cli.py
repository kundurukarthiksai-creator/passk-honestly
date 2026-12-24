"""Command line interface.

Reads a runs file of per-problem attempt counts and prints pass@k and
pass^k with bootstrap confidence intervals. Two input formats:

- CSV with a header row ``n,c`` (extra columns are ignored), or
- JSON: a list of objects ``[{"n": 10, "c": 7}, ...]``.

Example:

    passk runs.csv --k 1 2 4 --seed 0
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

from .estimators import mean_pass_at_k, mean_pass_pow_k
from .intervals import bootstrap_mean_interval


def load_counts(path: str) -> list[tuple[int, int]]:
    text = Path(path).read_text(encoding="utf-8")
    if path.endswith(".json"):
        rows = json.loads(text)
        return [(int(r["n"]), int(r["c"])) for r in rows]
    reader = csv.DictReader(text.splitlines())
    return [(int(r["n"]), int(r["c"])) for r in reader]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="passk",
        description="pass@k and pass^k with confidence intervals, from a runs file.",
    )
    parser.add_argument("runs", help="CSV (n,c) or JSON runs file")
    parser.add_argument(
        "--k",
        type=int,
        nargs="+",
        default=[1],
        help="one or more k values (default: 1)",
    )
    parser.add_argument("--seed", type=int, default=0, help="bootstrap seed")
    parser.add_argument(
        "--n-boot", type=int, default=2000, help="bootstrap resamples"
    )
    args = parser.parse_args(argv)

    counts = load_counts(args.runs)
    total_n = sum(n for n, _ in counts)
    total_c = sum(c for _, c in counts)
    print(f"problems: {len(counts)}  attempts: {total_n}  successes: {total_c}")
    for k in args.k:
        at = mean_pass_at_k(counts, k)
        at_lo, at_hi = bootstrap_mean_interval(
            counts, k, "pass@k", n_boot=args.n_boot, seed=args.seed
        )
        pw = mean_pass_pow_k(counts, k)
        pw_lo, pw_hi = bootstrap_mean_interval(
            counts, k, "pass^k", n_boot=args.n_boot, seed=args.seed
        )
        print(
            f"k={k}: pass@k = {at:.3f} [{at_lo:.3f}, {at_hi:.3f}]   "
            f"pass^k = {pw:.3f} [{pw_lo:.3f}, {pw_hi:.3f}]"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
