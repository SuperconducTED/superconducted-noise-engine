"""Report registered numbers past Rule 4's ninety days, and fail an edit that ignores it (#153).

    python scripts/check_stale_claims.py [--today YYYY-MM-DD] [--base <older copy of the register>]

Rule 4 of ``docs/numerical-claims.md`` gives a row not re-verified within 90 days a ``STALE`` flag.
A row is overdue when its latest ``Last verified`` date is more than 90 days old and its Notes hold
no ``**Rule 7, YYYY-MM-DD`` marker: Rule 7's dated anchors cannot go stale. The flag is written by a
person, as ``**STALE**`` in Notes.

The calendar only warns
-----------------------
Overdue rows without a flag are listed and the exit status stays 0, so a passing date never turns an
unrelated pull request red. Exit 1 is for what only an edit can cause:

- **S1** an active row without six cells. Cells split on every unescaped ``|``, also inside
  backticks, because that is how GitHub renders the table.
- **S2** a ``Last verified`` cell with no valid ISO date.
- **S3** a date more than one day ahead of today (UTC against Istanbul explains one day).
- **S4** a flag on a row that is not overdue.
- **S5** with ``--base``, a row that differs from the base copy, or is not in it, and is overdue
  without a flag. Rule 4 asks whoever touches such a claim to re-verify it.
"""

from __future__ import annotations

import argparse
import datetime as dt
import os
import pathlib
import re
from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import Final

CLAIMS: Final = pathlib.Path("docs/numerical-claims.md")
MAX_AGE_DAYS: Final = 90
CELLS: Final = 6

_ACTIVE: Final = "## Active claims"
_ROW: Final = re.compile(r"^\|\s*(NC-\d+)\s*\|")
_CELL_BREAK: Final = re.compile(r"(?<!\\)\|")
_DATE: Final = re.compile(r"\d{4}-\d{2}-\d{2}")
_MARKER: Final = re.compile(r"\*\*Rule 7, \d{4}-\d{2}-\d{2}")
_FLAG: Final = re.compile(r"\*\*STALE\*\*")


@dataclass(frozen=True, slots=True)
class Row:
    """An overdue or exempt row, for the report."""

    identifier: str
    line: int
    verified: dt.date
    age: int


@dataclass(frozen=True, slots=True)
class Fault:
    """Something an edit did that the register's rules do not allow."""

    code: str
    identifier: str
    line: int
    message: str


@dataclass(slots=True)
class Report:
    """What one reading of the register found. ``exempt`` holds only rows past the ninety days."""

    rows: int = 0
    unflagged: list[Row] = field(default_factory=list)
    flagged: list[Row] = field(default_factory=list)
    exempt: list[Row] = field(default_factory=list)
    faults: list[Fault] = field(default_factory=list)


def _active_rows(text: str) -> Iterator[tuple[int, str, str]]:
    """Yield (line number, identifier, line) for each row of the active table."""
    inside = False
    for number, line in enumerate(text.splitlines(), start=1):
        if line.startswith("## "):
            inside = line.strip() == _ACTIVE
        elif inside and (match := _ROW.match(line)) is not None:
            yield number, match.group(1), line.strip()


def _latest_date(cell: str) -> dt.date | None:
    dates = []
    for found in _DATE.findall(cell):
        try:
            dates.append(dt.date.fromisoformat(found))
        except ValueError:
            continue
    return max(dates, default=None)


def check(text: str, today: dt.date, base: str | None = None) -> Report:
    """Read the register ``text`` as of ``today``; ``base`` is an older copy to find edited rows by.

    Raises ``ValueError`` when the active table has no row, so a renamed heading cannot pass.
    """
    report = Report()
    before = None if base is None else {name: line for _, name, line in _active_rows(base)}
    for number, name, line in _active_rows(text):
        report.rows += 1
        cells = [cell.strip() for cell in _CELL_BREAK.split(line)[1:-1]]
        if len(cells) != CELLS:
            message = f"{len(cells)} cells, not {CELLS}; write a pipe inside a cell as \\|"
            report.faults.append(Fault("S1", name, number, message))
            continue
        verified, notes = _latest_date(cells[4]), cells[5]
        if verified is None:
            message = f"no valid date in Last verified: {cells[4]!r}"
            report.faults.append(Fault("S2", name, number, message))
            continue
        row = Row(name, number, verified, (today - verified).days)
        if row.age < -1:
            report.faults.append(Fault("S3", name, number, f"{verified} is after {today}"))
        old, exempt = row.age > MAX_AGE_DAYS, _MARKER.search(notes) is not None
        flag = _FLAG.search(notes) is not None
        if old and exempt:
            report.exempt.append(row)
        if flag and (exempt or not old):
            why = "is a Rule 7 anchor" if exempt else f"was verified {row.age} days ago"
            report.faults.append(Fault("S4", name, number, f"flagged STALE, but it {why}"))
        elif old and not exempt and flag:
            report.flagged.append(row)
        elif old and not exempt:
            report.unflagged.append(row)
            if before is not None and before.get(name) != line:
                message = (
                    f"edited here, but last verified {verified}, {row.age} days ago: re-verify it "
                    f"and update the date, or write **STALE** in Notes (Rule 4)"
                )
                report.faults.append(Fault("S5", name, number, message))
    if report.rows == 0:
        raise ValueError(f"no active row under {_ACTIVE!r}")
    return report


def main(argv: list[str] | None = None) -> int:
    """Print the report. Exit 1 on a fault; overdue rows alone exit 0."""
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    root = pathlib.Path(__file__).resolve().parents[1]
    parser.add_argument("--claims", type=pathlib.Path, default=root / CLAIMS)
    parser.add_argument("--base", type=pathlib.Path, help="an older copy of the register")
    parser.add_argument(
        "--today", type=dt.date.fromisoformat, default=dt.datetime.now(dt.UTC).date()
    )
    args = parser.parse_args(argv)
    base = None if args.base is None else args.base.read_text(encoding="utf-8")
    report = check(args.claims.read_text(encoding="utf-8"), args.today, base)

    for fault in report.faults:
        where = f"{CLAIMS.as_posix()}:{fault.line}"
        print(f"{where}: [{fault.code}] {fault.identifier}: {fault.message}")
    for row in report.unflagged:
        where = f"{CLAIMS.as_posix()}:{row.line}"
        print(f"{where}: {row.identifier} last verified {row.verified}, {row.age} days ago")
    if report.unflagged and os.environ.get("GITHUB_ACTIONS") == "true":
        names = ", ".join(row.identifier for row in report.unflagged)
        print(
            f"::warning file={CLAIMS.as_posix()},title=Rule 4::{len(report.unflagged)} registered "
            f"numbers are past {MAX_AGE_DAYS} days with no STALE flag: {names}"
        )
    print(
        f"{report.rows} active rows on {args.today}: {len(report.unflagged)} overdue, "
        f"{len(report.flagged)} flagged STALE, {len(report.exempt)} old but exempt (Rule 7), "
        f"{len(report.faults)} faults"
    )
    return 1 if report.faults else 0


if __name__ == "__main__":
    raise SystemExit(main())
