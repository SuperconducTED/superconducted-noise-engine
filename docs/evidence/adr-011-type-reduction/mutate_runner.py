"""Mutation check of the 2026-12-11 change to the mutation runner and the runbook (PR #143).

    python docs/evidence/adr-011-type-reduction/mutate_runner.py --python <interpreter> --out <file>

From the repository root. Each mutant replaces one piece of text, which must occur exactly once, in
the file it names: ``mutate.py``, ``runbook-2026-12-11.sh``, or for the control the test file.
It then runs ``tests/test_type_reduction_mutate.py`` and restores the file from the bytes read
before the edit. Classification, as ``mutate.py`` now has it:

- ``killed``: pytest exits 1 with at least one ``FAILED`` line and no ``ERROR`` line in its ``-rfE``
  summary;
- ``survived``: exit 0;
- ``harness error``: anything else.

The control ``C00`` makes the test module fail to import. The selection is a test file, so that is
a collection error, pytest exit 2: the outcome ``mutate.selftest.out.txt`` records for X00, the
control of ``mutate.py``. The script exits 1 when any outcome differs from its prediction.

Changed after its commit and before any run: C00's text was ``import pytest`` alone, which also
occurs inside the plugin source the tests write, and the script refused to start (each text must
occur exactly once). It now includes the next statement.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import re
import subprocess
from pathlib import Path

HERE = Path("docs/evidence/adr-011-type-reduction")
RUNNER = HERE / "mutate.py"
RUNBOOK = HERE / "runbook-2026-12-11.sh"
TESTS = Path("tests/test_type_reduction_mutate.py")
STRICT = "    if returncode == 1 and FAILED.search(stdout) and not ERRORED.search(stdout):\n"

# (name, file, text to replace, replacement, prediction, why)
MUTANTS: tuple[tuple[str, Path, str, str, str, str], ...] = (
    (
        "C00 control: the test module does not import",
        TESTS,
        "import pytest\n\nROOT = ",
        "import pytest\nimport no_such_module_c00\n\nROOT = ",
        "harness error (pytest exit 2)",
        "a test file whose import fails is a collection error, exit 2",
    ),
    (
        "R01 ERROR lines ignored",
        RUNNER,
        STRICT,
        "    if returncode == 1 and FAILED.search(stdout):\n",
        "killed",
        "the rule's case 'errors and a failure' reads KILLED",
    ),
    (
        "R02 no FAILED line needed",
        RUNNER,
        STRICT,
        "    if returncode == 1 and not ERRORED.search(stdout):\n",
        "killed",
        "the rule's case 'exit 1 with no summary line' reads KILLED",
    ),
    (
        "R03 the old rule: every exit 1 a kill",
        RUNNER,
        STRICT,
        "    if returncode == 1:\n",
        "killed",
        "three of the rule's cases: setup errors alone, errors and a failure, exit 1 with no"
        " summary line (the plugin run still stops at the baseline)",
    ),
    (
        "R04 a survivor read as a harness error",
        RUNNER,
        '    if returncode == 0:\n        return "SURVIVED"\n',
        '    if returncode == 0:\n        return "HARNESS ERROR"\n',
        "killed",
        "the rule's case 'all passed'",
    ),
    (
        "R05 the baseline's failure not acted on",
        RUNNER,
        "    if baseline.returncode != 0:\n",
        "    if False:\n",
        "killed",
        "the plugin run: no 'baseline' line; M1 is then a harness error, exit 1",
    ),
    (
        "R06 -rfE dropped from the command",
        RUNNER,
        '"-q", "-rfE", "-p"',
        '"-q", "-p"',
        "survived",
        "equivalent: pytest 9's default short summary is -rfE already",
    ),
    (
        "R07 the runbook's compare given the committed file first",
        RUNBOOK,
        '"$E/compare_sweep.py" "$SWEEP" "$COMMITTED"',
        '"$E/compare_sweep.py" "$COMMITTED" "$SWEEP"',
        "killed",
        "the runbook test: compare's first argument is not the sweep's --out",
    ),
    (
        "R08 the runbook without pipefail",
        RUNBOOK,
        "set -euo pipefail\n",
        "set -eu\n",
        "killed",
        "the runbook test looks for set -euo pipefail",
    ),
)

FAILED = re.compile(r"^FAILED (\S+)", re.MULTILINE)
ERRORED = re.compile(r"^ERROR (\S+)", re.MULTILINE)


def classify(code: int, stdout: str) -> str:
    """The outcome alone; the count of ``ERROR`` lines goes in its own column."""
    if code == 0:
        return "survived"
    if code == 1 and FAILED.search(stdout) and not ERRORED.search(stdout):
        return "killed"
    return f"harness error (pytest exit {code})"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--python", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    originals = {path: path.read_bytes() for path in {m[1] for m in MUTANTS}}
    digests = {path: hashlib.sha256(data).hexdigest() for path, data in originals.items()}
    for name, path, old, _new, _prediction, _why in MUTANTS:
        count = originals[path].decode("utf-8").count(old)
        if count != 1:
            raise SystemExit(f"{name}: the text occurs {count} times in {path}")
    env = {k: v for k, v in os.environ.items() if k not in ("PYTEST_ADDOPTS", "PYTEST_PLUGINS")}
    env.update(PYTHONPATH="src", COLUMNS="200")
    command = [args.python, "-m", "pytest", str(TESTS), "-q", "-rfE", "-p", "no:cacheprovider"]
    command += ["-o", "addopts="]

    baseline = subprocess.run(command, env=env, capture_output=True, text=True)
    if baseline.returncode != 0:
        print(f"the unmutated tests do not pass (pytest exit {baseline.returncode})")
        return 1
    lines = [f"baseline: {baseline.stdout.strip().splitlines()[-1].strip('= ')}"]
    lines.append("mutant\tprediction\toutcome\tmatches\terrors\tfailing tests")
    outcomes: list[str] = []
    bad = 0
    for name, path, old, new, prediction, _why in MUTANTS:
        text = originals[path].decode("utf-8")
        try:
            path.write_bytes(text.replace(old, new).encode("utf-8"))
            done = subprocess.run(command, env=env, capture_output=True, text=True)
        finally:
            path.write_bytes(originals[path])
        if hashlib.sha256(path.read_bytes()).hexdigest() != digests[path]:
            raise SystemExit(f"{name}: {path} was not restored")
        outcome = classify(done.returncode, done.stdout)
        outcomes.append(outcome)
        matches = outcome == prediction
        bad += 0 if matches else 1
        failing = sorted({test.split("::", 1)[-1] for test in FAILED.findall(done.stdout)})
        errors = len(ERRORED.findall(done.stdout))
        lines.append(
            f"{name}\t{prediction}\t{outcome}\t{matches}\t{errors}\t{', '.join(failing) or '-'}"
        )
        print(lines[-1], flush=True)

    mutants = outcomes[1:]
    killed = mutants.count("killed")
    survived = mutants.count("survived")
    errors = len(mutants) - killed - survived
    summary = (
        f"{len(mutants)} mutants and 1 control: {killed} killed, {survived} survived, "
        f"{errors} harness errors among the mutants; control {outcomes[0]}; "
        f"{bad} against the prediction"
    )
    lines.append(summary)
    print(summary)
    args.out.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    return 1 if bad or errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
