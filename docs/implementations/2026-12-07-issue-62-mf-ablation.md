# 2026-12-07: Issue #62 membership-function ablation runner

## Problem / Motivation

ADR-019 requires the same calibration snapshot, benchmark circuits and noise pipeline for
every membership shape. Counts fluctuate with the simulator seed, so the comparison first
measures shot noise and checks whether either mode can resolve a known shift in the damping
parameters. 

## What changed

| File | Change |
| --- | --- |
| scripts/mf_ablation.py | Runs both modes and both reference scopes, writes the evidence bundle and loads schema-v1 rule bases. |
| tests/test_mf_ablation.py | Checks grids, model serialization, evidence, resolution, clamp and damping guards, and the Aer harness integration. |

## Implementation approach

The runner resolves the archive ref to a commit, reads the snapshot with Git, and uses the
committed feature survey to build the anchored quantile grids. The archive-unit adapter wraps
the SI vectorizer so feature extraction, clamping and anchor targets agree on microseconds
for T1 and T2 and dimensionless readout error. Each ensemble uses the same post-gate
fuzzification and channel projection. Its identical members contribute additional counts
shots. The clamp report counts the single snapshot once and separately records the number
of member extractions.

The post-gate audit records instruction and qubit keys on the actual noise models prepared
by the harness. Every member must install noise on each measured circuit. The runner passes
the standard Qiskit gates from the reference basis to the harness. The archive also lists
custom operations such as reset_2, which Qiskit cannot accept as basis names in that API.
Both reference scopes and their effective bases are recorded in the manifest.

## Mathematical / Statistical details

The Gaussian anchor grid supplies the minimum and maximum bias of each target component.
The probe adds the larger of the anchor range and the snapshot's per-qubit standard deviation
to each component, then compares the two grids against the same relaxation reference in both
modes. Density-matrix diagonal Hellinger uses the normalized computational-basis diagonals.
The density-matrix probe resolves a circuit when the Hellinger or fidelity difference exceeds
1e-12. The counts probe compares the Hellinger difference with the measured floor.

For each shot total the floor pairs each seeded reference sample with the next sample in a
cycle. It records the mean and maximum absolute deviation from each metric's self-comparison
value. The larger maximum across the reference and engine shot totals governs counts
resolution. Ranking uses mean Hellinger across the suite and reports fidelity leadership
among ties. A named winner requires the next Hellinger score to clear the applicable margin.

## Design decisions

The provisional defaults are density-matrix primary, single-qubit relaxation for ranking,
four qubits, Clifford depth three and ansatz reps two. The anchored Gaussian grid supplies the
baseline. The IT2 grid uses the survey's median per-qubit spreads. The anchor gate duration is
the median usable sx duration in the selected snapshot. The manifest records these inputs and
the code commit plus the runner's SHA-256, which identifies the script during an uncommitted run.

The full-device scope measures the gap to the broader reference. Its counts rows can include
readout effects. Density-matrix rows describe the state before measurement.

## Verification

Run from the repository root in an activated project environment. Use two fresh output
directories for the same archive commit and CLI parameters.

~~~powershell
$archive = 'b6c5cc031889fe859cc08e78c37c06cb9786ff89'
$snapshot = 'snapshots/2026-09/ibm_fez/20260902T045624000000Z.json'
$env:OMP_NUM_THREADS = '1'
python -m scripts.mf_ablation --ref $archive --snapshot $snapshot --out data/ablation-a
python -m scripts.mf_ablation --ref $archive --snapshot $snapshot --out data/ablation-b
foreach ($file in 'results.tsv', 'floors.tsv', 'probe.tsv') {
    $a = (Get-FileHash "data/ablation-a/$file").Hash
    $b = (Get-FileHash "data/ablation-b/$file").Hash
    if ($a -ne $b) { throw "$file differs" }
}
python -m pytest tests/test_mf_ablation.py
ruff check scripts/mf_ablation.py tests/test_mf_ablation.py
ruff format --check scripts/mf_ablation.py tests/test_mf_ablation.py
mypy --strict
~~~

The two bundles should contain identical TSVs. The manifest timestamps and wall times are
specific to each invocation. When both probes fail, the runner exits with code 2 and
writes the floor and probe evidence with a header-only results TSV. Use --probe-only for a
timing or resolution pass. For the three-way comparison, add --rule-base and the trained
model path. The model's coefficients must use the same raw archive feature units as the
baseline; standardization constants are recorded as training metadata.

The local results are provisional pending the desktop batch and the ADR-019 review.

## Related docs
- [Issue #62](https://github.com/SuperconducTED/superconducted-noise-engine/issues/62)
- [ADR-019 and ADR-009](../decisions.md)
- [Benchmark certification merge and rerun](2026-10-21-benchmark-certification-merge-and-rerun.md)
- [Feature survey evidence](../evidence/feature-distribution/README.md)

## 2026-12-11: the lead's fixes after his review (plan)

The lead reviewed this branch at `0936ff21` on 2026-12-11 and chose to make the fixes on the branch himself ("make
the fixes ourselves"), then report back to the author and ask Burak to review. This section is the plan, written before
the tests and the code. Commits on this branch from here on are the lead's.

### Problem / Motivation

What the review found (laptop, provisional), each item read in the code at `0936ff21`:

1. **A 432-file copy of the repository is committed.** `.decision2-3e3f6cbeb07a4aee93cb860e00fb7db7/` (with a
   `source.tar` and `decision2-local.tsv`) was added in `36a1b932`, removed in `bd5a46c8` and re-added in `0936ff21`.
   The real change is three files. All six of the code-quality bot's warnings are inside the copy.
2. **`TanhMF` and `TanhBellMF` are the same model in this run.** The committed survey gives `equal-slope` for all three
   features, and for that strategy `fuzzy/parameterization.py` builds `TanhMF` from `TanhBellMF`'s mapping and states
   that "the two shapes coincide exactly". All 40 of their rows in a full run are byte-identical, and at 2,000 random
   points in the survey box their crisp outputs differ by exactly 0 (against up to 1.7e-5 between `TanhMF` and
   `GaussianMF`). The table shows two candidates, and had a tanh shape led, `rank` would have reported a tie ("Margin
   does not exceed 1e-09"), which reads as the instrument's verdict when it is one model counted twice.
3. **One guard failure loses the whole run.** `_validate_members` (FR-5), `_AuditedPostGate.install` (FR-7) and
   `run_shape`'s non-finite check raise `ValueError`; `main` does not catch them and writes evidence only at its end, so
   the floors and the probe are lost too. FR-5 says "abort the shape row" and FR-7 "refuses to emit a row".
4. **The tests miss what the spec cares about.** No test of FR-7's refusal; the `resolved = yes` branch never runs;
   `rank` is tested in counts mode only; the target is synthetic, so `feature_target_fn(..., coherence_unit="us")` at
   the median `sx` length is untested; no FR-11 byte-identity test.
5. **The manifest asserts what it could record.** `code_commit` is written from a dirty tree too; the survey that sets
   every membership function and the clamp bounds is recorded by path only, with the operating system's separator
   (`docs\evidence\...` on Windows); `OMP_NUM_THREADS`, which the verification relies on, is not recorded;
   `ranking.shapes` is the input order, not a ranking.
6. **This record** was named `issue-63` (the training-set builder) and began with a UTF-8 byte-order mark; fixed in
   `593c3861`, a rename.

### What changes (planned)

| File | Change |
| --- | --- |
| `.decision2-3e3f6cbeb07a4aee93cb860e00fb7db7/` | Removed, all 432 files, in its own commit. |
| `scripts/mf_ablation.py` | `ShapeRowAborted(ValueError)` for the three guards; `collect_shape_rows` runs each model in turn and records an aborted model with its reason instead of stopping; `identical_models` finds models whose crisp outputs are exactly equal; `rank` counts each such group as one candidate and returns `candidates`, best first; `snapshot_target_fn` holds the target wiring `main` had inline; the manifest gains `code_dirty`, the survey's POSIX path and SHA-256, `omp_num_threads`, `identical_models` and `aborted_shapes`; exit 3 when a model was aborted. |
| `tests/test_mf_ablation.py` | Tests for each of the above, the FR-7 refusal, the `resolved = yes` branch, density-matrix ranking with its ratio, and FR-11 byte identity; the counts-mode ranking test reads `candidates`. |
| `docs/evidence/mf-ablation/review-fixes-2026-12-11/` | The failing run before the code, the mutation script and its run, the gates, and the two full runs' hashes. |
| this file | This section, then its results. |

Not changed: `src/` (NFR-5), the harness, the TSV schemas (FR-8's columns), and every number a run writes into
`results.tsv`, `floors.tsv` and `probe.tsv`.

### Implementation approach

- **Aborting one model, not the run.** The three guards raise `ShapeRowAborted`, a subclass of `ValueError`, so the
  existing tests that expect `ValueError` still hold and nothing else is caught. `collect_shape_rows` gathers one
  model's rows for every scope and mode into a local list and adds them to the run's rows only when all succeed. A
  model that raises `ShapeRowAborted` contributes no rows; its reason goes to `aborted_shapes` in the manifest. The
  ranking sees only completed models. Evidence is written as before, and `main` returns 3 when any model was aborted
  (2 still means no mode resolved; 0 a clean run). Any other exception still stops the run: only the guards' own
  refusals are row-level.
- **Identical models.** `identical_models(models, points)` evaluates each model's crisp output (its own defuzzifier:
  weighted average for type-1, Nie-Tan for interval type-2) at every survey row and at the snapshot's clamped feature
  vector, and groups models of the same type whose outputs are equal with `np.array_equal` at every point. Exact
  equality, not a tolerance: the question is whether two names are one model, and the library builds them identically.
  `rank(..., identical=groups)` replaces each group by one candidate named `"TanhMF = TanhBellMF"`, read from the
  group's first member. The rows of both models stay in `results.tsv`; a published row is never dropped (FR-8).
- **`candidates`.** `Ranking.shapes` becomes `Ranking.candidates`, sorted by mean distance, best first, ties in input
  order.
- **The target.** `snapshot_target_fn(snapshot)` returns the target, the median usable `sx` length and the per-qubit
  spread; `main` calls it. A test compares it with `feature_target_fn(x, t_seconds=median, coherence_unit="us")`
  computed independently on the fixture.
- **The manifest.** `code_dirty` is `git status --porcelain --untracked-files=no` non-empty, so an output folder inside
  the clone does not mark the second run dirty. `survey` is the path as given, written with `/`, beside
  `survey_sha256` of the file's bytes. `omp_num_threads` is the environment's value or null.
  `density_matrix_shots_field` stays: it states the harness's documented convention ("carry `shots=1` because no
  sampling occurred", `benchmarks/harness.py`), and `run_benchmark` returns metric rows, not the results that carry it.

### Mathematical / Statistical details

No figure changes. In #62 section 6.4's notation, for a candidate `s` in the primary mode: `Hbar_s` is the mean over
the circuits of `diagonal_hellinger` (density matrix) or `hellinger` (counts), and `Fbar_s` the mean `state_fidelity`.
The winner is `argmin Hbar_s`; it is named only when `Hbar_runner_up - Hbar_winner` exceeds the threshold (`1e-9` in
density-matrix mode, the largest counts floor in counts mode), and in density-matrix mode the ratio
`(Hbar_runner_up - Hbar_winner) / mean_c |H_a,c - H_b,c|` over the probe's circuits is reported beside it. A group of
identical models is one `s`. The `resolved` column keeps its rule: a mode resolves when the probe separates on **any**
circuit, and a row reads `yes` when its mode resolved and `|delta|` exceeds its floor (counts) or 0 (density matrix).
#62 leaves any-circuit versus per-circuit open; this records the reading the code takes.

### Design decisions

- **Exact identity over results identity.** Grouping by identical rows would also merge two different models that
  happen to give the same counts (most shapes share their counts rows at this effect size). Model identity is the
  question; results follow from it.
- **Rows kept, candidates merged** over running only one of the pair: #62 FR-2 runs every landed shape, and the table
  names each.
- **Exit 3 for an aborted model**, beside the existing 2: a run with a refused row is not a clean run, and whoever
  runs it should see that without opening the manifest.
- **Left open, for their owners:** whether the winner's density-matrix margin (1.01e-6 at `0936ff21`, 0.03% of the
  probe's difference) supports naming a winner, and whether a floor measured with independent seeds is the right scale
  for seed-coupled comparisons (both Bengisu's, ranking statistics); the section 7 defaults this branch uses (the
  lead's sign-off, separately); section 6.4's tie rule, which breaks density-matrix ties by `Fbar_s` where the code
  names no winner, against section 2's definition, which asks for a margin (the spec conflicts with itself).

### Verification (criteria and predictions, fixed before the tests)

1. **Tests before code.** At the tests commit, the new tests that call `ShapeRowAborted`, `collect_shape_rows`,
   `identical_models`, `snapshot_target_fn`, `candidates` or the manifest helpers fail; the `resolved = yes` and FR-11
   tests pass, since they cover behaviour the code already has. The run is recorded.
2. **After the code:** the test file passes; `ruff check .`, `ruff format --check .`, `mypy --strict` and
   `scripts/check_ids.py` pass; the full suite passes alone, with its count recorded.
3. **The numbers do not move.** Two full runs at the new head (archive `b6c5cc03`, the same snapshot,
   `OMP_NUM_THREADS=1`) give `results.tsv`, `floors.tsv` and `probe.tsv` byte-identical to each other and to the two
   runs at `0936ff21`. The manifest records `identical_models: [["TanhMF", "TanhBellMF"]]`, `code_dirty: false`, the
   survey's SHA-256, and a winner of `GaussianMF`.
4. **Mutation** (predictions committed before the run): every mutant and the control as predicted.
5. **Scope:** no file under `src/` changes; the branch's tree holds no `.decision2-*` path.
6. Nothing is pushed until the code, the gates and the runs are recorded here.

### Results, 2026-12-11 (laptop, provisional)

| Commit | What it holds |
| --- | --- |
| `593c3861` | This record renamed to `issue-62`, its byte-order mark removed. |
| `a450851b` | The plan and criteria above. |
| `5df782b5` | The 432-file copy removed. |
| `1a59e2d5` | The tests, before the code, with their failing run (`tests-before-code.txt`). |
| `fa5ac677` | The tests' one rename: the abort class is `ShapeRowAbortedError`, the repository's suffix for errors (ruff's N818 refused `ShapeRowAborted` when the code was written). No assertion changed. |
| `d2319e5c` | The code. |
| `daa1a84f` | `mutate_review.py` with its predictions, before its run. |
| `08822651` | Mutation run 1. |
| the next commit | The gates, the two runs (`gates.txt`) and this section. |

| # | Result |
| --- | --- |
| 1 | **Holds.** At `1a59e2d5`: 13 failed, each on a name the code did not have yet (`ShapeRowAborted`, `collect_shape_rows`, `identical_models`, `snapshot_target_fn`, `candidates`, the `identical` keyword, the manifest helpers), the counts ranking test among them; 25 passed, the `resolved = yes` and byte-identity tests among them. |
| 2 | **Holds.** 38 passed. `ruff check .` clean; `ruff format --check .` 152 files formatted; `mypy --strict` no issues in 52 source files; `check_ids.py` clean. Full suite alone: 1,477 passed, exit 0 (282 s). |
| 3 | **Holds.** Two runs at `08822651` (106 s and 75 s) give `results.tsv`, `floors.tsv` and `probe.tsv` byte-identical to each other and to both runs at `0936ff21`. The manifest has `identical_models: [["TanhMF", "TanhBellMF"]]`, `code_dirty: false`, the survey's SHA-256 (`efe9a8df...`), `omp_num_threads: "1"` and no aborted shape. Winner `GaussianMF`; candidates, best first: `GaussianMF`, `TriangularMF`, `TrapezoidalMF`, `IntervalGaussianMF`, `TanhMF = TanhBellMF`, `TanhSigmoidMF`; margin 1.01e-6, 0.029% of the probe's mean difference. |
| 4 | **Holds.** Run 1 (`mutate_review.run1.out.txt`): the control a collection error (exit 2); R01 to R06 and R08 to R14 killed; R07 (identity across types, equivalent on this survey) and R15 (the exit code, which no test reaches) survived, as predicted; **0 against the prediction**. |
| 5 | **Holds.** No file under `src/` differs from `0936ff21`; the tree holds no `.decision2-*` path. |
| 6 | Holds at this commit: nothing pushed before it. |

**Still not proven or not done.** `main`'s exit 3 is untested (R15): `main` needs the `calibration-data` ref, which no
test reads. R13 is killed only on Windows; on POSIX the two paths are the same. The questions left open in the plan's
design decisions stay open: the winner's margin and the seed-coupled floor (Bengisu), the section 7 defaults (the lead),
and section 6.4's tie rule. The findings table, the evidence folder of a run, the NC rows, the desktop verification and
ADR-019's closure follow this PR (FR-8, FR-14, NFR-7). The suite grows by 38 items at this branch's merge, against 24
at `0936ff21` (NC-021, Rule 6).
