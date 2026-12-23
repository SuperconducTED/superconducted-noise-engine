"""The operator's look-up after a submit that dies (#125, amendment 41).

    python scripts/hardware_lookup.py --day-dir <jobs>/<YYYY-MM-DD> [--t1-check] [--cancel-waiting]

**When.** A morning's ``build`` writes ``submission.json`` before ``device.submit`` and
``job_id.txt`` after it (a ``T1`` check: ``t1-sealed.json``, then ``t1-job_id.txt``). A process
that dies between the two leaves a failed day, and a job carrying the day's tag may exist on
IBM's service. Before the next morning's routine the operator looks it up: a job still waiting
is cancelled, a job that ran is left as it is and its results are never fetched. With more than
one job carrying the tag, the same rule holds for each (the lead's answer of 2026-12-11).

**What it reads.** Only the day's folder decides. The tag comes from the record the morning wrote
before its submit, never from the operator's typing. ``--cancel-waiting`` is refused unless that
folder shows a dead submit. Listing alone is allowed on any day with a record, since it changes
nothing; on a day whose id is on disk the id is printed beside the list.

**What it writes.** Nothing. Amendment 41: "Nothing is written into the day's folder." The
operator posts the whole printed output in a comment on issue #125 the same morning.

**Exit codes.** 0 one job found (cancelled when waiting and asked to, otherwise left); 2 refused,
including a cancel the service refused, after every job has been tried; 4 none found, which is
not proof, as the filters run on the service; 5 more than one found, each settled as one would
be when asked to.

The plan and its criteria: ``docs/implementations/2026-12-11-issue-125-dead-submit-lookup.md``.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path
from typing import Any

from qiskit_ibm_runtime import QiskitRuntimeService
from qiskit_ibm_runtime.exceptions import IBMRuntimeError

from scripts.hardware_submit import (
    BACKEND,
    EXIT_REFUSED,
    WAITING,
    IbmDevice,
    RefusedError,
    _read_json,
    check_submit_unconfirmed,
    ibm_device,
    submit_unconfirmed,
)

EXIT_NONE_FOUND = 4
EXIT_MORE_THAN_ONE = 5
MAIN_PREFIX = "issue-125-job-"
CHECK_PREFIX = "issue-125-t1-"


@dataclass(frozen=True)
class Lookup:
    """What the day's folder says to look for, read before any network."""

    tag: str
    created_after: datetime
    dead_submit: bool
    id_file: str
    id_on_disk: str | None


def read_lookup(day_dir: Path, *, t1_check: bool) -> Lookup:
    """The tag, the earliest creation time and whether the submit died, from the folder alone.

    Raises ``RefusedError`` for a folder not named by a date, a missing record, or a record that
    does not carry exactly one of our tags.
    """
    try:
        day = date.fromisoformat(day_dir.name)
    except ValueError as exc:
        raise RefusedError(f"{day_dir.name} is not a day's folder (YYYY-MM-DD)") from exc
    record, prefix, id_file = (
        ("t1-sealed.json", CHECK_PREFIX, "t1-job_id.txt")
        if t1_check
        else ("submission.json", MAIN_PREFIX, "job_id.txt")
    )
    if not (day_dir / record).exists():
        raise RefusedError(f"{day_dir} has no {record}: no tag to look for")
    tags = _read_json(day_dir / record).get("options", {}).get("environment", {}).get("job_tags")
    if not isinstance(tags, list) or len(tags) != 1:
        raise RefusedError(f"{record} carries {tags!r}, not exactly one tag")
    tag = str(tags[0])
    if not tag.startswith(prefix):
        raise RefusedError(f"{record}'s tag {tag!r} does not begin {prefix!r}")
    if t1_check:
        dead = check_submit_unconfirmed(day_dir)
    else:
        dead = submit_unconfirmed(day_dir) and not (day_dir / "missed.json").exists()
    id_path = day_dir / id_file
    on_disk = id_path.read_text(encoding="utf-8").strip() if id_path.exists() else None
    # A day of margin for a laptop clock that is wrong: a tag names one job number, used on one
    # day of the run, so the margin cannot reach another day's job.
    created_after = datetime.combine(day - timedelta(days=1), time(0, 0), tzinfo=UTC)
    return Lookup(tag, created_after, dead, id_file, on_disk)


def refuse_cancel(day_dir: Path, lookup: Lookup) -> None:
    """A cancel only where the folder shows a dead submit, and never on a day recorded missed."""
    if (day_dir / "missed.json").exists():
        raise RefusedError(
            f"{day_dir.name} was recorded missed before its submit: no job was sent, none to cancel"
        )
    if not lookup.dead_submit:
        raise RefusedError(
            f"{day_dir.name}'s folder shows no dead submit ({lookup.id_file}: "
            f"{lookup.id_on_disk or 'absent'}): nothing may be cancelled from here"
        )


def connect(
    env_file: Path, service_factory: Callable[..., Any] = QiskitRuntimeService
) -> tuple[IbmDevice, Any]:
    """The morning's own connection (``ibm_device``), and the service object it made."""
    services: list[Any] = []

    def keep(**kwargs: Any) -> Any:
        service = service_factory(**kwargs)
        services.append(service)
        return service

    device = ibm_device(env_file, service_factory=keep)
    return device, services[0]


def tagged_jobs(service: Any, tag: str, created_after: datetime) -> list[Any]:
    """Every job on the run's backend that carries ``tag``; one without it is refused."""
    jobs = list(
        service.jobs(job_tags=[tag], backend_name=BACKEND, created_after=created_after, limit=None)
    )
    for job in jobs:
        # The library takes a job's tags from the response, which may leave them out (None).
        if tag not in (job.tags or []):
            raise RefusedError(
                f"the service returned {job.job_id()} without the tag {tag}: "
                "look at IBM's web list by hand"
            )
    return jobs


def describe(job: Any) -> str:
    """One line per job: id, status, creation time in UTC, tags, and the whole usage entry."""
    created = job.creation_date
    when = created.astimezone(UTC).isoformat() if created is not None else "unknown"
    usage = job.metrics().get("usage")
    return (
        f"job {job.job_id()}  status {job.status()}  created {when}  tags {','.join(job.tags)}  "
        f"usage {json.dumps(usage, sort_keys=True)}"
    )


def settle(device: IbmDevice, job_id: str) -> str | None:
    """Amendment 41 for one job: cancel it if still waiting, otherwise leave it as it is.

    The status is read again here, since the job may have started since it was listed. Returns the
    service's refusal of a cancel, or ``None``.
    """
    status = device.status(job_id)
    if status not in WAITING:
        print(f"left {job_id} as it is: {status}")
        return None
    try:
        device.cancel(job_id)
    except IBMRuntimeError as exc:
        return f"the service refused to cancel {job_id}: {exc}"
    print(f"cancelled {job_id}; status now {device.status(job_id)}")
    return None


def run_lookup(
    day_dir: Path,
    *,
    t1_check: bool,
    cancel_waiting: bool,
    env_file: Path,
    service_factory: Callable[..., Any] = QiskitRuntimeService,
) -> int:
    """Read the folder, look the tag up, act as amendment 41 says; returns the exit code."""
    lookup = read_lookup(day_dir, t1_check=t1_check)
    if cancel_waiting:
        refuse_cancel(day_dir, lookup)
    device, service = connect(env_file, service_factory)
    jobs = tagged_jobs(service, lookup.tag, lookup.created_after)
    print(f"tag {lookup.tag}  on {BACKEND}  created after {lookup.created_after.isoformat()}")
    if lookup.id_on_disk is not None:
        print(f"{lookup.id_file}: {lookup.id_on_disk}")
    for job in jobs:
        print(describe(job))
    if not jobs:
        print(
            "none found, which is not proof: the filters run on the service. "
            f"Look once at IBM's web list for {lookup.tag}."
        )
        return EXIT_NONE_FOUND
    if len(jobs) > 1:
        print(
            f"{len(jobs)} jobs carry {lookup.tag}: more than one submit for one day; "
            "post this output on #125 and say so."
        )
    refusals: list[str] = []
    if cancel_waiting:
        for job in jobs:
            refusal = settle(device, job.job_id())
            if refusal is not None:
                refusals.append(refusal)
    if refusals:
        raise RefusedError("; ".join(refusals))
    return EXIT_MORE_THAN_ONE if len(jobs) > 1 else 0


def main(
    argv: Sequence[str] | None = None,
    *,
    service_factory: Callable[..., Any] = QiskitRuntimeService,
) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--day-dir", type=Path, required=True, help="<jobs>/<YYYY-MM-DD>")
    parser.add_argument("--t1-check", action="store_true", help="the day's T1 check's job")
    parser.add_argument("--env-file", type=Path, default=Path(".env"))
    parser.add_argument(
        "--cancel-waiting", action="store_true", help="cancel each job still waiting"
    )
    args = parser.parse_args(argv)
    try:
        return run_lookup(
            args.day_dir,
            t1_check=args.t1_check,
            cancel_waiting=args.cancel_waiting,
            env_file=args.env_file,
            service_factory=service_factory,
        )
    except RefusedError as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return EXIT_REFUSED


if __name__ == "__main__":
    raise SystemExit(main())
