# 2026-12-23: #125, the 14 mornings run on Burak's desktop: setup

## Problem / Motivation

Section 6 of the pre-registration asks which machine runs the 14 mornings, before the freezing commit. Three rehearsals
failed on the laptop, and on 2026-12-23 it ran short of memory again. **The lead's decision, 2026-12-23: Burak's desktop.**
It needs Burak's agreement, which is asked for and not yet given.

The desktop has passed the full rehearsal (`d11a7cb5`, 66 checks), but under Linux in WSL2. The scheduled task
(`scripts/hardware_schedule.ps1`) and the hold that keeps the machine awake exist for Windows only. So the run goes
**natively on Windows** there, and nothing has been shown for that yet. Part A shows it.

## What Changed

| File | Change |
| --- | --- |
| this file | The setup steps and what each must show. No code changes. |

The pre-registration is not edited here, because PR #165 is under review. The freezing commit's section 6 names the machine.

## Implementation Approach

Part A needs no token, spends nothing on the QPU and can start now. It also gives the desktop run that PR #169 owes at
`fc31b7c0`. Part B waits for the freezing commit. Everything lives in `C:\h125`: a short path with no space.

## Part A: before the freeze

**A0. The machine.** Windows 10 or 11, Python 3.12 (`py -3.12 --version`), Git for Windows, 10 GB free disk, and about 6 GB
of free memory during the rehearsal, which is what the desktop had when it passed under WSL2. From 2026-12-29 to 2027-01-12 it stays on mains power, awake and logged in. A locked screen is
fine; signing out, shutting down or sleeping loses that morning, and no morning is repeated.

**A1. Keep it awake.** In PowerShell:

    powercfg /change standby-timeout-ac 0
    powercfg /change hibernate-timeout-ac 0
    powercfg /query SCHEME_CURRENT SUB_SLEEP

In Settings, Windows Update, pause updates until after 12 January, so that no restart falls on a morning. If the machine is
a laptop, the lid stays open. Note the old values, to put them back afterwards.

**A2. Clone and environments.** In Git Bash:

    mkdir -p /c/h125 && cd /c/h125
    git clone https://github.com/SuperconducTED/superconducted-noise-engine.git repo && cd repo
    git checkout -q --detach fc31b7c0
    git config user.name && git config user.email
    py -3.12 -m venv C:/h125/venv && py -3.12 -m venv C:/h125/venv-t1
    for V in venv venv-t1; do
      C:/h125/$V/Scripts/python.exe -m pip install -r requirements.txt -r requirements-dev.txt
      C:/h125/$V/Scripts/python.exe -m pip install -e . --no-deps
    done
    C:/h125/venv-t1/Scripts/python.exe -m pip install qiskit-experiments==0.14.2 asteval==1.0.10 lmfit==1.3.4 pandas==3.1.1 uncertainties==3.2.3
    for c in 5828b4a29fabc245aa096e530852249a3496dc5b b9279b99; do git cat-file -t $c; done

Expected: a git name and email, and `commit` twice.

**A3. Tests**, in Git Bash, with nothing heavy open:

    cd /c/h125/repo && export PYTHONPATH=src
    C:/h125/venv/Scripts/python.exe -m pytest tests/ -q -rs -p no:cacheprovider
    C:/h125/venv-t1/Scripts/python.exe -m pytest tests/test_hardware_t1_check.py -q -p no:cacheprovider

Expected: no failure. On the laptop at this commit the first gave 1,844 passed and 2 skipped.

**A4. The rehearsal** (20 to 30 minutes on the laptop), in Git Bash:

    cd /c/h125/repo; unset PYTHONPATH; D=docs/evidence/hardware-reading-vs-level/rehearsal-2026-11-08
    bash $D/rehearse_1d.sh fc31b7c0 C:/h125/out/rehearsal C:/h125/repo C:/h125/venv/Scripts/python.exe C:/h125/venv-t1/Scripts/python.exe
    cat C:/h125/out/rehearsal/status.txt
    PYTHONIOENCODING=utf-8 C:/h125/venv/Scripts/python.exe $D/check_rehearsal.py C:/h125/out/rehearsal C:/h125/repo > C:/h125/out/check.out.txt; echo "checker exit $?"; tail -1 C:/h125/out/check.out.txt

Expected: every stage `exit 0`, `RUN END`, `checker exit 0`. A crash (`MemoryError`, access violation) is kept as it is and the
rehearsal repeated once into a new folder; both are reported.

**A5. One unattended 06:45 firing**, after A4, in PowerShell. It replays an archived morning and submits nothing:

    Set-ExecutionPolicy -Scope Process Bypass
    cd C:\h125\repo
    $d = Get-Content C:\h125\out\rehearsal\days.txt
    $first = ($d | Where-Object { $_ -like 'first *' }).Split(' ')[1]
    $ts = ($d | Where-Object { $_ -like '1 *' }).Split(' ')[1]
    $te = ([datetimeoffset]::Parse($ts)).AddHours(2).ToString('yyyy-MM-ddTHH:mm:sszzz')
    $at = [datetime]::UtcNow.Date.AddDays(1).ToString('yyyy-MM-dd') + 'T03:45:00Z'
    $a = @('--first-day',$first,'--jobs-dir','C:\h125\fire\jobs','--controls','docs\evidence\hardware-reading-vs-level\dry-run-2026-11-05\controls.json','--repo','.','--t1-python','C:\h125\venv-t1\Scripts\python.exe','--ref','b9279b99','--at',$ts,'--local-live','C:\h125\out\rehearsal\live-1.json','--local-execute-at',$te,'--sealed-dir','C:\h125\fire\sealed')
    .\scripts\hardware_schedule.ps1 -Clone C:\h125\repo -Python C:\h125\venv\Scripts\python.exe -TaskLog C:\h125\fire-task.log -At $at -TaskName h125-fire-test -RoutineArgs $a -Register

Lock the screen and leave the machine overnight. After 06:45 the next morning:

    Get-ScheduledTaskInfo -TaskName h125-fire-test | Select-Object LastRunTime, LastTaskResult
    Get-Content C:\h125\fire-task.log -Tail 3
    Unregister-ScheduledTask -TaskName h125-fire-test

Expected: it ran at 06:45 and `LastTaskResult` is 0.

**A6. Report on #125:** the last lines of A3 to A5, `status.txt`, `check.out.txt`, `systeminfo`'s memory lines and both `pip freeze`
outputs. Leave out the user name if a path shows it.

## Part B: after the freezing commit

The freezing commit gives `<FREEZE>`, `<CONTROLS>` and the first day. Its exact commands are posted then. In outline:

1. `git fetch origin`, then `git checkout --detach <FREEZE>`; `git status --porcelain` prints nothing.
2. `.env` from `.env.example`, in `C:\h125\repo`, holding **a key made for this run only** on the lead's IBM account
   (named `h125-desktop`, for example). The lead types it at the desktop, or hands it to Burak through a password manager's
   one-time share. It never goes into chat, email, an issue, a screenshot or git. **The lead deletes the key on IBM's API
   keys page once the day-15 report is in**, or at once if it may have been seen. The calibration poller has its own secret and
   must not share this key, so that deleting it stops nothing else.
3. A look at the account, which spends no QPU time, from `C:\h125\repo` in PowerShell:

        C:\h125\venv\Scripts\python.exe -c "from dotenv import dotenv_values as d; from qiskit_ibm_runtime import QiskitRuntimeService as S; v=d('.env'); s=S(token=v['IBM_QUANTUM_TOKEN'], channel=v.get('IBM_QUANTUM_CHANNEL') or 'ibm_quantum_platform', instance=v.get('IBM_QUANTUM_INSTANCE') or None); print(s.usage()); print(s.backend('ibm_fez').status().status_msg)"

   `ibm_fez` has to answer, and the usage has to leave room for the whole run: the design's ceiling of 25 s for each of 14 jobs
   plus about 16 s for the two `T1` checks is 366 s, of the Open Plan's 600 s in any 28 days. Nothing else should run on
   this account until the last job is done.
4. `git fetch origin data/hardware-125`, then `git worktree add --track -b data/hardware-125 C:/h125/jobs origin/data/hardware-125`, then one
   `git push` from it. It must finish without asking for a password, because the morning push runs unattended.
5. The daily task: the A5 command with `-Daily`, the real arguments, `--commit-data` and `--push-data`.

## Design Decisions

- **Windows, not WSL2.** Under WSL2 the schedule and the hold would have to be written, tested and reviewed this week.
- **An overnight firing test (A5).** The rehearsal does not use Task Scheduler, and that is the part the desktop has never run.
- **The lead's IBM account submits**, as the design has it (the lead's decision, 2026-12-23). **Dr. Fırat Akba's account is the
  fallback**, as the lead states. The design asks for "a team member other than Mert, to be named" before job 2, so the freezing
  commit names it. It is used only if the lead's account cannot submit, under its own key and by the same rules, and the
  day it is first used is written in the run's log. It is not a way to repeat a missed morning: no morning is repeated.
- **A key for this run only.** A key acts as its owner on the whole account, so the lead's everyday key does not go onto
  another person's machine. IBM's guide for untrusted machines says to delete a key after such use
  (https://quantum.cloud.ibm.com/docs/en/guides/cloud-setup-untrusted, read 2026-12-23).
- **The 28-day window** the design marks as unverified is confirmed by IBM's Open Plan page
  (https://quantum.cloud.ibm.com/docs/en/guides/instances, read 2026-12-23): 10 minutes in any rolling 28 days.

## Verification

Checked on the laptop on 2026-12-23, at `fc31b7c0`:

- The routine's real `git add`, `commit` and `push` against a throwaway bare repository, with the other steps faked: exit 0, and the
  morning's files arrived on `data/hardware-125`. Until now those steps had run only against a scripted runner.
- `hardware_schedule.ps1` without `-Register` prints the daily task at 03:45 UTC with these arguments.

Not checked: any step on the desktop itself, and the account command in part B, which needs a key.

## Related Docs

- `docs/roadmap/2026-10-24-issue-125-preregistration.md`, section 6; PRs #165, #169 and #173
- `docs/implementations/2026-11-05-hardware-test-submission.md`; `docs/evidence/hardware-reading-vs-level/desktop-review-2026-12-02/README.md`
