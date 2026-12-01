# The fuzzy band's row on the ladder (#161, gate L4)

**Status: pre-registration stage. This folder holds no fuzzy number.** The protocol is
`docs/roadmap/2026-12-01-issue-161-preregistration.md`, and the record is
`docs/implementations/2026-12-01-issue-161-preregistration.md`.

## What is here

| File | What it is |
| --- | --- |
| `window_counts.py` | The rows each window holds at `calibration-data` @ `5828b4a2`: fit, calibration and test change pairs per horizon and component, the pairs straddling 2026-08-10, the test days, the rolling conformal window's size at each test row, the archive files on either side of 2026-08-10, and the committed training set's states per window. Counts only: no band, no score, no model. It imports the pairing of `../persistence-band/measure_persistence_band.py` and stops if its test counts differ from `pairs.tsv`'s. |
| `window_counts.out.txt` | Its standard output. Progress lines on standard error are not kept. |
| `gates.txt` | ruff, `ruff format --check`, `mypy --strict`, `check_ids.py` and the full suite in a clean clone at `a979a413`, the pre-registration's commit. |

**Provenance.**

- **Script.** Committed at `8d8817cc`, before its output.
- **Environment.** Run on 2026-12-01 on Mert's laptop, Python 3.12.10, numpy 2.4.4, from the repository root with
  `PYTHONPATH` holding the root and `src`.
- **Reproduced.** Run twice; the two outputs are byte-identical.
- **Status.** Laptop, provisional, like every non-desktop run. These are row counts, not register rows.

```
python docs/evidence/fuzzy-band-ladder/window_counts.py --repo . --ref 5828b4a2 \
    --pairs docs/evidence/persistence-band/pairs.tsv \
    --training-set docs/evidence/training-set/2026-10-17-e5688d2f.tsv
```

## What will be added, in this order

1. `null_values.py` and its output: the null table's simulated values (pre-registration section 7), committed after
   the pre-registration and before the scoring run.
2. After #60's first IT2 archive fit exists, the scoring script, with its own plan record, tests and mutation check.
   Then its output, the NC rows at merge, and L4 marked on the board.
