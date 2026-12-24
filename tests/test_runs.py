"""Runs-file loading and validation against docs/runs-format.md."""

import json

import pytest

from passk.runs import RunRecord, RunsFormatError, load_counts, load_runs


def _write(tmp_path, name, text):
    p = tmp_path / name
    p.write_text(text, encoding="utf-8")
    return str(p)


def test_csv_full_form(tmp_path):
    path = _write(
        tmp_path,
        "runs.csv",
        "problem_id,n,c,cost_usd,tokens\np1,10,7,0.42,18340\np2,10,3,, \n",
    )
    records = load_runs(path)
    assert records[0] == RunRecord("p1", 10, 7, 0.42, 18340)
    assert records[1].problem_id == "p2"
    assert records[1].cost_usd is None
    assert records[1].tokens is None


def test_csv_week1_form_gets_positional_ids(tmp_path):
    path = _write(tmp_path, "runs.csv", "n,c\n10,5\n4,1\n")
    records = load_runs(path)
    assert [r.problem_id for r in records] == ["problem-1", "problem-2"]
    assert load_counts(path) == [(10, 5), (4, 1)]


def test_json_week1_form(tmp_path):
    path = _write(tmp_path, "runs.json", json.dumps([{"n": 4, "c": 1}]))
    assert load_runs(path) == [RunRecord("problem-1", 4, 1)]


def test_json_wrapped_problems(tmp_path):
    path = _write(
        tmp_path,
        "runs.json",
        json.dumps({"problems": [{"problem_id": "x", "n": 2, "c": 2}]}),
    )
    assert load_runs(path)[0].problem_id == "x"


def test_missing_column_names_the_column(tmp_path):
    path = _write(tmp_path, "runs.csv", "n\n10\n")
    with pytest.raises(RunsFormatError, match="missing required column 'c'"):
        load_runs(path)


def test_missing_field_in_json(tmp_path):
    path = _write(tmp_path, "runs.json", json.dumps([{"n": 3}]))
    with pytest.raises(RunsFormatError, match="missing required field 'c'"):
        load_runs(path)


def test_c_greater_than_n_rejected(tmp_path):
    path = _write(tmp_path, "runs.csv", "n,c\n5,6\n")
    with pytest.raises(RunsFormatError, match="0 <= c <= n"):
        load_runs(path)


def test_zero_attempts_rejected(tmp_path):
    path = _write(tmp_path, "runs.csv", "n,c\n0,0\n")
    with pytest.raises(RunsFormatError, match="n must be at least 1"):
        load_runs(path)


def test_non_integer_rejected(tmp_path):
    path = _write(tmp_path, "runs.csv", "n,c\nten,5\n")
    with pytest.raises(RunsFormatError, match="'n' must be an integer|n must be an integer"):
        load_runs(path)


def test_duplicate_problem_id_rejected(tmp_path):
    path = _write(tmp_path, "runs.csv", "problem_id,n,c\np1,5,2\np1,5,3\n")
    with pytest.raises(RunsFormatError, match="duplicate problem_id 'p1'"):
        load_runs(path)


def test_negative_cost_rejected(tmp_path):
    path = _write(tmp_path, "runs.csv", "n,c,cost_usd\n5,2,-1.5\n")
    with pytest.raises(RunsFormatError, match="cost_usd must be >= 0"):
        load_runs(path)


def test_empty_file_rejected(tmp_path):
    path = _write(tmp_path, "runs.csv", "n,c\n")
    with pytest.raises(RunsFormatError, match="no problem records"):
        load_runs(path)


def test_malformed_json_rejected(tmp_path):
    path = _write(tmp_path, "runs.json", "{not json")
    with pytest.raises(RunsFormatError, match="invalid JSON"):
        load_runs(path)
