# Issue #104: capture by document lifetime, 2026-09-30 to 2026-11-11

Laptop, provisional: run on the lead's laptop, not yet on Burak's desktop.

## What this folder answers

Issue #104 asks whether the daily sweep's 1 h step should be finer. The capture job has written one
row per document to `health/capture.tsv` on `calibration-data` since 2026-09-30, from a 0.25 h
enumeration of every settled day. `capture_lifetimes.py` reads that record and asks which of the
missed documents a finer sweep grid would always sample: a grid of step `s` lands inside every
document that IBM served for `s` or longer. The decision and its prediction are in
`docs/implementations/2026-11-15-issue-104-sweep-half-hour-step.md`.

## The run

The script was committed at `f40e3d27` with no output beside it; the output here comes from that
committed copy. Interpreter: Python 3.12.10 from the pins, run from the repository root.

```bash
PYTHONPATH=. python docs/evidence/capture-rate-2026-11/capture_lifetimes.py --ref d08263a97a7524f49f9fe2841584188aa408d443 > docs/evidence/capture-rate-2026-11/baseline-2026-09-30_11-11.out.txt
```

The anchor is `calibration-data` @ `d08263a9`, the branch tip on 2026-11-14; the record's blob there is
`7613927f` (SHA-256 in the output's first lines). Run it again at that commit and the output is the same.

## Results (`baseline-2026-09-30_11-11.out.txt`)

| Figure | Value |
| --- | --- |
| Recorded days | 42, 2026-09-30 to 2026-11-11; 2026-11-01 missing from the record |
| Documents IBM served or the archive holds | 1,684, each on one row |
| Capture | 75.5% (1,271 of 1,684); 413 missed |
| Capture by ISO week | 86.0% (first week, 5 days), 81.0%, 82.2%, 74.4%, 69.5% (6 days), 68.6%, 71.8% (3 days) |
| Lifetimes known | 1,682 (one successor falls on the missing day; the last document has none) |
| Missed documents that lived 1 h or more | 0 of 250 |
| Missed documents that lived 0.5 h or more (by the whole pipeline; P1's baseline until amendment 3) | 44 of 789 |
| Missed documents that lived 0.25 h or more | 247 of 1,326 |
| Missed lifetimes | median 0.286 h, longest 0.914 h |
| Capture runs recorded | 38 distinct run ids (a run catches up to three days) |

**What it says.** Every missed document lived under an hour, and the pipeline as a whole (the hourly
poll and the daily sweep) missed none of the 250 that lived an hour or more, as the 1 h grid's
guarantee would have it. The record does not say which path retrieved each of them; the ADR-025 ledger
does, and it was not read here. A 0.5 h grid would always sample
44 of the 413 misses and a 0.25 h grid 247; no step under discussion guarantees the 166 that lived under
0.25 h.

## Limits

- "Sample" is not "retrieve": the figures assume the history index returns at sweep time what it
  returned to the capture job days later. The 1 h result supports that assumption for documents living
  an hour or more; P1 tests it at 0.5 h, counting the sweep's own rows since amendment 3.
- Capture is an upper bound, as for NC-058: a document living less than 0.25 h can escape the capture
  enumeration and the archive alike, and then appears nowhere in the record.
- Documents only, not device states: whether a missed document carried a new state needs its content,
  which the record does not hold (NC-060's method needs a backfill from IBM's history first).
- The weekly rate falls by about 3 points a week on its own, so it is reported and not used as a test.

## Amendment 3, 2026-12-01: the sweep read from its log, and P1 counted by the sweep

Baha's review 6043186254 on PR #156 found two things, both reproduced before any change (the record's
amendment 3 section). A sweep whose 48 h window held one document files one ledger row, so the old
reading took it for an hourly poll. And P1 counted a document as held when any path retrieved it, so
an hourly poll could cover for the sweep. The figures in the sections above are unchanged; the lines
below are added.

| File | What it is |
| --- | --- |
| `sweep_runs.py` | Lists the scheduled runs of `calibration-poll.yml` and keeps those whose log has `Backfill sweep: ... every <step>h`, with the logged window and step; a failed sweep is not kept, and an unread log stops it. |
| `sweep-runs-2026-09-30_11-19.tsv`, `.out.txt` | Its run on 2026-12-01: 949 scheduled runs read, 51 sweeps, one a day, all at 1 h, none unread. GitHub expires the logs after 90 days; this file is the durable copy. |
| `sweep_days.py`, `sweep-days-2026-09-30_11-19.out.txt` | Now reads that list instead of the ledger: a scheduled sweep on every one of the 51 days, among them 2026-11-16 and 2026-11-17, which filed one ledger row each. |
| `baseline-sweep-level-2026-09-30_11-11.out.txt` | `capture_lifetimes.py --sweep-runs` at `d08263a9`: the baseline's output, byte for byte, then the sweep-level lines. |
| `mutate_amendment_3.py`, `mutation-amendment-3.tsv` | The mutation check, committed before its run. |
| `amendment-3-tests-before-code.txt` | The new tests on the code before amendment 3. |

| Figure | Value |
| --- | --- |
| Documents that lived 0.5 h or more in no scheduled sweep's ledger rows (P1's baseline, amendment 3) | 60 of 789 |
| ... of which missed by the whole pipeline | 44 (the 44 above) |
| ... of which held through another path, an hourly poll | 16 |

```bash
python docs/evidence/capture-rate-2026-11/sweep_runs.py --from 2026-09-30 --to 2026-11-19 --out docs/evidence/capture-rate-2026-11/sweep-runs-2026-09-30_11-19.tsv
python docs/evidence/capture-rate-2026-11/sweep_days.py --sweeps docs/evidence/capture-rate-2026-11/sweep-runs-2026-09-30_11-19.tsv --from 2026-09-30 --to 2026-11-19
PYTHONPATH=. python docs/evidence/capture-rate-2026-11/capture_lifetimes.py --ref d08263a97a7524f49f9fe2841584188aa408d443 --sweep-runs docs/evidence/capture-rate-2026-11/sweep-runs-2026-09-30_11-19.tsv
```

`sweep_runs.py` needs `gh` signed in, and runs whose logs GitHub has not yet expired. The other two read
only the saved file and the pinned `calibration-data` commit.
