"""Run the ADR-019 ablation through the certified benchmark harness."""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
import os
import subprocess
import sys
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import asdict, dataclass, fields
from datetime import UTC, datetime
from functools import partial
from pathlib import Path, PurePosixPath
from typing import Any, Literal
from uuid import uuid4

import numpy as np
import numpy.typing as npt
import qiskit
import qiskit_aer
from qiskit import QuantumCircuit
from qiskit.circuit import Instruction
from qiskit.circuit.library.standard_gates import get_standard_gate_name_mapping
from qiskit_aer.noise import NoiseModel, QuantumError

from superconducted.benchmarks.circuits import (
    ghz_state_circuit,
    qft_circuit,
    random_clifford_circuit,
    vqe_ansatz_circuit,
)
from superconducted.benchmarks.harness import run_benchmark, simulate_reference
from superconducted.benchmarks.metrics import (
    HellingerDistance,
    KLDivergence,
    R2Score,
    StateFidelity,
)
from superconducted.benchmarks.reference import (
    ReferenceScope,
    build_reference,
    build_reference_report,
)
from superconducted.calibration.features import (
    ArchiveUnitFeatureExtractor,
    BasicCalibrationVectorizer,
)
from superconducted.calibration.loader import parse_snapshot
from superconducted.channels.kraus import KrausChannelProjector, NoOpNormalization
from superconducted.fuzzy.defuzzification import NieTanDefuzzifier, WeightedAverageDefuzzifier
from superconducted.fuzzy.fuzzification import PostGateFuzzification
from superconducted.fuzzy.membership import (
    GaussianMF,
    IntervalGaussianMF,
    TanhBellMF,
    TanhMF,
    TanhSigmoidMF,
    TrapezoidalMF,
    TriangularMF,
)
from superconducted.fuzzy.parameterization import (
    ClampingFeatureExtractor,
    anchored_rule_base,
    grid_partition,
    partition_anchors,
    tanh_slope_strategy,
)
from superconducted.fuzzy.squashing import ProbabilityClip
from superconducted.fuzzy.tsk import TSKRule, TSKRuleBase
from superconducted.integration.aer_factory import FuzzyNoiseModelEnsemble
from superconducted.interfaces import BenchmarkMetric, MembershipFunction
from superconducted.training.dataset import resolve_archive_ref
from superconducted.training.parameters import count_trainable_parameters
from superconducted.training.targets import (
    feature_target_fn,
    gate_lengths,
    qubit_targets,
    snapshot_target,
)
from superconducted.types import CalibrationSnapshot, SimulationResult

Vector = npt.NDArray[np.float64]
Target = Callable[[Vector], Vector]
Mode = Literal["counts", "density_matrix"]
MODES: tuple[Mode, ...] = ("density_matrix", "counts")
SCOPES: tuple[ReferenceScope, ReferenceScope] = ("single_qubit_relaxation", "full_device")
FEATURES = BasicCalibrationVectorizer().feature_names
SCOPE_NOTE = "single-qubit instructions only, no two-qubit noise, no readout noise"
UNIT_NOTE = "microseconds for `mean_T1` and `mean_T2`, dimensionless for `mean_readout_error`"
DEFAULT_SURVEY = Path("docs/evidence/feature-distribution/2026-09-08-3d1569d.tsv")
SHAPES: dict[str, type[MembershipFunction]] = {
    cls.__name__: cls
    for cls in (
        GaussianMF,
        TriangularMF,
        TrapezoidalMF,
        TanhMF,
        TanhSigmoidMF,
        TanhBellMF,
        IntervalGaussianMF,
    )
}
COUNT_METRICS = (HellingerDistance(), KLDivergence(), R2Score())


class ShapeRowAbortedError(ValueError):
    """A guard refused one model's rows (FR-5, FR-7, a non-finite result); the run goes on."""


@dataclass(frozen=True)
class SurveyTable:
    """Archive-unit feature samples and median per-qubit standard deviations."""

    samples: Vector
    qubit_spread: Vector

    @property
    def clamp(self) -> tuple[Vector, Vector]:
        """Return the 1st and 99th percentile feature bounds."""
        lo, hi = np.quantile(self.samples, [0.01, 0.99], axis=0)
        return lo, hi


@dataclass(frozen=True)
class ClampReport:
    """Clamp counts for the snapshot and number of member extractions."""

    clamped: int
    by_feature: dict[str, int]
    extractions: int


@dataclass(frozen=True)
class FloorRow:
    """Metric deviations from self-similarity at one shot total."""

    circuit: str
    metric: str
    shots: int
    repeats: int
    mean: float
    maximum: float


@dataclass(frozen=True)
class ProbeRow:
    """Per-circuit resolution evidence for the known target shift."""

    circuit: str
    mode: Mode
    anchor_range: tuple[float, ...]
    spread: tuple[float, ...]
    delta_probe: tuple[float, ...]
    hellinger_difference: float
    fidelity_difference: float | None
    floor: float | None
    resolved: bool


@dataclass(frozen=True)
class ResultRow:
    """A metric for one shape, circuit, mode and reference scope."""

    shape: str
    type: str
    circuit: str
    n_qubits: int
    depth_or_reps: int | None
    mode: Mode
    metric: str
    engine_value: float
    reference_value: float
    delta: float
    floor: float | None
    resolved: Literal["yes", "no"]
    clamped: int
    members: int
    shots_per_member: int | None
    reference_variant: str
    conclusion_id: str = ""


@dataclass(frozen=True)
class Ranking:
    """A resolution-gated verdict for the measured shapes."""

    winner: str | None
    candidates: tuple[str, ...]
    reason: str
    margin: float | None = None
    margin_over_probe: float | None = None


def load_snapshot_at_ref(repo: Path, ref: str, path: str) -> CalibrationSnapshot:
    """Read a calibration snapshot from Git without checking out the archive."""
    archive_path = PurePosixPath(path)
    if archive_path.parts[:1] != ("snapshots",) or ".." in archive_path.parts:
        raise ValueError("Snapshot must be a path under snapshots/")
    data = json.loads(
        subprocess.check_output(
            ["git", "show", "--end-of-options", f"{ref}:{archive_path.as_posix()}"], cwd=repo
        )
    )
    return CalibrationSnapshot(
        backend=data["backend"],
        timestamp=datetime.fromisoformat(data["timestamp"]),
        schema_version=data["schema_version"],
        properties=data["properties"],
        target=data.get("target"),
        configuration=data.get("configuration"),
    )


def load_survey(path: Path) -> SurveyTable:
    """Load usable samples and the median qubit spreads from the survey TSV."""
    with path.open(encoding="utf-8", newline="") as stream:
        rows = [
            row for row in csv.DictReader(stream, delimiter="\t") if not row["rejection_reason"]
        ]
    if not rows:
        raise ValueError("Feature survey contains no usable rows")
    samples = np.array([[float(row[key]) for key in FEATURES] for row in rows])
    spreads = []
    for name in ("T1_qubit_std", "T2_qubit_std", "readout_error_qubit_std"):
        values = [float(row[name]) for row in rows if row[name]]
        if not values:
            raise ValueError(f"Missing survey spread: {name}")
        spreads.append(np.median(values))
    spread = np.array(spreads)
    if not np.all(np.isfinite(samples)) or not np.all(np.isfinite(spread)):
        raise ValueError("Non-finite feature survey statistics")
    return SurveyTable(samples, spread)


def build_rule_base(shape: str, survey: SurveyTable, target_fn: Target) -> TSKRuleBase:
    """Construct and check the shape's 27-rule anchored grid."""
    cls = SHAPES.get(shape)
    if cls is None:
        raise ValueError(f"Unknown membership shape: {shape}")
    interval = cls is IntervalGaussianMF
    partitions = [
        grid_partition(
            cls,
            values,
            k=3,
            placement="quantile",
            qubit_spread=float(survey.qubit_spread[i]) if interval else None,
        )
        for i, values in enumerate(survey.samples.T)
    ]
    anchors = [partition_anchors(values, k=3, placement="quantile") for values in survey.samples.T]
    base = anchored_rule_base(partitions, target_fn, anchors=anchors)
    if (base.n_rules, base.input_dim, base.output_dim, base.is_interval_type2) != (
        27,
        3,
        2,
        interval,
    ):
        raise ValueError(f"{shape}: invalid anchored grid")
    return base


class _AuditedPostGate(PostGateFuzzification):
    def __init__(self, shape: str) -> None:
        self.shape = shape
        self.keys: set[tuple[str, tuple[int, ...]]] = set()

    def install(
        self,
        circuit: QuantumCircuit,
        noise_model: NoiseModel,
        error_provider: Callable[[Instruction, tuple[int, ...]], QuantumError | None],
    ) -> tuple[QuantumCircuit, NoiseModel]:
        circuit, noise_model = super().install(circuit, noise_model, error_provider)
        keys = {
            (name, tuple(qubits))
            for error in noise_model.to_dict()["errors"]
            for name in error["operations"]
            for qubits in error.get("gate_qubits", ())
        }
        if not keys:
            raise ShapeRowAbortedError(f"{self.shape}: no installed noise on {circuit.name}")
        self.keys.update(keys)
        return circuit, noise_model


def _validate_members(ensemble: FuzzyNoiseModelEnsemble, shape: str) -> None:
    for member in ensemble:
        params = member.crisp_params
        if not np.all(np.isfinite(params)):
            invalid = np.flatnonzero(~np.isfinite(params)).tolist()
            raise ShapeRowAbortedError(f"{shape}: target defect at components {invalid}: {params}")
        if member.is_degenerate:
            raise ShapeRowAbortedError(f"{shape}: degenerate damping parameters {params}")


def build_ensemble(
    snapshot: CalibrationSnapshot,
    rule_base: TSKRuleBase,
    *,
    members: int,
    clamp: tuple[Vector, Vector],
    shape: str = "rule base",
    _audit: _AuditedPostGate | None = None,
) -> tuple[FuzzyNoiseModelEnsemble, ClampReport]:
    """Build and validate the identical ensemble members before simulation."""
    extractor = ClampingFeatureExtractor(ArchiveUnitFeatureExtractor(), *clamp)
    ensemble = FuzzyNoiseModelEnsemble(
        calibration=snapshot,
        feature_extractor=extractor,
        rule_base=rule_base,
        defuzzifier=NieTanDefuzzifier()
        if rule_base.is_interval_type2
        else WeightedAverageDefuzzifier(),
        squashing=ProbabilityClip(),
        channel_projector=KrausChannelProjector(NoOpNormalization()),
        fuzzification_strategy=_audit if _audit is not None else PostGateFuzzification(),
        ensemble_size=members,
    )
    _validate_members(ensemble, shape)
    counts = extractor.n_clamped_components
    return ensemble, ClampReport(
        extractor.n_clamped_vectors // members,
        {name: int(count) // members for name, count in zip(FEATURES, counts, strict=True)},
        extractor.n_extractions,
    )


def _defuzzifier_name(base: TSKRuleBase) -> str:
    return "nie_tan" if base.is_interval_type2 else "weighted_average"


def _read_model(path: Path) -> dict[str, Any]:
    doc = json.loads(path.read_text(encoding="utf-8"))
    if (
        not isinstance(doc, dict)
        or type(doc.get("schema_version")) is not int
        or doc["schema_version"] != 1
    ):
        raise ValueError("Unsupported model schema_version")
    if doc.get("feature_names") != list(FEATURES):
        raise ValueError("Model feature_names do not match the calibration vectorizer")
    return doc


class _LoadedRuleBase(TSKRuleBase):
    def __init__(
        self,
        rules: Sequence[TSKRule],
        input_dim: int,
        output_dim: int,
        doc: Mapping[str, Any],
    ) -> None:
        super().__init__(rules, input_dim, output_dim)
        self.target_names: tuple[str, ...] = tuple(doc["target_names"])
        self.standardization: Mapping[str, Any] | None = doc["standardization"]
        self.provenance: Mapping[str, Any] = doc["provenance"]


def _decode_model(doc: Mapping[str, Any]) -> TSKRuleBase:
    input_dim, output_dim = doc["input_dim"], doc["output_dim"]
    if input_dim != len(FEATURES) or len(doc["per_input_mfs"]) != input_dim:
        raise ValueError("Model input_dim does not match its features")
    if len(doc["target_names"]) != output_dim:
        raise ValueError("Model output_dim does not match its target_names")
    levels = []
    for definitions in doc["per_input_mfs"]:
        mfs = []
        for definition in definitions:
            cls = SHAPES.get(definition["class"])
            params = definition["params"]
            if cls is None or not np.all(np.isfinite(params)):
                raise ValueError(f"Invalid membership definition: {definition}")
            mfs.append(cls(*params))
        levels.append(mfs)
    rules = []
    for rule in doc["rules"]:
        indices = rule["antecedent"]
        if len(indices) != input_dim or any(
            type(index) is not int or not 0 <= index < len(mfs)
            for mfs, index in zip(levels, indices, strict=True)
        ):
            raise ValueError("Invalid model antecedent indices")
        consequent = np.array(rule["consequent"], dtype=np.float64)
        if not np.all(np.isfinite(consequent)):
            raise ValueError("Model consequents must be finite")
        rules.append(
            TSKRule([mfs[index] for mfs, index in zip(levels, indices, strict=True)], consequent)
        )
    base = _LoadedRuleBase(rules, input_dim, output_dim, doc)
    if doc["defuzzifier"] != _defuzzifier_name(base):
        raise ValueError("Model defuzzifier does not match its membership type")
    return base


def load_rule_base(path: Path) -> TSKRuleBase:
    """Load schema v1, preserving shared membership objects and rule order."""
    return _decode_model(_read_model(path))


def _json_bytes(value: object) -> bytes:
    return (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n").encode("utf-8")


def dump_rule_base(
    rb: TSKRuleBase,
    path: Path,
    *,
    label: str,
    target_names: Sequence[str] | None = None,
    standardization: Mapping[str, Any] | None = None,
    provenance: Mapping[str, Any] | None = None,
) -> None:
    """Write schema v1, using loaded metadata when no replacement is supplied."""
    if isinstance(rb, _LoadedRuleBase):
        target_names = rb.target_names if target_names is None else target_names
        standardization = rb.standardization if standardization is None else standardization
        provenance = rb.provenance if provenance is None else provenance
    if target_names is None:
        target_names = ("gamma", "lambda")
    if rb.input_dim != len(FEATURES) or rb.output_dim != len(target_names):
        raise ValueError("Rule-base dimensions do not match its feature and target names")
    indices: list[dict[int, int]] = [{} for _ in FEATURES]
    levels: list[list[dict[str, Any]]] = [[] for _ in FEATURES]
    rules = []
    for rule in rb.rules:
        antecedent = []
        for mf, index, mfs in zip(rule.antecedent_mfs, indices, levels, strict=True):
            name = type(mf).__name__
            if SHAPES.get(name) is not type(mf):
                raise ValueError(f"Unsupported membership function: {name}")
            if id(mf) not in index:
                index[id(mf)] = len(mfs)
                mfs.append({"class": name, "params": mf.parameters().tolist()})
            antecedent.append(index[id(mf)])
        rules.append({"antecedent": antecedent, "consequent": rule.consequent_params.tolist()})
    path.write_bytes(
        _json_bytes(
            {
                "schema_version": 1,
                "label": label,
                "input_dim": rb.input_dim,
                "output_dim": rb.output_dim,
                "feature_names": list(FEATURES),
                "target_names": list(target_names),
                "per_input_mfs": levels,
                "rules": rules,
                "defuzzifier": _defuzzifier_name(rb),
                "standardization": standardization,
                "provenance": dict(provenance or {}),
            }
        )
    )


def diagonal_hellinger(left: npt.ArrayLike, right: npt.ArrayLike) -> float:
    """Compute Hellinger distance on the computational-basis diagonals."""
    diagonals = []
    for matrix in (np.asarray(left), np.asarray(right)):
        if (
            matrix.ndim != 2
            or matrix.shape[0] != matrix.shape[1]
            or not np.all(np.isfinite(matrix))
            or not np.allclose(matrix, matrix.conj().T, atol=1e-12, rtol=0)
        ):
            raise ValueError("Expected a finite Hermitian matrix")
        diag = np.diag(matrix)
        if np.any(np.abs(diag.imag) > 1e-12) or np.any(diag.real < -1e-12):
            raise ValueError("Density matrix diagonal must contain real probabilities")
        if not math.isclose(float(diag.real.sum()), 1, rel_tol=0, abs_tol=1e-9):
            raise ValueError("Density matrix diagonal must have unit trace")
        probs = np.maximum(diag.real, 0)
        diagonals.append(probs / probs.sum())
    p, q = diagonals
    if p.shape != q.shape:
        raise ValueError("Density matrix dimensions differ")
    return min(1.0, float(np.linalg.norm(np.sqrt(p) - np.sqrt(q)) / math.sqrt(2)))


class _DiagonalHellinger(BenchmarkMetric):
    @property
    def name(self) -> str:
        return "diagonal_hellinger"

    def compute(self, engine: SimulationResult, reference: SimulationResult) -> float:
        if engine.density_matrix is None or reference.density_matrix is None:
            raise ValueError("Diagonal Hellinger requires density matrices")
        return diagonal_hellinger(engine.density_matrix, reference.density_matrix)


def _basis(reference: NoiseModel) -> tuple[str, ...]:
    standard = get_standard_gate_name_mapping()
    return tuple(gate for gate in reference.basis_gates if gate in standard)


def measure_floor(
    circuits: Sequence[QuantumCircuit],
    reference_nm: NoiseModel,
    *,
    shots: int,
    repeats: int,
    seed: int,
    members: int = 8,
) -> list[FloorRow]:
    """Measure each counts metric against its self-similarity baseline."""
    if repeats < 2:
        raise ValueError("The floor requires at least two distinct simulator seeds")
    rows = []
    for total in sorted({shots, shots * members}):
        samples = [
            simulate_reference(
                circuits,
                reference_nm,
                basis_gates=_basis(reference_nm),
                shots=total,
                seed=seed + offset,
            )
            for offset in range(repeats)
        ]
        for circuit, results in zip(circuits, zip(*samples, strict=True), strict=True):
            for metric in COUNT_METRICS:
                deviations = [
                    abs(metric.compute(left, right) - metric.compute(right, right))
                    for left, right in zip(results, (*results[1:], results[0]), strict=True)
                ]
                rows.append(
                    FloorRow(
                        circuit.name,
                        metric.name,
                        total,
                        repeats,
                        float(np.mean(deviations)),
                        max(deviations),
                    )
                )
    return rows


def _floor_maxima(floors: Sequence[FloorRow]) -> dict[tuple[str, str], float]:
    maxima: dict[tuple[str, str], float] = {}
    for row in floors:
        key = (row.circuit, row.metric)
        maxima[key] = max(maxima.get(key, 0.0), row.maximum)
    return maxima


def run_shape(
    shape_label: str,
    rule_base: TSKRuleBase,
    snapshot: CalibrationSnapshot,
    reference_nm: NoiseModel,
    circuits: Sequence[QuantumCircuit],
    *,
    mode: Mode,
    clamp: tuple[Vector, Vector],
    members: int,
    shots: int,
    seed: int,
    floors: Sequence[FloorRow] = (),
    probe_resolved: bool = False,
    reference_variant: str = SCOPES[0],
    circuit_parameters: Mapping[str, int] | None = None,
    diagnostics: dict[str, Any] | None = None,
) -> list[ResultRow]:
    """Measure a rule base and attach its noise keys, timings and resolution flags."""
    audit = _AuditedPostGate(shape_label)
    ensemble, report = build_ensemble(
        snapshot,
        rule_base,
        members=members,
        clamp=clamp,
        shape=shape_label,
        _audit=audit,
    )
    metrics: Sequence[BenchmarkMetric] = (
        COUNT_METRICS if mode == "counts" else (StateFidelity(), _DiagonalHellinger())
    )
    maxima = _floor_maxima(floors)
    details: dict[str, Any] = {}
    rows = []
    for circuit in circuits:
        audit.keys.clear()
        start = time.perf_counter()
        measured = run_benchmark(
            [circuit],
            ensemble,
            reference_nm,
            metrics,
            basis_gates=_basis(reference_nm),
            mode=mode,
            shots=shots,
            seed=seed,
        )
        details[circuit.name] = {
            "seconds": time.perf_counter() - start,
            "installed_noise_keys": sorted(audit.keys),
        }
        for row in measured:
            if not all(map(math.isfinite, (row.engine_value, row.reference_value, row.delta))):
                raise ShapeRowAbortedError(
                    f"{shape_label}/{circuit.name}/{row.metric_name}: non-finite result"
                )
            floor = maxima.get((circuit.name, row.metric_name)) if mode == "counts" else None
            resolved = probe_resolved and (
                abs(row.delta) > (floor or 0.0) and (mode == "density_matrix" or floor is not None)
            )
            rows.append(
                ResultRow(
                    shape_label,
                    "IT2" if rule_base.is_interval_type2 else "T1",
                    circuit.name,
                    circuit.num_qubits,
                    (circuit_parameters or {}).get(circuit.name),
                    mode,
                    row.metric_name,
                    row.engine_value,
                    row.reference_value,
                    row.delta,
                    floor,
                    "yes" if resolved else "no",
                    report.clamped,
                    members,
                    shots if mode == "counts" else None,
                    reference_variant,
                )
            )
    if diagnostics is not None:
        diagnostics.update(clamp=asdict(report), circuits=details)
    return rows


@dataclass(frozen=True)
class ShapeCollection:
    """The rows of every model that completed, their diagnostics, and the aborted models."""

    rows: list[ResultRow]
    measurements: dict[str, dict[str, Any]]
    aborted: dict[str, str]


def collect_shape_rows(
    models: Mapping[str, TSKRuleBase],
    references: Mapping[ReferenceScope, NoiseModel],
    snapshot: CalibrationSnapshot,
    circuits: Sequence[QuantumCircuit],
    *,
    resolved: Mapping[Mode, bool],
    clamp: tuple[Vector, Vector],
    members: int,
    shots: int,
    seed: int,
    floors: Sequence[FloorRow],
    circuit_parameters: Mapping[str, int],
    run: Callable[..., list[ResultRow]] = run_shape,
) -> ShapeCollection:
    """Measure each model in every scope and mode; a guard's refusal aborts that model only.

    A model's rows join the run's only when all of its scopes and modes complete, so an
    aborted model leaves no partial rows. Any exception other than ``ShapeRowAbortedError`` stops
    the run, as before: only the guards' own refusals are row-level (FR-5, FR-7).
    """
    rows: list[ResultRow] = []
    measurements: dict[str, dict[str, Any]] = {}
    aborted: dict[str, str] = {}
    for shape, rule_base in models.items():
        shape_rows: list[ResultRow] = []
        shape_measurements: dict[str, Any] = {}
        try:
            for scope, reference_nm in references.items():
                for mode in MODES:
                    diagnostics: dict[str, Any] = {}
                    shape_rows.extend(
                        run(
                            shape,
                            rule_base,
                            snapshot,
                            reference_nm,
                            circuits,
                            mode=mode,
                            clamp=clamp,
                            members=members,
                            shots=shots,
                            seed=seed,
                            floors=floors,
                            probe_resolved=resolved[mode],
                            reference_variant=scope,
                            circuit_parameters=circuit_parameters,
                            diagnostics=diagnostics,
                        )
                    )
                    shape_measurements[f"{scope}/{mode}"] = diagnostics
        except ShapeRowAbortedError as exc:
            aborted[shape] = str(exc)
            continue
        rows.extend(shape_rows)
        measurements[shape] = shape_measurements
    return ShapeCollection(rows, measurements, aborted)


def identical_models(models: Mapping[str, TSKRuleBase], points: Vector) -> list[tuple[str, ...]]:
    """Group models of one type whose crisp outputs are exactly equal at every point.

    Each model is read through its own defuzzifier (weighted average for type-1, Nie-Tan for
    interval type-2). Equality is exact: the question is whether two names are one model, as
    ``TanhMF`` and ``TanhBellMF`` are under the ``equal-slope`` strategy. Only groups of two or
    more are returned, in the models' order.
    """
    outputs: dict[str, tuple[bool, Vector]] = {}
    for name, base in models.items():
        defuzzifier = (
            NieTanDefuzzifier() if base.is_interval_type2 else WeightedAverageDefuzzifier()
        )
        values = [
            np.asarray(defuzzifier.defuzzify(base.evaluate(np.asarray(x, dtype=float))), float)
            for x in points
        ]
        outputs[name] = (base.is_interval_type2, np.array(values))
    groups: list[list[str]] = []
    for name, (interval, found) in outputs.items():
        for group in groups:
            first_interval, first_values = outputs[group[0]]
            if first_interval == interval and np.array_equal(first_values, found):
                group.append(name)
                break
        else:
            groups.append([name])
    return [tuple(group) for group in groups if len(group) > 1]


def resolution_probe(
    snapshot: CalibrationSnapshot,
    survey: SurveyTable,
    target_fn: Target,
    spread: Vector,
    reference_nm: NoiseModel,
    circuits: Sequence[QuantumCircuit],
    *,
    floors: Sequence[FloorRow],
    members: int,
    shots: int,
    seed: int,
) -> list[ProbeRow]:
    """Compare the Gaussian grid against the same grid with displaced anchors."""
    base = build_rule_base("GaussianMF", survey, target_fn)
    anchor_range = np.ptp([rule.consequent_params[:, -1] for rule in base.rules], axis=0)
    delta = np.maximum(anchor_range, spread)

    def shifted(features: Vector) -> Vector:
        values = target_fn(features) + delta
        if np.any(values > 1):
            raise ValueError("Probe shift exceeds the physical damping range")
        return np.asarray(values, dtype=np.float64)

    other = build_rule_base("GaussianMF", survey, shifted)
    maxima = _floor_maxima(floors)
    rows = []
    for mode in MODES:
        results = []
        for label, rb in (("probe baseline", base), ("probe shifted", other)):
            result = run_shape(
                label,
                rb,
                snapshot,
                reference_nm,
                circuits,
                mode=mode,
                clamp=survey.clamp,
                members=members,
                shots=shots,
                seed=seed,
            )
            results.append({(row.circuit, row.metric): row.engine_value for row in result})
        left, right = results
        for circuit in circuits:
            name = circuit.name
            h_key = (name, "hellinger" if mode == "counts" else "diagonal_hellinger")
            f_key = (name, "state_fidelity")
            h = abs(left[h_key] - right[h_key])
            f = abs(left[f_key] - right[f_key]) if f_key in left else None
            floor = maxima[name, "hellinger"] if mode == "counts" else None
            rows.append(
                ProbeRow(
                    name,
                    mode,
                    tuple(anchor_range.tolist()),
                    tuple(spread.tolist()),
                    tuple(delta.tolist()),
                    h,
                    f,
                    floor,
                    h > floor if floor is not None else max(h, f or 0) > 1e-12,
                )
            )
    return rows


def rank(
    rows: Sequence[ResultRow],
    floors: Sequence[FloorRow],
    probe: Sequence[ProbeRow],
    *,
    mode: Mode,
    identical: Sequence[Sequence[str]] = (),
) -> Ranking:
    """Rank scope-matched candidates by mean Hellinger, subject to probe and margin.

    Each group in ``identical`` is one candidate, named by joining its members with " = " and
    read from its first member's rows. ``candidates`` lists them best first once means exist.
    """
    metric = "hellinger" if mode == "counts" else "diagonal_hellinger"
    groups = {name: tuple(group) for group in identical for name in group}
    distances: dict[str, dict[str, float]] = {}
    fidelities: dict[str, dict[str, float]] = {}
    for row in rows:
        if row.reference_variant != SCOPES[0]:
            continue
        group = groups.get(row.shape)
        if group is not None and row.shape != group[0]:
            continue
        candidate = " = ".join(group) if group is not None else row.shape
        if row.mode == mode and row.metric == metric:
            distances.setdefault(candidate, {})[row.circuit] = row.engine_value
        if row.mode == "density_matrix" and row.metric == "state_fidelity":
            fidelities.setdefault(candidate, {})[row.circuit] = row.engine_value
    shapes = tuple(distances)
    if len(shapes) < 2:
        return Ranking(None, shapes, "At least two shapes are required")
    circuits = set(distances[shapes[0]])
    if any(set(distances[s]) != circuits or set(fidelities.get(s, {})) != circuits for s in shapes):
        return Ranking(None, shapes, "Shapes do not share a complete circuit suite")
    mode_probe = [row for row in probe if row.mode == mode and row.circuit in circuits]
    if not any(row.resolved for row in mode_probe):
        return Ranking(None, shapes, "The resolution probe did not separate in this mode")
    threshold = 1e-9
    if mode == "counts":
        maxima = _floor_maxima(floors)
        if any((name, metric) not in maxima for name in circuits):
            return Ranking(None, shapes, "Missing counts-mode Hellinger floor")
        threshold = max(maxima[name, metric] for name in circuits)
    means = {shape: float(np.mean(list(distances[shape].values()))) for shape in shapes}
    shapes = tuple(sorted(shapes, key=lambda shape: means[shape]))
    best = min(means.values())
    tied = [shape for shape in shapes if means[shape] - best <= threshold]
    leader = max(tied, key=lambda shape: float(np.mean(list(fidelities[shape].values()))))
    margin = sorted(means.values())[1] - best
    if len(tied) > 1 or margin <= threshold:
        return Ranking(
            None,
            shapes,
            f"Margin does not exceed {threshold:g}; fidelity leads among ties: {leader}",
            margin,
        )
    probe_difference = float(np.mean([row.hellinger_difference for row in mode_probe]))
    ratio = margin / probe_difference if mode == "density_matrix" and probe_difference > 0 else None
    return Ranking(leader, shapes, "Resolved", margin, ratio)


def _tsv(rows: Sequence[Any], row_type: type[Any]) -> bytes:
    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(
        buffer,
        [field.name for field in fields(row_type)],
        delimiter="\t",
        lineterminator="\n",
    )
    writer.writeheader()
    for row in rows:
        writer.writerow(
            {
                name: json.dumps(value, separators=(",", ":"))
                if isinstance(value, (tuple, bool))
                else value
                for name, value in asdict(row).items()
            }
        )
    return buffer.getvalue().encode("utf-8")


def write_evidence(
    out_dir: Path,
    manifest: Mapping[str, Any],
    rows: Sequence[ResultRow],
    floors: Sequence[FloorRow],
    probe: Sequence[ProbeRow],
) -> None:
    """Publish the complete bundle atomically or verify an identical bundle."""
    readme = "\n".join(
        [
            "# ADR-019 ablation evidence",
            "",
            "Laptop run, provisional.",
            "",
            f"Archive ref {manifest.get('archive_ref', '')} at {manifest.get('archive_sha', '')}.",
            f"Code commit {manifest.get('code_commit', '')}.",
            "",
            "Command arguments",
            "",
            "```json",
            json.dumps(manifest.get("command", []), indent=2),
            "```",
            "",
        ]
    )
    contents = {
        "manifest.json": _json_bytes(manifest),
        "results.tsv": _tsv(rows, ResultRow),
        "floors.tsv": _tsv(floors, FloorRow),
        "probe.tsv": _tsv(probe, ProbeRow),
        "README.md": readme.encode("utf-8"),
    }
    if out_dir.exists():
        if (
            out_dir.is_dir()
            and {p.name for p in out_dir.iterdir()} == contents.keys()
            and all(
                (out_dir / name).is_file() and (out_dir / name).read_bytes() == value
                for name, value in contents.items()
            )
        ):
            return
        raise FileExistsError(f"Evidence directory differs: {out_dir}")
    out_dir.parent.mkdir(parents=True, exist_ok=True)
    staged = out_dir.with_name(f".{out_dir.name}-{uuid4().hex}")
    staged.mkdir()
    try:
        for name, value in contents.items():
            (staged / name).write_bytes(value)
        staged.rename(out_dir)
    finally:
        if staged.exists():
            for name in contents:
                (staged / name).unlink(missing_ok=True)
            staged.rmdir()


def _reference_provenance(snapshot: CalibrationSnapshot, scope: ReferenceScope) -> dict[str, Any]:
    report = build_reference_report(snapshot, scope=scope)
    return {
        "qubits_used": report.qubits_used,
        "skipped": report.skipped,
        "skipped_gates": report.skipped_gates,
        "dead_pairs": report.dead_pairs,
        "gate_lengths_s": [
            [gate, qubits, seconds] for (gate, qubits), seconds in report.gate_lengths_s.items()
        ],
    }


def snapshot_target_fn(
    snapshot: CalibrationSnapshot, *, source: str = "snapshot"
) -> tuple[Target, float, Vector]:
    """The anchored target, the median usable ``sx`` length, and the per-qubit target spread.

    The target is ``feature_target_fn`` at that length with coherence in microseconds, the
    archive's unit (#57); the spread is ``snapshot_target``'s standard deviation (FR-9).
    """
    lengths = gate_lengths(snapshot.properties)
    parsed = parse_snapshot({"properties": dict(snapshot.properties)}, source=source)
    targets = qubit_targets(parsed, lengths)
    summary = snapshot_target(targets)
    if summary is None:
        raise ValueError("No usable per-qubit sx targets in the snapshot")
    usable_lengths = [
        lengths[q.index] for q, usable in zip(parsed.qubits, targets.usable, strict=True) if usable
    ]
    duration = float(np.median(usable_lengths))
    target = partial(feature_target_fn, t_seconds=duration, coherence_unit="us")
    return target, duration, np.asarray(summary.std, dtype=float)


def _code_state(repo: Path) -> dict[str, Any]:
    """The checked-out commit and whether a tracked file differs from it.

    Untracked files are not counted, so an evidence folder inside the clone does not mark the
    next run dirty.
    """
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo, text=True).strip()
    status = subprocess.check_output(
        ["git", "status", "--porcelain", "--untracked-files=no"], cwd=repo, text=True
    )
    return {"commit": commit, "dirty": bool(status.strip())}


def _survey_record(repo: Path, survey: Path) -> dict[str, str]:
    """The survey's path with ``/`` separators and the SHA-256 of its bytes."""
    return {
        "path": PurePosixPath(*survey.parts).as_posix(),
        "sha256": hashlib.sha256((repo / survey).read_bytes()).hexdigest(),
    }


def _environment_record() -> dict[str, str | None]:
    """The thread setting the verification relies on, or None when unset."""
    return {"omp_num_threads": os.environ.get("OMP_NUM_THREADS")}


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path("."))
    parser.add_argument("--ref", default="superconducted-noise-engine/calibration-data")
    parser.add_argument("--snapshot", required=True)
    parser.add_argument("--survey", type=Path, default=DEFAULT_SURVEY)
    parser.add_argument("--out", "--out-dir", type=Path, required=True)
    parser.add_argument("--shapes", nargs="+", choices=SHAPES, default=list(SHAPES))
    parser.add_argument("--rule-base", type=Path)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--n-qubits", type=int, default=4)
    parser.add_argument("--depth", type=int, default=3)
    parser.add_argument("--reps", type=int, default=2)
    parser.add_argument("--members", type=int, default=8)
    parser.add_argument("--shots", type=int, default=4096)
    parser.add_argument("--floor-repeats", type=int, default=8)
    parser.add_argument("--primary-mode", choices=MODES, default="density_matrix")
    parser.add_argument("--probe-only", action="store_true")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Run the floor and probe, then collect shape evidence if a mode resolves."""
    start = time.perf_counter()
    arguments = list(sys.argv[1:] if argv is None else argv)
    parser = _parser()
    args = parser.parse_args(arguments)
    if min(args.depth, args.reps, args.members, args.shots) < 1 or args.n_qubits < 2:
        parser.error("Use at least two qubits and positive depth, reps, members and shots")
    if args.floor_repeats < 2 or len(set(args.shapes)) != len(args.shapes):
        parser.error("Use at least two floor repeats and unique shapes")
    if not 0 <= args.seed <= 2**31 - max(args.members, args.floor_repeats) - 1:
        parser.error("Seed plus all offsets must fit in a signed 32-bit integer")
    if args.out.exists():
        parser.error("Choose a fresh output directory for a separately timed run")

    archive_sha = resolve_archive_ref(args.repo, args.ref)
    snapshot = load_snapshot_at_ref(args.repo, archive_sha, args.snapshot)
    survey_path = args.repo / args.survey
    survey = load_survey(survey_path)
    clamp = survey.clamp
    target_fn, duration, spread = snapshot_target_fn(snapshot, source=args.snapshot)
    rng = np.random.default_rng(args.seed)
    circuits = [
        random_clifford_circuit(args.n_qubits, args.depth, rng=rng),
        ghz_state_circuit(args.n_qubits),
        qft_circuit(args.n_qubits),
        vqe_ansatz_circuit(args.n_qubits, args.reps, rng=rng),
    ]
    circuit_parameters = {circuits[0].name: args.depth, circuits[-1].name: args.reps}
    reference = build_reference(snapshot, scope=SCOPES[0])
    floors = measure_floor(
        circuits,
        reference,
        shots=args.shots,
        repeats=args.floor_repeats,
        seed=args.seed,
        members=args.members,
    )
    probe = resolution_probe(
        snapshot,
        survey,
        target_fn,
        spread,
        reference,
        circuits,
        floors=floors,
        members=args.members,
        shots=args.shots,
        seed=args.seed,
    )
    resolved = {mode: any(row.mode == mode and row.resolved for row in probe) for mode in MODES}
    rows: list[ResultRow] = []
    model_manifest: dict[str, Any] = {}
    reference_manifest = {SCOPES[0]: _reference_provenance(snapshot, SCOPES[0])}
    reference_manifest[SCOPES[0]]["basis_gates"] = _basis(reference)
    ranking = Ranking(None, (), "The run stopped after the resolution probe")
    aborted: dict[str, str] = {}
    identical: list[tuple[str, ...]] = []
    if any(resolved.values()) and not args.probe_only:
        references = {SCOPES[0]: reference, SCOPES[1]: build_reference(snapshot, scope=SCOPES[1])}
        reference_manifest[SCOPES[1]] = _reference_provenance(snapshot, SCOPES[1])
        reference_manifest[SCOPES[1]]["basis_gates"] = _basis(references[SCOPES[1]])
        models = {shape: build_rule_base(shape, survey, target_fn) for shape in args.shapes}
        if args.rule_base:
            payload = _read_model(args.rule_base)
            label = payload["label"]
            if not isinstance(label, str) or not label.strip() or label in models:
                raise ValueError("The trained model must have a unique, nonempty label")
            if payload["target_names"] != ["gamma", "lambda"]:
                raise ValueError("Ablation requires gamma and lambda in that order")
            models[label] = _decode_model(payload)
            model_manifest[label] = {
                key: payload[key] for key in ("standardization", "provenance", "target_names")
            }
        for shape, rule_base in models.items():
            metadata = model_manifest.setdefault(shape, {})
            metadata["parameters"] = asdict(count_trainable_parameters(rule_base))
        collected = collect_shape_rows(
            models,
            references,
            snapshot,
            circuits,
            resolved=resolved,
            clamp=clamp,
            members=args.members,
            shots=args.shots,
            seed=args.seed,
            floors=floors,
            circuit_parameters=circuit_parameters,
        )
        rows.extend(collected.rows)
        aborted = collected.aborted
        for shape, measurements in collected.measurements.items():
            model_manifest[shape]["measurements"] = measurements
        for shape, reason in aborted.items():
            model_manifest[shape]["aborted"] = reason
        features = np.clip(ArchiveUnitFeatureExtractor().extract(snapshot), *clamp)
        identical = identical_models(
            {shape: models[shape] for shape in args.shapes},
            np.vstack([survey.samples, features]),
        )
        ranking = rank(
            [row for row in rows if row.shape in args.shapes],
            floors,
            probe,
            mode=args.primary_mode,
            identical=identical,
        )
    lo, hi = clamp
    code = _code_state(args.repo)
    manifest = {
        "generated_at": datetime.now(UTC).isoformat(),
        "verification": "provisional",
        "command": [sys.executable, "-m", "scripts.mf_ablation", *arguments],
        "archive_ref": args.ref,
        "archive_sha": archive_sha,
        "snapshot_path": args.snapshot,
        "backend": snapshot.properties.get("backend_name", snapshot.backend),
        "timestamp": snapshot.timestamp.isoformat(),
        "last_update_date": snapshot.properties.get("last_update_date"),
        "code_commit": code["commit"],
        "code_dirty": code["dirty"],
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "qiskit": qiskit.__version__,
        "qiskit_aer": qiskit_aer.__version__,
        "circuits": [
            {
                "name": c.name,
                "n_qubits": c.num_qubits,
                "depth_or_reps": circuit_parameters.get(c.name),
            }
            for c in circuits
        ],
        "seed": args.seed,
        "floor_seeds": list(range(args.seed, args.seed + args.floor_repeats)),
        "members": args.members,
        "shots_per_member": args.shots,
        "reference_shots": args.shots,
        "density_matrix_shots_field": 1,
        "floor_repeats": args.floor_repeats,
        "modes": MODES,
        "primary_mode": args.primary_mode,
        "ranking_scope": SCOPES[0],
        "noise_scope": SCOPE_NOTE,
        "feature_units": UNIT_NOTE,
        "survey": _survey_record(args.repo, args.survey)["path"],
        "survey_sha256": _survey_record(args.repo, args.survey)["sha256"],
        **_environment_record(),
        "anchor_sx_seconds": duration,
        "clamp_bounds": {"lo": lo.tolist(), "hi": hi.tolist()},
        "requested_shapes": args.shapes,
        "shapes": list(dict.fromkeys(row.shape for row in rows)),
        "models": model_manifest,
        "identical_ensemble_members": True,
        "tanh_slope_strategy": dict(
            zip(
                FEATURES,
                (tanh_slope_strategy(values, k=3) for values in survey.samples.T),
                strict=True,
            )
        ),
        "interval_gaussian_survey_spread": survey.qubit_spread.tolist(),
        "mode_resolved": resolved,
        "identical_models": [list(group) for group in identical],
        "aborted_shapes": aborted,
        "ranking": asdict(ranking),
        "references": reference_manifest,
        "elapsed_seconds": time.perf_counter() - start,
    }
    rows.sort(key=lambda row: MODES.index(row.mode))
    write_evidence(args.out, manifest, rows, floors, probe)
    print(f"Evidence written to {args.out}. {ranking.reason}.")
    if not any(resolved.values()):
        return 2
    return 3 if aborted else 0


if __name__ == "__main__":
    raise SystemExit(main())
