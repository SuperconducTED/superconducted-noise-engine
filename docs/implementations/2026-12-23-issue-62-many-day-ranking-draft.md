# 2026-12-23: #62 a draft rule for ranking the shapes over many days

## Problem / Motivation

ADR-019's winner changes with the snapshot, and moving item 2 to many snapshots is approved (the lead,
under Dr. Akba's delegation). The rule has to be
fixed before more snapshots are run, or it would be fitted to them.

## What Changed

| File | Change |
| --- | --- |
| `docs/roadmap/2026-12-23-issue-62-many-day-ranking-draft.md` | The draft rule, with three questions for @bengisucvd. |
| `docs/evidence/mf-ablation/reference-qubits-2026-12-23/` | `offset.py` and its output: qubits 0 to 3 against the device, on the ten seen snapshots. |
| this file | The record. |

No code under `src/`, `scripts/` or `tests/` changes. The branch is stacked on PR #174's.

## Implementation Approach

The draft fixes days, figure, rule, margin and block-length procedure in one place, and marks what is a proposal.

## Mathematical / Statistical Details

Sections 4 to 6 of the draft. The offset is the mean `(gamma, lambda)` of qubits 0 to 3 divided by the mean over all usable
qubits, and by the closed-form target at the mean features.

## Design Decisions

- **A draft, not an amendment.** ADR-019 is not edited: neither approval of 2026-12-23 covers a rule that was not written.
- **`offset.py` is exploratory.** It was run before it was committed and carried no prediction. An earlier scratch version
  compared shapes by a hand-made distance and was dropped: the simulated winner is the shape nearest qubits 0 to 3 in
  Hellinger distance by construction, so that comparison tested the hand-made distance only.
- **Post-survey days only**, because the grid was built from the earlier ones.
- **"Not resolved" is a valid result**, as #62 section 6.4 says.

## Verification

    $env:PYTHONPATH = "src;."
    python docs/evidence/mf-ablation/reference-qubits-2026-12-23/offset.py --ref b6c5cc031889fe859cc08e78c37c06cb9786ff89

gives `offset.out.tsv`. `check_ids.py`, `ruff check .` and `ruff format --check .` pass. Laptop, provisional.

## Related Docs

- `docs/decisions.md`, ADR-019 and ADR-009; `docs/advisor/2026-09-03-decisions-from-akba.md`, entry of 2026-12-23
- `docs/implementations/2026-12-23-issue-62-section-7-signoff.md`; issue #62; PR #174
