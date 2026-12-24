# First reproduction study: what τ-bench's own published runs actually support

**Date:** 2026-12-24
**Subject:** the historical trajectories published in the τ-bench repository
(Sierra Research), and the pass^1 / pass^k figures its README reports for them.
**Tool:** this repository's own estimators, intervals, and paired comparison,
applied to per-task success counts extracted from those trajectories.
**Reproduce it:** `python studies/reproduce.py` regenerates every number
below from `studies/data/*.csv`. `python studies/reproduce.py --from-raw DIR`
first rebuilds those CSVs from the raw upstream trajectory files.

## The source, exactly

τ-bench (Yao et al., 2024, arXiv:2406.12045; ICLR 2025) is the benchmark that
introduced pass^k, and its GitHub repository ships the full per-trial
trajectories behind its best-known model comparison:

- Repository: https://github.com/sierra-research/tau-bench
- Pinned commit: `59a200c6d575d595120f1cb70fea53cef0632f6b`
- Folder: `historical_trajectories/`, four files:
  `gpt-4o-retail.json` (460 runs), `sonnet-35-new-retail.json` (920 runs),
  `gpt-4o-airline.json` (200 runs), `sonnet-35-new-airline.json` (400 runs).
- Each record carries a `task_id`, a `trial` index, and a binary `reward`
  (1.0 or 0.0). Grouping by task gives the per-task counts this library
  consumes: GPT-4o ran 4 trials per task, Claude 3.5 Sonnet (2024-10-22)
  ran 8 trials per task, over the same 115 retail tasks and the same 50
  airline tasks.

The extracted counts are shipped as `studies/data/gpt-4o-retail.csv`,
`studies/data/claude-3.5-sonnet-retail.csv`,
`studies/data/gpt-4o-airline.csv`, and
`studies/data/claude-3.5-sonnet-airline.csv`, in this project's runs format.

One provenance warning: these files are **not** the runs behind Table 2 of
the τ-bench paper. The paper reports GPT-4o at 35.2% pass^1 on airline;
these trajectories give 42.0%. The paper's headline pass^8 figure likewise
comes from a different run set. This study is about the repository's
published trajectories and the README figures attached to them, which are
the numbers most often quoted from the repo.

## Validation first

Before any new analysis, the extraction was checked against the figures
the repository itself publishes for these files. All eight checks match
to rounding:

| quantity | recomputed | published |
| --- | --- | --- |
| GPT-4o retail pass^1 | 0.604 | 0.604 |
| Sonnet retail pass^1 | 0.692 | 0.692 |
| GPT-4o airline pass^1 | 0.420 | 0.420 |
| Sonnet airline pass^1 | 0.460 | 0.460 |
| Sonnet retail pass^4 | 0.462 | 0.462 |
| GPT-4o retail pass^4 | 0.383 | 0.383 |
| GPT-4o airline pass^4 | 0.200 | 0.200 |
| Sonnet airline pass^4 | 0.224 | 0.225 |

`reproduce.py` re-runs this validation on every invocation and refuses to
print analysis if it fails.

## What the intervals look like

pass^k point estimates with 95% bootstrap intervals over tasks (seed 0):

| model / domain | pass^1 | pass^2 | pass^4 | pass^8 |
| --- | --- | --- | --- | --- |
| GPT-4o retail (115 tasks, 4 trials) | 0.604 [0.533, 0.674] | 0.491 [0.412, 0.570] | 0.383 [0.296, 0.470] | not computable (only 4 trials) |
| Sonnet retail (115 tasks, 8 trials) | 0.692 [0.631, 0.754] | 0.576 [0.504, 0.648] | 0.462 [0.387, 0.542] | 0.357 [0.270, 0.443] |
| GPT-4o airline (50 tasks, 4 trials) | 0.420 [0.325, 0.525] | 0.273 [0.170, 0.390] | 0.200 [0.100, 0.320] | not computable (only 4 trials) |
| Sonnet airline (50 tasks, 8 trials) | 0.460 [0.365, 0.565] | 0.326 [0.224, 0.439] | 0.224 [0.130, 0.339] | 0.160 [0.060, 0.280] |

On airline, a single model's pass^1 carries an interval roughly 20 points
wide. Two models whose airline intervals overlap this much cannot be
ranked by their point estimates, and the paired analysis below confirms
that directly.

## The headline findings

Paired comparisons (Sonnet minus GPT-4o, same tasks, 95% paired bootstrap
over tasks, seed 0):

**Retail: the lead is real for capability, not established for reliability.**
Sonnet's retail lead is distinguishable from task-set noise at pass^1
(+8.8 points, [+2.6, +14.9]), pass^2 (+8.5, [+1.1, +15.7]), pass@2 (+9.1)
and pass@4 (+7.8). But at pass^4, the strict reliability end of the scale,
the +8.0 point gap comes with an interval of [-1.0, +17.2]: it includes
zero. The ranking the README implies survives at pass^1 and does not
survive, on this data, at the pass^k value the benchmark exists to
promote. At the observed gap size and per-task variance, roughly 153
retail tasks would be needed for that pass^4 gap to clear zero; the
benchmark has 115.

**Airline: no gap between these two models is distinguishable at all.**
All five comparisons include zero: pass^1 (+4.0, [-5.0, +13.5]), pass^2
(+5.2, [-4.3, +15.1]), pass^4 (+2.4, [-6.5, +11.2]), pass@2 (+2.8), and
pass@4, where the point estimate itself flips sign (-0.9, [-12.6, +10.6]).
On 50 tasks, the published airline ordering of GPT-4o and Sonnet is,
statistically, a coin flip dressed as a ranking. A pass^1 gap of the
observed size would need roughly 278 tasks to distinguish; the pass^4 gap
would need roughly 744. The benchmark has 50.

**pass^8, the paper's headline metric, is one-sided in this data.**
GPT-4o ran only 4 trials per task in these files, so its pass^8 cannot be
computed at all; only Sonnet has an 8-trial estimate (retail 0.357
[0.270, 0.443]; airline 0.160 [0.060, 0.280]). Any pass^8 comparison
between these two models has to come from some other run set, and a
reader of the repo alone cannot check it.

## What the claims would need

Two levers, and they are not interchangeable:

- **More tasks** is what the gaps above are starved of. The paired
  intervals are driven by task-set noise; the task counts in the table
  (~153 retail tasks for the pass^4 gap, ~278 airline tasks for the
  pass^1 gap, ~744 for the airline pass^4 gap) are normal-approximation
  estimates holding the observed gap and per-task variance fixed.
- **More trials per task** matters most where n is smallest. GPT-4o's
  pass^4 rests on exactly 4 trials per task, so each task's estimate is
  coarse (it is 1 only when all 4 trials succeeded, in units of
  C(c,4)/C(4,4)); Sonnet's pass^4 draws 4 from 8 and is smoother. Equal
  trial counts would also remove the asymmetry that currently makes
  pass^8 computable for one model and not the other.

## Limits of this study, stated plainly

- The bootstrap intervals resample **tasks**, so they measure task-set
  noise. They do not capture run-to-run variation beyond what the
  per-task counts already contain, and they assume trials within a task
  are independent. In τ-bench the simulated user is itself a language
  model run under fixed settings, so trials may be correlated in ways
  the counts cannot show; if they are, every interval here is narrower
  than the truth.
- The two models were run with **different trial counts** (4 vs 8). The
  estimators are unbiased at either n, but their per-task precision
  differs, and the paired comparison inherits that asymmetry.
- The "tasks needed" figures are planning approximations (normal
  approximation on the paired differences), not guarantees; a larger
  task set with a different difficulty mix would change both the gap
  and its variance.
- These are 2024 models on a 2024 benchmark snapshot, studied because
  the data is fully public, not because the ranking matters today. The
  finding is about what published few-trial numbers can support, and it
  transfers to any leaderboard built the same way.
- Nothing here re-runs any agent. Every number derives from the
  published trajectories at the pinned commit; if those files change,
  the validation step will say so before the analysis does.
