"""The count of amendment 40 by amendment 43's part 1 (Issue #125): which days compare, and which differ."""

from __future__ import annotations

import copy
import json
import subprocess
from pathlib import Path
from typing import Any

import pytest
from scripts import hardware_execution_read as her
from scripts.hardware_test_predictors import QUANTITIES

Doc = dict[str, Any]
UNITS = {"T1": "us", "T2": "us"}
CONTROL = "snapshots/2026-12/ibm_fez/control.json"
TIME = "2026-12-29T03:00:00+00:00"


def _properties(shift: float = 0.0) -> Doc:
    base = {
        "T1": 150.0,
        "T2": 90.0,
        "readout_error": 0.01,
        "prob_meas0_prep1": 0.012,
        "prob_meas1_prep0": 0.008,
    }
    return {
        "backend_name": "ibm_fez",
        "last_update_date": TIME,
        "qubits": [
            [
                {"name": name, "value": value * (1 + 0.01 * q) + shift, "unit": UNITS.get(name, "")}
                for name, value in base.items()
            ]
            for q in range(4)
        ],
    }


def _entry(properties: Doc, qubit: int, name: str) -> Doc:
    entry: Doc = next(e for e in properties["qubits"][qubit] if e["name"] == name)
    return entry


def _git(repo: Path, *args: str) -> str:
    identity = ["-c", "user.name=t", "-c", "user.email=t@localhost", "-c", "commit.gpgsign=false"]
    done = subprocess.run(["git", *identity, *args], cwd=repo, check=True, capture_output=True)
    return done.stdout.decode().strip()


class Run:
    """A closed run's jobs folder beside a small archive."""

    def __init__(self, root: Path) -> None:
        self.repo, self.jobs = root / "archive", root / "jobs"
        self.repo.mkdir()
        self.jobs.mkdir()
        _git(self.repo, "init", "-q")
        (self.jobs / "closed.json").write_text('{"closed_on": "2027-01-12"}', encoding="utf-8")

    def commit(self, properties: Doc) -> str:
        path = self.repo / CONTROL
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps({"backend": "ibm_fez", "timestamp": TIME, "properties": properties}),
            encoding="utf-8",
        )
        _git(self.repo, "add", "-A")
        _git(self.repo, "commit", "-qm", "state", "--allow-empty")
        return _git(self.repo, "rev-parse", "HEAD")

    def day(
        self,
        name: str,
        *,
        control: Doc | None = None,
        read: Any = None,
        qubits: tuple[int, ...] = (0, 2),
    ) -> Path:
        """One scored day. ``read`` None writes no file; ``control`` None records no control."""
        folder = self.jobs / name
        folder.mkdir()
        sha = self.commit(control if control is not None else _properties())
        record = None if control is None else {"path": CONTROL, "time": TIME}
        self.write(folder / "operations.json", {"archive_sha": sha, "control_file": record})
        if read is not None:
            self.write(folder / "properties-at-execution.json", read)
        sealed = self.jobs / "sealed" / name
        sealed.mkdir(parents=True)
        rows = [f"discriminating\t{q}\t{slot}" for q in qubits for slot in ("zero", "one")]
        (sealed / "arm-a.tsv").write_text(
            "\n".join(["stratum\tqubit\tslot", *rows]) + "\n", encoding="utf-8"
        )
        return folder

    @staticmethod
    def write(path: Path, value: Any) -> None:
        path.write_text(json.dumps(value), encoding="utf-8")

    def count(self) -> Doc:
        return her.count(self.jobs, self.repo)


@pytest.fixture
def run(tmp_path: Path) -> Run:
    return Run(tmp_path)


def _reasons(day: Doc) -> list[tuple[str, str]]:
    return [(item["read"], item["reason"]) for item in day["reasons"]]


def test_equal_reads_compare_and_do_not_differ(run: Run) -> None:
    run.day("2026-12-29", control=_properties(), read=_properties())
    out = run.count()
    assert (out["scored_days"], out["compared_days"], out["days_that_differ"]) == (1, 1, 0)
    assert (
        out["statement"] == "IBM's read differs from the control on 0 of 1 compared days; 1 scored"
    )
    (day,) = out["days"]
    assert day["compared"] and day["reasons"] == [] and day["differences"] == []


@pytest.mark.parametrize("quantity", QUANTITIES)
def test_any_one_quantity_makes_the_day_differ(run: Run, quantity: str) -> None:
    read = _properties()
    # One part in 1e12: the comparison is exact, with no tolerance.
    _entry(read, 2, quantity)["value"] *= 1 + 1e-12
    run.day("2026-12-29", control=_properties(), read=read)
    out = run.count()
    assert out["days_that_differ"] == 1
    ((difference),) = out["days"][0]["differences"]
    assert (difference["qubit"], difference["quantity"]) == (2, quantity)
    assert difference["control"] != difference["ibm_read"]


def test_a_qubit_without_arm_a_rows_does_not_count(run: Run) -> None:
    read = _properties()
    _entry(read, 1, "T1")["value"] = 1.0
    _entry(read, 3, "T2")["value"] = None
    run.day("2026-12-29", control=_properties(), read=read, qubits=(0, 2))
    out = run.count()
    assert (out["compared_days"], out["days_that_differ"]) == (1, 0)


@pytest.mark.parametrize(
    ("read", "reason"),
    [
        (None, "no file"),
        ({"none_returned": True}, "nothing returned"),
        ({"error": "TimeoutError: slow"}, "an error"),
    ],
)
def test_ibms_read_can_be_absent_in_three_ways(run: Run, read: Any, reason: str) -> None:
    run.day("2026-12-29", control=_properties(), read=read)
    out = run.count()
    assert _reasons(out["days"][0]) == [("IBM's read", reason)]
    assert out["compared_days"] == 0


def test_the_error_is_quoted(run: Run) -> None:
    run.day("2026-12-29", control=_properties(), read={"error": "TimeoutError: slow"})
    assert run.count()["days"][0]["reasons"][0]["detail"] == "TimeoutError: slow"


@pytest.mark.parametrize("side", ["control", "IBM's read"])
def test_one_missing_value_on_either_side_leaves_the_day_out(run: Run, side: str) -> None:
    gap = _properties()
    _entry(gap, 2, "prob_meas1_prep0")["value"] = None
    control, read = (gap, _properties()) if side == "control" else (_properties(), gap)
    run.day("2026-12-29", control=control, read=read)
    (day,) = run.count()["days"]
    assert not day["compared"] and day["differences"] == []
    assert _reasons(day) == [(side, "missing values")]
    assert day["reasons"][0]["detail"] == "qubit 2 prob_meas1_prep0"


def test_a_qubit_the_read_does_not_hold_is_missing(run: Run) -> None:
    read = _properties()
    read["qubits"] = read["qubits"][:2]
    run.day("2026-12-29", control=_properties(), read=read, qubits=(0, 3))
    (day,) = run.count()["days"]
    assert _reasons(day) == [("IBM's read", "missing values")]
    assert "qubit 3 T1" in day["reasons"][0]["detail"]


def test_a_day_with_no_control_file(run: Run) -> None:
    run.day("2026-12-29", control=None, read=_properties())
    assert _reasons(run.count()["days"][0]) == [("control", "no control file")]


def test_a_day_is_listed_once_with_every_reason_that_applies(run: Run) -> None:
    run.day("2026-12-29", control=None, read={"none_returned": True})
    out = run.count()
    assert len(out["days"]) == 1
    assert _reasons(out["days"][0]) == [
        ("IBM's read", "nothing returned"),
        ("control", "no control file"),
    ]


@pytest.mark.parametrize("fault", ["another backend", "not a snapshot"])
def test_a_read_that_does_not_parse_holds_no_value(run: Run, fault: str) -> None:
    read = _properties()
    if fault == "another backend":
        read["backend_name"] = "ibm_torino"
    else:
        read["qubits"] = "none"
    run.day("2026-12-29", control=_properties(), read=read)
    (day,) = run.count()["days"]
    assert _reasons(day) == [("IBM's read", "missing values")]
    assert day["reasons"][0]["detail"].startswith("LiveDocumentError")


def test_no_comparable_day_gives_no_figure(run: Run) -> None:
    run.day("2026-12-29", control=_properties(), read={"none_returned": True})
    run.day("2026-12-30", control=_properties(), read=None)
    out = run.count()
    assert (out["scored_days"], out["compared_days"]) == (2, 0)
    assert out["days_that_differ"] is None
    assert out["statement"] == "no comparable day; 2 scored"
    assert [day["date"] for day in out["days"]] == ["2026-12-29", "2026-12-30"]


def test_the_figure_counts_days_out_of_the_compared_ones(run: Run) -> None:
    changed = _properties(shift=0.001)
    run.day("2026-12-29", control=_properties(), read=changed)
    run.day("2026-12-30", control=_properties(), read=_properties())
    run.day("2026-12-31", control=_properties(), read=None)
    run.day("2027-01-01", control=changed, read=copy.deepcopy(changed))
    out = run.count()
    assert (out["scored_days"], out["compared_days"], out["days_that_differ"]) == (4, 3, 1)
    assert len(out["days"][0]["differences"]) == 2 * len(QUANTITIES)


def test_only_scored_days_are_counted(run: Run) -> None:
    run.day("2026-12-29", control=_properties(), read=_properties())
    failed = run.jobs / "2026-12-30"
    failed.mkdir()
    run.write(failed / "failed.json", {"reason": "the job did not finish"})
    (run.jobs / "local-jobs").mkdir()
    assert run.count()["scored_days"] == 1


def test_the_control_is_read_at_the_recorded_commit(run: Run) -> None:
    run.day("2026-12-29", control=_properties(), read=_properties())
    run.commit(_properties(shift=0.5))
    assert run.count()["days_that_differ"] == 0


def test_an_open_run_is_refused(run: Run) -> None:
    run.day("2026-12-29", control=_properties(), read=_properties())
    (run.jobs / "closed.json").unlink()
    with pytest.raises(her.RefusedError, match="not closed"):
        run.count()


@pytest.mark.parametrize("fault", ["no archive record", "commit", "time", "no rows", "no table"])
def test_a_broken_day_stops_the_count_and_is_named(run: Run, fault: str) -> None:
    folder = run.day("2026-12-29", control=_properties(), read=_properties())
    marker = folder / "operations.json"
    table = run.jobs / "sealed" / "2026-12-29" / "arm-a.tsv"
    record = json.loads(marker.read_text(encoding="utf-8"))
    if fault == "no archive record":
        record = {"status": "scored"}
    elif fault == "commit":
        record["archive_sha"] = "0" * 40
    elif fault == "time":
        record["control_file"]["time"] = "2026-12-29T02:00:00+00:00"
    elif fault == "no rows":
        table.write_text("stratum\tqubit\tslot\n", encoding="utf-8")
    else:
        table.unlink()
    run.write(marker, record)
    with pytest.raises(her.BrokenDayError, match="2026-12-29"):
        run.count()


def test_main_writes_the_count_once(run: Run, tmp_path: Path, capsys: Any) -> None:
    run.day("2026-12-29", control=_properties(), read=_properties())
    out = tmp_path / "count.json"
    args = ["--jobs-dir", str(run.jobs), "--repo", str(run.repo), "--out", str(out)]
    assert her.main(args) == 0
    assert json.loads(out.read_text(encoding="utf-8")) == run.count()
    assert "0 of 1 compared days" in capsys.readouterr().out
    before = out.read_bytes()
    assert her.main(args) == her.EXIT_REFUSED
    assert out.read_bytes() == before
