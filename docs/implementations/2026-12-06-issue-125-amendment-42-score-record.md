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
