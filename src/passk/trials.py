"""Per-trial runs files: loading, validation, and aggregation.

The aggregate runs format (docs/runs-format.md) asks a harness to do
the counting itself: one record per problem, with ``n`` attempts and
``c`` successes. Many harnesses instead log what they naturally
produce, one row per individual trial, with several systems' trials
interleaved in a single file. This module is the contract for that
log, specified in docs/trials-format.md:

- one record per trial, with ``system``, ``task``, ``trial`` and
  ``success`` fields, plus an optional per-trial ``cost_usd``;
- CSV with a header row, or JSON Lines (one object per line), or a
  JSON list of objects.

:func:`load_trials` validates strictly, in the same spirit as
:func:`passk.runs.load_runs`: every failure raises
:class:`TrialsFormatError` naming the file, the row, and the rule
broken, and nothing is silently coerced or dropped.
:func:`aggregate_trials` then reduces the trials to the per-problem
:class:`~passk.runs.RunRecord` counts the rest of the library works
with, refusing a trial recorded twice for the same
(system, task, trial).
"""

from __future__ import annotations

import csv
import json
from dataclasses import dataclass
from pathlib import Path

from .runs import RunRecord, RunsFormatError

__all__ = [
    "TrialRecord",
    "TrialsFormatError",
    "load_trials",
    "aggregate_trials",
]


class TrialsFormatError(RunsFormatError):
    """A trials file does not conform to docs/trials-format.md."""


@dataclass(frozen=True)
class TrialRecord:
    """One individual trial of one task by one system.

    ``cost_usd`` is the cost of this single trial, or ``None`` when the
    harness did not record one. ``None`` means "not recorded", never
    zero.
    """

    system: str
    task: str
    trial: int
    success: bool
    cost_usd: float | None = None


def _fail(path: str, where: str, msg: str) -> TrialsFormatError:
    return TrialsFormatError(f"{path}: {where}: {msg}")


_TRUE_TOKENS = {"true", "1", "yes"}
_FALSE_TOKENS = {"false", "0", "no"}


def _as_name(value: object, path: str, where: str, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise _fail(
            path, where, f"{field} must be a non-empty string, got {value!r}"
        )
    return value.strip()


def _as_trial(value: object, path: str, where: str) -> int:
    if isinstance(value, bool):
        raise _fail(path, where, f"trial must be an integer, got {value!r}")
    if isinstance(value, int):
        trial = value
    elif isinstance(value, float) and value.is_integer():
        trial = int(value)
    elif isinstance(value, str):
        try:
            trial = int(value.strip())
        except ValueError:
            raise _fail(
                path, where, f"trial must be an integer, got {value!r}"
            ) from None
    else:
        raise _fail(path, where, f"trial must be an integer, got {value!r}")
    if trial < 1:
        raise _fail(path, where, f"trial must be at least 1, got {trial}")
    return trial


def _as_success(value: object, path: str, where: str) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, int) and value in (0, 1):
        return bool(value)
    if isinstance(value, str):
        token = value.strip().lower()
        if token in _TRUE_TOKENS:
            return True
        if token in _FALSE_TOKENS:
            return False
    raise _fail(
        path,
        where,
        "success must be a boolean (true/false, or 1/0), "
        f"got {value!r}",
    )


def _as_cost(value: object, path: str, where: str) -> float | None:
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        raise _fail(
            path, where, f"cost_usd must be a number, got {value!r}"
        )
    if isinstance(value, (int, float)):
        cost = float(value)
    elif isinstance(value, str):
        try:
            cost = float(value.strip())
        except ValueError:
            raise _fail(
                path, where, f"cost_usd must be a number, got {value!r}"
            ) from None
    else:
        raise _fail(
            path, where, f"cost_usd must be a number, got {value!r}"
        )
    if cost < 0:
        raise _fail(path, where, f"cost_usd must be >= 0, got {cost}")
    return cost


def _build_trial(raw: dict, path: str, where: str) -> TrialRecord:
    for field in ("system", "task", "trial", "success"):
        if field not in raw or raw[field] is None or raw[field] == "":
            raise _fail(path, where, f"missing required field {field!r}")
    return TrialRecord(
        system=_as_name(raw["system"], path, where, "system"),
        task=_as_name(raw["task"], path, where, "task"),
        trial=_as_trial(raw["trial"], path, where),
        success=_as_success(raw["success"], path, where),
        cost_usd=_as_cost(raw.get("cost_usd"), path, where),
    )


def _finish(records: list[TrialRecord], path: str) -> list[TrialRecord]:
    if not records:
        raise _fail(path, "file", "no trial records found")
    return records


def _load_csv(text: str, path: str) -> list[TrialRecord]:
    reader = csv.DictReader(text.splitlines())
    if reader.fieldnames is None:
        raise _fail(path, "header", "CSV trials file has no header row")
    headers = [h.strip() for h in reader.fieldnames if h is not None]
    for field in ("system", "task", "trial", "success"):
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
        records.append(_build_trial(clean, path, f"row {i + 1}"))
    return _finish(records, path)


def _load_json_lines(text: str, path: str) -> list[TrialRecord]:
    records = []
    for lineno, line in enumerate(text.splitlines(), start=1):
        if not line.strip():
            continue  # tolerate blank lines
        try:
            item = json.loads(line)
        except json.JSONDecodeError as exc:
            raise _fail(
                path, f"line {lineno}", f"invalid JSON: {exc}"
            ) from exc
        if not isinstance(item, dict):
            raise _fail(
                path,
                f"line {lineno}",
                f"each line must be a JSON object, got {item!r}",
            )
        records.append(_build_trial(item, path, f"line {lineno}"))
    return _finish(records, path)


def _load_json(text: str, path: str) -> list[TrialRecord]:
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise _fail(path, "file", f"invalid JSON: {exc}") from exc
    if isinstance(data, dict) and "trials" in data:
        data = data["trials"]
    if not isinstance(data, list):
        raise _fail(
            path,
            "file",
            "JSON trials file must be a list of objects, or an object "
            "with a 'trials' list",
        )
    records = []
    for i, item in enumerate(data, start=1):
        if not isinstance(item, dict):
            raise _fail(
                path,
                f"entry {i}",
                f"each entry must be an object, got {item!r}",
            )
        records.append(_build_trial(item, path, f"entry {i}"))
    return _finish(records, path)


def load_trials(path: str) -> list[TrialRecord]:
    """Load and validate a per-trial runs file.

    Serialisation is chosen by extension: ``.jsonl`` is parsed as JSON
    Lines, ``.json`` as a JSON list, anything else as CSV. Raises
    :class:`TrialsFormatError` on any violation of
    docs/trials-format.md.
    """
    text = Path(path).read_text(encoding="utf-8")
    if path.endswith(".jsonl"):
        return _load_json_lines(text, path)
    if path.endswith(".json"):
        return _load_json(text, path)
    return _load_csv(text, path)


def aggregate_trials(
    records: list[TrialRecord], source: str = "trials"
) -> dict[str, list[RunRecord]]:
    """Reduce per-trial records to per-problem counts, per system.

    Returns an insertion-ordered mapping of system name to that
    system's :class:`RunRecord` list (tasks in first-appearance
    order), ready for the estimators, intervals, and comparison layer.

    A (system, task, trial) combination recorded twice is refused: the
    same trial counted twice would silently inflate ``n``. A task's
    ``cost_usd`` is the sum of its trials' costs, and is ``None``
    unless every trial of that task recorded a cost, so partial cost
    data stays visibly partial instead of becoming a quiet
    underestimate.
    """
    if not records:
        raise TrialsFormatError(f"{source}: file: no trial records found")
    seen: set[tuple[str, str, int]] = set()
    systems: dict[str, dict[str, dict]] = {}
    for rec in records:
        key = (rec.system, rec.task, rec.trial)
        if key in seen:
            raise TrialsFormatError(
                f"{source}: duplicate trial: system {rec.system!r}, "
                f"task {rec.task!r}, trial {rec.trial} is recorded "
                "more than once"
            )
        seen.add(key)
        tasks = systems.setdefault(rec.system, {})
        bucket = tasks.setdefault(
            rec.task, {"n": 0, "c": 0, "cost": 0.0, "cost_complete": True}
        )
        bucket["n"] += 1
        bucket["c"] += 1 if rec.success else 0
        if rec.cost_usd is None:
            bucket["cost_complete"] = False
        else:
            bucket["cost"] += rec.cost_usd
    out: dict[str, list[RunRecord]] = {}
    for system, tasks in systems.items():
        out[system] = [
            RunRecord(
                problem_id=task,
                n=bucket["n"],
                c=bucket["c"],
                cost_usd=bucket["cost"] if bucket["cost_complete"] else None,
            )
            for task, bucket in tasks.items()
        ]
    return out
