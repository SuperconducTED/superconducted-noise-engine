# 2026-11-20: archive-timing evidence for the two pre-freeze questions on #125

## Problem / Motivation

Two comments on #125 on 2026-11-20 ask the team to settle rule gaps before the hardware test's
freeze: what happens to a job that cannot be scored on day 15's morning (7047051597), and which
archive state the `reading_at_execution` control is read from (7047937649). Both carry figures
measured on `calibration-data`, and both say their scripts were not committed. The figures came
from one-off commands in a session scratchpad, which a reboot clears. A figure nobody can re-run
is the failure the numerical-claims register exists to prevent, so the scripts and their outputs
are committed here, pinned to the data commit they read.

## What changed

| File | One-sentence description |
| --- | --- |
| `docs/evidence/hardware-reading-vs-level/archive-timing-2026-11-20/archive_timing.py` | Measures gaps in file time, first-add commit-time lag and a 60-day commit-time proxy replay on `ibm_fez` at one pinned data commit. |
| `docs/evidence/hardware-reading-vs-level/archive-timing-2026-11-20/compare_readings.py` | Opens the proxy replay's file pairs with the predictors' parser and counts the days on which a value differs. |
| `docs/evidence/hardware-reading-vs-level/archive-timing-2026-11-20/run.sh` | Runs both at `5d958ab2` and writes the three outputs with LF endings. |
| `docs/evidence/hardware-reading-vs-level/archive-timing-2026-11-20/archive_timing.out.txt` | The first script's output. |
| `docs/evidence/hardware-reading-vs-level/archive-timing-2026-11-20/pairs.tsv` | The proxy replay's 43 day and delay rows whose proxy-held and tip files differ. |
| `docs/evidence/hardware-reading-vs-level/archive-timing-2026-11-20/compare_readings.out.txt` | The second script's output. |
| `docs/evidence/hardware-reading-vs-level/archive-timing-2026-11-20/README.md` | What is measured, the results, the limits, and where the run differs from the posted comments. |
| `docs/status/2026-11-20-status.md` | A dated section appended for the evening's later events. |

No file under `src/`, `tests/` or `scripts/` changes, so NC-021 is untouched.

## Implementation approach

The data branch is read through `git` at a full commit id, never checked out, so autocrlf cannot
touch it and the run does not depend on where the branch tip is.

Each file gets two recorded times. Its *file time* is the time in its name, which is the document's
`last_update_date`. Its *first-add commit time* is the committer timestamp of the first commit
that adds it, taken from `git log --diff-filter=A --name-only`. This is not the time the commit
was pushed or first became fetchable.

`archive_timing.py` uses only the standard library and reads no file contents. It writes the
commit-time proxy's differing pairs to a TSV. The proxy uses first-add commit timestamps as if
they were availability times; it cannot reconstruct which commit a scoring fetch actually saw.
`compare_readings.py` reads that TSV and needs NumPy and the
package, because it calls `scripts/hardware_test_predictors.py::_record`, the same parser the
hardware test's predictors use. Splitting them keeps the timing claims reproducible without an
environment, and ties "a value differs" to the quantities the test actually reads.

## Mathematical / Statistical details

**Gap.** With file times sorted as `t_1 < t_2 < ...`, the gaps are `t_{i+1} - t_i`. The count
reported is of gaps of at least 24 hours.

**First-add commit-time lag.** For a file with file time `t` and first-add commit timestamp `c`,
the difference is `c - t` in hours. Only files with `t` on or after 2026-09-01 count, and a file
whose adding commit is the earliest adding commit in the clone is left out, because a shallow
clone's root commit adds every older file at once. This is not a measured archive arrival lag.

**Commit-time proxy replay.** For day `D` and queue delay `q`, `t_execute = D 03:45 UTC + q`. Let
`M_k` be 04:00 UTC on day `D + k`. The proxy selects the first `k >= 1` with `M_k > t_execute`
such that some file has `t > t_execute` and its first-add commit timestamp is `<= M_k`. The
condition approximates, but does not establish, that the commit was fetchable and the file was in
the archive. Then

- proxy-held `= max { t : t <= t_execute and first-add commit timestamp <= M_k }`,
- tip `= max { t : t <= t_execute }`,

and the day is counted when proxy-held and tip are different files. The 60 days end three days
before the newest add-commit timestamp in the pinned commit. These counts do not identify which
files were actually available to any historical scoring fetch.

**A value differs.** For a counted day, the held and tip files are parsed into a
`(qubits, 5)` array over `T1`, `T2`, `readout_error`, `prob_meas0_prep1` and `prob_meas1_prep0`.
A cell is changed when both files hold a number and the numbers differ, or when exactly one holds
a number. Two files with equal qubit-block digests are the same device state and are not compared
cell by cell.

No test statistic, interval or threshold is computed. The A counts describe file times; B and C
are calculations using commit timestamps. In particular, C does not describe the archive actually
seen by historical scoring fetches. None of these counts estimates a rate, and the four queue
delays are a spread chosen because the real delay is unknown until job 1.

## Design decisions

- **File names, not commit subjects, for file time.** A first attempt measured gaps between
  `calibration:` commit subjects and found 97.2 hours. The subject's stamp is the commit time, and
  one commit can add many files, so that measured commit times, not document times. File names give
  112.4 hours for the same event and nine gaps where the subjects gave one.
- **The scoring condition copied from the code, not assumed.** The proxy models a score on the
  first morning a later-dated file's add-commit timestamp has passed, because that is what
  `run_score` checks in
  `scripts/hardware_submit.py` on PR #142's branch at `1ec698f8` (not on `main` yet). An
  unconditional next-morning assumption would have hidden four modeled delays.
- **Nothing clone-dependent on stdout.** The clone used is shallow, with `calibration-data`
  history from 2026-08-01. The earliest adding commit is printed to stderr, so the committed
  outputs do not change with the depth of a reproducer's clone, and the script stops if the
  history is too short for the lags to mean anything.
- **A pinned commit id in `run.sh`.** The branch moves several times a day. A ref name would make
  every later run a different measurement.
- **Under `docs/evidence`, not `scripts/`.** These are one measurement's record, not tools the
  pipeline calls. `mypy --strict` covers `scripts/`; `ruff` covers this folder too, and both
  scripts pass it.
- **No register rows.** The figures support two open questions and are laptop readings. They
  become claims only if an amendment or the paper quotes them, and that is the moment to register
  them.
- **The posted comments are not edited.** Section 4 of the README lists three places where the
  committed run differs from them. Posting a correction is the lead's decision.

## 2026-12-09 clarification

The replay's first-add commit timestamp is not an archive push or fetch timestamp. The C figures
are therefore commit-time proxy outputs, not observations or reconstructions of the archive seen
by scoring. The file-time gap counts in A remain direct file-time calculations; B measures
committer-time differences only. Amendment 42's recorded `archive_sha` is the planned source for
the actual archive used by each future score.

## Verification

```bash
bash docs/evidence/hardware-reading-vs-level/archive-timing-2026-11-20/run.sh <repo> <python> <out dir>
diff -r <out dir> docs/evidence/hardware-reading-vs-level/archive-timing-2026-11-20 --exclude='*.py' --exclude='*.sh' --exclude='*.md'
ruff check docs/evidence/hardware-reading-vs-level/archive-timing-2026-11-20
ruff format --check docs/evidence/hardware-reading-vs-level/archive-timing-2026-11-20
```

Expected: `run.sh` ends with `rows written for compare_readings.py: 43` and
`files opened: 86; name time equal to last_update_date on 86`; `diff` prints nothing; both `ruff`
commands pass. Run on the laptop on 2026-11-20 with the exact-pin environment and
`PYTHONPATH=src`, twice from the same shallow clone: that shows the scripts are deterministic, not
that another machine agrees. Burak's desktop has not run it. From a checkout of PR #142's branch
the parser's blob line in `compare_readings.out.txt` reads `7d10641d`, not `aac828e6`; the README's
section 5 says why nothing else changes.

## Related docs

- `docs/evidence/hardware-reading-vs-level/archive-timing-2026-11-20/README.md`
- `docs/roadmap/2026-10-24-issue-125-preregistration.md`, amendments 18, 19, 25, 27 and 36, and
  section 2's row for `reading_at_execution`
- `docs/implementations/2026-11-05-hardware-test-submission.md`, "One edge recorded, not changed"
  (on PR #142's branch at `1ec698f8`; not on `main` yet)
- Issue #125, comments 7047051597 and 7047937649; PR #142
- `docs/status/2026-11-20-status.md`
