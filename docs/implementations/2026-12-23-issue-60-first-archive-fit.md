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
