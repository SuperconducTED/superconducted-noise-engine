"""Mutation check of #125 amendment 42's code (2026-12-06): what a score records.

    python docs/evidence/hardware-reading-vs-level/amendment-42-2026-12-06/mutate_a42.py \
        --root . --python <interpreter> --out <file>

Each mutant replaces one piece of text in `scripts/hardware_submit.py`, which must occur exactly
once. It then runs the scorer tests listed in `scorer-tests.txt` (beside this script) and restores
the file from the bytes read before the edit. Those tests run Aer for Arm B, so on the laptop this
runs in a window with the heavy applications closed.

Classification (stricter than `mutate_f6.py`, after @BurakOztekin's finding on PR #143,
2026-12-02):
- `killed`: pytest exits 1 with at least one `FAILED` line and no `ERROR` line in its `-rfE`
  summary;
- `survived`: exit 0;
- `harness error`: anything else, including an exit 1 that comes from setup or teardown errors
  alone.

The control `C00` makes the module fail to import. Its prediction is exit 4: the selection is node
ids, and a node id whose module does not import is a usage error ("found no collectors"), as
`day-15-2026-11-25/control_probe.sh` showed on 2026-12-01. The script exits 1 when any outcome
differs from its prediction, or when a mutant is a harness error.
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
    for line in (HERE / "scorer-tests.txt").read_text(encoding="utf-8").splitlines()
    if line.strip()
)

PROPS_WRITE = '    write_json_lf(job_dir / "properties-at-execution.json", historical)\n'
CONTROL_RECORD = '{"path": control.path, "time": control.time.isoformat()}'

# (name, text to replace, replacement, prediction, why)
MUTANTS: tuple[tuple[str, str, str, str, str], ...] = (
    (
        "C00 control: the module does not import",
        "import numpy as np\n",
        "import numpy as np\nimport no_such_module_a42\n",
        "harness error (pytest exit 4)",
        "node ids whose module does not import are a usage error, exit 4 (control_probe.sh)",
    ),
    (
        "A01 archive_sha left out of operations.json",
        '        "archive_sha": archive_sha,\n',
        "",
        "killed",
        "the key-set test (no score in the jobs folder) and the three amendment-42 tests read it",
    ),
    (
        "A02 the ref name recorded instead of the commit",
        '        "archive_sha": archive_sha,\n',
        '        "archive_sha": ARCHIVE_REF,\n',
        "killed",
        "the tests compare it with ARCHIVE_SHA",
    ),
    (
        "A03 main passes the ref, not the commit it resolved",
        "            archive_sha=sha,\n",
        "            archive_sha=args.ref,\n",
        "killed",
        "the command-line test: the resolved value is 's' * 40, args.ref is ARCHIVE_REF",
    ),
    (
        "A04 the control file chosen at the scoring time, not t_execute",
        "    control = _latest_file(collected.files, t_execute)\n",
        "    control = _latest_file(collected.files, now())\n",
        "killed",
        "after.json would be recorded: the boundary test, the null test, the key-set test",
    ),
    (
        "A05 the control file chosen at t_s",
        "    control = _latest_file(collected.files, t_execute)\n",
        "    control = _latest_file(collected.files, t_s)\n",
        "killed",
        "an archived day before t_s would be recorded: the boundary test, the key-set test",
    ),
    (
        "A06 control_file always null",
        f"None if control is None else {CONTROL_RECORD}",
        "None",
        "killed",
        "the boundary test and the key-set test expect a file",
    ),
    (
        "A07 the control file's path left out",
        CONTROL_RECORD,
        '{"time": control.time.isoformat()}',
        "killed",
        "the boundary test and the key-set test compare the whole record",
    ),
    (
        "A08 t_execute recorded as the control file's time",
        '"time": control.time.isoformat()}',
        '"time": t_execute.isoformat()}',
        "killed",
        "only the key-set test: its control file is stamped 5 minutes before t_execute (the "
        "boundary test's file is stamped exactly t_execute, so it cannot tell)",
    ),
    (
        "A09 None not replaced by the marker",
        '    if historical is None:\n        historical = {"none_returned": True}\n',
        "",
        "killed",
        "the marker test: the file would hold null",
    ),
    (
        "A10 the marker case not written at all",
        PROPS_WRITE,
        '    if "none_returned" not in historical:\n' + "    " + PROPS_WRITE,
        "killed",
        "the marker test: no file to read",
    ),
    (
        "A11 the read never asked for",
        "        historical = device.properties_at(t_execute)\n",
        "        historical = None\n",
        "killed",
        "the read written as returned ({'asked_for': ...}); the error test's file has no error",
    ),
    (
        "E12 the control file's time put through UTC again",
        '"time": control.time.isoformat()}',
        '"time": control.time.astimezone(UTC).isoformat()}',
        "survived",
        "equivalent: _timestamp already returns the time in UTC, so the string is the same",
    ),
)

FAILED = re.compile(r"^FAILED (\S+)", re.MULTILINE)
ERRORED = re.compile(r"^ERROR (\S+)", re.MULTILINE)


def classify(code: int, stdout: str) -> str:
    """The outcome alone; the count of ``ERROR`` lines goes in its own column.

    Run 1 (`mutate_a42.run1.out.txt`) appended that count to the outcome, so the control's
    outcome read "harness error (pytest exit 4), 1 errors" and did not equal its prediction
    although its exit code did. Changed after run 1, before run 2.
    """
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
