"""Reproduce @BahaJarad's finding on PR #158 (review 6212193815, 2026-12-06).

    PYTHONPATH=src python docs/evidence/issue-93-sweep-warning/repro_false_kill.py

`mutate.py` as of `8d713126` reads any non-zero pytest exit as KILLED. This runs that script's own
pytest command on the unmutated `scripts/file_snapshots.sh`, with a node id that does not exist,
then applies its verdict and failed-list expressions verbatim. Nothing is mutated and no test runs,
so a correct harness cannot call it a kill. Reads only; exits 0.
"""

import subprocess
import sys

TESTS = ["tests/test_file_snapshots.py::TestFileSnapshots::test_no_such_test_control"]

run = subprocess.run(
    [sys.executable, "-m", "pytest", *TESTS, "-q", "-p", "no:cacheprovider", "-rf"],
    capture_output=True,
    text=True,
    encoding="utf-8",
)
# The two expressions below are mutate.py's at 8d713126, lines 71 to 76, unchanged.
failed = [
    ln.split("::")[-1].split(" ")[0] for ln in run.stdout.splitlines() if ln.startswith("FAILED")
]
verdict = "KILLED" if run.returncode != 0 else "SURVIVED"
summary = [ln for ln in (run.stdout + run.stderr).splitlines() if "no tests ran" in ln]
print(f"pytest exit {run.returncode}; {summary[0].strip('= ') if summary else 'no summary line'}")
print(f"FAILED lines: {len(failed)}")
print(f"control (nothing mutated, no test ran), mutate.py's rule: {verdict} by {failed or '-'}")
