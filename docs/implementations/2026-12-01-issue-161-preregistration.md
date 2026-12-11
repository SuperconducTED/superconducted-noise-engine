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

## 2026-12-07: answering @BurakOztekin's review 6157939424 (plan, before the edits)

**Plan, written before the edits it describes.** Results are appended below it. The decisions are by
@mertefesensoy (lead) on 2026-12-07.

### Problem

Burak's review of `2db05dc2` (2026-12-02, CHANGES_REQUESTED) asks for five clarifications before the merge. One more
gap was found while reading it.

| # | Section | Finding | Kind |
| --- | --- | --- | --- |
| B1 | 4 | The text does not rule out the same rows serving both the gradient and early stopping. It should say that the gradient rows are before 2026-07-20, the early-stopping rows are from 2026-07-20 to 2026-08-10, and the two sets are disjoint. | a rule left implicit |
| B2 | 5.5, 8 | A conformal window with fewer than 20 pairs is a failure cause, and a failed pair scores as the zero-width band. The first calibration pairs have fewer than 20 pairs behind them. So it is unclear whether a window pair scores on its raw band or on the fallback. One rule is needed for the start and for the window pairs. | an ambiguity |
| B3 | 3, 5.5 | The conformal step can push the lower edge to 0 or below, where the per-qubit report's logarithm is undefined. | a rule missing |
| B4 | 7 | `p²` is the joint rate under independence and `p` under identical outcomes, but `p²` is not a general lower bound. | a wrong statement |
| B5 | 6, 8 | Section 6 calls the four clause checks sufficient. Section 8 fails the rule when more than 5% of rows fail. Section 6's conclusion must carry that condition too. | an inconsistency |
| M1 | 5.1 | `x_k = x + r_j \|x\| z_k` leaves out the clip to the fit's clamp box. `ensemble_for_state` requires that clip since PR #167's `2c236210` (`domain_box`). | text behind the code |

Burak also wrote that he accepts the proposed dates for #60's fit in principle, and will finish his reading of
section 4 once B1 is clarified.

### Lead's decisions, 2026-12-07

| Item | Decided | Alternatives considered |
| --- | --- | --- |
| B1: which rows tune the fit | The fit rows split into **gradient rows** (`t < 2026-07-20`) and **early-stopping rows** (`2026-07-20 <= t < 2026-08-10`), with no row in both. The membership-function anchors and the clamp box come from gradient rows only. The early-stopping rows only choose the stopping epoch. | Tuning on the whole fit window, with only the gradient and stopping rows disjoint. Rejected: the stopping slice would then inform the model it validates. |
| B2: what a window pair scores on | Every pair in a conformal window scores on its band **before** the conformal step (sections 5.3 and 5.4), as conformalised quantile regression does. The 20-pair minimum applies to the row being banded, never to a window pair. A window pair fails only when its pre-conformal band cannot be computed (section 8's other causes), and then scores `\|y - y(t')\| / y(t')`. | A window pair scoring on its own conformalised band, with a start-up rule. Rejected: it is recursive and not the method cited. |
| B3: a lower edge at or below 0 | In the per-qubit report only, such a row is scored as failed: the zero-width band at `y(t)`, counted under its own cause. The deciding comparison is in target space, where the band is valid and is scored as it stands. | Excluding the row and printing the count (the lambda floor's way); flooring the edge at the 5th percentile of training-period values. Rejected: the lambda floor excludes on the target, the same for every band. Excluding on one band's edge differs by band and can flatter that band. The floor would need a new gamma floor. |

B4, B5 and M1 are corrections with one right answer and need no decision.

### What changes (planned)

| File | Change |
| --- | --- |
| `docs/roadmap/2026-12-01-issue-161-preregistration.md` | Section 2 gains three rows citing this section. Section 3's windows table splits the fit row into gradient and early-stopping rows. Section 3's per-qubit paragraph gains B3's rule. Section 4's conditions 1 to 3 state B1. Section 5.1 states the clip (M1). Section 5.5 states B2 and points to B3. Section 6's conclusion carries the 5% condition (B5). Section 7's last sentence is replaced (B4). Section 8 states B2 and B3's causes. |
| this file | This plan, then its results. |

Not changed: any script, test, count or output. The record's 2026-12-01 sections above stay as written.

### Mathematical details

- **B4, the joint rate.** Let `A` and `B` be the events that the 90% interval lies wholly below 0 for gamma and for
  lambda under the null, with `P(A) = P(B) = p` (one simulated share serves both). Then
  `max(0, 2p - 1) <= P(A and B) <= p` (the Fréchet bounds), whatever the dependence. For `p < 1/2` the lower bound is
  0. `P(A and B) = p²` when `A` and `B` are independent. `P(A and B) >= p²` exactly when the two indicators have
  non-negative covariance, since `Cov(1_A, 1_B) = P(A and B) - p²`. `P(A and B) = p` when the outcomes are
  identical. The simulation does not model how the components depend, so the joint rate is reported as the bounds,
  with the two named cases beside them.
- **B1's count.** The fit window holds 423 states and the early-stopping slice 93. The slice lies inside the window,
  so the gradient rows hold `423 - 93 = 330` states. This is a subtraction of two committed counts, not a new count.
- **B2.** For a window pair `(t', t' + H)` with pre-conformal band `[l', u']`, the score is
  `s = max(l' - y, y - u') / y(t')`. No `c` enters it, so `c(t)` depends only on pre-conformal bands and outcomes known
  at `t`, and the series needs no start.

### Verification (criteria, fixed before the edits)

1. **One-to-one.** Each of B1 to B5 and M1 has a text change in the sections the table names, and nowhere else is
   left contradicting it. A search for `fit rows`, `20 pairs`, `r_j |x|`, `square`, `four clause`, `lower edge` and
   `log space` in the pre-registration and the evidence README shows each hit either changed or still right.
2. **No fuzzy number.** The only new figure is 330, from the subtraction above. Every other figure is a protocol
   constant or was already in the document.
3. **The math holds.** B4's bounds and cases are stated as above.
4. **Gates.** `ruff check`, `ruff format --check`, `mypy --strict` and `check_ids.py` are clean on the head. No code
   changes, so `pytest` is not re-run and NC-021 is unchanged.
5. **#161 stays open.** No commit subject or PR text puts a closing keyword next to #161.

### Results, 2026-12-07 (laptop)

| Commit | What it holds |
| --- | --- |
| `91ae432d` | This plan. |
| `b57b6fea` | The edits to the pre-registration. |

| # | Result |
| --- | --- |
| 1 | **Holds.** B1: section 2's windows row and new "what tunes the fit" row, section 3's windows table (gradient rows and early-stopping slice, disjoint), section 4's conditions 1 to 3. B2: section 2's new row, section 5.5's score and minimum, section 8's causes and closing paragraph. B3: section 2's new row, section 3's per-qubit paragraph, section 5.5's band bullet, section 8's new cause (outside the 5% cap). B4: section 7's last sentence. B5: section 6's conclusion. M1: section 5.1's member bullet. The search hits left unchanged are still right: section 2.1's 20-pair and lower-edge rows, section 2's jitter row, and section 5.2's "fit pairs" and "fit rows", which are about `r_j`'s own fit. |
| 2 | **Holds.** The only new figure is 330, written as `423 - 93` in section 3's table. |
| 3 | **Holds.** Section 7 states the Fréchet bounds `max(0, 2p - 1)` and `p`, and the three named cases, as in the plan. |
| 4 | **Holds.** At `b57b6fea`, with the laptop's pinned environment: `ruff check` clean, `ruff format --check` 150 files formatted, `mypy --strict` no issues in 51 source files, `check_ids.py` no duplicate or colliding identifiers. No code changed since `a979a413`'s gates, so `pytest` was not re-run. |
| 5 | **Holds.** Both commit subjects put no closing keyword before `#161`. |

**One point beyond the plan.** Section 5.2 gains one sentence. Its fit pairs are the whole fit window, gradient and
early-stopping rows alike, because `r_j` belongs to the band, not to #60's fit, and section 4's condition 3 does not
govern it. Without that sentence, a reader could take condition 3's "anything tuned on data" to cover `r_j`. The
sentence states what section 5.2 already meant and changes no rule.

**Not done here.** Burak's re-review and his agreement to section 4; `null_values.py`; the scoring script; #60's fit.

## 2026-12-11: the lead's decisions in Bengisu's place, and Burak's agreement (plan, before the edits)

### Problem

PR #168 asks two things of reviewers before the merge. Burak answered his on 2026-12-09: review 6261909924 approves
`0c2b7961` and accepts section 4's conditions for #60's fit. Its words: gradient rows set the parameters and the
components tuned on data, early-stopping rows choose only the stopping epoch, and if the fit departs from these
conditions the pre-registration is amended before scoring. The document still calls that agreement pending (sections
2.1, 4 and 11).

Bengisu's items are open: whether her proposals are transcribed correctly; her agreement to section 5.2's amendment of
File 03 Q2a, which changes a decision of hers; the rules of section 2.1, which bind unless a reviewer objects; and the
reading of "L4 geçmez" as "the rule fails". Bengisu is unavailable before the merge, and the freeze of #125 is near.

### Lead's decisions, 2026-12-11

The lead decides Bengisu's items in her place, so that the merge does not wait on her:

- her proposals (comment 7311315557) are taken as transcribed;
- section 5.2's amendment of File 03 Q2a stands: one `r` per component, not one scalar per arm;
- section 2.1's rules bind as written;
- "L4 geçmez" is read as "the rule fails", as section 2 already records.

Her objection, if she has one when she reads this, goes through an amendment to this pre-registration, before scoring.
PR #167, which section 5.1 names, merged on 2026-12-05, so that note in the PR body no longer applies.

**Co-authorship.** Every earlier commit on this branch carries Bengisu as co-author, under the PR's rule. The commits
of this section do not, because they record a decision made without her.

### What changes (planned)

`docs/roadmap/2026-12-01-issue-161-preregistration.md`, by additions only:

1. Section 2's table gains a row for these decisions.
2. Section 2.1's row on section 4 gains a note that Burak agreed on 2026-12-09.
3. Section 4 gains a dated note after "pending his agreement", quoting what he accepted.
4. Section 11's first item gains a note that the agreement was given.

No rule, number, script or output changes.

### Verification (criteria, fixed before the edits)

1. The only lines `git diff` removes from the pre-registration are the two table rows and the one list item that
   gain a note, and each comes back with its old text intact.
2. `scripts/check_ids.py` is clean, and no file outside the two documents changes.

### Results, 2026-12-11

1. **Holds.** `git diff` removes two lines from the pre-registration: section 2.1's row on section 4, and the last line
   of section 11's first item. Each comes back with its old text intact and a dated note after it. Section 2's table
   gains its row without losing one, so the criterion's "two table rows" counted one too many. Section 4's note is
   four added lines (a blank line and three of text) with nothing removed; the file gains seven lines in all.
2. **Holds.** `scripts/check_ids.py` reports no duplicate or colliding identifier; only the two documents change.

## Related docs

#161 and its comments 7037945584, 7102611064, 7302978214, 7311315557; PR #167
(`docs/implementations/2026-11-25-member-target-band.md`); `docs/evidence/persistence-band/README.md` §2, §2.1, §3.1,
§3.2, §3.4, §4; `docs/evidence/predictability/README.md` §2, §2.1; `docs/roadmap/2026-10-24-issue-125-preregistration.md`
§3.8; `docs/findings/2026-10-23-adr-015-what-an-interval-needs.md` (File 03 Q2a, Q3c, Q3d); `docs/roadmap/2026-10-23-phase-4-plan.md`
(lane 2 item 6, gate L4); #60, #64, PR #163.
