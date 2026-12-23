"""Mutation check of ``scripts/train_anfis.py`` (Issue #60, FR-15 and FR-16).

    python docs/evidence/first-anfis-fit/mutate.py --python <interpreter>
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

TARGET = "scripts/train_anfis.py"
TESTS = "tests/test_train_anfis.py"

# (name, text to replace, replacement, prediction)
MUTANTS: tuple[tuple[str, str, str, str], ...] = (
    ("C00 control: no change", "", "", "survived"),
    (
        "M01 later rows are not dropped",
        "data.time_split(until)[0] if data.timestamps[-1] >= until else data",
        "data",
        "killed",
    ),
    (
        "M02 the spread is read from every row",
        'if row["qubit_digest"] in wanted\n        ]\n'
        "    if len(spreads) != len(gradient.provenance)",
        "]\n    if not wanted",
        "killed",
    ),
    (
        "M03 the grid is built from half the gradient rows",
        "ablation.SurveyTable(gradient.features,",
        "ablation.SurveyTable(gradient.features[::2],",
        "killed",
    ),
    ("M04 coherence is read as seconds", 'coherence_unit="us"', 'coherence_unit="s"', "killed"),
    ("M05 no early stopping", "validation=cut.early", "validation=None", "killed"),
    ("M06 stops on the gradient rows", "validation=cut.early", "validation=cut.gradient", "killed"),
    ("M07 the ridge is not passed on", "ridge=args.ridge,\n        seed", "seed", "killed"),
    (
        "M08 the constant is the scored rows' own mean",
        "gradient.targets.mean(axis=0)",
        "rows.targets.mean(axis=0)",
        "killed",
    ),
    (
        "M09 the line has no bias",
        "np.ones(len(data.timestamps))",
        "np.zeros(len(data.timestamps))",
        "killed",
    ),
    (
        "M10 the fitted figure is the warm start's",
        "evaluate_rmse(fitted, rows)",
        "evaluate_rmse(anchored, rows)",
        "killed",
    ),
    (
        "M11 the seed walk takes the first draw",
        "if not _is_identity(",
        "if True or not _is_identity(",
        "killed",
    ),
    (
        "M12 any identity row rejects a draw",
        "return all(is_identity",
        "return any(is_identity",
        "killed",
    ),
    ("M13 an existing file is overwritten", "if path.exists():", "if False:", "killed"),
    ("M14 split may equal until", "if split >= until:", "if split > until:", "killed"),
    (
        "M15 the clamp box is the full range",
        "low, high = survey.clamp",
        "low, high = survey.samples.min(axis=0), survey.samples.max(axis=0)",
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
