# 2026-12-23: the count of amendment 40, by amendment 43's part 1 (Issue #125)

## Problem / Motivation

Each scored day of the hardware test holds two readings of the device at `t_execute`: the control, read from the calibration archive, and
IBM's own historical read, `properties-at-execution.json`. Amendment 40 asks, after day 15, on how many days they differ. Amendment 43's
part 1 (section 3.17 of the pre-registration, PR #165) says exactly which days may be compared. No code does this yet, and it is owed before
day 15's report. Writing it before job 1 keeps every choice in it blind to the results.

It is a description. It changes no score, threshold or decision.

## What will change

| File | One-sentence description |
| --- | --- |
| `scripts/hardware_execution_read.py` | Reads a closed run's jobs folder and writes the count, the compared days and the excluded days with their reasons. |
| `tests/test_hardware_execution_read.py` | Tests for each reason, the exact comparison, the empty case and the refusals. |
| `docs/evidence/hardware-reading-vs-level/execution-read-count-2026-12-23/` | The mutation check and the runs on a rehearsal's folder. |
| `docs/team.md` | One ownership row: Mert primary, Burak secondary, as for `scripts/hardware_lookup.py` on PR #173. |
| this file | The plan, then the results. |

Not changed: every existing script. The branch starts from PR #169's `fc31b7c0`, because only that code records the control file, and it does not
touch #169, so Burak's review and desktop run there are unaffected.

## The rule, and how each part is read

- **Scored day:** a dated folder with `operations.json`.
- **Qubits:** those in that day's `sealed/<day>/arm-a.tsv`, both strata.
- **Control:** the file named by `control_file`, read at the commit `archive_sha`, both from `operations.json`.
- **IBM's read:** `properties-at-execution.json`.
- **Same parser:** both go through `hardware_test_predictors._record`, IBM's after `normalise_live`, as the live document does.
- **Compared:** both hold a finite value of all five quantities for every such qubit. Values are compared exactly.
- **Reasons, each that applies:** IBM's read: `nothing returned`, `an error`, `missing values`, `no file`. Control: `no control file`,
  `missing values`.
- **No comparable day:** the figure is null and the sentence says "no comparable day".

**One reading of the rule that its text leaves open.** If IBM's file exists but cannot be parsed, or names another backend, it holds no usable
value, so the day is listed as `missing values`, with the parser's message beside it. It is not a fifth reason.

**Faults are not reasons.** The script stops, and names the day, when `operations.json` lacks the archive record, when the commit or the control
file cannot be read, when the file's time is not the recorded one, or when `arm-a.tsv` is missing or has no row. Each means a broken folder.
Listing such a day as excluded would hide that.

**Only after day 15.** It refuses while `closed.json` is absent, because the scores are sealed until then.

## Design decisions

- **A separate script, not a field of `report.json`.** `run_report` is the frozen decision rule, and Burak is reviewing it now.
- **Which values differ is written for each day**, so a count of 1 can be told apart from a changed device. Calibration values are public.
- **The choice of control file is not re-derived.** The scorer made and recorded it; checking it again would mean reading about 4,000 files.

## Predictions

1. The tests cannot be collected before the script exists.
2. On the rehearsal folder `rehearsal-a42` (2026-12-06, two scored days, Aer), copied and closed if it is not: 2 scored, 0 compared, a null
   figure, and `nothing returned` on both days, because the rehearsal device returns nothing.
3. On a second copy where the first day's IBM read is the control file's own `properties` and the second day's is the next archived
   state's: 2 compared, 1 differs, and it is the second.
4. Every mutant is killed, apart from any predicted to survive in the mutation script itself.

## What this cannot show

What IBM's service really returns for a past time. No test here asks it, so the first real file is written on job 1's scoring morning.
