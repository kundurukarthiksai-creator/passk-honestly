# Second reproduction study: an honest audit of the SWE-bench Verified leaderboard

**Date:** 2026-12-25
**Subject:** the SWE-bench Verified leaderboard (swebench.com), the field's
flagship agent benchmark board, and the single "% Resolved" figure it
publishes per entry.
**Tool:** this repository's Wilson interval, plus exact combinatorics over
the per-instance data the board does not publish.
**Reproduce it:** `python studies/reproduce_second.py` regenerates every
number below from `studies/data/swebench-verified-top.csv`.
`python studies/reproduce_second.py --from-source` first rebuilds that
CSV from the live leaderboard data file, reports board-wide per-instance
coverage, and recounts the per-instance details that do exist.

## Why this board

The first study in this series audited τ-bench, whose repository ships
full per-trial trajectories: the best case for reproducibility. This one
audits the opposite case, chosen deliberately:

- SWE-bench Verified is the most-quoted agent leaderboard in the field.
  Its headline numbers drive model announcements and purchasing
  decisions.
- The board publishes exactly one number per entry: % Resolved over a
  fixed set of 500 instances. No repeated runs exist anywhere for any
  entry, so no pass^k, no run-to-run variance, and no trial-level
  quantity of any kind can be computed from public data, by anyone.
- Per-instance results (which of the 500 instances each entry resolved)
  exist for only a minority of entries, in a data file behind the site
  rather than on the board itself, and, as the snapshot below shows,
  for none of the entries at the top of the table.

## The source, exactly

- Leaderboard: https://www.swebench.com/ (Verified board, 500 instances,
  a human-filtered subset of SWE-bench; the site states the instance
  count itself).
- Data file behind the board:
  https://raw.githubusercontent.com/SWE-bench/swe-bench.github.io/master/data/leaderboards.json
  retrieved 2026-12-25. The top 8 Verified entries were transcribed
  verbatim into `studies/data/swebench-verified-top.csv`, including
  each entry's own "System: Attempts" tag, its "checked" field, and
  whether the file carries `per_instance_details` for it.
- One staleness warning, from secondary reporting: the data file was
  last changed on 2026-09-01 and its newest Verified entry is dated
  2026-02-26, with at least two runs merged into the project's
  experiments repository in September 2026 absent from the board
  (onspec.sh, 2026-12-02, citing a GitHub issue on the project;
  entry counts of 180 for the Verified board are from ModelHub's
  SOURCES.md analysis of the same file). The site shows no notice of
  this. This study is an audit of the board as published; if the board
  is frozen, it is an audit of a frozen board that still presents
  itself as current.

The top of the board, as published:

| rank | entry | date | % Resolved | instances | attempts | team-checked | per-instance data |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | Sonar Foundation Agent + Claude 4.5 Opus | 2025-12-05 | 79.2 | 396/500 | 1 | no | no |
| 2 | live-SWE-agent + Claude 4.5 Opus medium (20251101) | 2025-12-15 | 79.2 | 396/500 | 1 | no | no |
| 3 | TRAE + Doubao-Seed-Code | 2025-09-28 | 78.8 | 394/500 | 2+ | no | no |
| 4 | live-SWE-agent + Gemini 3 Pro Preview (2025-11-18) | 2025-11-20 | 77.4 | 387/500 | 1 | no | no |
| 5 | EPAM AI/Run Developer Agent v20250719 + Claude 4 Sonnet | 2025-08-04 | 76.8 | 384/500 | 2+ | no | no |
| 6 | Atlassian Rovo Dev (2025-09-02) | 2025-09-02 | 76.8 | 384/500 | 2 | no | no |
| 7 | mini-SWE-agent, Claude 4.5 Opus (high) | 2026-02-17 | 76.8 | 384/500 | 1 | not recorded | yes |
| 8 | ACoder | 2025-08-19 | 76.4 | 382/500 | 2+ | no | no |

Three structural facts fall straight out of the transcription, before
any statistics:

- **The headline is not one quantity.** Half of the top eight are
  multi-attempt systems ("Attempts - 2" or "2+" in the board's own
  tags): their % Resolved is the outcome after retries or multiple
  attempts per instance, with the attempt count and selection rule
  undisclosed. The other half ran one attempt. A single-attempt pass^1
  and an attempts-2+ success rate are ranked in one column as if they
  were the same measurement.
- **The top of the board is not team-checked.** The data file's
  "checked" field is false for seven of the top eight and null for the
  eighth. None carries the SWE-bench team's verification mark.
- **Cost is missing where it matters.** Seven of the top eight report
  no cost figure at all in the data file (the field is null); the one
  exception is the mini-SWE-agent entry at rank 7. No cost-adjusted
  comparison of the leaders is possible from public data.

## What could be recomputed, and what could not

Could, from the headline and the known n = 500 alone:

- The exact instance counts. A percentage quoted to one decimal on 500
  instances is a count in disguise (79.2% is 396), and the script
  validates every shipped row this way.
- A Wilson 95% interval per entry (below). This is the one interval
  the published data determines, and it describes a single entry's
  task-set sampling noise. It is not a comparison between entries.
- Exact ranges, derived below, for the quantities the board hides.
  These are not estimates: they are the full sets of values consistent
  with the published headlines.

Could not, from anything public:

- **Any pass^k or repeated-run quantity.** No entry publishes repeated
  runs; most publish exactly one run of one attempt configuration.
  Section "The headline findings" shows how wide the resulting
  ignorance is, exactly.
- **Paired comparisons between the leaders.** A paired test needs the
  per-instance overlap: which instances both entries resolved. Seven
  of the top eight publish no per-instance data, so every pair
  involving them is untestable. (For the minority of entries
  board-wide that do carry per-instance details, `--from-source`
  recounts those details against their headlines; the one top-eight
  carrier, rank 7, can be recounted the same way, but a recount of one
  entry is not a comparison.)
- **Run-to-run variance, per-repository breakdowns for the leaders,
  and cost-adjusted rankings**, for the reasons above.

## The intervals the headline does determine

Wilson 95% intervals, from the counts alone:

| rank | % Resolved | Wilson 95% interval |
| --- | --- | --- |
| 1 | 79.2 | [75.4, 82.5] |
| 2 | 79.2 | [75.4, 82.5] |
| 3 | 78.8 | [75.0, 82.2] |
| 4 | 77.4 | [73.5, 80.8] |
| 5 | 76.8 | [72.9, 80.3] |
| 6 | 76.8 | [72.9, 80.3] |
| 7 | 76.8 | [72.9, 80.3] |
| 8 | 76.4 | [72.5, 79.9] |

Each interval is about 7 points wide (half-width roughly 3.5 points).
The entire spread from rank 1 to rank 8 is 2.8 points. Read carefully:
overlapping single-entry intervals do not by themselves prove the gaps
are noise, because the entries ran the *same* 500 instances and a
paired analysis could be much sharper. The paired analysis is exactly
the thing the missing per-instance data makes impossible. That is the
subject of the next section.

## The headline findings

**A 2-instance gap at the top cannot be significant under any
arrangement of the hidden data.** Ranks 1 and 3 resolved 396 and 394
instances. Their overlap can range from 394 (rank 3's successes almost
a subset of rank 1's; only 2 discordant instances) down to 290 (210
discordant instances). At the most favourable extreme for the leader,
the discordant split is 2/0 and McNemar's exact two-sided p-value is
0.50: no evidence at all. At the other extreme the split is 106/104
and p is 0.95. The published ordering of ranks 1 and 3 is, on the
public record, indistinguishable from a coin flip, and no arrangement
of the unpublished data could rescue it, because the gap itself is
only 2 instances.

**A 12-instance gap further down proves nothing either, in the
opposite way.** Ranks 1 and 5 resolved 396 and 384. The discordant
count can range from 12 to 220. If the overlap is maximal, the split
is 12/0 and McNemar's exact p is 0.0005: a clearly real gap. If the
overlap is minimal, the split is 116/104 and p is 0.46: nothing there.
Both stories are fully consistent with the two published numbers. The
headlines do not merely fail to settle which is true; they are
consistent with opposite conclusions, and only the per-instance data
that seven of the top eight withhold could decide between them.

**Even a tie hides almost everything.** The two co-leaders at 79.2%
could, consistent with their identical headlines, disagree on anywhere
from 0 to 208 of the 500 instances, 41.6% of the board. Identical
scores are compatible with identical systems and with systems that
fail on almost disjoint halves of each other's failures.

**The leader's pass^k is somewhere in a 40-point range.** Read the
79.2% headline as a mean per-instance success probability. If the same
system were re-run k times per instance, its mean pass^k is bounded
exactly by [p^k, p] (the low end when every instance is equally hard
for it, the high end when instances split into always-solved and
never-solved), and its mean pass@k by [p, 1 - (1 - p)^k]:

| k | pass^k range | pass@k range |
| --- | --- | --- |
| 2 | [0.627, 0.792] | [0.792, 0.957] |
| 4 | [0.394, 0.792] | [0.792, 0.998] |
| 8 | [0.155, 0.792] | [0.792, >0.999] |

These bounds are exact, not assumption-driven estimates: every value
inside them is consistent with the headline, and no value outside them
is. A claim like "the leading system solves four consecutive attempts
at least 60% of the time" or "...at most 50% of the time" is simply
not decidable from anything the board publishes. And for the four
multi-attempt entries in the top eight, even this framing is generous:
their headline is not a single-attempt rate to begin with, so the
bounds describe a quantity adjacent to, not equal to, what they
reported.

## What the claims would need

- **Per-instance resolved lists for every entry**, in the data file
  the site already maintains. The field exists; it is populated for a
  minority of entries and for none of the top six. With it, every
  paired comparison in this study becomes a computation instead of a
  range.
- **Attempts and selection rules in the headline itself**, not in a
  tag: a 79.2% earned in one attempt and a 78.8% earned in 2+ attempts
  are different claims and should not share a column silently.
- **Repeated runs, or an honest single-run label.** One run per entry
  means pass^k is not merely unreported but undefined by the data.
  Even a handful of repeat runs of the top systems would bound the
  run-to-run variance that currently has to be taken on faith.
- **A board that moves, or says it has not.** A leaderboard whose data
  file has been static for months while new results land elsewhere in
  the project's own repositories should say so on its face.

## Limits of this study, stated plainly

- The discordance and McNemar ranges assume both entries in a pair ran
  the same 500 Verified instances. That is the board's own framing
  (one split, one instance count), but the data file does not prove
  per-entry that no instance was skipped; if an entry silently ran a
  subset, its headline is not even the count this study takes it to
  be.
- The Wilson intervals treat the 500 instances as a sample from a
  wider population of tasks, the same task-set-noise framing as the
  first study. For the fixed board itself the counts are exact; the
  intervals answer "how much would this move on a similar 500
  instances", which is the question a reader comparing systems
  actually cares about.
- The pass^k / pass@k bounds model a hypothetical repeated-run
  version of the same system. They quantify what a headline hides;
  they are not measurements of any system's reliability, and this
  study reports no measured pass^k for any SWE-bench entry, because
  none exists in public data.
- Entries are systems (scaffold, model, attempt policy, and date), not
  models. Nothing here ranks models, and the two 79.2% entries share a
  model while differing in scaffold.
- The snapshot is the top 8 of the board as published on 2026-12-25.
  Board-wide per-instance coverage is computable with `--from-source`;
  the coverage claims in this study are scoped to the top eight,
  where they were verified entry by entry.
- Nothing here re-runs any system. Every number derives from the
  leaderboard's own published data file or from exact combinatorics
  over it.
