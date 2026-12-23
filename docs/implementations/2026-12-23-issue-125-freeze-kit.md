# 2026-12-23: #125, a freeze that cannot be half done: the freeze script and the preflight

**Author:** Mert Efe Şensoy. **Issue:** #125. **Branch:** `mert/issue-125-freeze-kit`, from `main` @ `fa727925`. This part is committed before any script.

## Problem

The freezing commit and the desktop's setup fall on one day, 2026-12-28, for a first job at 03:45 UTC on 2026-12-29. A mistake in either costs day 1, and no morning is
repeated. Read against the code on 2026-12-23:

- **The guard's status check already passes on the draft.** `check_frozen` searches the whole pre-registration for `**Status**: **Frozen`, and amendment 22 quotes that text.
  Only the missing controls hash refuses a submit today. The code is not changed now, because that moves PR #169's review target. The kit checks the header line itself.
- **The guard never runs in a rehearsal** (`hardware_submit.py`, `if args.mode == "build" and not local`). Unit tests cover it; its first run on the real setup would be job 1.
- **Nothing compares `--first-day` with the pre-registration.**
- **`main` has moved since `fc31b7c0`**, the commit the desktop rehearses. Of the 28 files the run loads, four differ. `iter_archive` and `resolve_archive_ref`, the functions
  the run uses from the changed `training/dataset.py`, do not. The pinned requirements do.

## What is built

Both in `docs/evidence/hardware-reading-vs-level/freeze-kit/`.

**`freeze.py`** turns the draft into the frozen text, on a branch from `main` after #165, #169 and #173 merge. Every open value is a required argument, so none can be left blank.
It refuses a dirty tree, a missing merge, or a hardware script that differs from the merge it is pinned to. It runs `--mode controls`, writes the header lines, amendments 44 and 45
and section 6.9, and commits nothing.

- **The freezing instant is fixed by rule, before any controls are seen:** 09:00 UTC on the day before the first day, at the last first-parent `calibration-data` commit made at
  or before it. The script derives both and refuses to run earlier, so the controls cannot be drawn again until they please.

**`preflight.py`** takes the scheduled task's own arguments, runs the real functions and submits nothing: the guard, the header, the first day, the folders, the data branch and a dry
push, the `T1` environment, the archive's age, and the account (status, `rep_delay`, live capture, a past-time read, usage). It never calls `build`, which would write `missed.json` after 04:45 UTC and
submit inside the window. The token never reaches its output.

## Alternatives rejected

- **Editing the pre-registration by hand on the day:** eleven places, under time pressure.
- **A draft with a rehearsal's hash in it:** that text would open the guard. No mock freeze is pushed.
- **Fixing the status check now:** see above. Worth a follow-up after the run.

## Predictions

1. On a throwaway merge of the three PRs onto `main`, the hardware tests pass.
2. A mock freeze on that merge passes `check_frozen`. A short SHA, an untracked file, another controls file and the unfrozen draft are each refused.
3. The header check refuses a text that has the hash but still says DRAFT, which `check_frozen` accepts.
4. With a fake service built from an archived file, the preflight passes, calls neither `submit` nor `run`, and prints no token. With the service failing, it exits 1.
5. A run of `freeze.py` before its instant is refused.
