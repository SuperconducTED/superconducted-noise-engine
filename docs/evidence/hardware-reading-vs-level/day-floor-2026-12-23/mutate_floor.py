"""Mutation check of amendment 43's day floor on A1 and A2 (#125, 2026-12-23).

    python docs/evidence/hardware-reading-vs-level/day-floor-2026-12-23/mutate_floor.py \
        --root . --python <interpreter> --out <file>

The runner, its strict classification and its control's form are ``mutate_cost.py``'s, loaded from
its own folder; only the mutants and the selected tests (``floor-tests.txt``) are set here.
Written with its predictions before its first run, after the code.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location(
    "mutate_cost", HERE.parent / "cost-field-2026-12-11" / "mutate_cost.py"
)
assert _spec is not None and _spec.loader is not None
runner = importlib.util.module_from_spec(_spec)
sys.modules["mutate_cost"] = runner
_spec.loader.exec_module(runner)

DAYS = "        condition_days = len({when for _, when in pairs})\n"
FLOOR = "        too_few = condition_days < MIN_ARM_A_DAYS\n"

runner.TESTS = tuple((HERE / "floor-tests.txt").read_text(encoding="utf-8").split())
# (name, text to replace, replacement, prediction, why)
runner.MUTANTS = (
    (
        "C00 control: the module does not import",
        "import numpy as np\n",
        "import numpy as np\nimport no_such_module_floor\n",
        "harness error (pytest exit 4)",
        "node ids whose module does not import are a usage error, exit 4",
    ),
    (
        "F01 the floor does not make a condition inconclusive",
        '"inconclusive": test["inconclusive"] or too_few,',
        '"inconclusive": test["inconclusive"],',
        "killed",
        "the below-floor cases",
    ),
    (
        "F02 a condition below the floor can pass",
        '"passes": test["passes"] and not too_few,',
        '"passes": test["passes"],',
        "killed",
        "a below-floor case whose raw test passes (3 days)",
    ),
    (
        "F03 ten days are too few",
        FLOOR,
        "        too_few = condition_days <= MIN_ARM_A_DAYS\n",
        "killed",
        "the 10-day cases",
    ),
    (
        "F04 rows counted instead of days",
        DAYS,
        "        condition_days = len(pairs)\n",
        "killed",
        "the below-floor cases: 24 and 72 rows",
    ),
    (
        "F05 completed days counted instead of the condition's",
        DAYS,
        '        condition_days = len({r["date"] for r in discriminating})\n',
        "killed",
        "the below-floor cases: 14 completed days",
    ),
    (
        "F06 the floor holds for A2 only",
        FLOOR,
        '        too_few = other != "reading" and condition_days < MIN_ARM_A_DAYS\n',
        "killed",
        "the A1 below-floor cases",
    ),
    (
        "F07 the completed-day floor dropped",
        'inconclusive = completed_days < MIN_ARM_A_DAYS or a1["inconclusive"]',
        'inconclusive = a1["inconclusive"]',
        "survived",
        "equivalent: a condition's days are never more than the completed days",
    ),
)

if __name__ == "__main__":
    raise SystemExit(runner.main())
