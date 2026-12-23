"""Tests for the Rule 4 check (Issue #153). Every date is passed in, so none depends on the calendar."""

from __future__ import annotations

import datetime as dt
import pathlib

import pytest
from scripts.check_stale_claims import Report, check, main

TODAY = dt.date(2026, 12, 23)
MARKER = "**Rule 7, 2026-11-14 (#92):** a dated anchor."
FLAG = "**STALE** · owed a desktop run."


def _day(age: int) -> str:
    return (TODAY - dt.timedelta(days=age)).isoformat()


def _row(identifier: str = "NC-001", verified: str = "2026-12-01", notes: str = "") -> str:
    return f"| {identifier} | A claim | 1 | `a.py` | {verified} | {notes} |"


def _register(*rows: str, retired: str = "") -> str:
    return "\n".join(
        [
            "# Numerical Claims Register",
            "",
            "| NC-900 | an example above the table | 1 |",
            "",
            "## Active claims",
            "",
            "| ID | Claim | Value | Source | Last verified | Notes |",
            "|----|-------|-------|--------|---------------|-------|",
            *rows,
            "",
            "## Retired claims",
            "",
            "| ID | Claim | Value | Retired | Reason |",
            "|----|-------|-------|---------|--------|",
            retired,
            "",
        ]
    )


def _check(*rows: str, base: str | None = None) -> Report:
    return check(_register(*rows), TODAY, base)


def _codes(report: Report) -> list[tuple[str, str]]:
    return [(fault.code, fault.identifier) for fault in report.faults]


@pytest.mark.parametrize(("age", "overdue"), [(0, False), (90, False), (91, True), (400, True)])
def test_a_row_is_overdue_after_ninety_days(age: int, overdue: bool) -> None:
    report = _check(_row(verified=_day(age)))
    assert [row.identifier for row in report.unflagged] == (["NC-001"] if overdue else [])
    assert report.faults == []


def test_a_rule_7_anchor_is_exempt_at_91_days() -> None:
    report = _check(_row(verified=_day(91), notes=MARKER))
    assert report.unflagged == [] and report.faults == []
    assert [row.identifier for row in report.exempt] == ["NC-001"]


@pytest.mark.parametrize(
    "notes",
    ["see Rule 7", "(Rule 7 form): the state at `abc`", "Rule 7, 2026-11-14", "**Rule 7, soon"],
)
def test_prose_about_rule_7_does_not_exempt(notes: str) -> None:
    assert len(_check(_row(verified=_day(91), notes=notes)).unflagged) == 1


def test_a_marker_outside_the_notes_does_not_exempt() -> None:
    row = f"| NC-001 | {MARKER} | 1 | `a.py` | {_day(91)} | |"
    assert len(_check(row).unflagged) == 1


def test_a_flagged_overdue_row_is_listed_apart() -> None:
    report = _check(_row(verified=_day(91), notes=FLAG))
    assert report.unflagged == [] and report.faults == []
    assert [row.identifier for row in report.flagged] == ["NC-001"]


@pytest.mark.parametrize("notes", ["`STALENESS_BANDS`", "was STALE once", "stale"])
def test_only_the_written_form_is_a_flag(notes: str) -> None:
    assert len(_check(_row(verified=_day(91), notes=notes)).unflagged) == 1


@pytest.mark.parametrize("notes", [FLAG, f"{MARKER} {FLAG}"])
def test_a_flag_on_a_row_that_is_not_overdue_is_a_fault(notes: str) -> None:
    age = 91 if MARKER in notes else 90
    assert _codes(_check(_row(verified=_day(age), notes=notes))) == [("S4", "NC-001")]


@pytest.mark.parametrize(
    "cell",
    [
        f"{_day(200)}, corrected {_day(10)}",
        f"{_day(10)}, first {_day(200)}",
        f"{_day(10)} (laptop, Python 3.12.10)",
    ],
)
def test_the_latest_date_in_the_cell_counts(cell: str) -> None:
    report = _check(_row(verified=cell))
    assert report.unflagged == [] and report.faults == []


@pytest.mark.parametrize("cell", ["", "last week", "2026-13-40"])
def test_a_cell_with_no_valid_date_is_a_fault(cell: str) -> None:
    assert _codes(_check(_row(verified=cell))) == [("S2", "NC-001")]


@pytest.mark.parametrize(("age", "codes"), [(-1, []), (-2, [("S3", "NC-001")])])
def test_a_date_may_be_one_day_ahead(age: int, codes: list[tuple[str, str]]) -> None:
    assert _codes(_check(_row(verified=_day(age)))) == codes


def test_an_escaped_pipe_does_not_split_a_cell() -> None:
    report = _check(_row(verified=_day(91), notes=r"`a \| b`"))
    assert report.faults == [] and len(report.unflagged) == 1


def test_a_bare_pipe_in_code_is_a_fault_as_github_splits_it() -> None:
    assert _codes(_check(_row(notes="`|d|`"))) == [("S1", "NC-001")]


def test_only_active_rows_are_read_and_lines_are_reported() -> None:
    text = _register(
        _row(), _row("NC-002", _day(91)), retired="| NC-R001 | x | 1 | 2020-01-01 | y |"
    )
    report = check(text, TODAY)
    assert report.rows == 2
    (row,) = report.unflagged
    assert text.splitlines()[row.line - 1].startswith("| NC-002 ")


def test_a_register_with_no_active_row_is_an_error() -> None:
    with pytest.raises(ValueError, match="no active row"):
        check("# Numerical Claims Register\n", TODAY)


@pytest.mark.parametrize(
    ("edited", "codes"),
    [
        (_row(verified=_day(91), notes="reworded"), [("S5", "NC-001")]),
        (_row(verified=_day(0), notes="reworded"), []),
        (_row(verified=_day(91), notes=FLAG), []),
        (_row(verified=_day(91), notes=MARKER), []),
        (_row(verified=_day(91)), []),
    ],
)
def test_an_edited_overdue_row_must_be_dated_or_flagged(
    edited: str, codes: list[tuple[str, str]]
) -> None:
    base = _register(_row(verified=_day(91)))
    assert _codes(_check(edited, base=base)) == codes


def test_an_untouched_overdue_row_never_fails_whatever_moves_around_it() -> None:
    old = _row(verified=_day(91))
    report = _check(_row("NC-000"), old, base=_register(old))
    assert report.faults == [] and len(report.unflagged) == 1


def test_a_new_row_that_is_already_overdue_fails() -> None:
    report = _check(_row(), _row("NC-002", _day(91)), base=_register(_row()))
    assert _codes(report) == [("S5", "NC-002")]


def _write(tmp_path: pathlib.Path, name: str, *rows: str) -> str:
    path = tmp_path / name
    path.write_text(_register(*rows), encoding="utf-8")
    return str(path)


def test_main_warns_once_and_exits_zero_for_overdue_rows(
    tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    claims = _write(tmp_path, "c.md", _row(verified=_day(91)), _row("NC-002", _day(120)))
    args = ["--claims", claims, "--today", TODAY.isoformat()]
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    assert main(args) == 0
    local = capsys.readouterr().out
    assert "::warning" not in local and "NC-001" in local and "120 days" in local
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    assert main(args) == 0
    warnings = [x for x in capsys.readouterr().out.splitlines() if x.startswith("::warning")]
    assert len(warnings) == 1 and "NC-001" in warnings[0] and "NC-002" in warnings[0]


def test_main_exits_one_on_a_fault_and_reads_the_base(
    tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    base = _write(tmp_path, "b.md", _row(verified=_day(91)))
    claims = _write(tmp_path, "c.md", _row(verified=_day(91), notes="reworded"))
    args = ["--claims", claims, "--today", TODAY.isoformat()]
    assert main(args) == 0
    assert main([*args, "--base", base]) == 1
    assert "[S5]" in capsys.readouterr().out


def test_the_real_register_parses() -> None:
    """A fixed early date: S3 aside, no fault may depend on the day the suite runs."""
    root = pathlib.Path(__file__).resolve().parents[1]
    text = (root / "docs" / "numerical-claims.md").read_text(encoding="utf-8")
    report = check(text, dt.date(2026, 12, 23))
    assert report.rows > 80
    assert [fault for fault in report.faults if fault.code in {"S1", "S2"}] == []
