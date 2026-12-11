# 2026-12-11: #125 the operator's look-up after a submit that dies (amendment 41)

## Problem / Motivation

Amendment 41 (#165 at `b96e6ad0`, section 3.15, the lead's decision of 2026-12-01) makes a submit that dies before its
job id is written a failed day. It gives the operator one step: before the next morning's routine, look the job up on
IBM's service by its tag (`issue-125-job-NN`, or `issue-125-t1-NN` for a `T1` check), cancel a job still queued, and
leave a job that ran: its results are never fetched and its QPU time is reported with the run's costs (section 4).
Nothing is written into the day's folder. Burak's approval of PR #142 (2026-12-02) asked for the step to be written
down before the freezing commit, and #165's section 6.6 lists it among Mert's freeze items.

Nothing in the repo does the look-up yet. On 2026-12-11 no branch of `origin` (36 refs searched; the archive branch
and the capture scratch branches left out) calls `service.jobs(...)` or filters by `job_tags`. Burak's PR #172 changes
amendment 40's paragraph only; amendment 41's wording is the same at its head `23f329d9` as at `b96e6ad0`.

A step done by hand early in the morning after a crash is where mistakes happen: a mistyped tag, the wrong day's
folder, a cancel sent to a healthy day's queued job, or a second job taken for the first. This change puts the step in
a script that reads what it needs from the day's own folder, refuses a cancel unless the folder shows a dead submit,
and cancels only what amendment 41 says to cancel.

The lead's instructions of 2026-12-11: the helper lives in the repo with full tests, and **we must make sure we don't
have duplicates** (section "No duplicates" below).

## Plan

Branch `mert/issue-125-dead-submit-lookup` from `origin/main` at `413786ef`. **New files only.**
`scripts/hardware_submit.py`, which PR #169 also edits and whose text the old mutants match, is not touched.

| File | What it will do |
| --- | --- |
| `scripts/hardware_lookup.py` | The operator's look-up: reads the tag from the day's folder, lists every job on `ibm_fez` that carries it, and with `--cancel-waiting` cancels the one job if it is still waiting. |
| `tests/test_hardware_lookup.py` | Tests against a fake service: what is refused before any network, what the service is asked, what is cancelled and what is left, more than one job, none found, the token, the day's folder left as it was. |
| `docs/evidence/hardware-reading-vs-level/dead-submit-lookup-2026-12-11/` | The mutation script with its predictions, committed before its run, then its output. |
| this file | Plan and criteria first; then the tests-before-code record, the mutation predictions and the results, appended in that order. |

Command, from the run clone's root, as the other `hardware_*` scripts are run:

    python scripts/hardware_lookup.py --day-dir <jobs>/<YYYY-MM-DD> [--t1-check] [--env-file .env] [--cancel-waiting]

### Behaviour

1. **The folder decides, before any network and before the token is read.**
   - The folder's name must be a date (`YYYY-MM-DD`), as `run_build` names it.
   - The tag is read from the record the morning wrote before its submit: `submission.json`'s
     `options.environment.job_tags` for the main job, `t1-sealed.json`'s for the check (`--t1-check`). Exactly one tag,
     beginning `issue-125-job-` (main) or `issue-125-t1-` (check). A missing record, no tag, two tags or another
     prefix is refused. The operator never types a tag.
   - **`--cancel-waiting` is refused unless the folder shows a dead submit**: for the main job `submit_unconfirmed`
     (`submission.json` without `job_id.txt`) and no `missed.json`; for the check `check_submit_unconfirmed`
     (`t1-sealed.json` without `t1-job_id.txt`). `missed.json` matters because `run_build` writes `submission.json`
     and then `missed.json` when a build that began in time finishes after the window closes, and stops before the
     submit: no job reached the service, though `submit_unconfirmed` alone reads that day as unconfirmed.
   - Listing alone is allowed on any day with a record, since it changes nothing. On a day whose id is on disk the
     id is printed beside the list, which gives the live check of criterion 7.
2. **It connects as the morning does**, through `ibm_device(env_file)` from `hardware_submit.py`, with a service
   factory that also hands the service object back to the look-up. The token goes to the service and nowhere else,
   and no code that reads `.env` is copied.
3. **It asks for every job carrying the tag**: `service.jobs(job_tags=[tag], backend_name="ibm_fez",
   created_after=<00:00 UTC of the day before the folder's date>, limit=None)`. `limit=None` because the library's
   default is 10 (qiskit-ibm-runtime 0.46.1: "`None` means no limit"). The day of margin covers a laptop clock that
   is wrong by up to a day; a tag names one job number, used on one day of the run, so the margin cannot reach another
   day's job. Each job returned must carry the tag. A job without it stops the run (refused): the filter is the
   service's, and the script checks it.
4. **It prints each job**: id, status, creation time in UTC, tags, and the whole `usage` entry of the job's
   `metrics()`, so whichever field the service fills with QPU time is on the screen (question 6). It never calls
   `result()`.
5. **Outcomes**, each with its own exit code:
   - **one job**: exit 0. With `--cancel-waiting` its status is read again. If it is in `WAITING` (`INITIALIZING`,
     `QUEUED`, `VALIDATING`, imported from `hardware_submit.py`, the set the scorer already treats as not yet run),
     it is cancelled through `IbmDevice.cancel` and the status after is printed. Any other status is left as it is
     and printed. A cancel the service refuses exits 2.
   - **none**: exit 4, printed as "none found, which is not proof": the filters run on the service. The operator looks
     once at IBM's web list for the tag.
   - **more than one**: exit 5. Every job is listed and **nothing is cancelled**, even with `--cancel-waiting`. What
     to do then is the lead's ruling (question 2).
   - **refused**: exit 2 (`EXIT_REFUSED`).
6. **It writes nothing.** The day's folder and the jobs folder around it are left byte for byte (amendment 41:
   "Nothing is written into the day's folder"). The operator keeps the printed output; where is question 3.

### No duplicates

The lead's instruction covers two things, and both are planned for:

- **No second job for one day.** The prevention already in the code stays where it is. `run_build` refuses a second
  build on a day with `job_id.txt`, with `missed.json`, or with an unconfirmed submit (F6, corrected 2026-12-05, PR
  #142). `hardware_t1_check.py` refuses a second check the same way. The look-up adds detection: it lists every job
  carrying the tag with no limit, and more than one is its own outcome (exit 5), which cancels nothing and is never
  read as the single job.
- **No second copy of the code.** The script imports from `hardware_submit.py`, as `hardware_t1_check.py` does:
  `BACKEND`, `WAITING`, `EXIT_REFUSED`, `RefusedError`, `IbmDevice`, `ibm_device`, `submit_unconfirmed`,
  `check_submit_unconfirmed`, `_read_json`. The tag comes from the day's record, so its format is not written a
  second time; the two prefixes in the guard are the only repeated text. The draft of 2026-12-11 in
  `C:\t1d-local\operator-dead-submit\` (never in the repo) is superseded by this branch.

### The operator's step (as planned)

The morning after a crash, before 03:45 UTC:

1. **See whether a submit died.** The scheduled task's last result is non-zero; `routine-<date>.json` names the step
   that failed; the report reads the day `submit unconfirmed`. The folder holds `submission.json` and no `job_id.txt`
   (or `t1-sealed.json` and no `t1-job_id.txt`).
2. **Do not** run the morning again, write `job_id.txt` by hand, edit anything in the day's folder, fetch any result,
   or change the scheduled task.
3. **Look**, from the run clone's root:

       $env:PYTHONPATH = "<run clone>\src;<run clone>"
       <venv>\Scripts\python.exe scripts\hardware_lookup.py --day-dir <jobs>\<YYYY-MM-DD>

   Add `--t1-check` for a `T1` check.
4. **Act on what it printed:**

   | Printed | Exit | Do |
   | --- | --- | --- |
   | one job, `INITIALIZING`, `QUEUED` or `VALIDATING` | 0 | run the same command with `--cancel-waiting` |
   | one job, `DONE`, `ERROR` or `CANCELLED` | 0 | leave it; keep its `usage` line for the run's costs |
   | one job, `RUNNING` | 0 | leave it (question 1); keep its `usage` line once it ends |
   | none found | 4 | look once at IBM's web list for the tag; the day stays a failed day either way |
   | more than one | 5 | cancel nothing; tell the lead (question 2) |
   | refused | 2 | read the reason; the folder does not show a dead submit, or the record is not ours |

5. **Keep the printed output** (question 3).

### Questions still open for the lead

The script encodes a suggested answer to questions 1 and 4. A different ruling changes the script and its tests.

1. A job already `RUNNING`: leave it (encoded) or cancel it?
2. More than one job with the tag: the script cancels nothing and stops (exit 5). Then what?
3. Where the operator keeps the printed output.
4. "Still queued" read as the scorer's `WAITING` set (encoded), or as `QUEUED` alone?
5. *Answered 2026-12-11:* the helper is in the repo with full tests.
6. QPU time: the script prints the whole `usage` entry. Whether the scoring code should read
   `qpu_charge_time_seconds` beside `quantum_seconds` is a separate decision before the freeze, not part of this
   change.

## Acceptance criteria

1. **Tests before code.** Every behaviour above has a test. The tests are committed before the script and fail
   without it; the failing run is recorded.
2. **After the code:** the new tests pass; `ruff check .`, `ruff format --check .`, `mypy --strict` and
   `scripts/check_ids.py` pass; the full suite passes, with the count recorded (laptop, provisional).
3. **Mutation check:** the script, with one prediction per mutant and a control, is committed before its run. Every
   mutant comes out as predicted, and the control as predicted.
4. **New files only:** `git diff 413786ef -- scripts/hardware_submit.py` is empty, and no existing test file changes.
5. **No network, no token, no results:** every test runs against a fake service; the token is in no printed output;
   `result()` is never called.
6. **Nothing written:** after a cancel, the day's folder and the jobs folder hold the same files with the same bytes
   as before.
7. **Live check, after job 1 (outside this PR):** after the freezing commit's first morning, listing job 1's folder
   prints exactly one job, whose id equals `job_id.txt`. This is the one thing the fake service cannot show; it is
   read-only.

## Verification

From the branch's root, in the pinned environment (`C:\t1d-env\venv` on the laptop):

    $env:PYTHONPATH = "src;."
    python -m pytest tests/test_hardware_lookup.py -q
    python -m ruff check . ; python -m ruff format --check . ; python -m mypy --strict ; python scripts/check_ids.py
    python -m pytest tests -q

## Related docs

- `docs/roadmap/2026-10-24-issue-125-preregistration.md`, amendment 41 (section 3.15) and section 6.6, at `b96e6ad0`
  on PR #165.
- `docs/implementations/2026-11-05-hardware-test-submission.md`, F6 (the unconfirmed submit).
- `scripts/hardware_submit.py` (`submit_unconfirmed`, `ibm_device`, `IbmDevice`), `scripts/hardware_t1_check.py`.
