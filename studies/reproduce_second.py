#!/usr/bin/env python3
"""Regenerate every number in studies/second-reproduction.md.

Input (in studies/data/):

    swebench-verified-top.csv
        The top 8 entries of the SWE-bench Verified leaderboard,
        transcribed from the leaderboard's own data file
        (SWE-bench/swe-bench.github.io, data/leaderboards.json,
        retrieved 2026-12-25). Columns: rank, agent, entry, date,
        resolved_pct (the headline % Resolved), instances (500 for
        Verified), resolved_count (the instance count the headline
        implies), attempts (the entry's own "System: Attempts" tag),
        team_checked (the data file's "checked" field), and
        per_instance_details (whether the data file carries per-instance
        resolved flags for the entry).

Usage:
    python studies/reproduce_second.py
        Print the full results block from the shipped CSV.
    python studies/reproduce_second.py --from-source
        Download leaderboards.json, rebuild the CSV from the live
        Verified board, report board-wide per-instance coverage, and
        recount the per-instance resolved flags of every entry that
        carries them against its headline, then run the analysis.

There is no randomness in this study and no bootstrap: the board
publishes one run per entry, so there is nothing to resample. Every
number below is either an analytic interval (Wilson, from this
library), an exact combinatorial range over the per-instance data the
board does not publish, or a count taken from the shipped CSV.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import os
import sys
import urllib.request
from math import comb

sys.path.insert(
    0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src")
)

from passk import wilson_interval  # noqa: E402

DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
BOARD_CSV = os.path.join(DATA_DIR, "swebench-verified-top.csv")
SOURCE_URL = (
    "https://raw.githubusercontent.com/SWE-bench/"
    "swe-bench.github.io/master/data/leaderboards.json"
)
TOP_N = 8

# Headline pairs the study examines, by rank: the 2-instance gap at the
# top, a 12-instance gap a few rows down, and the tie for first place.
PAIRS = [(1, 3), (1, 5), (1, 2)]


def load_board(path: str = BOARD_CSV) -> list[dict]:
    """Load the shipped leaderboard snapshot, with typed numeric fields."""
    with open(path, newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    for row in rows:
        row["rank"] = int(row["rank"])
        row["resolved_pct"] = float(row["resolved_pct"])
        row["instances"] = int(row["instances"])
        row["resolved_count"] = int(row["resolved_count"])
    return rows


def pass_pow_bounds(p: float, k: int) -> tuple[float, float]:
    """Exact range of mean pass^k over tasks, given only the mean.

    Let p_i be a system's per-task success probability and p the mean
    of the p_i (the headline, read as pass^1). Mean pass^k is the mean
    of p_i^k. Because x^k is convex, that mean is minimised when every
    p_i equals p (Jensen), giving p^k, and maximised by pushing mass
    to the extremes p_i in {0, 1}, where p_i^k = p_i and the mean is
    p itself. So mean pass^k lies in [p^k, p], and both endpoints are
    attainable. No distributional assumption is involved; the width of
    the interval is exactly what the missing per-task data hides.
    """
    if k < 1:
        raise ValueError(f"k must be at least 1, got {k}")
    if not 0.0 <= p <= 1.0:
        raise ValueError(f"p must be in [0, 1], got {p}")
    return (p**k, p)


def pass_at_bounds(p: float, k: int) -> tuple[float, float]:
    """Exact range of mean pass@k over tasks, given only the mean.

    Mean pass@k is the mean of 1 - (1 - p_i)^k. The function
    1 - (1 - x)^k is concave, so by Jensen its mean is maximised when
    every p_i equals p, giving 1 - (1 - p)^k, and minimised at the
    extremes p_i in {0, 1}, giving p. So mean pass@k lies in
    [p, 1 - (1 - p)^k].
    """
    if k < 1:
        raise ValueError(f"k must be at least 1, got {k}")
    if not 0.0 <= p <= 1.0:
        raise ValueError(f"p must be in [0, 1], got {p}")
    return (p, 1.0 - (1.0 - p) ** k)


def discordance_range(x: int, y: int, n: int) -> tuple[int, int]:
    """Range of discordant-instance counts consistent with two headlines.

    Two entries resolved x and y of the same n instances. If b of the
    instances were resolved by both, the discordant count (resolved by
    exactly one) is x + y - 2b. The overlap b can range from
    max(0, x + y - n) to min(x, y), so the discordant count ranges
    over [x + y - 2*min(x, y), x + y - 2*max(0, x + y - n)]. The
    headlines alone fix nothing inside that range.
    """
    both_max = min(x, y)
    both_min = max(0, x + y - n)
    return (x + y - 2 * both_max, x + y - 2 * both_min)


def mcnemar_exact_p(b: int, c: int) -> float:
    """Two-sided exact McNemar p-value for discordant counts b and c.

    Under the null, each discordant instance is a fair coin between
    the two systems, so the smaller of b and c is binomial(b + c, 1/2)
    and the two-sided p-value doubles its lower tail.
    """
    d = b + c
    if d == 0:
        return 1.0
    tail = sum(comb(d, i) for i in range(min(b, c) + 1)) / 2**d
    return min(1.0, 2.0 * tail)


def validate_board(rows: list[dict]) -> bool:
    """Check the snapshot's internal consistency before any analysis.

    On a 500-instance board a % Resolved quoted to one decimal must
    correspond to an exact instance count; if any row's count does not
    reproduce its headline, the transcription is wrong and nothing
    below should be trusted.
    """
    ok = True
    pcts = [r["resolved_pct"] for r in rows]
    if pcts != sorted(pcts, reverse=True):
        print("VALIDATION FAILED: rows are not in descending order.")
        ok = False
    for r in rows:
        implied = r["resolved_count"] / r["instances"] * 100.0
        match = abs(implied - r["resolved_pct"]) < 1e-9
        ok = ok and match
        print(
            f"rank {r['rank']}: {r['entry']}: count {r['resolved_count']}"
            f"/{r['instances']} = {implied:.1f}%, published "
            f"{r['resolved_pct']:.1f}% -> {'MATCH' if match else 'MISMATCH'}"
        )
    return ok


def analyse(rows: list[dict]) -> None:
    by_rank = {r["rank"]: r for r in rows}

    print("\n== Wilson 95% intervals from the headline counts ==")
    print("(the one interval a headline and a known n do determine; it")
    print("measures task-set sampling noise for a single entry, and it")
    print("is NOT a comparison between entries)")
    for r in rows:
        low, high = wilson_interval(r["resolved_count"], r["instances"])
        print(
            f"rank {r['rank']}: {r['resolved_pct']:.1f}% "
            f"[{100 * low:.1f}, {100 * high:.1f}]  "
            f"(half-width {100 * (high - low) / 2:.1f} pts)"
        )

    top = by_rank[1]
    p = top["resolved_count"] / top["instances"]
    print(f"\n== What the leader's {top['resolved_pct']:.1f}% cannot say ==")
    print("If this system were re-run k times per instance, its mean")
    print("pass^k and pass@k would lie in these exact ranges; the")
    print("headline is consistent with every value inside them:")
    for k in (2, 4, 8):
        lo_k, hi_k = pass_pow_bounds(p, k)
        lo_a, hi_a = pass_at_bounds(p, k)
        print(
            f"  k={k}: pass^{k} in [{lo_k:.3f}, {hi_k:.3f}]   "
            f"pass@{k} in [{lo_a:.3f}, {hi_a:.3f}]"
        )

    print("\n== Paired comparisons: what the missing overlap hides ==")
    for rank_a, rank_b in PAIRS:
        a, b = by_rank[rank_a], by_rank[rank_b]
        x, y, n = a["resolved_count"], b["resolved_count"], a["instances"]
        d_lo, d_hi = discordance_range(x, y, n)
        print(
            f"rank {rank_a} ({x}/{n}) vs rank {rank_b} ({y}/{n}): "
            f"gap {abs(x - y)} instances; discordant instances can "
            f"range over [{d_lo}, {d_hi}]"
        )
        for d in (d_lo, d_hi):
            bb = (d + (x - y)) // 2
            cc = d - bb
            print(
                f"    at discordance {d}: split {bb}/{cc}, "
                f"McNemar exact two-sided p = {mcnemar_exact_p(bb, cc):.4f}"
            )


def _attempts_of(entry: dict) -> str:
    for tag in entry.get("tags") or []:
        if tag.startswith("System: Attempts - "):
            return tag.removeprefix("System: Attempts - ").strip()
    return "not recorded"


def _checked_of(entry: dict) -> str:
    checked = entry.get("checked")
    if checked is True:
        return "true"
    if checked is None:
        return "not recorded"
    return "false"


def rebuild_from_source() -> list[dict]:
    """Rebuild the snapshot from the live leaderboard data file.

    Also reports the board-wide facts the shipped snapshot cannot
    carry: how many Verified entries include per-instance details at
    all, and whether the details of the entries that include them
    recount to their own headlines.
    """
    with urllib.request.urlopen(SOURCE_URL, timeout=120) as resp:
        data = json.load(resp)
    boards = {b["name"]: b["results"] for b in data["leaderboards"]}
    verified = boards["Verified"]
    with_details = [e for e in verified if e.get("per_instance_details")]
    print(
        f"Verified board: {len(verified)} entries, {len(with_details)} "
        "carry per-instance details in the data file."
    )
    for e in with_details:
        flags = e["per_instance_details"]
        recounted = sum(1 for v in flags.values() if v["resolved"])
        implied = recounted / len(flags) * 100.0
        match = abs(implied - e["resolved"]) < 0.05
        print(
            f"  recount {e['name']}: {recounted}/{len(flags)} = "
            f"{implied:.1f}% vs headline {e['resolved']:.1f}% -> "
            f"{'MATCH' if match else 'MISMATCH'}"
        )
    top = sorted(verified, key=lambda e: e["resolved"], reverse=True)[:TOP_N]
    rows = []
    with open(BOARD_CSV, "w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(
            [
                "rank", "agent", "entry", "date", "resolved_pct",
                "instances", "resolved_count", "attempts",
                "team_checked", "per_instance_details",
            ]
        )
        for i, e in enumerate(top, start=1):
            count = round(e["resolved"] * 5)
            row = [
                i, e.get("agent", ""), e["name"], e.get("date", ""),
                e["resolved"], 500, count, _attempts_of(e),
                _checked_of(e),
                "yes" if e.get("per_instance_details") else "no",
            ]
            writer.writerow(row)
            rows.append(
                {
                    "rank": i,
                    "agent": row[1],
                    "entry": row[2],
                    "date": row[3],
                    "resolved_pct": float(e["resolved"]),
                    "instances": 500,
                    "resolved_count": count,
                    "attempts": row[7],
                    "team_checked": row[8],
                    "per_instance_details": row[9],
                }
            )
    print(f"rebuilt {BOARD_CSV} from {SOURCE_URL}: top {len(rows)} entries")
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--from-source",
        action="store_true",
        help="rebuild the snapshot from the live leaderboards.json first",
    )
    args = parser.parse_args()
    rows = rebuild_from_source() if args.from_source else load_board()

    print("== Validation of the snapshot against its own headlines ==")
    if not validate_board(rows):
        print("VALIDATION FAILED: the snapshot does not reproduce the "
              "published headlines; no analysis below should be trusted.")
        raise SystemExit(1)
    analyse(rows)


if __name__ == "__main__":
    main()
