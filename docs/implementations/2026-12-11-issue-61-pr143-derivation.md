# 2026-12-11: #61 PR #143, the derivation the lead asked for (6877022015)

## Problem / Motivation

On 2026-11-14 the lead asked, as reviewer, for the headline figures to "count by your own reasoning" before the merge
(comment 6877022015), in two parts:

1. **Section 1's table at a few points.** Two or three points, one a survey row at `G59` and `w = 0.3`, one where the
   iterative KM switches at least once. At each, the KM endpoints, BMM, Nie-Tan and `Db` computed by hand, beside the
   script's values.
2. **The `G59` anchored lambda reversal.** P9's identity `y_NT - y_BMM = (S_hi - S_lo)(Y_hi - Y_lo) / (2 (S_lo + S_hi))`
   derived by hand, with its sign and size on a few rows of that cell. The 744 of 975 count stays the script's.

The PR body has listed it as "not done yet" since 2026-11-13.

**Who derives it, and how.** The ask was made of the author. Since 2026-12-11 the lead owns this PR, so the derivation
below is the lead's working session's, not Bengisu's. A 27-rule point cannot sensibly be added up with a pencil.
"By hand" therefore means:

- the algebra is written out step by step in this record;
- the numbers come from a short script, `derivation_2026_12_11.py`, that computes every value from the definitions in
  section 2 of the findings, in exact rationals, with **none of the module's reducers**.

The module is used for two things only:

- the inputs, the firing bounds and consequents the sweep's own rule base gives at each point (shipped engine code);
- the script's values, to set beside the derived ones.

Whether this meets the ask is the lead's call, recorded with the results.

## Plan

### Part 1: section 1's table at a few points

`derivation_2026_12_11.py` takes the survey (`2026-09-08-3d1569d.tsv`) and the sweep's grids and conventions. At each
point it computes, in `Fraction`:

- **`y_l` by the switch condition, not by a minimum.**
  1. Sort the rules by consequent.
  2. For each switch index `k`, put `f_hi` on the first `k` rules and `f_lo` on the rest, and form
     `y_k = (sum_{i<k} f_hi_i c_i + sum_{i>=k} f_lo_i c_i) / (sum_{i<k} f_hi_i + sum_{i>=k} f_lo_i)`.
  3. Keep the `k` whose `y_k` is consistent: `c_(k-1) <= y_k <= c_(k)`, the condition P2 and P3 characterise `y_l` by.

  `y_r` is the mirror. The module's exhaustive route takes the minimum over all `k` instead; the two agree by P2, but
  they are different computations.
- `Y_lo`, `Y_hi`, `S_lo`, `S_hi`, `y_BMM = (Y_lo + Y_hi) / 2`, `y_NT = Y(f_lo + f_hi)`, `m = (y_l + y_r) / 2`, and
  `Db = |y - m| / (y_r - y_l)` for each reducer.
- **Beside them, the script's values:** `exhaustive_type_reduce`, `bmm_half_reduce`, `nie_tan_reduce`, `Db` from those
  floats as `_summary_rows` forms it, and `karnik_mendel_detailed`'s passes.

The points:

- **A:** the survey's first row, at `G59` and at `w = 0.3`, anchored convention, both outputs.
- **B:** the survey row whose iterative KM takes the most switch-vertex evaluations at `G59` anchored lambda, at least
  2 on one endpoint, so `k` changed at least once.

### Part 2: P9 by hand, and on rows of `G59` anchored lambda

The identity's algebra is written in the results. The script shows three rows of that cell:

- the first;
- the one with the largest `|y_BMM - y_NT|`;
- the one at the median of `|y_BMM - y_NT|`.

For each it gives `S_lo`, `S_hi`, `rho = S_hi / S_lo`, `Y_lo`, `Y_hi`, both sides of the identity in exact
rationals, the sign, and the size against the band width.

### Predictions, fixed before the run

1. The derived `y_l` and `y_r`, rounded to the nearest double, equal the exhaustive route's bit for bit (it has been
   exact since 2026-12-01).
2. The derived `y_BMM` and `y_NT` are within the point's tolerance `64 R eps max|c|` of the script's floats.
3. The derived `Db` and the script's agree to the same tolerance relative to the band width, and both lie in
   `[0, 1/2]` (P4).
4. Point B has at least 2 passes on one endpoint.
5. P9's two sides are equal **exactly** in rationals on every row shown; the sign of `y_NT - y_BMM` is the sign of
   `Y_hi - Y_lo`, since `S_hi >= S_lo`.

## Verification

    PYTHONPATH=src python docs/evidence/adr-011-type-reduction/derivation_2026_12_11.py

The script exits 0 when every prediction holds and 1 otherwise. It writes `derivation_2026_12_11.out.txt`.

## Related docs

- `docs/findings/2026-11-07-nie-tan-vs-karnik-mendel.md`, sections 1, 2, 4 (P2, P3, P4, P9) and 5.
- PR #143 comments 6874399739 (the question) and 6877022015 (the ask).
- `docs/implementations/2026-12-11-issue-61-pr143-runner-runbook-bound.md`, the same day's other change.
