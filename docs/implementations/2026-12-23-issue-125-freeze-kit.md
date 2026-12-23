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

---

# Results, 2026-12-23 (laptop, provisional)

| # | Prediction | Outcome |
| --- | --- | --- |
| 1 | the hardware tests pass on a merge of the three PRs onto `main` | held: 591 passed, 2 skipped. This run was started before the plan above was committed |
| 2 | a mock freeze passes the guard; a short SHA, an untracked file, other controls and the draft are refused | held |
| 3 | the header check refuses a DRAFT header that carries the hash; `check_frozen` accepts it | held, both halves |
| 4 | the preflight passes on a fake service with reads only, prints no token, and exits 1 when the service fails | held |
| 5 | `freeze.py` before its instant is refused | held |

`rehearsal-output.txt` lists the 16 cases. The mock freezes were made in a throwaway worktree and are not pushed.

## Found on the way

- **The controls run takes about five minutes** on this laptop (309 s for the whole of `freeze.py`). Monday's times allow for it.
- **The past-time read's format needs no key to settle.** The daily archive sweep makes the same call, `backend.properties(datetime=...)`, and stores the same `to_dict()` body, which this repository's parser
  reads. What is open is only whether the submitting account is served it; the preflight asks.
- **A task registered before day 1 is harmless:** the routine prints "nothing to do" outside the run's 15 days.
- Creating the empty `data/hardware-125` branch, adding it as a worktree and a dry push were tried on a throwaway remote. No workflow runs on a push to it.
- Monday's PowerShell block was printed with its real arguments and not registered.

## Corrected after a review of the first version (`069e8647`)

- Step 3 of the runbook did not name a folder. In the main checkout, which holds untracked files, `freeze.py` would have refused. It now runs in a new worktree.
- The account was one check, so a failed past-time read, which does not block the run, hid the QPU time, which does. They are separate lines now, with a case for both failing.
- Amendment 45 credited @bengisucvd's approval of `ae2f4884` with rules decided later. It now separates her approval from the lead's decisions after it.
- `freeze.py` refuses when section 3.19, amendment 44 or 45, or section 6.9 is already taken, because Burak's re-review may add an amendment.

## What Changed

| File | Change |
| --- | --- |
| `docs/evidence/hardware-reading-vs-level/freeze-kit/` | the two scripts, their rehearsal and its output, and Monday's runbook (`README.md`) |
| this file | plan and results |

## Mathematical / Statistical Details

None changes. The freezing instant is a rule fixed before any controls are drawn, so the choice of the archive commit cannot depend on what the controls are.

## Design Decisions

- **09:00 UTC on the day before the first day** leaves the afternoon for the desktop and is late enough for the morning's merges. It is proposed here and stands once the lead agrees.
- **Amendment 45 closes three rows by quoting what already decided them.** It decides nothing itself.
- **No code of the run changes**, so Burak's review targets stay as they are.

## Verification

`rehearse_freeze.py`'s docstring gives the setup. `ruff check .`, `ruff format --check .` and `scripts/check_ids.py` are clean; `mypy --strict` was clean on the two scripts.

## Not checked

- Anything on the desktop, and anything against IBM's service: the account's checks have only met a fake one.
- Whether IBM's usage answer has the field `usage_remaining_seconds`. If not, the preflight prints the answer to be read by eye.

## Related Docs

Pre-registration section 6; PR #177 (the desktop runbook); PRs #165, #169, #173; Issue #125.

---

# Second plan, 2026-12-23 evening: the mornings run in the cloud

No team machine can host the run, and the lead chose GitHub's runners with Cloudflare as the clock (`2026-12-23-issue-125-cloud-mornings.md`, on `mert/issue-125-cloud-mornings`). Written before the change below.

- `freeze.py`: amendment 44 becomes the cloud text proposed there. `--machine` and `--machine-agreed` go; `--merge-cloud` comes, and that merge must be in HEAD with its lists of locked packages, whose hashes enter the value table.
- **Git's own message is printed when the controls run dies on a git error.** The third mock freeze ended with exit status 128 on one archive file and no reason shown. The file was readable minutes later; low memory on the laptop is likely and not proven.
- `preflight.py` goes. `scripts/hardware_cloud_check.py` checks the same freeze and account, from the machine that will run.
- `rehearse_freeze.py` runs that check against a mock freeze and a fake service.
- The runbook is rewritten: no desktop.

**Predictions.** (1) A mock freeze on a throwaway merge of the four branches ends in 0 and gives a header that `hardware_cloud_check.py` accepts. (2) With another first day, a short commit, an untracked file or the unfrozen draft the check fails. (3) A merge that is
not in HEAD, and a taken amendment number, are refused before any controls are drawn. (4) A git failure inside the controls run is reported with git's message and leaves the pre-registration untouched.

## Results of the second plan, 2026-12-23 (laptop, provisional)

All four predictions held, on a throwaway merge of #165, #169, #173, `mert/issue-125-cloud-mornings` at `1bc885ec` and this kit at `1d357d16`; nothing of it is pushed.

| # | Outcome |
| --- | --- |
| 1 | held: exit 0; the cloud check accepts the frozen header. The controls are again 52, 147, 116, 121 with the same hash as in the two earlier mock freezes at this instant |
| 2 | held: 15 cases, 0 broken (`rehearsal-output.txt`). The first run showed one "broken" case: the short commit was refused, and the rehearsal looked for other words. The rehearsal was corrected and run again |
| 3 | held, both before any controls were drawn |
| 4 | held with a planted failure: git's message is shown and the tree is unchanged |

After the mock freeze one sentence of amendment 44 was corrected: the workflow's `check` mode uses the seal key too. The laptop slept for 79 minutes during that run, which it survived; on Monday it must be kept awake, because the freeze has to be pushed the same day.

**Not checked:** the freeze with the real merges, and the check against IBM. The third mock freeze's failure is still unexplained; if it returns, git's message will now be shown.

## The lead's decision, 2026-12-23

@mertefesensoy accepts the rules this kit writes: the freezing instant (09:00 UTC on the day before job 1, the last archive commit made by then), and amendment 44 (a new GitHub-hosted runner each morning, one claim a day with day 15 repeatable, the sealed folder
encrypted on the public branch). They are in force only with the freezing commit. `--decided 2026-12-23`.
