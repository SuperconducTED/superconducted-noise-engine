"""#61, PR #143 review item 5: apply one mutant at a time, run the tests, restore.

Usage, from the repository root:
    PYTHONPATH=src python docs/evidence/adr-011-type-reduction/mutate.py all
    PYTHONPATH=src python docs/evidence/adr-011-type-reduction/mutate.py --selftest

Each mutant is an exact text replacement in scripts/type_reduction_discrepancy.py, or, since
2026-11-13, in the file OTHER_TARGETS names for it. The file is copied to a backup first and
restored from that copy after every run (never from git), and its SHA-256 is checked against
the original before the next mutant. A replacement that does not match exactly once is reported
as NOT APPLIED (until 2026-11-13 this said "aborts the run", which the code never did): a mutant
that was never applied must not be reported as a survivor.

The rule since 2026-12-01 (@BurakOztekin's review of ``ae8d2bf9``: with an invalid
``PYTEST_ADDOPTS`` pytest never ran, yet M1 read ``KILLED ((no output)) by ?`` and the script
exited 0):

- A mutant is KILLED only when pytest exits 1: tests were collected and some failed. Exit 0 is
  SURVIVED. Any other exit (2 interrupted, 3 internal error, 4 usage error, 5 no tests collected)
  is a HARNESS ERROR, because the tests did not judge the mutant.
- pytest runs without ``-x``: with ``-x`` a collection error counts toward the first failure and
  exits 1, so a module that does not import would read as a kill.
- The script exits 1 unless every mutant is KILLED: a survivor, a harness error or a mutant NOT
  APPLIED fails the run. Every mutant here is predicted to be killed.
- It refuses to start while ``PYTEST_ADDOPTS`` is set (exit 2, before any file is touched): the
  options are this script's, and ``-x`` or an invalid option there would change what an exit
  code means.
- ``--selftest`` applies one mutant that stops the test module from importing, and passes only
  when it is reported as a harness error.

Stricter since 2026-12-11 (@BurakOztekin's review of ``08a375a5``, 6157023450: with a plugin that
broke every test's setup, M1 read ``KILLED (679 errors)`` and the script exited 0):

- A mutant is KILLED only when pytest exits 1 **and** its ``-rfE`` short summary has at least one
  ``FAILED`` line **and** no ``ERROR`` line. An exit 1 from setup or teardown errors, alone or
  beside failures, is a HARNESS ERROR, as in ``mutate_a42.py`` (PR #169).
- A baseline comes first: the unmutated tests, with the same command and environment, must exit 0.
  Otherwise the script stops with exit 1 before any file is touched, whatever broke the
  environment (``PYTEST_PLUGINS``, an installed plugin, a stray ``conftest.py``).
"""

from __future__ import annotations

import hashlib
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

TARGET = Path("scripts/type_reduction_discrepancy.py")
COMPARE = Path("docs/evidence/adr-011-type-reduction/compare_sweep.py")
TESTS = "tests/test_type_reduction.py"

MUTANTS: dict[str, tuple[str, str]] = {
    "M1 route_gap=0.0": (
        "route_gap=max(abs(km.y_l - exhaustive_l), abs(km.y_r - exhaustive_r)),",
        "route_gap=0.0,",
    ),
    "M2 output column 0": (
        "values = firing.consequent_outputs[:, o]",
        "values = firing.consequent_outputs[:, 0]",
    ),
    "M3 mean and median swapped": (
        "        repr(float(values.mean())),\n        repr(float(np.median(values))),",
        "        repr(float(np.median(values))),\n        repr(float(values.mean())),",
    ),
    "M4 p90 is the median": (
        "repr(float(np.percentile(values, 90))),",
        "repr(float(np.percentile(values, 50))),",
    ),
    "M5 Db clip removed": (
        "by_band.append(min(d / width, 0.5))",
        "by_band.append(d / width)",
    ),
    "M6 degenerate tolerance 0": (
        "if width <= m.tolerance:",
        "if width <= 0.0:",
    ),
    "M7 degenerate tolerance x1000": (
        "if width <= m.tolerance:",
        "if width <= 1000 * m.tolerance:",
    ),
    "M8 left guard returns the worse value": (
        "return y, passes, y_next > y",
        "return y_next, passes, y_next > y",
    ),
    "M8b right guard returns the worse value": (
        "return y, passes, y_next < y",
        "return y_next, passes, y_next < y",
    ),
    "M9 distances from the iterative route": (
        "y_l=exhaustive_l,\n        y_r=exhaustive_r,",
        "y_l=km.y_l,\n        y_r=km.y_r,",
    ),
    "M10 no rescale in _weighted_average": (
        "    scale = float(weights.max())\n",
        "    scale = 1.0\n",
    ),
    # Second review of 2026-11-11 (5854006318), items a and b.
    "M11 column reports the smallest gap": (
        "repr(max((_gap_over_tolerance(m) for m in kept), default=0.0)),",
        "repr(min((_gap_over_tolerance(m) for m in kept), default=0.0)),",
    ),
    "M12 compare_sweep back to 1b8f6089's filtered read": (
        '    missing = sum(a.get(GAP_OVER_TOLERANCE) in (None, "") for a in new)\n'
        "    if missing:\n"
        '        print(f"FAIL: {GAP_OVER_TOLERANCE} absent or empty in {missing} of {len(new)} rows'
        ' of the")\n'
        '        print("new file; it must come from a sweep that writes the column")\n'
        "        return 1\n"
        "    over = [float(a[GAP_OVER_TOLERANCE]) for a in new]\n",
        "    over = [\n"
        '        float(a[GAP_OVER_TOLERANCE]) for a in new if a.get(GAP_OVER_TOLERANCE, "") != ""\n'
        "    ]\n",
    ),
    # Desktop review of 2026-11-16 (5923434762): the weighted average's overflow on finite inputs,
    # in the final form of amendment 1 (the shift only when the plain quotient is not finite).
    "M13 the value fallback removed (the plain quotient always returned)": (
        "    if math.isfinite(plain):\n        return plain\n",
        "    return plain\n",
    ),
    "M14 the fallback divides by the largest value, not a power of two": (
        "    exponent = math.frexp(float(np.max(np.abs(values))))[1]\n"
        "    quotient = float(scaled @ np.ldexp(values, -exponent)) / total\n"
        "    try:\n"
        "        return math.ldexp(quotient, exponent)\n",
        "    largest = float(np.max(np.abs(values)))\n"
        "    quotient = float(scaled @ (values / largest)) / total\n"
        "    try:\n"
        "        return quotient * largest\n",
    ),
    "M15 Nie-Tan's retry back to lower + upper": (
        "        return _weighted_average(0.5 * lo + 0.5 * hi, c)\n",
        "        return _weighted_average(lo + hi, c)\n",
    ),
    "M16 the iterative start's retry back to 0.5 * (lower + upper)": (
        "        y = _weighted_average(0.5 * lower + 0.5 * upper, values)\n",
        "        y = _weighted_average(0.5 * (lower + upper), values)\n",
    ),
    "M17 no saturation at the largest double": (
        "    except OverflowError:\n        return math.copysign(sys.float_info.max, quotient)\n",
        "    except OverflowError:\n        raise\n",
    ),
    "M18 no OverflowError for an infinite weight": (
        "    if scale == math.inf:\n",
        "    if False:\n",
    ),
    # Review of ae8d2bf9 (2026-11-20): the exhaustive route's exact average. Each is predicted
    # killed by the tests of 2026-12-01: the review's inputs, the degenerate footprints and the
    # bit-for-bit comparison with exact enumeration of all 2^n vertices.
    "M19 the left endpoint takes the float average": (
        'y_l = min(_weighted_average_exact(_switch_vertex(lo, hi, k, "left"), c)',
        'y_l = min(_weighted_average(_switch_vertex(lo, hi, k, "left"), c)',
    ),
    "M20 the right endpoint takes the float average": (
        'y_r = max(_weighted_average_exact(_switch_vertex(lo, hi, k, "right"), c)',
        'y_r = max(_weighted_average(_switch_vertex(lo, hi, k, "right"), c)',
    ),
    "M21 the exact denominator drops the last weight": (
        "denominator = sum((Fraction(w) for w in weights.tolist()), Fraction(0))",
        "denominator = sum((Fraction(w) for w in weights.tolist()[:-1]), Fraction(1))",
    ),
    "M22 each product rounded to a double before the sum": (
        "numerator = sum((Fraction(w) * Fraction(c) for w, c in pairs), Fraction(0))",
        "numerator = sum((Fraction(w * c) for w, c in pairs), Fraction(0))",
    ),
    "M23 the quotient taken in doubles": (
        "    return float(numerator / denominator)\n",
        "    return float(numerator) / float(denominator)\n",
    ),
}

# Mutants of a file other than TARGET. M12 puts back the read of the column that 1b8f6089 had,
# which skipped rows without it (second review, item b), so a file without the column passes again.
OTHER_TARGETS: dict[str, Path] = {
    "M12 compare_sweep back to 1b8f6089's filtered read": COMPARE,
}

# The self-test's one mutant: the module stops importing, so pytest cannot collect the tests.
SELFTEST: dict[str, tuple[str, str]] = {
    "X00 the script does not import": (
        "from fractions import Fraction\n",
        "from fractions import Fraction\nimport no_such_module_x00\n",
    ),
}


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def first_failure(stdout: str) -> str:
    """The first test pytest's short summary reports as failed or in error."""
    for line in stdout.splitlines():
        if line.startswith(("FAILED ", "ERROR ")):
            return line.split()[1].split("::")[-1]
    return "?"


FAILED = re.compile(r"^FAILED ", re.MULTILINE)
ERRORED = re.compile(r"^ERROR ", re.MULTILINE)


def classify(returncode: int, stdout: str) -> str:
    """A kill is exit 1 with a FAILED line and no ERROR line; 0 a survivor; else a harness error."""
    if returncode == 0:
        return "SURVIVED"
    if returncode == 1 and FAILED.search(stdout) and not ERRORED.search(stdout):
        return "KILLED"
    return "HARNESS ERROR"


def pytest_command() -> list[str]:
    """The command the baseline and every mutant run; -rfE lists failures and errors."""
    return [sys.executable, "-m", "pytest", TESTS, "-q", "-rfE", "-p", "no:cacheprovider"]


def last_line(stdout: str) -> str:
    return (stdout.strip().splitlines() or ["(no output)"])[-1]


def exit_code(outcomes: list[str]) -> int:
    """0 only when every mutant was killed; a survivor, harness error or NOT APPLIED fails."""
    return 0 if outcomes and all(o.startswith("KILLED") for o in outcomes) else 1


def main(argv: list[str]) -> int:
    if os.environ.get("PYTEST_ADDOPTS"):
        print(
            "refusing to run: PYTEST_ADDOPTS is set; unset it, because this script chooses "
            "pytest's options itself and an exit code means nothing under other options",
            file=sys.stderr,
        )
        return 2
    baseline = subprocess.run(pytest_command(), capture_output=True, text=True)
    if baseline.returncode != 0:
        print(
            f"baseline: the unmutated tests do not pass (pytest exit {baseline.returncode}, "
            f"{len(ERRORED.findall(baseline.stdout))} ERROR lines): {last_line(baseline.stdout)}"
        )
        print("no mutant was run; the environment, not a mutant, decides this outcome")
        return 1
    selftest = argv == ["--selftest"]
    mutants = SELFTEST if selftest else MUTANTS
    chosen = list(mutants) if selftest or argv == ["all"] else argv
    targets = sorted({OTHER_TARGETS.get(label, TARGET) for label in chosen}, key=str)
    original = {target: sha(target) for target in targets}
    backups = {target: target.with_suffix(".py.mutbak") for target in targets}
    for target in targets:
        shutil.copyfile(target, backups[target])
    results = []
    try:
        for label in chosen:
            old, new = mutants[label]
            target = OTHER_TARGETS.get(label, TARGET)
            text = target.read_text(encoding="utf-8")
            if text.count(old) != 1:
                results.append((label, f"NOT APPLIED (pattern found {text.count(old)} times)"))
                continue
            target.write_text(text.replace(old, new), encoding="utf-8", newline="\n")
            run = subprocess.run(pytest_command(), capture_output=True, text=True)
            shutil.copyfile(backups[target], target)
            if sha(target) != original[target]:
                raise RuntimeError(f"restore failed after {label}")
            last = last_line(run.stdout)
            kind = classify(run.returncode, run.stdout)
            if kind == "KILLED":
                outcome = f"KILLED  ({last}) by {first_failure(run.stdout)}"
            elif kind == "SURVIVED":
                outcome = f"SURVIVED  ({last})"
            else:
                errors = len(ERRORED.findall(run.stdout))
                outcome = (
                    f"HARNESS ERROR (pytest exit {run.returncode}, {errors} ERROR lines)  ({last})"
                )
            results.append((label, outcome))
    finally:
        for target in targets:
            shutil.copyfile(backups[target], target)
            backups[target].unlink()
    for target in targets:
        print(f"target {target}, sha256 {original[target][:16]}")
    print(f"tests {TESTS}")
    for label, outcome in results:
        print(f"{label:52} {outcome}")
    outcomes = [outcome for _, outcome in results]
    if selftest:
        passed = len(outcomes) == 1 and outcomes[0].startswith("HARNESS ERROR")
        print(
            "self-test passes: a run pytest could not judge is not counted as killed"
            if passed
            else "SELF-TEST FAILS: a broken collection was not reported as a harness error"
        )
        return 0 if passed else 1
    killed = sum(o.startswith("KILLED") for o in outcomes)
    print(
        f"{len(outcomes)} mutants: {killed} killed, "
        f"{sum(o.startswith('SURVIVED') for o in outcomes)} survived, "
        f"{sum(o.startswith('HARNESS ERROR') for o in outcomes)} harness errors, "
        f"{sum(o.startswith('NOT APPLIED') for o in outcomes)} not applied"
    )
    return exit_code(outcomes)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
