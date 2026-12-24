"""Runs files: loading and validation against the documented format.

The format is specified in ``docs/runs-format.md``. In short, a runs file
holds one record per problem: how many attempts were made (``n``), how
many succeeded (``c``), an optional ``problem_id``, and optional cost
columns (``cost_usd``, ``tokens``). Two serialisations are supported:

- CSV with a header row: ``problem_id,n,c,cost_usd,tokens`` (the
  ``problem_id`` and cost columns are optional).
- JSON: a list of objects with the same keys. The Week 1 form, a list of
  ``{"n": ..., "c": ...}`` objects, is a valid subset.

Every validation failure raises :class:`RunsFormatError` with a message
that names the file, the row, and the rule that was broken. A runs file
that cannot be trusted is worse than no runs file, so nothing is silently
coerced, defaulted, or dropped.
"""

from __future__ import annotations

import csv
import json
from dataclasses import dataclass
from pathlib import Path

__all__ = ["RunRecord", "RunsFormatError", "load_runs", "load_counts"]


class RunsFormatError(ValueError):
    """A runs file does not conform to docs/runs-format.md."""


@dataclass(frozen=True)
class RunRecord:
    """One problem's repeated-run outcome.

    ``cost_usd`` and ``tokens`` are ``None`` when the runs file carries no
    value for that problem. ``None`` means "not recorded", never zero.
    """

    problem_id: str
    n: int
    c: int
    cost_usd: float | None = None
    tokens: int | None = None


def _fail(path: str, where: str, msg: str) -> RunsFormatError:
    return RunsFormatError(f"{path}: {where}: {msg}")


def _as_int(value: object, path: str, where: str, field: str) -> int:
    if isinstance(value, bool):
        raise _fail(path, where, f"{field} must be an integer, got {value!r}")
    if isinstance(value, int):
        return value
    if isinstance(value, float) and value.is_integer():
        return int(value)
    if isinstance(value, str):
        try:
            return int(value.strip())
        except ValueError:
            pass
    raise _fail(path, where, f"{field} must be an integer, got {value!r}")


def _as_float(value: object, path: str, where: str, field: str) -> float:
    if isinstance(value, bool):
        raise _fail(path, where, f"{field} must be a number, got {value!r}")
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        try:
            return float(value.strip())
        except ValueError:
            pass
    raise _fail(path, where, f"{field} must be a number, got {value!r}")


def _build_record(
    raw: dict, path: str, where: str, position: int
) -> RunRecord:
    for field in ("n", "c"):
        if field not in raw or raw[field] is None or raw[field] == "":
            raise _fail(
                path, where, f"missing required field {field!r}"
            )
    n = _as_int(raw["n"], path, where, "n")
    c = _as_int(raw["c"], path, where, "c")
    if n < 1:
        raise _fail(path, where, f"n must be at least 1, got {n}")
    if not 0 <= c <= n:
        raise _fail(
            path, where, f"c must satisfy 0 <= c <= n, got c={c}, n={n}"
        )
    problem_id = raw.get("problem_id")
    if problem_id is None or problem_id == "":
        problem_id = f"problem-{position}"
    else:
        problem_id = str(problem_id)
    cost_usd = None
    if raw.get("cost_usd") not in (None, ""):
        cost_usd = _as_float(raw["cost_usd"], path, where, "cost_usd")
        if cost_usd < 0:
            raise _fail(
                path, where, f"cost_usd must be >= 0, got {cost_usd}"
            )
    tokens = None
    if raw.get("tokens") not in (None, ""):
        tokens = _as_int(raw["tokens"], path, where, "tokens")
        if tokens < 0:
            raise _fail(path, where, f"tokens must be >= 0, got {tokens}")
    return RunRecord(
        problem_id=problem_id, n=n, c=c, cost_usd=cost_usd, tokens=tokens
    )


def _finish(records: list[RunRecord], path: str) -> list[RunRecord]:
    if not records:
        raise _fail(path, "file", "no problem records found")
    seen: set[str] = set()
    for rec in records:
        if rec.problem_id in seen:
            raise _fail(
                path,
                "file",
                f"duplicate problem_id {rec.problem_id!r}: ids must be "
                "unique within a runs file",
            )
        seen.add(rec.problem_id)
    return records


def _load_csv(text: str, path: str) -> list[RunRecord]:
    reader = csv.DictReader(text.splitlines())
    if reader.fieldnames is None:
        raise _fail(path, "header", "CSV runs file has no header row")
    headers = [h.strip() for h in reader.fieldnames if h is not None]
    for field in ("n", "c"):
        if field not in headers:
            raise _fail(
                path,
                "header",
                f"missing required column {field!r} "
                f"(found columns: {', '.join(headers) or 'none'})",
            )
    records = []
    for i, row in enumerate(reader, start=1):
        if row is None or all(
            v is None or str(v).strip() == "" for v in row.values()
        ):
            continue  # tolerate blank lines
        clean = {
            (k.strip() if k else k): (v.strip() if isinstance(v, str) else v)
            for k, v in row.items()
            if k is not None
        }
        records.append(_build_record(clean, path, f"row {i + 1}", i))
    return _finish(records, path)


def _load_json(text: str, path: str) -> list[RunRecord]:
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise _fail(path, "file", f"invalid JSON: {exc}") from exc
    if isinstance(data, dict) and "problems" in data:
        data = data["problems"]
    if not isinstance(data, list):
        raise _fail(
            path,
            "file",
            "JSON runs file must be a list of objects, or an object with "
            "a 'problems' list",
        )
    records = []
    for i, item in enumerate(data, start=1):
        if not isinstance(item, dict):
            raise _fail(
                path, f"entry {i}", f"each entry must be an object, got {item!r}"
            )
        records.append(_build_record(item, path, f"entry {i}", i))
    return _finish(records, path)


def load_runs(path: str) -> list[RunRecord]:
    """Load and validate a runs file, returning one record per problem.

    Format is chosen by extension: ``.json`` is parsed as JSON, anything
    else as CSV. Raises :class:`RunsFormatError` on any violation of
    ``docs/runs-format.md``.
    """
    text = Path(path).read_text(encoding="utf-8")
    if path.endswith(".json"):
        return _load_json(text, path)
    return _load_csv(text, path)


def load_counts(path: str) -> list[tuple[int, int]]:
    """Backward-compatible Week 1 helper: just the ``(n, c)`` pairs."""
    return [(r.n, r.c) for r in load_runs(path)]
