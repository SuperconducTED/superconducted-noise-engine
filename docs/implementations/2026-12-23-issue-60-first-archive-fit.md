# 2026-12-23: the fit script and the first T1 archive fit (Issue #60, FR-15 and FR-16)

## Problem / Motivation

`main` has the trainer (PRs #114, #137), the training-set builder (#113), the loader (#163) and the shared model writer
and reader (#171), but nothing that joins them, so no fuzzy model has ever been fitted to the archive. Issue #60 FR-15 names
the missing piece, `scripts/train_anfis.py`, and FR-16 its round trip. Both were blocked on #62's `dump_rule_base` and
`load_rule_base`, which reached `main` with PR #171 on 2026-12-23.

Issue #60 is @BurakOztekin's. The lead's side builds this slice because Burak holds the hardware test's reviews this week. It is
local until the lead decides, and Burak is asked before any PR, since they may have started the script.

## What will change

| File | One-sentence description |
| --- | --- |
| `scripts/train_anfis.py` | Loads a builder TSV, cuts it twice, builds the warm start from gradient rows, fits, and writes the model, metrics and results table. |
| `tests/test_train_anfis.py` | Tests for the cuts, what each row set may influence, the round trip and the refusals. |
| `docs/evidence/first-anfis-fit/` | The T1 fit's files, its README and the mutation check. |
| `docs/team.md` | One ownership row, proposed: Burak primary, Mert secondary. |
| this file | The plan, then the results. |

Not changed: anything under `src/`, `scripts/mf_ablation.py`, `pyproject.toml`, `docs/decisions.md`, `docs/numerical-claims.md`.

## The rules this fit follows

Section 4 of the ladder's pre-registration (`docs/roadmap/2026-12-01-issue-161-preregistration.md`), which Burak accepted for #60's
fit on 2026-12-09. FR-15's command line, as written in the issue, cannot meet it: one `--split` would hand every later row,
calibration and test rows included, to early stopping. So the script takes two cuts.

| Rows | Definition | May influence |
| --- | --- | --- |
| Gradient | `t < 2026-07-20` | the grid's anchors, the clamp box, the standardization, every parameter |
| Early stopping | `2026-07-20 <= t < 2026-08-10` | which epoch is returned, and nothing else |
| After | `t >= 2026-08-10` | nothing: dropped before anything is computed, and only counted |

**No IT2 fit on the archive.** The ladder scores "#60's first IT2 archive fit", and Bengisu's reducer change comes before it. The
script supports `--type it2` and the tests cover it on synthetic rows only.

## Settings, fixed here before any fitted number

| Setting | Value | Reason |
| --- | --- | --- |
| Training set | `docs/evidence/training-set/2026-10-17-e5688d2f.tsv`, SHA-256 `80f584cf...4322f49` | the file the ladder counts its windows from |
| Archive ref | `e5688d2f6a333e98bb01f1c1d81b694ff69574f5` | its README |
| Shape, type | `GaussianMF`, T1, 3x3x3 quantile grid | the ratified grid; T1 because IT2 may not run yet |
| Warm start | anchored at `feature_target_fn`, microseconds, gate length 24 ns | #59; the median `sx` length was 24 ns in all 40 snapshots sampled evenly over the gradient rows |
| `ridge` | `1e-6` | the trainer's default |
| `fd_step`, `patience` | `6e-6`, `10` | the trainer's defaults |
| `premise_lr`, `max_halvings` | `1.0`, `20` | see below |
| `epochs` | `200` | a ceiling; early stopping is expected to end the run |
| Row weights | uniform | the builder's default |

**The step size.** The planted study used rates of 100 to 10000, but on a loss near `1e-6`. Here the loss is in standardized units
and of order 0.1 to 1, so its gradient is far larger. The trainer halves a rejected step until the loss falls, starting again
from `premise_lr` each epoch. Starting at 1.0 with 20 halvings makes that a line search from 1 down to about `1e-6`, so the result does
not hang on a guessed rate.

**No sweep.** One run at these settings is the result. If a setting is changed later, it is chosen on gradient rows only, and this
run stays in the record.

## What is compared

RMSE per output in raw units, on both row sets, for the fitted model and three references:

- **anchored**: the same grid before the fit (issue #60 step 9b);
- **constant**: the gradient rows' mean target;
- **linear**: ordinary least squares on the three features and a bias, gradient rows.

The last two are not in the issue. The anchored baseline evaluates the target at mean T1 and T2, which is not the mean target (ADR-027),
so it carries a known bias and beating it alone says little. The early-stopping rows also chose the epoch, so the fitted
model's figure on them is slightly favourable and is **not** a clean out-of-sample result.

## Predictions

1. 797 rows load: 330 gradient, 93 early stopping, 374 dropped.
2. No row has zero firing strength, and 234 parameters are trained (18 premise, 216 consequent).
3. On the early-stopping rows the fitted model beats **anchored** on both outputs, and **constant** on both.
4. On the early-stopping rows it does **not** beat **linear** on both outputs: 108 coefficients per output from 330 rows, with almost no ridge.
5. No fitted output on a gradient row leaves `[0, 1]`.
6. Two runs give byte-identical files.
7. The model reloads with outputs equal to `1e-12` and the same parameter count.

## What this cannot show

It does not pass gate L3 or L4 and does not change ADR-009, ADR-011 or ADR-014. The ladder only reports a T1 fit. It is a laptop run, so its
figures are provisional until the desktop repeats them, and no NC row is registered from it.

---

# Results, 2026-12-23 (laptop, provisional)

RMSE in units of 1e-6, from `docs/evidence/first-anfis-fit/2026-12-23-e5688d2f/t1-gaussian.results.tsv`:

| Model | gamma, gradient | gamma, early | lambda, gradient | lambda, early |
| --- | --- | --- | --- | --- |
| **fitted** | 1.78 | 14.21 | 15.46 | 107.87 |
| anchored (before the fit) | 13.15 | 9.86 | 358.77 | 396.06 |
| constant (gradient rows' mean) | 27.58 | 11.26 | 57.97 | 66.40 |
| linear (least squares) | 8.04 | 5.73 | 30.72 | 78.80 |

**The fit overfits.** Its error grows 8.0 times for gamma and 7.0 times for lambda from the gradient rows to the early-stopping rows. There it is
the worst of the four models on gamma, and on lambda it beats only the anchored start.

| # | Prediction | Outcome |
| --- | --- | --- |
| 1 | 330, 93 and 374 rows | held |
| 2 | no row without firing strength; 234 parameters | held |
| 3 | beats anchored and constant on both outputs, early rows | **failed**: beats anchored on lambda only, and constant on neither |
| 4 | does not beat linear on both | held; it beats linear on neither |
| 5 | no gradient-row output outside `[0, 1]` | held |
| 6 | two runs byte-identical | held |
| 7 | reloads with the same outputs and parameter count | held: tested at `1e-12` on synthetic rows; the archive model reloads with 18 and 216 parameters |

The run stopped at epoch 43 and returned epoch 33. No premise step was rejected.

**What is not known.** Why it overfits was not measured. Two facts fit the picture: 108 coefficients per output are solved from 330 rows with
almost no ridge, and consecutive rows are close to each other, so they carry less information than 330 independent ones would.

**What it means for the ladder.** Nothing is decided: a T1 fit is only reported there. The ladder takes the fuzzy model's width and
centres it on the recent level, so this error does not carry over directly. But the IT2 fit that does decide would use the same trainer, and
these settings should not be reused for it unexamined.

## Proposed next step, for the lead and Burak

Choose `ridge` before the IT2 fit, **on gradient rows only**, with time-ordered folds and a grid fixed in advance. Condition 3 of the pre-registration's
section 4 allows exactly that. The early-stopping rows seen here must not guide the grid. This run stays in the record either way.

## Implementation notes

- **Reused, not rewritten:** the grid (`build_rule_base`), the clamp box, the model writer and the provenance helpers come from
  `scripts/mf_ablation.py`; the trainer, `evaluate_rmse` and `is_identity_damping` from `src/`.
- **`standardization` in the model file** holds the constants the trainer used, as #62's section 6.3 defines it. The parameters are already in raw
  units, so a reader must not apply them again.
- **Beyond FR-15's command line:** `--until`, `--archive-ref` (the TSV does not hold it), `--gate-length-ns` (nor this), and the trainer's other settings.
- **The random start** walks seeds from 0, as FR-15 says; `--seed` is recorded and draws nothing.
- **After the run**, `scripts/train_anfis.py` changed once: a long line was split, and the string it writes is the same.

## Verification

- `python -m pytest tests/test_train_anfis.py`: 23 passed. The first 21 were committed before the script and could not be collected without it.
- `ruff check .`, `ruff format --check .`, `mypy --strict` (60 files), `scripts/check_ids.py`: clean.
- Mutation run 2: the control survived and all 15 mutants were killed.
- The full suite, alone: see the last line of this file.

## Not done

The desktop run (NFR-8), the IT2 fit, an NC row, the findings document, FR-17's memo and the ADR-014 note. Issue #60 stays open.
NC-021 is re-measured when this merges.

## Related docs

`docs/roadmap/2026-12-01-issue-161-preregistration.md` section 4; `docs/evidence/first-anfis-fit/README.md`;
`docs/implementations/2026-10-18-anfis-premise-stage.md`; `docs/implementations/2026-12-07-issue-62-mf-ablation.md`; ADR-014, ADR-024, ADR-027.

**Full suite, alone, at `ac5da9f0`** (laptop, 2026-12-23): 2616 passed, 2 skipped, 1 warning in 1212 s, exit 0. That is `main`'s 2595 at `fa727925` plus the 23 tests here.
The two skips need `qiskit_experiments`. Only documents changed after that commit.
