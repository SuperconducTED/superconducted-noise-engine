"""Issue #104, amendment 2: ``capture_lifetimes.py --exclude-day`` on a synthetic record.

Baha's review 5927517413 on PR #156: a day of E whose covering sweep was skipped stayed in E as long
as any of its documents was captured, so P1 failed on a day the protocol removes. The record here
is the one the reproduction used: 2026-11-16 to 2026-11-24, two documents a day at 06:00 and 18:00,
all captured except 2026-11-21 06:00, which was missed.
"""

from __future__ import annotations

import os
import subprocess
import sys
from datetime import date, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "docs" / "evidence" / "capture-rate-2026-11" / "capture_lifetimes.py"
HEADER = "day\tlast_update_date\tserved\theld\tretrieved\tstatus\tstep_hours\trun_id"
SKIPPED = date(2026, 11, 21)


@pytest.fixture(scope="module")
def record(tmp_path_factory: pytest.TempPathFactory) -> Path:
    repo = tmp_path_factory.mktemp("capture")
    rows = [HEADER]
    for k in range(9):
        day = date(2026, 11, 16) + timedelta(days=k)
        for hour in ("06", "18"):
            missed = day == SKIPPED and hour == "06"
            flags = ("yes", "no", "no", "MISSED") if missed else ("yes", "yes", "yes", "captured")
            stem = f"{day:%Y%m%d}T{hour}0000000000Z"
            rows.append("\t".join([day.isoformat(), stem, *flags, "0.25", "1"]))
    (repo / "health").mkdir()
    (repo / "health" / "capture.tsv").write_text(
        "\n".join(rows) + "\n", encoding="utf-8", newline="\n"
    )
    git = ["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@example.invalid"]
    subprocess.run([*git, "init", "-q"], check=True)
    subprocess.run([*git, "-c", "core.autocrlf=false", "add", "-A"], check=True)
    subprocess.run([*git, "commit", "-q", "-m", "synthetic record"], check=True)
    return repo


def _run(repo: Path, *extra: str) -> subprocess.CompletedProcess[str]:
    env = {**os.environ, "PYTHONPATH": str(ROOT), "PYTHONIOENCODING": "utf-8"}
    command = [sys.executable, str(SCRIPT), "--ref", "HEAD"]
    command += ["--from", "2026-11-16", "--to", "2026-11-24", *extra]
    return subprocess.run(
        command, cwd=repo, env=env, capture_output=True, text=True, encoding="utf-8"
    )


def test_without_the_flag_the_skipped_day_stays_and_fails_p1(record: Path) -> None:
    """The finding, as reproduced on the code before the change."""
    done = _run(record)
    assert done.returncode == 0, done.stderr
    assert "selected documents stamped 2026-11-16 to 2026-11-24: 18" in done.stdout
    assert "of 0.5 h or more: 1 of 17" in done.stdout
    assert "2026-W47   7 (2026-11-16..2026-11-22)" in done.stdout
    assert "excluded days" not in done.stdout


@pytest.mark.parametrize(
    "args",
    [
        ("--from", "2026-11-25", "--to", "2026-11-26"),
        ("--from", str(SKIPPED), "--to", str(SKIPPED), "--exclude-day", str(SKIPPED)),
    ],
)
def test_empty_selection_reports_no_documents(record: Path, args: tuple[str, ...]) -> None:
    done = _run(record, *args)
    assert done.returncode == 1
    assert "no documents selected" in done.stderr
    assert "Traceback" not in done.stderr


def test_an_excluded_day_leaves_the_selection_and_the_week(record: Path) -> None:
    done = _run(record, "--exclude-day", str(SKIPPED))
    assert done.returncode == 0, done.stderr
    assert "selected documents stamped 2026-11-16 to 2026-11-24: 16" in done.stdout
    assert "of 0.5 h or more: 0 of 15" in done.stdout
    assert "the D+1 sweep skipped): 2026-11-21; recorded days left: 8" in done.stdout
    assert "2026-W47   6 (2026-11-16..2026-11-22)     12 /   12" in done.stdout


def test_both_ends_can_be_excluded_and_are_listed_in_date_order(record: Path) -> None:
    done = _run(record, "--exclude-day", "2026-11-24", "--exclude-day", "2026-11-16")
    assert done.returncode == 0, done.stderr
    assert "the D+1 sweep skipped): 2026-11-16, 2026-11-24; recorded days left: 7" in done.stdout


@pytest.mark.parametrize(
    ("extra", "message"),
    [
        (
            ("--exclude-day", "2026-11-25"),
            "--exclude-day outside 2026-11-16 to 2026-11-24: 2026-11-25",
        ),
        (
            ("--exclude-day", "2026-11-15"),
            "--exclude-day outside 2026-11-16 to 2026-11-24: 2026-11-15",
        ),
        (("--exclude-day", "2026-11-21", "--exclude-day", "2026-11-21"), "given twice"),
    ],
)
def test_an_exclusion_outside_the_selection_or_given_twice_is_refused(
    record: Path, extra: tuple[str, ...], message: str
) -> None:
    done = _run(record, *extra)
    assert done.returncode != 0
    assert message in done.stderr
    assert "selected documents" not in done.stdout


# --- amendment 3: P1 counts the sweep (Baha's review 6043186254) -----------------------------------

LEDGER_HEADER = "poll_time_utc\tbackend\tlast_update_date\tdecision"
RUNS_HEADER = "run_id\trun_started_at\tupdated_at\twindow_start\twindow_end\tstep_hours"
ONLY_POLLED = "20261118T060000000000Z"  # held through a poll outside any listed sweep
ONE_ROW_SWEEP = "20261117T180000000000Z"  # in the rows of a listed sweep that filed only it


@pytest.fixture(scope="module")
def swept(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, Path]:
    """Six documents, all held, at 06:00 and 18:00 on 2026-11-16 to 2026-11-18.

    The ledger has a listed sweep with three rows, a listed sweep with one row (the case of the
    finding), and a poll outside every listed run, which alone names ``ONLY_POLLED``. The last
    document has no successor, so five have a known lifetime (12 h each).
    """
    repo = tmp_path_factory.mktemp("swept")
    rows = [HEADER]
    stems = []
    for k in range(3):
        day = date(2026, 11, 16) + timedelta(days=k)
        for hour in ("06", "18"):
            stem = f"{day:%Y%m%d}T{hour}0000000000Z"
            stems.append(stem)
            rows.append(
                "\t".join([day.isoformat(), stem, "yes", "yes", "yes", "captured", "0.25", "1"])
            )
    (repo / "health").mkdir()
    (repo / "health" / "capture.tsv").write_text(
        "\n".join(rows) + "\n", encoding="utf-8", newline="\n"
    )
    ledger = [LEDGER_HEADER]
    ledger += [f"2026-11-17T13:00:00Z\tibm_fez\t{s}\tduplicate" for s in stems[:3]]
    ledger += [f"2026-11-18T13:00:00Z\tibm_fez\t{ONE_ROW_SWEEP}\tduplicate"]
    ledger += [f"2026-11-18T19:07:00Z\tibm_fez\t{ONLY_POLLED}\tnew"]
    ledger += ["2026-11-18T19:07:00Z\tibm_other\t20261118T190000000000Z\tnew"]
    (repo / "ledger").mkdir()
    (repo / "ledger" / "2026-11.tsv").write_text(
        "\n".join(ledger) + "\n", encoding="utf-8", newline="\n"
    )
    git = ["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@example.invalid"]
    subprocess.run([*git, "init", "-q"], check=True)
    subprocess.run([*git, "-c", "core.autocrlf=false", "add", "-A"], check=True)
    subprocess.run([*git, "commit", "-q", "-m", "synthetic record and ledger"], check=True)
    runs = tmp_path_factory.mktemp("runs") / "sweep-runs.tsv"
    runs.write_text(
        "\n".join(
            [
                RUNS_HEADER,
                "1\t2026-11-17T12:59:00Z\t2026-11-17T13:02:00Z\t2026-11-15T12:59:30Z\t2026-11-17T12:59:30Z\t0.5",
                "2\t2026-11-18T12:59:00Z\t2026-11-18T13:02:00Z\t2026-11-16T12:59:30Z\t2026-11-18T12:59:30Z\t0.5",
            ]
        )
        + "\n",
        encoding="utf-8",
        newline="\n",
    )
    return repo, runs


def _run_swept(repo: Path, *extra: str) -> subprocess.CompletedProcess[str]:
    env = {**os.environ, "PYTHONPATH": str(ROOT), "PYTHONIOENCODING": "utf-8"}
    command = [sys.executable, str(SCRIPT), "--ref", "HEAD", *extra]
    return subprocess.run(
        command, cwd=repo, env=env, capture_output=True, text=True, encoding="utf-8"
    )


def test_the_sweep_level_line_counts_what_only_a_poll_held(swept: tuple[Path, Path]) -> None:
    """B3: held by a poll, in no listed sweep's rows: counted by P1, sweep-level, not by the pipeline line."""
    repo, runs = swept
    done = _run_swept(repo, "--sweep-runs", str(runs))
    assert done.returncode == 0, done.stderr
    assert (
        "P1: missed among documents with a known lifetime of 0.5 h or more: 0 of 5" in done.stdout
    )
    assert (
        "P1, sweep-level (amendment 3): in no listed sweep's ledger rows, among documents with a "
        "known lifetime of 0.5 h or more: 1 of 5" in done.stdout
    )
    assert f"  {ONLY_POLLED}  lifetime 12.000 h  (not in a listed sweep's rows)" in done.stdout
    assert "listed sweep runs: 2 (0.5 h: 2); ledger rows inside them: 4" in done.stdout


def test_a_one_row_sweep_still_counts_as_the_sweep(swept: tuple[Path, Path]) -> None:
    """B3: the finding's case; read by row count, run 2 would be a poll and its document counted."""
    repo, runs = swept
    done = _run_swept(repo, "--sweep-runs", str(runs))
    assert done.returncode == 0, done.stderr
    assert ONE_ROW_SWEEP not in done.stdout


def test_without_sweep_runs_there_is_no_sweep_level_line(swept: tuple[Path, Path]) -> None:
    """B4's shape on the synthetic record: the flag adds lines and changes no other."""
    repo, _ = swept
    done = _run_swept(repo)
    assert done.returncode == 0, done.stderr
    assert "sweep-level" not in done.stdout
    assert "listed sweep runs" not in done.stdout


# --- amendment 4: P1 reads only the step it tests (Baha's review 6211281508) -----------------------


def _mixed_runs(tmp_path: Path) -> Path:
    """Amendment 3's two 0.5 h runs, plus a 1 h run whose span holds the poll that names ``ONLY_POLLED``."""
    runs = tmp_path / "sweep-runs-mixed.tsv"
    runs.write_text(
        "\n".join(
            [
                RUNS_HEADER,
                "1\t2026-11-17T12:59:00Z\t2026-11-17T13:02:00Z\t2026-11-15T12:59:30Z\t2026-11-17T12:59:30Z\t0.5",
                "2\t2026-11-18T12:59:00Z\t2026-11-18T13:02:00Z\t2026-11-16T12:59:30Z\t2026-11-18T12:59:30Z\t0.5",
                "3\t2026-11-18T19:06:00Z\t2026-11-18T19:08:00Z\t2026-11-16T19:06:30Z\t2026-11-18T19:06:30Z\t1",
            ]
        )
        + "\n",
        encoding="utf-8",
        newline="\n",
    )
    return runs


def test_a_list_with_two_steps_is_refused_without_a_step(
    swept: tuple[Path, Path], tmp_path: Path
) -> None:
    """C3. On the code before amendment 4 this exits 0 and reads 0 of 5: the 1 h run hides the miss (C1)."""
    repo, _ = swept
    done = _run_swept(repo, "--sweep-runs", str(_mixed_runs(tmp_path)))
    assert done.returncode != 0, done.stdout
    assert "more than one step (0.5 h, 1 h)" in done.stderr
    assert "--sweep-step" in done.stderr
    assert "sweep-level" not in done.stdout


def test_with_a_step_only_runs_at_that_step_count(swept: tuple[Path, Path], tmp_path: Path) -> None:
    """C3: with ``--sweep-step 0.5`` the 1 h run is dropped and the miss is counted."""
    repo, _ = swept
    done = _run_swept(repo, "--sweep-runs", str(_mixed_runs(tmp_path)), "--sweep-step", "0.5")
    assert done.returncode == 0, done.stderr
    assert (
        "listed sweep runs: 3 (0.5 h: 2, 1 h: 1); kept at step 0.5 h: 2; "
        "ledger rows inside them: 4" in done.stdout
    )
    assert (
        "P1, sweep-level (amendments 3 and 4): in no listed 0.5 h sweep's ledger rows, among "
        "documents with a known lifetime of 0.5 h or more: 1 of 5" in done.stdout
    )
    assert f"  {ONLY_POLLED}  lifetime 12.000 h  (not in a listed sweep's rows)" in done.stdout


def test_a_step_without_a_list_is_refused(swept: tuple[Path, Path]) -> None:
    """C3: ``--sweep-step`` alone would filter nothing, so it is refused."""
    repo, _ = swept
    done = _run_swept(repo, "--sweep-step", "0.5")
    assert done.returncode != 0
    assert "--sweep-step needs --sweep-runs" in done.stderr
