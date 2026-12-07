"""Verify issue #62's rule bases, evidence, and certified-harness integration."""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path
from typing import Any, cast

import numpy as np
import pytest
from scripts import mf_ablation as ablation
from scripts.first_ensemble_run import _load_snapshot

from superconducted.benchmarks.circuits import (
    ghz_state_circuit,
    qft_circuit,
    random_clifford_circuit,
    vqe_ansatz_circuit,
)
from superconducted.benchmarks.metrics import HellingerDistance
from superconducted.benchmarks.reference import build_reference
from superconducted.training.parameters import count_trainable_parameters
from superconducted.types import SimulationResult

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests/fixtures/calibration/ibm_fez_20260513T121322Z_with_gates.json"


@pytest.fixture(scope="module")
def survey() -> ablation.SurveyTable:
    return ablation.load_survey(ROOT / ablation.DEFAULT_SURVEY)


def _target(features: ablation.Vector) -> ablation.Vector:
    return np.array([0.0002, 0.0004]) + features[:2] * 1e-6


@pytest.mark.parametrize("shape", list(ablation.SHAPES))
def test_anchored_grid_shape_and_type(shape: str, survey: ablation.SurveyTable) -> None:
    base = ablation.build_rule_base(shape, survey, _target)
    assert (base.n_rules, base.input_dim, base.output_dim) == (27, 3, 2)
    assert base.is_interval_type2 == (shape == "IntervalGaussianMF")


def test_unknown_shape(survey: ablation.SurveyTable) -> None:
    with pytest.raises(ValueError, match="Unknown membership shape"):
        ablation.build_rule_base("unknown", survey, _target)


@pytest.mark.parametrize("shape", list(ablation.SHAPES))
def test_model_roundtrip(
    tmp_path: Path,
    survey: ablation.SurveyTable,
    shape: str,
) -> None:
    base = ablation.build_rule_base(shape, survey, _target)
    path = tmp_path / "model.json"
    copied = tmp_path / "copy.json"
    metadata: dict[str, Any] = {
        "label": "trained",
        "standardization": {"mean": [1, 2, 3], "scale": [4, 5, 6]},
        "provenance": {"seed": 77},
    }
    ablation.dump_rule_base(base, path, **metadata)
    loaded = ablation.load_rule_base(path)
    ablation.dump_rule_base(loaded, copied, label="trained")
    assert json.loads(copied.read_bytes()) == json.loads(path.read_bytes())
    assert count_trainable_parameters(loaded) == count_trainable_parameters(base)
    assert len({id(rule.consequent_params) for rule in loaded.rules}) == 27
    assert len({id(mf) for rule in loaded.rules for mf in rule.antecedent_mfs}) == 9
    for original, restored in zip(base.rules, loaded.rules, strict=True):
        np.testing.assert_array_equal(original.consequent_params, restored.consequent_params)
        for left, right in zip(original.antecedent_mfs, restored.antecedent_mfs, strict=True):
            np.testing.assert_array_equal(left.parameters(), right.parameters())


@pytest.mark.parametrize("key,value", [("schema_version", 2), ("feature_names", ["wrong"])])
def test_model_rejects_incompatible_schema(
    tmp_path: Path,
    survey: ablation.SurveyTable,
    key: str,
    value: object,
) -> None:
    base = ablation.build_rule_base("GaussianMF", survey, _target)
    path = tmp_path / "model.json"
    ablation.dump_rule_base(base, path, label="baseline")
    doc = json.loads(path.read_bytes())
    assert doc["standardization"] is None
    doc[key] = value
    path.write_text(json.dumps(doc), encoding="utf-8")
    with pytest.raises(ValueError, match=key):
        ablation.load_rule_base(path)


def test_diagonal_hellinger_matches_exact_counts() -> None:
    p, q = np.diag([0.2, 0.8]), np.diag([0.6, 0.4])
    actual = ablation.diagonal_hellinger(p, q)
    expected = HellingerDistance().compute(
        SimulationResult(shots=10, backend_label="p", counts={"0": 2, "1": 8}),
        SimulationResult(shots=10, backend_label="q", counts={"0": 6, "1": 4}),
    )
    assert 0 < actual < 1
    assert actual == pytest.approx(expected)
    assert actual == ablation.diagonal_hellinger(q, p)
    assert ablation.diagonal_hellinger(p, p) == 0
    with pytest.raises(ValueError, match="Hermitian"):
        ablation.diagonal_hellinger([[1, 2], [0, 0]], q)
    with pytest.raises(ValueError, match="unit trace"):
        ablation.diagonal_hellinger(p * 2, q)


def test_clamp_counts_a_snapshot_once(survey: ablation.SurveyTable) -> None:
    snapshot = _load_snapshot(FIXTURE)
    raw = ablation.ArchiveUnitFeatureExtractor().extract(snapshot)
    lo, hi = survey.clamp
    assert np.any((raw < lo) | (raw > hi))
    base = ablation.build_rule_base("TriangularMF", survey, _target)
    ensemble, report = ablation.build_ensemble(snapshot, base, members=2, clamp=(lo, hi))
    assert report.clamped == 1
    assert report.extractions == 2
    assert list(report.by_feature.values()) == ((raw < lo) | (raw > hi)).astype(int).tolist()
    assert all(np.all(np.isfinite(member.crisp_params)) for member in ensemble)


def test_evidence_is_immutable(tmp_path: Path) -> None:
    path = tmp_path / "evidence"
    manifest = {"generated_at": "now"}
    ablation.write_evidence(path, manifest, [], [], [])
    ablation.write_evidence(path, manifest, [], [], [])
    assert "generated_at" not in (path / "results.tsv").read_text(encoding="utf-8")
    with pytest.raises(FileExistsError, match="differs"):
        ablation.write_evidence(path, {"generated_at": "later"}, [], [], [])


def test_nonfinite_crisp_parameters_are_checked_before_degeneracy() -> None:
    class InvalidMember:
        crisp_params = np.array([np.nan, 0.0])

        @property
        def is_degenerate(self) -> bool:
            pytest.fail("Degeneracy was checked before finiteness")

    members = cast("ablation.FuzzyNoiseModelEnsemble", [InvalidMember()])
    with pytest.raises(ValueError, match=r"probe: target defect at components \[0\]"):
        ablation._validate_members(members, "probe")


def test_degenerate_model_aborts_before_simulation(survey: ablation.SurveyTable) -> None:
    snapshot = _load_snapshot(FIXTURE)
    base = ablation.build_rule_base("GaussianMF", survey, lambda _: np.zeros(2))
    with pytest.raises(ValueError, match="GaussianMF: degenerate damping"):
        ablation.build_ensemble(
            snapshot,
            base,
            members=2,
            clamp=survey.clamp,
            shape="GaussianMF",
        )


def test_rank_uses_scope_matched_rows_and_requires_margin() -> None:
    row = ablation.ResultRow(
        "a",
        "T1",
        "suite",
        2,
        None,
        "counts",
        "hellinger",
        0.1,
        0.0,
        0.1,
        0.05,
        "yes",
        0,
        2,
        128,
        "single_qubit_relaxation",
    )
    fidelity = replace(row, mode="density_matrix", metric="state_fidelity", engine_value=0.9)
    floors = [ablation.FloorRow("suite", "hellinger", 128, 4, 0.03, 0.05)]
    probe = [ablation.ProbeRow("suite", "counts", (0.1,), (0.1,), (0.1,), 0.2, None, 0.05, True)]
    rows = [
        row,
        replace(row, shape="b", engine_value=0.2),
        fidelity,
        replace(fidelity, shape="b", engine_value=0.95),
        replace(row, shape="excluded", reference_variant="full_device"),
    ]
    outcome = ablation.rank(rows, floors, probe, mode="counts")
    assert outcome.winner == "a"
    assert outcome.shapes == ("a", "b")
    rows[1] = replace(rows[1], engine_value=0.11)
    outcome = ablation.rank(rows, floors, probe, mode="counts")
    assert outcome.winner is None
    assert "fidelity leads among ties: b" in outcome.reason


@pytest.mark.slow
def test_certified_harness_and_loaded_rule_base(
    tmp_path: Path,
    survey: ablation.SurveyTable,
) -> None:
    snapshot = _load_snapshot(FIXTURE)
    reference = build_reference(snapshot, scope="single_qubit_relaxation")
    rng = np.random.default_rng(42)
    circuits = [
        random_clifford_circuit(2, 3, rng=rng),
        ghz_state_circuit(2),
        qft_circuit(2),
        vqe_ansatz_circuit(2, rng=rng),
    ]
    floors = ablation.measure_floor(circuits, reference, shots=128, repeats=3, seed=42, members=2)
    assert {row.shots for row in floors} == {128, 256}
    assert any(row.metric == "hellinger" and row.maximum > 0 for row in floors)
    probe = ablation.resolution_probe(
        snapshot,
        survey,
        _target,
        np.array([0.0001, 0.0001]),
        reference,
        circuits,
        floors=floors,
        members=2,
        shots=128,
        seed=42,
    )
    assert any(row.mode == "density_matrix" and row.resolved for row in probe)
    for shape in ("GaussianMF", "IntervalGaussianMF"):
        base = ablation.build_rule_base(shape, survey, _target)
        model = tmp_path / "model.json"
        ablation.dump_rule_base(base, model, label=shape)
        loaded = ablation.load_rule_base(model)
        for mode in ablation.MODES:
            diagnostics: dict[str, Any] = {}
            options = dict(clamp=survey.clamp, members=2, shots=128, seed=42, floors=floors)
            rows = ablation.run_shape(
                shape,
                base,
                snapshot,
                reference,
                circuits,
                mode=mode,
                diagnostics=diagnostics,
                **options,
            )
            assert rows == ablation.run_shape(
                shape,
                loaded,
                snapshot,
                reference,
                circuits,
                mode=mode,
                **options,
            )
            assert {row.circuit for row in rows} == {circuit.name for circuit in circuits}
            assert all(item["installed_noise_keys"] for item in diagnostics["circuits"].values())
