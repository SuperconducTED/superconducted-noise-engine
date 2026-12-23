"""Mutation check for the two fixes in 4183044f (#104), criterion V2, committed before its run.

    python docs/evidence/capture-rate-2026-11/mutate_review_2026_12_23.py --root <copy>
        --python <python> --out <file>

Run it in a throwaway copy of the branch: it rewrites the scripts while it works. The runner, its
control and its strict rule are amendment 4's (``mutate_amendment_4.py``, loaded from beside this
file); only the mutants and the selected tests are set here. ``V02`` and ``V05`` are predicted to
survive: no test holds an empty record, and ``V05`` removes a guard the early return makes
unreachable.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

_spec = importlib.util.spec_from_file_location(
    "mutate_amendment_4", Path(__file__).with_name("mutate_amendment_4.py")
)
assert _spec is not None and _spec.loader is not None
runner = importlib.util.module_from_spec(_spec)
sys.modules["mutate_amendment_4"] = runner
_spec.loader.exec_module(runner)

RUNS = f"{runner.FOLDER}/sweep_runs.py"
LIFE = runner.LIFE

runner.TESTS = (
    "tests/test_sweep_days.py",
    "tests/test_capture_lifetimes.py::test_empty_selection_reports_no_documents",
)
runner.MUTANTS = (
    runner.Mutant(
        "V01 an empty selection is not stopped", LIFE, "if not chosen:", "if False:", "killed"
    ),
    runner.Mutant(
        "V02 an empty record is not stopped", LIFE, "if not recorded:", "if False:", "survived"
    ),
    runner.Mutant(
        "V03 an unread log does not stop the write",
        RUNS,
        "    if unread:",
        "    if False:",
        "killed",
    ),
    runner.Mutant(
        "V04 an unread log exits 0 (R07's place)",
        RUNS,
        '{args.out}")\n        return 1',
        '{args.out}")\n        return 0',
        "killed",
    ),
    runner.Mutant(
        "V05 the unreachable guard is dropped",
        RUNS,
        "None if log is None else sweep_line(log)",
        "sweep_line(log)",
        "survived",
    ),
)

if __name__ == "__main__":
    raise SystemExit(runner.main())
