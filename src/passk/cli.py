"""Command line interface.

Three commands:

    passk runs.csv --k 1 2 4 [--seed 0]
        Week 1 form, kept working: one system's pass@k and pass^k with
        bootstrap intervals, plus cost-adjusted success when the runs
        file carries cost data.

    passk compare a.csv b.csv --k 2 [--seed 0]
        Paired comparison of two systems over the same problems.

    passk decompose runs.csv
        Variance decomposition: problem difficulty vs sampling noise.

Runs files follow docs/runs-format.md; invalid files fail with the
validator's message naming the row and the rule broken.
"""

from __future__ import annotations

import argparse
import sys

from .compare import (
    cost_adjusted_success,
    paired_comparison,
    variance_decomposition,
)
from .estimators import mean_pass_at_k, mean_pass_pow_k
from .intervals import bootstrap_mean_interval
from .runs import RunsFormatError, load_counts, load_runs

__all__ = ["load_counts", "main"]


def _estimate(args: argparse.Namespace) -> int:
    records = load_runs(args.runs)
    counts = [(r.n, r.c) for r in records]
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
        print("  " + cost_adjusted_success(records, k, "pass@k").summary())
    return 0


def _compare(args: argparse.Namespace) -> int:
    runs_a = load_runs(args.runs_a)
    runs_b = load_runs(args.runs_b)
    for estimator in ("pass@k", "pass^k"):
        result = paired_comparison(
            runs_a,
            runs_b,
            k=args.k,
            n_boot=args.n_boot,
            seed=args.seed,
            estimator=estimator,
        )
        print(result.summary())
    return 0


def _decompose(args: argparse.Namespace) -> int:
    records = load_runs(args.runs)
    d = variance_decomposition(records)
    print(f"problems: {d.n_problems}  mean success rate: {d.mean_rate:.3f}")
    if d.observed_variance is not None:
        print(f"observed variance of per-problem rates: {d.observed_variance:.4f}")
        print(f"  across-problem (difficulty): {d.across_problem_variance:.4f}")
        print(f"  within-problem (sampling):   {d.within_problem_variance:.4f}")
    print(d.summary())
    return 0


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    parser = argparse.ArgumentParser(
        prog="passk",
        description="pass@k and pass^k with confidence intervals, honestly.",
    )
    sub = parser.add_subparsers(dest="command")

    p_compare = sub.add_parser(
        "compare", help="paired comparison of two systems on the same problems"
    )
    p_compare.add_argument("runs_a", help="runs file for system A")
    p_compare.add_argument("runs_b", help="runs file for system B")
    p_compare.add_argument("--k", type=int, default=1, help="k value (default: 1)")
    p_compare.add_argument("--seed", type=int, default=0, help="bootstrap seed")
    p_compare.add_argument("--n-boot", type=int, default=2000)

    p_decompose = sub.add_parser(
        "decompose", help="variance decomposition of one system's runs"
    )
    p_decompose.add_argument("runs", help="runs file")

    # Legacy single-file form (Week 1): `passk runs.csv --k 1 2`.
    if argv and argv[0] not in ("compare", "decompose", "-h", "--help"):
        legacy = argparse.ArgumentParser(
            prog="passk",
            description="pass@k and pass^k with confidence intervals, "
            "from a runs file.",
        )
        legacy.add_argument("runs", help="CSV or JSON runs file")
        legacy.add_argument(
            "--k", type=int, nargs="+", default=[1],
            help="one or more k values (default: 1)",
        )
        legacy.add_argument("--seed", type=int, default=0)
        legacy.add_argument("--n-boot", type=int, default=2000)
        args = legacy.parse_args(argv)
        try:
            return _estimate(args)
        except (RunsFormatError, ValueError) as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2

    args = parser.parse_args(argv)
    try:
        if args.command == "compare":
            return _compare(args)
        if args.command == "decompose":
            return _decompose(args)
    except (RunsFormatError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    parser.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
