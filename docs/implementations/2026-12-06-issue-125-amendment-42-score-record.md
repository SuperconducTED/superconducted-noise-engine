# 2026-12-06: #125 amendment 42, what a score records

**Plan, written before the tests and the code.** Results are appended below once they exist.

## Problem / Motivation

Amendment 42 of the #125 pre-registration (PR #165, section 3.16, the lead's decision of 2026-12-05) answers
@BurakOztekin's review 6157230073 of `e475394e`. It needs two changes to the scorer that PR #142 merged as
`413786ef`:

1. **The score records nothing about the archive it read.** `main` resolves the `calibration-data` commit
   (`resolve_archive_ref`) and hands `run_score` only a callable over it. `run_score` then reads the control
   `reading_at_execution` from the latest archived file at or before `t_execute` (`execution_rows`, through
   `_latest_file`). Neither the commit nor the file is written down. A commit's time is not the time a fetch could
   first see it, so the data branch's history cannot stand in (amendment 40, corrected).
2. **An IBM read that returns nothing leaves no file.** `run_score` writes `properties-at-execution.json` only when
   `device.properties_at` returns a document or raises. `IbmDevice.properties_at` returns `None` when
   `backend.properties(datetime=...)` does, and `LocalDevice.properties_at` always does. Then no file is written,
   and amendment 40's after-day-15 description has no rule for that day.

Amendment 42 fixes both: `operations.json` records the commit (`archive_sha`) and the control file (`control_file`,
its path and time, or null), and `properties-at-execution.json` is written on every scored day. It holds the read,
the error, or a marker that nothing was returned. This is the code, before the freezing commit.

## What changes (planned)

| File | Change |
| --- | --- |
| `scripts/hardware_submit.py` | `run_score` takes `archive_sha` as a required keyword and writes it, and `control_file`, into `operations.json`. It always writes `properties-at-execution.json`, with `{"none_returned": true}` when the read gave nothing. `main` passes the resolved commit. |
| `tests/test_hardware_submit.py` | Every direct `run_score` call passes `archive_sha`. The key-set test gains the two keys. New tests pin the commit, the control file (with a file stamped exactly `t_execute` and one just after), the null control file, the marker, and the read written verbatim. The command-line test checks that `main` passes the resolved commit. |
| `docs/evidence/hardware-reading-vs-level/rehearsal-2026-11-08/check_rehearsal.py` | Checker v3. The two "holds operations only" checks accept the two new keys, with names unchanged. New checks are appended after the existing 66 (below). |
| `docs/evidence/hardware-reading-vs-level/amendment-42-2026-12-06/mutate_a42.py` | The mutation script, with its predictions, committed before its run. |
| this file | The plan and the results. |

`scripts/hardware_test_predictors.py` and `scripts/hardware_reading_vs_level.py` do not change. So amendment 38's pin
(PR #142's merge commit, `413786ef`) stands, and the dry run, which runs only the offline half, is unaffected by
construction. `scripts/hardware_t1_check.py` does not change: its scorer reads no archive.

**One correction owed to #165.** Amendment 42's opening paragraph and the 2026-12-05 reply say this PR changes
`scripts/hardware_submit.py` and its tests only. The rehearsal checker changes too, because it pins the key set of
`operations.json`. That sentence is corrected on #165's next push, on the lead's word.

## Implementation approach

- **The control file comes from the same selector the control does.** `run_score` imports `_latest_file` from
  `scripts/hardware_test_predictors.py` and calls it on `collected.files` at `t_execute`, the call `execution_rows`
  makes inside. It does not re-implement the choice, so the file recorded is the file whose values became the
  control. Recorded as `{"path": record.path, "time": record.time.isoformat()}`, or `null` when there is none. With
  no such file, the control's values are NaN and its predictions unusable, and the score still completes
  (`_execution_sources`, `UnusableSourceError`).
- **`archive_sha` is a required keyword, not a default.** A default would leave a path on which a score records
  nothing, which is what amendment 42 removes. `main` passes the `sha` it already resolved. No format check is added:
  amendment 42 does not ask for one, and the command-line test pins that the resolved value is what arrives.
- **The read is written on every scored day.** `None` becomes `{"none_returned": true}`, the error stays
  `{"error": "<type>: <message>"}`, and a document is written as returned. `none_returned` cannot be a key of IBM's
  `BackendProperties.to_dict()`, so the three shapes cannot be confused.
- **Order of work:** this plan; the failing tests; the code; the checker v3 and the mutation script with their
  predictions, before they run; then the runs and the results. The mutation run, the full suite and the rehearsal run
  Aer and need the laptop's memory: they run together in one window after a restart, or on Burak's desktop.

## Mathematical / Statistical details

N/A: no statistic. The one rule is the control file's selection, unchanged from amendment 40: among the archived
documents of `ibm_fez` at the commit read, sorted by `(time, path)`, the last whose time is at or before `t_execute`.

## Design decisions

- **Import `_latest_file` rather than copy it.** A copy could drift from the control's real selection. The import
  crosses a private name, but `scripts/hardware_test_predictors.py` stays byte-identical, which amendment 38 needs.
  Not chosen: returning the file from `execution_rows`, which would change that file and move the pin.
- **The marker `{"none_returned": true}`** over an empty file or `null`. The after-day-15 count needs three
  distinguishable shapes, and JSON `null` reads as "no file" to a careless reader.
- **No new checks on the T1 check's files.** Amendment 42 is about the main job's control.
- **Checker v3 widens the two key-set checks in place**, so the 66 names and verdicts still line up with the
  2026-11-23 reference. The new checks come after them.

## Verification (criteria and predictions, fixed before the tests)

1. **The tests fail before the code, for the predicted reason.** At the tests commit, every test that calls
   `run_score` fails at the call with `TypeError` (the unknown keyword `archive_sha`), not on an assertion. The
   command-line test fails on its key-set assertion. No other test fails. The failing tests are listed in the
   results. Because the `TypeError` hides the new assertions, each new assertion has its own mutant (criterion 4).
2. **After the code:** the selected scorer tests pass. The full suite passes, with the count recorded. `ruff check .`,
   `ruff format --check .`, `mypy --strict` and `scripts/check_ids.py` pass.
3. **Pins:** `git diff 413786ef -- scripts/hardware_test_predictors.py scripts/hardware_reading_vs_level.py
   scripts/hardware_t1_check.py` is empty.
4. **Mutation run:** every mutant's outcome matches its prediction, and the control is a harness error. A mutant
   counts as killed only when pytest exits 1 with at least one `FAILED` line and no `ERROR` line (`-rfE`). An exit 1
   from setup errors alone is a harness error (Burak's finding on PR #143, 2026-12-02).
5. **The existing mutation scripts still apply.** Every replacement text in `mutate_stage_3.py`, `mutate_merge.py`,
   `mutate_day_15.py` and `mutate_f6.py` occurs exactly once in the new `scripts/hardware_submit.py`.
6. **Rehearsal** (`rehearse_1d.sh` at the new head, checker v3):
   - every stage exits 0, and the 66 existing checks pass with the 2026-11-23 reference's names and verdicts;
   - the new checks pass: on days 1 and 3, `archive_sha` is a commit in the clone, `control_file`'s path exists at
     that commit with a time at or before `t_execute`, and `properties-at-execution.json` is `{"none_returned": true}`
     (the rehearsal's device returns nothing);
   - predicted: the day-15 report is byte-identical to the recorded one, since no script reads `operations.json`
     beyond its existence.
7. **Amendment 42's text and the code agree** on the field names (`archive_sha`, `control_file`), the marker and the
   rule, read side by side.
8. **Canonical:** Burak's desktop reproduction (criterion 9's runbook at the new head), asked on the PR.

## Related docs

- `docs/roadmap/2026-10-24-issue-125-preregistration.md`, amendments 40 and 42 (PR #165)
- `docs/implementations/2026-12-01-issue-125-preregistration-39-to-41.md`, its 2026-12-05 section
- `docs/implementations/2026-11-05-hardware-test-submission.md` (PR #142, the scorer and criteria 1 to 53)
- PR #165, @BurakOztekin's review 6157230073; PR #143, his 2026-12-02 finding on mutation runners

## Results, 2026-12-07 (laptop, provisional)

The sections above are left as written at `163b61ed`. The laptop's pinned environment, Python 3.12.10; the gates,
the rehearsal and mutation run 2 ran in the clean clone `C:\t1d`, checked out at `a4c6cc5c`. Every commit after
`a4c6cc5c` adds evidence or this section only (`git diff --name-only a4c6cc5c..HEAD`), so the code they describe is
`d0aa58db`'s.

| Commit | What it holds |
| --- | --- |
| `163b61ed` | This plan and its criteria. |
| `755c0d62` | The tests, before the code, with their failing output (`tests-before-code.txt`). |
| `d0aa58db` | The code in `scripts/hardware_submit.py`. |
| `7fb1ee27` | Checker v3, `mutate_a42.py` with its predictions, and `check_old_mutants.py`, before any run. |
| `4c335f0e` | Mutation run 1. |
| `a4c6cc5c` | The mutation script's error count moved to its own column (below). |
| `c30378ed` | The gates at `a4c6cc5c`, and the old mutants' check. |
| `145bfdc8` | The rehearsal at `a4c6cc5c` (`rehearsal/`). |
| `0aa75466` | Mutation run 2, the run of record for criterion 4. |
| the next commit | This section. |

| # | Result |
| --- | --- |
| 1 | **Holds.** At `755c0d62` the 20 selected items fail: 19 at the `run_score` call with `TypeError` on the unknown keyword `archive_sha`, and the command-line test on its key-set assertion. No other test fails (`tests-before-code.txt`). |
| 2 | **Holds.** At `a4c6cc5c`: `ruff check .` clean, `ruff format --check .` 179 files formatted, `mypy --strict` no issues in 55 source files, `check_ids.py` clean; `pytest tests/` 1,827 passed and 2 skipped (the two `qiskit_experiments` tests, which need the T1 environment), 357 s (`gates.txt`). In the T1 environment, `tests/test_hardware_t1_check.py` 43 passed (`gates-t1.txt`). The selected scorer tests pass: 20 passed, the baseline of both mutation runs. |
| 3 | **Holds.** `git diff 413786ef -- scripts/hardware_test_predictors.py scripts/hardware_reading_vs_level.py scripts/hardware_t1_check.py` is empty at the head. Amendment 38's pin stands. |
| 4 | **Holds, on run 2.** 12 mutants and the control, every outcome as predicted (`mutate_a42.run2.out.txt`). The control `C00` is a harness error (pytest exit 4). A01 to A11 are killed, each with at least one `FAILED` line and no `ERROR` line. E12 survives, as predicted: putting the control file's time through UTC again changes nothing, since it is UTC already. The failing tests are the same as run 1's, mutant by mutant. The clone's status was clean after the run; free memory 2.5 GB at the start, 2.3 GB at the end (`mutate_a42.run2.memory.txt`). |
| 5 | **Holds.** Every replacement text of the four existing mutation scripts occurs exactly once in the new `scripts/hardware_submit.py`: 42, 16, 33 and 8 mutants, 99 in all (`check_old_mutants.out.txt`). |
| 6 | **Holds.** `rehearse_1d.sh` and `check_rehearsal.py` (v3) both exit 0 (`rehearsal/memory.txt`). The checker prints 72 `pass` lines and no `fail`. Its first 66 match the 2026-11-23 reference (`day-15-2026-11-23/rehearsal.check.out.txt`) in name and verdict, line for line, and the 6 new checks follow them. On days 1 and 3, `operations.json` names the archive commit the score read; the control file is in that commit, at or before `t_execute`; and `properties-at-execution.json` is `{"none_returned": true}`. **The prediction held:** the day-15 report is byte-identical to `day-15-2026-11-23/rehearsal-report-day-15.json` (SHA-256 `5664df0a…`), and the interim report to `rehearsal-report-interim.json`. Free memory 3.0 GB at the start, 1.9 GB at the end. |
| 7 | **Holds.** Read side by side with amendment 42 on PR #165's branch at `b96e6ad0`, the field names agree: `archive_sha`; `control_file` with `path` and `time`, or null when no file is at or before `t_execute` (`_latest_file` keeps `record.time <= at`); `properties-at-execution.json` written on every scored day, holding the read, `{"error": ...}`, or `{"none_returned": true}`. `b96e6ad0` is the #165 branch with its correction, not yet pushed. At the pushed `18f71c1c`, the text names "a marker" without spelling it out. |
| 8 | **Open.** Burak's desktop reproduction is asked on the PR. |

**Beyond the plan.**

- **Run 1's control.** Run 1 (`4c335f0e`) gave every outcome as predicted. But the control's outcome text carried
  its error count ("harness error (pytest exit 4), 1 errors"), so the script compared that text with the prediction
  and counted it against. `a4c6cc5c` moved the count to its own column and changed nothing else. Run 2 is the run of
  record. Run 1 stays committed as it ran.
- **Where the after-day-15 count lives.** Amendment 42's after-day-15 description is not code in this PR. It is
  computed after day 15, by a script written before day 15's report (PR #165, the 2026-12-05 reply). This PR makes
  sure its inputs exist on every scored day.
- **NC-021.** This branch adds three test functions to `tests/test_hardware_submit.py`, so NC-021 is re-measured at
  the merge commit (Rule 6).

**Not done here.** Criterion 8. The PR itself. #165's correction, which cites these commits and goes up after this
branch is pushed.

## 2026-12-11: the QPU time read under either of IBM's names (the lead's decision, plan)

### Problem / Motivation

`score` records each job's QPU time as `fetched.metrics.get("usage", {}).get("quantum_seconds")`, into
`daily-summary.json` and `operations.json`. Amendment 27 says each morning shows "QPU seconds", and that "Gate L1 reads
job 1's QPU cost from the operational summary". IBM changed the layout of a job's metrics in API version 2026-04-15:
`usage` now holds `qpu_charge_time_seconds` and `status`, where it held `quantum_seconds` and `seconds`
(qiskit-ibm-runtime PR #3434, merged 2026-10-06, which made local mode match the service; its release note in 0.51.0).
The pinned qiskit-ibm-runtime 0.46.1 sends `IBM-API-Version: 2025-05-01` (`api/rest/base.py`), so the service may
still answer it in the old layout. Nobody has checked, and nothing in the repository holds a real job's metrics. If
the service sends only the new name, every scored day records the QPU time as null, and L1 cannot read job 1's cost
where amendment 27 says it does. The whole metrics are saved in `metrics.json` either way, so the number would not be
lost, but the record would be wrong.

**The lead's decision of 2026-12-11** (in session): read both names now, before the freeze, in this PR; one key, filled
from either name.

### What changes (planned)

| File | Change |
| --- | --- |
| `scripts/hardware_submit.py` | A function `qpu_seconds(metrics)` returns `usage.quantum_seconds` or, when that is absent or null, `usage.qpu_charge_time_seconds`, or `None` when neither is there. `run_score` fills `quantum_seconds` in `daily-summary.json` (and so in `operations.json`) from it. |
| `tests/test_hardware_submit.py` | Tests of `qpu_seconds` (each name alone, both, a zero kept, neither, a null `usage`) and one scoring test whose device reports only the new name. |
| `docs/evidence/hardware-reading-vs-level/cost-field-2026-12-11/` | The selected tests (`cost-tests.txt`), the failing run before code, `mutate_cost.py` with its predictions and its run, the gates, and the old mutants' check. |
| this file | This section, then its results. |

Unchanged: `scripts/hardware_t1_check.py` (its `t1-metrics.json` keeps the whole metrics), the rehearsal checker (the
key names do not change), `scripts/hardware_test_predictors.py` (amendment 38's pin), and amendment 42's text, whose
list of what this PR changes (`hardware_submit.py`, its tests and the rehearsal checker) still holds.

### Implementation approach

`qpu_seconds` reads `usage = metrics.get("usage") or {}` (a null `usage` is treated as empty), takes
`usage.get("quantum_seconds")`, and falls back to `usage.get("qpu_charge_time_seconds")` only when the first is
`None`. A reported 0 is kept: the test is `is None`, not falsiness, because the rehearsal's Aer device reports
`{"quantum_seconds": 0}` and 0 is a value. The old name wins when both are present, so a day scored under the old layout
records exactly what it records today. Which name the service used is read from that day's `metrics.json`.

### Mathematical / Statistical details

None. A value is copied; nothing is computed.

### Design decisions

- **One key, from either name, over both keys raw** (the lead's choice). Both keys would change the keys of
  `operations.json`, which the rehearsal checker pins, re-open the rehearsal, change the `T1` check and need a dated
  correction of amendment 42's file list in #165. One key keeps all of that, and `metrics.json` already holds the raw
  entry.
- **The old name first.** The pinned client asks for the old API version, so the old name is the expected one; reading
  it first keeps today's behaviour exactly where it already works.
- **The `T1` check unchanged.** L1 reads the main job's summary. The `T1` check's `quantum_seconds` may read null under
  the new layout; its `t1-metrics.json` keeps the value, and nothing in the check reaches `report` (the script's own
  docstring).
- **`usage.status` not recorded.** Since 0.48.0 the library can report partial usage while IBM's count is unfinished.
  A score runs on the morning after the job, long after it ends, and `metrics.json` keeps `status` if the service
  sends it.
- **No probe of IBM first.** The token is not on the laptop yet, and the account may hold no past job to read. The
  fallback costs nothing when the old name is there.

### Verification (criteria and predictions, fixed before the tests)

1. **Tests before code.** At the tests commit, every `qpu_seconds` test fails with `AttributeError` (the module has no
   `qpu_seconds`), and the new scoring test fails on its assertion (`None`, not 7.25). No other selected test fails.
   The run is recorded.
2. **After the code:** the selected tests pass; the full suite passes alone, with its count recorded; `ruff check .`,
   `ruff format --check .`, `mypy --strict` and `scripts/check_ids.py` pass.
3. **Scope:** against this branch's head before this section (`a724c021`), the only code or test files changed are
   `scripts/hardware_submit.py` and `tests/test_hardware_submit.py`. `git diff 413786ef --
   scripts/hardware_test_predictors.py scripts/hardware_reading_vs_level.py scripts/hardware_t1_check.py` is still
   empty, and the rehearsal checker is unchanged.
4. **Mutation** (`mutate_cost.py`, predictions committed before its run, the classification of `mutate_a42.py`):
   the control and every mutant as predicted. Planned mutants: the fallback dropped; the new name read first; a
   falsy test in place of `is None`; a null `usage` not handled; the scorer still reading the old way.
5. **The old mutants still apply:** `check_old_mutants.py` (99 texts in four scripts) and `mutate_a42.py`'s 12 texts
   each occur exactly once in the new `scripts/hardware_submit.py`.
6. **Rehearsal:** not re-run on the laptop. Predicted unchanged: the Aer device's metrics carry `quantum_seconds: 0`,
   which `qpu_seconds` returns (the zero test pins it), so `operations.json` and the day-15 report do not change.
   Burak's desktop reproduction (criterion 8) runs at the new head and covers it.
7. Nothing is pushed until the lead says so.

### Results, 2026-12-11 (laptop, provisional)

| Commit | What it holds |
| --- | --- |
| `b486c7e9` | This section's plan and criteria. |
| `521c3e3a` | The tests, before the code, with their failing run (`cost-field-2026-12-11/tests-before-code.txt`). |
| `e8fc3550` | `qpu_seconds` and its use in `run_score`. |
| `3036e98a` | `mutate_cost.py` with its predictions, before its run. |
| `a142c009` | Mutation run 1. |
| the next commit | The gates (`gates.txt`) and this section. |

| # | Result |
| --- | --- |
| 1 | **Holds.** At `521c3e3a`: the eight `qpu_seconds` items fail with `AttributeError` (no `qpu_seconds` in the module); the new-layout scoring test fails on `assert None == 7.25`; the old-name scoring test passes. 9 failed, 1 passed. |
| 2 | **Holds.** The 10 selected items pass. At `a142c009`: `ruff check .` clean; `ruff format --check .` 180 files formatted; `mypy --strict` no issues in 55 source files; `check_ids.py` clean. Full suite alone: 1,836 passed, 2 skipped, exit 0 (407 s), 9 more than at `a4c6cc5c`. |
| 3 | **Holds.** Against `a724c021`, the only code or test files changed are `scripts/hardware_submit.py` and `tests/test_hardware_submit.py`; the rehearsal checker is unchanged. Against `413786ef`, the predictors, `hardware_reading_vs_level.py` and `hardware_t1_check.py` are unchanged. |
| 4 | **Holds.** Run 1 (`mutate_cost.run1.out.txt`): the control a usage error (pytest exit 4); K01 to K05 killed, each with `FAILED` lines and no `ERROR` line; **0 against the prediction**. |
| 5 | **Holds.** `check_old_mutants.py`: 42, 16, 33 and 8 texts, each once. `mutate_a42.py`'s 12 mutant texts and its control text: each once. |
| 6 | **Not run, as planned.** The rehearsal's device reports `quantum_seconds: 0`, which `qpu_seconds` returns (the zero case, and K03, pin it). Burak's desktop reproduction at the new head covers it. |
| 7 | Holds at this commit: nothing pushed. |

**Still not proven.** Which name IBM's service sends to the pinned client is still unknown; this change makes either one
land in `operations.json`. The first real answer is job 1's `metrics.json`. If the service sent a third name, or a
value under `usage` in another shape, the field would be null again; L1's report would then read `metrics.json`, and
it would be recorded. **For the merge:** the suite grows by 9 more items at this branch's merge (NC-021, Rule 6).

## Burak's review 6362217965 and amendment 43's day floor (2026-12-23, plan)

### Problem / Motivation

@BurakOztekin's review of `d2197cad` (2026-12-15): recording `control_file: null` does not say whether that day counts in
the comparison, what the denominator is, or what is reported with no comparable day. He asked for the rule in the
pre-registration and for the behaviour to be checked, before the freeze. Amendment 43 (PR #165, commit `4f833233`,
the lead's decision of 2026-12-23) states it. Its part 1 is a rule for the count script owed before day 15. Its part 2 is
code in this PR's file: A1 and A2 are each decided only on at least 10 days on which both of that condition's
predictors have a usable row.

**What the code does today** (`d2197cad`): `level_minus_other` drops a row without both predictions, and only `completed_days`,
which counts any scored discriminating row, is held to `MIN_ARM_A_DAYS`. With the control missing on 11 of 14 strong
days, A2 passes on 24 rows from 3 days and S1 reads "A1, A2 and A3 pass".

### What changes (planned)

| File | Change |
| --- | --- |
| `scripts/hardware_submit.py` | `run_report`'s `condition` counts the days of its pairs, reports them as `days`, and is inconclusive, and does not pass, below `MIN_ARM_A_DAYS`. The docstring says so. |
| `tests/test_hardware_submit.py` | Tests only added: the floor at 10, 9 and 3 days for A2 and for A1, a control missing on part of each day, and a score with no control file read by the report. |
| `docs/evidence/hardware-reading-vs-level/day-floor-2026-12-23/` | The failing run before code, the selected tests, the mutation script and its run, the gates. |
| this file | This section, then its results. |

`run_score` does not change: it already writes the null, and the day's rows stay for A1, A4 and `c`.

### Implementation approach

`pairs` holds `(D, day)` only for rows with both predictions, so the number of distinct days in it is amendment 43's
count. `batch_means` keeps the raw test beside it, so the report still shows what the test alone gave. `s1_reading` is not
changed: it already reads amendment 29's first row when either condition is inconclusive.

### Mathematical / Statistical details

No new number. The floor is amendment 28's 10 of 14, whose no-information values were measured with up to four missed
days (0.045 to 0.081, N2 at `1a220220`); the reasons are in amendment 43.

### Verification (criteria and predictions, fixed before the tests)

1. **Tests before code.** On `d2197cad`'s script the below-floor cases fail on `inconclusive`, and the others fail on the
   missing `days` key. The run is recorded.
2. **After the code:** every existing test passes unchanged; the full suite passes, with its count; `ruff check .`,
   `ruff format --check .`, `mypy --strict` and `check_ids.py` pass.
3. **Mutation** (`mutate_floor.py`, committed with its predictions before its run, the runner of `mutate_cost.py`): every
   outcome as predicted.
4. **The old mutants still apply:** `check_old_mutants.py`, and `mutate_a42.py`'s and `mutate_cost.py`'s texts, each once.
5. **Scope:** against `d2197cad`, the only code or test files changed are the two above.
6. **Rehearsal** not re-run here: two scored days are inconclusive under both rules. Burak's desktop run (criterion 8)
   moves to the new head.
7. Nothing is pushed until the lead says so.

### Results, 2026-12-23 (laptop, provisional)

| Commit | What it holds |
| --- | --- |
| `7d55d6b0` | This section's plan and criteria. |
| `325fd4cf` | The tests, before the code, with their failing run (`day-floor-2026-12-23/tests-before-code.txt`). |
| `64e13aca` | The floor in `run_report`. |
| `e6d3664d` | `mutate_floor.py` with its predictions, before its run. |
| the next commit | Mutation run 1 and the gates; then this section. |

| # | Result |
| --- | --- |
| 1 | **Holds.** 8 failed, 2 passed (the existing `test_s1_needs_ten_completed_days`). The four below-floor cases fail on `inconclusive`; the two 10-day cases, the partly missing control and the end-to-end day fail on the missing `days` key. |
| 2 | **Holds.** Full suite alone at `e6d3664d`: 1,844 passed, 2 skipped (the `T1` environment's tests), exit 0, 424 s; 8 more than at `d2197cad`, with no existing test changed. `ruff check .`, `ruff format --check .` (181 files), `mypy --strict` (55 source files) and `check_ids.py` clean. |
| 3 | **Holds.** The control a usage error (pytest exit 4); F01 to F06 killed; F07 survived as an equivalent mutant; 0 against the prediction. |
| 4 | **Holds.** `check_old_mutants.py`: 42, 16, 33 and 8 texts, each once; `mutate_a42.py`'s 13 and `mutate_cost.py`'s 6, each once. |
| 5 | **Holds.** Only `scripts/hardware_submit.py` and `tests/test_hardware_submit.py`. |
| 6 | **Not run, as planned.** `check_rehearsal.py` reads the A1 and A2 blocks' `passes` and pins none of their keys, so the new `days` key does not break it (read, not run). |
| 7 | Holds at this commit. |

**Still open.** Bengisu's review of amendment 43's part 2, which changes the decision rule. Burak's re-review and his desktop reproduction at the new head. Part 1 of amendment 43 is not code here: it
belongs to the count script owed before day 15's report. **For the merge:** the suite grows by 8 more items (NC-021,
Rule 6).
