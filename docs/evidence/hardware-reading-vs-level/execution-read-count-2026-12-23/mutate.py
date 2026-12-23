"""Mutation check of ``scripts/hardware_execution_read.py`` (Issue #125, amendment 43's part 1).

    python <this file> --python <interpreter>
        --work <empty folder> --out <file>

Every mutant replaces one piece of text, which must occur exactly once, in its own
``git archive`` copy of HEAD, so the checkout is never edited. Three copies run at a time.
``killed`` is pytest exit 1,
``survived`` is exit 0, and anything else is a harness error. Exits 1 on a harness error or on an
outcome that differs from its prediction.
"""

from __future__ import annotations

import argparse
import io
import os
import subprocess
import tarfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

TARGET = "scripts/hardware_execution_read.py"
TESTS = "tests/test_hardware_execution_read.py"

# (name, text to replace, replacement, prediction)
MUTANTS: tuple[tuple[str, str, str, str], ...] = (
    ("C00 control: no change", "", "", "survived"),
    (
        "M01 any difference below a tolerance is ignored",
        "if held != returned:",
        "if abs(held - returned) > 1e-9 * abs(held):",
        "killed",
    ),
    (
        "M02 the last quantity is not compared",
        "for j, quantity in enumerate(QUANTITIES):\n                held",
        "for j, quantity in enumerate(QUANTITIES[:-1]):\n                held",
        "killed",
    ),
    (
        "M03 the control's gaps are not looked for",
        "        *_missing(CONTROL, control, qubits),\n",
        "",
        "killed",
    ),
    (
        "M04 the read's gaps are not looked for",
        "        *_missing(IBM, read, qubits),\n",
        "",
        "killed",
    ),
    (
        "M05 only the first qubit is read",
        "    return qubits\n",
        "    return qubits[:1]\n",
        "killed",
    ),
    ("M06 no comparable day gives 0", "if compared else None", "if compared else 0", "killed"),
    (
        "M07 the figure is out of the scored days",
        'for day in days if day["compared"]]',
        "for day in days]",
        "killed",
    ),
    (
        "M08 an open run is counted",
        "if not (jobs_dir / CLOSED_NAME).exists():",
        "if False:",
        "killed",
    ),
    (
        "M09 the control file's time is not checked",
        'if record.time.isoformat() != named["time"]:',
        "if False:",
        "killed",
    ),
    (
        "M10 the control is read at the archive's tip",
        '_git_json(repo, sha, named["path"])',
        '_git_json(repo, "HEAD", named["path"])',
        "killed",
    ),
    (
        "M11 an error reads as missing values",
        '_reason(IBM, "an error", str(document["error"]))',
        '_reason(IBM, "missing values", str(document["error"]))',
        "killed",
    ),
    (
        "M12 only the first reason is kept",
        '"reasons": reasons,',
        '"reasons": reasons[:1],',
        "killed",
    ),
    (
        "M13 a qubit the read lacks stops the count",
        'if qubit < len(record.values) else float("nan")',
        "",
        "killed",
    ),
    (
        "M14 another backend's read is accepted",
        "return _live_record(document, datetime.now(UTC), BACKEND), []",
        "return _live_record(document, datetime.now(UTC), "
        'document.get("backend_name", BACKEND)), []',
        "killed",
    ),
    ("M15 the output is overwritten", "if args.out.exists():", "if False:", "killed"),
    (
        "M16 a day with no Arm A row is let through",
        "    if not qubits:\n",
        "    if False:\n",
        "killed",
    ),
)


def _run(job: tuple[int, tuple[str, str, str, str]], python: str, work: Path, tree: bytes) -> str:
    index, (_, old, new, _) = job
    copy = work / f"m{index:02d}"
    with tarfile.open(fileobj=io.BytesIO(tree)) as archive:
        archive.extractall(copy, filter="data")
    target = copy / TARGET
    text = target.read_text(encoding="utf-8")
    if old:
        if text.count(old) != 1:
            return f"harness error (text found {text.count(old)} times)"
        target.write_text(text.replace(old, new), encoding="utf-8", newline="\n")
    # The script records git state, so each copy is a repository of its own.
    git = ["git", "-c", "user.name=mutation", "-c", "user.email=mutation@localhost"]
    git += ["-c", "core.autocrlf=false", "-c", "commit.gpgsign=false"]
    for step in (["init", "-q"], ["add", TARGET], ["commit", "-qm", "copy"]):
        subprocess.run([*git, *step], cwd=copy, check=True, capture_output=True)
    env = {**os.environ, "PYTHONPATH": "src", "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1"}
    command = [python, "-m", "pytest", TESTS, "-q", "-x", "-p", "no:cacheprovider"]
    code = subprocess.run(command, cwd=copy, env=env, capture_output=True).returncode
    return {0: "survived", 1: "killed"}.get(code, f"harness error (pytest exit {code})")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--python", required=True)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    tree = subprocess.check_output(
        [
            "git",
            "archive",
            "HEAD",
            "src",
            "scripts",
            "tests",
            "pyproject.toml",
            "docs/evidence/feature-distribution",
        ]
    )
    with ThreadPoolExecutor(3) as pool:
        outcomes = list(
            pool.map(lambda job: _run(job, args.python, args.work, tree), enumerate(MUTANTS))
        )
    lines = [f"HEAD {head}"]
    wrong = 0
    for (name, _, _, predicted), outcome in zip(MUTANTS, outcomes, strict=True):
        wrong += outcome != predicted
        lines.append(f"{name}: {outcome} (predicted {predicted})")
    lines.append(f"{len(MUTANTS) - 1} mutants and a control; {wrong} against the prediction")
    args.out.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print(lines[-1])
    return int(wrong > 0)


if __name__ == "__main__":
    raise SystemExit(main())
