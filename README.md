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

## What the estimators are

Both estimators are unbiased and computed from counts alone, using exact combinatorics (draws without replacement):

- pass@k = 1 − C(n−c, k) / C(n, k)
- pass^k = C(c, k) / C(n, k)

Intervals come in two kinds: a Wilson score interval for a single proportion, which stays honest at the edges (0 successes does not prove a rate of 0), and a percentile bootstrap over problems for the mean estimators, which captures how much of a leaderboard gap is just problem-set luck. Bootstrap seeds are explicit, so a published interval is reproducible.

## Honest scope

What this is: the estimation layer. It takes per-problem attempt counts that some harness already produced and turns them into defensible numbers.

What it is not: it does not run agents, call models, or judge outputs. It assumes trials of a problem are independent and identically distributed; if your harness has correlated failures (shared state, cached answers, rate-limit storms), the intervals will be narrower than the truth, and the library will not warn you. The core depends only on NumPy and SciPy, deliberately.

## Roadmap

- **Week 1 (this build):** core estimators, Wilson and bootstrap intervals, CLI, known-value tests.
- **Week 2:** the comparison layer: paired comparisons across systems, variance decomposition (task difficulty vs run noise vs system), cost-adjusted success, and a documented runs-file format spec for other harnesses.
- **Week 3:** the reproduction study: re-analyse public multi-run leaderboard data and quantify how many adjacent ranking positions are actually distinguishable, written up as a dated report with reproducible notebooks.
- **Week 4:** PyPI v0.1.0, docs page, tagged release, and the study's headline finding leading this README.

## Licence

MIT. See [LICENSE](LICENSE).
