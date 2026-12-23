# Freeze and setup day of #125: Monday 28 December 2026

For a first job on **Tuesday 29 December, 06:45 Istanbul (03:45 UTC)**. Times below are Istanbul time. `<...>` is a value that does not exist yet.

| File | What it is |
| --- | --- |
| `freeze.py` | writes the frozen pre-registration and the controls; commits nothing |
| `preflight.py` | checks the machine, the freeze and the account; submits nothing |
| `rehearse_freeze.py`, `rehearsal-output.txt` | 16 cases on a throwaway merge, with a fake IBM service |

## Before Monday

- [ ] Burak agrees to host. Parts A0 to A5 of the desktop runbook (PR #177) are reported.
- [ ] #165, #169 and #173 are approved.
- [ ] Mert: IBM usage page read, at least 366 s left in the 28-day window. The fallback account's owner agrees.

## 1. Merge (Mert, by 10:30)

#165, #169, #173, as merge commits. Note the three merge commits. #176, #178 and NC-021 can wait.

## 2. The desktop repeats the rehearsal on the merged code (Burak, 10:30 to 11:30)

`main` changed after `fc31b7c0`, so the packages and one rehearsal are repeated. In Git Bash:

    cd /c/h125/repo && git fetch origin && git checkout -q --detach <MAIN> && git status --porcelain
    for V in venv venv-t1; do C:/h125/$V/Scripts/python.exe -m pip install -r requirements.txt -r requirements-dev.txt; done
    PYTHONPATH=src C:/h125/venv/Scripts/python.exe -m pytest tests/test_hardware_*.py -q -p no:cacheprovider
    PYTHONPATH=src C:/h125/venv-t1/Scripts/python.exe -m pytest tests/test_hardware_t1_check.py -q -p no:cacheprovider
    D=docs/evidence/hardware-reading-vs-level/rehearsal-2026-11-08
    bash $D/rehearse_1d.sh <MAIN> C:/h125/out/rehearsal-main C:/h125/repo C:/h125/venv/Scripts/python.exe C:/h125/venv-t1/Scripts/python.exe
    PYTHONIOENCODING=utf-8 C:/h125/venv/Scripts/python.exe $D/check_rehearsal.py C:/h125/out/rehearsal-main C:/h125/repo > C:/h125/out/check-main.txt; echo "checker exit $?"; tail -1 C:/h125/out/check-main.txt

Expected: `git status` prints nothing, no test fails, and `checker exit 0`. On the laptop the first test command gave 591 passed and 2 skipped on
a throwaway merge.

## 3. The freezing commit (Mert's laptop, 12:00)

Not before 12:00: the archive commit is the last one made by 09:00 UTC, whatever the controls turn out to be. In Git Bash, about ten minutes, **in a new worktree**: the main checkout holds untracked files, and the script refuses a tree that is not clean.
The laptop must not sleep meanwhile.

    cd C:/Users/senso/Desktop/SuperconducTED/SuperconducTED-noise-engine && git fetch origin
    git worktree add -b mert/issue-125-freeze C:/t1d-wt/freeze origin/main && cd C:/t1d-wt/freeze
    git merge --no-ff --no-edit origin/mert/issue-125-freeze-kit
    export PYTHONPATH=".;src"
    C:/t1d-env/venv/Scripts/python.exe docs/evidence/hardware-reading-vs-level/freeze-kit/freeze.py --first-day 2026-12-29 \
        --merge-165 <sha> --merge-169 <sha> --merge-173 <sha> \
        --machine "Burak's desktop" --machine-agreed <date> --fallback-account "Dr. Fırat Akba's" --decided 2026-12-23
    git status --short && git diff

If the script dies after the controls have started, delete the `docs/evidence/hardware-reading-vs-level/freeze-2026-12-28` folder it made and run it again: the rule gives the same controls.
Read the whole diff. Then commit, push, open the PR and note the full 40-character commit as `<FREEZE>`. **After this no rule changes.** The desktop checks out the pushed commit
itself, so job 1 does not wait for the PR to merge.

## 4. The data branch (Mert, once)

It starts empty and touches nothing else:

    C=$(git commit-tree $(git mktree </dev/null) -m "data: #125, the hardware run's folders, one per morning")
    git push origin $C:refs/heads/data/hardware-125

## 5. The desktop's setup (Burak, with Mert for the key, 13:00)

**The key.** Mert makes one for this run (`h125-desktop`) on IBM's API keys page. In `C:\h125\repo`, copy `.env.example` to `.env`; Mert types the key after
`IBM_QUANTUM_TOKEN=`, or Burak pastes it from a one-time share. Never by chat or email.

In PowerShell, in one window, because the preflight and the task share `$a`:

    Set-ExecutionPolicy -Scope Process Bypass
    cd C:\h125\repo
    git fetch origin
    git checkout -q --detach <FREEZE>
    git worktree add --track -b data/hardware-125 C:\h125\jobs origin/data/hardware-125
    $a = @('--first-day','2026-12-29','--jobs-dir','C:\h125\jobs','--controls','docs\evidence\hardware-reading-vs-level\freeze-2026-12-28\controls.json','--frozen-at','<FREEZE>','--prereg','docs\roadmap\2026-10-24-issue-125-preregistration.md','--t1-python','C:\h125\venv-t1\Scripts\python.exe','--sealed-dir','C:\h125\sealed','--commit-data','--push-data')
    $env:PYTHONPATH = '.;src'
    C:\h125\venv\Scripts\python.exe docs\evidence\hardware-reading-vs-level\freeze-kit\preflight.py @a

**Go on only at `0 failed`.** If "past-time read" is the only line that says FAIL, the run can start: that read is a description (amendment 40), and a day without it is listed as such. If IBM answers
nothing for the past, try `IBM_QUANTUM_INSTANCE` in `.env`. Any other failure is settled first.

    .\scripts\hardware_schedule.ps1 -Clone C:\h125\repo -Python C:\h125\venv\Scripts\python.exe -TaskLog C:\h125\task.log -Daily -RoutineArgs $a
    .\scripts\hardware_schedule.ps1 -Clone C:\h125\repo -Python C:\h125\venv\Scripts\python.exe -TaskLog C:\h125\task.log -Daily -RoutineArgs $a -Register
    Get-ScheduledTask | Where-Object TaskName -like '*125*'

The first line only prints the task: it must say 06:45 local and 03:45 UTC. The last must list one task, not the old firing test. **Never run `hardware_submit.py build` or
`hardware_daily.py` by hand.** Nothing is saved in `C:\h125\repo` from here on: one stray file there stops the morning.

In the evening: heavy applications closed, mains power, logged in, screen locked.

## 6. Tuesday, after 07:30

    Get-ScheduledTaskInfo -TaskName SuperconducTED-issue-125-morning | Select-Object LastRunTime, LastTaskResult
    Get-ChildItem C:\h125\jobs\2026-12-29

`LastTaskResult` is 0 and the folder holds `job_id.txt`. `submission.json` without `job_id.txt` is a submit that died: the operator's look-up (amendment 41), never a second run.
`missed.json` is a missed day. Either way the run goes on the next morning.

## If Monday slips

The first day moves to 30 or 31 December: `--first-day` changes, and with it the freezing instant, job 14 and the report (13 or 14 January). A freezing commit already made
for the 29th is replaced only if no job has run, by a new commit that says so.
