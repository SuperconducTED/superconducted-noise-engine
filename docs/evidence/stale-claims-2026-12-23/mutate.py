"""Mutation check of ``scripts/check_stale_claims.py`` (Issue #153).

    python docs/evidence/stale-claims-2026-12-23/mutate.py --python <interpreter>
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

TARGET = "scripts/check_stale_claims.py"
TESTS = "tests/test_check_stale_claims.py"

# (name, text to replace, replacement, prediction)
MUTANTS: tuple[tuple[str, str, str, str], ...] = (
    # M21 is equivalent: a retired row's id is NC-R..., which the row pattern does not match.
    ("C00 control: no change", "", "", "survived"),
    ("M01 overdue at 90 days", "row.age > MAX_AGE_DAYS", "row.age >= MAX_AGE_DAYS", "killed"),
    ("M02 the limit is 91 days", "MAX_AGE_DAYS: Final = 90", "MAX_AGE_DAYS: Final = 91", "killed"),
    (
        "M03 any mention of Rule 7 exempts",
        'r"\\*\\*Rule 7, \\d{4}-\\d{2}-\\d{2}"',
        'r"Rule 7"',
        "killed",
    ),
    (
        "M04 the marker needs no date",
        'r"\\*\\*Rule 7, \\d{4}-\\d{2}-\\d{2}"',
        'r"\\*\\*Rule 7"',
        "killed",
    ),
    (
        "M05 the marker is read anywhere in the row",
        "_MARKER.search(notes)",
        "_MARKER.search(line)",
        "killed",
    ),
    ("M06 any word STALE is a flag", 'r"\\*\\*STALE\\*\\*"', 'r"STALE"', "killed"),
    (
        "M07 the earliest date counts",
        "return max(dates, default=None)",
        "return min(dates, default=None)",
        "killed",
    ),
    (
        "M08 an impossible date stops the check",
        "        except ValueError:\n            continue\n",
        "        except KeyError:\n            continue\n",
        "killed",
    ),
    ("M09 an escaped pipe splits a cell", 'r"(?<!\\\\)\\|"', 'r"\\|"', "killed"),
    ("M10 tomorrow is a fault", "if row.age < -1:", "if row.age < 0:", "killed"),
    ("M11 two days ahead is allowed", "if row.age < -1:", "if row.age < -2:", "killed"),
    (
        "M12 a flag on a fresh row passes",
        "if flag and (exempt or not old):",
        "if flag and exempt:",
        "killed",
    ),
    (
        "M13 a flag on an anchor passes",
        "if flag and (exempt or not old):",
        "if flag and not old:",
        "killed",
    ),
    ("M14 every overdue row fails with a base", "before.get(name) != line", "True", "killed"),
    (
        "M15 a new overdue row passes",
        "before.get(name) != line",
        "before.get(name, line) != line",
        "killed",
    ),
    (
        "M16 overdue rows alone exit 1",
        "return 1 if report.faults else 0",
        "return 1 if report.faults or report.unflagged else 0",
        "killed",
    ),
    ("M17 faults exit 0", "return 1 if report.faults else 0", "return 0", "killed"),
    ("M18 the base is ignored", "args.today, base)", "args.today, None)", "killed"),
    (
        "M19 the warning is printed outside GitHub",
        'if report.unflagged and os.environ.get("GITHUB_ACTIONS") == "true":',
        "if report.unflagged:",
        "killed",
    ),
    ("M20 a table with no active row passes", "if report.rows == 0:", "if False:", "killed"),
    (
        "M21 the retired table is read too",
        "inside = line.strip() == _ACTIVE",
        'inside = line.strip() in (_ACTIVE, "## Retired claims")',
        "survived",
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
