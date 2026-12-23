"""One morning of the #125 run on a machine that is new every day (a GitHub-hosted runner).

    python scripts/hardware_cloud.py --first-day 2026-MM-DD --frozen-repo <the freeze> \\
        --frozen-at <sha> --prereg <path> --controls <path> --t1-python <interpreter> \\
        --jobs-dir <checkout of data/hardware-125> --work <empty folder> --run-id <run>-<attempt>

``IBM_QUANTUM_TOKEN`` and ``H125_SEAL_KEY`` come from the environment. This script decides nothing
that the pre-registration fixes: the frozen commit's own ``hardware_daily.py`` does the morning.
Around it, this script does what one permanent machine would have given for free:

- **One submission a day.** A morning is *claimed* by pushing ``claims/<day>.json`` to the data
  branch. Git accepts that push from one run only, so any number of runs may be asked for. The claim
  is taken when the window opens, after a check that costs nothing. A morning that dies after its
  claim is a failed day (amendment 18). Day 15 submits nothing and may be claimed again later.
- **State.** The sealed folder (scores, counts, fits) travels on the public branch encrypted, one
  bundle a morning, each holding all of it. An outcome and its scores are pushed in one commit.
- **Early pushes.** Today's folder is pushed when ``submission.json`` appears, which the operator's
  look-up needs, and when ``job_id.txt`` does, which the next machine needs to score the job.

Exits 0 when the morning is good or belongs to another run, 1 otherwise.
"""

from __future__ import annotations

import argparse
import contextlib
import io
import json
import os
import subprocess
import sys
import tarfile
import time as clock
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path
from typing import Any

from cryptography.fernet import Fernet, InvalidToken

__all__ = ["Cloud", "main", "run_cloud_morning"]

DATA_BRANCH = "data/hardware-125"
N_JOBS = 14
WINDOW_OPENS = time(3, 45, tzinfo=UTC)
LONGEST_WAIT = timedelta(minutes=75)
# The workflow's own time limit is the same, so a second claim never meets a run still at work.
CLAIM_AGAIN_AFTER = timedelta(hours=2)
ROUTINE_LIMIT_S = 80 * 60
PUSH_TRIES = 5
POLL_S = 0.25
BACKOFF_S = 2.0
MARKERS = ("submission.json", "job_id.txt")
SECRETS = ("IBM_QUANTUM_TOKEN", "H125_SEAL_KEY")
BUNDLES = "sealed-bundles"
# The routine checks the hashes of what it wrote on an earlier day, so git must not touch line ends.
ATTRIBUTES = "* -text\n"
AUTHOR = (
    "-c",
    "user.name=github-actions[bot]",
    "-c",
    "user.email=41898282+github-actions[bot]@users.noreply.github.com",
)

CHECK = Path(__file__).resolve().parent / "hardware_cloud_check.py"


@dataclass(frozen=True)
class Cloud:
    first_day: date
    jobs_dir: Path
    sealed_dir: Path
    run_id: str
    seal_key: bytes
    routine: Sequence[str]
    routine_dir: Path


# --- the data branch -----------------------------------------------------------------------------


def git(jobs: Path, *args: str) -> subprocess.CompletedProcess[str]:
    """Run git in the data branch's checkout. Never raises: the caller reads the return code."""
    command = ["git", "-C", str(jobs), *AUTHOR, *args]
    try:
        done = subprocess.run(command, capture_output=True, text=True, timeout=120)
    except subprocess.TimeoutExpired:
        done = subprocess.CompletedProcess(command, 124, "", "timed out")
    if done.returncode != 0 and done.stderr.strip():
        print(f"git {args[0]}: exit {done.returncode}: {done.stderr.strip()[-300:]}")
    return done


def push(jobs: Path) -> bool:
    return git(jobs, "push", "-q", "origin", f"HEAD:refs/heads/{DATA_BRANCH}").returncode == 0


def fetch(jobs: Path) -> bool:
    return git(jobs, "fetch", "-q", "origin", f"refs/heads/{DATA_BRANCH}").returncode == 0


def publish(jobs: Path, message: str, paths: Sequence[str]) -> bool:
    """Commit ``paths`` and push, on top of whatever reached the branch meanwhile."""
    if git(jobs, "add", "-A", "--", *paths).returncode != 0:
        return False
    if git(jobs, "diff", "--cached", "--quiet").returncode == 0:
        return True
    if git(jobs, "commit", "-q", "-m", message).returncode != 0:
        return False
    for attempt in range(PUSH_TRIES):
        if push(jobs):
            return True
        clock.sleep(BACKOFF_S * attempt)
        if not fetch(jobs):
            continue
        if git(jobs, "merge-base", "--is-ancestor", "HEAD", "FETCH_HEAD").returncode == 0:
            return True  # it had landed
        if git(jobs, "rebase", "-q", "--autostash", "FETCH_HEAD").returncode != 0:
            git(jobs, "rebase", "--abort")
            return False
    return False


def take_claim(cloud: Cloud, day: date, now: Callable[[], datetime]) -> bool | None:
    """True: the morning is ours. False: another run has it. None: the branch was not reached."""
    jobs = cloud.jobs_dir
    path = jobs / "claims" / f"{day.isoformat()}.json"
    repeatable = day == cloud.first_day + timedelta(days=N_JOBS)
    for attempt in range(PUSH_TRIES + 1):
        # The branch is read first on every turn, so a push that landed but reported a failure is
        # recognised, and an earlier try of ours never stays behind as a local commit.
        clock.sleep(BACKOFF_S * attempt)
        if not fetch(jobs) or git(jobs, "reset", "-q", "--hard", "FETCH_HEAD").returncode != 0:
            continue
        claims: list[dict[str, str]] = []
        if path.exists():
            claims = json.loads(path.read_text(encoding="utf-8"))
        if claims:
            last = claims[-1]
            if last["run"] == cloud.run_id:
                return True
            if not repeatable or now() - datetime.fromisoformat(last["at"]) < CLAIM_AGAIN_AFTER:
                print(f"{day} is claimed by run {last['run']} at {last['at']}: nothing to do")
                return False
        if attempt == PUSH_TRIES:
            break
        claims.append({"run": cloud.run_id, "at": now().isoformat()})
        path.parent.mkdir(exist_ok=True)
        path.write_text(json.dumps(claims, indent=2) + "\n", encoding="utf-8", newline="\n")
        (jobs / ".gitattributes").write_text(ATTRIBUTES, encoding="utf-8", newline="\n")
        git(jobs, "add", "--", ".gitattributes", "claims")
        git(jobs, "commit", "-q", "-m", f"claim(issue-125): {day.isoformat()}")
        if push(jobs):
            return True
    return None


# --- the sealed folder ---------------------------------------------------------------------------


def seal(sealed_dir: Path, key: bytes) -> bytes:
    """The whole sealed folder, packed and encrypted. Fernet also detects any later change."""
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as tar:
        tar.add(sealed_dir, arcname=".")
    return Fernet(key).encrypt(buffer.getvalue())


def bundle_order(path: Path) -> tuple[str, int]:
    """By day, then by number: as names, a day's second bundle sorts before its first."""
    day, _, number = path.name.removesuffix(".bin").partition(".")
    return day, int(number or 1)


def restore(jobs: Path, sealed_dir: Path, key: bytes) -> list[str]:
    """Unpack every bundle, oldest first. Returns the names of those that cannot be read."""
    sealed_dir.mkdir(parents=True, exist_ok=True)
    unreadable = []
    for path in sorted((jobs / BUNDLES).glob("*.bin"), key=bundle_order):
        try:
            packed = Fernet(key).decrypt(path.read_bytes())
            with tarfile.open(fileobj=io.BytesIO(packed), mode="r:gz") as tar:
                tar.extractall(sealed_dir, filter="data")
        except (InvalidToken, tarfile.TarError, OSError) as exc:
            print(f"bundle {path.name} cannot be read: {type(exc).__name__}")
            unreadable.append(path.name)
    return unreadable


# --- the morning ---------------------------------------------------------------------------------


def run_routine(cloud: Cloud, day: date) -> bool:
    """The frozen routine, with today's folder pushed as each marker appears in it."""
    env = {k: v for k, v in os.environ.items() if k not in SECRETS}
    env["PYTHONPATH"] = os.pathsep.join((".", "src"))
    today = cloud.jobs_dir / day.isoformat()
    waiting, good = list(MARKERS), True
    process = subprocess.Popen(list(cloud.routine), cwd=cloud.routine_dir, env=env)
    ends = clock.monotonic() + ROUTINE_LIMIT_S
    running = True
    while running:
        running = process.poll() is None
        if running and clock.monotonic() > ends:
            print(f"the routine passed {ROUTINE_LIMIT_S} s and is stopped")
            process.kill()
            process.wait()
            good = running = False
        for name in [n for n in waiting if (today / n).exists()]:
            waiting.remove(name)
            message = f"data(issue-125): {day.isoformat()}, {name}"
            good = publish(cloud.jobs_dir, message, [day.isoformat()]) and good
        if running:
            clock.sleep(POLL_S)
    print(f"routine exit {process.returncode}")
    return good and process.returncode == 0


def finish(cloud: Cloud, day: date) -> bool:
    """One commit with the day's outputs, the outcomes of the jobs scored, and the new bundle."""
    jobs = cloud.jobs_dir
    if day < cloud.first_day + timedelta(days=N_JOBS) and (jobs / "sealed").exists():
        print("refused: the unsealed folder is in the jobs folder before day 15")
        return False
    if any(p.is_file() for p in cloud.sealed_dir.rglob("*")):
        (jobs / BUNDLES).mkdir(exist_ok=True)
        path, number = jobs / BUNDLES / f"{day.isoformat()}.bin", 1
        while path.exists():
            number += 1
            path = path.with_name(f"{day.isoformat()}.{number}.bin")
        path.write_bytes(seal(cloud.sealed_dir, cloud.seal_key))
    return publish(jobs, f"data(issue-125): morning of {day.isoformat()}", ["."])


def run_cloud_morning(
    cloud: Cloud,
    *,
    now: Callable[[], datetime],
    sleep: Callable[[float], None],
    check: Callable[[], bool],
) -> int:
    started = now()
    day = started.date()
    number = (day - cloud.first_day).days + 1
    if not 1 <= number <= N_JOBS + 1:
        print(f"{day} is day {number} of a run of {N_JOBS}: nothing to do")
        return 0
    if datetime.combine(day, WINDOW_OPENS) - started > LONGEST_WAIT:
        print(f"{started} is too early for {day}: nothing claimed")
        return 1
    if not check():
        print("the check failed: nothing claimed, the next request may try again")
        return 1
    wait = (datetime.combine(day, WINDOW_OPENS) - now()).total_seconds()
    if wait > 0:
        sleep(wait)
    claimed = take_claim(cloud, day, now)
    if claimed is None:
        print("the data branch was not reached: nothing submitted")
        return 1
    if not claimed:
        return 0
    unreadable = restore(cloud.jobs_dir, cloud.sealed_dir, cloud.seal_key)
    good = run_routine(cloud, day)
    good = finish(cloud, day) and good
    return 0 if good and not unreadable else 1


def check_only(cloud: Cloud, check: Callable[[], bool]) -> int:
    """Everything a morning needs, tried without a claim: the freeze, the device, branch and key."""
    jobs = cloud.jobs_dir
    ref = f"HEAD:refs/heads/{DATA_BRANCH}"
    found = {
        "the freeze and the device": check(),
        "a push to the data branch": git(jobs, "push", "--dry-run", "origin", ref).returncode == 0,
        "the bundles so far": not restore(jobs, cloud.sealed_dir, cloud.seal_key),
    }
    for name, good in found.items():
        print(f"{'ok  ' if good else 'FAIL'}  {name}")
    return 0 if all(found.values()) else 1


def _parse_at(value: str) -> datetime:
    stamp = datetime.fromisoformat(value)
    if stamp.tzinfo is None:
        raise argparse.ArgumentTypeError("the time must carry a zone")
    return stamp.astimezone(UTC)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--first-day", type=date.fromisoformat, required=True)
    parser.add_argument("--frozen-repo", type=Path, required=True)
    parser.add_argument("--controls", required=True, help="relative to the frozen checkout")
    parser.add_argument("--t1-python", required=True)
    parser.add_argument("--jobs-dir", type=Path, required=True)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--frozen-at", default=None)
    parser.add_argument("--prereg", default=None)
    parser.add_argument("--check-only", action="store_true", help="claim nothing, submit nothing")
    parser.add_argument("--at", type=_parse_at, default=None, help="rehearsal")
    parser.add_argument("--local-live", default=None, help="rehearsal")
    parser.add_argument("--local-execute-at", default=None, help="rehearsal")
    parser.add_argument("--ref", default=None, help="rehearsal")
    args = parser.parse_args(argv)

    flags = {
        "--at": args.at.isoformat() if args.at else None,
        "--local-live": args.local_live,
        "--local-execute-at": args.local_execute_at,
        "--ref": args.ref,
    }
    rehearsal = [word for name, value in flags.items() if value for word in (name, value)]
    if rehearsal and None in flags.values():
        parser.error("a rehearsal needs --at, --local-live, --local-execute-at and --ref together")
    if bool(args.frozen_at) != bool(args.prereg):
        parser.error("--frozen-at and --prereg go together")
    if not rehearsal and not args.check_only and not args.frozen_at:
        parser.error("a real morning needs --frozen-at and --prereg")
    key = os.environ.get("H125_SEAL_KEY", "").strip().encode()
    try:
        Fernet(key)
    except ValueError:
        parser.error("H125_SEAL_KEY is missing or is not a Fernet key")
    token = os.environ.get("IBM_QUANTUM_TOKEN", "").strip()
    if not rehearsal and not token:
        parser.error("IBM_QUANTUM_TOKEN is missing")

    work = args.work.resolve()
    work.mkdir(parents=True, exist_ok=True)
    env_file = work / "ibm.env"
    routine = [sys.executable, "scripts/hardware_daily.py"]
    routine += ["--first-day", args.first_day.isoformat(), "--repo", "."]
    routine += ["--jobs-dir", str(args.jobs_dir.resolve()), "--sealed-dir", str(work / "sealed")]
    routine += ["--controls", args.controls, "--t1-python", args.t1_python]
    routine += ["--env-file", str(env_file)]
    routine += rehearsal
    if args.frozen_at:
        routine += ["--frozen-at", args.frozen_at, "--prereg", args.prereg]
    cloud = Cloud(
        first_day=args.first_day,
        jobs_dir=args.jobs_dir.resolve(),
        sealed_dir=work / "sealed",
        run_id=args.run_id,
        seal_key=key,
        routine=routine,
        routine_dir=args.frozen_repo.resolve(),
    )

    def check() -> bool:
        if rehearsal:
            return True
        command = [sys.executable, str(CHECK), "--controls", args.controls]
        command += ["--env-file", str(env_file)]
        if args.frozen_at:
            command += ["--first-day", args.first_day.isoformat()]
            command += ["--frozen-at", args.frozen_at, "--prereg", args.prereg]
        if not args.check_only:
            command += ["--needed"]
        env: dict[str, Any] = {k: v for k, v in os.environ.items() if k not in SECRETS}
        env["PYTHONPATH"] = os.pathsep.join((".", "src"))
        try:
            done = subprocess.run(
                [*command, str(env_file), args.first_day.isoformat()],
                cwd=cloud.routine_dir,
                env=env,
                timeout=300,
            )
        except subprocess.TimeoutExpired:
            return False
        return done.returncode == 0

    try:
        if not rehearsal:
            env_file.touch(mode=0o600)
            env_file.write_text(f"IBM_QUANTUM_TOKEN={token}\n", encoding="utf-8", newline="\n")
        if args.check_only:
            return check_only(cloud, check)
        if rehearsal:
            return run_cloud_morning(cloud, now=lambda: args.at, sleep=lambda _: None, check=check)
        return run_cloud_morning(
            cloud, now=lambda: datetime.now(UTC), sleep=clock.sleep, check=check
        )
    finally:
        with contextlib.suppress(FileNotFoundError):
            env_file.unlink()


if __name__ == "__main__":
    raise SystemExit(main())
