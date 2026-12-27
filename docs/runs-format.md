# Runs file format specification

Version 1.0 (Week 2). A runs file is the contract between an eval harness
and this library. The harness runs each problem repeatedly and records
the counts; the library validates the file against this spec and refuses
anything that does not conform, with an error naming the row and the rule.

> Harnesses that log one row per individual trial instead of counts,
> with several systems in one file, should use the per-trial format in
> [trials-format.md](trials-format.md), which `passk report` aggregates
> into this format's counts.

## Records

One record per problem, with these fields:

| field | required | type | rule |
| --- | --- | --- | --- |
| `problem_id` | no | string | Unique within the file. If absent, ids are assigned positionally as `problem-1`, `problem-2`, ... in file order. Required in practice for `compare`: two files pair by id, and positional ids only pair correctly if both files list problems in the same order. |
| `n` | yes | integer | Attempts made on this problem. Must be at least 1. |
| `c` | yes | integer | Successes. Must satisfy `0 <= c <= n`. |
| `cost_usd` | no | number | Total dollars spent on this problem's `n` attempts. Must be >= 0. |
| `tokens` | no | integer | Total tokens consumed by this problem's `n` attempts. Must be >= 0. |

Unknown extra fields are ignored, so a harness may carry its own columns.

## Serialisations

### CSV

A header row is required. Columns may appear in any order. The minimal
file is the Week 1 form:

```csv
n,c
10,5
10,6
```

The full form:

```csv
problem_id,n,c,cost_usd,tokens
p1,10,7,0.42,18340
p2,10,3,0.39,17102
```

Blank lines are tolerated. Values may have surrounding whitespace.

### JSON

A list of objects with the field names above. The Week 1 form,
`[{"n": 10, "c": 7}, ...]`, is valid. An object with a `problems` key
holding the list is also accepted, for harnesses that wrap their output
in metadata:

```json
{"problems": [{"problem_id": "p1", "n": 10, "c": 7, "cost_usd": 0.42}]}
```

The loader chooses JSON when the filename ends in `.json`, CSV otherwise.

## Cost semantics

`cost_usd` and `tokens` are per-problem totals over all `n` attempts, not
per-attempt figures. An empty cell means "not recorded" and is different
from zero. Cost-adjusted success is computed for a cost column only when
that column is recorded for every problem and its total is positive;
partial cost data is reported as unavailable rather than averaged over,
because averaging over the problems that happen to have receipts would
bias the ratio.

## Validation errors

`load_runs` raises `RunsFormatError` (a `ValueError`) on: a missing
required column or field, a non-integer `n`/`c`/`tokens`, a non-numeric
`cost_usd`, `n < 1`, `c` outside `[0, n]`, a negative cost, a duplicate
`problem_id`, an empty file, or malformed JSON. Every message names the
file and the row or entry responsible.

## Pairing rule for comparisons

`paired_comparison` requires both files to cover exactly the same set of
`problem_id` values. Any id present in one file and not the other is an
error naming the ids. Records are matched by id, so row order may differ
between the two files.
