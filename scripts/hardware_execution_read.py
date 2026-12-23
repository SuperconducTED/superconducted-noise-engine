"""After day 15: on how many days IBM's read at ``t_execute`` differs from the control (Issue #125).

    python -m scripts.hardware_execution_read --jobs-dir <jobs> --repo <clone> --out <file.json>

Amendment 40's description, by amendment 43's part 1 (pre-registration, section 3.17). It changes no
score and no decision. A scored day is *compared* when the control and IBM's historical read
(``properties-at-execution.json``) each hold a finite value of all five quantities for every qubit
with Arm A rows that day. Values are compared exactly. Every other scored day is listed once with
each reason that applies. With no comparable day the figure is null, not 0.

The control is read from the archive commit and file that the day's ``operations.json`` records, so
``--repo`` must hold those ``calibration-data`` commits. Reads only, apart from ``--out``, which it
does not overwrite. A run that is not closed is refused: its scores are still sealed.
"""

from __future__ import annotations

import argparse
import csv
import re
import subprocess
import sys
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np

from scripts.hardware_reading_vs_level import _git_json, write_json_lf
from scripts.hardware_submit import BACKEND, CLOSED_NAME, EXIT_REFUSED, RefusedError, _read_json
from scripts.hardware_test_predictors import (
    QUANTITIES,
    FileRecord,
    LiveDocumentError,
    _live_record,
    _record,
)

IBM, CONTROL = "IBM's read", "control"
Side = tuple[FileRecord | None, list[dict[str, str]]]


class BrokenDayError(RuntimeError):
    """A scored day's folder lacks something every scored day has. It is a fault, not a reason."""


def _reason(read: str, reason: str, detail: str = "") -> dict[str, str]:
    return {"read": read, "reason": reason, "detail": detail}


def _arm_a_qubits(jobs_dir: Path, day: str) -> list[int]:
    """The qubits with Arm A rows, from the unsealed copy of the day's table."""
    path = jobs_dir / "sealed" / day / "arm-a.tsv"
    with path.open(encoding="utf-8", newline="") as stream:
        qubits = sorted({int(row["qubit"]) for row in csv.DictReader(stream, delimiter="\t")})
    if not qubits:
        raise ValueError(f"{path} has no row")
    return qubits


def _control(repo: Path, operations: dict[str, Any]) -> Side:
    sha, named = operations["archive_sha"], operations["control_file"]
    if named is None:
        return None, [_reason(CONTROL, "no control file")]
    record = _record(named["path"], _git_json(repo, sha, named["path"]))
    if record.time.isoformat() != named["time"]:
        raise ValueError(f"{named['path']} is of {record.time.isoformat()}, not {named['time']}")
    return record, []


def _ibm_read(folder: Path) -> Side:
    path = folder / "properties-at-execution.json"
    if not path.exists():
        return None, [_reason(IBM, "no file")]
    document = _read_json(path)
    if document == {"none_returned": True}:
        return None, [_reason(IBM, "nothing returned")]
    if set(document) == {"error"}:
        return None, [_reason(IBM, "an error", str(document["error"]))]
    try:
        # The time given here is not used: only the values are compared.
        return _live_record(document, datetime.now(UTC), BACKEND), []
    except LiveDocumentError as exc:
        # Unparsed or of another device, it holds no value of the five quantities.
        return None, [_reason(IBM, "missing values", f"LiveDocumentError: {exc}")]


def _cell(record: FileRecord, qubit: int, column: int) -> float:
    return float(record.values[qubit, column]) if qubit < len(record.values) else float("nan")


def _missing(name: str, record: FileRecord | None, qubits: Sequence[int]) -> list[dict[str, str]]:
    if record is None:
        return []
    cells = [
        f"qubit {q} {quantity}"
        for q in qubits
        for j, quantity in enumerate(QUANTITIES)
        if not np.isfinite(_cell(record, q, j))
    ]
    return [_reason(name, "missing values", ", ".join(cells))] if cells else []


def _day(jobs_dir: Path, repo: Path, day: str) -> dict[str, Any]:
    folder = jobs_dir / day
    operations = _read_json(folder / "operations.json")
    qubits = _arm_a_qubits(jobs_dir, day)
    control, control_reasons = _control(repo, operations)
    read, read_reasons = _ibm_read(folder)
    reasons = [
        *read_reasons,
        *_missing(IBM, read, qubits),
        *control_reasons,
        *_missing(CONTROL, control, qubits),
    ]
    differences = []
    if not reasons:
        assert control is not None and read is not None
        for q in qubits:
            for j, quantity in enumerate(QUANTITIES):
                held, returned = _cell(control, q, j), _cell(read, q, j)
                if held != returned:
                    differences.append(
                        {"qubit": q, "quantity": quantity, "control": held, "ibm_read": returned}
                    )
    return {
        "date": day,
        "compared": not reasons,
        "reasons": reasons,
        "differences": differences,
        "arm_a_qubits": qubits,
        "archive_sha": operations["archive_sha"],
        "control_file": operations["control_file"],
    }


def count(jobs_dir: Path, repo: Path) -> dict[str, Any]:
    """The count over a closed run's scored days, with one entry per scored day.

    Raises ``RefusedError`` while the run is open, and ``BrokenDayError``, naming the day, when a
    scored day's folder or its recorded control file cannot be read.
    """
    if not (jobs_dir / CLOSED_NAME).exists():
        raise RefusedError(f"{jobs_dir} is not closed: the scores are sealed until day 15")
    days = []
    for folder in sorted(jobs_dir.iterdir()):
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", folder.name):
            continue
        if not (folder / "operations.json").exists():
            continue
        try:
            days.append(_day(jobs_dir, repo, folder.name))
        except (OSError, ValueError, KeyError, TypeError, subprocess.CalledProcessError) as exc:
            raise BrokenDayError(f"{folder.name}: {type(exc).__name__}: {exc}") from exc
    compared = [day for day in days if day["compared"]]
    differing = sum(bool(day["differences"]) for day in compared) if compared else None
    statement = (
        f"IBM's read differs from the control on {differing} of {len(compared)} compared days"
        if compared
        else "no comparable day"
    )
    return {
        "statement": f"{statement}; {len(days)} scored",
        "scored_days": len(days),
        "compared_days": len(compared),
        "days_that_differ": differing,
        "days": days,
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--jobs-dir", type=Path, required=True)
    parser.add_argument("--repo", type=Path, default=Path("."))
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.out.exists():
            raise RefusedError(f"{args.out} exists; nothing is overwritten")
        outcome = count(args.jobs_dir, args.repo)
    except (RefusedError, BrokenDayError) as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return EXIT_REFUSED
    write_json_lf(args.out, outcome)
    print(outcome["statement"])
    for day in outcome["days"]:
        for item in day["reasons"]:
            print(f"  {day['date']} not compared: {item['read']}: {item['reason']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
