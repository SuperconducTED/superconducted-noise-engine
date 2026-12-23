# 2026-12-23: #62 section 7 signed off, and the ablation's winner depends on the snapshot

## Problem / Motivation

Issue #62 section 7 lists four decisions to be signed off before the ablation is built. PR #171's runner uses a default for
each, and none was recorded as decided. The circuit sizes had been proposed on the issue on 2026-09-20 and never
answered.

Checking the size default, the lead's session also varied the snapshot. ADR-019 item 2 fixes a single representative
snapshot. If the winner changes with it, closing ADR-019 on one run would name the shape that suits one day, and ADR-009
would take its type-1 against type-2 rows from that day.

**The lead's decision, 2026-12-23, in session ("Sign off with that"):** the four defaults stand, and no ADR-019 winner is
named from a single snapshot.

## What Changed

| File | Change |
| --- | --- |
| `docs/evidence/mf-ablation/snapshot-dependence-2026-12-23/` | `sweep.py`, committed before its run of record, and its output `sweep.tsv`. |
| `docs/decisions.md` | One dated note appended to ADR-019: the four decisions, the finding and the condition. Its status stays Open. |
| this file | Plan, then results. |

No file under `src/`, `scripts/` or `tests/` changes. The branch is stacked on PR #171's `391bcbbb`, whose functions the
sweep calls.

## Implementation Approach

`sweep.py` calls the runner's own functions for the target, rule bases, reference, circuits and rows, so a case at the
defaults must give the recorded run's figures. It keeps what ranks (density-matrix mode, relaxation scope) and drops
what does not (counts, floors, the probe, seven of eight identical members).

## Mathematical / Statistical Details

For shape `s` on one snapshot, `Hbar_s` is the mean over the four circuits of the Hellinger distance between the diagonals
of the engine's and the reference's density matrices (#62 section 6.4). The winner is `argmin Hbar_s`; the margin is the
runner-up's `Hbar` less the winner's. Each engine model applies one `(gamma, lambda)` pair, read from the snapshot's mean
features, to every qubit, while the reference applies each used qubit's own relaxation. So a snapshot gives one draw of
which interpolation lands closest, and nothing here estimates a spread over days.

The sweep describes; it tests no hypothesis. Ten snapshots do not rank the shapes.

## Design Decisions

- **The snapshots come from a rule**, every `n // 8`-th file in path order, so none is picked for its outcome. The files are
  denser in later months, and so is the sample.
- **An exploratory run came first**, on the same ten snapshots and size cases, with the same functions. Its winners are the
  predictions below. The run of record repeats it from a committed script; it is not an independent test.
- **No further snapshot is looked at.** A ranking over many days needs its rule fixed first: which days, which
  statistic, what margin. That is @bengisucvd's area, and the note on ADR-019 asks for it.
- **A separate branch, over a commit on PR #171**, which is approved and measures one snapshot per run correctly.

## Verification

Criteria and predictions, fixed before the run of record:

1. The `defaults` case gives `GaussianMF` over `TriangularMF`, margin 1.01e-6, as #171's recorded run.
2. `GaussianMF` at 5 and 6 qubits, depth 6, reps 4 and seeds 43 to 45; `TanhMF` at 2 and 3 qubits.
3. Over the nine snapshots of the rule: `TrapezoidalMF` 3, `IntervalGaussianMF` 3, `TriangularMF` 1, `GaussianMF` 1, `TanhMF` 1.
4. Two runs give byte-identical output.
5. `docs/decisions.md` only gains lines, inside ADR-019; `check_ids.py`, `ruff check .`, `ruff format --check .` pass.
6. Nothing is pushed or posted until the lead says so.

    $env:PYTHONPATH = "src;."; $env:OMP_NUM_THREADS = "1"
    python docs/evidence/mf-ablation/snapshot-dependence-2026-12-23/sweep.py --ref b6c5cc031889fe859cc08e78c37c06cb9786ff89 --out sweep.tsv

### Results, 2026-12-23 (laptop, provisional)

| # | Result |
| --- | --- |
| 1 | **Holds.** `GaussianMF` over `TriangularMF`, margin 1.013e-6. |
| 2 | **Holds**, all nine size and seed cases. |
| 3 | **Holds.** 3, 3, 1, 1 and 1. With the recorded snapshot, ten days: `TrapezoidalMF` 3, `IntervalGaussianMF` 3, `GaussianMF` 2, `TriangularMF` 1, `TanhMF` 1. Margins from 8.9e-7 to 7.5e-5. |
| 4 | **Holds.** The run of record and its repeat are byte-identical. After them ruff changed only the script's import block (one blank line). |
| 5 | **Holds.** `docs/decisions.md` gains lines only, inside ADR-019; the gates are clean. |
| 6 | Holds at this commit. |

**Still open.** @bengisucvd's agreement on decisions 1 and 2, and her review of a ranking over many snapshots; Dr. Akba's
sign-off on that change of protocol; Burak's desktop run. Why the winner moves was not isolated: the mean features, the
clamp and the used qubits' own `T1` and `T2` all change with the snapshot.

### Update, 2026-12-23: two of the open points are answered

The paragraph above stays as written. The lead gives two answers in session:

- **@bengisucvd agrees with decisions 1 and 2.** Relayed by the lead; her own review on PR #174 is still requested.
- **Moving item 2 from one snapshot to many is approved**, by the lead's signature under Dr. Akba's delegation of
  2026-10-21. Recorded in the decisions register. (At `8b517a5e` this line described a separate sign-off from Dr. Akba;
  there was none.)

One file is added to the table above: `docs/advisor/2026-09-03-decisions-from-akba.md`, one appended entry. Still open: the
ranking rule and its review, and Burak's desktop run.

## Related Docs

- Issue #62 section 7; PR #171 and `docs/implementations/2026-12-07-issue-62-mf-ablation.md`
- `docs/decisions.md`, ADR-019 and ADR-009
