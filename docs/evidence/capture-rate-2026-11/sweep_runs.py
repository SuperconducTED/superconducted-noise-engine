"""Issue #104, amendment 3: the scheduled sweep runs of the poll workflow, read from their logs.

    python docs/evidence/capture-rate-2026-11/sweep_runs.py --from YYYY-MM-DD --to YYYY-MM-DD
        --out <file> [--repo OWNER/NAME]

Lists the workflow's runs with ``event=schedule`` created in the range (the Actions runs API,
through ``gh api``) and reads each run's log (``gh run view --log``). A run is a scheduled sweep
when its log has the line the workflow prints before a sweep, ``Backfill sweep: <start> .. <end>
every <step>h``. That line is the evidence the run was a sweep, whatever the ledger shows: a sweep
whose 48 h window held one document files one ledger row, like an hourly poll (Baha's review
6043186254 on PR #156; the sweeps of 2026-11-16 and 2026-11-17).

Writes one row per such run that concluded ``success``: the run id, its start and end, and the
logged window and step. A sweep run with another conclusion is printed and not written, so a
failed sweep does not count as one that ran. A run whose log cannot be read is printed, and the
script exits 1 without writing the output file. GitHub keeps logs for 90 days; the file is the
durable copy, and ``sweep_days.py`` and ``capture_lifetimes.py --sweep-runs`` read it.
"""

from __future__ import annotations

import argparse
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path

REPO = "SuperconducTED/superconducted-noise-engine"
WORKFLOW = "calibration-poll.yml"
SWEEP_LINE = re.compile(r"Backfill sweep: (\S+) \.\. (\S+) every ([0-9.]+)h")
HEADER = ("run_id", "run_started_at", "updated_at", "window_start", "window_end", "step_hours")


def sweep_line(log: str) -> tuple[str, str, str] | None:
    """The logged window's start and end and the step, or None when the log has no sweep line."""
    match = SWEEP_LINE.search(log)
    return None if match is None else (match[1], match[2], match[3])


def scheduled_runs(repo: str, first: str, last: str) -> list[list[str]]:
    """Every run of the workflow with ``event=schedule`` created from ``first`` to ``last``.

    The API returns at most 1,000 runs for a query filtered by ``created``, so the range is asked
    a week at a time, and a week that reaches the cap stops the script instead of being cut short.
    """
    jq = ".workflow_runs[] | [.id, .run_started_at, .updated_at, .conclusion] | @tsv"
    start, end = date.fromisoformat(first), date.fromisoformat(last)
    seen: dict[str, list[str]] = {}
    while start <= end:
        stop = min(start + timedelta(days=6), end)
        out = subprocess.run(
            [
                "gh", "api", "-X", "GET", f"repos/{repo}/actions/workflows/{WORKFLOW}/runs",
                "-f", "event=schedule", "-f", f"created={start}..{stop}", "-f", "per_page=100",
                "--paginate", "--jq", jq,
            ],
            capture_output=True, text=True, encoding="utf-8", check=True,
        ).stdout  # fmt: skip
        week = [line.split("\t") for line in out.splitlines() if line.strip()]
        if len(week) >= 1000:
            raise SystemExit(f"{start}..{stop}: {len(week)} runs, the API's cap; narrow the query")
        for run in week:
            seen[run[0]] = run
        start = stop + timedelta(days=1)
    return list(seen.values())


def run_log(repo: str, run_id: str) -> str | None:
    done = subprocess.run(
        ["gh", "run", "view", run_id, "--repo", repo, "--log"],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )  # fmt: skip
    return done.stdout if done.returncode == 0 else None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--from", dest="first", required=True)
    parser.add_argument("--to", dest="last", required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--repo", default=REPO)
    args = parser.parse_args()

    runs = sorted(scheduled_runs(args.repo, args.first, args.last), key=lambda run: run[1])
    with ThreadPoolExecutor(max_workers=6) as pool:
        logs = list(pool.map(lambda run: run_log(args.repo, run[0]), runs))
    unread = [run[0] for run, log in zip(runs, logs, strict=True) if log is None]
    if unread:
        print(f"runs whose log could not be read: {', '.join(unread)}")
        print(f"output left untouched: {args.out}")
        return 1
    rows: list[tuple[str, ...]] = []
    not_success: list[str] = []
    for (run_id, started, updated, conclusion), log in zip(runs, logs, strict=True):
        found = None if log is None else sweep_line(log)
        if found is None:
            continue
        if conclusion != "success":
            not_success.append(f"{run_id} {started} {conclusion}")
            continue
        rows.append((run_id, started, updated, *found))
    lines = ["\t".join(HEADER), *("\t".join(row) for row in rows)]
    args.out.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print(f"scheduled runs created {args.first} to {args.last}: {len(runs)}")
    print(f"sweep runs that concluded success, written: {len(rows)}")
    print(f"sweep runs with another conclusion, not written: {', '.join(not_success) or 'none'}")
    print("runs whose log could not be read: none")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
