"""Mutation check for #104's amendment 3, criterion B9, committed before its run.

    python docs/evidence/capture-rate-2026-11/mutate_amendment_3.py --root <copy> --python <python>
        --out <file>

Run it in a throwaway copy of the branch (``git archive``): it rewrites the scripts while it works.
Each mutant replaces one text that must occur exactly once in its file, runs the two test files of
amendment 3, and restores the file from the bytes read before the change, checking its SHA-256.

The rule is the one PR #142's later runners use, not amendment 2's: a mutant is ``killed`` only
when pytest exits 1 (tests were collected and some failed); exit 0 is ``survived``; any other exit
is ``harness error``. pytest runs without ``-x``, so a broken collection cannot pass for a catch.
Each prediction is ``killed``, or ``survived`` with its reason, written before the run. The script
exits 1 when any outcome differs from its prediction or any harness error occurs.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import subprocess
from dataclasses import dataclass
from pathlib import Path

FOLDER = "docs/evidence/capture-rate-2026-11"
RUNS = f"{FOLDER}/sweep_runs.py"
DAYS = f"{FOLDER}/sweep_days.py"
LIFE = f"{FOLDER}/capture_lifetimes.py"
TESTS = ("tests/test_sweep_days.py", "tests/test_capture_lifetimes.py")
UNTESTED = "survived: the fetch is not under test; B6's run and output are its check"


@dataclass(frozen=True)
class Mutant:
    name: str
    path: str
    old: str
    new: str
    prediction: str


MUTANTS: tuple[Mutant, ...] = (
    # sweep_runs.py: the line's parser (B1)
    Mutant(
        "R01 a fractional step is not read", RUNS, "every ([0-9.]+)h", "every ([0-9]+)h", "killed"
    ),
    Mutant(
        "R02 the line needs no space", RUNS, '"Backfill sweep: (', '"Backfill sweep:(', "killed"
    ),
    Mutant(
        "R03 start and end swapped",
        RUNS,
        "(match[1], match[2], match[3])",
        "(match[2], match[1], match[3])",
        "killed",
    ),
    Mutant(
        "R04 the step keeps its unit",
        RUNS,
        "(match[1], match[2], match[3])",
        '(match[1], match[2], match[3] + "h")',
        "killed",
    ),
    # sweep_runs.py: the fetch, not under test
    Mutant(
        "R05 a failed sweep is written", RUNS, 'if conclusion != "success":', "if False:", UNTESTED
    ),
    Mutant(
        "R06 weeks overlap by a day",
        RUNS,
        "min(start + timedelta(days=6), end)",
        "min(start + timedelta(days=7), end)",
        UNTESTED,
    ),
    Mutant("R07 an unread log exits 0", RUNS, "return 1 if unread else 0", "return 0", UNTESTED),
    # sweep_days.py (B2)
    Mutant(
        "D01 the step filter is dropped",
        DAYS,
        'args.step is None or float(run["step_hours"]) == args.step',
        "True",
        "killed",
    ),
    Mutant(
        "D02 a sweep is dated by its window's start",
        DAYS,
        'datetime.fromisoformat(run["run_started_at"]',
        'datetime.fromisoformat(run["window_start"]',
        "killed",
    ),
    Mutant(
        "D03 a day with none says something else",
        DAYS,
        "join(found) or 'none'}",
        "join(found) or '-'}",
        "killed",
    ),
    Mutant(
        "D04 the days without are inverted",
        DAYS,
        "if d not in by_day]",
        "if d in by_day]",
        "killed",
    ),
    Mutant(
        "D05 every day is counted as having one",
        DAYS,
        "{len(days) - len(without)} of",
        "{len(days)} of",
        "killed",
    ),
    # capture_lifetimes.py --sweep-runs (B3)
    Mutant(
        "C01 rows outside the runs taken instead",
        LIFE,
        "            if any(start <= parse_iso",
        "            if not any(start <= parse_iso",
        "killed",
    ),
    Mutant(
        "C02 nothing counts as returned",
        LIFE,
        "returned = {row.stem for row in inside}",
        "returned = {row.stem for row in inside if False}",
        "killed",
    ),
    Mutant(
        "C03 the pipeline's held stands in for the sweep",
        LIFE,
        "and stem not in returned",
        "and not held[stem]",
        "killed",
    ),
    Mutant(
        "C04 the lifetime bar is dropped",
        LIFE,
        "if (lifetime[stem] or 0.0) >= P1_STEP and stem not in returned",
        "if stem not in returned",
        "survived: every known lifetime in the synthetic record is 12 h; the bar removes none",
    ),
    Mutant(
        "C05 the ledger is read for another backend",
        LIFE,
        'read_ledger(Path("."), commit, BACKEND)',
        'read_ledger(Path("."), commit, "ibm_other")',
        "killed",
    ),
    Mutant(
        "C06 documents counted for rows",
        LIFE,
        "ledger rows inside them: {len(inside)}",
        "ledger rows inside them: {len(returned)}",
        "survived: each ledger row inside the synthetic runs names a different document",
    ),
    Mutant(
        "C07 the flag's gate inverted",
        LIFE,
        "if args.sweep_runs is not None:",
        "if args.sweep_runs is None:",
        "killed",
    ),
    Mutant(
        "C08 every listed document says missed",
        LIFE,
        '"" if held[stem] else ", missed by the pipeline too"',
        '", missed by the pipeline too"',
        "killed",
    ),
    Mutant("C09 the step's unit dropped", LIFE, 'f"{s} h: {n}"', 'f"{s}: {n}"', "killed"),
)


def classify(code: int) -> str:
    if code == 0:
        return "survived"
    if code == 1:
        return "killed"
    return f"harness error (pytest exit {code})"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--python", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    env = {**os.environ, "PYTHONPATH": "src", "PYTHONIOENCODING": "utf-8", "COLUMNS": "200"}
    env.pop("PYTEST_ADDOPTS", None)
    command = [
        args.python,
        "-m",
        "pytest",
        *TESTS,
        "-q",
        "-o",
        "addopts=",
        "-p",
        "no:cacheprovider",
    ]
    baseline = subprocess.run(command, cwd=args.root, env=env, capture_output=True, text=True)
    if baseline.returncode != 0:
        print(f"the unmutated tests do not pass (pytest exit {baseline.returncode})")
        return 1
    lines = [f"baseline: {baseline.stdout.strip().splitlines()[-1].strip('= ')}"]
    lines.append("mutant\tfile\tprediction\toutcome\tmatches")
    bad = errors = 0
    for mutant in MUTANTS:
        target = args.root / mutant.path
        original = target.read_bytes()
        digest = hashlib.sha256(original).hexdigest()
        text = original.decode("utf-8")
        if text.count(mutant.old) != 1:
            raise SystemExit(f"{mutant.name}: the text occurs {text.count(mutant.old)} times")
        try:
            target.write_bytes(text.replace(mutant.old, mutant.new).encode("utf-8"))
            done = subprocess.run(command, cwd=args.root, env=env, capture_output=True, text=True)
        finally:
            target.write_bytes(original)
        if hashlib.sha256(target.read_bytes()).hexdigest() != digest:
            raise SystemExit(f"{mutant.name}: {mutant.path} was not restored")
        outcome = classify(done.returncode)
        errors += outcome.startswith("harness")
        matches = outcome == mutant.prediction.split(":")[0]
        bad += not matches
        lines.append(
            f"{mutant.name}\t{Path(mutant.path).name}\t{mutant.prediction}\t{outcome}\t{matches}"
        )
        print(lines[-1], flush=True)
    killed = sum("\tkilled\t" in line for line in lines)
    summary = (
        f"{len(MUTANTS)} mutants: {killed} killed, {len(MUTANTS) - killed - errors} survived, "
        f"{errors} harness errors, {bad} against the prediction"
    )
    lines.append(summary)
    print(summary)
    args.out.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    return 1 if bad or errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
