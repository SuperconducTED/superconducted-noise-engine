# 2026-12-01: #125 pre-registration, amendments 39 to 41

**Plan, written before the pre-registration is edited.** Results are appended below once the edit is made.

## Problem / Motivation

The pre-registration of the hardware test (`docs/roadmap/2026-10-24-issue-125-preregistration.md`, a draft until the
freezing commit) is silent on three cases the submission script (PR #142) now handles:

1. **A job day 15 cannot score.** Amendment 27 opens the sealed scores on day 15, but nothing says what happens to a
   job still running that morning, or one whose `t_execute` has no later file in the archive yet. The archive had a
   112.4-hour gap in file time from 2026-11-13 to 2026-11-18. The lead asked on #125 (comment 7047051597, 2026-11-20)
   and decided option A, "day 15 is final" (comment 7102582590, 2026-11-23). The decision stays open to @bengisucvd's
   objection on power until the freezing commit.
2. **Which archive the control is read from.** The control `reading_at_execution` is defined as "the latest reading at
   `t_execute`", but the code reads it from the archive as fetched on the scoring morning, which may not yet hold the
   newest file for that instant. The evidence's add-commit timestamps cluster between 08:00 and 14:00 UTC, after
   scoring at about 04:00; those timestamps do not establish when commits were pushed or fetchable. Asked in comment
   7047937649 (2026-11-20); decided option 1, "define it as built", on 2026-11-23.
3. **A submit that dies before its job id is written (F6).** Seen in a rehearsal on 2026-11-24 and twice more on
   2026-11-30: `submission.json` exists, `job_id.txt` does not, and a job may exist on the device. PR #142 reports
   such a day as `submit unconfirmed` and names it in day 15's closure, but the pre-registration does not say whether
   it is scored. The lead decided on 2026-12-01: a failed day, never scored.

The 2026-11-23 decision says the first two paragraphs go into the pre-registration under the next numbers, in their own
PR, before the freeze. This is that PR, with the third added.

## What changes (planned)

| File | Change |
| --- | --- |
| `docs/roadmap/2026-10-24-issue-125-preregistration.md` | Three rows appended to section 2's table; a new section 3.15 with amendments 39, 40 and 41; a new section 6.5, "As of 2026-12-01". Nothing above is edited. |
| `docs/evidence/hardware-reading-vs-level/archive-timing-2026-11-20/` | The scripts and outputs behind comments 7047051597 and 7047937649, from branch `mert/issue-125-archive-timing` (commits `d21ef841`, `21c80f21`, cherry-picked unchanged). |
| `docs/implementations/2026-11-20-archive-timing-evidence.md` | That evidence's record, from the same commits. |
| `docs/status/2026-11-20-status.md` | The status snapshot of 2026-11-20, from the same branch (`21e2d805`). It comes along because `d21ef841` appends to it; it was never merged. |
| this file | The plan and the results. |

No file under `src/`, `scripts/` or `tests/` changes. No ADR or NC identifier is added.

## Implementation approach

The pre-registration's own form is followed: amendments are numbered on from 38, appended as a dated section 3.x, each
with a row in section 2's table, and the freeze's state is appended as section 6.x. Each amendment says what it
decides, who decided and where, and how PR #142's code states it, so the frozen text and the code can be read side by
side.

- **39** is the text proposed in comment 7047051597 with one sentence replaced. The proposal said the report lists such
  a day as `submitted, not scored`. Since 2026-11-23 the code does more, after Burak's review: day 15 writes
  `closed.json` naming each unscored day and `T1` check, the report carries the same lists in `closed_unscored`, and
  both scorers refuse once the run is closed. The amendment describes the code as built. The decision is unchanged,
  and the amendment says it stays open to Bengisu's objection until the freeze.
- **40** is the text proposed in comment 7047937649, word for word, followed by three added sentences. They cover the
  day left out when IBM's historical read failed (from the same comment's option 1), the evidence folder, and one limit
  read from the code at `cfe6353f`: `run_score` does not write which archive commit it read. The initial draft said
  the data branch's history could reconstruct what a scoring morning held; the later review correction below records
  why the commit-time proxy cannot establish that.
- **41** is new text for the lead's decision of 2026-12-01.

## Mathematical / Statistical details

No new statistic. Amendment 39 quotes the cost computed in comment 7047051597, under amendments 25 and 28: with jobs 11
to 14 lost, S1 keeps 10 completed days (the floor) and decides on three batches at `t_{0.95,2} = 2.92` instead of
`t_{0.95,3} = 2.35`, and Arm B keeps 9 of 13 jobs, below its floor of 10. Amendment 40 quotes the commit-time proxy
replay in the evidence folder (section C of its README): over 60 days, the number of proxy-selected files different
from the pinned tip, and the number of those pairs with any of the five quantities differing, at four queue delays.
These laptop figures are provisional and do not establish which files historical scoring fetches saw; there is no
register row.

## Design decisions

- **39, option A over B and C.** B (the unseal waits until day N) keeps the data but moves day 15, adds a free
  parameter N and needs new code. C (score late jobs by hand after the unseal) puts a choice after the scores are open.
  A follows amendments 18 and 19: the calendar decides.
- **40, option 1 over option 2.** Option 2 (a fresher source for the control) changes `score` and moves #142's head.
  Option 1 needs no code: the commit-time proxy found differing values in 0 to 3 candidate days at queue delays up to
  6 hours. Those proxy counts do not establish how many historical scoring fetches would have read different values;
  the actual archive commit will be recorded for future scores by amendment 42.
- **41, a failed day over recovering the id.** Writing a recovered id into the folder by hand would keep the day, and
  the scores are still sealed then. But it adds a manual step to a protocol that has none, and it needs code and tests
  showing that scoring accepts a hand-written id, which moves #142's head again. A failed day is the same rule as 39,
  and the code already behaves that way.
- **The status snapshot comes along.** Leaving it out would mean editing a cherry-picked commit. It is a dated record
  of 2026-11-20 and changes nothing else.

## Verification (criteria, fixed before the edit)

1. The pre-registration's diff against `main` only adds lines: `git diff origin/main -- <file>` shows no removed line.
2. The amendments are numbered 39, 40 and 41, and no number from 1 to 41 appears twice as an amendment.
3. Amendment 40's first paragraph equals comment 7047937649's proposed text word for word. Amendment 39's equals
   comment 7047051597's except the replaced sentence, which is named in the amendment.
4. Section 2 gains three rows, one per amendment; section 6.5 is appended; sections 3.1 to 3.14 and 6 to 6.4 are
   unchanged.
5. `python scripts/check_ids.py`, `ruff check .` and `ruff format --check .` pass. `git diff origin/main --stat`
   lists no file under `src/`, `scripts/` or `tests/`.
6. Every commit cited resolves in this repository, and every comment cited resolves on GitHub.

## Results, 2026-12-01

Checked on the branch after the pre-registration commit. The comparisons in criteria 2 and 3 were made by a throwaway
script on the laptop, with the comments' text fetched from GitHub; the other criteria are the commands shown.

| # | Result |
| --- | --- |
| 1 | **Holds.** `git diff origin/main -- docs/roadmap/2026-10-24-issue-125-preregistration.md` has no removed line. |
| 2 | **Holds.** Amendment items in sections 3.7 to 3.15 number 1 to 41, each once. |
| 3 | **Holds.** With whitespace and the blockquote marks normalised, amendment 40's first paragraph equals comment 7047937649's proposed text. Amendment 39's equals comment 7047051597's with the one sentence removed, and amendment 39 quotes that sentence. |
| 4 | **Holds.** Section 2 gains three rows (39, 40, 41); sections 3.15 and 6.5 are appended; nothing above them changes (criterion 1). |
| 5 | **Holds.** `check_ids.py`: no duplicate or colliding identifier. `ruff check .` and `ruff format --check .` are clean. No file under `src/`, `scripts/` or `tests/` differs from `main`. |
| 6 | **Holds.** Commits `1ec698f8`, `883c061b`, `609fc67b`, `cfe6353f` and `0971c143`, and `calibration-data` `5d958ab2`, resolve in this repository. The first four are on PR #142's branch, not yet on `main`. Comments 7047051597, 7047937649 and 7102582590 resolve on issue #125, and PR #149 is merged. |

**The code claims, read at `cfe6353f` and not run.** The six criteria check the text's form, not whether PR #142
does what the amendments say. So after the first edit, three claims were checked against the code, and two changed the
text (a second commit, with the criteria re-run and holding):

- **40's count after day 15 has no code.** `run_score` writes `properties-at-execution.json`, and only tests read it.
  Amendment 40 now says the count is owed before day 15's report, and section 6.5 lists it.
- **41 holds only if the morning is not run again.** `build` refuses a day only when `job_id.txt` or `missed.json`
  exists, and the `T1` check only when `t1-job_id.txt` exists. A morning run again inside the submission window would
  submit a second job, which would get an id and be scored. Amendment 41 now states the no-re-run rule as the
  operator's and says the code does not stop it. The plan's design note ("the code already behaves that way") holds
  only with that rule.
- **The `T1` check's tag** is `issue-125-t1-NN`, not `issue-125-job-NN`. Amendment 41 and its section 2 row now name it.

Not done here: the test suite was not run, since no code, test or package file changes, so CI on the PR is its record.
Bengisu's answer on amendment 39's power question is still owed. The evidence paths that amendment 41 cites
(`day-15-2026-11-25/`) exist only on PR #142's branch until it merges.

## 2026-12-05: Burak's review of `e475394e`, the plan before the edit

**Plan, written before the pre-registration is edited again.** Results are appended below once the edit is made.

### Problem / Motivation

@BurakOztekin requested changes on `e475394e` (review 6157230073, 2026-12-02) on two points, and one more is owed
because PR #142 changed after the amendments were written:

1. **Amendment 40's original "can be reconstructed" claim was wrong.** The original text said what a scoring morning
   held could be rebuilt from the data branch's history by each file's arrival time, as `archive_timing.py` does. That
   script takes a commit's committer timestamp (`git log --format=@%cI`) as its files' availability time. A commit's
   time is when the poller made it, not when a fetch could see it, so the archive a score read cannot be recovered
   from history. `run_score` resolves the `calibration-data` commit it reads (`main`, `resolve_archive_ref`) and
   records none of it. Burak asks that each score record its archive commit, or the compared control values, before
   the freeze, and that the claim be corrected.
2. **No rule for a missing IBM read.** `run_score` writes `properties-at-execution.json` only when
   `device.properties_at` returns a document or raises. When it returns `None`, as IBM's `backend.properties(datetime=)`
   can, no file is written. Amendment 40 covers only the file holding an error. Burak asks for an inclusion rule and a
   denominator covering an absent file, an error and missing values.
3. **Amendment 41's last code bullet is stale.** It says the code "does not stop a second run". Burak's fix `d11a7cb5`,
   merged with PR #142 as `413786ef` on 2026-12-05, makes `build` refuse a day with `submission.json` and no
   `job_id.txt`, and the `T1` check refuse one with `t1-sealed.json` and no `t1-job_id.txt`
   (`submit_unconfirmed`, `check_submit_unconfirmed`).

**The lead's decisions, 2026-12-05** (asked in Mert's session, options as below):

- **What a score records:** the `calibration-data` commit it read, and the control file's archive path and time, in
  `operations.json`. Chosen over the commit alone and over the commit plus the control's values in the sealed folder.
- **The comparison's rule:** strict, whole days. The scorer always writes the file (the read, the error, or a
  "none returned" marker). A scored day is compared only when the file holds all five quantities for every qubit with
  Arm A rows that day. The denominator is the compared days; scored days not compared are listed by reason. Chosen over
  comparing whatever values exist.

### What changes (planned)

| File | Change |
| --- | --- |
| `docs/roadmap/2026-10-24-issue-125-preregistration.md` | Inside section 3.15, not yet on `main`: the opening sentence names PR #142's merge commit; amendment 40's "One limit" paragraph is corrected; amendment 41's last code bullet and its "Why" sentence are corrected. Appended: amendment 42 in a new section 3.16, its row in section 2's table, and section 6.6, "As of 2026-12-05". |
| this file | This plan and its results. |

No file under `src/`, `scripts/` or `tests/` changes in this PR. The code amendment 42 describes is a separate PR from
`main`, before the freezing commit, with its own record. It changes `scripts/hardware_submit.py` and its tests only.
The control file is the last of `collect`'s files at or before `t_execute`, which `run_score` already holds. So
`scripts/hardware_test_predictors.py` does not change, and amendment 38's pin (PR #142's merge commit, `413786ef`)
stands.

### Implementation approach

- **Corrections in place, new rules as a new amendment.** Section 3.15 is not on `main`, so its text can still be
  corrected, as the 2026-11-08 review fixes were (`48ac4174`). The three corrections are statements of fact about the
  code and the evidence. The two decisions are new rules, so they get a number (42), a section-2 row and the lead's
  date, as amendment 37 did for the decisions taken in Bengisu's re-review. Amendment 40's first paragraph is the
  lead's decided text, and it stays word for word (criterion 3 of the plan above).
- **Amendment 40's correction** says what was wrong and why, and points at amendment 42. The evidence's replay treats
  committer time as availability time. Since the history contains no push or fetch timestamps, the proxy counts can
  differ in either direction from the files actually seen at scoring. The counts are not re-run or used as historical
  scoring observations.
- **Amendment 42** states the record (`archive_sha` and `control_file` in `operations.json`), the always-written
  file, and the description's rule and denominator. It names the code as the follow-up PR and leaves the commit to the
  freezing commit, as amendments 38 to 41 do.
- **Section 6.6** lists what the freeze waits on as of today, appended without editing 6.5.

### Mathematical / Statistical details

No statistic changes. Amendment 42's description is a count. Let `S` be the scored days, those with
`operations.json`. A day `d` in `S` is *compared* when its `properties-at-execution.json` holds a finite value for each
of the five quantities (`T1`, `T2`, `readout_error`, `prob_meas0_prep1`, `prob_meas1_prep0`) for every qubit with Arm
A rows on `d`. Call the compared days `C ⊆ S`. The reported figure is `k / |C|`, with `k` the number of days in `C`
on which any of those values differs from the control's. Both documents are read by the same parser, and the
comparison is exact. Beside it, `|S \ C|` is split by reason: none returned, error, missing values, absent. It is a
description and enters no decision (amendment 40).

### Design decisions

- **The commit plus the control file, over the commit alone.** The commit alone makes the control recomputable. The
  file's path and time cost two fields and let a reader check the recomputation without running it. **Over the
  values in the sealed folder:** they are recomputable from the commit, and a new sealed file adds to amendment 27's
  list for no new information.
- **In `operations.json`.** It is the one file the jobs folder gets daily under amendment 27. So the commit is
  published on the scoring morning, and the data branch's own history dates it. It carries no score.
- **Strict days over partial values.** "The number of days on which its values differ" needs a fixed set of values per
  day. With partial values, a day would differ or not depending on which qubits IBM happened to return. Strict days
  give one denominator and list everything left out by reason.
- **Always writing the file.** With it, an absent file can only mean the scorer never reached that step. That is
  already a failed or unscored day, and day 15's closure names it. So the three reasons Burak lists become two that
  the file states and one that cannot occur on a scored day. "Absent" stays in the list so that one occurring is seen,
  not hidden.
- **Not done here:** the count script itself. Amendment 40 already makes it owed before day 15's report, not before
  the freeze (section 6.5). Burak agrees in the same review.

### Verification (criteria, fixed before the edit)

1. The pre-registration's diff against `main` only adds lines.
2. Amendments number 1 to 42, each once.
3. Amendment 40's first paragraph and amendment 39 are unchanged from `e475394e`.
4. Against `e475394e`, the pre-registration changes only in four places. Inside section 3.15: its opening sentence,
   amendment 40's "One limit" paragraph, and amendment 41's last code bullet and "Why" paragraph. Appended: section
   3.16, the row for 42 in section 2's table, and section 6.6. Section 6.5 and everything before section 3.15 are
   unchanged.
5. `python scripts/check_ids.py`, `ruff check .` and `ruff format --check .` pass. `git diff origin/main --stat`
   lists no file under `src/`, `scripts/` or `tests/`.
6. Every commit and review cited resolves.
7. Amendment 41's corrected bullet holds at `413786ef`. `run_build` and the `T1` check's `run_submit` refuse an
   unconfirmed submit. The two tests that pin this pass: `test_a_submit_that_dies_leaves_a_day_the_report_calls_unconfirmed`
   and `test_a_check_whose_submit_dies_is_named_by_the_closure`.

### Results, 2026-12-05

Checked on the branch after the edit (`883a19a3`, its line reflowed in the next commit), with `main` at `413786ef`
merged in first (`db819e67`, no conflict). The comparisons in criteria 2 and 3 were made by throwaway commands on the
laptop. The other criteria are the commands shown.

| # | Result |
| --- | --- |
| 1 | **Holds.** `git diff origin/main -- docs/roadmap/2026-10-24-issue-125-preregistration.md` has no removed line. |
| 2 | **Holds.** Amendment items from section 3.7 to section 4 number 1 to 42, each once. |
| 3 | **Holds.** Amendment 39 and both paragraphs of amendment 40's decision are byte-identical to `e475394e`'s. |
| 4 | **Holds.** `git diff -U0 e475394e` has six hunks: the section-2 row for 42, section 3.15's opening sentence, amendment 40's "One limit" paragraph, amendment 41's last code bullet with its "Why" paragraph, section 3.16 and section 6.6. |
| 5 | **Holds.** `check_ids.py`: no duplicate or colliding identifier. `ruff check .` is clean; `ruff format --check .`: 179 files already formatted. No file under `src/`, `scripts/` or `tests/` differs from `main`. |
| 6 | **Holds.** `413786ef`, `d11a7cb5`, `993fb8dc`, `53000227`, `cfe6353f`, `e475394e` and `48ac4174` resolve in this repository. Review 6157230073 resolves on PR #165 (@BurakOztekin, CHANGES_REQUESTED, on `e475394e`). |
| 7 | **Holds.** At `413786ef`'s code, `test_a_submit_that_dies_leaves_a_day_the_report_calls_unconfirmed` passes in the project environment, and `test_a_check_whose_submit_dies_is_named_by_the_closure` passes in the `T1` environment. One test each, laptop. |

**Also corrected while writing section 6.6.** On 2026-12-05 the lead was first told, in session, that
`data/hardware-125` was missing on the strength of a folder check. The amendment names it a data branch, and the token
lives in the run clone's `.env`, not in `~/.qiskit`. The three were checked again as section 6.6 states. There is no
`data/` branch on GitHub or the laptop, no `.env` in the laptop's clones (checked for existence only), and no project
task in Task Scheduler. The conclusion is the same, and the check is now the right one.

**Corrected on 2026-12-06, after amendment 42's code was written** (branch `mert/issue-125-amendment-42-score-record`,
plan `163b61ed`, code `d0aa58db`). Two sentences of section 3.16 changed in place. The PR changes the rehearsal
checker too, because `check_rehearsal.py` pins the keys of `operations.json`, so "changing `scripts/hardware_submit.py`
and its tests only" now names it. The marker is now spelled as the code writes it, `{"none_returned": true}`, beside
`{"error": ...}`, because the count after day 15 reads those shapes. The 2026-12-05 reply on PR #165 (comment
7445296595) repeats the first sentence; the next reply corrects it. Criteria 1 to 6 above still hold; they were
re-checked after this edit.

Not done here: the test suite was not run, since no code, test or package file changes, so CI on the PR is its record.
Amendment 42's code was not started on 2026-12-05. Bengisu's review is still owed, including amendment 39's power question.

## 2026-12-11: PR #172 merged; the dated correction marker kept, the plan before the edit

### Problem / Motivation

@BurakOztekin's PR #172 (`23f329d9`, 2026-12-09) was merged into this branch on the lead's word on 2026-12-11
(`436ff93a`). It rewrote amendment 40's "One limit" paragraph: the replay's figures are now called a commit-time
proxy, and the limit says the real counts could differ in either direction, where the 2026-12-05 text said the replay
might count too few days. Both changes are right, and the lead's approval (review 6294710001) agreed. But it also took
out the paragraph's dated marker ("*Corrected 2026-12-05, after ... review 6157230073:*") and the sentence saying what
the first text had claimed. The pre-registration is a dated roadmap document, which only grows; a reader of the frozen
text could no longer see that this paragraph was corrected twice, or what it first said. The approval asked for a
dated note to be kept; the lead offered to add it after the merge.

### What changes (planned)

| File | Change |
| --- | --- |
| `docs/roadmap/2026-10-24-issue-125-preregistration.md` | One dated note appended to amendment 40's "Limit" paragraph, after its last sentence. |
| `docs/implementations/2026-12-01-issue-125-preregistration-39-to-41.md` | This section, then its results. |

### Implementation approach

The note goes at the end of the paragraph, in the paragraph's own indentation, so the diff only adds lines. It names
both dates, the review (6157230073) and PR #172, says what the first text claimed (that a scoring morning's archive
could be rebuilt from the data branch's history by arrival time) and why it cannot be, what the 2026-12-05 text said
instead (too few days), and what #172 put in its place. It says the figures did not change, which holds: #172 changed
labels and wording only, and its three outputs re-run byte-identical (the lead's check of 2026-12-11).

### Mathematical / Statistical details

None. No figure, rule or count changes.

### Design decisions

- **A note over putting the old text back.** #172's wording is the more accurate one, and the lead approved it.
  Restoring the 2026-12-05 sentences would bring back the "too few days" claim that #172 corrected.
- **In the pre-registration, not only here.** The frozen document is what the paper cites; a correction recorded only
  in an implementation doc would not be seen by its readers.
- **No @-mention in the note.** A name in a committed file notifies no one; the review id is enough to find it.

### Verification (criteria, fixed before the edit)

1. `git diff 436ff93a -- docs/roadmap/2026-10-24-issue-125-preregistration.md` removes no line, and adds lines only
   at the end of amendment 40's "Limit" paragraph.
2. `git diff origin/main -- docs/roadmap/2026-10-24-issue-125-preregistration.md` still removes no line (criterion 1
   of 2026-12-05).
3. The note names 2026-12-05, 2026-12-09, review 6157230073 and PR #172, and says what each text claimed.
4. The figures 4, 5, 9 and 25, and 1, 0, 3 and 5, appear in the paragraph as at `436ff93a`.
5. `python scripts/check_ids.py`, `ruff check .` and `ruff format --check .` pass; no file under `src/`, `scripts/`
   or `tests/` changes.
6. CI passes on the pushed head.

### Results, 2026-12-11

The note is five lines appended to amendment 40's "Limit" paragraph, after "record the commit it read.", in the
paragraph's indentation. Checked on the branch after the edit, with the commands shown, on the laptop.

| # | Result |
| --- | --- |
| 1 | **Holds.** `git diff --numstat 436ff93a` on the pre-registration: 5 added, 0 removed, in one hunk after line 788. |
| 2 | **Holds.** `git diff origin/main` on the pre-registration (`main` at `e418900c`) has no removed line. |
| 3 | **Holds.** The note names 2026-12-05, 2026-12-09, review 6157230073 and PR #172; it says what the first text claimed, what the 2026-12-05 text said, and what #172 put in its place. |
| 4 | **Holds.** "4, 5, 9 and 25 days" and "1, 0, 3 and 5 days" each appear once in the paragraph, as at `436ff93a`. |
| 5 | **Holds.** `check_ids.py`: no duplicate or colliding identifier. `ruff check .` is clean; `ruff format --check .`: 180 files already formatted. The two files changed are this record and the pre-registration. |
| 6 | Read on the PR after the push; CI on the pushed head is its record. |

Not done here: the test suite was not run, since no code, test or package file changes. Bengisu's review and
@BurakOztekin's re-review of PR #165 are still owed.

## Amendment 43, a day without the execution-time reading (2026-12-23, plan)

### Problem / Motivation

@BurakOztekin's review 6362174718 of `da4bbdc7` (2026-12-15): amendment 42 ties a day's place in amendment 40's
comparison to IBM's read being complete, and says nothing about a control file that is absent or holds missing values.
His review 6362217965 of PR #169 asks the same: recording `control_file: null` does not say whether the day counts, what
the denominator is, or what is reported when no day can be compared.

Following the same null through the decision rule showed a second effect. Amendment 36 counts a day as completed when it
has one scored discriminating row, whichever predictors were usable. A1 and A2 drop a row without both predictions. So
A2 can be decided on far fewer days than amendment 28's floor, with `completed_days` still at 14.

**The lead's decision, 2026-12-23, in session ("Adopt both parts"):** the comparison needs both reads complete (part 1),
and A1 and A2 each need amendment 28's 10 days (part 2).

### What changes (planned)

| File | Change |
| --- | --- |
| `docs/roadmap/2026-10-24-issue-125-preregistration.md` | By additions only: section 3.17 with amendment 43, its row at section 2's foot, section 6.7's state. |
| `docs/evidence/hardware-reading-vs-level/missing-control-2026-12-23/` | `missing_values.py`, committed before its run of record, and its output. |
| this file | This section, then its results. |

The code for part 2 is on PR #169, which already changes `run_report`'s file. Part 1's count script stays owed before
day 15's report (section 6.5), as amendment 42 left it.

### Mathematical / Statistical details

Part 2 introduces no new number. For a condition with other predictor `o`, let `n_o` be the number of run days holding at
least one discriminating row with finite `|p_hat - p_level|` and `|p_hat - p_o|`. The condition is inconclusive when
`n_o < 10`. Amendment 28 took 10 of 14 from the measured range: up to four wholly missed days, where a predictor with no
information passes 0.045 to 0.081 (N2 at `1a220220`). For A2, a day with no usable control is a wholly missed day, so `n_o >=
10` keeps A2 inside that range. Below it the test's size is not measured.

### Design decisions

- **A floor per condition, over changing amendment 36's "completed day".** A day whose control is missing still gives A1,
  A4 and `c` their rows. Redefining "completed" would throw those away in the count.
- **Inconclusive, over dropping A2 and reading A1 alone.** S1 needs both conditions; amendment 29's first row already says
  what an unread run reports.
- **The same floor for A1.** `reading` missing at `t_s` has the same effect, and one rule for both is simpler to audit.
- **It changes the decision rule**, unlike amendment 42, and narrows what amendments 36 and 37 accept. The text says so,
  and Bengisu's requested review of this PR covers it.

### Verification (criteria, fixed before the edits)

1. `git diff da4bbdc7` on the pre-registration removes no line.
2. Amendment 43 answers each of Burak's points: inclusion, reason, denominator, and no comparable day.
3. It names the execution-time control apart from proposal D's four control qubits.
4. `missing_values.py` is committed before its run of record. Predicted from a trial run at `50b69d3c`: 3,962 files, 214
   days, missing values on qubit 72 only (`T2` 3,962, `T1` 36). Not yet known: whether each of those files marks qubit 72
   not operational.
5. `check_ids.py`, `ruff check .` and `ruff format --check .` pass; no file under `src/`, `scripts/` or `tests/` changes.
6. Nothing is pushed until the lead says so.

### Results, 2026-12-23 (laptop, provisional)

| # | Result |
| --- | --- |
| 1 | **Holds.** `git diff --numstat da4bbdc7` on the pre-registration shows 0 removed lines. |
| 2 | **Holds.** Inclusion, reasons, denominator and "no comparable day" are in part 1. |
| 3 | **Holds.** Section 3.17's first paragraph separates the two uses of "control". |
| 4 | **Holds.** The run gives the predicted figures. The open question is answered: every file with a missing value marks qubit 72 not operational, so no missing value falls on an operational qubit (`missing_values.out.txt`). After the run ruff removed one blank line from the script; nothing else in it changed. |
| 5 | **Holds.** `check_ids.py`, `ruff check .` and `ruff format --check .` clean. Only `docs/` changes. |
| 6 | Holds at this commit. |

**Still open.** Bengisu's review, now with part 2 in it; Burak's re-review; part 2's code on PR #169; part 1's count
script before day 15's report.

## 2026-12-23: the lead decides amendments 39 and 43 part 2 in Bengisu's place

**Why.** The first job is aimed at 2026-12-29, and both items waited on a review that has not come. The form is the one
PR #168 used on 2026-12-11.

**What changed.** `docs/roadmap/2026-10-24-issue-125-preregistration.md`: section 3.18, a row at section 2's foot, and
section 6.8. No other line changes, and no rule changes, so PR #169's code is not affected.

**Decision.** The lead's, in session ("I'll decide: accept"). Not chosen: waiting for her review, with the freeze moving
by as many days.

**Checked.** No review or comment by @bengisucvd on PR #165, and none on #125 since 2026-11-30, raises an objection. The
diff against `4735f922` removes no line. `check_ids.py`, `ruff check .` and `ruff format --check .` are clean. Not pushed
until the lead says so.

**Still open.** Burak's re-review and his desktop run; the power S1 loses when its last batch empties, unmeasured.

## Related docs

- Issue #125; comments 7047051597, 7047937649 and 7102582590
- PR #165, @BurakOztekin's review 6157230073 of `e475394e` (2026-12-02)
- PR #142 and `docs/implementations/2026-11-05-hardware-test-submission.md` (F6 and its 2026-12-01 results)
- `docs/roadmap/2026-10-23-hardware-reading-vs-level-test.md` (the design)
- `docs/evidence/hardware-reading-vs-level/archive-timing-2026-11-20/README.md`
