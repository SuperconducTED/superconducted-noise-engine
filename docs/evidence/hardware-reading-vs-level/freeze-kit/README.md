# The freeze of #125: Monday 28 December 2026

For a first job on **Tuesday 29 December, 06:45 Istanbul (03:45 UTC)**, on GitHub's machines with Cloudflare as the clock. Times are Istanbul time. `<...>` is a value that does not exist yet. Plan of the cloud mornings:
`docs/implementations/2026-12-23-issue-125-cloud-mornings.md`.

| File | What it is |
| --- | --- |
| `freeze.py` | writes the frozen pre-registration and the controls; commits nothing |
| `rehearse_freeze.py`, `rehearsal-output.txt` | the freeze and the cloud check on a throwaway merge, with a fake IBM service |

## 24 to 26 December

- [ ] The cloud PR is approved by the lead and one more, and merged. Cloudflare can start the workflow only from `main`.
- [ ] #165, #169 and #173 are approved.
- [ ] The empty data branch exists (Mert's word, once):

      C=$(git commit-tree $(git mktree </dev/null) -m "data: #125, the hardware run's folders, one per morning")
      git push origin $C:refs/heads/data/hardware-125

- [ ] Mert adds the secret `H125_SEAL_KEY` and keeps a copy (`cloudflare/h125-clock/README.md`, step 2).
- [ ] GitHub, Actions, "Hardware test 125", Run workflow, mode `check`: **0 failed**. It says there is no freeze yet. It needs the key, IBM's answers, 366 s of QPU time, the archive, the branch and the seal key.
      If only "past-time read" fails, the run can start: that read is a description (amendment 40), and a day without it is listed as such.
- [ ] The fallback account's owner agrees.

## 27 and 28 December, mornings: the clock's trial

Mert deploys the Worker with `FIRST_DAY = "2026-12-27"` on the 26th. Each morning must show six skipped runs on GitHub, at 06:15, 06:30, 06:46, 07:00, 07:15 and 09:00. Write down how late each came. After 09:00 on Monday: `FIRST_DAY = "2026-12-29"`,
deploy again.

## Monday

**By 10:30, merge** #165, #169 and #173, as merge commits. Note them. #176, #178 and NC-021 can wait.

**10:30, rehearse the merged code on GitHub** (about ten minutes). The rehearsal's workflow names the routine's commit, so a branch from `main` with that one line changed:

    git fetch origin && git worktree add -b rehearse-125/merged-main C:/t1d-wt/merged origin/main && cd C:/t1d-wt/merged
    sed -i "s/REHEARSED: fc31b7c0/REHEARSED: $(git rev-parse origin/main)/" .github/workflows/hardware-125.yml
    git commit -qam "ci: #125 rehearse the merged main, never merged" && git push origin HEAD

**12:00, the freezing commit.** Not before: the archive commit is the last one made by 09:00 UTC, whatever the controls turn out to be. About ten minutes, in a new worktree, because the script refuses a tree that is not clean. The laptop must not sleep, and heavy
applications are closed.

    cd C:/Users/senso/Desktop/SuperconducTED/SuperconducTED-noise-engine && git fetch origin
    git worktree add -b mert/issue-125-freeze C:/t1d-wt/freeze origin/main && cd C:/t1d-wt/freeze
    git merge --no-ff --no-edit origin/mert/issue-125-freeze-kit
    export PYTHONPATH=".;src"
    C:/t1d-env/venv/Scripts/python.exe docs/evidence/hardware-reading-vs-level/freeze-kit/freeze.py --first-day 2026-12-29 \
        --merge-165 <sha> --merge-169 <sha> --merge-173 <sha> --merge-cloud <sha> \
        --fallback-account "Dr. Fırat Akba's" --decided <date>
    git status --short && git diff

If the script dies after the controls have started, delete the `docs/evidence/hardware-reading-vs-level/freeze-2026-12-28` folder it made and run it again: the rule gives the same controls. Read the whole diff. Then commit, push, open the PR and note the full
40-character commit as `<FREEZE>`. **After this no rule changes.** The runner checks out the pushed commit itself, so job 1 does not wait for the PR to merge. The branch must stay until day 15.

**13:00, name it to the workflow** (Mert's word):

    gh variable set H125_FIRST_DAY --body 2026-12-29
    gh variable set H125_FREEZE --body <FREEZE>

Then mode `check` again: **0 failed**, now with "freeze" and "first day". **Do not press mode `morning`** before Tuesday.

## Tuesday, 06:55

`claims/2026-12-29.json` must be on `data/hardware-125`. If it is not: Run workflow, mode `morning`. After about 07:35 it is too late for that day. By 07:15 the branch should hold `2026-12-29/job_id.txt`. `submission.json` without `job_id.txt` is a submit that
died: the operator's look-up (amendment 41), never a second run. `missed.json` is a missed day. Either way the run goes on the next morning.

## If Monday slips

The first day moves to 30 or 31 December: `--first-day`, `H125_FIRST_DAY` and the clock's `FIRST_DAY` change, and with them the freezing instant, job 14 and the report (13 or 14 January). A freezing commit already made for the 29th is replaced only if no job
has run, by a new commit that says so, without the old freeze folder.
