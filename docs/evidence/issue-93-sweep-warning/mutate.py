# ruff: noqa: E501
"""Mutation check for #93's two tests. Run from the repository root with PYTHONPATH=src:

    python docs/evidence/issue-93-sweep-warning/mutate.py <backup path outside the repository>

Each mutant is one exact replacement in scripts/file_snapshots.sh (asserted to match once), the
file is restored from a backup outside the repository after every run, never from git, and its
SHA-256 is checked.

Classification (2026-12-07, after @BahaJarad's review 6212193815 on PR #158, which found that any
non-zero pytest exit read as a kill; the same rule as #125 amendment 42's `mutate_a42.py`, after
@BurakOztekin's finding on PR #143):
- `killed`: pytest exits 1 with at least one `FAILED` line and no `ERROR` line in its `-rfE` output;
- `survived`: exit 0;
- `harness error (pytest exit N)`: anything else, including an exit 1 from setup errors alone.

The unmutated tests run first and must pass, or no mutant is applied. The control `C0` changes
nothing and adds a node id that does not exist; its prediction is exit 4 (`repro_false_kill.py`).
Predictions (the implementation doc's prediction 3): M1 and M2 are killed by the sweep test alone,
M3 and M4 by the live test alone. The script exits 1 when the baseline fails, when any outcome or
killing test differs from its prediction, or when the target is not restored.
"""

import hashlib
import shutil
import subprocess
import sys
from pathlib import Path

TARGET = Path("scripts/file_snapshots.sh")
BACKUP = Path(sys.argv[1])
NODE = "tests/test_file_snapshots.py::TestFileSnapshots::"
SWEEP = "test_a_sweep_behind_the_index_prints_one_line_and_owes_no_rebuild"
LIVE = "test_a_live_poll_behind_the_index_still_warns_without_a_rebuild"
TESTS = [NODE + SWEEP, NODE + LIVE]
CONTROL_NODE = NODE + "test_no_such_test_control"
KILLED = "killed"
EXIT_4 = "harness error (pytest exit 4)"

# label: (text replaced, replacement, predicted outcome, tests predicted to kill it)
MUTANTS: dict[str, tuple[str, str, str, frozenset[str]]] = {
    "M1 summary printed per row": (
        '  echo "$stem: $decision"\ndone\n',
        '  echo "$stem: $decision"\n'
        '  if [ "$behind" -gt 0 ]; then echo "$behind filed behind the newest indexed row"; fi\n'
        "done\n",
        KILLED,
        frozenset({SWEEP}),
    ),
    "M2 the sweep line is a warning": (
        '  echo "$behind $noun filed behind',
        '  echo "::warning::$behind $noun filed behind',
        KILLED,
        frozenset({SWEEP}),
    ),
    "M3 the live warning dropped": (
        '          echo "::warning::$stem predates the newest indexed document ($index_max) on a live" \\\n'
        '               "poll, which should not happen; check what the endpoint served. Nothing to rebuild."\n',
        "          :\n",
        KILLED,
        frozenset({LIVE}),
    ),
    "M4 rebuild=true back in the live warning": (
        "check what the endpoint served. Nothing to rebuild.",
        "Dispatch Calibration Pipeline Health with backfill=true rebuild=true.",
        KILLED,
        frozenset({LIVE}),
    ),
}


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def pytest(extra: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "pytest", *TESTS, *extra, "-q", "-p", "no:cacheprovider", "-rfE"],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )


def classify(run: subprocess.CompletedProcess[str]) -> tuple[str, list[str], int]:
    """The outcome, the failing tests' names, and the number of ERROR lines."""
    failed = [
        ln.split(" ")[1].split("::")[-1]
        for ln in run.stdout.splitlines()
        if ln.startswith("FAILED ")
    ]
    errors = sum(ln.startswith("ERROR") for ln in (run.stdout + run.stderr).splitlines())
    if run.returncode == 0:
        return "survived", failed, errors
    if run.returncode == 1 and failed and errors == 0:
        return KILLED, failed, errors
    return f"harness error (pytest exit {run.returncode})", failed, errors


original = sha(TARGET)
baseline = pytest([])
last = (baseline.stdout.strip().splitlines() or ["(no output)"])[-1].strip("= ")
print(f"baseline: pytest exit {baseline.returncode}, {last}")
if baseline.returncode != 0:
    print("the unmutated tests do not pass; no mutant applied")
    raise SystemExit(1)

shutil.copyfile(TARGET, BACKUP)
rows = []
try:
    outcome, failed, errors = classify(pytest([CONTROL_NODE]))
    rows.append(
        (
            "C0 control: a node id that does not exist",
            EXIT_4,
            outcome,
            errors,
            failed,
            outcome == EXIT_4,
        )
    )
    for label, (old, new, predicted, killers) in MUTANTS.items():
        text = TARGET.read_text(encoding="utf-8")
        if text.count(old) != 1:
            rows.append(
                (label, predicted, f"not applied ({text.count(old)} matches)", 0, [], False)
            )
            continue
        TARGET.write_text(text.replace(old, new), encoding="utf-8", newline="\n")
        outcome, failed, errors = classify(pytest([]))
        shutil.copyfile(BACKUP, TARGET)
        if sha(TARGET) != original:
            raise RuntimeError(f"restore failed after {label}")
        matches = outcome == predicted and (outcome != KILLED or set(failed) == killers)
        rows.append(
            (
                f"{label} (by {', '.join(sorted(killers))})",
                predicted,
                outcome,
                errors,
                failed,
                matches,
            )
        )
finally:
    shutil.copyfile(BACKUP, TARGET)

print("mutant\tprediction\toutcome\tERROR lines\tfailing tests\tmatches")
for label, predicted, outcome, errors, failed, matches in rows:
    print(f"{label}\t{predicted}\t{outcome}\t{errors}\t{', '.join(failed) or '-'}\t{matches}")
restored = sha(TARGET) == original
against = sum(not row[5] for row in rows)
print(
    f"{len(MUTANTS)} mutants and 1 control; {against} against the prediction; restored: {restored}"
)
raise SystemExit(0 if against == 0 and restored else 1)
