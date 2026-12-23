"""One morning of #125 on a machine that is new every day.

The routine is a stand-in (its own tests are in ``test_hardware_daily.py``); the data branch is a
real bare repository and every morning is a fresh clone of it, as on a new runner.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest
from cryptography.fernet import Fernet
from scripts import hardware_cloud as hc
from scripts import hardware_daily as daily

FIRST = date(2026, 12, 29)
KEY = Fernet.generate_key()
SECRETS = ("IBM_QUANTUM_TOKEN", "H125_SEAL_KEY")

# Submits today's job, scores every earlier job without an outcome, closes the run on day 15.
ROUTINE = """
import json, os, pathlib, sys, time
a = dict(zip(sys.argv[1::2], sys.argv[2::2]))
jobs, sealed, today = pathlib.Path(a["--jobs-dir"]), pathlib.Path(a["--sealed-dir"]), a["--today"]
mode = pathlib.Path("mode.txt").read_text() if pathlib.Path("mode.txt").exists() else ""
seen = [k for k in ("IBM_QUANTUM_TOKEN", "H125_SEAL_KEY") if k in os.environ]
assert not seen, seen
last = a["--number"] == "15"
if not last:
    (jobs / today).mkdir(parents=True)
    (jobs / today / "submission.json").write_bytes(b"{\\n}\\n")
    with open("submissions.txt", "a") as f:
        f.write(today + "\\n")
    if mode == "submission":
        time.sleep(0.6); sys.exit(1)
    time.sleep(0.6)
    (jobs / today / "job_id.txt").write_text("job-" + today)
    time.sleep(0.6)
sealed.mkdir(parents=True, exist_ok=True)
for day in sorted(p for p in jobs.iterdir() if p.name[:2] == "20" and p.name < today):
    if (day / "job_id.txt").exists() and not (day / "operations.json").exists():
        (sealed / day.name).mkdir(exist_ok=True)
        (sealed / day.name / "results.json").write_text("SCORE-" + day.name)
        (day / "operations.json").write_text("{}")
(sealed / "report.json").write_text("SCORE-report-" + today)
if last or mode == "leak":
    import shutil
    shutil.copytree(sealed, jobs / "sealed", dirs_exist_ok=True)
sys.exit(1 if mode == "fail" else 0)
"""


def git(where: Path, *args: str) -> str:
    done = subprocess.run(["git", "-C", str(where), *args], capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    return done.stdout


class Bench:
    def __init__(self, root: Path) -> None:
        self.root, self.remote, self.frozen = root, root / "remote.git", root / "frozen"
        self.count = 0
        subprocess.run(["git", "init", "-q", "--bare", str(self.remote)], check=True)
        tree = git(self.remote, "hash-object", "-t", "tree", "-w", os.devnull).strip()
        ident = ("-c", "user.name=t", "-c", "user.email=t@localhost")
        commit = git(self.remote, *ident, "commit-tree", tree, "-m", "empty").strip()
        git(self.remote, "update-ref", f"refs/heads/{hc.DATA_BRANCH}", commit)
        self.frozen.mkdir()
        (self.frozen / "routine.py").write_text(ROUTINE, encoding="utf-8")
        self.checked = 0

    def mode(self, text: str) -> None:
        (self.frozen / "mode.txt").write_text(text, encoding="utf-8")

    def runner(self, day: int, run: str = "", at: datetime | None = None) -> hc.Cloud:
        """A machine that has never seen the run: new folders, the branch cloned."""
        self.count += 1
        work = self.root / f"runner-{self.count}"
        work.mkdir()
        # The setting of Git for Windows, on every platform: it rewrites text files on checkout.
        clone = (
            "git",
            "clone",
            "-q",
            "-c",
            "core.autocrlf=true",
            "-b",
            hc.DATA_BRANCH,
            str(self.remote),
            str(work / "jobs"),
        )
        subprocess.run(clone, check=True)
        today = FIRST + timedelta(days=day - 1)
        self.at = at or datetime(today.year, today.month, today.day, 3, 20, tzinfo=UTC)
        self.slept: list[float] = []
        command = [sys.executable, "routine.py", "--jobs-dir", str(work / "jobs")]
        command += ["--sealed-dir", str(work / "sealed"), "--today", today.isoformat()]
        return hc.Cloud(
            first_day=FIRST,
            jobs_dir=work / "jobs",
            sealed_dir=work / "sealed",
            run_id=run or f"run-{self.count}",
            seal_key=KEY,
            routine=[*command, "--number", str(day)],
            routine_dir=self.frozen,
        )

    def sleep(self, seconds: float) -> None:
        self.slept.append(seconds)
        self.at += timedelta(seconds=seconds)

    def check(self) -> bool:
        self.checked += 1
        return True

    def go(self, cloud: hc.Cloud, check: Callable[[], bool] | None = None) -> int:
        return hc.run_cloud_morning(
            cloud, now=lambda: self.at, sleep=self.sleep, check=check or self.check
        )

    def morning(self, day: int, **kwargs: str) -> int:
        return self.go(self.runner(day, **kwargs))

    def names(self, commit: str = hc.DATA_BRANCH) -> set[str]:
        return set(git(self.remote, "ls-tree", "-r", "--name-only", commit).split())

    def submissions(self) -> list[str]:
        path = self.frozen / "submissions.txt"
        return path.read_text().split() if path.exists() else []

    def everything(self) -> str:
        """Every blob of every commit on the branch, as text."""
        shas = git(self.remote, "rev-list", "--objects", hc.DATA_BRANCH).split("\n")
        names = [s.split()[0] for s in shas if len(s.split()) == 2]
        return "".join(git(self.remote, "cat-file", "-p", n) for n in names)


@pytest.fixture
def bench(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Bench:
    for name in SECRETS:
        monkeypatch.setenv(name, "secret-value")
    monkeypatch.setattr(hc, "BACKOFF_S", 0.0)
    return Bench(tmp_path)


# --- one morning ---------------------------------------------------------------------------------


def test_a_morning_waits_for_the_window_claims_submits_and_publishes(bench: Bench) -> None:
    assert bench.morning(1) == 0
    assert bench.slept[0] == 25 * 60
    day = FIRST.isoformat()
    assert bench.submissions() == [day]
    expected = {
        ".gitattributes",
        f"claims/{day}.json",
        f"{day}/submission.json",
        f"{day}/job_id.txt",
    }
    assert expected | {f"sealed-bundles/{day}.bin"} == bench.names()


def test_the_claim_is_taken_only_when_the_window_opens(bench: Bench) -> None:
    bench.morning(1)
    claims = json.loads(
        git(bench.remote, "show", f"{hc.DATA_BRANCH}:claims/{FIRST.isoformat()}.json")
    )
    assert claims == [{"run": "run-1", "at": "2026-12-29T03:45:00+00:00"}]


def test_a_failed_check_leaves_the_day_free(bench: Bench) -> None:
    assert bench.go(bench.runner(1), check=lambda: False) == 1
    assert bench.names() == set() and bench.submissions() == []
    assert bench.morning(1) == 0


@pytest.mark.parametrize("day", [0, 16, 40])
def test_outside_the_run_nothing_is_done(bench: Bench, day: int) -> None:
    assert bench.morning(day) == 0
    assert bench.names() == set() and bench.checked == 0


def test_a_start_far_too_early_is_refused_without_a_claim(bench: Bench) -> None:
    assert bench.go(bench.runner(1, at=datetime(2026, 12, 29, 1, 0, tzinfo=UTC))) == 1
    assert bench.names() == set() and bench.slept == []


def test_after_the_window_the_routine_still_runs(bench: Bench) -> None:
    """It records the missed day and scores the earlier ones; the wrapper does not judge."""
    assert bench.go(bench.runner(1, at=datetime(2026, 12, 29, 6, 1, tzinfo=UTC))) == 0
    assert bench.slept == [] and len(bench.submissions()) == 1


def test_a_failed_routine_is_published_and_ends_red(bench: Bench) -> None:
    bench.mode("fail")
    assert bench.morning(1) == 1
    assert f"{FIRST.isoformat()}/job_id.txt" in bench.names()


# --- at most one submission ----------------------------------------------------------------------


def test_a_second_run_of_the_day_does_nothing_and_ends_green(bench: Bench) -> None:
    assert [bench.morning(1), bench.morning(1)] == [0, 0]
    assert len(bench.submissions()) == 1


def test_an_ordinary_day_is_never_claimed_again(bench: Bench) -> None:
    late = datetime(2026, 12, 29, 23, 0, tzinfo=UTC)
    assert [bench.morning(1), bench.go(bench.runner(1, at=late))] == [0, 0]
    assert len(bench.submissions()) == 1


def test_a_run_that_loses_the_race_does_nothing(bench: Bench) -> None:
    """Both cloned before either claimed: only the push decides."""
    slow, fast = bench.runner(1), bench.runner(1)
    assert [bench.go(fast), bench.go(slow)] == [0, 0]
    assert len(bench.submissions()) == 1


def test_a_rerun_of_a_dead_morning_is_another_run(bench: Bench) -> None:
    bench.mode("submission")
    assert bench.morning(1, run="77-1") == 1
    bench.mode("")
    assert bench.morning(1, run="77-2") == 0
    assert len(bench.submissions()) == 1


def test_a_push_that_landed_but_reported_failure_is_ours(
    bench: Bench, monkeypatch: pytest.MonkeyPatch
) -> None:
    real, calls = hc.push, []

    def lying(jobs: Path) -> bool:
        calls.append(real(jobs))
        return len(calls) > 1 and calls[-1]

    monkeypatch.setattr(hc, "push", lying)
    assert bench.morning(1) == 0
    assert len(bench.submissions()) == 1


def test_a_branch_that_cannot_be_reached_submits_nothing(
    bench: Bench, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(hc, "push", lambda jobs: False)
    assert bench.morning(1) == 1
    assert bench.submissions() == []


# --- a new machine every day ---------------------------------------------------------------------


def test_scores_come_back_the_next_morning_and_stay_sealed(bench: Bench) -> None:
    assert [bench.morning(d) for d in (1, 2, 3)] == [0, 0, 0]
    sealed = bench.root / "runner-3" / "sealed"
    assert {p.name for p in sealed.iterdir()} == {"2026-12-29", "2026-12-30", "report.json"}
    assert (sealed / "2026-12-29" / "results.json").read_text() == "SCORE-2026-12-29"
    assert "SCORE" not in bench.everything()


def test_the_next_machine_reads_the_bytes_that_were_written(bench: Bench) -> None:
    """The routine hashes what it sealed. A rehearsal's day 3 refused day 1's job over this."""
    bench.morning(1)
    path = bench.runner(2).jobs_dir / FIRST.isoformat() / "submission.json"
    assert path.read_bytes() == b"{\n}\n"


@pytest.mark.parametrize("scored_with", ["operations.json"])
def test_an_outcome_and_its_scores_arrive_in_one_commit(bench: Bench, scored_with: str) -> None:
    bench.morning(1)
    bench.morning(2)
    for commit in git(bench.remote, "rev-list", hc.DATA_BRANCH).split():
        names = bench.names(commit)
        if f"2026-12-29/{scored_with}" in names:
            assert "sealed-bundles/2026-12-30.bin" in names


@pytest.mark.parametrize("dies_after", ["submission.json", "job_id.txt"])
def test_a_machine_that_dies_leaves_what_the_next_one_needs(
    bench: Bench, monkeypatch: pytest.MonkeyPatch, dies_after: str
) -> None:
    if dies_after == "submission.json":
        bench.mode("submission")
    with monkeypatch.context() as patch:

        def dead(*_: object) -> bool:
            raise SystemExit("the runner is gone")

        patch.setattr(hc, "finish", dead)
        with pytest.raises(SystemExit):
            bench.morning(1)
    assert f"2026-12-29/{dies_after}" in bench.names()
    bench.mode("")
    assert bench.morning(2) == 0
    scored = "2026-12-29/operations.json" in bench.names()
    assert scored == (dies_after == "job_id.txt")
    assert bench.submissions() == ["2026-12-29", "2026-12-30"]


def test_an_unreadable_bundle_ends_red_but_does_not_stop_the_job(bench: Bench) -> None:
    bench.morning(1)
    bench.morning(2)
    cloud = bench.runner(3)
    path = cloud.jobs_dir / "sealed-bundles" / "2026-12-29.bin"
    path.write_bytes(path.read_bytes()[:-9] + b"tampered!")
    git(cloud.jobs_dir, "-c", "user.name=t", "-c", "user.email=t@localhost", "commit", "-qam", "x")
    git(cloud.jobs_dir, "push", "-q")
    assert bench.go(cloud) == 1
    assert len(bench.submissions()) == 3
    assert (cloud.sealed_dir / "2026-12-29" / "results.json").exists(), "day 2's bundle covers it"


def test_another_key_reads_nothing(bench: Bench) -> None:
    bench.morning(1)
    cloud = bench.runner(2)
    assert hc.restore(cloud.jobs_dir, cloud.sealed_dir, Fernet.generate_key()) == ["2026-12-29.bin"]


def test_a_days_second_bundle_is_read_after_its_first(tmp_path: Path) -> None:
    jobs, sealed = tmp_path / "jobs", tmp_path / "sealed"
    (jobs / "sealed-bundles").mkdir(parents=True)
    sealed.mkdir()
    for name in ("2027-01-11.bin", "2027-01-12.bin", "2027-01-12.2.bin"):
        (sealed / "report.json").write_text(name)
        (jobs / "sealed-bundles" / name).write_bytes(hc.seal(sealed, KEY))
    back = tmp_path / "back"
    assert hc.restore(jobs, back, KEY) == []
    assert (back / "report.json").read_text() == "2027-01-12.2.bin"


def test_the_unsealed_folder_is_never_committed_before_day_15(bench: Bench) -> None:
    bench.mode("leak")
    assert bench.morning(1) == 1
    assert "SCORE" not in bench.everything()
    assert "2026-12-29/job_id.txt" in bench.names()


# --- day 15 --------------------------------------------------------------------------------------


def test_day_15_opens_the_scores_and_can_be_repeated_after_two_hours(bench: Bench) -> None:
    bench.morning(14)
    assert bench.morning(15) == 0
    assert "sealed/2027-01-11/results.json" in bench.names()
    before = git(bench.remote, "rev-parse", hc.DATA_BRANCH)
    soon = datetime(2027, 1, 12, 5, 0, tzinfo=UTC)
    assert bench.go(bench.runner(15, at=soon)) == 0
    assert git(bench.remote, "rev-parse", hc.DATA_BRANCH) == before
    later = datetime(2027, 1, 12, 5, 46, tzinfo=UTC)
    assert bench.go(bench.runner(15, at=later)) == 0
    assert {"sealed-bundles/2027-01-12.bin", "sealed-bundles/2027-01-12.2.bin"} <= bench.names()


def test_check_only_tries_everything_and_claims_nothing(bench: Bench) -> None:
    bench.morning(1)
    before = git(bench.remote, "rev-parse", hc.DATA_BRANCH)
    assert hc.check_only(bench.runner(2), lambda: True) == 0
    assert hc.check_only(bench.runner(2), lambda: False) == 1
    assert git(bench.remote, "rev-parse", hc.DATA_BRANCH) == before
    assert len(bench.submissions()) == 1


# --- the command line ----------------------------------------------------------------------------


def arguments(tmp_path: Path, *extra: str) -> list[str]:
    given = ["--first-day", "2026-12-29", "--frozen-repo", str(tmp_path), "--controls", "c.json"]
    given += ["--jobs-dir", str(tmp_path / "jobs"), "--work", str(tmp_path / "work")]
    return [*given, "--t1-python", "t1", "--run-id", "1-1", *extra]


def test_a_real_morning_needs_the_frozen_commit_and_both_secrets(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    with pytest.raises(SystemExit):
        hc.main(arguments(tmp_path))
    real = arguments(tmp_path, "--frozen-at", "a" * 40, "--prereg", "p.md")
    monkeypatch.setenv("H125_SEAL_KEY", KEY.decode())
    monkeypatch.delenv("IBM_QUANTUM_TOKEN", raising=False)
    with pytest.raises(SystemExit):
        hc.main(real)
    monkeypatch.setenv("IBM_QUANTUM_TOKEN", "t")
    monkeypatch.setenv("H125_SEAL_KEY", "not a key")
    with pytest.raises(SystemExit):
        hc.main(real)


def test_the_ibm_key_file_is_outside_the_checkouts_and_removed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: list[str] = []

    def fake(cloud: hc.Cloud, **_: object) -> int:
        path = Path(cloud.routine[cloud.routine.index("--env-file") + 1])
        assert path.parent == tmp_path / "work"
        seen.append(path.read_text(encoding="utf-8"))
        assert "tok" not in " ".join(cloud.routine)
        raise RuntimeError("even when the morning fails")

    monkeypatch.setattr(hc, "run_cloud_morning", fake)
    monkeypatch.setenv("IBM_QUANTUM_TOKEN", "tok")
    monkeypatch.setenv("H125_SEAL_KEY", KEY.decode())
    with pytest.raises(RuntimeError):
        hc.main(arguments(tmp_path, "--frozen-at", "a" * 40, "--prereg", "p.md"))
    assert seen == ["IBM_QUANTUM_TOKEN=tok\n"]
    assert list((tmp_path / "work").iterdir()) == []


def test_the_routine_accepts_the_words_a_real_morning_gives_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``run_morning`` is replaced on purpose: with it, this would submit inside the window."""
    given: list[list[str]] = []
    mornings: list[daily.Morning] = []

    def keep(cloud: hc.Cloud, **_: object) -> int:
        given.append(list(cloud.routine))
        return 0

    def stop(morning: daily.Morning, **_: object) -> int:
        mornings.append(morning)
        return 0

    monkeypatch.setattr(hc, "run_cloud_morning", keep)
    monkeypatch.setattr(daily, "run_morning", stop)
    monkeypatch.setenv("IBM_QUANTUM_TOKEN", "tok")
    monkeypatch.setenv("H125_SEAL_KEY", KEY.decode())
    assert hc.main(arguments(tmp_path, "--frozen-at", "a" * 40, "--prereg", "p.md")) == 0
    assert given[0][1] == "scripts/hardware_daily.py"
    assert daily.main(given[0][2:]) == 0
    morning = mornings[0]
    assert (morning.frozen_at, morning.prereg) == ("a" * 40, Path("p.md"))
    assert morning.first_day == FIRST and morning.rehearsal is None
    assert not morning.commit_data and not morning.push_data
    assert morning.env_file == tmp_path / "work" / "ibm.env"


@pytest.mark.parametrize("extra", [[], ["--frozen-at", "a" * 40, "--prereg", "p.md"]])
def test_what_the_check_is_asked(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, extra: list[str]
) -> None:
    asked: list[list[str]] = []

    def fake(command: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        asked.append(command)
        env = kwargs["env"]
        assert isinstance(env, dict) and not set(SECRETS) & set(env)
        return subprocess.CompletedProcess(command, 0)

    monkeypatch.setenv("IBM_QUANTUM_TOKEN", "tok")
    monkeypatch.setenv("H125_SEAL_KEY", KEY.decode())
    monkeypatch.setattr(hc, "check_only", lambda cloud, check: 0 if check() else 1)
    monkeypatch.setattr(subprocess, "run", fake)
    assert hc.main(arguments(tmp_path, "--check-only", *extra)) == 0
    assert "--needed" not in asked[0]
    parser_given = [w for w in asked[0] if w.startswith("--")]
    assert ("--first-day" in parser_given) == bool(extra)
