# 2026-11-25: member-target-band (plan, before any code)

**Status:** plan only, waiting for Mert's go. No code is written. Measured at `main` `1869d858`.

## Problem / Motivation

Gate L4 needs the fuzzy band's row on the snapshot ladder (#161). Mert's #161 decision 1 (comment 7102611064,
2026-11-23) fixes the band's object: member quantiles of predicted (gamma, lambda), before a conformal step whose
form is still open to Bengisu.

**Correction.** The 2026-11-23 session note said nothing on `main` returns per-member (gamma, lambda), so a new
function was needed. That is wrong. Every member that `FuzzyNoiseModelEnsemble` yields exposes `crisp_params`, and
under `KrausChannelProjector`'s contract entries 0 and 1 are gamma and lambda (`is_identity_damping`'s docstring in
`integration/aer_factory.py`). Two things are actually missing:

1. A band in target space. PR-A1's `IntervalBand` is over outcome probabilities of a circuit (L-100).
2. The wiring from one archive state to one perturbed ensemble, in the training set's units.

## What changes (planned)

| File | Change |
| --- | --- |
| `scripts/fuzzy_band_members.py` (new) | `ensemble_for_state`, `member_targets`, `TargetBand`, `target_band`, the clip count |
| `tests/test_fuzzy_band_members.py` (new) | the criteria below, written to fail before the code |
| this file | the plan now; results appended after the run |

No file under `src/` changes.

## Implementation approach

Reuse, do not re-implement. For one state, `ensemble_for_state` builds the `CalibrationSnapshot` the way
`training/dataset.py::_row` does. It takes the centre `x` from `ArchiveUnitFeatureExtractor`'s own output (the
training TSV's units, microseconds), because `OffsetFeatureExtractor` refuses any vector that is not bit-equal to
its centre. It then builds `InputVectorPerturbation.relative(x, r, ...)` and a seeded `FuzzyNoiseModelEnsemble`.
`member_targets` reads `crisp_params[:2]` from each member, so no seeding logic is copied.

## Mathematical / Statistical details

| Quantity | Definition |
| --- | --- |
| Member input | `x_k = x + r|x| * z_k`, with `z_k ~ N(0, I)` redrawn at a bound (PR-A1) |
| Member output | `y_k = clip_[0,1](f(x_k))`, with `f` the defuzzified TSK output |
| Band, per component `j` (gamma, lambda) | `[Q_alpha(y_.j), Q_(1-alpha)(y_.j)]` by `numpy.quantile(method)` |
| Clip count, per component | the number of members with `y_kj` exactly 0 or 1 (L-086) |

This band is not a calibrated interval. The conformal widening (candidate `[Q_0.10 - c, Q_0.90 + c]`) is the next
step, and it waits on Bengisu's answer.

## Design decisions

- **A script, not `src`.** ADR-015 and ADR-016 are Deferred. `perturbation.py` and `metrics.py` are Bengisu's and
  `aer_factory.py` is Burak's. Promoting the band to `src` is ADR-016's decision, after L4.
- **The ensemble path, not a lean one.** The probe of 2026-11-25 (laptop, random consequents; script
  `C:/t/memprobe/probe.py`, to be committed with the evidence) measured:

  | Path | Time per member |
  | --- | --- |
  | Ensemble | 17 to 19 ms |
  | Lean (needs the private `_perturbed`) | 0.65 to 2.6 ms |

  Scoring covers 378 test origins (`pairs.tsv`) plus 95 calibration states, at 32 members. On the ensemble path that
  is about 4.5 minutes per `r` value. That is too little to justify a new public method in Burak's module.
- **No defaults.** `alpha`, `method`, `N`, `r` and each state's `SeedSequence` are required arguments. Decision 1
  already fixes the levels at 10% and 90%, so the pre-registration passes `alpha = 0.10`. It also fixes the rest,
  including how seeds are assigned across rows (shared or independent draws).
- **The posted reply needs a correction.** #161 comment 7102611064 tells Bengisu that "nothing on `main` returns
  per-member `(gamma, lambda)`". A correction is owed there, on Mert's word.

## Verification (criteria, fixed before the code)

1. **Parity.** The identity member's `crisp_params[:2]` equals `ProbabilityClip` of `anfis._predict` at the same
   `x`, within rtol 1e-12, on a rule base fitted by `HybridANFISTrainer` to a small synthetic set. The probe found a
   3.9e-15 maximum relative difference, which is not bit-equal. Also asserts `output_dim == 2`.
2. **Reuse.** `member_targets` equals `[m.crisp_params[:2] for m in ensemble]` bit for bit, and two calls agree.
3. **Band.** On a hand-built table, `target_band` equals `numpy.quantile` per component, with the method stored.
   It refuses `N < 2`, `alpha` outside `[0, 0.5)`, an empty method, non-finite values, and values outside `[0, 1]`.
4. **Clips.** Members at 0 and at 1 are both counted, per component.
5. **Units.** The centre is `ArchiveUnitFeatureExtractor`'s output bit for bit; a centre in SI seconds is refused.
6. **Both document kinds.** A live fixture and the same fixture with `configuration` null both build.
7. **No held-out data.** Tests read committed fixtures or synthetic data only. The test helper asserts that no file
   dated 2026-09-01 or later is read.
8. **Mutation run.** Predictions are committed before the run. Planned mutants: wrong quantile level, swapped
   components, method ignored, only the lower clip counted, centre from `BasicCalibrationVectorizer`, members read
   without the perturbation. Each mutant prints what it changes (L-075).
9. **Gates.** ruff, format, `mypy --strict` (scope including `scripts/`), `check_ids`, then the full suite.

## Related docs

#161 and comment 7102611064; #64 and PR #155 (`docs/implementations/2026-11-09-issue-64-pr-a1-perturbation-and-band.md`);
`docs/evidence/persistence-band/README.md` section 2; skill lessons L-042, L-086 and L-100.

## Results, 2026-12-01 (laptop, provisional)

Appended; the plan above is not edited. Its status line was written before the code; the tests and the code followed
on 2026-11-25, in this order:

| Commit | What it holds |
| --- | --- |
| `217e04ed`, `3f4d89d1` | The tests, before the script. The second adapts criterion 6, see below. |
| `28218c0b` | `scripts/fuzzy_band_members.py`. |
| `6f11973e` | The mutation script, before its run. |
| `49835514` | The mutation run. |
| `eb4c7bc4` | The probe behind the plan's timing table, committed from its throwaway copy. |

On 2026-12-01 `main` (`95886511`, PR #164's records only) was merged in as `8555d2a4`. The gates and the suite ran on
a clean clone of that merge, with the exact pins (Python 3.12.10) and `superconducted.__file__` inside the clone.

| # | Result |
| --- | --- |
| 1 | **Holds.** The identity member's `crisp_params[:2]` equals `ProbabilityClip` of the trainer's prediction within rtol 1e-12, on a rule base fitted by `HybridANFISTrainer`; a rule base without two outputs is refused (`test_identity_member_matches_the_trainers_prediction`, `test_a_rule_base_without_two_outputs_is_refused`). |
| 2 | **Holds.** `member_targets` equals the members' own `crisp_params[:2]`, and one seed gives one ensemble even when reused (`test_member_targets_are_the_members_own_crisp_params`, `test_one_seed_gives_one_ensemble_even_when_reused`). |
| 3 | **Holds.** `target_band` equals `numpy.quantile` per component, for both methods tested, and a control table shows that the edge test can fail. It refuses `N < 2`, `alpha` outside `[0, 0.5)`, an unknown method, non-finite values and values outside `[0, 1]`. Its arrays are read-only copies. |
| 4 | **Holds.** Members at 0 and at 1 are both counted, per component. |
| 5 | **Holds.** The centre is the archive-unit extractor's output; a centre in other units is refused by the engine; a vanishing jitter reproduces the trainer's point. |
| 6 | **Holds, as adapted before the script.** The committed fixture has no `configuration` section at all, so "the same fixture with `configuration` null" could not be the live case. `3f4d89d1`, still before the script, builds a stand-in live document and checks that both build the same members. The test asserts the fixture still has no such section. |
| 7 | **Holds.** The tests read the committed fixture of 2026-05-13 or synthetic data, and the fixture loader asserts the fixture is dated before 2026-09-01. |
| 8 | **Holds.** 14 mutants and a control, predictions committed first (`6f11973e`): 13 killed, 1 survived as predicted, and the control a harness error (pytest exit 2), as predicted; none against the prediction (`mutate.out.txt`). The survivor is M14, the finite check dropped, predicted equivalent: `numpy.quantile` returns NaN for a column holding NaN, which `TargetBand` refuses as not finite, and an infinity fails the `[0, 1]` check first. |
| 9 | **Holds.** ruff, `ruff format --check` (153 files), `mypy --strict` (52 source files, `scripts/` included) and `check_ids.py` are clean. `pytest tests/` gives 1,466 passed, none failed or skipped, which is `main`'s 1,439 plus this branch's 27 (`gates.txt`). |

**The tests before the script.** At `3f4d89d1` the test module stops at collection with `ModuleNotFoundError` for
`scripts.fuzzy_band_members` (pytest exit 2; `tests-before-script.txt`, run on 2026-12-01). Every test is new
behaviour, so none could pass. It is a collection error, not 27 failing assertions.

**Not done here.**

- The conformal step, and Bengisu's proposals on the six open points of #161, before the pre-registration commit.
- The scoring script, which reads the archive and the ladder rows, after that commit.
- The correction on #161 that this plan says is owed (comment 7102611064 says nothing on `main` returns per-member
  `(gamma, lambda)`), which waits on Mert's word.
- NC-021 at this branch's merge, under Rule 6.
- Burak's desktop run.

## PR #167 review follow-up

The plan and results above describe the original implementation and its recorded runs, not this
follow-up. `ensemble_for_state` now requires `domain_box=(lo, hi)` in archive units. The caller
must derive it from fit rows only (#161, comment 7102611064); this helper does not read the data
or verify that provenance. It draws and physically bounds the perturbation at the original state,
then clamps the perturbed vector to the fit box using `ClampingFeatureExtractor` as the outer
wrapper. Thus the member input is `clip(x + r|x| * z_k, lo, hi)`, not the original plan's
unclamped input. The supplied bounds are validated and copied.

`snapshot_from_document` now uses the parser's timestamp, including the fallback to
`properties.last_update_date` and UTC normalization. Regression tests cover the fallback and
normalization, an out-of-domain centre, perturbations crossing the box, and an invalid box.
The mutation script's M08 and M11 replacements were updated for the wrapper and parsed timestamp;
the recorded 2026-12-01 mutation output remains evidence of the original run only.
