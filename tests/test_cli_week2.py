"""CLI tests for the Week 2 subcommands and error surface."""

from passk.cli import main

A = "problem_id,n,c,cost_usd,tokens\np1,10,7,0.42,18340\np2,10,3,0.39,17102\np3,10,9,0.45,19020\np4,10,5,0.40,17650\n"
B = "problem_id,n,c,cost_usd,tokens\np1,10,8,0.51,21480\np2,10,5,0.49,20530\np3,10,9,0.53,22110\np4,10,7,0.50,20940\n"


def _write(tmp_path, name, text):
    p = tmp_path / name
    p.write_text(text, encoding="utf-8")
    return str(p)


def test_compare_subcommand(tmp_path, capsys):
    a = _write(tmp_path, "a.csv", A)
    b = _write(tmp_path, "b.csv", B)
    assert main(["compare", a, b, "--k", "2", "--n-boot", "200"]) == 0
    out = capsys.readouterr().out
    assert "pass@k" in out and "pass^k" in out
    assert "B - A" in out


def test_compare_mismatched_sets_exit_2(tmp_path, capsys):
    a = _write(tmp_path, "a.csv", A)
    b = _write(tmp_path, "b.csv", B.replace("p4", "p9"))
    assert main(["compare", a, b, "--n-boot", "200"]) == 2
    assert "identical problem sets" in capsys.readouterr().err


def test_decompose_subcommand(tmp_path, capsys):
    a = _write(tmp_path, "a.csv", A)
    assert main(["decompose", a]) == 0
    out = capsys.readouterr().out
    assert "across-problem" in out
    assert "sampling noise" in out


def test_estimate_reports_cost_when_present(tmp_path, capsys):
    a = _write(tmp_path, "a.csv", A)
    assert main([a, "--k", "1", "--n-boot", "200"]) == 0
    out = capsys.readouterr().out
    assert "observed successes per dollar" in out


def test_estimate_reports_cost_unavailable(tmp_path, capsys):
    p = _write(tmp_path, "plain.csv", "n,c\n10,5\n10,6\n")
    assert main([p, "--k", "1", "--n-boot", "200"]) == 0
    out = capsys.readouterr().out
    assert "Cost-adjusted success unavailable" in out


def test_invalid_runs_file_exit_2(tmp_path, capsys):
    p = _write(tmp_path, "bad.csv", "n,c\n5,9\n")
    assert main([p]) == 2
    assert "0 <= c <= n" in capsys.readouterr().err
