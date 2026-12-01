# 2026-12-01: issue-161-preregistration

**Plan, written before the documents it describes.** Results are appended below. Decisions by @mertefesensoy (lead)
on 2026-12-01, adopting @bengisucvd's proposals on #161 (comment 7311315557); the commits are Mert's, with Bengisu
as co-author.

## Problem / Motivation

#161 is gate L4: the ladder's fuzzy-band row, scored on the change rows the non-fuzzy rungs were scored on. Its
protocol item 1 asks for a pre-registration commit, with no fuzzy number in it, before any fuzzy row is scored. The
pieces exist but are spread over five places:

- the draft protocol in #161's body;
- Bengisu's eleven points (comment 7037945584);
- Mert's decisions of 2026-11-23 (comment 7102611064), corrected on 2026-12-01 (comment 7302978214);
- Bengisu's proposals of 2026-12-01 (comment 7311315557);
- the lead's answers of 2026-12-01 in this session, on what the proposals left to him.

A scoring script cannot be held to five comments. This change writes them into one document, so that the script,
the null-value script and the fit they wait on (#60, Burak's) are each checked against a single text.

**What does not exist yet.** #60's first archive fit, so no fuzzy band can be computed today, and none is. The
pre-registration therefore states conditions on that fit as well as rules for scoring it.

## What changes (planned)

| File | Change |
| --- | --- |
| `docs/implementations/2026-12-01-issue-161-preregistration.md` | This record: the plan, then the results. |
| `docs/evidence/fuzzy-band-ladder/window_counts.py` (new) | Counts the rows each window holds at `calibration-data` @ `5828b4a2`. Counts only: no band, no score, no fitted model. Committed before its output. |
| `docs/evidence/fuzzy-band-ladder/window_counts.out.txt` (new) | Its output. |
| `docs/evidence/fuzzy-band-ladder/README.md` (new) | What the folder holds now, and what it will hold after the scoring run. |
| `docs/roadmap/2026-12-01-issue-161-preregistration.md` (new) | The pre-registration. |

Not changed: anything under `src/`, `scripts/` or `tests/`, including PR #167's `scripts/fuzzy_band_members.py`. No
NC row and no ADR: identifiers are allocated at merge, and this change makes no numerical claim beyond row counts.

## Implementation approach

Two documents and one counting script.

- **The pre-registration** follows #125's (`docs/roadmap/2026-10-24-issue-125-preregistration.md`):
  - a table of what is fixed, each row with its source;
  - the rows, the bands, the score, the decision rule and the null table's protocol;
  - the rule for rows where a band cannot be computed;
  - the conditions on #60's fit;
  - what is reported beside the decision;
  - what is still open, and the amendment rule.
- **The counting script** imports the pairing of `docs/evidence/persistence-band/measure_persistence_band.py`, so there
  is one definition of a pair. Every count the pre-registration cites comes from one of three files:
  - this script's output;
  - `docs/evidence/persistence-band/pairs.tsv`;
  - the committed training set `docs/evidence/training-set/2026-10-17-e5688d2f.tsv`.

  The script cross-checks its test counts against `pairs.tsv` and stops on a mismatch.

## Mathematical / Statistical details

Notation: `y(t)` is the snapshot target (gamma or lambda) at state time `t`. `H` is the horizon (24 h or 168 h). A
pair is `(t, t + H)`, with the value at `t + H` taken as of that time, as in persistence README §2.1. Bands are
written relative to `y(t)`.

- **Interval score** at `alpha = 0.2` (Gneiting and Raftery 2007, eq. 43), divided by `y(t)`:
  `IS = (u - l) + 10 (l - y) 1[y < l] + 10 (y - u) 1[y > u]`.
- **Member band.** `N = 32` members are drawn at `x_k = x + r |x| z_k` (PR-A1). `Q_p` is the `p` quantile of the
  members' predicted component under `numpy.quantile(method="linear")`.
- **Re-centred band before the conformal step:** `[m Q_0.10 / Q_0.50, m Q_0.90 / Q_0.50]`. Here `m` is the median of
  `y` over the distinct states in the trailing 30 days, with at least 5 states.
- **Rolling conformal step** (conformalised quantile regression, Romano, Patterson and Candès 2019):
  - the score of a resolved pair is `s = max(l - y, y - u) / y(t)`;
  - `c(t)` is the `inverted_cdf` 80th percentile of `s` over the change pairs with `t - 30 d < t' + H <= t` and
    `t' >= 2026-08-10`, with at least 20 of them;
  - the band is `[l - c(t) y(t), u + c(t) y(t)]`.
- **Jitter scale, per component:** `r_j` is the smallest value on the grid `{0.0005, 0.001, 0.002, 0.005, 0.01,
  0.02, 0.05, 0.1, 0.2, 0.5}` at which the re-centred band, before the conformal step, covers at least 80% of the fit
  change pairs at 24 h (`t + H < 2026-08-10`).
- **The rule** applies at 24 h, to gamma and lambda, and both must pass:
  - `R = mean IS_fuzzy / mean IS_bar <= 0.90`;
  - the 90% interval of the mean paired difference `IS_fuzzy - IS_bar` lies wholly below 0. It comes from a circular
    block bootstrap over consecutive UTC calendar days, in 3-day blocks, with 2,000 resamples.

## Design decisions

| Item | Decided | Alternatives considered | Source |
| --- | --- | --- | --- |
| What L4 is | The row scored and registered, whatever the result; the rule decides the drift claim | L4 reached only if the rule passes | Phase-4 plan ("the ladder table with the fuzzy band's row, registered"); lead, 2026-12-01 |
| Bengisu's proposals | Adopted as posted, including three details filled in while drafting them: the 20-pair minimum, calendar-day blocks, the window definition | Re-checking the three details with her first | Lead, 2026-12-01 |
| Which fit | #60's first IT2 archive fit, Nie-Tan, decides; a T1 fit at the same ref is reported only; if only T1 arrives the row waits | IT2 only; whichever fit comes first | Lead, 2026-12-01 |
| Re-centred row | Median of the bar's 30-day window as centre, the members' relative spread as width, no fitted parameter | Additive width; a shrinkage centre with a fitted `kappa` | Lead, 2026-12-01 |
| Jitter scale | One `r` per component, each fitted to 80% raw coverage on fit pairs. **Amends File 03 Q2a's "one scalar per arm"**, because gamma's and lambda's elasticity norms differed twelvefold on the untrained engine (`||E_k||` 53.7 against 4.55, `docs/evidence/issue-64-pr-a1-acceptance/acceptance_run.amended.out.txt`) | One `r` with both components at 80%; one `r` fitted on gamma | Lead, 2026-12-01 |
| Members, seeds, quantile method | `N = 32`. Per-state `SeedSequence` with root entropy 161 and the state's time-order index as spawn key, reused across the `r` grid and both components. Member quantiles `linear`, the bar's own method | `N = 64`; `inverted_cdf` member quantiles | Lead, 2026-12-01 |
| Co-author | Bengisu on every commit | Citing her comment only | Lead, 2026-12-01 |

## Verification (criteria, fixed before the documents)

1. **No fuzzy number.** The pre-registration and the evidence folder contain no figure computed from a fitted
   fuzzy model, from an ensemble's members, or from any band on archive rows. Its numbers are:
   - protocol constants;
   - row counts from the three files named above;
   - figures already committed elsewhere, cited with their source.
2. **The counts reproduce.** `window_counts.py` is run twice at the same commit, and the two outputs are
   byte-identical. Its test counts equal `pairs.tsv`'s (327 at 24 h, 344 at 168 h), or it stops.
3. **Every rule has a source.** Each row of the pre-registration's fixed-items table names a comment id, this
   record, or a committed document.
4. **The script before its output.** `window_counts.py` is committed in a commit that contains no output.
5. **Gates.** `ruff check`, `ruff format --check`, `mypy --strict` and `check_ids.py` are clean, and `pytest tests/`
   passes on the head. No test is added, so NC-021 is unchanged.
6. **#161 stays open.** No commit subject or PR text puts a closing keyword next to #161.

## Results, 2026-12-01 (laptop, provisional)

The laptop's pinned environment: Python 3.12.10, numpy 2.4.4. The commits, each with Bengisu as co-author:

| Commit | What it holds |
| --- | --- |
| `4bf0bdec` | This plan. |
| `8d8817cc` | `window_counts.py`, with no output. |
| `9dce51ec` | Its output and the folder's README. |
| `a979a413` | The pre-registration. |

| # | Result |
| --- | --- |
| 1 | **Holds.** Every figure in the pre-registration falls into one of three kinds: a protocol constant (`alpha`, the 0.90 margin, the `r` grid, the null simulation's parameters, the seeds, window lengths and minimums); a row count from `window_counts.out.txt`, `pairs.tsv` or the training set; or a figure already committed elsewhere, cited with its source (26.6% from persistence README §3.3; `||E_k||` 53.7 and 4.55 from PR-A1's acceptance output). None was computed from a fuzzy model or a member ensemble. |
| 2 | **Holds.** Two runs of `window_counts.py` at `8d8817cc` printed the same bytes. The test change pairs are 327 at 24 h and 344 at 168 h, equal to `pairs.tsv`'s. The calibration window holds 69 and 59 change pairs. 12 fit pairs straddle 2026-08-10 at 168 h, and none at 24 h. No rolling window falls below 20 pairs: the minimum is 69 at 24 h and 59 at 168 h. |
| 3 | **Holds for section 2's table, which is what was checked.** Each of its rows names a comment, the phase-4 plan, a README section, or the lead's decisions recorded here. Rules elsewhere in the document that no decision chose, written while drafting, are listed in its section 2.1 (added after `a979a413`) as open to review. |
| 4 | **Holds.** `8d8817cc` adds the script alone; its output is in `9dce51ec`. |
| 5 | **Holds.** In a clean clone at `a979a413`: `ruff check`, `ruff format --check` (150 files), `mypy --strict` (51 source files) and `check_ids.py` are clean. `pytest tests/` gives 1,439 passed, `main`'s count, since no test is added (`gates.txt`). |
| 6 | **Holds.** No commit subject or body puts a closing keyword before `#161`. |

**One point beyond the plan.** The plan fits `r_j` on the re-centred band and names no other use. The
pre-registration also uses the same `r_j` for the as-built row, so one fit per component serves every band built
from members. It also adds `gates.txt` to the evidence folder, beside the planned files. Nothing else departs from
the plan.

**Added after the gates ran.** Section 2.1 of the pre-registration lists the rules written while drafting, and
section 5.2 gains one: a fit pair where the band cannot be computed counts as not covered. Both changes are text in
the document; no script or count changed.

**Not done here.**

- Burak's agreement to the conditions on #60's fit (pre-registration section 4).
- `null_values.py` and its output.
- The scoring script, with its plan.
- #60's fit.

## Related docs

#161 and its comments 7037945584, 7102611064, 7302978214, 7311315557; PR #167
(`docs/implementations/2026-11-25-member-target-band.md`); `docs/evidence/persistence-band/README.md` §2, §2.1, §3.1,
§3.2, §3.4, §4; `docs/evidence/predictability/README.md` §2, §2.1; `docs/roadmap/2026-10-24-issue-125-preregistration.md`
§3.8; `docs/findings/2026-10-23-adr-015-what-an-interval-needs.md` (File 03 Q2a, Q3c, Q3d); `docs/roadmap/2026-10-23-phase-4-plan.md`
(lane 2 item 6, gate L4); #60, #64, PR #163.
