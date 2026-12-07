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
