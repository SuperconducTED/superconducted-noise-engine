# 2026-11-15: issue-104-sweep-half-hour-step

The plan is written first, with the prediction fixed before the change; the measured baseline and the
results are appended below it in later commits. Decision by @mertefesensoy on 2026-11-15 (option B of
issue #104).

## Problem / Motivation

Issue #104 asks whether the daily sweep's 1 h step is worth refining. The sweep (#49, PR #90) queries
the trailing 48 h of IBM's calibration history at a 1 h step, so it cannot reliably see a document that
IBM supersedes in under an hour. The issue was written on one week of September data (NC-058, capture
at most 88.1%) and left the 0.5 h option deliberately unmeasured, because a replay of real 1 h sweeps
against ground truth did not reproduce the ledger (IBM's history index lags publication).

Since 2026-09-30 the capture job (`calibration-health.yml`, ADR-025 amendment of 2026-09-29) has
enumerated every settled day at 0.25 h and written one row per document to `health/capture.tsv` on
`calibration-data`. That record answers the question the issue's proposed 30 min probe was for, over
six weeks instead of one, without a query to IBM. A scratch draft of this PR's script, run on the lead's
laptop before this plan was written, showed: capture falling from about 86% to about 70% per week, every
missed document living under one hour, and no document that lived an hour or more missed. Those scratch
runs are not evidence; the committed script's output (next commits) is.

## What changed (planned)

| File | One-sentence description |
| --- | --- |
| `.github/workflows/calibration-poll.yml` | `SWEEP_STEP_HOURS` from `'1'` to `'0.5'`, and the comment block above it restated for the new step. |
| `.github/workflows/calibration-health.yml` | The comment on `CAPTURE_STEP_HOURS` names the sweep's new step; the value stays `'0.25'`. |
| `docs/evidence/capture-rate-2026-11/capture_lifetimes.py` | Reads `health/capture.tsv` by blob at a pinned `calibration-data` commit and reports capture by week and by document lifetime. |
| `docs/evidence/capture-rate-2026-11/*.out.txt`, `README.md` | The committed script's output at the baseline anchor, and what it answers. |
| `docs/numerical-claims.md` | New rows for the baseline (ids from NC-099, see Design decisions). |
| `docs/implementations/2026-11-15-issue-104-sweep-half-hour-step.md` | This record. |

## Implementation approach

One configuration value changes. The sweep step derivation is unchanged: when the sweep cron fires,
`HIST_START` is the run's clock minus `SWEEP_WINDOW_HOURS` and the query instants are `HIST_START + k *
SWEEP_STEP_HOURS`. At 0.5 h a sweep makes 96 historical queries plus one current fetch (97), against 49
at 1 h; #104's table estimates about 3.5 minutes at the measured 2 s per historical query, inside the
job's 60 minute timeout for a sweep.

The capture job's step stays at 0.25 h, so `TestWorkflowPins.test_the_capture_grid_is_strictly_finer_than_the_sweep`
(capture strictly finer than the sweep) still holds and the instrument that measures capture does not
change. That is what lets the week after the change be read the same way as the weeks before it.

## Mathematical / Statistical details

**Which document a query returns.** Order the documents by `last_update_date` `t_1 < t_2 < ...`. A
historical query at instant `q` returns the latest document stamped at or before `q`, so document `d` is
returned exactly for `q` in `[t_d, t_{d+1})`. Its **lifetime** is `L_d = t_{d+1} - t_d`.

**The grid guarantee.** A grid `q_k = q_0 + k s` lands inside every half-open interval of length at
least `s` that lies within its window. So a sweep at step `s` samples every document with `L_d >= s`
inside its window; a document with `L_d < s` is sampled only if the grid's phase happens to fall in it.
"Samples" is not "retrieves": it assumes IBM's history index returns at sweep time the document it
returns later. The baseline tests that assumption at `s = 1 h`.

**Capture.** Over a set of days, `capture = held / exist`, with `held` the documents the scheduled
pipeline retrieved (`captured`, `archived_not_served`) and `missed` the rest (`MISSED`, `backfilled`),
`exist = held + missed`, exactly as `scripts/capture_record.py` defines it. It is an upper bound, like
NC-058: a document living less than 0.25 h can escape the capture enumeration too.

**Unknown lifetimes.** A lifetime is unknown when any UTC day from `day(t_d)` to `day(t_{d+1})` is not
in the record (the successor may be a document nobody enumerated), or when `d` is the last document.
Such documents are counted, reported, and left out of every lifetime-stratified figure.

## Prediction (fixed before the change)

**Evaluation days E.** Let `S` be the UTC date of the first scheduled sweep whose log reads `every
0.5h`. E is the 7 consecutive UTC days starting at `S - 1` (the first day a 0.5 h sweep's 48 h window
covers entirely). A day that no scheduled 0.5 h sweep window covers entirely (both covering sweeps
skipped) is reported and replaced by the next day. The capture job records a day three days after it,
so E is complete about 9 days after `S`.

**P1, the test.** Among the documents of E with a known lifetime of 0.5 h or more, **0 are missed**.
The baseline (next commits) gives the same count before the change. P1 can fail cleanly: one missed
document with `L >= 0.5 h` fails it.

- If P1 holds: the history index serves sub-hour documents inside the live 48 h window, as the 1 h
  grid's record suggests, and option C (a 0.25 h sweep with the capture step moved to 0.125 h, so the
  quarter-hour instants stay a subset) is proposed on #104 with this result as its evidence.
- If P1 fails: each missed document with `L >= 0.5 h` is listed with the sweep's query instants around
  it, read from the ledger, before any further change. The step stays at 0.5 h meanwhile: from the same start, its
  instants include every instant the 1 h grid would query, so it samples at least what 1 h did.

**Reported, no bar:** capture over E, against the baseline's last weeks; misses among documents
living 0.25 to 0.5 h and under 0.25 h; the 0.5 h sweeps' durations from the Actions runs, against the
3.5 minute estimate; `capture_7d` from the dashboard. A weekly rate gets no bar because it has fallen
on its own by about 3 points a week, so a before-and-after difference would confound the change with
the trend.

## Design decisions

| Option | Chosen? | Why |
| --- | --- | --- |
| A. Keep 1 h | No | Capture is falling, and the misses are the sub-hour documents a 1 h grid cannot see by construction. |
| **B. 0.5 h, capture stays at 0.25 h** | **Yes** | One value; the instrument is unchanged; P1 tests the one real unknown (the index in the live window) with a prediction that can fail; reversible. |
| C. 0.25 h now | Not yet | Its guaranteed gain is larger, but the pin forces the capture step finer in the same change, so the sweep and its measurement would move together. It is the proposed next step if P1 holds. |
| C with capture at 0.1 h, as #104 proposed | Replaced by 0.125 h | 0.125 h keeps today's quarter-hour instants as a subset (0.25 is a multiple of 0.125, not of 0.1), so the old capture figure stays computable from the new record. |

**Call volume.** The 2026-09-10 sweep design (`docs/implementations/2026-09-10-scheduled-calibration-sweep.md`)
rejected a scheduled 0.5 h step because "96 calls per day, sustained" was "above anything observed".
Since 2026-09-30 the capture job has enumerated one settled day at 0.25 h (96 query instants) every day it
ran, so that volume is now observed and sustained; the count of its runs goes in the baseline below.

**`docs/decisions.md` is not edited.** ADR-025's amendment of 2026-09-29 says the capture step is "finer
than the sweep's 1 h"; that was true on its date and stays true as a dated statement, and the rule it
states (capture strictly finer than the sweep) still holds and is pinned by the test. Leaving the file
alone also avoids the append conflict PR #145 and PR #150 already have there.

**NC ids.** The new rows take NC-099 onward. PR #150's pending row is written as "ID pending", taking the
next free id at its merge, so it does not collide; the PR description says so.

## Verification

```bash
PYTHONPATH=src python -m pytest tests/test_calibration_poll_workflow.py tests/test_capture_record.py -q
PYTHONPATH=. python docs/evidence/capture-rate-2026-11/capture_lifetimes.py --ref d08263a97a7524f49f9fe2841584188aa408d443
ruff check . && ruff format --check . && mypy --strict && python scripts/check_ids.py
```

After the change, P1 is evaluated with the same script at a later `calibration-data` commit, `--from`
and `--to` set to E's first and last day.

## Related docs

- Issue #104; #49 and PR #90 (the sweep); PR #105 and `docs/evidence/capture-rate-2026-09/` (the
  capture measurement, NC-056 to NC-060); ADR-025's amendment of 2026-09-29 in `docs/decisions.md`.
- `docs/implementations/2026-09-10-scheduled-calibration-sweep.md` and
  `docs/implementations/2026-09-29-capture-rate-measurement-and-tracking.md`.

## Results, 2026-11-15: the baseline and the change (laptop, provisional)

The sections above are left as written at `188dd17a`. Since then:

| Commit | What it holds |
| --- | --- |
| `188dd17a` | This record's plan and prediction, before anything below. |
| `f40e3d27` | `capture_lifetimes.py`, with no output beside it. |
| `a46d7471` | Its output from the committed copy at `calibration-data` @ `d08263a9`, and the folder's README. |
| the next commit | `SWEEP_STEP_HOURS` to `'0.5'`, both workflow comments, NC-099 to NC-101, and this section. |

**The baseline** (`docs/evidence/capture-rate-2026-11/baseline-2026-09-30_11-11.out.txt`): 1,684
documents over 42 recorded days (2026-09-30 to 2026-11-11, 2026-11-01 missing), capture 75.5% (NC-099),
weekly from 86.0% down to 68.6% and 71.8%; 0 of 250 documents that lived 1 h or more missed (NC-100);
44 of 789 that lived 0.5 h or more missed (NC-101, P1's baseline); all 413 misses lived under 1 h
(longest 0.914 h). Two documents have no known lifetime and are left out. Against the scratch draft run
before the plan, every figure is the same; two that this session quoted from the scratch run, "0 of 251"
and "44 of 790", counted those two documents and are corrected here to 250 and 789.

**Call volume, now measured.** The record names 38 distinct capture runs over its 42 days (a run catches
up to three settled days), each enumerating at 0.25 h, so 96 query instants per settled day have been
sustained since 2026-09-30. That is the volume the 2026-09-10 design called "above anything observed";
a 0.5 h sweep adds 48 queries a day to the 49 the sweep makes now.

**The change.** `.github/workflows/calibration-poll.yml`: `SWEEP_STEP_HOURS` from `'1'` to `'0.5'`, and
its comment restated (the step, its call count, NC-100, NC-101, P1 and the pin). `.github/workflows/calibration-health.yml`:
the comment on `CAPTURE_STEP_HOURS` names the sweep's step; the value stays `'0.25'`. `docs/numerical-claims.md`:
NC-099 to NC-101, dated anchors on `calibration-data`.

**Checks** (Python 3.12.10, the exact pins, `PYTHONPATH=src`):

- `tests/test_calibration_poll_workflow.py` and `tests/test_capture_record.py`: 34 passed.
- The pin is live: with `SWEEP_STEP_HOURS` set to `'0.25'` (equal to the capture step) in place,
  `test_the_capture_grid_is_strictly_finer_than_the_sweep` fails; the file was restored from a backup
  copy and its SHA-256 checked.
- `ruff check .` and `ruff format --check .` (ruff 0.15.12): clean, 122 files. `mypy --strict`: clean,
  49 source files. `scripts/check_ids.py`: no duplicate or colliding identifiers.
- No test was added or removed, so NC-021 is not touched by this PR; the full suite was not run here
  (CI runs it on the PR).

**Not done here.** P1 is evaluated after the change, about 9 days after the first 0.5 h sweep. Burak's
desktop run of this PR's checks is owed. Whether the missed documents carried new device states is not
measured (it needs a backfill from IBM's history, and the oldest misses, from 2026-09-30, pass the 60-day
retention of NC-026 about 2026-11-29).

## Amendment 1, 2026-11-15: before the push, and before any data after the change

Written after a review pass on the local branch, before the branch was pushed and before any sweep ran
at 0.5 h, so no figure after the change existed. The prediction section above is left as written; this
section adds to it and corrects one sentence.

**1a. A recorded lifetime is an upper bound.** A document that escaped both the 0.25 h capture
enumeration and the archive appears nowhere in the record. If one sits between a document and its
recorded successor, the document's true lifetime is shorter than the recorded one, and a 0.5 h grid is
no longer guaranteed to land inside it. Such a document lived under 0.25 h, since the capture grid
would otherwise have served it. **P1 counts misses by recorded lifetime, and no miss is excused by a
document nobody saw.** Each miss with a recorded lifetime of 0.5 h or more counts against P1 and is
reported with this caveat. This makes P1 harder to pass, not easier.

**1b. When P1 is read, and what replaces a missing day.** A document stamped late on E's last day has
an unknown lifetime until the next day is recorded, and would otherwise drop out of the count silently.
So P1 is read at the first `calibration-data` commit whose capture record contains the day after E's
last day, and the output's count of E documents with an unknown lifetime is reported beside the P1
line. A day of E missing from the record is replaced by the next recorded day, so that E always holds
7 recorded days; the reading then waits for the day after the new last day.

**1c. A correction to the prediction section.** "As the 1 h grid's record suggests" credits the sweep.
The record shows only that the pipeline as a whole (the hourly poll and the daily sweeps) missed no
document that lived 1 h or more. It does not show which path retrieved each one. The ADR-025 ledger
holds that, and it was not read here. NC-100, the evidence README and this PR's description say it
that way.

**The window, measured.** `_build_historical_window` in `src/superconducted/calibration/poller.py`,
called with a 48 h window (`2026-11-12T07:59:13Z` to `2026-11-14T07:59:13Z`) and the step strings the
workflow passes:

| Step string | Instants | Spacing | Last instant |
| --- | ---: | --- | --- |
| `'1'` | 48 | 3,600 s | `2026-11-14T06:59:13Z` |
| `'0.5'` | 96 | 1,800 s | `2026-11-14T07:29:13Z` |

`poll_once` also fetches the current document once per backend, so a 0.5 h sweep makes 97 calls
against 49. The value reaches the builder as the string `'0.5'` (`HIST_STEP="$SWEEP_STEP_HOURS"`),
which it parses as a float; the 1 h fallback the 2026-09-02 record describes was fixed then and does
not occur here.

## Note, 2026-11-15: Rule 7's clause (b) on NC-099 to NC-101

Added after amendment 1. No data from after the change had been read. It changes no number, source,
`Last verified` date or prediction.

PR #151 adds Rule 7 to the register. A row measured from outside the merge graph must name an immutable
ref (a), name the live artifact that supersedes it (b), and say it is not the current value (c). All
three rows here are measured from `calibration-data`. Each met (a) and (c), but none met (b): each ended
"Dated anchor, not a current value." PR #152's audit of the register stopped at its own tip, so it did
not see these rows. This was found on 2026-11-15, while reading Issue #92's state.

Each row's closing sentence is now a line in the form PR #152 uses, so that Issue #153's proposed
exemption marker (`**Rule 7, YYYY-MM-DD`) finds it. NC-099's line names the live artifact, the same
command run with `--ref` at a later `calibration-data` commit, and says the capture job extends
`health/capture.tsv` each day (`calibration-health.yml`, `cron: '17 3 * * *'`). NC-100 and NC-101 say
the same in short. The lead approved the wording in the session's question dialog.

## Amendment 2, 2026-11-20: a day of E whose covering sweep was skipped (Baha's review)

Appended; nothing above is edited. Written before this PR merged, so every sweep so far ran at 1 h and no figure
after the change exists. This section is the plan; the code follows it.

**The finding.** Baha's review 5927517413 (CHANGES_REQUESTED, 2026-11-16) is about `capture_lifetimes.py`, lines 116
to 118. `chosen` keeps every document stamped in `lo..hi`. So a day of E whose sweep was skipped, but which still has
captured documents, stays in E. Yet the prediction section says such a day "is reported and replaced by the next
day". The script has no input that names such a day, and `--from` and `--to` cannot express an E with a gap in it.

**Reproduced first, on the code as it is.** The synthetic record covers 2026-11-16 to 2026-11-24, with two documents a
day, at 06:00 and 18:00. All are captured except 2026-11-21 06:00, which is missed: that day's sweep was skipped, and
the hourly poll caught only the 18:00 document. `--from 2026-11-16 --to 2026-11-24` selects all 18 documents, and P1
reads "1 of 17". So P1 fails on a day the protocol removes. The test below re-makes this record.

**The lead's decision, 2026-11-20: which skipped sweep makes a day uncovered.** Day D of E is uncovered when the
scheduled sweep dated D+1 did not run.

- Only D+1's 48 h window covers D entirely. The sweeps dated D and D+2 each cover part of D. They meet near the sweep
  hour, with a gap of up to about 2 h when their dispatch times differ (09:00 to 11:15 UTC).
- This is the prediction section's "no scheduled 0.5 h sweep window covers [it] entirely". Its bracket, "(both
  covering sweeps skipped)", is corrected: one skipped sweep, D+1's, is enough. Under the bracket's reading, a miss in
  that gap would count against P1, although no 0.5 h grid could have guaranteed it.
- An uncovered day is reported and replaced by the next day, as written. Amendment 1b still holds: E keeps 7
  recorded, covered days, and P1 is read at the first commit whose record holds the day after E's new last day.
- "Ran" is read by `sweep_days.py` (this folder). D+1 had a scheduled sweep when some ledger poll time dated D+1
  holds more than one row, which is `classify_polls`' rule in `scripts/capture_rate_analysis.py`, and falls inside a
  scheduled run of `calibration-poll.yml`. The scheduled runs are listed from the Actions runs API (`event=schedule`)
  and saved beside the script, so the reading survives GitHub's 90-day expiry.

**The script.** `capture_lifetimes.py` gains `--exclude-day YYYY-MM-DD`, repeatable, for the uncovered days found by
the rule above.

- An excluded day's documents leave `chosen`, and the day leaves the weekly table.
- Lifetimes still use the whole record: an excluded day's documents remain successors of earlier ones.
- The output names the excluded days and counts the recorded days left in `lo..hi`, so a reader can see that E holds
  7.
- An excluded day outside `lo..hi`, or the same day given twice, is refused.
- Without the flag, the output does not change.

**The baseline is checked the same way.** `sweep_days.py`, run from its committed copy, must find a scheduled sweep on
every day from 2026-09-30 to 2026-11-14. That span covers each day of the record (2026-09-30 to 2026-11-11) and the
day after it. If it does, no baseline day would be excluded, and NC-099 to NC-101 stand. A day without one is reported,
and its effect on the baseline is measured, before anything else changes.

| # | Criterion |
| --- | --- |
| A1 | Without `--exclude-day`, the baseline command at `d08263a9` gives output byte-identical to the committed `baseline-2026-09-30_11-11.out.txt`. |
| A2 | On the synthetic record, `--exclude-day 2026-11-21` leaves 16 documents selected, P1 reads "0 of 15", and the output names 2026-11-21. Without the flag: 18 documents and "1 of 17", as reproduced. |
| A3 | An excluded day outside `lo..hi`, or the same day twice, is refused with a message and a nonzero exit. |
| A4 | A test pins A2 and A3, running the script on a synthetic record in a temporary git repository. Each new line is mutation-checked, with predictions written first. |
| A5 | `sweep_days.py`, from its committed copy at `d08263a9` with the committed runs file: a scheduled sweep on every day from 2026-09-30 to 2026-11-14. |
| A6 | ruff, `ruff format --check`, `check_ids.py`, `mypy --strict` and `pytest tests/` pass on the exact head, with the exact pins. |

### Results of amendment 2, 2026-11-20 (laptop, provisional)

Run with the exact pins (`C:/t/pin125`). The code and test are at `aa044285`, and the mutation script at `8e0c7dd4`.
This results commit changes only `docs/`.

| # | Result |
| --- | --- |
| A1 | **Holds.** With the new code, the baseline command at `d08263a9` gives output identical to the committed `baseline-2026-09-30_11-11.out.txt`, line endings normalised. The committed file is LF; Windows stdout writes CRLF. |
| A2 | **Holds.** On the synthetic record, `--exclude-day 2026-11-21` selects 16 documents, P1 reads "0 of 15", and the output names 2026-11-21 with 8 recorded days left. Without the flag: 18 documents and "1 of 17", which is the reproduction on `6dcfea3d`'s code. |
| A3 | **Holds.** 2026-11-25 and 2026-11-15 are refused as outside 2026-11-16 to 2026-11-24, naming the day. 2026-11-21 given twice is refused as given twice. Each refusal exits nonzero and prints no selection. |
| A4 | **Holds.** `tests/test_capture_lifetimes.py` (6 tests) re-makes the record in a temporary git repository. The 13 mutants of the new lines were run in a `git archive` copy: 13 caught, all by an assertion, none against the prediction (`mutation-amendment-2.tsv`). N13 (`action="store"`) was expected to crash, and it does, in the subprocess; the test's exit-code assertion is what catches it. |
| A5 | **Holds.** `sweep_days.py`, run from its committed copy at `d08263a9` with the committed runs file, finds a scheduled sweep on 46 of 46 days from 2026-09-30 to 2026-11-14 (`sweep-days-2026-09-30_11-14.out.txt`). No baseline day would be excluded, so NC-099 to NC-101 stand. An earlier one-off look, before the script existed, gave the same answer over 2026-09-27 to 2026-11-14 with a stricter burst size (at least 5 rows); it is not cited as evidence. |
| A6 | **Holds**, on a throwaway merge of `8e0c7dd4` with `main` at `b9fcddea`. The merge's tree is `b0d9f5ec`, the same object as the trial merge's, and `superconducted.__file__` is the merge worktree's own `src`. ruff, `ruff format --check` and `check_ids.py` are clean, and `mypy --strict` finds no issues in 51 source files. `pytest tests/`: 1,438 passed, 0 skipped, in 5 min 50 s. |

**Not changed by this section.** NC-021: the merge measures 1,438 against `main`'s 1,432 (the 6 new tests). That is a
trial merge, not a merge commit, so the register is re-measured at this PR's merge under Rule 6. Burak's desktop run
is still owed.

## Amendment 3, 2026-12-01: what "the sweep ran" means, and P1 counts the sweep (Baha's review 6043186254)

Appended; nothing above is edited. Written before this PR merged, so no sweep has run at 0.5 h and no figure after the
change exists. `main` (`95886511`) was merged into the branch first, as `184fa221`, without conflicts. This section is
the plan; the code follows it.

**The two findings, reproduced first** (laptop, provisional; `calibration-data` at `1e87fb12` and `d08263a9`, and the
Actions runs API, read on 2026-12-01):

1. **A sweep that returns one document reads as "did not run".** `sweep_days.py` takes a poll time with more than one
   ledger row as a sweep (`classify_polls`). A sweep files one row per distinct document it returned, already-archived
   ones included (decision `duplicate`). So a sweep whose 48 h window held a single document files one row.
   - **A real case.** The scheduled sweeps of 2026-11-16 and 2026-11-17 ran, inside the 112-hour gap in IBM's
     documents. Their logs read `Backfill sweep: 2026-11-14T13:06:30Z .. 2026-11-16T13:06:30Z every 1h` and
     `Backfill sweep: 2026-11-15T13:48:30Z .. 2026-11-17T13:48:30Z every 1h`. Each filed one row, a `duplicate` of
     `20261113T162759000000Z`.
   - **What the rule does with it.** `classify_polls` calls both polls hourly, so amendment 2's rule would mark
     2026-11-15 and 2026-11-16 uncovered. The capture record has both as `no_documents` days, so P1's count would not
     have changed on those two days; E's make-up would have, and the rule reads "ran" wrongly.
   - **Not checked.** One-row sweeps before 2026-11-14 are not looked for, beyond the span B5 re-reads below.
2. **P1 credits the sweep with what the hourly poll caught.** P1 counts a document as held when any scheduled path
   retrieved it (`HELD`: `captured`, `archived_not_served`). Over the baseline (`d08263a9`, documents stamped
   2026-09-30 to 2026-11-11), 789 documents have a known lifetime of 0.5 h or more. Of these, **60 appear in no
   scheduled sweep's ledger rows**: 44 are P1's misses (NC-101), and the other 16 were held through another path.
   - **What that means.** At 1 h, the sweep alone missed 60, not 44, and P1 as written could pass with a sweep that
     missed documents an hourly poll happened to catch.
   - **How the sweeps were counted here.** Poll times with more than one row, inside a run of the committed
     scheduled-runs file. Dispatched backfills, 21 multi-row poll times outside those runs, are left out.
   - **The backfill half of the finding does not hold.** A document recovered only by a manual backfill is
     `backfilled`, which `MISSED_BY_PIPELINE` counts as missed (`scripts/capture_record.py`). So a backfill cannot make
     P1 pass.

**The lead's decisions, 2026-12-01.**

- **"The sweep ran" is read from its log.** D+1 had a scheduled sweep when a scheduled run of `calibration-poll.yml`
  that started on D+1 (UTC) logged `Backfill sweep: <start> .. <end> every <step>h`. That is the line the prediction
  section already uses to define S. Logs expire after 90 days, so the list is fetched when it is read and saved beside
  the scripts as a file. The ledger's row count is no longer used for this, and `classify_polls` in `scripts/` is left
  as it is, since earlier registered figures rest on it.
- **P1 counts the sweep.** P1 becomes: among the documents of E with a known lifetime of 0.5 h or more, **0 appear in
  no scheduled 0.5 h sweep's ledger rows.**
  - A sweep's rows are the ledger rows whose poll time falls inside a run of the saved list.
  - Amendment 1a's caveat applies unchanged.
  - Its baseline at the 1 h step is 60 of 789, which gets a new register row, its id allocated at merge.
  - The pipeline-level count, NC-101's, is still printed and reported, with no bar.
  - The prediction section's "If P1 holds" now follows from P1. Amendment 1c's correction still stands for the
    baseline, whose 0 of 250 (NC-100) is the pipeline's.

**The code.**

- **`sweep_runs.py`, new.** Lists the scheduled runs of `calibration-poll.yml` in a date range through `gh api`, reads
  each run's log, and writes the runs whose log has the sweep line, with the logged window and step. The line's parser
  is a pure function and is tested; the fetch is not.
- **`sweep_days.py`.** Reads that file instead of the ledger and the runs file, and prints each day's sweeps with their
  step. `--step` keeps one step only, 0.5 for E.
- **`capture_lifetimes.py`.** `--sweep-runs <file>` adds the sweep-level P1 line, from the ledger at the same `--ref`
  and the rows inside the listed runs. Without the flag, the output does not change.
- **Unchanged.** `scheduled-runs-2026-09-27_11-15.tsv` stays as committed, as amendment 2's input.

| # | Criterion |
| --- | --- |
| B1 | The parser returns the window and step for a log with the sweep line (`1h` and `0.5h`), and nothing for a log without it. |
| B2 | `sweep_days.py`, on a synthetic sweep-runs file, reports a day with a listed run as having a sweep and a day without one as having none. With `--step 0.5`, a 1 h sweep does not count. |
| B3 | `capture_lifetimes.py --sweep-runs`, on a synthetic record and ledger, counts in the sweep-level line a held document that appears only in a poll's rows outside the listed runs, and does not count it in the pipeline line. A document in a listed run's rows is not counted, even when that run filed a single row. |
| B4 | Without `--sweep-runs`, the baseline command at `d08263a9` gives output byte-identical to the committed `baseline-2026-09-30_11-11.out.txt` (A1 again). |
| B5 | The tests for B1 to B3 are committed before the code, and fail at `184fa221` where they test new behaviour. |
| B6 | `sweep_runs.py`, fetched for 2026-09-30 to 2026-11-19, lists one sweep run on every one of those days, among them 2026-11-16 and 2026-11-17 with step 1 and the windows above. The file is committed. |
| B7 | `sweep_days.py` on that file finds a scheduled sweep on every day from 2026-10-01 to 2026-11-15, so amendment 2's A5 still holds under the new rule, and on 2026-11-16 and 2026-11-17. |
| B8 | `capture_lifetimes.py --ref d08263a9 --sweep-runs <B6 file>` prints the sweep-level line as 60 of 789, and the pipeline line unchanged at 44 of 789. |
| B9 | Every new line is mutation-checked, with predictions committed before the run. ruff, `ruff format --check`, `mypy --strict`, `check_ids.py` and `pytest tests/` pass on the head, with the exact pins. |

**Not changed by this section.** NC-099 to NC-101 keep their values. NC-101's note changes from "the baseline of
#104's P1" to the pipeline-level count, beside the new row. The workflow comment, the evidence README and the PR body
restate P1 the same way.

### Results of amendment 3, 2026-12-01 (laptop, provisional)

Run with the exact pins (Python 3.12.10). The commits:

| Commit | What it holds |
| --- | --- |
| `2d9ad315` | The plan above. |
| `35c6fc2e` | The tests. |
| `0864c524`, `394b1074` | The code; the second makes the fetch ask a week at a time. |
| `9baaf0d8`, `4f724d2b` | The mutation script and one retargeted mutant, both before its run. |
| `61481c58` | The runs' outputs and P1's wording. |

The suite ran on a clean clone of `61481c58`. This results commit changes only `docs/`.

| # | Result |
| --- | --- |
| B1 | **Holds.** `sweep_line` returns the window and step for the 1 h and the 0.5 h line, behind the runner's timestamp column, and `None` for a log without it. |
| B2 | **Holds.** On a synthetic list, a day with a listed run has a sweep, whatever its ledger rows, and a day without has none; with `--step 0.5` a 1 h sweep does not count. |
| B3 | **Holds.** On a synthetic record and ledger, the document held only through a poll outside the listed runs is counted by the sweep-level line (1 of 5) and not by the pipeline line (0 of 5). The document in a listed run that filed a single row is not counted. |
| B4 | **Holds.** Without `--sweep-runs`, the baseline command at `d08263a9` gives output identical to `baseline-2026-09-30_11-11.out.txt` (line endings normalised). |
| B5 | **Holds.** At `35c6fc2e`, on the code of `184fa221`: 6 of the 7 new tests fail, each on the missing file or option. The seventh, without the flag, already held, as it should (`amendment-3-tests-before-code.txt`). |
| B6 | **Holds.** `sweep_runs.py` for 2026-09-30 to 2026-11-19 read 949 scheduled runs and no log was unreadable. It found 51 sweep runs, one a day, all `success`, all at 1 h, and among them 2026-11-16 and 2026-11-17 with the windows above (`sweep-runs-2026-09-30_11-19.tsv`, `.out.txt`). |
| B7 | **Holds.** `sweep_days.py` on that list finds a scheduled sweep on 51 of 51 days, 2026-10-01 to 2026-11-15 among them, so A5 holds under the new rule, and 2026-11-16 and 2026-11-17 too (`sweep-days-2026-09-30_11-19.out.txt`). |
| B8 | **Holds.** `capture_lifetimes.py --ref d08263a9 --sweep-runs` prints the baseline's output byte for byte, then: 51 listed runs, 1,979 ledger rows inside them, and the sweep-level line **60 of 789**. 44 of the 60 are marked missed by the pipeline too, and the pipeline line is unchanged at 44 of 789 (`baseline-sweep-level-2026-09-30_11-11.out.txt`). |
| B9 | **Holds, with one repeat under the crash rule.** The mutation run gives 21 mutants: 16 killed, 5 survived as predicted (R05 to R07, the untested fetch; C04 and C06, which the synthetic record cannot tell apart, each with its reason), no harness error and none against its prediction (`mutation-amendment-3.tsv`). ruff, `ruff format --check` (156 files), `mypy --strict` (51 source files) and `check_ids.py` are clean. The first full suite gave 1,450 passed and 2 failed, both on `MemoryError: bad allocation` inside matplotlib's renderer, with 4.5 GB of 15.6 GB free; the driver did not name the two tests (`gates-amendment-3.txt`). The suite run again on the same clone gave 1,452 passed, none failed or skipped (`suite-repeat-amendment-3.txt`). 1,452 is `main`'s 1,439 plus this PR's 13 tests. |

**Not done here.** CI on the new head. Baha's re-review. P1's reading after the change. NC-021 at this PR's merge,
under Rule 6. The pending register row's id at merge. The two `MemoryError` failures were not looked into; this
laptop's memory failures are recorded on PR #142.

## Amendment 4, 2026-12-07: P1 counts 0.5 h sweeps only, and a day is covered by a logged window (Baha's review 6211281508)

Appended; nothing above is edited. Written before this PR merged, so no sweep has run at 0.5 h and no figure after the
change exists. This section is the plan; the tests and the code follow it.

**The two findings.** Baha's review 6211281508 of `0c2645c0` (CHANGES_REQUESTED, 2026-12-06) says amendment 3 fixed
the skipped-sweep case and introduced two new faults.

1. **`capture_lifetimes.py`, near line 210: P1 counts 1 h runs and 0.5 h runs together.** `--sweep-runs` takes every
   listed run, whatever its step. Amendment 3 defines P1 as "0 appear in no scheduled **0.5 h** sweep's ledger rows".
   But the code counts a document as returned when any listed run filed it, 1 h runs included. So a document that
   only a 1 h sweep returned is not counted, and misses are undercounted. The list `sweep_runs.py` writes for E's
   dates will hold both steps around `S`. The printed step counts show the mix but change no count.
2. **`sweep_days.py`, line 41: a run is dated by its start.** Amendment 3 (and amendment 2 before it) calls D covered
   when a scheduled run that started on D+1 logged a sweep. A run that starts before midnight can query after it.
   Its logged window then starts after the midnight that opens the day it is taken to cover, and part of that day is
   left uncovered. The same dating can also read a covered day as uncovered.

**Reproduced first** by the tests below, on the code at `0c2645c0`:

- **Finding 1.** The synthetic record and ledger of amendment 3's B3, plus a 1 h listed run whose span holds the poll
  that alone names `20261118T060000000000Z`. `--sweep-runs` then reads the sweep-level line as **0 of 5**. The 1 h run's
  rows hide the miss that the 0.5 h runs alone make.
- **Finding 2.** A synthetic list with two 0.5 h runs. One started at `2026-11-17T23:59:30Z` with window
  `2026-11-16T00:00:00Z .. 2026-11-18T00:00:00Z`. The other started at `2026-11-19T23:59:50Z` with window
  `2026-11-18T00:00:20Z .. 2026-11-20T00:00:20Z`. `sweep_days.py --step 0.5` dates them 2026-11-17 and 2026-11-19.
  Amendment 3's rule then reads 2026-11-18 as covered, though no window holds its first 20 s. It reads 2026-11-17 as
  uncovered, though the first window holds all of it.

**The lead's decisions, 2026-12-07.**

- **A day is covered by a logged window.** Day D of E is covered when some listed scheduled 0.5 h sweep's logged
  window holds all of D: `window_start <= D 00:00:00Z` and `window_end >= D+1 00:00:00Z`. Otherwise D is uncovered, and
  is reported and replaced as amendment 2 says. This is the prediction section's own wording ("a day that no scheduled
  0.5 h sweep window covers entirely"), read from the log, so a run's start time no longer decides anything. Not
  chosen: keeping "started on D+1" and adding a guard on `window_start`, which is a smaller change in wording with the
  same effect on ordinary runs.
- **P1's sweep-level count reads only the step it tests.** This is amendment 3's definition as written; the code
  follows it. `capture_lifetimes.py` gains `--sweep-step`. With it, only listed runs at that step count, and the line
  names the step. Without it, a list holding more than one step is refused, so a mixed list cannot be read silently.
  A list at one step, like the baseline's (all 1 h), prints as before. P1 is read with `--sweep-step 0.5`.

**The code.**

- **`sweep_days.py`.** Its per-day "scheduled sweep" lines and their two summary lines stay as they are, because `S` is
  read from them (the first run whose log reads `every 0.5h`). After them it prints, for each day, the first listed run
  whose window holds the whole day (or `none`), then "days covered entirely by a listed sweep's window: k of n" and
  "days not covered entirely: …". The last line is the one amendment 2's "uncovered" now means. `--step` filters both
  parts.
- **`capture_lifetimes.py`.** `--sweep-step` as above. With it, the runs line reads
  `listed sweep runs: N (<steps>); kept at step 0.5 h: M; ledger rows inside them: R`, and the P1 line reads
  `P1, sweep-level (amendments 3 and 4): in no listed 0.5 h sweep's ledger rows, …`.
- **Unchanged.** `sweep_runs.py`; every committed output; amendment 3's tests, which must pass as they are.

| # | Criterion |
| --- | --- |
| C1 | Finding 1, reproduced as above: on the code at `0c2645c0`, the sweep-level line reads 0 of 5. |
| C2 | Finding 2, reproduced as above: on the code at `0c2645c0`, the two runs are listed under 2026-11-17 and 2026-11-19, and no line states coverage. |
| C3 | After the code, `capture_lifetimes.py --sweep-runs` on that mixed list, without `--sweep-step`, exits non-zero with a message naming both steps and prints no P1 line. With `--sweep-step 0.5` it reads 1 of 5, names `20261118T060000000000Z`, and the runs line reads `listed sweep runs: 3 (0.5 h: 2, 1 h: 1); kept at step 0.5 h: 2; ledger rows inside them: 4`. |
| C4 | After the code, `sweep_days.py --step 0.5` on finding 2's list prints 2026-11-16 and 2026-11-17 as covered by the run started `2026-11-17T23:59:30Z`, 2026-11-18 as `none`, 2026-11-19 as covered by the run started `2026-11-19T23:59:50Z`, then "3 of 4" and "days not covered entirely: 2026-11-18". The first run's window starts exactly at 2026-11-16's midnight and ends exactly at 2026-11-18's, so both bounds are tested with equality. |
| C5 | Amendment 3's tests pass unchanged. |
| C6 | The tests for C3 and C4 are committed before the code and fail on the code at `0c2645c0`, each on the missing option or the missing line. C1 and C2 are read from those failures' output. |
| C7 | Real data. `sweep_days.py` on `sweep-runs-2026-09-30_11-19.tsv` finds every day from 2026-10-01 to 2026-11-15 covered entirely by a logged window, so A5 holds under the new rule too. `capture_lifetimes.py --ref d08263a9 --sweep-runs` on that list (one step, 1 h) prints output identical to `baseline-sweep-level-2026-09-30_11-11.out.txt`, apart from the P1 line's amendment label, which does not change without `--sweep-step`. Both outputs are committed. |
| C8 | Every new line is mutation-checked: a control and predictions are committed before the run. The rule is the strict one: a kill is exit 1 with a `FAILED` line and no `ERROR` line (PR #143, and #93's runner after Baha's review 6212193815). ruff, `ruff format --check`, `mypy --strict` and `check_ids.py` are clean on the head. The two test files pass, and so does `pytest tests/` if the laptop's memory allows; otherwise this is said, and CI is the record. |

**Not changed by this section.** NC-099 to NC-101 and the pending sweep-level row (60 of 789) keep their values: the
baseline list holds one step.

### Results of amendment 4, 2026-12-07 (laptop, provisional)

Run with the exact pins (Python 3.12.10). The commits:

| Commit | What it holds |
| --- | --- |
| `6ded0268` | The plan above. |
| `e1cceb2c` | The tests, with their output on the code of `0c2645c0` (`amendment-4-tests-before-code.txt`). |
| `5da66757` | The code. |
| `9b481965` | The mutation script, before its run. |
| `45b7fb51` | Mutation run 1. |
| `37145400` | The control's fix, before run 2. |
| `d7c411fd` | Mutation run 2, the run of record. |
| `a1a4e55d` | C7's output on the real list. |
| `4b1de454` | The evidence README's amendment 4 section. |

The gates ran on a clean clone of `a1a4e55d`; the commits after it change only `docs/`.

| # | Result |
| --- | --- |
| C1 | **Holds.** On the code of `0c2645c0`, the mixed list (two 0.5 h runs and a 1 h run whose span holds the poll that alone names `20261118T060000000000Z`) gives `P1, sweep-level (amendment 3): … 0 of 5`. The 1 h run's rows hide the miss (`amendment-4-tests-before-code.txt`). |
| C2 | **Holds.** On the code of `0c2645c0`, `sweep_days.py --step 0.5` lists the run started `2026-11-17T23:59:30Z` under 2026-11-17 and the one started `2026-11-19T23:59:50Z` under 2026-11-19, and prints no coverage line. Amendment 3's rule therefore reads 2026-11-18 as covered and 2026-11-17 as not. |
| C3 | **Holds.** Without `--sweep-step`, the mixed list is refused: exit 2, "the listed sweep runs hold more than one step (0.5 h, 1 h); pass --sweep-step to read one of them", and no P1 line. With `--sweep-step 0.5`: `listed sweep runs: 3 (0.5 h: 2, 1 h: 1); kept at step 0.5 h: 2; ledger rows inside them: 4`, the line `P1, sweep-level (amendments 3 and 4): in no listed 0.5 h sweep's ledger rows, … 1 of 5`, and `20261118T060000000000Z` named. `--sweep-step` without `--sweep-runs` is refused. |
| C4 | **Holds.** On finding 2's list with `--step 0.5`: 2026-11-16 and 2026-11-17 covered by the run started `2026-11-17T23:59:30Z`, both bounds met with equality; 2026-11-18 `none`; 2026-11-19 covered by the run started `2026-11-19T23:59:50Z`; "3 of 4"; "days not covered entirely: 2026-11-18". A 1 h window does not count under `--step 0.5`. |
| C5 | **Holds.** Amendment 3's tests pass unchanged: 19 passed in the two test files, 13 of them amendment 2's and 3's. |
| C6 | **Holds.** At `e1cceb2c`, on the code of `0c2645c0`, 5 of the 6 new tests fail, each on the missing option or line. The sixth, which pins the start-date lines that stay, already held, as it should. |
| C7 | **Holds.** `sweep_days.py` on `sweep-runs-2026-09-30_11-19.tsv` covers every day from 2026-10-01 to 2026-11-15 whole by a logged window, 46 of 46. From 2026-09-30, 50 of 51 days are covered, and only 2026-11-19 is not: the list ends that day, so no later window could hold it. The start-date lines are identical to `sweep-days-2026-09-30_11-19.out.txt` (`sweep-days-amendment-4-2026-09-30_11-19.out.txt`). `capture_lifetimes.py --ref d08263a9 --sweep-runs` on that one-step list reprints `baseline-sweep-level-2026-09-30_11-11.out.txt` exactly (line endings normalised), 60 of 789. The exception the criterion allowed for, the P1 line's label, was not needed: without `--sweep-step` the label does not change. |
| C8 | **Holds, on run 2.** 14 mutants and the control, every outcome as predicted (`mutation-amendment-4.run2.tsv`). The control `C00` is a harness error (pytest exit 4). The 14 mutants are killed, each with at least one `FAILED` line and no `ERROR` line. At `a1a4e55d`, in a clean clone: `ruff check` clean, `ruff format --check` 157 files formatted, `mypy --strict` no issues in 51 source files, `check_ids.py` clean. `pytest tests/` 1,458 passed, none failed or skipped, 160 s, with 3.9 GB of 15.6 GB free at the start; 1,458 is `main`'s 1,439 plus amendment 3's 13 tests and amendment 4's 6 (`gates-amendment-4.txt`). |

**Beyond the plan.**

- **Run 1's control.** In run 1 (`45b7fb51`) the 14 mutants were killed as predicted. The control, though, put its
  missing node id beside the two whole test files, and pytest exited 0 without reporting it. So the control was
  counted against its prediction. `37145400` runs the control's node id alone and changes nothing else. Run 2 is the
  run of record, and run 1 stays committed as it ran. #93's runner (PR #158), whose selection is node ids, did not
  meet this.
- **The evidence README** gains an amendment 4 section: the new files, and the three commands that read P1 after the
  change (`--step 0.5` for E's uncovered days, `--sweep-step 0.5` for P1). The plan named no README change.
- **Amendment 3's runner.** `mutate_amendment_3.py` counts any exit 1 as a kill, setup errors included. Its 21
  outcomes were not re-run under the strict rule. Amendment 4's runner uses the strict rule.

**Not done here.** CI on the new head. Baha's re-review. P1's reading after the change. NC-021 at this PR's merge
(Rule 6): amendment 4 adds six tests.

## Baha's two fixes of 2026-12-23 (`4183044f`), checked (plan)

@BahaJarad's review of 2026-12-23 says the earlier findings are solved and names two more, which he fixed on this branch
in `4183044f`, tests and code in one commit. He asked for the changes to be looked at. Nothing in them is edited here.

1. `capture_lifetimes.py` divided by zero when the selected days hold no document. It now stops with "no documents
   selected for … after exclusions", and with "capture record contains no days" on an empty record.
2. `sweep_runs.py` wrote its list even when a run's log could not be read, and exited 1 after. A partial list could
   overwrite a good one. It now prints the unread runs, leaves the output file alone and exits 1.

**What is checked.**

| # | Criterion |
| --- | --- |
| V1 | His four new test cases fail on the scripts at `1e6d3cac` and pass at `4183044f`, where both test files pass whole. |
| V2 | `mutate_review_2026_12_23.py`, committed with its predictions before its run, takes each new line back out. It uses amendment 4's runner and strict rule; only the mutants and the selected tests are its own. |
| V3 | ruff, `ruff format --check` and `check_ids.py` are clean. |

**`R07` no longer applies.** Amendment 3's mutant `R07` replaces `return 1 if unread else 0`, which fix 2 removed. *Corrected
2026-12-23:* this paragraph first said the script ran up to `1e6d3cac`. It did not. It stops on a text that does not
occur exactly once, and since amendment 4's code (`5da66757`) `C07` has occurred twice, so its last full run is on the
code before `5da66757`. Fix 2 only adds an earlier stop. It is dated evidence and is not edited. `V04` takes `R07`'s place, and
where `R07` was predicted to survive ("the fetch is not under test"), `V04` is predicted killed: his tests cover it.

### Results (2026-12-23, laptop, provisional)

| # | Result |
| --- | --- |
| V1 | **Holds.** With the two scripts put back to `1e6d3cac`, his 4 new test cases fail (4 failed, 19 deselected). At `4183044f` the two test files pass whole, 23 passed. |
| V2 | **Holds.** Script committed before the run; baseline passed, the control a harness error (pytest exit 4), 3 mutants killed and 2 survived, 0 against the prediction (`mutation-review-2026-12-23.tsv`). |
| V3 | **Holds.** `ruff check`, `ruff format --check` and `check_ids.py` clean. |

**Both fixes stand as he wrote them.** Two notes, neither blocking:

- `V02` survives because no test holds an empty record. The line is one `raise`; a test for it is his to add or leave.
- Fix 2 also protects the committed list. GitHub expires a run's log after 90 days, so the README's command for
  `sweep-runs-2026-09-30_11-19.tsv` stops being repeatable once the first of those logs expires, about 2026-12-29. The old
  code would then have overwritten that file with a shorter list; the new code leaves it alone.

**Not done here.** The full suite on the new head on the laptop; CI ran it at `4183044f`, 6 of 6 green. NC-021 at this
PR's merge (Rule 6): his change adds four test cases.
