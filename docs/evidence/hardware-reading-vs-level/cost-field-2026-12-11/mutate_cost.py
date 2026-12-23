"""Mutation check of the QPU time read under either of IBM's names (#125, 2026-12-11).

    python docs/evidence/hardware-reading-vs-level/cost-field-2026-12-11/mutate_cost.py \
        --root . --python <interpreter> --out <file>

Each mutant replaces one piece of text in `scripts/hardware_submit.py`, which must occur exactly
once. It then runs the tests listed in `cost-tests.txt` (beside this script) and restores the file
from the bytes read before the edit. One of those tests scores a job, which runs Aer for Arm B.

Classification as `mutate_a42.py` (amendment 42's PR): `killed` when pytest exits 1 with at least
one `FAILED` line and no `ERROR` line in its `-rfE` summary; `survived` on exit 0; `harness error`
otherwise. The control `C00` makes the module fail to import; the selection is node ids, so its
prediction is exit 4, as `mutate_a42.py`'s control gave in its run 2. The script exits 1 when any
outcome differs from its prediction, or when a mutant is a harness error.

Written with its predictions before its first run, after the code (`e8fc3550`).
"""

from __future__ import annotations

import argparse
import hashlib
import os
import re
import subprocess
from pathlib import Path

TARGET = "scripts/hardware_submit.py"
HERE = Path(__file__).resolve().parent
TESTS = tuple(
    line.strip()
    for line in (HERE / "cost-tests.txt").read_text(encoding="utf-8").splitlines()
    if line.strip()
)

FALLBACK = '    return usage.get("qpu_charge_time_seconds") if value is None else value\n'

# (name, text to replace, replacement, prediction, why)
MUTANTS: tuple[tuple[str, str, str, str, str], ...] = (
    (
        "C00 control: the module does not import",
        "import numpy as np\n",
        "import numpy as np\nimport no_such_module_cost\n",
        "harness error (pytest exit 4)",
        "node ids whose module does not import are a usage error, exit 4",
    ),
    (
        "K01 the fallback to the new name dropped",
        FALLBACK,
        "    return value\n",
        "killed",
        "the two new-name cases of the parametrized test and the new-layout scoring test",
    ),
    (
        "K02 the new name read first",
        '    value = usage.get("quantum_seconds")\n' + FALLBACK,
        '    value = usage.get("qpu_charge_time_seconds")\n'
        '    return usage.get("quantum_seconds") if value is None else value\n',
        "killed",
        "the both-names case (3.0 expected, 7.25 read) and the zero case (0 expected, 5.0 read)",
    ),
    (
        "K03 a zero treated as missing",
        "if value is None else value",
        "if not value else value",
        "killed",
        "the zero case: 0 expected, 5.0 read",
    ),
    (
        "K04 a null usage entry not handled",
        '    usage = metrics.get("usage") or {}\n',
        '    usage = metrics.get("usage", {})\n',
        "killed",
        "the no-usage test: None.get raises AttributeError inside the test",
    ),
    (
        "K05 the score still reads the old name only",
        '        "quantum_seconds": qpu_seconds(fetched.metrics),\n',
        '        "quantum_seconds": fetched.metrics.get("usage", {}).get("quantum_seconds"),\n',
        "killed",
        "the new-layout scoring test reads None in daily-summary.json and operations.json",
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
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--python", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    target = args.root / TARGET
    original = target.read_bytes()
    digest = hashlib.sha256(original).hexdigest()
    text = original.decode("utf-8")
    for name, old, _new, _prediction, _why in MUTANTS:
        if text.count(old) != 1:
            raise SystemExit(f"{name}: the text occurs {text.count(old)} times in {TARGET}")
    env = {**os.environ, "PYTHONPATH": "src", "COLUMNS": "200"}
    env.pop("PYTEST_ADDOPTS", None)
    command = [args.python, "-m", "pytest", *TESTS, "-q", "-rfE", "-p", "no:cacheprovider"]
    command += ["-o", "addopts="]

    baseline = subprocess.run(command, cwd=args.root, env=env, capture_output=True, text=True)
    if baseline.returncode != 0:
        print(f"the unmutated tests do not pass (pytest exit {baseline.returncode})")
        return 1
    lines = [f"baseline: {baseline.stdout.strip().splitlines()[-1].strip('= ')}"]
    lines.append("mutant\tprediction\toutcome\tmatches\terrors\tfailing tests")
    outcomes: list[str] = []
    bad = 0
    for name, old, new, prediction, _why in MUTANTS:
        try:
            target.write_bytes(text.replace(old, new).encode("utf-8"))
            done = subprocess.run(command, cwd=args.root, env=env, capture_output=True, text=True)
        finally:
            target.write_bytes(original)
        if hashlib.sha256(target.read_bytes()).hexdigest() != digest:
            raise SystemExit(f"{name}: {TARGET} was not restored")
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
