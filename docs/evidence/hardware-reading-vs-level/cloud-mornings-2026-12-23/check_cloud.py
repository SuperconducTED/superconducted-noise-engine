"""Check a rehearsal of ``rehearse_cloud.sh``: one submission a day, scores sealed, state carried.

python check_cloud.py <out> [<sealed folder of a run on one machine>]
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

OUT = Path(sys.argv[1])
BRANCH = "data/hardware-125"
SCORED = {"arm-a.tsv", "arm-b.json", "daily-summary.json", "results.json", "report.json"}
SCORED |= {"t1-check.json", "t1-results.json"}
bad = 0


def git(*args: str) -> str:
    command = ["git", "-C", str(OUT / "data.git"), *args]
    return subprocess.run(command, check=True, capture_output=True, text=True).stdout


def expect(what: str, holds: bool, detail: object = "") -> None:
    global bad
    bad += not holds
    print(f"{'pass' if holds else 'FAIL'}  {what}  {detail}")


commits = git("rev-list", "--reverse", BRANCH).split()
trees = {c: set(git("ls-tree", "-r", "--name-only", c).split()) for c in commits}
subjects = {c: git("log", "-1", "--format=%s", c).strip() for c in commits}
for commit in commits:
    print(f"      {commit[:8]} {subjects[commit]}")
last = commits[-1]

for day in ("2026-11-02", "2026-11-04", "2026-11-16"):
    claims = json.loads(git("show", f"{last}:claims/{day}.json"))
    expect(f"{day} was claimed once", len(claims) == 1, claims)
again = (OUT / "run-again.log").read_text(encoding="utf-8")
expect("the second run of day 1 stopped at the claim", "is claimed by run one" in again)

early = [
    f"{c[:8]}:{n}"
    for c in commits
    if "morning of 2026-11-16" not in subjects[c]
    for n in trees[c]
    if n.rsplit("/", 1)[-1] in SCORED
]
expect("no commit before day 15 holds a scored file in the clear", not early, early)
for day in ("2026-11-02", "2026-11-04"):
    for marker in ("submission.json", "job_id.txt"):
        first = next(c for c in commits if f"{day}/{marker}" in trees[c])
        expect(f"{day}/{marker} was pushed on its own", "morning of" not in subjects[first])
    done = next(c for c in commits if f"{day}/operations.json" in trees[c])
    bundle = f"sealed-bundles/{subjects[done].rsplit(' ', 1)[1]}.bin"
    expect(f"{day}'s outcome came with its scores", bundle in trees[done], bundle)

closed = json.loads(git("show", f"{last}:closed.json"))
expect("day 15 closed the run with nothing unscored", not any(closed["closed_unscored"].values()))
opened = {n.removeprefix("sealed/") for n in trees[last] if n.startswith("sealed/")}
wanted = {"report.json", "2026-11-02/arm-a.tsv", "2026-11-04/arm-a.tsv", "2026-11-04/arm-b.json"}
expect("day 15 opened both days and the report", wanted <= opened, sorted(opened))


def cells(text: str) -> list[Any]:
    """A table's cells, numbers as numbers: another machine may differ in the last printed digit."""
    out: list[Any] = []
    for word in text.split():
        try:
            out.append(float(word))
        except ValueError:
            out.append(word)
    return out


def close(a: Any, b: Any) -> bool:
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(close(a[k], b[k]) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(map(close, a, b))
    if isinstance(a, float) and isinstance(b, float):
        return a == b or abs(a - b) <= 1e-9 * max(abs(a), abs(b))
    return bool(a == b)


if len(sys.argv) > 2:
    for name in sorted(wanted):
        ours = git("show", f"{last}:sealed/{name}")
        theirs = (Path(sys.argv[2]) / name).read_text(encoding="utf-8")
        if name.endswith(".json"):
            same = close(json.loads(ours), json.loads(theirs))
        else:
            same = close(cells(ours), cells(theirs))
        expect(f"{name} equals the run on one machine", same)
print(f"{bad} failed")
raise SystemExit(bool(bad))
