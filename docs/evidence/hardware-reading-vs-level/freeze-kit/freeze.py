"""Turn the draft pre-registration of #125 into the frozen text. Commits nothing.

    python <this file> --first-day 2026-12-29 --merge-165 <sha> --merge-169 <sha> --merge-173 <sha> \\
        --merge-cloud <sha> --fallback-account "<whose>" --decided <date>

Run from the clone's root with ``PYTHONPATH=".;src"``, on a branch from ``main`` that holds the four
merges, on a clean tree, after ``git fetch origin``.

The freezing instant is a rule and not a choice: 09:00 UTC on the day before the first day. The
archive commit is the last first-parent ``calibration-data`` commit made at or before it. Exits 2 when
a condition fails. The pre-registration is written last, after the controls; if the script dies between
the two, delete the ``freeze-<date>`` folder it made and run it again: the rule gives the same controls.
"""

# ruff: noqa: E501  (the templates below are Markdown table rows, which cannot be wrapped)

from __future__ import annotations

import argparse
import hashlib
import subprocess
import sys
from collections.abc import Sequence
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path

from scripts import hardware_test_predictors as predictors
from scripts.hardware_submit import N_JOBS

PREREG = Path("docs/roadmap/2026-10-24-issue-125-preregistration.md")
EVIDENCE = Path("docs/evidence/hardware-reading-vs-level")
ARCHIVE = "refs/remotes/origin/calibration-data"
LOCKS = Path("scripts/hardware_cloud_lock")
PR_142_MERGE = "413786ef"
DRAFT_STATUS = """**Status**: **DRAFT, not frozen. Nothing
here is in force.** The commit that freezes it changes this line to "Frozen at `<commit>`" and is
made only after all of section 6 is done · """
HEADER_END = "`docs/evidence/hardware-reading-vs-level/` (NC-087 to NC-091)\n"


class NotReadyError(RuntimeError):
    """A condition for freezing does not hold."""


def git(*args: str) -> str:
    done = subprocess.run(["git", *args], capture_output=True, encoding="utf-8")
    if done.returncode != 0:
        raise NotReadyError(f"git {' '.join(args)}: {done.stderr.strip()}")
    return done.stdout.strip()


def check_code(merges: dict[str, str]) -> dict[str, str]:
    """Every merge is in HEAD, and every hardware script is the one its merge holds."""
    full = {name: git("rev-parse", f"{sha}^{{commit}}") for name, sha in merges.items()}
    for name, sha in full.items():
        if git("merge-base", sha, "HEAD") != sha:
            raise NotReadyError(f"HEAD does not hold {name} ({sha})")
    pins = {
        "scripts/hardware_test_predictors.py": "PR #142",
        "scripts/hardware_reading_vs_level.py": "PR #142",
        "scripts/hardware_t1_check.py": "PR #142",
        "scripts/hardware_submit.py": "PR #169",
        "scripts/hardware_daily.py": "PR #169",
        "scripts/hardware_schedule.ps1": "PR #169",
        "scripts/hardware_lookup.py": "PR #173",
    }
    for path, name in pins.items():
        if git("rev-parse", f"HEAD:{path}") != git("rev-parse", f"{full[name]}:{path}"):
            raise NotReadyError(f"{path} differs from {name}'s merge")
    return full


def replace_once(text: str, old: str, new: str) -> str:
    if text.count(old) != 1:
        raise NotReadyError(f"found {text.count(old)} times, not once: {old[:60]!r}")
    return text.replace(old, new)


def frozen_text(text: str, values: dict[str, str]) -> str:
    """The pre-registration with its header frozen, amendments 44 and 45, and section 6.9."""
    status = (
        "**Status**: **Frozen** by the commit that wrote this line (amendment 22 says why it cannot "
        "name\nitself) · "
    )
    header = """
**First day**: `{first}` · **Job 14**: `{last}` · **Day 15, the report**: `{report}`

**Controls SHA-256**: `{controls_sha}` · **Controls file**: `{controls_path}`
"""
    amendments = """### 3.19 The freezing commit's values, {today}

Appended by the freezing commit, before any QPU job. No decision rule, threshold or null value changes.

44. **The machine and the sealed folder** (the lead's decision, {decided}). Every morning runs on a new GitHub-hosted
    Linux runner, where amendment 18 says "the laptop". What builds, submits, scores and reports is this commit's code,
    with the package versions this commit lists. The workflow and the wrapper that start it come from `main` on that day;
    they decide nothing fixed here, and any change to them during the run is recorded with its date and reason. A
    Cloudflare Worker asks for the run, and a person may ask as well. The first run to push the day's claim to
    `data/hardware-125` does the morning and any other run stops, so the routine's submission step runs at most once a
    day. A morning that fails after its claim is a failed day in amendment 18's sense and is not run again. Day 15, which
    submits nothing, may be repeated.

    Besides what amendment 27 names, the data branch receives, each morning, the sealed folder in encrypted form. The
    key is a secret of the repository. Before day 15 only the morning's own run and the workflow's `check` mode use it,
    and neither prints what it opens. Anyone who can change the repository's workflows could read it, so until day 15 the
    seal rests on the team's agreement as well as on the encryption.
45. **Rows of section 2 still marked open.** "Bootstrap unit" (amendment 8, "proposed, not frozen"): the decision rule
    uses amendment 25's batch means, and blocks of 3 days stay as the sensitivity it names. "Band in Arm B" (amendment
    4) and "Decision rule", both "under Bengisu's review": @bengisucvd approved sections 3.11 and 3.12 as they stood at
    `ae2f4884` on 2026-11-08. What came after is the lead's decision and not her review: amendment 37, on her
    re-review, and amendment 43's part 2, taken in her place (section 3.18).

| Value | Frozen as |
| --- | --- |
| Freezing instant and archive | {at}, `calibration-data` @ `{ref}`: by rule, 09:00 UTC on the day before the first day and the last commit made by then |
| The four controls, in order | {controls} |
| Marked not operational at the freeze; skipped | {marked}; {skipped} |
| Predictors, offline half, `T1` check | PR #142's merge, `{pr142}` |
| Submission, daily routine, schedule | PR #169's merge, `{pr169}` |
| The operator's look-up (amendment 41) | PR #173's merge, `{pr173}` |
| `rep_delay`, `init_qubits`, options (amendments 7, 16, 17) | 500 µs, on; dynamical decoupling and twirling off; classified measurement |
| Workflow, wrapper and clock, as first used | the cloud PR's merge, `{prcloud}` |
| Package versions, main and `T1` check | `{lock_main}`, SHA-256 `{lock_main_sha}`; `{lock_t1}`, SHA-256 `{lock_t1_sha}` |
| Submitting account | the lead's, held as the repository's secret |
| Fallback account, before job 2 | {fallback}; only if the lead's cannot submit, under its own key, the first day of use written in the log |

"""
    state = """### 6.9 At the freezing commit, {today}

Appended; the tables above are not edited.

| Item | State |
| --- | --- |
| Pre-registration, day floor and look-up (PRs #165, #169, #173) | merged: `{pr165}`, `{pr169}`, `{pr173}` |
| The machine; the fallback account | named in section 3.19 |
| The controls at the freezing ref (proposal D, amendment 37's test) | run by this commit |
| Amendment 40's count after day 15 | not needed for the freeze; due before day 15's report |
| The key, the data branch, the account's QPU time | checked on the runner after this commit, by the workflow's `check` mode |

"""
    text = replace_once(text, DRAFT_STATUS, status)
    text = replace_once(text, HEADER_END, HEADER_END + header.format(**values))
    text = replace_once(
        text, "## 4. The budget\n", amendments.format(**values) + "## 4. The budget\n"
    )
    return replace_once(text, "## 7. Related\n", state.format(**values) + "## 7. Related\n")


def main(argv: Sequence[str] | None = None, *, now: datetime | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--first-day", type=date.fromisoformat, required=True)
    for number in (165, 169, 173):
        parser.add_argument(f"--merge-{number}", required=True)
    parser.add_argument("--merge-cloud", required=True)
    parser.add_argument("--fallback-account", required=True)
    parser.add_argument("--decided", type=date.fromisoformat, required=True)
    args = parser.parse_args(argv)
    now = now or datetime.now(UTC)
    at = datetime.combine(args.first_day - timedelta(days=1), time(9), tzinfo=UTC)
    out = EVIDENCE / f"freeze-{at:%Y-%m-%d}"
    try:
        if not args.fallback_account.strip():
            raise NotReadyError("the fallback account must be named")
        if now < at:
            raise NotReadyError(f"the freezing instant is {at.isoformat()}, and it is {now}")
        if now >= at + timedelta(hours=18, minutes=45):
            raise NotReadyError(
                f"job 1's window is open or past: choose a later first day than {args.first_day}"
            )
        if git("status", "--porcelain"):
            raise NotReadyError("the tree is not clean")
        if out.exists():
            raise NotReadyError(f"{out} exists: the controls are drawn once")
        merges = {
            "PR #142": PR_142_MERGE,
            "PR #165": args.merge_165,
            "PR #169": args.merge_169,
            "PR #173": args.merge_173,
            "the cloud PR": args.merge_cloud,
        }
        full = check_code(merges)
        locks = {}
        for name, file in (("lock_main", "venv.txt"), ("lock_t1", "venv-t1.txt")):
            if not (LOCKS / file).is_file():
                raise NotReadyError(f"{LOCKS / file} is missing")
            locks[name] = (LOCKS / file).as_posix()
            locks[f"{name}_sha"] = hashlib.sha256((LOCKS / file).read_bytes()).hexdigest()
        ref = git("rev-list", "-1", "--first-parent", f"--before={at.isoformat()}", ARCHIVE)
        text = PREREG.read_text(encoding="utf-8")
        for taken in ("### 3.19 ", "\n44. ", "\n45. ", "### 6.9 "):
            if taken in text:
                raise NotReadyError(f"{taken.strip()!r} is taken: renumber this script's text")
        for needed in (DRAFT_STATUS, HEADER_END):
            replace_once(text, needed, needed)
        command = ["--mode", "controls", "--ref", ref, "--at", at.isoformat(), "--out", str(out)]
        try:
            code = predictors.main(command)
        except subprocess.CalledProcessError as exc:
            said = exc.stderr or b""
            said = said if isinstance(said, str) else said.decode("utf-8", "replace")
            raise NotReadyError(
                f"the controls run died in {exc.cmd}, exit {exc.returncode}: {said.strip()}"
            ) from exc
        if code != 0:
            raise NotReadyError("the controls run failed")
        path = out / "controls.json"
        controls, digest = predictors.load_controls(path, backend="ibm_fez")
        marked = controls["not_operational_at_freeze"]
        frozen = frozen_text(
            text,
            {
                "first": f"{args.first_day}",
                "last": f"{args.first_day + timedelta(days=N_JOBS - 1)}",
                "report": f"{args.first_day + timedelta(days=N_JOBS)}",
                "today": f"{now:%Y-%m-%d}",
                "controls_sha": digest,
                "controls_path": path.as_posix(),
                "decided": f"{args.decided}",
                "fallback": args.fallback_account,
                "at": at.isoformat(),
                "ref": ref,
                "controls": ", ".join(str(c["qubit"]) for c in controls["controls"]),
                "marked": ", ".join(map(str, marked["qubits"])) or "none",
                "skipped": ", ".join(map(str, marked["skipped"])) or "none",
                "pr142": full["PR #142"],
                "pr165": full["PR #165"],
                "pr169": full["PR #169"],
                "pr173": full["PR #173"],
                "prcloud": full["the cloud PR"],
                **locks,
            },
        )
        PREREG.write_text(frozen, encoding="utf-8", newline="\n")
    except NotReadyError as exc:
        print(f"not frozen: {exc}", file=sys.stderr)
        return 2
    print(f"written, not committed: {PREREG.as_posix()} and {out.as_posix()}/")
    print(f"controls: {path.as_posix()}  sha256 {digest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
