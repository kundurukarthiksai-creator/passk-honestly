# Per-trial runs file format specification

Version 1.0. A trials file is the per-trial counterpart of the
aggregate runs format in [runs-format.md](runs-format.md). Where a
runs file asks the harness to count attempts and successes itself,
a trials file records what a harness naturally logs: one row per
individual trial, with several systems' trials in a single file.
`passk report` validates the file against this spec, aggregates it
into per-problem counts, and reports pass@k and pass^k with intervals
per system, plus a paired comparison for every pair of systems whose
task sets match.

## Records

One record per trial, with these fields:

| field | required | type | rule |
| --- | --- | --- | --- |
| `system` | yes | string | Name of the system that ran the trial. Non-empty. A file may carry any number of systems. |
| `task` | yes | string | Identifier of the task (problem) attempted. Non-empty. The same spelling must be used for the same task across systems, or the systems will not pair. |
| `trial` | yes | integer | Trial index within its (system, task) pair. Must be at least 1, and unique within the pair: a (system, task, trial) combination recorded twice is refused, because counting one trial twice would silently inflate the attempt count. Gaps in the numbering are accepted; the attempt count is the number of rows recorded. |
| `success` | yes | boolean | Whether the trial succeeded. CSV accepts `true`/`false`, `1`/`0`, `yes`/`no` (any case); JSON accepts booleans and `0`/`1`. Anything else is refused, never guessed. |
| `cost_usd` | no | number | Cost of this single trial in dollars. Must be >= 0. An empty cell or a missing field means "not recorded", which is different from zero. |

Unknown extra fields are ignored, so a harness may carry its own
columns (timestamps, model settings, trace ids) alongside these.

## Serialisations

### CSV

A header row is required. Columns may appear in any order. This is
the shipped example, `examples/trials-example.csv` (two systems, the
same 4 tasks, 5 trials each, a cost on every trial):

```csv
system,task,trial,success,cost_usd
baseline,t1,1,true,0.011
baseline,t1,2,true,0.011
baseline,t1,3,false,0.011
...
candidate,t4,5,false,0.014
```

Blank lines are tolerated. Values may have surrounding whitespace.

### JSON Lines

One JSON object per line; the filename must end in `.jsonl`. Blank
lines are tolerated.

```jsonl
{"system": "baseline", "task": "t1", "trial": 1, "success": true, "cost_usd": 0.011}
{"system": "baseline", "task": "t1", "trial": 2, "success": false, "cost_usd": 0.011}
```

### JSON

A list of objects with the field names above (filename ending in
`.json`). An object with a `trials` key holding the list is also
accepted, for harnesses that wrap their output in metadata:

```json
{"trials": [{"system": "baseline", "task": "t1", "trial": 1, "success": true}]}
```

## Aggregation semantics

Aggregation groups rows by system, then by task:

- a task's `n` is its number of recorded trials and its `c` the
  number of successes, exactly the counts the aggregate runs format
  takes as input, so every estimator, interval, and comparison in the
  library applies unchanged;
- a task's `cost_usd` is the sum of its trials' costs, and is set
  only when *every* trial of that task recorded a cost. If some
  trials of a task have no cost, that task's cost is "not recorded",
  and cost-adjusted success follows the runs format's rule: computed
  only from complete cost data, otherwise reported as unavailable
  with the reason. Costs are never estimated or filled in.

## What `passk report` computes, and when it refuses

For each system, `passk report trials.csv --k 1 2 4` prints the
problem, attempt, and success totals and, per k, pass@k and pass^k
with bootstrap intervals over tasks, plus cost-adjusted success when
the cost data supports it. It then prints a paired comparison for
each pair of systems, per k and per estimator.

Two honest limits, both reported rather than papered over:

- **k larger than the data.** pass@k and pass^k draw k of a task's
  trials without replacement, so every task of every system needs at
  least k recorded trials. If any task falls short, the command
  fails before printing anything, naming the k, the task, and the
  system. There is no partial report.
- **Unpairable systems.** A paired comparison needs both systems to
  cover exactly the same task set. Where a pair's task sets differ,
  the report still prints both systems' own estimates, and prints
  the paired comparison as unavailable, naming the tasks found on
  only one side. The mismatched pair is never silently compared on
  the intersection.

## Validation errors

`load_trials` raises `TrialsFormatError` (a `RunsFormatError`, hence
a `ValueError`) on: a missing required column or field, an empty
`system` or `task`, a non-integer `trial` or a `trial` below 1, a
`success` value outside the accepted tokens, a non-numeric or
negative `cost_usd`, a duplicate (system, task, trial), an empty
file, a malformed JSON line, or a JSON entry that is not an object.
Every message names the file and the row or line responsible.
