"""CLI smoke tests on both documented input formats."""

import json

from passk.cli import load_counts, main


def test_load_counts_csv(tmp_path):
    p = tmp_path / "runs.csv"
    p.write_text("n,c\n10,5\n10,10\n", encoding="utf-8")
    assert load_counts(str(p)) == [(10, 5), (10, 10)]


def test_load_counts_json(tmp_path):
    p = tmp_path / "runs.json"
    p.write_text(json.dumps([{"n": 4, "c": 1}]), encoding="utf-8")
    assert load_counts(str(p)) == [(4, 1)]


def test_main_prints_both_metrics(tmp_path, capsys):
    p = tmp_path / "runs.csv"
    p.write_text("n,c\n10,5\n10,6\n10,4\n", encoding="utf-8")
    assert main([str(p), "--k", "1", "2", "--n-boot", "200"]) == 0
    out = capsys.readouterr().out
    assert "pass@k" in out
    assert "pass^k" in out
    assert "k=2" in out
