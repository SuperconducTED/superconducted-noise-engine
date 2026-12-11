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

## Results, 2026-12-11 (laptop, provisional)

Script `80d90330`, committed before its run; output `derivation_2026_12_11.out.txt`. Exit 0: **no prediction failed.**

### P9, by hand

Write `S_lo = sum f_lo`, `S_hi = sum f_hi`, `Y_lo = sum f_lo c / S_lo`, `Y_hi = sum f_hi c / S_hi`, so
`sum f_lo c = S_lo Y_lo` and `sum f_hi c = S_hi Y_hi`. Then

    y_NT = sum (f_lo + f_hi) c / sum (f_lo + f_hi) = (S_lo Y_lo + S_hi Y_hi) / (S_lo + S_hi),

and with `y_BMM = (Y_lo + Y_hi) / 2`,

    y_NT - y_BMM = [2 (S_lo Y_lo + S_hi Y_hi) - (S_lo + S_hi)(Y_lo + Y_hi)] / (2 (S_lo + S_hi))
                 = [S_lo Y_lo + S_hi Y_hi - S_lo Y_hi - S_hi Y_lo] / (2 (S_lo + S_hi))
                 = (S_hi - S_lo)(Y_hi - Y_lo) / (2 (S_lo + S_hi)).

Since `f_hi >= f_lo` rule by rule, `S_hi >= S_lo`, so the sign of `y_NT - y_BMM` is the sign of `Y_hi - Y_lo`. Since
`0 <= (S_hi - S_lo) / (S_hi + S_lo) < 1`, its size is below `|Y_hi - Y_lo| / 2`.

### Part 1: section 1's table at a few points

Derived values in exact rationals, shown as the nearest double, beside the script's (anchored convention).

| Point | Output | `y_l` = script | `y_r` = script | BMM, derived / script | Nie-Tan, derived / script | `Db` BMM | `Db` NT | KM passes (l, r) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A, row 0, `G59` | gamma | 1.68588e-04, bit-equal | 2.00922e-04, bit-equal | 1.784332927665852**3**e-04 / ...**0** | 1.827537763524151**2**e-04 / ...**5** | 0.195513 | 0.061891 | 2, 1 |
| A, row 0, `G59` | lambda | 2.70908e-04, bit-equal | 3.73710e-04, bit-equal | 3.220419656475822**6**e-04 / ...**2** | equal | 0.002601 | 0.033981 | 3, 3 |
| A, row 0, `w = 0.3` | gamma | 1.68414e-04, bit-equal | 1.97349e-04, bit-equal | equal | 1.77396805790133**7**e-04 / ...**72** | 0.318550 | 0.189560 | 1, 2 |
| A, row 0, `w = 0.3` | lambda | 2.76868e-04, bit-equal | 3.72742e-04, bit-equal | 3.235798407300657**5**e-04 / ...**8** | equal | 0.012774 | 0.004188 | 3, 3 |
| B, row 289, `G59` | lambda | 2.91880e-04, bit-equal | 3.50902e-04, bit-equal | 3.19327394436660**7**e-04 / ...**74** | 3.18691609830221**4**e-04 / ...**44** | 0.034959 | 0.045731 | **4**, 3 |

- **Endpoints:** derived by the switch condition, they equal the exhaustive route's bit for bit at every point (prediction 1).
- **BMM and Nie-Tan:** they differ from the script's floats in the last one or two digits shown, far inside the point's
  tolerance (7.8e-17 for gamma, 1.5e-16 for lambda) (prediction 2).
- **`Db`:** agrees to about `1e-15` and lies in `[0, 1/2]` (prediction 3).
- **Switching:** point B is the survey row with the most iterative passes at `G59` anchored lambda, 4 on the left
  (prediction 4). By `_km_endpoint`'s stop rule a pass is evaluated only when the switch index differs from the
  previous one, so `p` passes mean `k` changed `p - 1` times: three times at B's left endpoint. Point A switches too:
  once on one endpoint at `G59` gamma and at `w = 0.3` gamma (2 passes), twice on each endpoint at lambda (3 passes).

### Part 2: the `G59` anchored lambda rows

| Row | `S_lo` | `S_hi` | `rho` | `Y_hi - Y_lo` | `y_NT - y_BMM` = right-hand side | Sign as `Y_hi - Y_lo` | `|y_NT - y_BMM| / (y_r - y_l)` |
| --- | ---: | ---: | ---: | ---: | ---: | --- | ---: |
| 0, the first | 0.3672 | 21.366 | 58.18 | -6.6775e-06 | -3.225938e-06, exactly equal | yes | 0.0314 |
| 884, the largest gap | 2.4586 | 25.845 | 10.51 | -3.6495e-05 | -1.507738e-05, exactly equal | yes | 0.2087 |
| 743, the median gap | 5.4248 | 25.615 | 4.72 | +4.5497e-06 | +1.479705e-06, exactly equal | yes | 0.0302 |

The identity holds exactly on all three (prediction 5). The largest and median gaps reproduce, independently, the
findings' "at most 1.508e-05" and "median of 1.480e-06" (section 5). The sign is not the same on the three rows: on
rows 0 and 884 `Y_hi < Y_lo` and Nie-Tan, which puts `rho / (1 + rho)` of its weight on `Y_hi`, sits below BMM; on
row 743, the median gap, `Y_hi > Y_lo` and Nie-Tan sits above. That is consistent with section 5's description of the
cell, where Nie-Tan leans on `Y_hi`; section 5 says it is "described, not explained", and three rows explain nothing
more. The 744 of 975 count stays the script's, as the ask said.

### Whether this meets the ask

The ask was that the headline figures count by the author's own reasoning. This derivation is the lead's working
session's, done after the lead took the PR over. It is independent of the module's reducers, and P9's algebra is
written out above. Whether that discharges 6877022015, now that the lead is both its author and the PR's owner, is
the lead's decision; this record does not mark it closed.
