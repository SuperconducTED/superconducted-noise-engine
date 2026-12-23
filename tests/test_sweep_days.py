"""Issue #104, amendment 3: a scheduled sweep is read from its log line, not from its ledger row count.

Baha's review 6043186254 on PR #156: ``sweep_days.py`` took a poll time with more than one ledger row
as a sweep, so a sweep whose 48 h window held one document read as "did not run". The real case:
the scheduled sweeps of 2026-11-16 and 2026-11-17 each filed one row inside IBM's 112-hour gap.
"""

from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
from pathlib import Path
from types import ModuleType

import pytest

ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / "docs" / "evidence" / "capture-rate-2026-11"
HEADER = "run_id\trun_started_at\tupdated_at\twindow_start\twindow_end\tstep_hours"


def _sweep_runs() -> ModuleType:
    spec = importlib.util.spec_from_file_location("sweep_runs", FOLDER / "sweep_runs.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_sweep_line_is_read_with_its_window_and_step() -> None:
    """B1: the line as a 1 h and a 0.5 h sweep log it, behind the runner's timestamp column."""
    parse = _sweep_runs().sweep_line
    log = (
        "poll\tRun poller\t2026-11-16T13:06:30.5000000Z Backfill sweep: "
        "2026-11-14T13:06:30Z .. 2026-11-16T13:06:30Z every 1h\n"
    )
    assert parse(log) == ("2026-11-14T13:06:30Z", "2026-11-16T13:06:30Z", "1")
    half = "x Backfill sweep: 2026-12-10T05:00:00Z .. 2026-12-12T05:00:00Z every 0.5h\n"
    assert parse(half) == ("2026-12-10T05:00:00Z", "2026-12-12T05:00:00Z", "0.5")


def test_a_log_without_the_sweep_line_is_not_a_sweep() -> None:
    """B1: an hourly run's log has no such line."""
    parse = _sweep_runs().sweep_line
    assert parse("poll\tRun poller\t2026-11-16T13:22:01Z Current snapshot only\n") is None
    assert parse("") is None


@pytest.mark.parametrize("existing", [True, False])
def test_unreadable_log_leaves_output_untouched(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, existing: bool
) -> None:
    module = _sweep_runs()
    out = tmp_path / "runs.tsv"
    if existing:
        out.write_bytes(b"previous evidence")
    day = "2026-11-16"
    monkeypatch.setattr(
        sys, "argv", ["sweep_runs.py", "--from", day, "--to", day, "--out", str(out)]
    )
    runs = [[key, day, day, "success"] for key in ("1", "2")]
    logs = {"1": "Backfill sweep: start .. end every 0.5h", "2": None}
    monkeypatch.setattr(module, "scheduled_runs", lambda *_: runs)
    monkeypatch.setattr(module, "run_log", lambda repo, key: logs[key])
    assert module.main() == 1
    if existing:
        assert out.read_bytes() == b"previous evidence"
    else:
        assert not out.exists()


def _runs_file(tmp_path: Path) -> Path:
    rows = [
        HEADER,
        # the 2026-11-16 sweep of the gap: it filed one ledger row, and ran
        "1\t2026-11-16T13:06:06Z\t2026-11-16T13:07:50Z\t2026-11-14T13:06:30Z\t2026-11-16T13:06:30Z\t1",
        "2\t2026-11-17T13:48:04Z\t2026-11-17T13:49:41Z\t2026-11-15T13:48:30Z\t2026-11-17T13:48:30Z\t1",
        # a 0.5 h sweep on 2026-11-19; 2026-11-18 has none
        "3\t2026-11-19T12:00:00Z\t2026-11-19T12:03:30Z\t2026-11-17T12:00:30Z\t2026-11-19T12:00:30Z\t0.5",
    ]
    path = tmp_path / "sweep-runs.tsv"
    path.write_text("\n".join(rows) + "\n", encoding="utf-8", newline="\n")
    return path


def _sweep_days(runs: Path, *extra: str) -> subprocess.CompletedProcess[str]:
    env = {**os.environ, "PYTHONPATH": str(ROOT), "PYTHONIOENCODING": "utf-8"}
    command = [sys.executable, str(FOLDER / "sweep_days.py"), "--sweeps", str(runs)]
    command += ["--from", "2026-11-16", "--to", "2026-11-19", *extra]
    return subprocess.run(
        command, cwd=ROOT, env=env, capture_output=True, text=True, encoding="utf-8"
    )


def test_a_listed_sweep_counts_whatever_it_filed(tmp_path: Path) -> None:
    """B2: a day with a listed run has a sweep; a day without one has none."""
    done = _sweep_days(_runs_file(tmp_path))
    assert done.returncode == 0, done.stderr
    lines = done.stdout.splitlines()
    assert any(line.startswith("2026-11-16  scheduled sweep: 13:06:06 (1 h)") for line in lines)
    assert any(line.startswith("2026-11-17  scheduled sweep: 13:48:04 (1 h)") for line in lines)
    assert "2026-11-18  scheduled sweep: none" in lines
    assert "days with a scheduled sweep: 3 of 4" in lines
    assert "days without one: 2026-11-18" in lines


def test_with_a_step_only_sweeps_at_that_step_count(tmp_path: Path) -> None:
    """B2: for E, `--step 0.5`; a 1 h sweep is not a 0.5 h sweep."""
    done = _sweep_days(_runs_file(tmp_path), "--step", "0.5")
    assert done.returncode == 0, done.stderr
    lines = done.stdout.splitlines()
    assert "2026-11-16  scheduled sweep: none" in lines
    assert any(line.startswith("2026-11-19  scheduled sweep: 12:00:00 (0.5 h)") for line in lines)
    assert "days with a scheduled sweep: 1 of 4" in lines


# --- amendment 4: a day is covered by a logged window (Baha's review 6211281508) ---------------------


def _midnight_runs(tmp_path: Path) -> Path:
    """Two 0.5 h runs started just before midnight, querying at or after it.

    The first window starts exactly at 2026-11-16's midnight and ends exactly at 2026-11-18's, so it
    holds 2026-11-16 and 2026-11-17 whole, with equality at both bounds. The second starts 20 s after
    2026-11-18's midnight, so it holds 2026-11-19 whole and 2026-11-18 only in part.
    """
    rows = [
        HEADER,
        "4\t2026-11-17T23:59:30Z\t2026-11-18T00:02:10Z\t2026-11-16T00:00:00Z\t2026-11-18T00:00:00Z\t0.5",
        "5\t2026-11-19T23:59:50Z\t2026-11-20T00:02:40Z\t2026-11-18T00:00:20Z\t2026-11-20T00:00:20Z\t0.5",
    ]
    path = tmp_path / "sweep-runs-midnight.tsv"
    path.write_text("\n".join(rows) + "\n", encoding="utf-8", newline="\n")
    return path


def test_a_day_is_covered_only_by_a_window_that_holds_all_of_it(tmp_path: Path) -> None:
    """C4. Amendment 3 dated these runs 2026-11-17 and 2026-11-19, so it read 2026-11-18 as covered
    and 2026-11-17 as not (C2)."""
    done = _sweep_days(_midnight_runs(tmp_path), "--step", "0.5")
    assert done.returncode == 0, done.stderr
    lines = done.stdout.splitlines()
    by_first = (
        "covered entirely by: run started 2026-11-17T23:59:30Z (0.5 h), window "
        "2026-11-16T00:00:00Z .. 2026-11-18T00:00:00Z"
    )
    by_second = (
        "covered entirely by: run started 2026-11-19T23:59:50Z (0.5 h), window "
        "2026-11-18T00:00:20Z .. 2026-11-20T00:00:20Z"
    )
    assert f"2026-11-16  {by_first}" in lines
    assert f"2026-11-17  {by_first}" in lines
    assert "2026-11-18  covered entirely by: none" in lines
    assert f"2026-11-19  {by_second}" in lines
    assert "days covered entirely by a listed sweep's window: 3 of 4" in lines
    assert "days not covered entirely: 2026-11-18" in lines


def test_the_start_date_lines_stay_for_reading_s(tmp_path: Path) -> None:
    """C4: the per-day start lines stay, since S is read from them; they no longer decide coverage."""
    done = _sweep_days(_midnight_runs(tmp_path), "--step", "0.5")
    assert done.returncode == 0, done.stderr
    lines = done.stdout.splitlines()
    assert any(line.startswith("2026-11-17  scheduled sweep: 23:59:30 (0.5 h)") for line in lines)
    assert "2026-11-18  scheduled sweep: none" in lines
    assert "days with a scheduled sweep: 2 of 4" in lines


def test_a_step_filter_applies_to_coverage_too(tmp_path: Path) -> None:
    """C4: a 1 h window is not a 0.5 h sweep's window."""
    done = _sweep_days(_runs_file(tmp_path), "--step", "0.5")
    assert done.returncode == 0, done.stderr
    lines = done.stdout.splitlines()
    assert "2026-11-16  covered entirely by: none" in lines
    assert "days covered entirely by a listed sweep's window: 1 of 4" in lines
    assert "days not covered entirely: 2026-11-16, 2026-11-17, 2026-11-19" in lines
