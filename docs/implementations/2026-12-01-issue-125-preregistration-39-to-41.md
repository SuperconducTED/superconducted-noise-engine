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
   newest file for that instant (most late files arrive in a bulk commit between 08:00 and 14:00 UTC, after scoring at
   about 04:00). Asked in comment 7047937649 (2026-11-20); decided option 1, "define it as built", on 2026-11-23.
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
  read from the code at `cfe6353f`: `run_score` does not write which archive commit it read. What a scoring morning
  held can be reconstructed from the data branch's history by arrival time, as `archive_timing.py` does.
- **41** is new text for the lead's decision of 2026-12-01.

## Mathematical / Statistical details

No new statistic. Amendment 39 quotes the cost computed in comment 7047051597, under amendments 25 and 28: with jobs 11
to 14 lost, S1 keeps 10 completed days (the floor) and decides on three batches at `t_{0.95,2} = 2.92` instead of
`t_{0.95,3} = 2.35`, and Arm B keeps 9 of 13 jobs, below its floor of 10. Amendment 40 quotes the replay of the
evidence folder (section C of its README): over 60 days, the number of days on which the control file held at scoring
differs from the one at the pinned commit, and on which any of the five quantities differs, at four queue delays.
These are laptop figures, provisional, with no register row, as their sources say.

## Design decisions

- **39, option A over B and C.** B (the unseal waits until day N) keeps the data but moves day 15, adds a free
  parameter N and needs new code. C (score late jobs by hand after the unseal) puts a choice after the scores are open.
  A follows amendments 18 and 19: the calendar decides.
- **40, option 1 over option 2.** Option 2 (a fresher source for the control) changes `score` and moves #142's head.
  Option 1 needs no code: it changes a value on 0 to 3 of 60 days at queue delays up to 6 hours, and the comparison
  data is already saved beside each job.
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

## Related docs

- Issue #125; comments 7047051597, 7047937649 and 7102582590
- PR #142 and `docs/implementations/2026-11-05-hardware-test-submission.md` (F6 and its 2026-12-01 results)
- `docs/roadmap/2026-10-23-hardware-reading-vs-level-test.md` (the design)
- `docs/evidence/hardware-reading-vs-level/archive-timing-2026-11-20/README.md`
