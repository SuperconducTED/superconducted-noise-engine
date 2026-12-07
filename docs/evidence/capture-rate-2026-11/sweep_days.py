"""Issue #104, amendments 2 and 3: which UTC days had a scheduled sweep, read from the sweeps' logs.

    python docs/evidence/capture-rate-2026-11/sweep_days.py --sweeps <file>
        --from YYYY-MM-DD --to YYYY-MM-DD [--step 0.5]

``<file>`` is ``sweep_runs.py``'s output: the scheduled runs of ``calibration-poll.yml`` whose log
has the sweep line, with the logged window and step. A day has a scheduled sweep when a listed run
started on it (UTC). With ``--step``, only runs whose logged step equals it count; E is read with
``--step 0.5``.

Amendment 2's rule reads this for E: day D is uncovered when the day after it, D+1, had no
scheduled sweep, because only D+1's 48 h window covers D entirely. Amendment 3 replaced the earlier
reading, a ledger poll time with more than one row: a sweep whose window held a single document
files one row, so it read as not having run (Baha's review 6043186254 on PR #156). Prints one line
per day and the days with none.

Amendment 4 (Baha's review 6211281508) replaced amendment 2's rule: a run that starts before
midnight can query after it, so its start date does not say which day its window holds. Day D is
now covered when some listed run's logged window holds all of it, ``window_start <= D 00:00:00Z``
and ``window_end >= D+1 00:00:00Z``; the last line, "days not covered entirely", lists E's
uncovered days. The start-date lines above it stay, since S is read from them. Reads only;
exits 0.
"""

from __future__ import annotations

import argparse
import csv
from collections import defaultdict
from datetime import UTC, date, datetime, timedelta
from pathlib import Path


def _utc(text: str) -> datetime:
    return datetime.fromisoformat(text.replace("Z", "+00:00"))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--sweeps", type=Path, required=True)
    parser.add_argument("--from", dest="first", type=date.fromisoformat, required=True)
    parser.add_argument("--to", dest="last", type=date.fromisoformat, required=True)
    parser.add_argument("--step", type=float, default=None)
    args = parser.parse_args()

    with args.sweeps.open(encoding="utf-8", newline="") as handle:
        runs = list(csv.DictReader(handle, delimiter="\t"))
    kept = [run for run in runs if args.step is None or float(run["step_hours"]) == args.step]
    by_day: dict[date, list[str]] = defaultdict(list)
    for run in kept:
        started = datetime.fromisoformat(run["run_started_at"].replace("Z", "+00:00"))
        by_day[started.date()].append(
            f"{started:%H:%M:%S} ({run['step_hours']} h) window {run['window_start']} .. "
            f"{run['window_end']}"
        )
    only = "" if args.step is None else f"; step {args.step:g} h only"
    print(f"{args.sweeps.name}: {len(runs)} sweep runs listed{only}")
    days = [args.first + timedelta(days=k) for k in range((args.last - args.first).days + 1)]
    for day in days:
        found = sorted(by_day.get(day, []))
        print(f"{day}  scheduled sweep: {', '.join(found) or 'none'}")
    without = [str(d) for d in days if d not in by_day]
    print(f"days with a scheduled sweep: {len(days) - len(without)} of {len(days)}")
    print(f"days without one: {', '.join(without) or 'none'}")

    windows = sorted(kept, key=lambda run: _utc(run["run_started_at"]))
    covered: list[date] = []
    for day in days:
        opens = datetime(day.year, day.month, day.day, tzinfo=UTC)
        closes = opens + timedelta(days=1)
        holder = next(
            (
                run
                for run in windows
                if _utc(run["window_start"]) <= opens and _utc(run["window_end"]) >= closes
            ),
            None,
        )
        if holder is None:
            print(f"{day}  covered entirely by: none")
            continue
        covered.append(day)
        print(
            f"{day}  covered entirely by: run started {holder['run_started_at']} "
            f"({holder['step_hours']} h), window {holder['window_start']} .. {holder['window_end']}"
        )
    print(f"days covered entirely by a listed sweep's window: {len(covered)} of {len(days)}")
    uncovered = [str(d) for d in days if d not in covered]
    print(f"days not covered entirely: {', '.join(uncovered) or 'none'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
