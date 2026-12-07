"""Mutation check for #104's amendment 4, criterion C8, committed before its run.

    python docs/evidence/capture-rate-2026-11/mutate_amendment_4.py --root <copy> --python <python>
        --out <file>

Run it in a throwaway copy of the branch (``git archive``): it rewrites the scripts while it works.
Each mutant replaces one text that must occur exactly once in its file, runs the two test files of
amendments 3 and 4, and restores the file from the bytes read before the change, checking its
SHA-256.

The rule is stricter than amendment 3's runner, after @BurakOztekin's finding on PR #143 and
@BahaJarad's review 6212193815 on PR #158: a mutant is ``killed`` only when pytest exits 1 with at
least one ``FAILED`` line and no ``ERROR`` line in its ``-rfE`` output; exit 0 is ``survived``;
anything else is ``harness error``. The control ``C00`` mutates nothing and runs, alone, a node id
that does not exist; its prediction is a harness error with pytest exit 4. Every mutant's
prediction is ``killed``, written before the run. The script exits 1 when the baseline fails,
when any outcome differs from its prediction, or when a file is not restored.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import subprocess
from dataclasses import dataclass
from pathlib import Path

FOLDER = "docs/evidence/capture-rate-2026-11"
DAYS = f"{FOLDER}/sweep_days.py"
LIFE = f"{FOLDER}/capture_lifetimes.py"
TESTS = ("tests/test_sweep_days.py", "tests/test_capture_lifetimes.py")
CONTROL_NODE = "tests/test_sweep_days.py::test_no_such_test_control"
EXIT_4 = "harness error (pytest exit 4)"


@dataclass(frozen=True)
class Mutant:
    name: str
    path: str
    old: str
    new: str
    prediction: str


MUTANTS = (
    Mutant(
        "D01 a window starting at the day's midnight does not hold it",
        DAYS,
        'if _utc(run["window_start"]) <= opens and',
        'if _utc(run["window_start"]) < opens and',
        "killed",
    ),
    Mutant(
        "D02 a window ending at the next midnight does not hold the day",
        DAYS,
        'and _utc(run["window_end"]) >= closes',
        'and _utc(run["window_end"]) > closes',
        "killed",
    ),
    Mutant(
        "D03 coverage read from the start date again (amendment 3's rule)",
        DAYS,
        'if _utc(run["window_start"]) <= opens and _utc(run["window_end"]) >= closes',
        'if _utc(run["run_started_at"]).date() == day + timedelta(days=1)',
        "killed",
    ),
    Mutant(
        "D04 coverage ignores --step",
        DAYS,
        'windows = sorted(kept, key=lambda run: _utc(run["run_started_at"]))',
        'windows = sorted(runs, key=lambda run: _utc(run["run_started_at"]))',
        "killed",
    ),
    Mutant(
        "D05 the day closes at its own midnight",
        DAYS,
        "closes = opens + timedelta(days=1)",
        "closes = opens",
        "killed",
    ),
    Mutant(
        "D06 the uncovered list holds the covered days",
        DAYS,
        "uncovered = [str(d) for d in days if d not in covered]",
        "uncovered = [str(d) for d in days if d in covered]",
        "killed",
    ),
    Mutant(
        "L01 the step filter keeps every run",
        LIFE,
        'if args.sweep_step is None or float(r["step_hours"]) == args.sweep_step',
        "if args.sweep_step is None or True",
        "killed",
    ),
    Mutant(
        "L02 a mixed list read without a step",
        LIFE,
        "if args.sweep_step is None and len(listed_steps) > 1:",
        "if args.sweep_step is None and len(listed_steps) > 2:",
        "killed",
    ),
    Mutant(
        "L03 a step without a list accepted",
        LIFE,
        "if args.sweep_step is not None and args.sweep_runs is None:",
        "if False:",
        "killed",
    ),
    Mutant(
        "L04 the refusal names the steps without their unit",
        LIFE,
        '", ".join(f"{step:g} h" for step in listed_steps)',
        '", ".join(f"{step:g}" for step in listed_steps)',
        "killed",
    ),
    Mutant(
        "L05 the kept count is the listed count",
        LIFE,
        'f"; kept at step {args.sweep_step:g} h: {len(kept)}"',
        'f"; kept at step {args.sweep_step:g} h: {len(listed)}"',
        "killed",
    ),
    Mutant(
        "L06 the kept count printed without a step too",
        LIFE,
        '            ""\n            if args.sweep_step is None\n',
        '            "; kept"\n            if args.sweep_step is None\n',
        "killed",
    ),
    Mutant(
        "L07 the P1 line does not name the step it read",
        LIFE,
        'label, which = "amendments 3 and 4", f"listed {args.sweep_step:g} h sweep\'s"',
        'label, which = "amendment 3", "listed sweep\'s"',
        "killed",
    ),
    Mutant(
        "L08 the line without a step relabelled",
        LIFE,
        'label, which = "amendment 3", "listed sweep\'s"',
        'label, which = "amendments 3 and 4", "listed sweep\'s"',
        "killed",
    ),
)


def classify(done: subprocess.CompletedProcess[str]) -> tuple[str, list[str], int]:
    """The outcome, the failing tests' names, and the number of ERROR lines."""
    failed = [
        line.split(" ")[1].split("::")[-1]
        for line in done.stdout.splitlines()
        if line.startswith("FAILED ")
    ]
    errors = sum(line.startswith("ERROR") for line in (done.stdout + done.stderr).splitlines())
    if done.returncode == 0:
        return "survived", failed, errors
    if done.returncode == 1 and failed and errors == 0:
        return "killed", failed, errors
    return f"harness error (pytest exit {done.returncode})", failed, errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--python", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    env = {**os.environ, "PYTHONPATH": "src", "PYTHONIOENCODING": "utf-8", "COLUMNS": "200"}
    env.pop("PYTEST_ADDOPTS", None)
    options = ["-q", "-o", "addopts=", "-p", "no:cacheprovider", "-rfE"]

    def run(selection: tuple[str, ...] = TESTS) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [args.python, "-m", "pytest", *selection, *options],
            cwd=args.root,
            env=env,
            capture_output=True,
            text=True,
        )

    baseline = run()
    if baseline.returncode != 0:
        print(f"the unmutated tests do not pass (pytest exit {baseline.returncode})")
        return 1
    lines = [f"baseline: {baseline.stdout.strip().splitlines()[-1].strip('= ')}"]
    lines.append("mutant\tfile\tprediction\toutcome\tERROR lines\tfailing tests\tmatches")
    # The control's node id is run alone. Run 1 put it beside the two whole test files, and pytest
    # then exited 0 without reporting it (mutation-amendment-4.run1.tsv).
    outcome, failed, errors = classify(run((CONTROL_NODE,)))
    bad = int(outcome != EXIT_4)
    lines.append(
        f"C00 control: a node id that does not exist\t-\t{EXIT_4}\t{outcome}\t{errors}\t"
        f"{', '.join(failed) or '-'}\t{outcome == EXIT_4}"
    )
    print(lines[-1], flush=True)
    outcomes: list[str] = []
    for mutant in MUTANTS:
        target = args.root / mutant.path
        original = target.read_bytes()
        digest = hashlib.sha256(original).hexdigest()
        text = original.decode("utf-8")
        if text.count(mutant.old) != 1:
            raise SystemExit(f"{mutant.name}: the text occurs {text.count(mutant.old)} times")
        try:
            target.write_bytes(text.replace(mutant.old, mutant.new).encode("utf-8"))
            done = run()
        finally:
            target.write_bytes(original)
        if hashlib.sha256(target.read_bytes()).hexdigest() != digest:
            raise SystemExit(f"{mutant.name}: {mutant.path} was not restored")
        outcome, failed, errors = classify(done)
        outcomes.append(outcome)
        matches = outcome == mutant.prediction
        bad += not matches
        lines.append(
            f"{mutant.name}\t{Path(mutant.path).name}\t{mutant.prediction}\t{outcome}\t{errors}\t"
            f"{', '.join(failed) or '-'}\t{matches}"
        )
        print(lines[-1], flush=True)
    harness = sum(o.startswith("harness") for o in outcomes)
    summary = (
        f"{len(MUTANTS)} mutants and 1 control: {outcomes.count('killed')} killed, "
        f"{outcomes.count('survived')} survived, {harness} harness errors among the mutants; "
        f"{bad} against the prediction"
    )
    lines.append(summary)
    print(summary)
    args.out.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
