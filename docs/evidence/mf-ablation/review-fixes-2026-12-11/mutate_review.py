"""Mutation check of the review fixes to the ADR-019 ablation runner (#62, 2026-12-11).

    python docs/evidence/mf-ablation/review-fixes-2026-12-11/mutate_review.py \
        --root . --python <interpreter> --out <file>

Each mutant replaces one piece of text in `scripts/mf_ablation.py`, which must occur exactly once.
It then runs `tests/test_mf_ablation.py` and restores the file from the bytes read before the
edit. The file's slow tests run Aer on two qubits, so a run takes some minutes.

Classification, as `mutate_a42.py` (PR #169): `killed` when pytest exits 1 with at least one
`FAILED` line and no `ERROR` line in its `-rfE` summary; `survived` on exit 0; `harness error`
otherwise. The control `C00` makes the module fail to import; the selection is a test file, so its
prediction is exit 2, a collection error. The script exits 1 when any outcome differs from its
prediction, or when a mutant is a harness error.

Written with its predictions after the code (`d2319e5c`) and before its first run.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import re
import subprocess
from pathlib import Path

TARGET = "scripts/mf_ablation.py"
TESTS = ("tests/test_mf_ablation.py",)

RATIO = (
    '    ratio = margin / probe_difference if mode == "density_matrix" and probe_difference > 0'
    " else None\n"
)

# (name, text to replace, replacement, prediction, why)
MUTANTS: tuple[tuple[str, str, str, str, str], ...] = (
    (
        "C00 control: the module does not import",
        "from __future__ import annotations\n",
        "from __future__ import annotations\nimport no_such_module_review\n",
        "harness error (pytest exit 2)",
        "a test file whose import fails is a collection error, exit 2",
    ),
    (
        "R01 the collection catches no refusal",
        "        except ShapeRowAbortedError as exc:\n",
        "        except KeyError as exc:\n",
        "killed",
        "the aborted-model test: B's refusal leaves collect_shape_rows",
    ),
    (
        "R02 an aborted model's partial rows kept",
        "                    shape_rows.extend(\n",
        "                    rows.extend(\n",
        "killed",
        "the aborted-model test finds B's first row among the rows",
    ),
    (
        "R03 the empty-noise guard dropped",
        "        if not keys:\n",
        "        if False:\n",
        "killed",
        "the no-noise install test expects the refusal",
    ),
    (
        "R04 the finiteness guard raises a plain ValueError",
        '            raise ShapeRowAbortedError(f"{shape}: target defect',
        '            raise ValueError(f"{shape}: target defect',
        "killed",
        "the guards test expects ShapeRowAbortedError for a NaN member",
    ),
    (
        "R05 the non-finite-result guard raises a plain ValueError",
        "                raise ShapeRowAbortedError(\n",
        "                raise ValueError(\n",
        "killed",
        "the non-finite-result test expects ShapeRowAbortedError",
    ),
    (
        "R06 identity within a tolerance",
        "np.array_equal(first_values, found)",
        "np.allclose(first_values, found, atol=1e-4)",
        "killed",
        "the identity test: Gaussian and tanh outputs differ by about 1.7e-5, so they would group",
    ),
    (
        "R07 identity across types",
        "first_interval == interval and ",
        "",
        "survived",
        "equivalent on the committed survey: no type-1 model's outputs equal IntervalGaussianMF's",
    ),
    (
        "R08 rank ignores the identical groups",
        "    groups = {name: tuple(group) for group in identical for name in group}\n",
        "    groups: dict[str, tuple[str, ...]] = {}\n",
        "killed",
        "the one-candidate test: b and c tie, no winner",
    ),
    (
        "R09 candidates in input order",
        "    shapes = tuple(sorted(shapes, key=lambda shape: means[shape]))\n",
        "",
        "killed",
        "the density-matrix ranking test expects (b, c, a), and the merged test (b = c, a)",
    ),
    (
        "R10 the ratio is the bare margin",
        RATIO,
        RATIO.replace("margin / probe_difference", "margin"),
        "killed",
        "the density-matrix ranking test expects 0.10 / 0.5 = 0.2",
    ),
    (
        "R11 coherence read in seconds",
        'coherence_unit="us")\n',
        'coherence_unit="s")\n',
        "killed",
        "the target test compares with feature_target_fn in microseconds",
    ),
    (
        "R12 untracked files count as dirty",
        '["git", "status", "--porcelain", "--untracked-files=no"]',
        '["git", "status", "--porcelain"]',
        "killed",
        "the code-state test adds an untracked file and expects clean",
    ),
    (
        "R13 the survey path with the system's separator",
        '"path": PurePosixPath(*survey.parts).as_posix(),',
        '"path": str(survey),',
        "killed",
        "on Windows, where this runs: docs\\\\survey.tsv; equivalent on POSIX",
    ),
    (
        "R14 the thread setting not read",
        'os.environ.get("OMP_NUM_THREADS")',
        "None",
        "killed",
        "the thread test sets OMP_NUM_THREADS=1",
    ),
    (
        "R15 an aborted model exits 0",
        "    return 3 if aborted else 0\n",
        "    return 0\n",
        "survived",
        "untested: main needs the calibration-data ref, which no test reads",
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
