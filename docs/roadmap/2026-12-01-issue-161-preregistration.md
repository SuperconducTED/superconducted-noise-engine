# Pre-registration: the fuzzy band's row on the ladder (#161, gate L4)

**Date**: 2026-12-01 · **Authors**: Mert Efe Şensoy, with Bengisu Civdi · **Status**: in force from its merge
commit. A change after that is a dated amendment (section 12) · **Issue**: #161 · **Plan**: phase-4 plan, lane 2
item 6; block 3, step 3e; gate L4 · **Record**: `docs/implementations/2026-12-01-issue-161-preregistration.md` ·
**Evidence**: `docs/evidence/fuzzy-band-ladder/`

## 1. What this document does

It fixes, before any fuzzy number exists, how the fuzzy band's row is scored on the ladder: on which rows, against
which bar, and what result counts as passing it. **No fuzzy number exists today.** #60's first archive fit, which
the row scores, has not been made, and nothing here was computed from a fuzzy model or from an ensemble's members.
The only figures are row counts and protocol constants.

**What L4 is.** Gate L4 is "the ladder table with the fuzzy band's row, registered" (phase-4 plan). It is reached once
the row is scored and registered, whatever the result (lead, 2026-12-01). The rule in section 6 decides something
else: whether the article's drift claim stands.

**Sources.** Every row of section 2 names its source:

- #161's body (the draft protocol);
- Bengisu's eleven points (comment 7037945584);
- Mert's decisions of 2026-11-23 (comment 7102611064), corrected on 2026-12-01 (comment 7302978214);
- Bengisu's proposals (comment 7311315557), adopted by the lead on 2026-12-01;
- the lead's decisions of 2026-12-01, recorded in the plan record.

## 2. What is fixed

| Item | Fixed value | Source |
| --- | --- | --- |
| Data | `calibration-data` @ `5828b4a2`, `ibm_fez`, read through `git show` | persistence README §2; Bengisu point 9 |
| Deciding ladder | the snapshot ladder, `docs/evidence/persistence-band/pairs.tsv`, `change` rows | decision 4 |
| Deciding comparisons | 24 h; gamma **and** lambda, both must pass; 168 h reported | Bengisu 5b |
| Deciding fuzzy row | the re-centred row (section 5.4) | Bengisu 5a; decision 3 |
| Bar | the rolling 30-day 10-90% band, recomputed in the same run, with the same script, at the same ref | persistence README §3.1 item 3; Bengisu point 9 |
| Score | mean interval score at `alpha = 0.2`, divided by `y(t)`; coverage and width second | persistence README §2 |
| Rule | `R <= 0.90` **and** a 90% block-bootstrap interval of the paired difference wholly below 0, for each deciding comparison | Bengisu 6 and 7 |
| Bootstrap | paired, circular, consecutive UTC calendar days of `t`, 3-day blocks, 2,000 resamples, seed fixed in section 6 | Bengisu 7; calendar days filled in while drafting her proposals, adopted by the lead |
| Null table | four nulls, protocol here, values later from a committed script | Bengisu 8 |
| Rows that fail | stay in, scored as the zero-width band at `y(t)`; more than 5% failed fails the rule | Bengisu 11 |
| Member band | the 10% and 90% quantiles of the members' predicted `(gamma, lambda)` | decision 1, 7102611064 and 7302978214 |
| Members | `N = 32`; per-state seeds (section 5.1); `numpy.quantile(method="linear")` | lead, 2026-12-01 |
| Jitter scale | one `r` per component, fitted on fit pairs to 80% raw coverage (section 5.2) | File 03 Q2a and Q3c, amended by the lead on 2026-12-01 |
| Re-centring | the median of the bar's 30-day window, with the members' relative spread (section 5.4) | lead, 2026-12-01 |
| Conformal step | conformalised quantile regression, relative units, rolling `c(t)` (section 5.5) | Bengisu; candidate from 7102611064 |
| Windows | fit before 2026-08-10, split into gradient rows before 2026-07-20 and early-stopping rows from 2026-07-20, disjoint; calibration from 2026-08-10 to 2026-09-01; test from 2026-09-01 | decision 2; Bengisu, proposed to Burak; the split stated by the lead on 2026-12-07 (Burak's review 6157939424) |
| Straddling pairs | dropped at 2026-08-10 as at 2026-09-01 | Bengisu |
| Which fit | #60's first IT2 archive fit with Nie-Tan decides; a T1 fit at the same ref is reported only | lead, 2026-12-01 |
| Type-reduced row | none: #143 is not merged before this commit | decision 1 |
| Per-qubit ladder | the chip band broadcast to every qubit, information only, its expected loss stated | decision 4 |
| What tunes the fit | gradient rows only, for the membership-function anchors and the clamp box; early-stopping rows choose the stopping epoch and nothing else (section 4) | lead, 2026-12-07, answering Burak's review 6157939424 |
| Conformal window pairs | score on their band before the conformal step; the 20-pair minimum applies to the row being banded only (sections 5.5 and 8) | lead, 2026-12-07, answering Burak's review 6157939424 |
| Lower edge at or below 0 | kept in target space; in the per-qubit report only, scored as a failed row (sections 3 and 8) | lead, 2026-12-07, answering Burak's review 6157939424 |
| Bengisu's review items on PR #168 | her proposals taken as transcribed; section 5.2's amendment of File 03 Q2a stands; section 2.1's rules bind as written; "L4 geçmez" read as "the rule fails" | lead, 2026-12-11, in Bengisu's place: she is unavailable before the merge; an objection of hers goes through an amendment before scoring |

### 2.1 Filled in while drafting (2026-12-01), open to review

The rules below were written while drafting this document, to leave nothing to choose at scoring time. No
decision above chose them. They bind as written unless a reviewer objects before the merge.

| Section | Rule |
| --- | --- |
| 3 | The per-qubit ladder's broadcast chip band is taken to log space and scored as that ladder scores its bands. |
| 4 | Until Burak agrees, the conditions on #60's fit bind this document (what it may score), not his fit. *Burak agreed on 2026-12-09 (review 6261909924).* |
| 5.2 | If no grid value reaches 80%, the largest is used and flagged. A fit pair where the re-centred band cannot be computed counts as not covered. |
| 5.2, 5.3 | The same `r_j` serves every band built from members, the as-built row included. |
| 5.5 | If a negative `c(t)` makes the lower edge exceed the upper, the band is the zero-width band at their midpoint. |
| 5.5, 8 | A conformal window needs at least 20 pairs; bootstrap blocks run over calendar days; the window is `t - 30 d < t' + H <= t` with `t' >= 2026-08-10` (these three were filled in while drafting Bengisu's proposals and adopted by the lead). |
| 6 | The resampling mechanics: `ceil(D / 3)` blocks, the first `D` days kept, each resample's statistic the sum of the row differences over the rows on the drawn days. The seed `SeedSequence(20261201)`, one child per component and horizon. |
| 7 | The null simulation's seed, `SeedSequence(1611201)`. |
| 8 | `Q_0.50 <= 0` is a failure cause. The 5% cap applies to the re-centred row at 24 h, in either component. |
| 12 | The amendment rule. |

## 3. The rows

**Test rows.** The `change` rows of `pairs.tsv`, at both horizons, exactly as committed. No row is selected and
none is dropped; a row where a band cannot be computed stays in (section 8). `all` rows are reported only for the
vacuity check (persistence README §2).

**Windows.** Counted by `window_counts.py` at `5828b4a2` (`window_counts.out.txt`), and, for states, from the
committed training set `docs/evidence/training-set/2026-10-17-e5688d2f.tsv`:

| Window | Definition | States (training set) | Change pairs, 24 h | Change pairs, 168 h |
| --- | --- | --- | --- | --- |
| Fit | states with `t < 2026-08-10`; pairs also need `t + H < 2026-08-10` | 423 | 328 | 352 (364 before the 12 straddling pairs are dropped) |
| Gradient rows | inside the fit window, `t < 2026-07-20` | 330 (423 - 93) | | |
| Early-stopping slice | inside the fit window, `2026-07-20 <= t < 2026-08-10`; no row in both | 93 | | |
| Calibration | pairs with `2026-08-10 <= t` and `t + H < 2026-09-01` | 95 | 69 | 59 |
| Test | pairs with `t >= 2026-09-01` | | 327 | 344 |

The pair counts are the same for gamma and lambda. The archive holds no file between 2026-08-07T03:21:59Z and 2026-08-10T14:02:35Z. The early-stopping slice therefore ends on
2026-08-07 in practice, and no fit pair at 24 h straddles 2026-08-10.

**The per-qubit ladder** (`docs/evidence/predictability/rows.tsv.gz`) is information only. The chip band is
broadcast to every qubit, taken to log space and scored as that ladder scores its bands (predictability README
§2, §2.1, lambda floor included). A row whose band has its lower edge at or below 0 after the conformal step
(section 5.5) has no logarithm. In this report only, it is scored as a failed row: for each qubit, the zero-width band
at that qubit's own value at `t`, counted under its own cause (section 8). **Expected loss, written before any number:** a qubit's gamma sits a median 26.6% from
the chip mean (persistence README §3.3), so a chip-wide band is expected to score worse than the per-qubit rolling
band.

## 4. Conditions on #60's fit

The row scores #60's first IT2 archive fit (ADR-014's trainer) with the Nie-Tan defuzzifier the engine uses. Before
any row is scored, the scoring run records:

- the fit's commit;
- the SHA-256 of its model file;
- that it meets each condition below.

A fit that fails a condition cannot be scored under this document; an amendment comes first.

1. **Fit rows only.** The fit uses only training-set states with `last_update_date < 2026-08-10`. No calibration or
   test row enters it in any form. The fit rows fall into two disjoint sets, and no row is in both:
   - **gradient rows**, `last_update_date < 2026-07-20`, the only rows the parameters are trained on;
   - **early-stopping rows**, `2026-07-20 <= last_update_date < 2026-08-10`.
2. **Early stopping** uses the early-stopping rows only, and never a gradient, calibration or test row. `time_split`
   at 2026-07-20 over the fit rows gives exactly this split. (`time_split(cut)` gives validation the rows at or after
   the cut, so a cut at 2026-09-01 would let test rows pick the stopping epoch; 7102611064.)
3. **Anything tuned on data** comes from gradient rows only. That covers the membership-function anchors (a quantile
   placement included), and the clamp box (Bengisu point 10, adopted on 2026-11-23). The early-stopping rows choose
   the stopping epoch and nothing else. (Lead, 2026-12-07, answering Burak's review 6157939424; until then this
   condition read "fit rows".)
4. **Inputs.** #60's three inputs (mean `T1`, mean `T2`, mean readout error) are unchanged (decision 3).

Conditions 1 to 3 were proposed to @BurakOztekin on 2026-12-01 (comment 7311315557) and are pending his agreement;
until he agrees, they bind this document, not his fit. If only a T1 fit arrives, the row waits for the IT2 fit. A
T1 fit at the same ref, scored with the weighted-average defuzzifier, is reported and does not decide.

*2026-12-11:* Burak accepted conditions 1 to 3 for #60's fit in his review 6261909924 of 2026-12-09: gradient
rows set the parameters and the components tuned on data, early-stopping rows choose only the stopping epoch, and
if the fit departs from these conditions this document is amended before scoring.

## 5. The bands

All bands are in target space, per component, and written relative to `y(t)`, the snapshot target at the row's
state time.

### 5.1 Members

For each state, `ensemble_for_state` (PR #167, `scripts/fuzzy_band_members.py`) builds `N = 32` members:

- member `k` sees `x_k = clip(x + r_j |x| z_k, lo, hi)`, where `x` is the state's own feature vector (PR-A1) and
  `(lo, hi)` is the fit's clamp box (section 4, condition 3), passed as `domain_box`, which `ensemble_for_state`
  requires since PR #167's `2c236210`; the physical-bound redraw comes before the clip;
- `member_targets` gives each member's `(gamma, lambda)`;
- `target_band(alpha = 0.10, method = "linear")` gives `Q_0.10` and `Q_0.90`, and the same method gives `Q_0.50`.

**Seeds.** The state at index `i` gets `numpy.random.SeedSequence(entropy=161, spawn_key=(i,))`, where `i` is its
position in the time-ordered list of distinct states at `5828b4a2` (`distinct_states`). Draws are independent
across states. The same seed is reused for every value of the `r` grid and for both components.

**Not File 03 Q3d's IT2 arm.** Q3d made the IT2 arm's members the four Karnik-Mendel corners. This row's members are
input-jitter members around the fitted IT2 model instead (decision 1). The jitter's scale is fitted (section 5.2);
it is not the footprint's scale.

### 5.2 The jitter scale `r_j`, one per component

For component `j`, `r_j` is the smallest value on the grid

`{0.0005, 0.001, 0.002, 0.005, 0.01, 0.02, 0.05, 0.1, 0.2, 0.5}`

at which the re-centred band of section 5.4, before the conformal step, covers at least 80% of the fit change pairs
at 24 h. If no grid value reaches 80%, the largest is used and flagged. A fit pair where the re-centred band cannot
be computed (section 8's causes) counts as not covered. The same `r_j` is used at 168 h and for every band built
from members. The fit pairs here are those of section 3's fit window, gradient and early-stopping rows alike: `r_j`
belongs to the band, not to #60's fit, so section 4's condition 3 does not govern it.

- **An amendment to File 03 Q2a**, which asked for one scalar per arm. On the untrained engine, gamma's and lambda's
  elasticity norms differed twelvefold (`||E_k||` 53.7 against 4.55; PR-A1 acceptance). One scalar would leave one
  component far from 80%.
- **Q3c's amendment to NFR-8 stands:** the fit uses fit rows only, test coverage is never used, and the fitted
  `r_j` ship with an NC row.

### 5.3 The as-built row (scored, does not decide)

`[Q_0.10, Q_0.90]` of the members, then the conformal step of section 5.5.

**Expected loss, written before any number.** The fitted engine maps the features at `t` to the target at `t`, so
this band sits near `y(t)`. Persistence README §3.2: "A fuzzy band that only modulates width around the current
point cannot beat the rolling band here." This row is expected to fail clause (i).

### 5.4 The re-centred row (decides)

- `m(t)` is the median of `y` over the distinct states with time in `(t - 30 d, t]`, with at least 5 of them: the
  bar's own window and minimum.
- Before the conformal step, the band is `[l, u] = [m Q_0.10 / Q_0.50, m Q_0.90 / Q_0.50]`. That is the members'
  relative spread around their own median, moved to the recent level.
- No parameter is fitted. The fuzzy model contributes the width only; the centre is the recent level.

### 5.5 The conformal step: rolling, relative

Conformalised quantile regression (Romano, Patterson and Candès 2019):

- **Score.** A resolved pair `(t', t' + H)` scores on its band before the conformal step, `[l', u']` (section 5.3
  or 5.4, by band): `s = max(l' - y, y - u') / y(t')`, where `y` is the value as of `t' + H`. No `c` enters a
  window pair's score, so `c(t)` rests only on pre-conformal bands and outcomes known at `t`, and the series needs no
  rule for its start. A window pair whose pre-conformal band cannot be computed is a failed pair (section 8).
- **`c(t)`.** At test time `t`, `c(t)` is the 80th percentile, `numpy.quantile(method="inverted_cdf")` (the rule of
  models 1 to 3), of the scores of the change pairs with:
  - `t - 30 d < t' + H <= t`, so the outcome is known at `t`;
  - `t' >= 2026-08-10`, so no pair rests on a fit state.

  Test pairs join as they resolve, and nothing unknown at `t` is used. The pairs are the script's own, so pairs
  straddling 2026-09-01 are absent.
- **The band** is `[l - c(t) y(t), u + c(t) y(t)]`. If `c(t) < 0` makes the lower edge exceed the upper, the band
  is the zero-width band at their midpoint. A lower edge at or below 0 is kept: the score in target space needs no
  logarithm. The per-qubit report's rule for it is in section 3.
- **Minimum.** A window with fewer than 20 pairs makes the row being banded a failed row (section 8). The minimum
  applies to that row only, never to a pair inside a window.
- At the first test row the window is exactly the calibration window: 69 pairs at 24 h, 59 at
  168 h. Over the test rows its size runs from 69 to 211 at 24 h (median 157), and
  from 59 to 218 at 168 h (median 138).
- There is one `c(t)` series per band, component and horizon.
- **Why rolling.** Persistence README §3.1 item 1 found that a single scale, fitted once and frozen, was
  mis-calibrated by 20 to 40% within two months, and the bar rolls. The cost is split-conformal's finite-sample
  guarantee, so coverage is reported as measured.

### 5.6 The comparison bands

| Band | Definition | Role |
| --- | --- | --- |
| Bar | `[Q_0.10, Q_0.90]` of `y` over the distinct states in `(t - 30 d, t]`, at least 5, by `numpy.quantile`'s default `linear`. Recomputed in this run with `measure_persistence_band.py`'s definition at `5828b4a2`. NC-080 and NC-081 are not used as the bar. | the bar |
| Ablation | the re-centred band with zero member spread, `l = u = m(t)`, then the same conformal step, so the score is `|y - m| / y(t')` | null (section 7) |
| Climatology | `[Q_0.10, Q_0.90]` (`linear`) of `y` over the distinct states before 2026-08-10, the same for every row | null (section 7) |
| Zero-width | `[y(t), y(t)]` | vacuity check; the failed-row band (section 8) |

## 6. Score and decision rule

**Score.** Per row, `IS = [(u - l) + 10 (l - y) 1[y < l] + 10 (y - u) 1[y > u]] / y(t)`, with `y` the value as of
`t + H`. Bands are compared by their means over the same test change rows.

**Deciding comparisons.** The re-centred row against the bar, on `pairs.tsv`, at 24 h, for gamma and for lambda.
Each comparison must pass both clauses:

- **(i) Size.** `R = mean IS_fuzzy / mean IS_bar <= 0.90`.
- **(ii) Noise.** The 90% interval of the mean paired difference `IS_fuzzy - IS_bar` lies wholly below 0.

**The interval.**

- **Days.** The test days run from the first to the last calendar day holding a test row: 52 days at
  24 h, 51 of them with rows.
- **Blocks.** Blocks are 3 consecutive days, read circularly. Each resample draws `ceil(D / 3)` blocks uniformly and
  keeps the first `D` days.
- **Each resample's statistic** is the sum of the row differences on the drawn days divided by the number of rows
  on them; a day without rows adds nothing.
- **Interval and seed.** There are 2,000 resamples, from `numpy.random.SeedSequence(20261201)`, one child per
  component and horizon. The interval runs from the 5th to the 95th percentile.
- **Sensitivity.** 1-day and 7-day blocks are reported and do not decide. At 168 h the blocks are 7 days.

**What follows.**

- **All four clause checks pass** (two clauses, two components) **and** no more than 5% of the re-centred row's
  test change rows at 24 h fail, in either component (section 8): the fuzzy band beats the bar, and the article's
  drift claim stands.
- **Otherwise:** the drift claim is withdrawn, and the fuzzy contribution is framed as interpretability and the IT2
  footprint (#161's draft, item 2).
- **Framing rule, not a gate.** For each component, if the ablation's mean score is not above the fuzzy row's, the
  article credits any win to the centring, not to the fuzzy width, and says so.
- **L4 is reached either way** once the row is registered (section 1).

## 7. The null table (protocol now, values later)

As in #125 §3.8: this section fixes the protocol, and the values come later. A script, `null_values.py` in the
evidence folder, is committed after this document and run once, and its output is committed beside it, before the
scoring run. Null values change nothing by themselves; they are what the rule is read against.

| Threshold | Null | Value from |
| --- | --- | --- |
| (ii), the interval below 0 | the two bands equally good: the row differences have mean 0 | **Simulation, as #125 §3.8 A1.** Row differences are `D = u_day + e_row`, with mean 0. `u_day` is an AR(1) series over the test calendar days, with lag-1 correlation `phi` in {0, 0.5} and day share `rho` of the variance in {0, 0.3, 0.7}. Rows per day are the test period's own at 24 h (`pairs.tsv`). Each case runs 2,000 times, each with 2,000 resamples, at 3-day blocks (1 and 7 as sensitivity), seeded from `SeedSequence(1611201)`, one child per case. Reported: the share of runs whose 90% interval lies wholly below 0 (nominal 5%), with its Monte Carlo standard error. That share `p` is one component's rate. For two components, the joint rate lies between `max(0, 2p - 1)` and `p` (the Fréchet bounds), whatever their dependence; for `p < 1/2` the lower bound is 0. It equals `p²` if the two outcomes are independent, is at least `p²` if they are non-negatively correlated, and equals `p` if they are identical. The simulation does not model that dependence, so the joint rate is reported as these bounds, with the named cases beside them. |
| (i), `R <= 0.90` | the ablation (section 5.6): re-centring with no fuzzy width | the scoring run |
| (i), `R <= 0.90` | the climatology band: a band that knows nothing about `t` | the scoring run |
| row definition | the zero-width band | the scoring run. Its coverage on change rows must be exactly 0 at each horizon, or the run stops (L-009, L-026). |

## 8. Rows where a band cannot be computed

The causes:

- a missing feature;
- every firing zero;
- a non-finite member value (the #159 underflow band);
- `Q_0.50 <= 0`;
- `m(t)` or the bar's window with fewer than 5 states;
- a conformal window with fewer than 20 pairs, for the row being banded only (section 5.5);
- in the per-qubit report only, a lower edge at or below 0 after the conformal step (section 3). This cause is
  counted in that report and does not enter the 5% cap below.

Such a row stays in every mean. The failed band is replaced by the zero-width band at `y(t)`, which always misses
a change row and pays `10 |y(t + H) / y(t) - 1|`. The rule holds for every band, the bar included. A pair inside a
conformal window fails only when its band before the conformal step cannot be computed, on the causes above other
than the last two. It then scores `|y - y(t')| / y(t')`, the zero-width band's score.

Failures are counted by cause, per band, component and horizon. If more than 5% of the re-centred row's test change
rows fail at 24 h, in either component, the rule fails whatever `R` is. On 2026-10-23 the bar's script scored every
test change row at this ref (`n` = 327 and 344 in `results.tsv`).

## 9. Reported beside the decision

- For every band (as-built, re-centred, ablation, climatology, bar, zero-width), at both horizons and for both
  components: the number of rows, coverage, mean width and mean interval score.
- **The scale each band needed, beside the one it had** (persistence README §3.4). For each conformalised band, the
  single `c` that gives 80% coverage on the test change rows, beside the minimum, median and maximum of `c(t)`. For
  the members, `r_j` and the raw coverage at every grid value.
- The conformal window's size per row: minimum and median.
- The 1-day and 7-day bootstrap intervals.
- Failed rows by cause.
- The T1 fit's rows, if a T1 fit exists at the same ref.
- The per-qubit ladder's broadcast chip band (information only).
- The `all` rows (information only).

## 10. How the run is made

- **The scoring script** lives in `docs/evidence/fuzzy-band-ladder/`, after its own plan record, tests that fail
  before it, and a mutation check, as the house process requires. It is committed before any output.
- **Pinned inputs.** It uses the project's pinned interpreter, `calibration-data` @ `5828b4a2`, and the fit's commit
  and model SHA-256.
- **Checks before scoring:**
  - the distinct-state count equals the state index at the ref;
  - the counts equal `window_counts.out.txt`'s;
  - the zero-width band covers exactly 0 of the change rows.
- **Where it runs.** The canonical run is Burak's desktop; a laptop run is provisional.
- **Registration.** One NC row per conclusion, allocated at merge. With them, L4 is marked on the board.

## 11. What is still open

- Burak's agreement to the conditions of section 4. If his fit uses other windows, this document is amended before
  the scoring run. *Given on 2026-12-09 (review 6261909924).*
- `null_values.py` and its output (section 7).
- The scoring script, with its plan record.
- #60's first IT2 archive fit.
- Refreshing NC-080 and NC-081 at a later `calibration-data` ref is separate work. It does not change the bar here,
  which is recomputed at `5828b4a2`.

## 12. Amendments

After the merge, a change is a dated amendment appended to this section. It says what it changes and why, and it is
merged before the scoring run produces its first output. Once any fuzzy number exists, an amendment may only add
reported quantities. If the decision rule itself is changed, the result is reported under both the rule as written
here and the amended one.

## 13. Related

- #161 and its comments 7037945584, 7102611064, 7302978214 and 7311315557; #60; #64; PR #163; PR #167.
- `docs/evidence/persistence-band/README.md` §2, §2.1, §3.1, §3.2, §3.3, §3.4 and §4.
- `docs/evidence/predictability/README.md` §2 and §2.1.
- `docs/roadmap/2026-10-24-issue-125-preregistration.md` §3.8.
- `docs/findings/2026-10-23-adr-015-what-an-interval-needs.md` (File 03 Q2a, Q3c, Q3d).
- `docs/roadmap/2026-10-23-phase-4-plan.md`.
