"""Check the machine, the freeze and the account before job 1 of #125. Submits nothing.

    python <this file> <every argument the scheduled task passes to hardware_daily.py>

Run from the clone's root with ``PYTHONPATH=".;src"``. It never calls ``build``, which submits
inside the window and writes ``missed.json`` for the day after it. ``--no-account`` skips the checks
that need the key. Prints one line per check; exits 1 if any fails. The token is removed from every
message.
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from collections.abc import Callable, Sequence
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

import numpy as np
from dotenv import dotenv_values
from scripts.hardware_submit import (
    ARCHIVE_REF,
    BACKEND,
    REP_DELAY_S,
    _fetch_archive,
    check_frozen,
    check_rep_delay,
    ibm_device,
    refuse_sealed_inside,
)
from scripts.hardware_test_predictors import _live_record, load_controls

DATA_BRANCH = "data/hardware-125"
NEEDED_S = 366  # 14 jobs at the design's 25 s ceiling, and about 16 s for the two T1 checks
T1_VERSION = "0.14.2"


class CheckError(RuntimeError):
    """A check that did not hold."""


def git(folder: Path, *args: str) -> str:
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "never"}
    done = subprocess.run(
        ["git", "-C", str(folder), *args],
        capture_output=True,
        encoding="utf-8",
        env=env,
        timeout=120,
    )
    if done.returncode != 0:
        raise CheckError(f"git {args[0]}: {done.stderr.strip()[-200:]}")
    return done.stdout.strip()


def header_values(text: str) -> date:
    """The declared first day. Only the header counts: amendment 22 quotes the status too."""
    header = text.split("\n## 1.", 1)[0]
    if "**Status**: **Frozen**" not in header or "DRAFT" in header:
        raise CheckError("the header's own status line does not read Frozen")
    days = re.findall(r"\*\*First day\*\*: `(\d{4}-\d{2}-\d{2})`", header)
    if len(days) != 1:
        raise CheckError("the header does not declare one first day")
    return date.fromisoformat(days[0])


def check_guard(args: argparse.Namespace) -> str:
    if not re.fullmatch(r"[0-9a-f]{40}", args.frozen_at):
        raise CheckError("--frozen-at must be the full 40-character commit")
    _, digest = load_controls(args.controls, backend=BACKEND)
    check_frozen(args.repo, args.frozen_at, args.prereg, digest)
    return f"HEAD is the frozen commit, clean, controls {digest[:12]}"


def check_first_day(args: argparse.Namespace) -> str:
    declared = header_values((args.repo / args.prereg).read_text(encoding="utf-8"))
    if declared != args.first_day:
        raise CheckError(f"the task says {args.first_day}, the pre-registration {declared}")
    if datetime.now(UTC).date() > declared:
        raise CheckError(f"the first day, {declared}, is past")
    return f"{declared}, as declared"


def check_folders(args: argparse.Namespace) -> str:
    refuse_sealed_inside(args.sealed_dir, args.jobs_dir, args.repo)
    if not (args.commit_data and args.push_data):
        raise CheckError("the task needs --commit-data and --push-data")
    if git(args.jobs_dir, "branch", "--show-current") != DATA_BRANCH:
        raise CheckError(f"{args.jobs_dir} is not on {DATA_BRANCH}")
    if git(args.jobs_dir, "status", "--porcelain"):
        raise CheckError(f"{args.jobs_dir} is not clean")
    git(args.jobs_dir, "config", "user.name")
    git(args.jobs_dir, "config", "user.email")
    git(args.jobs_dir, "push", "--dry-run")
    left = [p.name for p in args.jobs_dir.iterdir() if p.name != ".git"]
    if left:
        raise CheckError(f"{args.jobs_dir} already holds {left[:3]}")
    return f"empty, on {DATA_BRANCH}, a dry push needs no password"


def check_t1_environment(args: argparse.Namespace) -> str:
    code = "import qiskit_experiments as q; print(q.__version__)"
    done = subprocess.run([args.t1_python, "-c", code], capture_output=True, encoding="utf-8")
    if done.stdout.strip() != T1_VERSION:
        raise CheckError(f"qiskit-experiments {done.stdout.strip() or 'missing'}, not {T1_VERSION}")
    return T1_VERSION


def check_archive(args: argparse.Namespace) -> str:
    _fetch_archive(args.repo)
    stamp = int(git(args.repo, "log", "-1", "--format=%ct", ARCHIVE_REF))
    age = datetime.now(UTC) - datetime.fromtimestamp(stamp, UTC)
    if age > timedelta(hours=26):
        raise CheckError(f"the newest archive commit is {age} old")
    return f"newest commit {age.total_seconds() / 3600:.1f} h old"


def _complete(document: dict[str, Any], qubits: Sequence[int]) -> None:
    values = _live_record(document, datetime.now(UTC), BACKEND).values
    missing = [q for q in qubits if q >= len(values) or not np.isfinite(values[q]).all()]
    if missing:
        raise CheckError(f"no complete values for control qubits {missing}")


def check_account(args: argparse.Namespace, factory: Callable[..., Any] | None) -> list[str]:
    """Connect as the morning does, and read; nothing here creates a job."""
    made: list[Any] = []

    def recording(**kwargs: Any) -> Any:
        if factory is None:
            from qiskit_ibm_runtime import QiskitRuntimeService

            made.append(QiskitRuntimeService(**kwargs))
        else:
            made.append(factory(**kwargs))
        return made[-1]

    device = ibm_device(args.env_file, service_factory=recording)
    controls = [
        int(c["qubit"]) for c in load_controls(args.controls, backend=BACKEND)[0]["controls"]
    ]
    status = device.backend.status()
    if not status.operational:
        raise CheckError(f"{BACKEND} is not operational: {status.status_msg}")
    check_rep_delay(REP_DELAY_S, device.rep_delay_range())
    lines = [f"{BACKEND} {status.status_msg}, {status.pending_jobs} jobs waiting"]
    _complete(device.capture(), controls)
    lines.append("live capture parses, complete for the controls")
    past = device.properties_at(datetime.now(UTC) - timedelta(hours=24))
    if past is None:
        raise CheckError("IBM returned nothing for 24 hours ago")
    _complete(past, controls)
    lines.append(f"past-time read parses: {past.get('last_update_date')}")
    usage = made[-1].usage()
    left = usage.get("usage_remaining_seconds")
    if left is None:
        lines.append(f"READ BY EYE, at least {NEEDED_S} s must be left: {usage}")
    elif left < NEEDED_S:
        raise CheckError(f"{left} s of QPU time left, {NEEDED_S} needed")
    else:
        lines.append(f"{left} s of QPU time left, {NEEDED_S} needed")
    return lines


def main(argv: Sequence[str] | None = None, *, factory: Callable[..., Any] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--first-day", type=date.fromisoformat, required=True)
    for name in ("--jobs-dir", "--controls", "--prereg", "--sealed-dir"):
        parser.add_argument(name, type=Path, required=True)
    parser.add_argument("--frozen-at", required=True)
    parser.add_argument("--t1-python", required=True)
    parser.add_argument("--repo", type=Path, default=Path("."))
    parser.add_argument("--env-file", type=Path, default=Path(".env"))
    parser.add_argument("--commit-data", action="store_true")
    parser.add_argument("--push-data", action="store_true")
    parser.add_argument("--no-account", action="store_true")
    args = parser.parse_args(argv)
    secret = dotenv_values(args.env_file).get("IBM_QUANTUM_TOKEN") or ""

    checks: list[tuple[str, Callable[[], str | list[str]]]] = [
        ("guard", lambda: check_guard(args)),
        ("first day", lambda: check_first_day(args)),
        ("folders", lambda: check_folders(args)),
        ("T1 environment", lambda: check_t1_environment(args)),
        ("archive", lambda: check_archive(args)),
    ]
    if not args.no_account:
        checks.append(("account", lambda: check_account(args, factory)))
    failed = 0
    for name, run in checks:
        try:
            found = run()
            text = "\n".join(
                f"ok    {name}: {x}" for x in ([found] if isinstance(found, str) else found)
            )
        except Exception as exc:  # every check must be reported, whatever breaks
            failed += 1
            text = f"FAIL  {name}: {type(exc).__name__}: {exc}"
        print(text.replace(secret, "[token]") if secret else text)
    print(f"{failed} failed" + (", account not checked" if args.no_account else ""))
    return int(failed > 0)


if __name__ == "__main__":
    sys.exit(main())
