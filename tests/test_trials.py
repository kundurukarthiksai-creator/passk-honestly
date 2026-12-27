"""Tests for the per-trial front end: loader, aggregation, report CLI.

The final test is the end-to-end one: it derives a trials file from
the first study's shipped per-problem counts (studies/data/), runs
`passk report` on it, and pins the study's headline paired comparison
(τ-bench retail, claude-3.5-sonnet minus gpt-4o) to the exact lines
studies/reproduce.py prints for the same data. If the trials pipeline
ever drifts from the aggregate pipeline, that test fails.
"""

from __future__ import annotations

import csv
import json
import os

import pytest

from passk import TrialsFormatError, aggregate_trials, load_trials
from passk.cli import main

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_STUDY_DATA = os.path.join(_REPO_ROOT, "studies", "data")
_EXAMPLE = os.path.join(_REPO_ROOT, "examples", "trials-example.csv")


def _write(tmp_path, name, text):
    p = tmp_path / name
    p.write_text(text, encoding="utf-8")
    return str(p)


CSV = (
    "system,task,trial,success,cost_usd\n"
    "a,t1,1,true,0.01\n"
    "a,t1,2,false,0.01\n"
    "a,t2,1,1,0.02\n"
    "b,t1,1,yes,0.03\n"
    "b,t1,2,no,0.03\n"
    "b,t2,1,TRUE,0.03\n"
)


def test_load_trials_csv(tmp_path):
    records = load_trials(_write(tmp_path, "t.csv", CSV))
    assert len(records) == 6
    assert records[0].system == "a"
    assert records[0].success is True
    assert records[2].success is True  # "1" token
    assert records[3].success is True  # "yes" token
    assert records[4].success is False  # "no" token
    assert records[5].success is True  # "TRUE" token
    assert records[0].cost_usd == pytest.approx(0.01)


def test_load_trials_jsonl(tmp_path):
    text = (
        '{"system": "a", "task": "t1", "trial": 1, "success": true}\n'
        "\n"
        '{"system": "a", "task": "t1", "trial": 2, "success": 0, '
        '"cost_usd": 0.5}\n'
    )
    records = load_trials(_write(tmp_path, "t.jsonl", text))
    assert [r.success for r in records] == [True, False]
    assert records[0].cost_usd is None
    assert records[1].cost_usd == pytest.approx(0.5)


def test_load_trials_json_list_and_wrapper(tmp_path):
    rows = [{"system": "a", "task": "t1", "trial": 1, "success": False}]
    plain = _write(tmp_path, "t.json", json.dumps(rows))
    wrapped = _write(tmp_path, "w.json", json.dumps({"trials": rows}))
    assert load_trials(plain)[0].success is False
    assert load_trials(wrapped)[0].task == "t1"


@pytest.mark.parametrize(
    "text,needle",
    [
        ("task,trial,success\nt1,1,true\n", "missing required column 'system'"),
        ("system,task,trial,success\n,1,1,true\n", "'system'"),
        ("system,task,trial,success\na,t1,0,true\n", "trial must be at least 1"),
        ("system,task,trial,success\na,t1,x,true\n", "trial must be an integer"),
        ("system,task,trial,success\na,t1,1,maybe\n", "success must be a boolean"),
        (
            "system,task,trial,success,cost_usd\na,t1,1,true,-0.5\n",
            "cost_usd must be >= 0",
        ),
        ("system,task,trial,success\n", "no trial records found"),
    ],
)
def test_load_trials_csv_errors(tmp_path, text, needle):
    with pytest.raises(TrialsFormatError) as excinfo:
        load_trials(_write(tmp_path, "bad.csv", text))
    assert needle in str(excinfo.value)


def test_load_trials_jsonl_bad_line_names_the_line(tmp_path):
    p = _write(
        tmp_path,
        "bad.jsonl",
        '{"system": "a", "task": "t1", "trial": 1, "success": true}\n'
        "not json\n",
    )
    with pytest.raises(TrialsFormatError) as excinfo:
        load_trials(p)
    assert "line 2" in str(excinfo.value)
    assert "invalid JSON" in str(excinfo.value)


def test_aggregate_counts_and_costs(tmp_path):
    systems = aggregate_trials(load_trials(_write(tmp_path, "t.csv", CSV)))
    assert list(systems) == ["a", "b"]  # first-appearance order
    a = {r.problem_id: r for r in systems["a"]}
    assert (a["t1"].n, a["t1"].c) == (2, 1)
    assert (a["t2"].n, a["t2"].c) == (1, 1)
    assert a["t1"].cost_usd == pytest.approx(0.02)  # summed over trials
    b = {r.problem_id: r for r in systems["b"]}
    assert (b["t1"].n, b["t1"].c) == (2, 1)


def test_aggregate_partial_cost_stays_unrecorded(tmp_path):
    text = (
        "system,task,trial,success,cost_usd\n"
        "a,t1,1,true,0.01\n"
        "a,t1,2,false,\n"
    )
    records = load_trials(_write(tmp_path, "partial.csv", text))
    (rec,) = aggregate_trials(records)["a"]
    assert rec.cost_usd is None  # one trial has no receipt: no quiet sum


def test_aggregate_duplicate_trial_refused(tmp_path):
    p = _write(
        tmp_path,
        "dup.csv",
        "system,task,trial,success\na,t1,1,true\na,t1,1,false\n",
    )
    with pytest.raises(TrialsFormatError) as excinfo:
        aggregate_trials(load_trials(p), source=p)
    assert "duplicate trial" in str(excinfo.value)


def test_report_on_shipped_example(capsys):
    assert main(["report", _EXAMPLE, "--k", "1", "2", "--n-boot", "200"]) == 0
    out = capsys.readouterr().out
    assert "system: baseline" in out
    assert "system: candidate" in out
    assert "pass@k" in out and "pass^k" in out
    assert "paired comparison: candidate (B) minus baseline (A)" in out
    assert "observed successes per dollar" in out


def test_report_mismatched_task_sets_still_reports_systems(tmp_path, capsys):
    p = _write(
        tmp_path,
        "m.csv",
        "system,task,trial,success\n"
        "a,t1,1,true\n"
        "b,t2,1,true\n",
    )
    assert main(["report", p, "--n-boot", "200"]) == 0
    out = capsys.readouterr().out
    assert "system: a" in out and "system: b" in out
    assert "unavailable, the two systems cover different task sets" in out
    assert "only in a: ['t1']" in out


def test_report_k_too_large_fails_before_printing(tmp_path, capsys):
    p = _write(
        tmp_path,
        "small.csv",
        "system,task,trial,success\na,t1,1,true\na,t1,2,false\n",
    )
    assert main(["report", p, "--k", "3", "--n-boot", "200"]) == 2
    captured = capsys.readouterr()
    assert captured.out == ""  # no half-printed report
    assert "k=3 exceeds the 2 trial(s)" in captured.err
    assert "'t1'" in captured.err and "'a'" in captured.err


def test_report_invalid_file_exit_2(tmp_path, capsys):
    p = _write(
        tmp_path, "bad.csv", "system,task,trial,success\na,t1,1,maybe\n"
    )
    assert main(["report", p]) == 2
    assert "success must be a boolean" in capsys.readouterr().err


def _study_trials_csv(tmp_path):
    """Expand the first study's retail counts into per-trial rows.

    Trial order within a task cannot change any count, so the first c
    of each task's n trials are marked successful. Systems are written
    gpt-4o first, then claude-3.5-sonnet, matching the study's
    A = gpt-4o, B = claude-3.5-sonnet assignment.
    """
    out = tmp_path / "retail-trials.csv"
    with open(out, "w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["system", "task", "trial", "success"])
        for system, filename in (
            ("gpt-4o", "gpt-4o-retail.csv"),
            ("claude-3.5-sonnet", "claude-3.5-sonnet-retail.csv"),
        ):
            with open(os.path.join(_STUDY_DATA, filename), newline="") as src:
                for row in csv.DictReader(src):
                    n, c = int(row["n"]), int(row["c"])
                    for trial in range(1, n + 1):
                        writer.writerow(
                            [system, row["problem_id"], trial,
                             str(trial <= c).lower()]
                        )
    return str(out)


def test_report_reproduces_first_study_headline(tmp_path, capsys):
    trials = _study_trials_csv(tmp_path)
    assert main(["report", trials, "--k", "1", "4"]) == 0
    out = capsys.readouterr().out
    # Per-system headline: Sonnet's retail pass^1, as in the study.
    assert "system: claude-3.5-sonnet  problems: 115" in out
    assert "pass^k = 0.692" in out
    assert "pass^k = 0.604" in out
    # The study's headline comparison, verbatim from studies/reproduce.py
    # (seed 0, 2000 bootstrap resamples, as in the study): Sonnet's lead
    # is distinguishable at pass^1 and not at pass^4.
    assert (
        "pass^k (k=1) over 115 shared problems: A = 0.604, B = 0.692, "
        "B - A = +0.088 [+0.026, +0.149] (95% paired bootstrap): "
        "the interval excludes zero"
    ) in out
    assert (
        "pass^k (k=4) over 115 shared problems: A = 0.383, B = 0.462, "
        "B - A = +0.080 [-0.010, +0.172] (95% paired bootstrap): "
        "the interval includes zero"
    ) in out
