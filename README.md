# pass^k, honestly

**A small statistics library that turns repeated-run agent eval results into pass@k and pass^k with confidence intervals, so a leaderboard number comes with its uncertainty attached.**

## Why single-run scores mislead

Most agent leaderboards report one number per system, from one run, or from an average that hides the spread. Two systems a few points apart are routinely indistinguishable once you account for run-to-run variance and which problems happened to be in the set, and a system that solves a task once in ten tries is not the same product as one that solves it ten times in ten. Two metrics from the literature frame the honest version of the question:

- **pass@k** (Chen et al., 2021): the probability that at least one of k attempts at a problem succeeds. It measures capability: can the system do it at all?
- **pass^k** (τ-bench, 2024): the probability that all k repeated trials of the same task succeed. It measures reliability: can the system do it every time?

A system can have pass@10 near 1.0 and pass^10 near 0. Reporting only the first number is how leaderboards mislead. This library computes both, from the same per-problem counts, with intervals.

## Quick start

```bash
pip install -e .
```

```python
from passk import pass_at_k, pass_pow_k, wilson_interval, bootstrap_mean_interval

# One problem: 10 attempts, 5 successes
pass_at_k(10, 5, 2)   # 0.7778: at least one of 2 attempts succeeds
pass_pow_k(10, 5, 2)  # 0.2222: both of 2 attempts succeed

# A whole eval: (n, c) counts per problem
counts = [(10, 5), (10, 6), (10, 4), (10, 5), (10, 7), (10, 3)]
bootstrap_mean_interval(counts, k=1, estimator="pass@k", seed=0)
```

Or from the command line, with a CSV of `n,c` rows (or the JSON format in the CLI help):

```bash
passk runs.csv --k 1 2 4
```

## The comparison layer (Week 2)

Single-system numbers cannot answer the questions people actually ask of a leaderboard. Week 2 adds three tools, all over runs files validated against the documented format in [docs/runs-format.md](docs/runs-format.md) (`problem_id,n,c` plus optional `cost_usd` and `tokens` columns; invalid files are refused with the row and rule named):

- **Paired comparison** (`passk compare a.csv b.csv --k 2`): both systems must cover exactly the same problem ids, or the command errors out naming the mismatched ids. Problems are resampled in pairs, so the interval on the difference B − A reflects problem-set noise only, and the report states plainly whether the interval excludes zero.
- **Variance decomposition** (`passk decompose runs.csv`): splits the observed spread of per-problem success rates into across-problem variance (genuine difficulty differences) and within-problem variance (binomial sampling noise from finite runs), with a plain-language summary of which lever would change the picture: more runs, or more problems.
- **Cost-adjusted success**: when a runs file carries `cost_usd` and/or `tokens` for every problem, the estimate command also reports observed successes per dollar and per 1k tokens. When cost data is absent or partial, it prints "unavailable" with the reason. Cost numbers are never estimated or filled in.

### Worked example

The repo ships two small example runs files, `examples/system-a.csv` and `examples/system-b.csv`: the same 8 problems, 10 attempts each, with cost and token columns. System B scores higher and costs more per problem. Everything below is the commands' actual output (seed 0):

```bash
passk examples/system-a.csv --k 1 2
```
```
problems: 8  attempts: 80  successes: 44
k=1: pass@k = 0.550 [0.388, 0.700]   pass^k = 0.550 [0.388, 0.700]
  Cost-adjusted success: 13.29 observed successes per dollar, 1.329 mean pass@k (k=1) per dollar per problem; 0.31 observed successes per 1k tokens, 0.031 mean pass@k (k=1) per 1k tokens per problem.
k=2: pass@k = 0.767 [0.617, 0.900]   pass^k = 0.333 [0.161, 0.506]
  Cost-adjusted success: 13.29 observed successes per dollar, 1.853 mean pass@k (k=2) per dollar per problem; 0.31 observed successes per 1k tokens, 0.043 mean pass@k (k=2) per 1k tokens per problem.
```

```bash
passk compare examples/system-a.csv examples/system-b.csv --k 2
```
```
pass@k (k=2) over 8 shared problems: A = 0.767, B = 0.886, B - A = +0.119 [+0.047, +0.197] (95% paired bootstrap): the interval excludes zero, so the gap is distinguishable from problem-set noise at this confidence level.
pass^k (k=2) over 8 shared problems: A = 0.333, B = 0.464, B - A = +0.131 [+0.067, +0.183] (95% paired bootstrap): the interval excludes zero, so the gap is distinguishable from problem-set noise at this confidence level.
```

```bash
passk decompose examples/system-a.csv
```
```
problems: 8  mean success rate: 0.550
observed variance of per-problem rates: 0.0600
  across-problem (difficulty): 0.0405
  within-problem (sampling):   0.0195
Of the observed spread in per-problem success rates, about 68% comes from problems genuinely differing in difficulty and about 32% is sampling noise from finite runs per problem. The spread is mostly real difficulty differences, so more runs per problem would change the picture little; more problems would.
```

On only 8 problems these intervals are wide and the verdicts are fragile; that is the honest state of most published comparisons too, which is why the sample size is printed in every report.

## Studies

- **[First reproduction study](studies/first-reproduction.md)** (2026-12-24): passk turned on τ-bench's own published trajectories (Sierra Research, pinned commit, per-trial data shipped in the benchmark repo). On τ-bench's own published runs, Sonnet's retail lead over GPT-4o is real at pass^1 but not distinguishable at pass^4, and on airline none of the gaps between the two models is distinguishable from task-set noise. Every number regenerates with `python studies/reproduce.py`, and the script validates its extraction against the repo's published figures before analysing anything.
- **[Second reproduction study](studies/second-reproduction.md)** (2026-12-25): an audit of SWE-bench Verified, a flagship board that publishes one number per entry and no per-trial data. The top-8 spread is 2.8 points while each entry's own Wilson interval is about 7 points wide; the rank 1 vs rank 3 gap is 2 instances and cannot be significant under any arrangement of the hidden per-instance data, and the leader's pass^4 is only bounded, in [0.394, 0.792], never measured. Every number regenerates with `python studies/reproduce_second.py` from the shipped top-8 CSV.

## What the estimators are

Both estimators are unbiased and computed from counts alone, using exact combinatorics (draws without replacement):

- pass@k = 1 − C(n−c, k) / C(n, k)
- pass^k = C(c, k) / C(n, k)

Intervals come in two kinds: a Wilson score interval for a single proportion, which stays honest at the edges (0 successes does not prove a rate of 0), and a percentile bootstrap over problems for the mean estimators, which captures how much of a leaderboard gap is just problem-set luck. Bootstrap seeds are explicit, so a published interval is reproducible.

## Honest scope

What this is: the estimation layer. It takes per-problem attempt counts that some harness already produced and turns them into defensible numbers.

What it is not: it does not run agents, call models, or judge outputs. It assumes trials of a problem are independent and identically distributed; if your harness has correlated failures (shared state, cached answers, rate-limit storms), the intervals will be narrower than the truth, and the library will not warn you. The core depends only on NumPy and SciPy, deliberately.

Week 2 limits, stated plainly: the paired bootstrap resamples problems, so it measures problem-set noise, not run-to-run noise within a problem; a comparison over few problems will (correctly) come back wide. The variance decomposition is the standard random-effects split of the rates `c/n`; with one trial per problem it is uninformative by construction, and the summary says so instead of printing shares. Cost-adjusted success is only as honest as the cost columns a harness records, and the library computes it only from complete cost data, never from partial columns.

## Roadmap

- **Week 1:** core estimators, Wilson and bootstrap intervals, CLI, known-value tests.
- **Week 2 (this build):** the comparison layer: paired comparisons across systems, variance decomposition (difficulty vs sampling noise), cost-adjusted success, and a documented runs-file format spec for other harnesses.
- **Week 3 (study landed early, 2026-12-24):** the first reproduction study, above: τ-bench's published trajectories re-analysed, with a reproducible script instead of a notebook. Remaining Week 3 item: a second study on a leaderboard whose per-trial data is not public, documenting exactly where the recompute stops.
- **Week 4:** PyPI v0.1.0, docs page, tagged release, and the study's headline finding leading this README.

## Licence

MIT. See [LICENSE](LICENSE).
