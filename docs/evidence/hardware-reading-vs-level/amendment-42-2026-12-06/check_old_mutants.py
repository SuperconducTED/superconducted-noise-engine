"""Criterion 5 of amendment 42's code: the four mutation scripts of Burak's runbook still apply.

    python docs/evidence/hardware-reading-vs-level/amendment-42-2026-12-06/check_old_mutants.py

Each of those scripts refuses to run when a mutant's replacement text does not occur exactly once
in its file. This loads each script's ``MUTANTS`` without running anything and counts every
``old`` text in the working tree's file. Prints one line per script; exit 1 when any count is not 1.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
EVIDENCE = ROOT / "docs/evidence/hardware-reading-vs-level"
SCRIPTS = (
    "stage-3-2026-11-09/mutate_stage_3.py",
    "merge-2026-11-20/mutate_merge.py",
    "day-15-2026-11-23/mutate_day_15.py",
    "day-15-2026-11-25/mutate_f6.py",
)


def load(relative: str) -> object:
    path = EVIDENCE / relative
    spec = importlib.util.spec_from_file_location(path.stem, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[path.stem] = module  # dataclasses look their module up by name
    spec.loader.exec_module(module)
    return module


def pairs(module: object) -> list[tuple[str, str, str]]:
    """``(name, file, old)`` for every mutant, whichever of the two shapes the script uses."""
    out = []
    for mutant in module.MUTANTS:  # type: ignore[attr-defined]
        if isinstance(mutant, tuple):  # mutate_f6.py: (name, old, new, prediction, why)
            out.append((mutant[0], module.TARGET, mutant[1]))  # type: ignore[attr-defined]
        else:
            out.append((mutant.name, mutant.path, mutant.old))
    return out


def main() -> int:
    bad = 0
    for relative in SCRIPTS:
        found = pairs(load(relative))
        wrong = []
        for name, file, old in found:
            count = (ROOT / file).read_text(encoding="utf-8").count(old)
            if count != 1:
                wrong.append(f"{name} ({file}): {count}")
        bad += len(wrong)
        print(f"{relative}: {len(found)} mutants, {len(wrong)} not exactly once {wrong}")
    print("all apply" if not bad else f"{bad} do not apply")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
