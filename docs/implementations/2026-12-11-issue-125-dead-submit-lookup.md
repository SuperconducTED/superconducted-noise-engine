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

Branch `mert/issue-125-dead-submit-lookup` from `origin/main` at `413786ef`. **New code files only** (*corrected
2026-12-23:* this said "new files only"; `docs/team.md` now gains the script's row, and the table's first row names the
rule for several jobs).
`scripts/hardware_submit.py`, which PR #169 also edits and whose text the old mutants match, is not touched.

| File | What it will do |
| --- | --- |
| `scripts/hardware_lookup.py` | The operator's look-up: reads the tag from the day's folder, lists every job on `ibm_fez` that carries it, and with `--cancel-waiting` cancels each one that is still waiting. |
| `tests/test_hardware_lookup.py` | Tests against a fake service: what is refused before any network, what the service is asked, what is cancelled and what is left, more than one job, none found, the token, the day's folder left as it was. |
| `docs/evidence/hardware-reading-vs-level/dead-submit-lookup-2026-12-11/` | The mutation script with its predictions, committed before its run, then its output. |
| this file | Plan and criteria first; then the tests-before-code record, the mutation predictions and the results, appended in that order. |

Command, from the run clone's root, as the other `hardware_*` scripts are run:

    python scripts/hardware_lookup.py --day-dir <jobs>/<YYYY-MM-DD> [--t1-check] [--env-file .env] [--cancel-waiting]

### Behaviour

*Corrected 2026-12-23, after Burak's review 6362331229: this section now states the lead's answers of 2026-12-11.*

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
   `metrics()`, so whichever field the service fills with QPU time is on the screen. It never calls
   `result()`.
5. **Outcomes**, each with its own exit code:
   - **one job**: exit 0. With `--cancel-waiting` its status is read again. If it is in `WAITING` (`INITIALIZING`,
     `QUEUED`, `VALIDATING`, imported from `hardware_submit.py`, the set the scorer already treats as not yet run),
     it is cancelled through `IbmDevice.cancel` and the status after is printed. Any other status is left as it is
     and printed. A cancel the service refuses exits 2.
   - **none**: exit 4, printed as "none found, which is not proof": the filters run on the service. The operator looks
     once at IBM's web list for the tag.
   - **more than one**: exit 5. Every job is listed. With `--cancel-waiting` the one-job rule is applied to **each** of
     them: its status is read again, it is cancelled if it is in `WAITING`, and left otherwise. The exit stays 5, so
     the case stands out. Without the flag nothing is cancelled, as for one job.
   - **refused**: exit 2 (`EXIT_REFUSED`). This includes a cancel the service refused; with more than one job it is
     raised after every job has been tried.
6. **It writes nothing.** The day's folder and the jobs folder around it are left byte for byte (amendment 41:
   "Nothing is written into the day's folder"). The operator posts the whole printed output in a comment on issue #125
   the same morning.

### No duplicates

*Corrected 2026-12-23, after Burak's review 6362331229: more than one job is no longer left uncancelled.*

The lead's instruction covers two things, and both are planned for:

- **No second job for one day.** The prevention already in the code stays where it is. `run_build` refuses a second
  build on a day with `job_id.txt`, with `missed.json`, or with an unconfirmed submit (F6, corrected 2026-12-05, PR
  #142). `hardware_t1_check.py` refuses a second check the same way. The look-up adds detection: it lists every job
  carrying the tag with no limit, and more than one is its own outcome (exit 5), never
  read as the single job: with `--cancel-waiting` each one still waiting is cancelled, so no second job is left to run.
- **No second copy of the code.** The script imports from `hardware_submit.py`, as `hardware_t1_check.py` does:
  `BACKEND`, `WAITING`, `EXIT_REFUSED`, `RefusedError`, `IbmDevice`, `ibm_device`, `submit_unconfirmed`,
  `check_submit_unconfirmed`, `_read_json`. The tag comes from the day's record, so its format is not written a
  second time; the two prefixes in the guard are the only repeated text. The draft of 2026-12-11 in
  `C:\t1d-local\operator-dead-submit\` (never in the repo) is superseded by this branch.

### The operator's step

*Corrected 2026-12-23, after Burak's review 6362331229: this section now states the lead's answers of 2026-12-11.*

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
   | one job, `RUNNING` | 0 | leave it: it is a job that ran; list it again once it ends, for its `usage` line |
   | none found | 4 | look once at IBM's web list for the tag; the day stays a failed day either way |
   | more than one | 5 | run the same command with `--cancel-waiting`: it cancels each one still waiting and leaves the rest, and exits 5 again |
   | refused | 2 | read the reason: the folder does not show a dead submit, the record is not ours, or the service refused a cancel; for the last, run the command again without `--cancel-waiting` to see each job's status |

5. **Post the whole printed output in a comment on issue #125 the same morning**, whatever the outcome. For exit 5, say
   that one day had more than one submit.

### The lead's answers

*Corrected 2026-12-23: this section listed six open questions; all are answered.* The reasons for 1 to 4 are in "The
lead's answers to questions 1 to 4" below.

1. A job already `RUNNING` is left.
2. More than one job with the tag: the same rule for each job, and exit 5.
3. The printed output is posted in a comment on issue #125 the same morning.
4. "Still queued" is the scorer's `WAITING` set.
5. The helper is in the repo with full tests.
6. The script prints the whole `usage` entry. The scoring code reads either of IBM's names for the QPU time (the lead's
   decision of 2026-12-11, built in PR #169).

## Acceptance criteria

*Corrected 2026-12-23, after Burak's review 6362331229: criterion 1 names the case of several jobs, criterion 4 the ownership row.*

1. **Tests before code.** Every behaviour above has a test, the one for several jobs included (each one waiting is
   cancelled, the rest left, exit 5). The tests are committed before the script and fail
   without it; the failing run is recorded.
2. **After the code:** the new tests pass; `ruff check .`, `ruff format --check .`, `mypy --strict` and
   `scripts/check_ids.py` pass; the full suite passes, with the count recorded (laptop, provisional).
3. **Mutation check:** the script, with one prediction per mutant and a control, is committed before its run. Every
   mutant comes out as predicted, and the control as predicted.
4. **New code files only:** `git diff 413786ef -- scripts/hardware_submit.py` is empty, and no existing test file changes.
   The one existing file changed is `docs/team.md`, for the script's ownership row.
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

## Tests before code

Committed at `53ada628`, before the script (`242b0e0f`): 35 test items in `tests/test_hardware_lookup.py`. Without the
script the file does not collect: `ModuleNotFoundError: No module named 'scripts.hardware_lookup'`, pytest exit 2,
"Interrupted: 1 error during collection" (`docs/evidence/hardware-reading-vs-level/dead-submit-lookup-2026-12-11/tests-before-code.txt`).
No test changed after the code. `mypy --strict` covers `src/superconducted` and `scripts` (`pyproject.toml`), not
`tests/`; the names test reads `hl.BACKEND` and the like, which mypy run by hand on the test file reports as not
explicitly exported. The project's gate does not check it, and the test was left as committed.

## Mutation check

Script and predictions committed at `c75bfd34`, before the run: 24 mutants and a control, each replacing one piece of
text in `scripts/hardware_lookup.py` and running `tests/test_hardware_lookup.py`. Predictions: 23 killed; `L01`
survives as an equivalent mutant (`dead_submit` is read only by `refuse_cancel`, which refuses a missed day before it
reads `dead_submit`); the control `C00` a collection error, pytest exit 2, the form `tests-before-code.txt` showed.

**Run 1, at `242b0e0f`** (`mutate_lookup.run1.out.txt`, committed `c57635d8`): baseline 35 passed; the control a
harness error (pytest exit 2) and the 24 mutants as predicted, 23 killed and 1 survived; **0 against the prediction**.
Every killed mutant was caught by the tests its prediction named. One reading note: the failing-tests column cuts a
parametrized id at its first space (`[a`, `[two`), because the script reads names with `\S+`; the outcome and the
error count do not depend on that column.

## Results

Laptop, 2026-12-11, provisional until a second machine repeats them (`gates.txt`).

| # | Criterion | Result |
| --- | --- | --- |
| 1 | Tests before code, failing run recorded | **Holds.** `53ada628` before `242b0e0f`; exit 2, recorded. |
| 2 | Tests pass; ruff, format, mypy, `check_ids`; full suite | **Holds, with one note.** 35 passed. At `c57635d8`: `ruff check .` clean, `ruff format --check .` 180 files formatted, `mypy --strict` no issues in 56 source files (55 before, plus this script), `check_ids.py` clean. Full suite at `242b0e0f`: 1,858 passed, 2 skipped, 1 failed. The failure was `tests/test_feature_distribution.py::test_the_committed_survey_reproduces_from_the_archive`, whose `git show` ended "fatal: Out of memory, malloc failed" while the laptop was short of memory. Run alone right after, at the same commit, it passed (93 s). It reads only the archive and the feature-survey script, neither touched here. |
| 3 | Mutation check as predicted | **Holds.** Run 1: 25 of 25 as predicted. |
| 4 | New files only | **Holds.** `git diff 413786ef` on `scripts/hardware_submit.py`, `tests/test_hardware_submit.py` and `tests/test_hardware_t1_check.py` is empty; the branch adds five files under `scripts/`, `tests/` and `docs/`. |
| 5 | No network, no token, no results | **Holds** in the tests: a fake service only; the token test (and `L22`); the fake's `result()` raises, and no test failed on it. |
| 6 | Nothing written | **Holds** in the tests: `test_nothing_is_written_into_the_jobs_folder` compares every file's bytes before and after a cancel. |
| 7 | Live check after job 1 | **Not run.** It needs job 1, after the freezing commit. |

**For the merge.** The suite grows by 35 items, so NC-021 is re-measured at this branch's merge (Rule 6). This change is
one more item to review and merge before the freezing commit. Questions 1, 2, 3, 4 and 6 stay with the lead; the
script encodes the suggested answers to 1 and 4.

## After the first results: absent tags, run 2 (2026-12-11)

Three things the results above did not cover, and two corrections to them.

**The command line, by hand.** Every test calls `main()` in-process. Run as the operator will run it, from the branch's
root with `PYTHONPATH=src;.`: `--help` exits 0; a `.env` without a token is refused (exit 2) both when listing and with
`--cancel-waiting`, before any network; a day with `missed.json` and `--cancel-waiting` is refused (exit 2, "recorded
missed before its submit"); the probe's day folder held the same two files after (`gates.txt`).

**Absent tags.** qiskit-ibm-runtime 0.46.1's `QiskitRuntimeService._decode_job` builds each listed job with
`tags=raw_data.get("tags")`, which is `None` when the response leaves the field out. The tag check
`tag not in job.tags` then raised `TypeError` instead of refusing. Nothing was cancelled either way, but the
operator would have seen a traceback rather than the refusal. In house order: the failing test `4f327fac`
(`tests-before-code-2.txt`: 1 failed, the `TypeError` at the tag check, and 35 passed), then the fix `df212354`
(`if tag not in (job.tags or []):`), then the mutation script changed before its second run (`4ec317d4`: `L09`
matches the new text, and `L25` takes the fix back out), then run 2.

**Mutation run 2, at `df212354`** (`mutate_lookup.run2.out.txt`, `64a62f38`): baseline 36 passed; the control a harness
error (pytest exit 2) and the 25 mutants as predicted, 24 killed and 1 equivalent survivor (`L01`); **0 against the
prediction**. `L25` was caught by the no-tags test alone.

**Full suite, run 2, alone on the laptop, at `64a62f38`:** 1,860 passed, 2 skipped, exit 0 (330 s). Run 1's one failure
was an out-of-memory `git show` while other Python work ran beside it; run 2 had nothing beside it.

**Corrections to the results table above.**
- Criterion 2 was marked "Holds" on run 1, which had one failure. Run 2 is the run of record for criterion 2, and with
  it the criterion **holds** (laptop, provisional).
- Criterion 4 said the branch adds five files. It adds nine: the script, the test file, this file, and six under
  `docs/evidence/hardware-reading-vs-level/dead-submit-lookup-2026-12-11/` (the mutation script, its two outputs, the
  two failing runs before code, and `gates.txt`). `scripts/hardware_submit.py` and the existing tests are still
  unchanged against `413786ef`.
- "No test changed after the code" held for `242b0e0f`. Since then one test has been added (`4f327fac`), before its
  fix. The suite grows by 36 items, not 35, for NC-021 at this branch's merge.

**Still not proven.**
- `metrics()` raises `IBMRuntimeError` when its request fails, and `main` catches only `RefusedError`. A network error
  while listing therefore stops the script with a traceback. Every job is listed before any cancel, so nothing has been
  cancelled at that point, and the operator runs it again.
- Criterion 7, the live read-only listing of job 1's folder, waits for job 1.
- Every figure is from the laptop.

## The lead's answers to questions 1 to 4, and the change they need (2026-12-11, plan)

Answered by the lead in session on 2026-12-11, after this branch was pushed and reviewed by no one yet.

| # | Question | Answer | Change |
| --- | --- | --- | --- |
| 1 | A job already `RUNNING` | **Leave it.** It is a job that ran in amendment 41's sense: its results are never fetched, and its QPU time is reported with the run's costs. | None: the script already leaves it, and `L10` pins it. |
| 2 | More than one job with the tag | **The same rule for each job.** Each one still waiting is cancelled, each one that ran is left, the exit stays 5 so the case stands out, and it is reported. | Script and tests, below. |
| 3 | Where the printed output goes | **A comment on issue #125, the same morning.** GitHub's timestamp records when the look-up was done, and nothing in the run's folders changes. | The operator step and the script's docstring only. |
| 4 | What "still queued" means | **The scorer's `WAITING` set:** `INITIALIZING`, `QUEUED` and `VALIDATING`. None of them has run on the device, so a cancel costs nothing. | None: the script already reads `WAITING`, and `L11` pins it. |

Question 6 (which usage field the scoring code reads) is a separate decision and stays open.

**Why answer 2 needs no amendment.** Amendment 41 says "A job still queued is cancelled. A job that ran is left as it
is." Applied to each job carrying the tag, it gives answer 2 word for word. Two jobs for one tag would mean a second
submit on one day, which `run_build` refuses since `d11a7cb5`, so the case should not arise; if it does, it is
something the run's record must show, hence exit 5 and the #125 comment.

### The change (planned)

| File | Change |
| --- | --- |
| `scripts/hardware_lookup.py` | One function, `settle(device, job_id)`, applies amendment 41 to one job: read the status again, cancel it if waiting, otherwise print that it is left; a refusal is returned, not raised. `run_lookup` prints the more-than-one line before acting, settles **every** job when `--cancel-waiting` is given, raises one `RefusedError` naming every refusal after all have been tried, and returns 5 when more than one job carries the tag, otherwise 0. The docstring and `--help` say so, and that the output is posted on #125. |
| `tests/test_hardware_lookup.py` | `test_more_than_one_job_cancels_nothing_and_exits_5` is replaced (it pins the behaviour answer 2 changes) by five tests: each job settled, exit 5; listing only without `--cancel-waiting`, exit 5; a refusal on one job does not stop the cancel of the next, exit 2; each status read again before its cancel; the #125 line printed. |
| `docs/evidence/.../dead-submit-lookup-2026-12-11/` | `tests-before-code-3.txt`; `mutate_lookup.py` changed before run 3 (below); `mutate_lookup.run3.out.txt`; `gates-2.txt`. |
| this file | This section, then its results. |

**Exit codes after the change.** 0 one job; 2 refused, including a cancel the service refused (with more than one job,
after every job has been tried); 4 none found; 5 more than one, each settled when `--cancel-waiting` is given.

**The operator step, rows that change** (step 4's table and step 5):

| Printed | Exit | Do |
| --- | --- | --- |
| more than one | 5 | run the same command with `--cancel-waiting`: it cancels each one still waiting and leaves the rest |
| any outcome | any | post the whole printed output in a comment on issue #125 the same morning; for exit 5, say that one day had more than one submit |

**Mutation check, run 3 (planned before the code).** The code moves, so three mutants' text changes and the reasons of
two more change; four mutants are added. Each prediction is written in the script before the run.

- `L13` now drops the more-than-one line (`if len(jobs) > 1:` guards only the print); killed by the tests that read it.
- `L14` now returns 0 where the last line returns 5 for more than one; killed by the exit-5 tests.
- `L16` now cancels when listing only (`if cancel_waiting:` before the loop becomes `if True:`); killed by the
  list-only tests.
- `L26` settles only the first job (`jobs[:1]`); killed by the each-job test.
- `L27` raises at the first refusal; killed by the refusal-among-many test.
- `L28` drops the raise after the loop; killed by both refusal tests.
- `L29` drops the #125 line's text; killed by the #125 test.

### Acceptance criteria (for this change)

1. **Tests before code.** The five tests are committed before the code. Four fail on `f4c6a9ac`'s script (each-job,
   refusal-among-many, read-again, #125 line); the listing-only one passes there, since that behaviour does not
   change. The run is recorded.
2. **After the code:** the test file passes; the single-job tests pass unchanged; `ruff check .`,
   `ruff format --check .`, `mypy --strict` and `scripts/check_ids.py` pass; the full suite passes alone, with its
   count recorded (laptop, provisional).
3. **Mutation run 3:** every mutant and the control as predicted.
4. `scripts/hardware_submit.py` is still unchanged against `413786ef`.
5. Nothing is pushed until the lead says so.

### Results, answer 2 (2026-12-11)

Laptop, pinned environment, provisional until a second machine repeats them (`gates-2.txt`).

| # | Criterion | Result |
| --- | --- | --- |
| 1 | Tests before code | **Holds.** `d7ebdf0a` before `8e3d310b`. On `f4c6a9ac`'s script: 4 failed (each-job, refusal-among-several, read-again, #125 line), 36 passed, the listing-only test among them, as planned (`tests-before-code-3.txt`). |
| 2 | Tests, gates, full suite | **Holds.** 40 passed, the single-job tests unchanged. `ruff check .` clean; `ruff format --check .` 180 files formatted; `mypy --strict` no issues in 56 source files; `check_ids.py` clean. Full suite alone: 1,864 passed, 2 skipped, exit 0 (395 s). |
| 3 | Mutation run 3 | **Holds.** Script changed before the run (`e38cd937`); run 3 at `8e3d310b` (`mutate_lookup.run3.out.txt`, `9eefe574`): baseline 40 passed; the control a harness error (pytest exit 2) and the 29 mutants as predicted, 28 killed and 1 equivalent survivor (`L01`); **0 against the prediction**. |
| 4 | `hardware_submit.py` unchanged | **Holds.** `git diff 413786ef` on it and on the two existing hardware test files is empty. |
| 5 | Nothing pushed without the lead's word | Holds at this commit. |

**For the merge.** The test file now holds 40 items, 4 more than at `f4c6a9ac`; the suite grows by 40 for NC-021 at
this branch's merge (Rule 6). Question 6 and criterion 7 (the live listing after job 1) stay open.

## Burak's review 6362331229 (2026-12-15), plan (2026-12-23)

@BurakOztekin asked for changes at `c1fad47b`: the code and CI are fine, but this file still carries the instructions
from before the lead's answers of 2026-12-11, so an operator reading "Behaviour" or "The operator's step" would do
something else than the script does. He also asked for the script's row in `docs/team.md`.

**Checked against the script at `c1fad47b`.** He is right on each point. Five places disagree with it: the first table's
row for the script ("the one job"), Behaviour item 5 ("nothing is cancelled"), "No duplicates" ("which cancels
nothing"), the step's table (the more-than-one row) and its step 5, and the open-questions list. Question 6 is also
answered now (PR #169, 2026-12-11), and the table does not say that exit 2 can be the service refusing a cancel.

**The change.** Documentation only; `scripts/hardware_lookup.py` and its tests do not change.

| File | Change |
| --- | --- |
| this file | The sections above the first results are corrected **in place**, so there is one set of instructions, each corrected section with a dated note. The dated results and plan sections below them keep their text. The acceptance criteria name the resolved rule for several jobs. |
| `docs/team.md` | One row: `scripts/hardware_lookup.py`, owner Mert Efe Şensoy, reviewer Burak Öztekin. |

**Why in place.** The house rule that dated documents are append-only covers `docs/roadmap/` and
`docs/state-of-the-project/`. This is an implementation record, and its reader at 06:00 after a crash needs one answer,
not a history. The old text stays in git at `c1fad47b`.

**Acceptance criteria (for this change).**

1. No sentence above "Tests before code" says that several jobs cancel nothing, that the output's place is open, or
   that questions 1 to 4 or 6 are open.
2. Each row of the step's table matches the script: its exit code and what the script does.
3. `git diff c1fad47b -- scripts tests` is empty; `tests/test_hardware_lookup.py` passes; `check_ids.py`, `ruff check`
   and `ruff format --check` pass.
4. The branch merges cleanly with `main`, and with PR #143's branch, which also adds a row to `docs/team.md`.

### Results, Burak's review 6362331229 (2026-12-23, laptop, provisional)

| # | Criterion | Result |
| --- | --- | --- |
| 1 | No stale instruction above "Tests before code" | **Holds**, by a search of that part of the file. |
| 2 | The step's table matches the script | **Holds**, row by row against `run_lookup` and `settle` at `c1fad47b`. |
| 3 | Code and tests unchanged; gates | **Holds.** The diff of `scripts` and `tests` against `c1fad47b` is empty; 40 passed; ruff, format (180 files) and `check_ids.py` clean. |
| 4 | Merges cleanly | **Holds**, by trial merges with `main` at `e418900c`, and with `main` plus PR #143's `93d742c1`. |

Where a dated section below the first results says question 6 stays open, it was open when written; "The lead's
answers" above is the current state. The live check (criterion 7 of the first table) still waits for job 1.
