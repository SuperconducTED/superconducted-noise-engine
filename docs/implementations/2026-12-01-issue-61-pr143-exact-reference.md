# 2026-12-01: issue-61-pr143-exact-reference

**Plan, written before the code.** Results are appended below. Decisions by @bengisucvd, working in @mertefesensoy's
session on 2026-12-01; the commits are Mert's, with her as co-author.

## Problem / Motivation

@BurakOztekin's review of PR #143 at `ae8d2bf9` (2026-11-20, CHANGES_REQUESTED) has two findings. Both were reproduced on
2026-12-01, on the laptop, before any change.

1. **The reference gives wrong results on valid finite inputs.** On a degenerate footprint, `lower = upper = [1.0] * 5`
   with values `[1e308, 1e308, -1e308, -1e308, 1.0]`, the exact weighted average is 0.2. `exhaustive_type_reduce` and
   `karnik_mendel_type_reduce` return `(0.0, 0.0)`; `bmm_half_reduce` and `nie_tan_reduce` return
   `0.20000000000000018`. With weights `[1e-200, 1e200]` and values `[1e308, 0.0]`, the exact value is 1e-92, and every
   route returns 0.0. The exact values were computed two independent ways, as `Fraction` and as 1000-digit `Decimal`,
   and both agree.
   - **The first case is cancellation.** The sum of products overflows, so the shifted fallback runs, and in shifted
     terms the `1.0` is about `1e-308`, below the large terms' precision. It survives only in the summation order of
     the unsorted routes.
   - **The second case is underflow.** Dividing by the largest weight turns `1e-200` into `1e-400`, which rounds to
     0.0 and takes the `1e308` product with it.
2. **The mutation script counts a harness error as a kill.** `mutate.py` runs pytest with `-x`, calls any non-zero exit
   KILLED, and always exits 0. With `PYTEST_ADDOPTS="--no-such-option"` pytest never runs, yet M1 is reported
   `KILLED ((no output)) by ?` and the script exits 0. In a clean environment M1 is killed by a real failing test.

**Why the existing tests passed.** Both errors lie inside the module's stated tolerance, `64 R eps max|c|`: about
`7e294` and `3e294` here, because `max|c|` is `1e308`. The reference promised an absolute error scaled by the largest
consequent, not a correctly rounded result. Burak's finding is that this is not enough for the reference, and this
change makes the reference's promise exact.

## The spike, and why the first decision changed

Bengisu first chose exact arithmetic for the weighted average itself, which would make every route exact. Before any
code, a throwaway copy outside the repository measured that and a narrower variant (laptop, 2026-12-01, not committed):

| | Exact in every route | Exact in the exhaustive route only |
| --- | --- | --- |
| Burak's two inputs | every route exact | exhaustive exact; KM, BMM and Nie-Tan as before |
| Existing tests (275) | 4 fail: the float cycle, the two guard cases, the bit identity with `0d53fc60`'s formula | 1 fails: the worked example's KM-equals-exhaustive bit equality |
| Mutants of `mutate.py` | 5 of 19 no longer apply | all 19 apply |
| Full sweep against `2026-11-11-35da0446.tsv` | `compare_sweep.py` exit 0, largest relative difference 2.878e-11; `km_guard_stops` differs in 22 rows, `km_passes_mean` in 6 | exit 0, 1.363e-11; `km_passes_*` and `km_guard_stops` unchanged in every row |
| Sweep time | 349 s (61 s before) | 300 s |

Exact arithmetic in every route changes what ADR-011 studies: how float implementations of the reducers behave, their
cycling, their guard stops and their cost. **Bengisu's decision (2026-12-01): exact arithmetic in the exhaustive
reference only.** The float routes stay as they are, and their limits on Burak's inputs are written down and tested
against the stated tolerance. To Burak: on a degenerate footprint the routes agree within the stated tolerance, and
the reference is exact.

## What changes (planned)

| File | Change |
| --- | --- |
| `scripts/type_reduction_discrepancy.py` | A new `_weighted_average_exact`: the sum of `w v` and of `w` as `Fraction` (every float is an exact rational), divided and rounded once to the nearest double. `exhaustive_type_reduce` uses it; nothing else does. Docstrings state the reference's new promise. |
| `tests/test_type_reduction.py` | Tests for criteria 1 to 4. The worked example's `(y_l, y_r) == exhaustive` bit equality becomes agreement within the stated tolerance. |
| `docs/evidence/adr-011-type-reduction/mutate.py` | The strict rule, the refusal of `PYTEST_ADDOPTS`, `--selftest`, and mutants for the new function. |
| a test file for the runner | Its classification and its refusal, run without mutating anything. |
| `docs/evidence/adr-011-type-reduction/` | A new sweep file and the re-run outputs, with a README section. |
| this file | The plan, then the results. |

Not changed: `_weighted_average`, the iterative route, BMM, Nie-Tan, `compare_sweep.py`, and anything under `src/`.

## Mathematical / Statistical details

- **The new promise.** For a switch vertex `w`, `Y(w) = sum w_r c_r / sum w_r` is computed exactly in rationals and
  rounded once, so `fl(Y(w))` is the double nearest the true value.
- **Why the endpoints inherit it.** Rounding to nearest is monotone, so `min_k fl(Y(w(l, k))) = fl(min_k Y(w(l, k)))`.
  Each endpoint the exhaustive route returns is therefore the correctly rounded exact endpoint, by the module's
  switch-vertex argument.
- **The float routes keep their bound.** Their error stays within `64 R eps max|c|`.

## Verification (criteria, fixed before the code)

1. **Burak's two inputs.** `exhaustive_type_reduce` returns the exact value on both endpoints, `(0.2, 0.2)` and
   `(1e-92, 1e-92)`, checked against 1000-digit `Decimal`, which is independent of the `Fraction` the code uses.
2. **Degenerate footprints.** On degenerate footprints with mixed extreme magnitudes, the exhaustive route's `y_l` and
   `y_r` both equal the `Decimal`-exact weighted average, rounded.
3. **Against an independent algorithm.** On seeded random inputs, extreme magnitudes included, the exhaustive endpoints
   equal bit for bit the correctly rounded min and max over all `2^n` vertices from the tests' existing `Fraction`
   enumeration. That is a different algorithm from the switch-vertex one.
4. **The float routes' limits.** On Burak's inputs, KM, BMM and Nie-Tan lie within `64 R eps max|c|` of the exact
   value. The tests assert the bound, not literals, which can differ by platform. The worked example's iterative and
   exhaustive endpoints agree within that tolerance.
5. **Tests before code.** The tests for 1 to 3 and for the runner fail on the current code where they test new
   behaviour. Criterion 4 already holds there, as it should.
6. **The mutation runner.**
   - A mutant is killed only by pytest exit 1, without `-x`; exit 0 is survived; any other exit is a harness error.
   - A survivor, a harness error, or a mutant not applied makes the script exit 1.
   - It refuses to start while `PYTEST_ADDOPTS` is set, before touching any file.
   - `--selftest` passes only when a broken collection is reported as a harness error.
   - All mutants, the existing 19 and the new ones, are killed. The predictions (all killed) are committed before the
     run.
7. **The sweep.**
   - Two runs at the head are byte-identical.
   - `compare_sweep.py` against `2026-11-11-35da0446.tsv` exits 0.
   - The `km_passes_*` and `km_guard_stops` columns are unchanged.
   - The file is committed as the new current one, with a README section.
8. **The four evidence scripts that read the exhaustive route** (`file02_rule_by_point_set.py`,
   `survey_reversal_check.py`, `km_cycle_sensitivity.py`, `reducer_positions_and_cost.py`) are re-run, and their
   outputs are compared with the committed ones. Every figure the findings quote is unchanged at its quoted precision,
   and every difference is listed.
9. **Gates.** ruff, `ruff format --check`, `mypy --strict`, `check_ids.py` and the full suite pass on the head, with
   `main` merged in (`8d4ad0ba`).

**Not in this change.** The manual derivation that Burak's review still asks for, and NC-021 at the merge commit
(Rule 6).

## Related docs

PR #143, review of 2026-11-20 (CHANGES_REQUESTED, `ae8d2bf9`); #61; `docs/findings/2026-11-07-nie-tan-vs-karnik-mendel.md`;
`docs/implementations/2026-11-20-issue-61-pr143-overflow.md`; `docs/evidence/adr-011-type-reduction/README.md`.
