# Architecture Decision Record (ADR) Ledger

We use a lightweight ADR convention here: ID, status, context, decision,
consequences. New decisions should be appended at the bottom and
referenced from the relevant code via comments and from the relevant
docs (especially `docs/architecture.md`).

**Statuses**: Accepted (locked, do not revisit), Open (in flux), Deferred
(known to be needed, not yet decided), Superseded (replaced by a later
ADR — link to its successor).

An ADR that settles one half of a question while leaving another half in
flux carries a **split status** naming both halves (see ADR-021), and
splits its decision text into a `**Decision (Accepted)**` part and a
`**Decision (Open)**` part so the locked half is unambiguous.

Some ADRs are authored as standalone files under `docs/decisions/drafts/`
before landing here. **This ledger is canonical.** A draft that has been
promoted stays in `drafts/` as the authoring record, and the promoted
entry says so. An ID that appears only in `drafts/` has not been decided
and must not be cited elsewhere as though it carried a status.

---

## ADR-001 — TSK over Mamdani

**Status**: Accepted.

**Context**: Two leading fuzzy-system architectures are TSK
(Takagi-Sugeno-Kang) with linear consequents and Mamdani with linguistic
output sets. ANFIS-style training is well-established for TSK and works
poorly for Mamdani.

**Decision**: TSK with first-order (linear) consequents, weighted-average
defuzzification (T1) or Nie-Tan closed-form (IT2). Mamdani is explicitly
out of scope.

**Consequences**: ANFIS hybrid recursive-LSE + SGD trainer is feasible
in NumPy/SciPy. No discrete output universe to maintain. Advisor
sign-off obtained.

---

## ADR-002 — Aer Factory/Ensemble pattern; no per-shot hook

**Status**: Accepted.

**Context**: Qiskit Aer's `NoiseModel.to_dict()` is called once at
submission and the C++ controller takes over. There is no callback for
per-shot Python re-entry.

**Decision**: Realize epistemic uncertainty at ensemble-construction
time. Build N distinct `FuzzyNoiseModel` instances and run AerSimulator
once per member. The Factory class is `FuzzyNoiseModelEnsemble`.

**Consequences**: Per-shot stochasticity comes from Aer's C++ engine;
fuzzy / epistemic uncertainty appears across ensemble members. Any
design that proposes per-shot Python regeneration of noise channels is
rejected on sight.

---

## ADR-003 — `qiskit-ibm-runtime` only

**Status**: Accepted.

**Context**: IBM has deprecated `qiskit-ibmq-provider` and
`qiskit-ibm-provider` in favor of `qiskit-ibm-runtime`. Mixing
deprecated SDKs invites authentication and channel-mismatch bugs.

**Decision**: Use only `qiskit-ibm-runtime`. The default channel is
`ibm_quantum_platform`; the legacy `ibm_quantum` channel is supported
as an explicit override for historical-property access tiers that
require it.

**Consequences**: Single auth flow; predictable failure modes. Future
SDK migrations are straightforward.

---

## ADR-004 — `src/` layout, hatchling, MIT

**Status**: Accepted.

**Context**: Need a dependable Python packaging story for a research
codebase that will eventually be public.

**Decision**: Standard `src/` layout, `pyproject.toml` (PEP 621) with
`hatchling` build backend, MIT license. `requirements.txt` /
`requirements-dev.txt` provide pinned development environments. No
Poetry, PDM, conda, or Docker.

**Consequences**: `pip install -e .` works on any modern Python
toolchain. Reproducible developer environments via the requirements
files; loose abstract deps in `pyproject.toml` for downstream consumers.

---

## ADR-005 — Hand-written ANFIS in NumPy/SciPy

**Status**: Accepted.

**Context**: PyTorch / TensorFlow / JAX would each pull in a heavy
dependency tree, and TSK/ANFIS training is a small bespoke algorithm
where the math is the point. The team also has limited bandwidth to
maintain a deep-learning toolchain.

**Decision**: Implement the trainer in NumPy + SciPy. No ML frameworks.

**Consequences**: Lighter deps. The trainer code itself becomes part of
the contribution rather than a thin wrapper.

---

## ADR-006 — Membership function shape

**Status**: Accepted.

**Context**: Gaussian and triangular MFs are baseline; trapezoidal is
common for plateau-with-uncertain-edges. The advisor recommended a
tanh-based shape for first-priority empirical testing.

**Decision**: Bootstrap ships the T1 shapes Gaussian,
triangular, trapezoidal, and `TanhMF`, plus `IntervalGaussianMF`,
`TanhSigmoidMF`, and `TanhBellMF`. Empirical-winner selection among these shapes is handed off to ADR-019 (MF-shape ablation).

**Consequences**: All shapes are interchangeable behind
`MembershipFunction`. The trainer (when written) operates on the flat
parameter vector.

> Revisited · 2026-05-25 · Tanh slope positivity is governed by ADR-018, which is Accepted in the ledger.

> See ADR-018 for the slope-positivity convention that extends this
> decision for `TanhSigmoidMF` and `TanhBellMF`.
> See ADR-023 for the output-range convention and `TanhMF`'s floor
> exemption. The 2026-05-25 revisit note removed by PR #26 had two
> halves: the slope half is governed by ADR-018 as the line above says,
> and the clip half is resolved in ADR-023.

> Editorial · 2026-08-26 · The decision label here was normalized to
> **Decision** to match this entry's Accepted (locked) status; it had
> carried the provisional form reserved for Open and Deferred entries.
> The decision text itself is unchanged — this records the label fix
> only, not a revisit. See issue #41.

---

## ADR-007 — Fuzzification placement

**Status**: Open.

**Context**: Aer's `NoiseModel.add_quantum_error` attaches errors *after*
the gate by default. Pre-gate and between-gate placements require
transforming the circuit (insert error-only instructions before each
target gate; or decompose the gate and interleave errors).

**Decision (current)**: Bootstrap implements `PostGateFuzzification`
fully. `PreGateFuzzification` and `BetweenGatesFuzzification` are stubs
raising `NotImplementedError`.

**Consequences**: Empirical comparisons across placements are blocked
until at least one of the deferred strategies lands.

---

## ADR-008 — Normalization strategy and SDP-solver dependency

**Status**: Open / Deferred.

**Context**: Three options: full CPTP projection (SDP), derivative-based
approximate normalization, or no-op (rely on CPTP-by-construction).
Bootstrap channels are CPTP by construction, so `NoOpNormalization`
suffices for now.

**Decision (current)**: Ship `NoOpNormalization` only.
`CPTPProjectionNormalization` and `DerivativeBasedNormalization` raise
`NotImplementedError`. The dependency choice (cvxpy vs. hand-rolled
scipy projection) is itself deferred until empirical work shows
non-CPTP candidate Kraus sets are worth the cost.

**Consequences**: No SDP-solver dependency at bootstrap. Straightforward
runtime; revisit before any non-CPTP-by-construction channel
construction lands.

---

## ADR-009 — T1 vs Interval Type-2

**Status**: Open.

**Context**: T1 fuzzy systems are simpler and cover the common case.
IT2 (Interval Type-2) carries an explicit footprint of uncertainty that
is the natural fit for "epistemic uncertainty in calibration drift."

**Decision (current)**: Prefer IT2 provisionally while keeping T1 supported.
Bootstrap concrete `IntervalGaussianMF` already demonstrates IT2 inference end-to-end, and
this direction aligns with uncertainty being realized at ensemble construction time in
`src/superconducted/integration/aer_factory.py` (see module docstring; per-member sampling is deferred to ADR-015).
This direction is provisional pending the ADR-019 MF-shape ablation; empirical confirmation is planned (target ~2026-07-19), not yet measured.
Confirm if ADR-019 shows IT2's explicit uncertainty envelope materially improves calibration-drift robustness versus T1; overturn if the ablation shows no such benefit or if T1 simplicity is more defensible.
Downstream: ADR-011, ADR-015, and ADR-021 follow once this direction reaches Accepted and are out of scope here.

**Consequences**: `MembershipDegree` carries low/high; `RuleFiringResult`
carries optional lower/upper bound arrays; `NieTanDefuzzifier` handles
the IT2 closed form.

### ADR-009 status, 2026-09-14: still Open, and why (Issue #56 FR-15)

**ADR-009 is Open. Nothing in this PR decides it, and the `**Status**` line above is
deliberately unchanged.**

Issue #56 FR-15 lands ADR-009's ledger form at M3 (2026-09-23 to 25) one of two ways: the
status flipped on Dr. Akba's recorded answer, or the ADR recorded as still Open with the
date the request went out. This is the second. The recommendation is not this ticket's to
make: it is the memo Issue #60 co-authors with @bengisucvd, sourced from Issue #62's
ablation evidence, and the call is Dr. Akba's.

> **NOTE · The fallback is not yet complete, and says so.** FR-15's second form names "the
> date the request went out". **That date does not exist.** The batch has been ready since
> 2026-09-09 and is unsent as of 2026-09-14; the slip is recorded in the decisions register's
> `## Circulation, as-of 2026-09-14` section. The send date is appended there when the
> message goes out, and this block is finished at that point, not before. Recording a
> prepared-but-unsent request as though it were sent is the failure this whole requirement
> exists to prevent.

| | |
| --- | --- |
| **Circulated** | Not yet. Argued in `docs/advisor/2026-09-09-akba-brief/02-tip-sistemi.html`, ready 2026-09-09, unsent at 2026-09-14 |
| **Recorded in** | `docs/advisor/2026-09-03-decisions-from-akba.md`, item 3 |
| **Decision-by** | 2026-09-23, unchanged by the circulation slip because M3's gate is that date |
| **Evidence still owed** | Issue #62's ADR-019 ablation table and Issue #60's memo. Neither exists on `main` at `004e14e` |
| **Owner of the recommendation** | Issue #60 with @bengisucvd. The decision is Dr. Akba's |

**One measured input the memo does not yet have.** The standard objection to Interval Type-2
is that it doubles the parameter count. On this rule base it does not. NC-046 measures
`IntervalGaussianMF` at 243 against `GaussianMF`'s 234: nine parameters, 3.8%, because IT2
adds one parameter per unique membership-function object and `from_grid` shares only nine of
them across 27 rules, while the 216-entry consequent term that dominates the total is
type-independent. Whichever way ADR-009 goes, it should not go there on a parameter-count
argument this configuration does not support.

**What clears this block.** The answer appended to the decisions register, then one PR
flipping the `**Status**` line with its own dated block. It is not cleared by the memo
landing, by the ablation running, or by the passage of 2026-09-23.

**As-of 2026-10-03.** The send this block waited on will not happen. On 2026-09-29 the
lead replaced the batched e-mail with team decisions posted on Issue #84, and he now
approves those decisions in the advisor role (decisions register, `## Advisor loop
reshaped, as-of 2026-10-03`). Dr. Akba approved, in person between 2026-09-29 and
2026-10-02, the decisions of File 02, which argues this ADR, as they were presented to
him. That approval is recorded in the register; it flips nothing here. ADR-009 stays
**Open** and still needs its evidence. The table above names Issue #62's table and Issue
#60's memo; File 02's approved decisions make a time-split drift/coverage test the primary
evidence, with #62's single-snapshot table supporting, and keep this ADR's own overturn
clause (T1 wins unless IT2 beats both Gaussian T1 and a parameter-matched T1). The flip
lands with that evidence and the lead's recorded approval, tracked in Issue #109.


---

## ADR-010 — Rule count and input variables

**Status**: Accepted.

**Context**: The pre-meeting baseline was a 3×3×3 grid (27 rules) over
three input dimensions. Which three those are is now settled: `mean_T1`,
`mean_T2`, and `mean_readout_error`.

**Decision**: The baseline rule grid is 3×3×3 — 27 rules, one
per Cartesian-product combination as built by `TSKRuleBase.from_grid`
(`prod_i K_i` rules for `K_i` MFs on input `i`; `K_i = 3` on each of the
3 dimensions gives 3 × 3 × 3 = 27). The three input dimensions are
`mean_T1`, `mean_T2`, and `mean_readout_error`, as produced by
`BasicCalibrationVectorizer` (`output_dim` 3) — the three currently most
defensible parameters per the team's domain knowledge. `from_grid` is
already parameterized per dimension, so a different arity is a
configuration change at the call site, not a code change to the LOCKED
`fuzzy/tsk.py`. This ADR ratifies the baseline only; ADR-013 remains free
to propose and compare alternative dimension sets against it.

**Consequences**: Adding more inputs is a `from_grid` argument away.
Adding more rules per input is the same.

> Ratified · 2026-08-19 · Both halves confirmed by reading the shipped
> code: `_FEATURE_NAMES` (`calibration/features.py:23`) for the three
> dimensions, and the `itertools.product` construction in `from_grid`
> (`fuzzy/tsk.py:185-224`) for the 27-rule arity. The LOCKED `tsk.py` was
> read, not modified; Burak Öztekin signed off as its primary owner. See
> `docs/implementations/2026-08-19-adr-010-closure.md`.


> Editorial · 2026-08-26 · The decision label here was normalized to
> **Decision** to match this entry's Accepted (locked) status; it had
> carried the provisional form reserved for Open and Deferred entries.
> The decision text itself is unchanged — this records the label fix
> only, not a revisit. See issue #41.

> Unit clarification · 2026-09-14 · Issue #66: `mean_T1` and `mean_T2`
> are SI seconds; `mean_readout_error` is dimensionless. The vectorizer
> now scales declared archive units consistently with the typed loader.
> Missing unit keys are rejected, matching the typed loader. See
> `docs/implementations/2026-09-14-vectorizer-si-units.md`.

> Unit boundary · 2026-09-17 · Issue #66: the ratified features are SI
> seconds, and that is unchanged. What this adds is where the other
> convention lives. PR #68's archive survey, the quantile layout built
> from it and the figures registered as NC-041 and NC-042 are all in the
> archive's declared units, microseconds for coherence. Both are correct
> for their own consumer, so neither is retired; they meet in exactly one
> named place, `calibration/features.py::ArchiveUnitFeatureExtractor`,
> which inverts the loader's own conversion table rather than hardcoding a
> factor. A consumer that wants SI does not wrap. Recorded here because
> ADR-010 is where a reader looks to find what unit these three features
> are in, and the honest answer is now "seconds, unless the call site
> wraps, and here is the only wrapper". See
> `docs/implementations/2026-09-14-vectorizer-si-units.md`.

---

## ADR-011 — Defuzzification method

**Status**: Open (effectively chosen for each path).

**Context**: T1 standard is weighted-average; IT2 Nie-Tan closed form
beats Karnik-Mendel iterative reduction in compute cost.

**Decision (current)**: Both implemented in
`superconducted.fuzzy.defuzzification`. Pick at config time based on
whether the rule base is IT2.

**Consequences**: No iterative numerical defuzzification at bootstrap.

### ADR-011 status, 2026-09-14: blocked, and on what (Issue #56 FR-16)

**ADR-011 is Open. This PR does not close it and does not choose a defuzzifier.**

Issue #56 FR-16 lands ADR-011's closure at M3 in the same PR as FR-15, one of two ways: the
closure text Issue #61 prepares landed as an appended block, or the ADR recorded as blocked
with the missing measurement named. This is the second.

**The missing measurement, named.** Issue #61 owes a Nie-Tan against Karnik-Mendel
comparison on the certified harness: the type-reduction cost and the difference in the
defuzzified output, measured rather than argued from the closed form's asymptotics. No such
measurement exists on `main`. `docs/findings/` holds no ADR-011 file and #61 has no branch
at `004e14e`.

**It cannot close first, by its own text.** The Context above is conditional on the type
system: T1's standard is weighted-average, while the Nie-Tan closed form is an IT2
construction. Which half of that sentence is load-bearing depends on ADR-009, which is Open
(see the status block under ADR-009). Closing ADR-011 first would ratify a defuzzifier for a
rule base whose type nobody has decided.

| | |
| --- | --- |
| **Blocked on** | Issue #61's Karnik-Mendel measurement, then ADR-009 |
| **Circulated** | Not yet. Argued in `docs/advisor/2026-09-09-akba-brief/02-tip-sistemi.html` alongside ADR-009 |
| **Recorded in** | `docs/advisor/2026-09-03-decisions-from-akba.md`, item 4 |
| **Decision-by** | 2026-09-23 |
| **Class** | Ratify. The measurement is ours; the confirmation is his |

**What clears this block.** Issue #61's measurement, then Dr. Akba's ratification appended
to the decisions register, then the closure text as its own dated block here. It is not
cleared by a review, a merge, or the passage of 2026-09-23.

**As-of 2026-10-03.** As under ADR-009's block: no e-mail will be sent. File 02 argues
this ADR alongside ADR-009, and its decisions were approved by Dr. Akba in person between
2026-09-29 and 2026-10-02, as presented. That approval is recorded in the decisions
register and closes nothing here. ADR-011 stays **Open** and still needs its evidence:
the table above names Issue #61's measurement, and File 02's approved decision (Q2) settles
the point reducer by a pre-registered spike. The closure lands with that evidence, after
ADR-009, on the lead's recorded approval, tracked in Issue #109.


---

## ADR-012 — Squashing / output activation

**Status**: Accepted.

**Context**: TSK output is a real-valued vector. Downstream channel
parameters often need [0, 1] (probabilities). Identity, clip, and
sigmoid each have trade-offs.

**Decision**: `ProbabilityClip` is the default strategy to squash
outputs for the noise probability. The options `IdentitySquashing` and
`SigmoidSquashing` can still be used depending on the pipeline.
`SigmoidSquashing` is kept as the differentiable path for the SGD
trainer (ADR-014). The default is determined at pipeline construction
time and not at the module level (`squashing.py`).

**Consequences**: Strategy is selectable per pipeline. Noise-probability
pipelines are constructed with `ProbabilityClip` unless the pipeline
explicitly selects another strategy.

> Revisited · 2026-08-19 · The code is confirmed to match this decision:
>
> - `src/superconducted/fuzzy/squashing.py:28` · `ProbabilityClip`
>   clips into `[0, 1]` for inference.
> - `src/superconducted/fuzzy/squashing.py:40` · `SigmoidSquashing` is
>   the differentiable, SGD-friendly path.
> - `src/superconducted/integration/aer_factory.py:72` and `:136` ·
>   both require an explicit `SquashingStrategy`, confirming the default
>   is a pipeline convention rather than a module constant.

---

## ADR-013 — Calibration feature engineering

**Status**: Open / Deferred.

**Context**: `BasicCalibrationVectorizer` aggregates across all qubits.
Per-qubit, gate-grouped, or drift-rate-aware extractors might capture
more of the calibration drift signal.

**Decision (current)**: Bootstrap ships only `BasicCalibrationVectorizer`.
Richer extractors implement `CalibrationFeatureExtractor`.

**Consequences**: Future ADR will compare extractors empirically once
≥ 630 snapshots are accumulated.

> Figure correction · 2026-09-17 · The Consequences line above says
> ≥ 630 snapshots. NC-012 has since moved to ≥ 1170 and 630 is retired.
> The decision text is left as written, per the convention in this file
> that a dated entry records rather than rewrites; this note is the
> correction. Noticed while appending the issue #66 revisit note directly
> below it, which is exactly where a reader meets the stale number. Cite
> the register row, not this line.

> Revisit note · 2026-09-14 · Issue #66 corrects the cycle-1 audit item 6
> assessment that both Nduv parsers produced correct results: the vectorizer
> ignored units and returned microseconds where consumers require seconds.
> Option A now validates declared units and shares the loader conversion table.
> Track option B here: converge on `ParsedCalibrationSnapshot`, including the
> cross-cutting `CalibrationFeatureExtractor.extract` input-signature change
> and reconciliation of missing/non-finite-value policies. The dated audit
> `docs/audits/2026-05-25-followup-issues.md` remains unchanged.

> Revisited · 2026-10-21 · Baha Jarad's issue #63 implementation, prepared by
> Codex, reads a pinned archive with one row per distinct state, still through
> this ADR's bootstrap mean extractor. The distinct-state training set exists at
> `calibration-data` @ `f0930b9b54975470a4a87866cbc691f7897295cb` with 504 rows
> (NC-073) and @ `e5688d2f6a333e98bb01f1c1d81b694ff69574f5` with 797 rows
> (NC-070), each committed as an evidence TSV under
> `docs/evidence/training-set/`. UC-6 dashboard
> agreement requires the bare-qubit digest to match
> `scripts/canonical_snapshot_digest.py::qubit_digest`: parameter dates are
> normalized away while names, units and values remain. This follows Baha
> Jarad's explicit request to implement digest alignment and supersedes the
> issue's date-inclusive recommendation; Mert Efe Şensoy confirmed it on issue
> #63 on 2026-10-21, and the date-inclusive count is kept as a measured, unused
> number (NC-076).
> ADR-010 still governs the SI vectorizer. ArchiveUnitFeatureExtractor explicitly
> converts X back to archive microseconds for the survey/quantile stack; spread
> columns use the same units. ADR-027 owns dimensionless Y. Richer-extractor
> comparison stays deferred. The advisor read is Mert Efe Şensoy's sign-off as
> lead in the advisor role, recorded on 2026-10-21 in
> `docs/advisor/2026-09-03-decisions-from-akba.md`. It covers this note as
> written and changes no `**Status**` line.

---

## ADR-014 — TSK trainer architecture

**Status**: Deferred.

**Context**: Hybrid recursive-LSE for consequents + SGD for premise MF
parameters is the textbook ANFIS recipe. The bootstrap repository ships
`TSKRule` and `TSKRuleBase` only; the trainer lands separately.

**Decision (current)**: Defer until at least 630 calibration snapshots
are accumulated and a target-distribution definition exists.

**Consequences**: Bootstrap's `from_grid` initializes consequents to
zero. A model trained from scratch will need the trainer.

> Revisited · 2026-09-07 · ADR-027 now provides a proposed calibration
> target definition, so the second deferral condition is satisfied. The first
> remains unmet: NC-025 records 504 distinct states, below the 630-state floor.
> ADR-014 remains Deferred; no trainer implementation is accepted by this note.

> Revisited · 2026-10-21 · ADR-027 is now Accepted (see its `> Advisor
> decision` line), so the target definition that met the second deferral
> condition is accepted, no longer only proposed. The 2026-09-07 note above
> stands as written; its floor figure is stale, and NC-012 is the row to cite.
> The first condition is still unmet: NC-069, the registered count of distinct
> device states at the latest archive ref (the unit NC-012 counts; NC-025,
> NC-047 and NC-070 measure it at earlier refs), is below the floor NC-012
> records. ADR-014 remains Deferred; this note flips nothing else.

---

## ADR-015 — Ensemble sampling mechanism

**Status**: Deferred.

**Context**: `FuzzyNoiseModelEnsemble` currently yields N identical
models. Per-member perturbation could come from input-vector noise
(jiggle calibration features), premise-MF noise (perturb learned MF
parameters within their training-time variance), or IT2 footprint
sampling.

**Decision (current)**: Defer until ADR-009 is resolved (T1 vs IT2)
and ADR-014 has trained MFs whose training-variance is a meaningful
quantity.

**Consequences**: Bootstrap ensemble exists for API stability and to
let the harness exercise the full pipeline. Final epistemic-uncertainty
sampling lands later.

---

## ADR-016 — Benchmark aggregation across ensemble members

**Status**: Deferred.

**Context**: `simulate_engine` sums counts element-wise at bootstrap
(probability-equivalent to mean under normalized metrics).
Interval-valued predictions need a different aggregation (e.g. min/max
or quantile across members) to bracket real hardware behavior.

**Decision (current)**: Sum aggregation now, probability-equivalent to
mean under normalized metrics; revisit once ADR-015
delivers actual per-member variation worth bracketing.

**Consequences**: Engine-vs-reference numbers at bootstrap are point
estimates, not intervals. Move past that once the ensemble is
non-trivial.

> Revisited · 2026-05-25 · The text above says "mean-aggregates counts."
> The canonical harness (`benchmarks/harness.py:simulate_engine`) does
> element-wise sum via `Counter.update()` with
> `shots = shots_per_member * len(members)`. This is
> probability-equivalent to mean-aggregation under current normalized
> metrics (Hellinger, KL, fidelity, R-squared), which divide by total
> counts. It is not mean-aggregation of raw counts. The smoke script
> (`scripts/first_ensemble_run.py:run_ensemble`) truly mean-aggregates
> via `round(v / n)`, and per-key rounding can leave
> `sum(returned.values())` differing from `shots` by up to one count
> per bin. The `harness.py` module docstring (line 3) and
> `docs/architecture.md` (line 161) also describe the behavior as
> "mean" — these are tracked as follow-up issues since they are outside
> `docs/decisions.md`. Status remains Deferred.

> Aligned · 2026-09-07 · Issue #25 Part 2. The Context and Decision text
> above now describes current bootstrap aggregation as sum
> (probability-equivalent to mean under normalized metrics), so the
> 2026-05-25 note's opening sentence quotes the pre-alignment wording.
> That note is left as written, per the dated-note convention. Both
> follow-ups it tracks are closed by the same change: the `harness.py`
> module docstring now matches `simulate_engine`'s own, and the
> `docs/architecture.md` row now reads sum — that row is at line 166,
> not the 161 recorded above. This aligns the DESCRIPTION only; the
> mean-to-interval upgrade stays gated on ADR-015 and Status remains
> Deferred.

> Density mode · 2026-10-21 · Issue #58, PR #79. The second of the three
> phase-3 notes Issue #58 FR-9 orders under this entry: below the 2026-09-07
> alignment note, above the place #64's status block will go. The certified
> harness gains a density-matrix mode (commit `d646e07`) that aggregates
> members by the mixture mean, `rho_ens = (1/N) sum_m rho_m`. A convex
> combination of density matrices is a density matrix, and its diagonal is
> the mean of the members' outcome probabilities, which is what the
> counts-mode sum converges to once normalized; it is not a sum of states
> with a total. The aggregate's `shots` is `1`, never `1 * N`, because
> nothing is sampled (#58 decision 4). This defines the point estimate
> only: the interval mode stays gated on ADR-015 and Status remains
> Deferred. Advisor read: pending the lead's approval under the register's
> 2026-10-03 reshape (`docs/advisor/2026-09-03-decisions-from-akba.md`).

---

## ADR-017 — Missing per-qubit calibration fields: Skip strategy

**Status**: Accepted.

**Context**: Real IBM `properties()` responses occasionally omit per-qubit
`T1` and `T2` Nduv entries when the coherence measurement fails during the
calibration window. The exemplar at
`origin/calibration-data:snapshots/2026-05/ibm_fez/20260513T121322000000Z.json`
shows this on qubit 72 of `ibm_fez`: the qubit is still in
`properties.qubits` with `readout_error`, `prob_meas0_prep1`,
`prob_meas1_prep0`, and `readout_length` intact, but the `T1` and `T2`
records are simply absent. Any code that does `qubit["T1"]` raises. We
considered three treatments — Skip (drop the qubit from aggregates),
Impute (fill from a population statistic), and Fuzzy (carry uncertainty
forward via a max-entropy footprint). Impute invents data and biases the
aggregate toward the population, which is wrong for the per-snapshot
view. Fuzzy is the right long-term answer but requires the
fuzzification layer (ADR-007 / ADR-009) to land first.

**Decision**: Bootstrap uses the **Skip** strategy. The typed loader
(`superconducted.calibration.loader.load_snapshot`) materializes every
per-qubit field as `Optional[float]`. A field is `None` when the Nduv
entry is absent from the raw JSON *or* present with a JSON-null value;
a field is `float('nan')` when the Nduv entry is present with a NaN
value. `MissingnessStats` on the snapshot carries one
`FieldMissingness` per tracked field; each `FieldMissingness` has
three disjoint counters (`absent`, `explicit_null`, `nan_present`) so
the distinction is preserved for diagnostics and for the eventual
migration to a fuzzy treatment. The mean-aggregate features
(`mean_t1`, `mean_t2`) exclude `None` and NaN entries from the average
and return `None` when no qubit has a usable value, rather than
raising — the caller decides whether to skip the snapshot.

**Consequences**: Aggregates are unbiased relative to the
population-impute alternative but lose statistical power proportional
to the missingness rate. Per-snapshot `MissingnessStats` are persisted
in-memory only; surfacing them through `BasicCalibrationVectorizer` and
through the eventual fuzzy layer is a follow-up. The existing
`BasicCalibrationVectorizer.extract` predates this ADR and remains
unchanged: it consumes the raw `properties` dict directly and is
unaffected as long as at least one qubit per field has a finite value.

`mean_t1` and `mean_t2` are currently free module-level functions in
`features.py`, not implementations of `CalibrationFeatureExtractor`.
This is intentional for the bootstrap: the Skip strategy reduces to a
one-liner arithmetic mean over `Optional[float]`, and wrapping it in an
ABC subclass would add layering without changing behaviour. A
follow-up will introduce
`SkipStrategyVectorizer(CalibrationFeatureExtractor)` once a second
consumer pattern emerges (e.g. when ANFIS training begins consuming
vectorized features alongside the mean aggregates).

> Promoted from draft to the ledger · 2026-06-19 · commit `105cf6c` (that
> commit names no issue). The draft at
> `docs/decisions/drafts/ADR-017-missing-per-qubit-calibration-fields-skip-strategy.md`
> is retained as the authoring record; this ledger entry is canonical.

---

## ADR-018 — Tanh membership-function slope positivity convention

**Status**: Accepted.

**Context**: PR #14 added `TanhSigmoidMF` (`center`, `slope`) and
`TanhBellMF` (`left`, `right`, `slope`) to
`src/superconducted/fuzzy/membership.py`, extending the tanh-based MF
family enumerated in ADR-006. Both shapes are parameterized so that
`slope <= 0` is degenerate or actively dangerous:

- `TanhSigmoidMF.degree`: `mu(x) = (tanh(slope * (x - center)) + 1) / 2`.
  At `slope = 0` this collapses to the constant `0.5` everywhere — the
  shape carries no information. A negative slope flips the monotonic
  direction of the sigmoid silently.
- `TanhBellMF.degree`: `mu(x) = (tanh(slope * (x - left)) - tanh(slope
  * (x - right))) / 2`. With `left < right`, a non-positive slope
  inverts the bell and drives the raw value toward `-1`, which violates
  `MembershipDegree`'s `0 <= low <= high <= 1` invariant — this is not
  a cosmetic issue, it raises downstream.

An earlier draft of this ADR (`docs/decisions/drafts/ADR-018-tanh-slope-positive-convention.md`,
status Draft, written against the proposed PR #14 design) framed the
risk as `clip(0, 1)` silently masking an invalid configuration. The
merged implementation took the stronger position: reject at
construction time rather than clip and mask.

**Decision**: Both `TanhSigmoidMF` and `TanhBellMF` require strictly
positive slope — `slope > 0`, not `slope >= 0` — because zero is
exactly as degenerate as negative (it destroys the shape rather than
inverting it) and is rejected by the same check, not a separate one.
`_validate` raises `ValueError` on `slope <= 0` and `TanhBellMF._validate`
additionally rejects `left >= right`. Both checks run again inside
`set_parameters`, so a valid MF cannot be mutated into an invalid one
after construction. No clipping is implemented anywhere in either
class; out-of-domain parameters are a construction-time error, not a
runtime silent clamp. Pinning the sign also keeps gradient direction
well-defined for the future ANFIS trainer (ADR-014) — a parameter
whose sign can flip the shape's orientation has no consistent gradient
semantics.

Neither shape has a plateau parameter. Unlike `TrapezoidalMF`, which
encodes "plateau with uncertain edges" via an explicit flat-top region
(ADR-006), `TanhSigmoidMF` and `TanhBellMF` are smooth single-valued
tanh curves with no flat segment — saturation is asymptotic, not a
hard plateau. `TanhBellMF`'s peak at band center is therefore strictly
below `1.0` for any finite slope: at `slope = 2.0` and a span
(`right - left`) of `6`, the closed-form peak is
`(tanh(6) - tanh(-6)) / 2 ≈ 0.99998771`, and the gap from `1.0` grows
as `slope * (right - left)` shrinks. This sub-unit-peak behavior is
documented and tested at the `slope = 2.0` case
(`tests/test_membership.py:194-200`); no test exercises a small-slope
case where the gap from `1.0` is large, which is a gap in coverage, not
in the decision.

Both classes report `is_interval_type2 -> False`. They are Type-1 MFs
only — neither exposes an upper/lower footprint-of-uncertainty pair or
an `is_upper`-style parameter, in contrast to `IntervalGaussianMF`.
Whether either tanh shape gets an IT2 variant is unresolved and tracked
under ADR-009 (T1 vs IT2), not here.

**Consequences**: The ANFIS trainer (ADR-014), when implemented, must
constrain the premise-parameter search space for any tanh-based MF to
positive slopes — a log-space or exponentiated reparameterization keeps
gradient-based optimization inside the valid domain during training,
rather than relying on post-hoc clamping. Any future tanh-based MF
subclass is expected to follow the same strict-positive convention and
to re-validate in `set_parameters`. The rule base (`TSKRuleBase`)
itself is unaffected — this is a premise-parameter constraint, not a
consequent or rule-structure change.

**Source**: PR #14 (merged to `main`; commits `ccdade0`, `07ee487`),
review thread on `membership.py` (Copilot flagged the `set_parameters`
validation gap; human review identified the `MembershipDegree`
invariant violation as a blocker, resolved by adding the strict checks
above), `tests/test_membership.py` (`test_tanh_sigmoid_invalid_slope`,
`test_tanh_sigmoid_set_parameters_validates`,
`test_tanh_bell_invalid_params`), Issue #2. Supersedes the Draft-status
text in `docs/decisions/drafts/ADR-018-tanh-slope-positive-convention.md`.

> See ADR-006 for the broader MF-shape enumeration this ADR extends.

---

## ADR-019 — Membership function ablation methodology

**Status**: Open.

**Context**: The advisor (Dr. Akba) recommended a tanh-based MF shape
as first-priority empirical test against the Gaussian baseline. Four T1
shapes are implemented at bootstrap (Gaussian, Triangular, Trapezoidal,
Tanh) plus `IntervalGaussianMF` for the IT2 path. ADR-006 defers the
empirical winner selection.

Issue #2 specifies `TanhSigmoidMF` and `TanhBellMF` as additional
candidates. The full ablation requires a comparison protocol that is
reproducible and covers the metrics formalized in the benchmark harness
(Hellinger distance, KL divergence, state fidelity, R-squared).

No ablation protocol is currently documented. Without one, each
contributor would run ad-hoc comparisons with different circuits, shot
counts, and noise configurations, producing non-comparable results.

**Decision (current)**: The ablation protocol for MF shape selection is:

1. **Fixed benchmark suite**: Use the four existing benchmark circuits
   (random Clifford, GHZ, QFT, `efficient_su2` ansatz).
2. **Fixed calibration snapshot**: Use a single representative snapshot
   from the `calibration-data` branch (timestamp and backend recorded
   in the results table).
3. **Fixed shot count**: 4096 shots per ensemble member, ensemble
   size N = 8, chosen for runtime.
4. **All four metrics**: Report Hellinger, KL, fidelity, and R-squared
   for each (MF shape, circuit) pair.
5. **Baseline**: Gaussian MF with the bootstrap `from_grid` default
   parameterization.
6. **Reproducibility**: Fixed random seed. Script committed to
   `scripts/`. Results table committed to `docs/findings/`.

The winner is the shape that minimizes Hellinger distance (primary) and
maximizes fidelity (secondary) across the benchmark suite relative to a
real-hardware reference distribution. If no real-hardware reference is
available at comparison time, the comparison is against an Aer
simulation with the same circuit and a known-good noise model.

**Consequences**: The ablation is blocked until (a) PR #14 lands
`TanhSigmoidMF` and `TanhBellMF`, and (b) the trainer (ADR-014) or a
manual parameterization provides non-trivial MF parameters for each
candidate shape. The protocol must be re-evaluated if the metric set
changes (e.g., if trace distance or diamond norm is added).

> Gate status · as-of 2026-08-20 · Prerequisite (a) is CLEARED: PR #14
> merged to `main` (commits `ccdade0`, `07ee487`), landing
> `TanhSigmoidMF` and `TanhBellMF`; ADR-018 is Accepted in
> `docs/decisions.md`. Prerequisite (b) is PENDING: neither the ADR-014
> trainer nor a manual parameterization has yet produced non-trivial MF
> parameters for the candidate shapes, so the manual path is not open.
> The two prerequisites are conjunctive — with (b) outstanding the
> ablation remains blocked and this ADR stays Open.

**Source**: Issue #2 (tanh MF implementation), Issue #6 (ADR curation
scope), Dr. Akba's recommendation recorded in Issue #2 body.

> Promoted from draft to the ledger · 2026-08-24 · issue #37. The draft at
> `docs/decisions/drafts/ADR-019-mf-ablation-methodology.md` is retained as the
> authoring record; this ledger entry is canonical.

> Protocol decisions · as-of 2026-12-23 · issue #62 section 7, the
> lead's decision. The items above are not edited; the status stays
> **Open**.
>
> 1. **Primary mode**: density matrix, by fidelity and diagonal
>    Hellinger. Counts mode is reported beside its measured floors and
>    does not rank. Item 4 asks for fidelity, which counts cannot give.
> 2. **Reference for the ranking**: `single_qubit_relaxation`, the
>    engine's own scope. `full_device` rows are published as the gap.
> 3. **Circuit sizes**, which item 1 leaves open: 4 qubits, Clifford
>    depth 3, ansatz reps 2.
> 4. **Random-consequent fallback**: not needed, since
>    `feature_target_fn` is on `main`.
>
> Issue #62 asks for Bengisu's agreement on 1 and 2; it is requested
> and not yet given.
>
> **No winner is named from a single snapshot.** Under item 2 as
> written the winner changes with the day: over ten `ibm_fez` snapshots
> from May to December 2026, `TrapezoidalMF` leads on 3,
> `IntervalGaussianMF` on 3, `GaussianMF` on 2, `TriangularMF` on 1 and
> `TanhMF` on 1, by margins of 9e-7 to 8e-5 in mean Hellinger
> (`docs/evidence/mf-ablation/snapshot-dependence-2026-12-23/`; laptop,
> provisional, no register row). These counts do not rank the shapes.
> ADR-009 should not take its type-1 against type-2 rows from one
> snapshot either.
>
> **Proposed, not decided**: item 2 becomes a set of snapshots, with
> the selection rule, the statistic across days and the margin fixed
> before any further snapshot is run. The statistic is Bengisu's to
> review. Changing item 2 changes this ADR's protocol, so it also needs
> Dr. Akba's sign-off, recorded as `docs/team.md` describes.

> Approvals · as-of 2026-12-23, later the same day · issue #62. Appended;
> the note above stays as written.
>
> - **Bengisu agrees with decisions 1 and 2**, relayed by
>   @mertefesensoy. The request the note above records as open is
>   answered.
> - **Changing item 2 from one snapshot to many is approved**, signed
>   by @mertefesensoy under Dr. Akba's fuzzy-engine delegation of
>   2026-10-21 and recorded in
>   `docs/advisor/2026-09-03-decisions-from-akba.md`, entry of
>   2026-12-23.
> - **Still open**: the ranking rule itself. It is not written, so
>   neither approval covers it, and Bengisu reviews it before any
>   further snapshot is run. Until it is adopted, item 2 stands as
>   written and names no winner. The status stays **Open**.

---

## ADR-020 — Calibration snapshot schema and storage

**Status**: Accepted.

**Context**: ANFIS training requires at least 630 historical IBM Quantum
calibration snapshots. No public bulk archive exists. The team must
accumulate snapshots from a live backend at hourly cadence, starting
from zero. Every day of delay is a day of dataset that cannot be
recovered before paper submission (Issue #3).

The snapshot storage must satisfy three constraints: (1) it must not
bloat the main branch's git history, (2) it must be relocatable to S3 or
a separate repository pre-submission without breaking consumers, and
(3) it must preserve the full IBM `properties()` JSON for future schema
evolution.

**Decision**: Snapshots are stored on an orphan branch
`calibration-data` in the same repository. The branch has no common
ancestor with `main`. Directory layout:

    calibration-data/
      snapshots/
        YYYY-MM/
          <backend>/
            <ISO8601-timestamp>.json

Each snapshot file is the raw JSON returned by
`QiskitRuntimeService().backend(name).properties()`, written atomically
via `O_CREAT|O_EXCL` by `calibration/storage.py`. The poller runs as a
GitHub Actions cron workflow (`.github/workflows/calibration-poll.yml`)
on a mid-hour schedule (currently `:37`, per Issue #15).

The workflow authenticates via `IBM_QUANTUM_TOKEN` in GitHub Secrets,
uses `GITHUB_TOKEN` with `contents:write` scope (no PAT), and serializes
concurrent runs via a `concurrency` group with `cancel-in-progress:
false`.

**Consequences**:

- Main-branch `git clone --single-branch` is unaffected by snapshot
  accumulation.
- Consumers that need snapshots must fetch the `calibration-data` branch
  explicitly or read from a future S3 mirror.
- The JSON schema is IBM-defined and may change without notice. The
  typed loader (ADR-017) validates units at parse time and raises
  `CalibrationParseError` on schema drift.
- Multi-backend support is deferred. The current workflow polls a single
  backend (currently `ibm_fez`, switched from `ibm_brisbane` in PR #8).

**Source**: Issue #3 (deployment scope), PR #7 (implementation),
PR #8 (backend switch), Issue #15 / PR #17 (cron timing).

> Promoted from draft to the ledger · 2026-08-24 · issue #37. The draft at
> `docs/decisions/drafts/ADR-020-calibration-snapshot-schema-and-storage.md` is retained as the
> authoring record; this ledger entry is canonical.

---

## ADR-021 — Aer integration constraint and Factory/Ensemble pattern

**Status**: Accepted on the constraint · Open on variance-injection design.

**Context**: Qiskit Aer's `NoiseModel.to_dict()` is called once during
`AerSimulator.run()` and the C++ controller takes over
(`qiskit_aer/backends/backend_utils.py:cpp_execute_circuits()`). Once
the payload is handed to C++, Python execution halts until the entire
batch of shots completes. There is no per-shot Python callback, no
`_quantum_error_for_instruction` hook, no `_sample_noise` re-entry
point.

ADR-002 establishes the Factory/Ensemble pattern as the only correct
response to this constraint. This ADR extends ADR-002 by documenting
the implementation contract, the dependency-injection architecture, and
the variance-injection plug-in points that Burak's integration
walkthrough (PR #13, `docs/findings/aer-integration-walkthrough.md`)
identified.

**Decision (Accepted) · Integration contract**:

`FuzzyNoiseModel` is constructed with six injected dependencies:

1. `feature_extractor: CalibrationFeatureExtractor`
2. `rule_base: RuleBase`
3. `defuzzifier: Defuzzifier`
4. `squashing: SquashingStrategy`
5. `channel_projector: ChannelProjector`
6. `fuzzification_strategy: FuzzificationStrategy`

It also receives a `CalibrationSnapshot`.
 `FuzzyNoiseModelEnsemble` (the factory) takes the optional
 `ensemble_size` (default 32) and `rng` used to create multiple
 `FuzzyNoiseModel` instances.

The inference pipeline executed at construction is:

    features = feature_extractor.extract(calibration)
    firing   = rule_base.evaluate(features)
    raw      = defuzzifier.defuzzify(firing)
    crisp    = squashing.squash(raw)

The resulting `crisp_params` are stashed and reused by every
`prepare()` call.

`FuzzyNoiseModel.prepare(circuit)` contract:
- **Input**: `QuantumCircuit`
- **Output**: `tuple[QuantumCircuit, NoiseModel]` (fresh noise model
  with errors installed via `channel_projector.project(crisp_params,
  gate_name, qubits)`)
- **Idempotency**: Repeated calls return fresh `NoiseModel` instances;
  no state accumulation on `self`
- **Circuit mutation**: The returned circuit may differ from input
  (pre/between-gate fuzzification per ADR-007 transforms the circuit).
  Callers MUST pass `circuit.copy()` to maintain ensemble-member
  isolation.

`FuzzyNoiseModelEnsemble.__iter__` yields `ensemble_size` instances of
`FuzzyNoiseModel`, each constructed with the same shared dependencies.
At bootstrap, all members are identical (degenerate ensemble per
ADR-015).

**Decision (Open) · Variance-injection plug-in points**:

When ADR-015 resolves, per-member variance will plug in at one or more
of these locations inside `FuzzyNoiseModelEnsemble.__iter__`:

1. **Input-vector perturbation**: Perturb the
   `feature_extractor.extract(calibration)` output before passing to
   `rule_base.evaluate()`. Jiggle calibration features per member.

2. **Premise-MF perturbation**: Construct a per-member `RuleBase` with
   perturbed MF parameters (drawn from training-time variance, once
   ADR-014 delivers trained MFs).

3. **IT2 footprint sampling**: Sample from the IT2 uncertainty envelope
   within `RuleBase.evaluate()` or at member construction time,
   depending on whether the sampled MF is a property of the per-member
   rule base or computed on demand (depends on ADR-009 resolution).

The choice among these mechanisms is deferred until ADR-009 (T1 vs IT2)
and ADR-014 (trained MFs with meaningful variance) resolve. This ADR
records the plug-in architecture so the decision can be made without
refactoring the ensemble factory.

**Consequences**:

- Ensemble construction requires wiring six ABC implementations. This
  strict DI surface is intentional for testability but makes factory
  construction non-trivial.
- Callers of `prepare()` must pass `circuit.copy()` to prevent mutation
  leakage. This convention is enforced by code review (PR #13 blocker).
- High-level circuits (QFT, `efficient_su2`) require explicit
  `transpile(circuit, backend=sim)` before `AerSimulator.run()` with
  custom noise models. Aer raises `unknown instruction` on
  un-transpiled high-level gates.
- Ensemble latency scales O(N) in members (per-member transpile plus
  fresh `NoiseModel` install). Simulator hoisting amortizes cold-start.
- Bootstrap measurements require non-zero consequent initialization
  (`consequent_init="random"`) to exercise real pipeline work. Zero
  consequents produce identity channels that mask pipeline latency.

**Source**: Issue #4 (Aer walkthrough scope), PR #13 (implementation),
`docs/findings/aer-integration-walkthrough.md` (findings),
`src/superconducted/integration/aer_factory.py` (code).

> Promoted from draft to the ledger · 2026-08-24 · issue #37. The draft at
> `docs/decisions/drafts/ADR-021-aer-integration-constraint-and-factory-ensemble.md` is retained as the
> authoring record; this ledger entry is canonical.

---

### ADR-021 amendment — 2026-09-18: gate eligibility, and where the circuit is compiled

**Status: Open. Recorded, not ratified.** See the sign-off note below.

Issue #73 found that `prepare()` passed every single-qubit instruction to the
channel projector, which ignores `gate_name`, so the damping channel reached
zero-duration virtual `rz` gates and could reach `delay` and Aer save
instructions. PR #96 filters on the calibration's own
`properties.gates[*].parameters[gate_length]` records. Two parts of the
Accepted decision above move as a result.

**1. A seventh injected dependency.** The Decision (Accepted) enumerates six.
`FuzzyNoiseModel.__init__` now also takes

7. `gate_eligibility_policy: GateEligibilityPolicy | None = None`

defaulting to `CalibrationGateEligibilityPolicy`. It is optional and defaulted,
so every existing construction site is unchanged, but the count in the Decision
body is now seven and the DI surface this ADR ratifies is seven wide. The new
axis itself is ADR-028.

**2. Where the circuit is compiled is now load-bearing.** The Consequences
above say high-level circuits "require explicit `transpile(circuit,
backend=sim)` before `AerSimulator.run()`", which places compilation *after*
`prepare()`. Once eligibility is keyed on physical gate names that ordering
installs nothing: `prepare()` sees `h`, `cx`, `ry` or a composite `qft`, while
the calibration offers `id`, `rx`, `sx`, `x`, `cz`. The correct contract is
compile once to the calibrated basis, call `prepare()` on the compiled circuit,
then run the returned circuit without a second transpilation, which is the
invariant Issue #58 certifies.

**This amendment does not claim that contract is met.** It is not, anywhere in
the tree at the time of writing. Measured against
`tests/fixtures/calibration/ibm_fez_20260513T121322Z_with_gates.json`:

| Caller | Ordering | Installed errors |
| --- | --- | --- |
| `benchmarks/harness.py:75` | never transpiles | 0 on ghz, qft and vqe |
| `scripts/first_ensemble_run.py:103` | `prepare()` then `transpile()` | 0 |

`benchmarks/harness.py` is Issue #58's scope (FR-3, written on PR #79);
`scripts/first_ensemble_run.py` is Issue #74's, which explicitly excludes
`harness.py`. Until at least the former lands, `FuzzyNoiseModel.prepare` warns
when it installs nothing, so the gap is audible rather than silent, and a
phase-3 measurement run must not be taken from a tree where it still warns.

**3. Two further arity notes**, recorded here so no stale count survives by
omission. The first Consequences bullet says ensemble construction "requires
wiring six ABC implementations"; read it as six required plus one optional.
And `FuzzyNoiseModelEnsemble.__init__` now takes `gate_eligibility_policy`,
`ensemble_size` and `rng` as **keyword-only**, where the Decision body describes
the latter two as ordinary optional arguments. No caller in the tree breaks, but
that is a narrowing of the ratified signature and it should not pass unrecorded.

The Consequences bullets above are left exactly as ratified on 2026-08-24. This
amendment supersedes their call-order clause, and annotates rather than rewrites
the two counts named in point 3.

---

### ADR-021 amendment status, 2026-09-18: advisor sign-off outstanding

**The 2026-09-18 amendment above is recorded but not ratified. Its status is Open.**

`docs/team.md` makes Dr. Akba's out-of-band sign-off a precondition for a change
that touches ADR ledger semantics, and this amendment is one: it changes the
arity of the DI contract this ADR ratifies, and it supersedes a clause of its
Consequences. That sign-off has not been obtained.

This follows the shape set by the ADR-025 amendment status note below. The
amendment text is left exactly as written, and the gap is recorded rather than
left silent.

| | |
| --- | --- |
| **Circulated** | Not yet. Rides with the next advisor batch. |
| **Recorded in** | `docs/advisor/2026-09-03-decisions-from-akba.md`, item 15 |
| **Decision-by** | 2026-09-23 |
| **Travels with** | Item 10, the `interfaces.py` `TSKTrainer` owner read. Same file, same question of what an ABC docstring may assert about a decision he has not yet ratified. |
| **Asks** | Three, listed in full at item 15. One Ask: does ADR-021 own the seventh dependency, or does ADR-028 own the whole axis? Two Ratify: that the calibration record beats an allowlist as the source, and that the call-order clause is superseded now rather than after #58 lands. |
| **Owner** | @mertefesensoy. `docs/team.md` names Dr. Akba primary on this file with Mert secondary, and Dr. Akba has no GitHub account, so this cannot be a review request. |
| **Reversal cost** | One commit. The policy is injected and defaulted, so passing a permissive `GateEligibilityPolicy` restores the previous behaviour without touching any construction site, and the ledger text above is removed by appending the answer rather than by deletion. |

### ADR-021 amendment as of 2026-10-02: smoke caller conforms

`scripts/first_ensemble_run.py` now compiles once to the calibrated basis before
calling `prepare()` and runs the returned circuit without another transpilation
(Issue #74, PR #103). Its fixed-seed `sx`-only regression demonstrates that the
installed error fires. `benchmarks/harness.py` remains non-conforming: it is
Issue #58 / PR #79's scope and is unchanged here. This is a fact record only;
the amendment remains Open and awaits the advisor sign-off recorded above.

In the table's own measure, against the same
`tests/fixtures/calibration/ibm_fez_20260513T121322Z_with_gates.json`: the
script's default `qft_circuit(2)` now installs `['rx', 'sx']`, 4 errors (both
gates on qubits 0 and 1), and `prepare()` no longer warns; the old order still
installs `[]`, 0 errors, with the warning. `qft_circuit(3)` installs the same two
gates, 6 errors. Measured at `dd1ad56` (2026-10-03), the PR #103 review-fix
commit, so after the heading's date; see
`docs/implementations/2026-10-03-pr103-review-fixes.md`.

### ADR-021 amendment as of 2026-10-23: harness conforms

`benchmarks/harness.py` now compiles each circuit once to an explicit basis
(`run_benchmark` defaults it to the reference model's device basis), calls
`prepare()` on the compiled circuit, and runs the returned circuit without
another transpilation (Issue #58, PR #79). With that, both callers in the
2026-09-18 table conform. This is a fact record only; the amendment remains
Open and awaits the advisor sign-off recorded above.

In the table's own measure, against the same
`tests/fixtures/calibration/ibm_fez_20260513T121322Z_with_gates.json` and the
#58 test engine (`tests/conftest.py`, first viable seed), with `prepare()`'s
"installed no error" warning promoted to an error: `ghz_state_circuit(3)` installs
`['sx']`, 3 errors; `qft_circuit(3)` installs `['rx', 'sx']`, 6 errors;
`vqe_ansatz_circuit(3, rng=default_rng(0))` installs `['rx', 'sx']`, 4 errors; none
warns. Measured 2026-10-23 on PR #79's branch (code at `e7218d3`; the review-round
edits on top do not touch the compile or `prepare()` path).

---

## ADR-022 — Benchmark validation criteria

**Status**: Accepted.

**Context**: The benchmark harness computes four metrics (Hellinger
distance, KL divergence, state fidelity, R-squared) to compare the
fuzzy noise engine's output against a reference simulation. Every later
result the team produces rests on these numbers being correct. A
function that silently mis-computes Hellinger distance would invalidate
every comparison run by every teammate and every plot in the paper.

Issue #5 established that the harness needed validation tests that check
the numbers themselves, not just that the code runs without crashing.

**Decision**: Every metric in the benchmark harness must be validated
against the following standing property set:

1. **Identity**: `metric(P, P)` returns the metric's self-similarity
   baseline (0 for distance metrics, 1 for fidelity/R-squared).
2. **Symmetry or asymmetry**: Symmetric metrics (Hellinger) must satisfy
   `metric(P, Q) == metric(Q, P)`. Asymmetric metrics (KL) must have a
   test asserting `metric(P, Q) != metric(Q, P)` on a non-trivial
   example.
3. **Bounds**: Hellinger and fidelity output in [0, 1]. KL output >= 0.
4. **Monotonicity**: With Aer's depolarizing noise model, increasing
   depolarizing probability p must monotonically increase distance
   metrics and monotonically decrease fidelity.
5. **Determinism**: Same circuit + same noise model + same seed + same
   shot count produces identical metric values across runs.
6. **Reference value**: At least one hand-derivable scenario (e.g.,
   single-qubit depolarizing channel with known p) verified within
   shot-noise tolerance (3-sigma).

Tests must use real `SimulationResult` frozen dataclasses, not
`MagicMock`. This enforces value-object invariants and detects API drift
between test fixtures and production objects.

Any new metric added to the harness must satisfy all six properties
before merge.

**Consequences**:

- The property set is the minimum bar. Additional tests (e.g., triangle
  inequality for Hellinger) are encouraged but not required.
- Probabilistic tests are inherently shot-based. Fixed seeds and
  generous tolerances (3-sigma) prevent CI flakiness.
- If a property test fails on first run and the cause is a real harness
  bug, the bug is filed as a separate issue (not fixed in the validation
  PR).
- Real-hardware comparison tests are deferred until IBM backend access
  is available for benchmarking.

**Source**: Issue #5 (benchmark validation scope), PR #10
(implementation), `docs/implementations/2026-05-13-harness-metric-sanity-checks.md`.

> Promoted from draft to the ledger · 2026-08-24 · issue #37. The draft at
> `docs/decisions/drafts/ADR-022-benchmark-validation-criteria.md` is retained as the
> authoring record; this ledger entry is canonical.
> See ADR-023 for how the reject-don't-clip convention applies to
> `TanhMF`, the one MF that is a documented exemption from it.

> As of 2026-09-06, issue #58 extends this standing property set through the
> certified density-matrix harness path (commit `d646e07`) and adds explicit
> wrong-mode rejection pins for all four metrics (commit `bb38152`). Metric
> data errors now raise by default or carry a non-empty failure record when
> the caller explicitly requests partial results; they are never silent NaN.
> Status remains Accepted. Dr. Akba's out-of-band read is pending in the
> single W1 advisor batch owned by #56.

> As of 2026-10-21, issue #58 / PR #79 merges `main` @ `6cf008d`. The nine
> `*_adr022_*` property tests in `tests/test_harness.py` run on hand-built
> `NoiseModel`s with `depolarizing_error`, so the merge did not affect them.
> The harness certification tests that do build a fuzzy engine had run it
> noise-free after the merge, because the slim fixture has no
> `properties.gates` and ADR-028 then admits nothing; from commit `218475c`
> they use #57's gates-bearing fixture and an engine that installs noise.
> The note above's last sentence is overtaken: the W1 batch was never sent,
> and the read is now the lead's approval under the register's 2026-10-03
> reshape (`docs/advisor/2026-09-03-decisions-from-akba.md`), pending.
> Status remains Accepted.

---

## ADR-023 — Membership-function output range: floor exemption for `TanhMF`

**Status**: Accepted.

**Context**: ADR-018 states that for the tanh shapes it governs, "no
clipping is implemented anywhere in either class" and out-of-domain
parameters are a construction-time error. `TanhMF` — the bootstrap tanh
shape enumerated in ADR-006, a different class from `TanhSigmoidMF` and
`TanhBellMF` — clamped its `degree()` output into `[0, 1]`. It was the
only MF in `src/superconducted/fuzzy/membership.py` that clamped at all.

Until PR #26 (`049b336`) the ADR-006 entry carried a revisit note
flagging this. That note was replaced with a one-line handoff to
ADR-018, but ADR-018 governs only `TanhSigmoidMF` and `TanhBellMF` and
says nothing about `TanhMF` or about clamping inside `degree()`. The
slope half of the deleted note was genuinely delegated; the clip half
was dropped. This entry resolves the dropped half.

The deleted note's stated rationale was that the clip "masks the invalid
parameterization by clamping degenerate output to zero, hiding a
configuration error." That rationale does not survive checking.
`TanhMF._validate` already rejects `left >= right` and non-positive
slopes, so invalid parameterizations never reach `degree()`. What the
clamp actually handles is the analytic range of the shape itself under
*valid* parameters.

**Mathematics**: For `raw(x) = 0.5 * (tanh(s_L * (x - L)) - tanh(s_R * (x - R)))`,
`_validate` requires `L < R`, `s_L > 0`, and `s_R > 0`. It does not
require `s_L == s_R`, and unequal slopes make the raw value negative on
one tail:

```
raw(x) < 0  <=>  s_L * (x - L) < s_R * (x - R)
            <=>  x beyond  x* = (s_L * L - s_R * R) / (s_L - s_R)
```

- `s_L > s_R` gives `x* < L`: negative on the far-left tail.
- `s_L < s_R` gives `x* > R`: negative on the far-right tail.
- `s_L == s_R` is the only safe case — `x - L > x - R` and `tanh` is
  monotone, so `raw >= 0` everywhere.

The infimum is `-0.5`, approached as `s_L / s_R -> infinity` with `x`
just below `L`; it is not attained. Measured worst case over 400,000
randomized `_validate`-passing parameterizations: `-0.4996`. A concrete
case: `L=0, R=1, s_L=10, s_R=0.1` at `x = -1` gives `raw = -0.4013`.

The upper bound needs no clamp. `raw = 0.5 * (a - b)` with `a < 1` and
`b > -1` gives `raw < 1` strictly; in float64 it saturates at exactly
`1.0` once `|arg| >= ~20` rounds `tanh` to `±1`, but it never exceeds
`1.0`. A `min(1.0, ...)` term is therefore provably dead code.

**Decision**: `TanhMF.degree()` keeps a floor, `max(0.0, raw)`, and is a
documented exemption from ADR-018's reject-don't-clip convention. The
dead upper clamp is removed and the class docstring's formula is
corrected from `clip(..., 0, 1)` to `max(..., 0)`.

The convention is scoped precisely: **reject-don't-clip governs
parameters, not a shape's analytic range.** Invalid parameters must
raise at construction, and `TanhMF._validate` already does that.
Projecting a valid shape's tail back onto `[0, 1]` is a different
operation and is permitted.

The two alternatives were rejected on their consequences:

- *Remove the floor and let `MembershipDegree` raise.* `degree()` would
  then raise `ValueError` in the tails for any asymmetric-slope MF the
  class itself accepts. That is a live defect, not a cleanup.
- *Keep the floor but tighten `_validate` to require `s_L == s_R`.*
  This deletes the asymmetric-edge shape family that ADR-006 ships and
  that the ADR-019 ablation is meant to compare.

**Consequences**: The floor introduces a zero-gradient region wherever
`raw < 0` — beyond `x*`, in one tail. The ADR-014 trainer must treat
this the same way ADR-018 already requires for slope sign: keep the
premise-parameter search inside the region where the shape is
informative, rather than relying on gradient signal from a saturated
tail. This is the pathology ADR-012 names for `ProbabilityClip` one
layer down, and ratifying `SigmoidSquashing` as the differentiable
output path does not remove it upstream.

If an end-to-end differentiable pipeline later makes the floor
unacceptable, the correct fix is to change the shape, not to delete the
floor: a product of sigmoids, `sigma(s_L * (x - L)) * sigma(-s_R * (x - R))`,
is bounded in `(0, 1)` by construction and needs no projection. That
would be an ADR-006 shape change with ablation consequences, so it is
not taken here.

Any future MF whose analytic range can leave `[0, 1]` under parameters
its own `_validate` accepts must either be reshaped or receive an
explicit exemption in this entry. Silent clamping in a new shape is not
covered by this decision.

**Source**: Issue #28 (surfaced while confirming ADR-018 against `main`
for Issue #20), PR #26 (`049b336`) which removed the clip half of
ADR-006's revisit note, ADR-018 (the convention this exempts from),
ADR-012 (`ProbabilityClip`'s zero-gradient note),
`tests/test_membership.py`
(`test_asymmetric_slopes_floor_negative_tail`,
`test_in_domain_value_is_not_floored`,
`test_degree_in_unit_interval_for_valid_params`).

> See ADR-006 for the shape enumeration and ADR-018 for the
> construction-time convention this entry scopes.

---

## ADR-024 — Degeneracy of random TSK consequent initialization

**Status**: Open.

**Context**: `TSKRuleBase.from_grid(consequent_init="random")` draws every
consequent entry from a zero-mean Gaussian (`standard_normal * 0.1`), so the
sign of each defuzzified output is a property of the draw. Under the
bootstrap pipeline — `WeightedAverageDefuzzifier`, `ProbabilityClip`,
`KrausChannelProjector` — a draw whose first two crisp parameters are both
non-positive is clipped to exactly `[0, 0]`, and amplitude damping at
`gamma = 0` composed with phase damping at `lambda = 0` is the identity
channel. The ensemble then measures nothing while reporting success.

Issue #35 raised this after Issue #31 (PR #34): the smoke script's
hard-coded `default_rng(0)` was viable on the old 8-rule grid and degenerate
on the ratified 27-rule grid (ADR-010). It reported the failure rate as
"one draw in four to one in eight" and attributed the spread to the RNG
seed, the rule count, and the input vector.

**That attribution is wrong, and the correction is what this ADR turns on.**
The rate is exactly 1/4 and is invariant to all three. Rows 0 and 1 of each
rule's consequent matrix are disjoint entries of the same i.i.d. zero-mean
draw. Weighted-average defuzzification applies one fixed non-negative
weighting `w_r` — determined by the antecedent MFs and the input, never by
the consequents — to both rows alike. So the two crisp outputs are i.i.d.
zero-mean Gaussians, and

    P(identity channel) = P(out_0 <= 0) * P(out_1 <= 0) = 1/2 * 1/2 = 1/4.

Rule count, MF placement, and input vector all move the *variance* of those
outputs; none of them can move the sign, so none can move the rate. The
reported 2/8-vs-1/8 spread was an eight-sample artifact. Measured over 2000
seeds, `endpoint` and `interior` placement both give 0.2420 (NC-023), and
grids of 8, 27, and 64 rules under two different input vectors all land in
[0.236, 0.261].

This is not an edge case that a better default seed would avoid. It is the
stationary behavior of a zero-mean initializer feeding a one-sided
constraint.

**Decision (proposed)**:

1. **`consequent_init="random"` stays zero-mean and guarantees nothing about
   viability.** It is not amended to be positive-biased or magnitude-only.
   `from_grid` receives `per_input_mfs` and `output_dim` and nothing else; it
   holds no reference to the defuzzifier, the squashing strategy, or the
   channel projector — the three components that jointly *define* degeneracy.
   A positive bias there would hard-code `KrausChannelProjector`'s reading of
   `crisp[:2]` as `(gamma, lambda)` into a general TSK primitive, and would
   be wrong for any other projector. It would also be actively misleading
   under `SigmoidSquashing`, where no output is ever exactly zero — no draw
   would look degenerate, yet a zero-mean draw yields `gamma ≈ lambda ≈ 0.5`,
   a catastrophically strong channel. This answers Issue #35 question 1: no,
   and for a layering reason rather than a procedural one. `fuzzy/tsk.py`
   stays LOCKED and untouched.

2. **Degeneracy is a pipeline property and is defined at the pipeline layer.**
   `superconducted.integration.aer_factory.is_identity_damping` is the
   canonical predicate, with `FuzzyNoiseModel.is_degenerate` as the
   per-model form. It is written against the published parameter contract of
   `KrausChannelProjector` and documents the squashing strategies it is valid
   for. It lives in `integration/` rather than beside the projector only
   because `channels/` is a LOCKED zone; it moves next to the projector if
   the `ChannelProjector` ABC ever grows a viability method.

3. **Callers of `consequent_init="random"` must check viability before use,
   and get a shared mechanism for it.**
   `aer_factory.first_viable_seed(build, seed_limit=64)` walks seeds
   `0, 1, 2, ...` and returns the first non-degenerate ensemble together with
   its seed. This is rejection sampling against a known 1/4 rejection rate,
   not error recovery, and naming it that way is the point: a hard-coded seed
   is a 3-in-4 bet, not a robust default. The search is deterministic, so the
   selected seed reproduces on any machine. This answers Issue #35 question 2:
   documented caller responsibility, yes — but the contract and the mechanism
   both live in the library, not re-implemented per call site.

4. **The "first two crisp parameters non-positive" test is exact here, and is
   scoped rather than generalized.** Under `ProbabilityClip` every
   non-positive raw output becomes exactly `0.0`, so "no positive entry among
   the first two" and "both entries exactly zero" cannot come apart; a test
   asserts the equivalence across 60 draws of the shipped grid, and a second
   test confirms via `SuperOp` comparison that `[0, 0]` projects to the
   identity channel exactly. It is *not* a universal definition — it is a
   property of the (squashing, projector) pair, which is why it is documented
   with its scope instead of promoted to the `RuleBase` layer. This answers
   Issue #35 question 3: right test, wrong home; it was the smoke script's
   private heuristic and is now a scoped library contract.

5. **The ADR-014 trainer must not warm-start from an unchecked draw.** One
   warm start in four begins at the identity channel, and with
   `ProbabilityClip` that point has zero gradient in both output components
   (ADR-012 names the same pathology). Such a run does not slowly climb out;
   it cannot move at all through the clipped path. The trainer must either
   call `first_viable_seed` when initializing or adopt a squashing strategy
   with everywhere-nonzero gradient — `SigmoidSquashing` per ADR-012 — in
   which case it needs its own viability definition, because the predicate
   above does not describe that pipeline.

**Consequences**: `scripts/first_ensemble_run.py` keeps its behavior and its
selected seed (`endpoint` → 1) but drops its private `_is_degenerate` in
favor of the shared predicate, so the definition has one home. Any future
caller of `consequent_init="random"` — the ADR-014 trainer above all — has a
supported way to avoid the 1/4 trap instead of rediscovering it. The
`from_grid` contract is recorded here rather than in the LOCKED docstring;
if the leads prefer it in the docstring too, that is a two-owner sign-off on
`fuzzy/tsk.py` and does not change this decision.

A pipeline that swaps `ProbabilityClip` for `SigmoidSquashing` invalidates
clause 4's predicate and needs a new one. That is the expected trigger for
revisiting this entry, alongside ADR-008 landing a multi-qubit projector with
a different parameter reading.

**Source**: Issue #35, Issue #31, PR #34,
`docs/implementations/2026-08-28-issue-35-consequent-degeneracy.md`,
`tests/test_channel_viability.py`, NC-023 and NC-024 in
`docs/numerical-claims.md`.

> Depends on ADR-010 (the 27-rule grid whose growth surfaced this), ADR-012
> (`ProbabilityClip`'s zero-gradient note), and ADR-014 (the trainer clause 5
> constrains). Does not modify ADR-014's deferral.

---

## ADR-025 — `calibration-data` branch: ledger and collision trees

**Status**: Accepted.

**Context**: ADR-020 fixes the `calibration-data` layout as
`snapshots/YYYY-MM/<backend>/<ISO8601-timestamp>.json` and nothing else.
Two defects found while resolving #45 and #46 cannot be fixed inside
that layout.

First, gaps were unattributable. The workflow's `git diff --cached
--quiet && echo 'No new snapshots'` branch discarded its own evidence:
a quiet stretch looked identical to a stopped poller, and the run
history that could have told them apart expires at ~90 days. Settling
#45 §5 needed a multi-hour reconstruction from git history that a
one-line-per-poll record would have made trivial.

Second, a filename collision was treated as proof that IBM had not
republished, and the payload was silently dropped (before #46, silently
overwritten). That premise is false. #46 §3c documents five gate-level
versions lost under one stamp, and the #45 enumeration showed the
service does not select purely on `last_update_date`. A stamp collision
with differing bytes is real divergence and discarding it is data loss.

**Decision**: Two sibling trees are added to the branch.

    ledger/YYYY-MM.tsv
      poll_time_utc <TAB> backend <TAB> last_update_date <TAB> decision

One row per polled document per run, appended on **every** poll
including those that observe nothing. `decision` is one of `new`,
`duplicate` (canonically identical to the archived copy),
`duplicate-partial`, `collision`, or `collision-unreadable`.

`duplicate-partial` was added 2026-09-02, after the first production
backfill. A sweep re-reads stamps the archive already holds — a query
inside a gap is answered with the document at the gap's opening — and
`fetch_snapshot(historical_at=...)` leaves `configuration` as `None` and
sources `target` from `target_history` rather than the live backend. A
historical re-read of an archived stamp is therefore **never** byte-equal
to the live copy, even when every measurement matches. Compared
whole-document, the first run filed 7 such pairs as `collision`, all 7
with byte-identical `properties`.

A payload comparison alone is **not** the fix, and the first attempt at
one was withdrawn in review. Full equality implies payload equality, so
"identical in full, or else identical in payload" reduces to "identical
in payload" — the extra strictness is vacuous, and two *live* payloads
differing only in `target` would have been discarded rather than
preserved. `duplicate-partial` is therefore gated on two independent
conditions, both required:

1. the run swept a historical window (the workflow passes `IS_BACKFILL`;
   a scheduled poll fetches live and can never explain a difference
   away), and
2. the incoming payload carries the structural signature of the expected
   loss — no `configuration` of its own where the archived copy has one.
   This is directional: a *more* complete payload is never explained
   away, and two live payloads both carry a configuration so they never
   reach the test.

Only then, and only if the **calibration payload** also matches, is the
row `duplicate-partial`: the archived copy is kept untouched and nothing
is written to `collisions/`. That preserves what this tree exists for —
#46 §3c's five lost versions were gate-level data, which lives inside
`properties`.

    collisions/YYYY-MM/<backend>/<stem>.<sha8>.json

Written only on `collision`: the archived copy is never overwritten and
the divergent payload is preserved beside it, named by the first eight
hex digits of its SHA-256. `snapshots/` keeps exactly the layout
ADR-020 specifies; consumers that read only `snapshots/` are unaffected.

**Consequences**:

- Polls that observe nothing now produce a commit, where before they
  produced none in principle and a 1.4 MB rewrite in practice. The cost
  is a ~60-byte append. Commit messages distinguish the two cases
  (`calibration:` vs `poll:`), so the log stops reporting no-ops as new
  data. This reads #46's acceptance criterion as "no snapshot bytes
  rewritten per publish window" rather than "one commit per publish
  window"; the strict version is recoverable by committing the ledger
  only alongside a new snapshot, at the price of reintroducing the
  unattributable gap.
- The ledger outlives Actions run retention, which is the point.
- `collisions/` is expected to stay empty, and a non-empty tree is a
  signal worth investigating rather than routine churn. Backfill is the
  case that nearly broke that property: a re-read of an archived stamp is
  the normal outcome of sweeping a gap, so without the gated comparison
  above those re-reads accumulate here as routine churn. (Not every gap
  produces one — a gap shorter than the step can fall between query
  instants — so the count follows how many archived stamps a sweep
  re-reads, and has not been projected.) That property
  depends on the comparison being **canonical, not bytewise**. Byte
  stability from #46 is not sufficient on its own: the archive predates
  that fix, so every file written before it holds `target.operations`
  unsorted, and `cmp` would classify the first re-observation of any
  archived stamp as a collision — putting routine churn on precisely the
  channel this tree reserves for real divergence. The workflow therefore
  compares through `scripts/canonical_snapshot_digest.py`, which sorts
  `operations` on both sides before hashing. Verified against a real
  pre-fix snapshot: bytewise differs, canonically identical.
- A payload that cannot be parsed for comparison is recorded as
  `collision-unreadable` and preserved rather than discarded. Refusing to
  decide is safer than guessing `duplicate`, which would drop data.
- The comparison runs from the **source checkout against a separate
  worktree** of the data branch (`scripts/file_snapshots.sh`, 2026-09-02).
  Checking the data branch out in place removes `scripts/` — the branch
  holds only `snapshots/`, `ledger/`, `collisions/` and a README — so the
  digest is gone by the time it is called, Python exits 2, and every
  genuine duplicate is misfiled as `collision-unreadable` (PR #50 review,
  blocker). `tests/test_file_snapshots.py` runs the script end to end,
  branch switch included, and pins the `duplicate` / `collision` / `new`
  decisions.
- Partitioning both trees by month keeps each file small enough that
  the per-poll append does not accumulate into a large blob rewrite.

**Source**: #45 (§5 unattributable gaps, and the 2026-08-30 enumeration
showing `updated_before` does not select purely on `last_update_date`),
#46 §3c (five gate-level versions lost under one stamp), ADR-020 (the
layout this extends), `.github/workflows/calibration-poll.yml`,
`scripts/file_snapshots.sh`, `scripts/canonical_snapshot_digest.py`.

> Extends ADR-020. `snapshots/` is unchanged; this entry adds
> `ledger/` and `collisions/` alongside it.

### ADR-025 amendment — 2026-09-05: pipeline-health tree

`health/` is added as a third sibling tree on `calibration-data`:

    health/state-index.tsv
    health/metrics.json
    health/progress.svg

The state index is append-only **in the poll path**, and records one qubit-block
canonical digest for each newly filed snapshot. That digest normalises away each
parameter record's own `date`, by the same rule and the same code as the payload
digest this ADR already relies on: within `properties.qubits` a `date` says when
a value was measured, not what was measured, so a re-measurement that reproduced
the identical value is one device state and a history-endpoint re-stamp is
provenance. The full document digest keeps `date`, deliberately and unchanged,
because the collision path compares two live payloads and any difference there
belongs in front of a human. **One row of this index therefore means "a device
state distinct in its measured values", not "a byte-distinct qubit block".**

`is_new_state` records what the poller could see when it wrote the row and is
not authoritative about chronology: a dispatched historical sweep appends
documents older than rows already present, and the poller marks a state new
whenever its digest is absent from the rows so far. Readers of this index must
derive first sightings from `last_update_date`, as the metrics engine does,
rather than trusting the column. The column stays because it records the
observation and because a malformed one still means the file cannot be trusted.

The dispatched backfill may
regenerate it once in `last_update_date` order (`--rebuild`); this is the only
permitted rewrite and exists because the hourly poller starts appending the
moment this merges, which closes the append path for history and would leave
`is_new_state` permanently mismarked.

The generated JSON and SVG are derived only from the state index and ledger;
scheduled rendering must not traverse `snapshots/`. Candidate training floors
are configuration inputs supplied by the workflow and must be labelled in the
rendered output; no floor value is a literal in the renderer. Each label names
the register row it traces to, and the configured set must bracket the whole
range that row reports rather than a part of it: the renderer scales the
progress bar to the largest configured floor, so dropping the top of a measured
range does not merely omit a tick, it makes the bar read fuller than the
evidence supports.

**`projected_days` and `projected_date` are not registrable claims.** They are a
straight-line extrapolation of a single seven-day count and must never be cited
in `docs/numerical-claims.md`, quoted as a date the project is working toward,
or carried into a runbook expectation. NC-R002 is retired for being exactly
this: a projected floor date that arrived with the gate unmet. The arithmetic is
auditable and the inputs are published beside it, `states_added_7d` included, so
a reader can see how much evidence the number rests on; that is the whole of
what these two fields are for. `states_total`, `documents_total` and
`duplication_ratio` are measurements and may be cited.

The SVG carries **no clock reading**: every figure in it is a function of the
committed index and ledger, plus the position of the two rolling windows FR-5
mandates (the 72-hour poll strip and the 30-day acquisition sparkline).
`generated_at` and the exact `hours_since_last_new_state` live in
`metrics.json` alone, and the SVG renders the staleness as a band. This is what
lets the health workflow commit only when rendered bytes change: a quiet
archive reaches byte-stability within 30 days of its last new state, after
which repeated renders produce no commit at all.

`health/` is written by two workflows in separate concurrency groups, so their
pushes can race. They resolve it by replaying onto the branch tip rather than
by sharing a group, because a shared group lets a render cancel a queued poll
and a cancelled poll writes no ledger row.

The daily renderer uses a depth-one sparse checkout of `health/` and `ledger/`.
The one-time backfill is explicitly dispatched and is the only health operation
permitted to walk `snapshots/`. This amendment preserves ADR-020 snapshot
semantics and ADR-025 ledger decisions.

### ADR-025 amendment status, 2026-09-10: advisor sign-off outstanding

**The 2026-09-05 amendment above is recorded but not ratified. Its status is Open.**

`docs/team.md` makes Dr. Akba's out-of-band sign-off a precondition for a change that
touches ADR ledger semantics, and this amendment is one: it changes what a row in
`health/state-index.tsv` means, and with it the definition behind NC-025. That sign-off
has not been obtained. PR #70 merged without it on 2026-09-10.

This note exists so the deviation is visible to someone reading this file who never sees
that pull request. The amendment text above is left exactly as written; a recorded gap is
a record and a silence is not.

| | |
| --- | --- |
| **Circulated** | Not yet. Brief written as `docs/advisor/2026-09-09-akba-brief/06-olcum-birimi.html`, riding with the 2026-09-09 batch |
| **Travels with** | PR #55's `duplicate-partial` amendment, item 2 of the register. The same question from the other side: what does a ledger record? |
| **Recorded in** | `docs/advisor/2026-09-03-decisions-from-akba.md`, item 14, appended 2026-09-10 |
| **Owner** | Issue #84, which owns the advisor loop and the decisions register |
| **Decision-by** | 2026-09-23 |
| **Reversal cost** | One `workflow_dispatch` with `backfill=true rebuild=true`, one line in `canonical_snapshot_digest.py`, no data loss |

Nothing on the archive is at risk while this is open: the definition change merges zero
states at all three measured refs (894 documents to 504 states, 936 to 537, 994 to 563),
so NC-025 and NC-047 both stand as registered.

This status line is removed only by appending the answer to the decisions register. It is
not cleared by a review, a merge, or the passage of the decision-by date.

### ADR-025 amendment — 2026-09-17: the renderer records that it ran

Appended rather than folded into the 2026-09-05 amendment above, which is left exactly as
written. This changes one clause of it.

That amendment closes by saying that a quiet archive "reaches byte-stability within 30 days
of its last new state, after which repeated renders produce no commit at all." That is
accurate about the SVG and was implemented for **both** generated files: the workflow staged
`health/`, and whenever `health/progress.svg` was unchanged it ran
`git restore --staged health/metrics.json` and exited, committing nothing.

The consequence is the defect this ADR's own Context paragraph records for the poller. With
no commit, `generated_at` does not advance, and a quiet archive becomes byte-indistinguishable
from a renderer that stopped weeks ago. "A quiet stretch looked identical to a stopped poller,
and the run history that could have told them apart expires at ~90 days" is the sentence that
justified the poll ledger; `health/` was added here as the branch's second writer after it was
written, and the principle was never carried across.

**Amendment.** `health/metrics.json` is written on **every** render, unconditionally, on the
same rule this ADR already applies to a ledger row: a scheduled writer to this branch records
that it ran, including when it observed nothing. `health/progress.svg` is unchanged and stays
under the commit-on-change guard, so the clause above still holds for the rendered graphic and
FR-6's churn budget is untouched where it was aimed. Staging an unchanged file contributes
nothing to a commit, so the two coexist in one `git add`.

No new file is added to the tree this amendment enumerates. Because every render now produces
exactly one commit, the commit history of `health/metrics.json` *is* the append-only render
log, and a separate `health/render-log.tsv` was designed and then dropped as redundant with
what git already holds.

Two commit messages now distinguish the cases, so the log stays readable:
`health: refresh pipeline dashboard` keeps its existing meaning, that the graphic moved, and
`health: heartbeat, rendered dashboard unchanged` marks a render that only advanced the
heartbeat.

The heartbeat is read by `scripts/check_dashboard_freshness.py` against
`DASHBOARD_MAX_AGE_HOURS`, registered as NC-053 and derived from the observed render cadence
rather than chosen. The **hourly poller** carries that check, not only the renderer: a process
cannot report its own death, so the alarm must be raised by a job that is still running. It is
the poll job's last step and can never fail it, because a dashboard problem must not cost a
poll or the ledger row that makes scheduler degradation visible.

| | |
| --- | --- |
| **Ledger semantics** | Unchanged. No existing row, column, unit or decision vocabulary is redefined; NC-025's definition and the meaning of a `health/state-index.tsv` row are untouched. What changes is *when* one generated file is committed. |
| **Advisor sign-off** | `docs/team.md` requires Dr. Akba's out-of-band sign-off for changes that touch ADR ledger semantics. On the reading above this does not, so none was sought. **Recorded here as a question rather than assumed**, because the 2026-09-05 amendment is itself still Open on that exact test and a second silent judgement call on the same ADR is what this file exists to prevent. If the reviewer reads the `health/` commit contract as ledger semantics, this needs the same routing as that amendment and must not be merged before it. |
| **Reversal cost** | One revert of the workflow step. No data loss, no rewrite, no dispatch: the extra commits are additive and any already made stay valid. |

### ADR-025 amendment, 2026-09-29: the capture record

**Context.** Issue #54 asked what share of the calibration documents IBM publishes the
archive captures. The ledger this ADR defines cannot answer it: a row exists only for a
document some poll fetched, so a document nobody fetched is absent from every ratio the
ledger can form. NC-058 answered it once, by enumerating IBM's own history for
2026-09-13..20 read-only and diffing the result against the archive: `<= 88.1%` with the
daily sweep live, 27 documents missed, every one superseded within 45 minutes. A figure
measured once and never again is the failure #48 exists to end, so it is now measured daily.

**Amendment.** One file is added to the `health/` tree:

    health/capture.tsv
      day <TAB> last_update_date <TAB> served <TAB> held <TAB> retrieved <TAB> status <TAB> step_hours <TAB> run_id

Append-only, one row per document proven to exist on an enumerated UTC day. What it
measures is what the **unattended** pipeline retrieved, not what the archive holds: a
document is `retrieved` when a ledger row from a *scheduled* run names it, with any
decision, since a scheduled run that found a document already filed would otherwise have
filed it. A row belongs to a dispatch when its `poll_time_utc` falls inside the execution
interval of a job of a `workflow_dispatch` run of `calibration-poll.yml`, read from the
Actions jobs API (every attempt). Job intervals, not run windows: a run queued behind
another in the concurrency group keeps its creation time as its run-level start (observed
in run 37199708102), so a run window would claim the scheduled run it waited behind (PR
#105 review, round 2). The group serialises the runs, so their jobs never overlap: at
`calibration-data` @ `0c798dc`, the 600 job intervals since 2026-09-02 do not overlap and
596 of 596 ledger poll times fall inside exactly one of them. `status` is `captured`,
`MISSED` (IBM serves it and the archive does not hold it) or `archived_not_served`, the
vocabulary of the committed evidence TSVs, plus `backfilled` (held only because a dispatch
filed it, counted as missed, so a manual backfill can never raise the figure) and
`no_documents`, one sentinel row for a day on which nothing existed, so that an empty day
is recorded instead of re-enumerated forever. Both `backfilled` and the "any decision"
rule come from the PR #105 review, as does the next guarantee: a day measured before the
job is stopped reaches the branch, because the enumeration step has its own timeout inside
the job's, the commit step runs `always()`, and every write is an atomic file replace. Its writer is a new `capture` job in
`calibration-health.yml`, which enumerates each *settled* day (`today - 3`, the newest day
both of its daily sweeps have covered) at 15 minutes, finer than the sweep's 1 h so that it
does not share the sweep's blind spots, and catches up at most three missed days per run.
It is the only writer of this file, which keeps `scripts/push_with_retry.sh`'s
one-tree-per-writer replay rule intact. `render` reads it and publishes `capture_7d` with
the evidence it rests on (`capture_days_7d`, `capture_exist_7d`, `capture_missed_7d`,
`capture_backfilled_7d`), and
a failed capture never costs the render, because the render is the heartbeat NC-053 reads.

The job records and never recovers: a `MISSED` row names a document still inside the 60-day
retention (NC-026) and leaves the decision to backfill it to a person. A job that healed
what it measured would make its own figure read 100% by construction, which is how NC-032
became vacuous.

| | |
| --- | --- |
| **Ledger semantics** | Unchanged. No existing file, row, column, unit or decision vocabulary is redefined; the ledger and `health/state-index.tsv`, which the job only reads, and NC-025's definition are untouched. What changes is that the branch gains a third writer and a file only it writes. |
| **Advisor sign-off** | Not sought, on the same reading as the 2026-09-17 amendment above, and **recorded as a question rather than assumed** for the same reason: the 2026-09-05 amendment is still Open on this test. If the reviewer reads a new `health/` file as ledger semantics, this needs that amendment's routing and must not merge before it. |
| **Reversal cost** | Remove the `capture` job and the `needs` entry. `health/capture.tsv` stays on the branch as history; the renderer reads a missing or stale file as "not yet measured", never as zero. |

### ADR-025 amendment, 2026-11-15: primary and derived records, and what a state is

Appended rather than folded into the 2026-09-05 amendment, which is left exactly as written. This
records the answer to register item 14 (`docs/advisor/2026-09-03-decisions-from-akba.md`, entry of
2026-11-15): File 06's team decision on Issue #84 (comment 5885407524, section 1), signed under Dr.
Akba's delegation for the pipeline ADRs.

**What a state is (File 06, Q1).** A distinct `qubit_digest` is a device state. A row of
`health/state-index.tsv` is one filed snapshot path, not a state, and a count of states is the number
of distinct states observed at the project's polling cadence. The digest definition (each parameter
record's `date` stripped) is unchanged. In meaning this replaces the 2026-09-05 amendment's sentence
"One row of this index therefore means 'a device state distinct in its measured values'"; that
sentence stays above as written.

**One rule for the whole branch (File 06, Q2).** This broadens the single rewrite the 2026-09-05
amendment allows into a rule for every tree on `calibration-data`:

- primary observations, `snapshots/` and `ledger/`, are append-only at the tip and corrected only by
  appended, dated notes;
- derived views, `health/`, may be rebuilt deterministically under a named definition version;
- inboxes, `collisions/`, are cleared only with a dated note.

**`is_new_state` and `--rebuild` (File 06, Q3).** In File 06's words: "Confirmed, and it is never
overwritten. Readers derive first sightings from `last_update_date`. `--rebuild` is only for a
digest-definition change or a malformed index." This replaces the 2026-09-05 amendment's "may
regenerate it once in `last_update_date` order (`--rebuild`); this is the only permitted rewrite"
with the two conditions under which `--rebuild` may run. For `health/state-index.tsv` it is narrower
than the derived-view rule above, because `is_new_state` records what the poller could see when it
wrote the row, an observation that a rebuild would overwrite (File 06, section 2.3).

| | |
| --- | --- |
| **Ledger semantics** | Changed in wording and in rule: it restates what a `health/state-index.tsv` row means and sets the rewrite rule for every tree on the branch. No file, row, column or digest changes. |
| **Advisor sign-off** | Given: register item 14, signed by @mertefesensoy on 2026-11-15 under Dr. Akba's delegation for the pipeline ADRs (the register's entries of 2026-11-15). |
| **Not yet built** | File 06's merge counter in `health/metrics.json`, and NC-060's dependency on the stripped definition; both are carried by Issue #109. The `file_snapshots.sh` warning that Q3 contradicts is Issue #93. |

### ADR-025 amendment status, 2026-11-15: the four amendments signed

The 2026-09-10 status note above, and the advisor sign-off rows of the 2026-09-17 and 2026-09-29
amendments, are left as written. Each asked for an answer in the decisions register. The answers are
there now, each signed on 2026-11-15 by @mertefesensoy under Dr. Akba's delegation for the pipeline
ADRs (the register's entries of that date).

| Amendment | Register item | Answer |
| --- | --- | --- |
| The `duplicate-partial` rule (added 2026-09-02, PR #55) | 2 | Stands as written |
| The pipeline-health tree (2026-09-05, PR #70) | 14 | Stands, with File 06's corrected wording, appended above as the 2026-11-15 amendment |
| The renderer records that it ran (2026-09-17, PR #102) | 16 | Stands as written |
| The capture record (2026-09-29, PR #105) | 17 | Stands as written |

ADR-025's `**Status**` line, `Accepted.`, is unchanged. What was open was the ratification of these
amendments, and it is answered here.

---

## ADR-027 — Calibration training target

**Status**: Accepted.

**Context**: The single-qubit amplitude-plus-phase-damping channel needs one
supervised target derived from archived IBM calibration data. Without an
explicit derivation, training, anchored consequents, and the thermal reference
can disagree on formulas, missing data, or gate duration.

**Decision**: For gate duration $t$ and a qubit's $T_1$, $T_2$, use

$$
\gamma = 1 - \exp(-t/T_1), \qquad
\lambda = 1 - \exp[-t(2/T_2 - 1/T_1)].
$$

Accept only $T_2 \leq 2T_1$. Reject each qubit by its first applicable reason:
missing/non-finite $T_1$, missing/non-finite $T_2$, missing/non-finite gate
duration, non-positive physical values, then $T_2 > 2T_1$. Rejected rows retain
their positional alignment with a NaN target and false usable mask.

The snapshot target is the mean of usable per-qubit targets; standard deviation
and the 10th, 50th, and 90th percentiles are retained. It is deliberately not
the target evaluated at mean $T_1$/$T_2$, because the mapping is nonlinear.
`training.targets.gate_lengths` reads only the requested one-qubit gate from
the raw `properties.gates` envelope and requires the `ns` gate-length unit.

A train/validation split is cut at a **snapshot boundary**, never inside one:
`TrainingSet.time_split(cut)` sends rows with `timestamp < cut` left and
`>= cut` right, so rows sharing a timestamp always stay together. NC-028 is the
precedent. Its −0.585 R² was measured across a 20-day time split, and a cut
placed inside a snapshot proved sensitive to the order of that snapshot's rows,
while a cut placed between snapshots cannot be moved by any ordering. The split
raises rather than returning an empty side, because a silently empty validation
set is worse than a crash.

**Not the target.** Two other quantities are *evaluation references* in phase 3
and explicitly not regression targets:

- **(B)** a distribution-level target derived from reference-simulation counts,
  and
- **(C)** hardware counts.

Both are how a fitted model is *judged*; neither is what it regresses onto.
Conflating them would let a model be trained against the same counts it is
later scored on, and would silently change the target's units and support.

**Consequences**: The proposal supplies one testable target to Issue #58's
reference model and a future trainer. It deliberately introduces neither a
multi-qubit, readout-error, nor non-zero-excited-population target: the current
projector installs only a single-qubit channel, while readout error is an
outside-the-channel measurement effect. On the fixture, the readout-error
median is $2.191162109375 \times 10^{-2}$, the `sx` gate-error median is
$3.110293362374808 \times 10^{-4}$, and mean $(\gamma, \lambda)$ is
$(1.7266737044123665 \times 10^{-4}, 6.630210259092216 \times 10^{-4})$
(NC-040). The target is raw-space; existing inference projection remains
responsible for probability clipping.

The snapshot aggregate is not a per-qubit training table and is not a richer
feature-extractor decision under ADR-013. A future target-side upgrade may pair
a per-qubit table with a per-qubit extractor, but must make that separate
decision here. `HybridANFISTrainer`, its synthetic CLI, and synthetic smoke
records are Issue #60 work: they must not land under this ADR while ADR-014 is
Deferred and the NC-025 state-count gate is unmet.

**Evidence**: `tests/training/test_aer_pin.py` matches Qiskit Aer's zero-temperature
`thermal_relaxation_error` under `SuperOp` comparison across both Aer branches
at 24 ns and 60 ns. NC-036 records maximum error below $10^{-12}$; NC-035 and
NC-038 record the fixture's 24 ns gate duration and usable-row count. NC-039
records the nonzero mean-of-targets versus target-at-mean-features gap.

**Pending decisions**: None remain for this entry. D1 (the raw-space target),
D3 (the ordered skip rule above, with `snapshot_target` returning `None` rather
than raising when no qubit is usable) and D4 (the mean of per-qubit targets)
are recorded in `docs/advisor/2026-09-03-decisions-from-akba.md` as the
2026-10-21 item 1 entry, approved by @mertefesensoy under Dr. Akba's
fuzzy-engine delegation, which is the entry directly before it. D2, the raw
`properties.gates` parsing, was withdrawn from the advisor ask as register
item 1b, an internal ownership question between @mertefesensoy and
@BahaJarad, so it has no entry. One obligation stays outside this ADR's
status: Issue #58's `benchmarks/reference.py` must apply the same ordered rule,
so that the target and the reference model agree on which qubits exist. At
PR #79's head `5400702` it does not: it has two skip reasons and raises
`ValueError` on a non-positive $T_1$ or $T_2$ and on a missing `gate_length`,
where `training/targets.py` counts `nonpositive` and `gate_length_missing`.
That stays Issue #58's obligation whatever happens to PR #79.

**Source**: Issue #57; `docs/decisions/drafts/ADR-027-calibration-training-target.md`;
`src/superconducted/training/targets.py`; `tests/training/test_targets.py`;
`tests/training/test_aer_pin.py`; ADR-008, ADR-012, ADR-013, ADR-014, ADR-017,
ADR-020, and ADR-024 clause 5 — the warm-start obligation the `TSKTrainer`
docstring carries, which a trainer must either satisfy or replace with a
recorded mechanism of its own. NC-028 is cited above for the split rule.

> Advisor decision · 2026-10-13 · D1, D3 and D4 accepted by @mertefesensoy
> under Dr. Akba's fuzzy-engine delegation, announced on Issue #57 (comment
> 6140571135, decision C and step 3). Recorded on 2026-10-21 in
> `docs/advisor/2026-09-03-decisions-from-akba.md` as the item 1 entry, after
> the delegation entry it rests on, and posted first on Issue #84 (comment
> 6312713600). D2 was withdrawn from the ask (register item 1b). The Status
> moved from Open to Accepted on that record.

> Editorial · 2026-10-21 · With the Status flip, the decision label here was
> normalized to **Decision**; it had carried the provisional form reserved for
> Open and Deferred entries. The Evidence line's test path was corrected from
> `tests/test_aer_pin.py` to `tests/training/test_aer_pin.py`: PR #69 moved the
> file there (`6daa8897`) before merging, and the Source line already gave the
> new path. The decision text itself is unchanged; this records the two fixes
> only, not a revisit. See Issue #84.

> Revisited · 2026-10-23 · PR #79 added a skip-rule alignment to
> `benchmarks/reference.py` on 2026-10-21 (`6b39bcdf`, unchanged at its head
> `e15c0479` on 2026-10-23); whether it meets Issue #58's obligation above is
> decided in #58's review.

> Revisited · 2026-10-26 · D3's reference half. PR #79 merged on
> 2026-10-24 (`a0ea1161`) and Issue #58 closed. `benchmarks/reference.py`
> applies this entry's per-qubit reasons in its order (`t1_missing`,
> `t2_missing`, `nonpositive`, `t2_exceeds_2t1`), with two exceptions that
> @mertefesensoy accepts, scoped as follows (PR #120 reviews 5651296140 and
> 5651466405): (1) a missing or negative gate duration rejects only that
> `(gate, qubits)` entry, so a qubit whose `sx` duration is missing or
> negative is excluded from the training target but keeps its other timed
> gates in the reference; a zero duration stays permitted on both sides;
> (2) with no usable qubit the reference raises `ValueError`, where
> `snapshot_target` returns `None`. The two modules therefore reject the same
> qubits only where every qubit has a finite, nonnegative recorded `sx`
> duration, the reference is built on the same qubit selection, and no
> duration overrides are passed (`tests/test_reference.py`:
> `test_reference_matches_training_targets_per_qubit` and
> `test_sx_length_gaps_are_qubit_level_in_targets_and_gate_level_here`).
> The obligation is met on these terms; no implementation changes.

---

## ADR-028 — Physical-gate eligibility as an injected policy

**Status**: Open.

> **NOTE ·** The id is claimed at merge time per `docs/team.md`. ADR-027 is the
> highest in this ledger and there is deliberately no ADR-026 (recorded in
> `docs/state-of-the-project/2026-09-09-cycle-2-close.md`), so ADR-028 is the
> next free id. No other open PR claimed it on 2026-09-18. Renumber if one
> lands first; `scripts/check_ids.py` catches a collision but cannot say which
> claimant should move.

**Context**: `ChannelProjector` builds a channel for a `(gate_name, qubits)`
pair but deliberately ignores `gate_name` while doing so, and
`channels/kraus.py` is LOCKED. Something else therefore has to decide *which*
instructions are physical enough to carry noise at all. Issue #73 posed this as
a decision with two candidate sources: the calibration snapshot's
positive-duration single-qubit records, or an explicit injected allowlist.

**Decision**: The authority is the calibration snapshot, behind an ABC.
`GateEligibilityPolicy.eligible_operations(snapshot)` returns a frozen set of
`(gate_name, physical_qubits)` pairs. `CalibrationGateEligibilityPolicy` is the
shipped implementation and admits a single-qubit gate exactly when its
`properties.gates[*].parameters[gate_length]` record is strictly positive.
Implementations must be pure in the snapshot, so a caller may resolve the set
once per model, and `FuzzyNoiseModel` does.

An allowlist was rejected as the *default*: it is a second place to keep the
device's physics, it drifts silently when the backend recalibrates, and it
cannot express a per-qubit fact. It remains available by injection, which is
what the ABC is for and what
`test_prepare_uses_an_injected_gate_eligibility_policy` pins.

**Consequences**:

- A virtual `rz` is excluded on physical grounds, because its recorded
  `gate_length` is 0 ns on all 156 qubits of the reference snapshot, not
  because its metadata is missing. `delay` and Aer save instructions are
  excluded because they have no `properties.gates` record at all.
- Eligibility is qubit-aware: a gate calibrated on one qubit does not authorize
  the same gate on another.
- The returned qubit indices are **physical**, while `FuzzificationStrategy`
  matches them against an instruction's **positional** index in
  `circuit.qubits`. The two agree only under a trivial layout. This is benign
  in magnitude today, because `crisp_params` is snapshot-global, but not in
  presence: a qubit the calibration does not cover is silently ineligible.
  Per-qubit channels (ADR-013) would make it both, and this clause is the
  warning for whoever opens that.
- A missing or non-positive record fails closed. A *corrupt* one fails loudly,
  because `training/targets.py::gate_lengths` raises `CalibrationParseError`
  first. Treating unparseable calibration as physical is the worse failure.
- **Every multi-qubit gate is categorically ineligible**, whatever its
  calibrated duration, because `gate_lengths` filters `len(qubits) != 1`. On the
  reference snapshot `cz` carries a positive 68-88 ns `gate_length` on all 352
  of its records and still never enters the eligible set. Today that matches
  `ChannelProjector`, which is single-qubit only, so nothing is lost. But #58's
  reference model *does* cover `cz` (its `basis_gates` are
  `{cz, id, rx, rz, sx, x}`), so a residual engine-versus-reference scope
  difference survives this fix, on two-qubit gates instead of virtual ones.
  Whoever implements a multi-qubit channel under ADR-008 must change **this
  policy** as well as the projector; changing only the projector will leave the
  channel unreachable and the failure will be silent, because an ineligible pair
  simply yields no error.
- The eligible set can be empty, or can fail to intersect the circuit, and both
  produce a `NoiseModel` that installs nothing while every call still succeeds.
  `prepare()` warns in both cases rather than raising, because an `rz`-only
  circuit is legitimately noise-free. See the ADR-021 amendment above.

**Source**: Issue #73; PR #96; `src/superconducted/interfaces.py`
(`GateEligibilityPolicy`); `src/superconducted/integration/aer_factory.py`
(`CalibrationGateEligibilityPolicy`); `tests/test_noise_gate_eligibility.py`;
`docs/implementations/2026-09-12-issue-73-physical-gate-noise-filter.md`.
Related: ADR-002 and ADR-021 (the DI contract), ADR-007 (fuzzification
placement), ADR-013 (per-qubit features), Issues #58 and #74 (where the circuit
is compiled).

---

## ADR-029 — Public calibration archive as a training-set source

**Status**: Open. Evaluation implemented locally for Issue #122 on 2026-11-08;
final adoption is pending the lead's recorded approval. The lead's 2026-10-23
acceptance of the three provenance rules, recorded in the draft, is approval
of those rules as the basis for evaluation, not a final adoption verdict.

**Authoring record**:
[`docs/decisions/drafts/ADR-029-public-calibration-archive-as-training-source.md`](decisions/drafts/ADR-029-public-calibration-archive-as-training-source.md).
The draft's corrected NC-078 count supersedes Issue #122's original count.

**Context**: A public event table can supply earlier device states, but cannot
reproduce every omission or the target/configuration of an IBM document. It
must not enter ADR-020's IBM-only archive or ADR-025's ledger.

**Decision proposed for adoption**:

- Permit an explicit second training reader for `ibm_fez` only. Replay hourly
  from 2026-01-31T00:00:00Z until the earlier of the selected IBM archive's first
  timestamp and NC-078's exact boundary, 2026-05-13T12:13:22Z. The latter is the
  first IBM document, rather than midnight at the start of that date.
- Pin `phanerozoic/qiskit-calibration-drift` to revision
  `0c298c2ba07f9b230a81a0e5fa8d993dcd2cf37d` and parquet SHA-256
  `dbb53131a6c2c96732e5be070c6ad1621b7d90cb052298975d78d6bbd86fcc73`.
  Check the bytes before reading any data columns. Never request `SN`.
- Multiply T1/T2 below 0.01 archive microseconds by 1e6; drop qubit 72's T1/T2;
  retain the first observed value per calibration stamp. Replay as of
  `calibrated_time`, not `observed_time`. Completeness requires the draft's
  five fields on every non-excluded qubit before distinct-state counting.
- Keep source, revision and public-file hash in the evidence rows. Retain IBM's
  document digest and use NC-078's all7 projection only to remove public
  overlap. IBM remains authoritative even when its representative is unusable.
- For both sources, reject per-qubit training targets whose SI T1/T2 falls
  outside NC-041's inclusive p1/p99 box widened multiplicatively by factor 1000:
  lower bound divided by the factor, upper bound multiplied by it. The data
  owner initially selected factor 10 on 2026-11-08. The 2026-11-11/12 PR #150
  reviews found it excluded real weak qubits and proposed factor 1000 instead.
  The implementation uses that proposal; final adoption remains Open.
  Count `coherence_implausible` separately before the T2 <= 2*T1 check.
- Require at least 100 usable per-qubit targets for a public training row.
  This coverage threshold is separate from NC-078's completeness/state count;
  rejected representatives count as `target_coverage_insufficient` in the audit.
- Survey quantiles by source before fitting. Report both source choices on the
  same IBM-only chronological holdout, measuring membership grids on each
  fit's training rows. Include each training-target-mean constant baseline on
  that same holdout. These exploratory fits are not informative evidence of a
  source improvement yet and are not hardware results.
- Attribute Charles C. Norton and the dataset under CC-BY-4.0. State that neither
  party has checked IBM's redistribution terms for `backend.properties()` output.

**Consequences**: The reader is opt-in for evaluation and never writes to the
archive. The unit-error guard must preserve real measured IBM qubits and the
reference/target agreement checks; tightening it into a training-tail filter
would change ADR-027's target and requires a separate decision.
The source survey is equal-weight over distinct kept states, whereas NC-041's
dated survey was file-weighted. No dated evidence is replaced and no result is
claimed canonically verified before the desktop batch.

**Evidence**: `docs/evidence/issue-122-training-set/`, including the pinned
source TSV, source-tagged quantiles and the fit comparison;
`docs/implementations/2026-11-08-issue-122-public-training-source.md`.

---

## ADR-030 — Kraus projector boundary: gate-name agnostic, parameters rejected not clipped

**Status**: Accepted.

> **NOTE ·** Accepted on 2026-11-11 by the condition its draft set: approval from both
> owners of the LOCKED module `channels/kraus.py`. @bengisucvd, primary owner, approved
> PR #136 at `76ab3950` (review 5849593436). @BurakOztekin, secondary owner, wrote the
> draft and the change. The lead approved the same commit (review 5822740472). PR #136
> merged as `cd277a64`. The Context, Decision and Consequences below are the draft's,
> copied as written, with one Consequences bullet added from the primary owner's review
> and marked as added.

> **NOTE ·** There is no ADR-029 in this ledger yet. That id is held by the draft
> `docs/decisions/drafts/ADR-029-public-calibration-archive-as-training-source.md`, on
> `main` since PR #121, and PR #150 proposes its ledger entry as Open. ADR-030 therefore
> lands before ADR-029. `scripts/check_ids.py` reports no collision.

**Context**: Issue #58 found two unresolved contracts in
`KrausChannelProjector`:

1. `_SINGLE_QUBIT_GATES` was declared but never consulted; `project()` took
   `gate_name` and behaved identically for every name.
2. `_amplitude_damping_kraus` / `_phase_damping_kraus` clamped `gamma` and
   `lambda` into `[0, 1]`. That duplicates ADR-012's pipeline-level
   `ProbabilityClip`, changes values when a caller deliberately chooses
   `IdentitySquashing`, and mapped NaN to `1.0` (maximal damping) while
   `integration.aer_factory.is_identity_damping` classifies the same NaN vector
   as degenerate.

**Decision**:

- *Gate names*: the unused constant is deleted. The projector is documented as
  name-agnostic. Gate eligibility lives exclusively in
  `FuzzyNoiseModel.prepare()` through the injected policy (#73, ADR-028), so
  there is one filter, not two.
- *Parameter domain*: `gamma` and `lambda` must be finite and in `[0, 1]`;
  anything else raises `ValueError`. The channel boundary never repairs input.
  Clipping remains the squashing stage's responsibility (ADR-012).

**Consequences**:

- Every in-range channel is unchanged (SuperOp difference < `1e-12`, pinned in
  `tests/test_kraus_boundary.py`).
- A pipeline using `IdentitySquashing` that emits values outside `[0, 1]` now
  fails loudly at `project()` instead of silently clipping. For an eligible
  gate, `FuzzyNoiseModel.prepare()` propagates that `ValueError`.
- ADR-008's normalization strategies still see only valid CPTP-by-construction
  candidate sets.
- `is_identity_damping` still reports a NaN vector as identity; when `prepare`
  encounters an eligible gate, the projector rejects that vector and
  `prepare` raises instead of installing or silently skipping its channel.
- A vector with fewer than two entries is rejected too. `project()` already raised
  `ValueError` for it (`crisp_params must contain at least 2 entries`), and `prepare()`
  used to swallow that, because it caught `ValueError` beside `NotImplementedError`. It
  now catches only `NotImplementedError`, so a short vector on an eligible gate stops
  `prepare()`. Pinned by `test_prepare_propagates_invalid_projector_parameters` (the
  `[0.1]` case) in `tests/test_noise_gate_eligibility.py`. *Added on 2026-11-11 from the
  primary owner's review (5849593436); not in the draft.*

**Source**: Issue #75, raised by Issue #58; PR #136 (`f692d85e` the tests first, then
`a5d74612` and `76ab3950`); `src/superconducted/channels/kraus.py`
(`KrausChannelProjector`); `src/superconducted/integration/aer_factory.py`
(`FuzzyNoiseModel.prepare`); `tests/test_kraus_boundary.py`;
`tests/test_noise_gate_eligibility.py`; the draft
`docs/decisions/drafts/ADR-030-kraus-projector-boundary.md`.
Related: ADR-012 (the squashing stage owns clipping), ADR-008 (normalization), ADR-028
(gate eligibility), ADR-021 (the factory).
