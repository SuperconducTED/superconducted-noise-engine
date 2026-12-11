"""Verify issue #62's rule bases, evidence, and certified-harness integration."""

from __future__ import annotations

import hashlib
import json
import subprocess
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

import numpy as np
import pytest
from qiskit import QuantumCircuit
from qiskit_aer.noise import NoiseModel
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
from superconducted.training.targets import (
    feature_target_fn,
    gate_lengths,
    qubit_targets,
    snapshot_target,
)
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
    assert outcome.candidates == ("a", "b")
    rows[1] = replace(rows[1], engine_value=0.11)
    outcome = ablation.rank(rows, floors, probe, mode="counts")
    assert outcome.winner is None
    assert "fidelity leads among ties: b" in outcome.reason


# --- the lead's fixes after review, 2026-12-11 ---------------------------------------------


def test_the_guards_raise_a_shape_row_abort() -> None:
    class InvalidMember:
        crisp_params = np.array([np.nan, 0.0])
        is_degenerate = False

    class DegenerateMember:
        crisp_params = np.array([0.0, 0.0])
        is_degenerate = True

    assert issubclass(ablation.ShapeRowAbortedError, ValueError)
    for member, message in ((InvalidMember(), "target defect"), (DegenerateMember(), "degenerate")):
        members = cast("ablation.FuzzyNoiseModelEnsemble", [member])
        with pytest.raises(ablation.ShapeRowAbortedError, match=message):
            ablation._validate_members(members, "TanhMF")


def test_an_install_with_no_noise_is_refused() -> None:
    circuit = QuantumCircuit(1, name="tiny")
    circuit.sx(0)
    with pytest.raises(
        ablation.ShapeRowAbortedError, match="GaussianMF: no installed noise on tiny"
    ):
        ablation._AuditedPostGate("GaussianMF").install(circuit, NoiseModel(), lambda *_: None)


def test_a_non_finite_result_aborts_the_shape_row(
    monkeypatch: pytest.MonkeyPatch,
    survey: ablation.SurveyTable,
) -> None:
    snapshot = _load_snapshot(FIXTURE)
    reference = build_reference(snapshot, scope="single_qubit_relaxation")
    nan = float("nan")
    row = SimpleNamespace(metric_name="hellinger", engine_value=nan, reference_value=0.1, delta=nan)
    monkeypatch.setattr(ablation, "run_benchmark", lambda *_, **__: [row])
    base = ablation.build_rule_base("GaussianMF", survey, _target)
    with pytest.raises(ablation.ShapeRowAbortedError, match="non-finite result"):
        ablation.run_shape(
            "GaussianMF",
            base,
            snapshot,
            reference,
            [ghz_state_circuit(2)],
            mode="counts",
            clamp=survey.clamp,
            members=2,
            shots=128,
            seed=42,
        )


def _collection_row(shape: str) -> ablation.ResultRow:
    return ablation.ResultRow(
        shape, "T1", "c", 2, None, "counts", "hellinger", 0.1, 0.0, 0.1, 0.05, "no", 0, 2, 128, "s"
    )


def test_an_aborted_model_is_recorded_and_the_others_still_run() -> None:
    calls: list[tuple[str, str, str]] = []

    def fake(shape: str, rule_base: object, *args: object, **options: Any) -> list[Any]:
        calls.append((shape, options["reference_variant"], options["mode"]))
        if shape == "B" and len([c for c in calls if c[0] == "B"]) == 2:
            raise ablation.ShapeRowAbortedError("B: no installed noise on qft_n2")
        options["diagnostics"]["seen"] = True
        return [_collection_row(shape)]

    models = cast("dict[str, ablation.TSKRuleBase]", {"A": object(), "B": object(), "C": object()})
    references = cast("dict[str, NoiseModel]", {"s": object(), "f": object()})
    collected = ablation.collect_shape_rows(
        models,
        references,
        cast("ablation.CalibrationSnapshot", None),
        [],
        resolved={"density_matrix": True, "counts": False},
        clamp=(np.zeros(3), np.ones(3)),
        members=2,
        shots=128,
        seed=42,
        floors=[],
        circuit_parameters={},
        run=fake,
    )
    assert collected.aborted == {"B": "B: no installed noise on qft_n2"}
    assert [row.shape for row in collected.rows] == ["A"] * 4 + ["C"] * 4
    assert set(collected.measurements) == {"A", "C"}
    assert [c[0] for c in calls] == ["A"] * 4 + ["B"] * 2 + ["C"] * 4


def test_an_error_that_is_not_a_guard_still_stops_the_run() -> None:
    def fake(*args: object, **options: Any) -> list[Any]:
        raise RuntimeError("a defect, not a refusal")

    with pytest.raises(RuntimeError, match="a defect"):
        ablation.collect_shape_rows(
            cast("dict[str, ablation.TSKRuleBase]", {"A": object()}),
            cast("dict[str, NoiseModel]", {"s": object()}),
            cast("ablation.CalibrationSnapshot", None),
            [],
            resolved={"density_matrix": True, "counts": True},
            clamp=(np.zeros(3), np.ones(3)),
            members=2,
            shots=128,
            seed=42,
            floors=[],
            circuit_parameters={},
            run=fake,
        )


def test_tanh_and_tanh_bell_are_one_model_on_the_committed_survey(
    survey: ablation.SurveyTable,
) -> None:
    models = {shape: ablation.build_rule_base(shape, survey, _target) for shape in ablation.SHAPES}
    assert ablation.identical_models(models, survey.samples) == [("TanhMF", "TanhBellMF")]
    pair = {shape: models[shape] for shape in ("GaussianMF", "IntervalGaussianMF")}
    assert ablation.identical_models(pair, survey.samples) == []


def _dm_rows(values: dict[str, tuple[float, float]]) -> list[ablation.ResultRow]:
    rows = []
    for shape, (hellinger, fidelity) in values.items():
        base = ablation.ResultRow(
            shape,
            "T1",
            "suite",
            2,
            None,
            "density_matrix",
            "diagonal_hellinger",
            hellinger,
            0.0,
            hellinger,
            None,
            "yes",
            0,
            2,
            None,
            "single_qubit_relaxation",
        )
        rows += [base, replace(base, metric="state_fidelity", engine_value=fidelity)]
    return rows


DM_PROBE = [
    ablation.ProbeRow("suite", "density_matrix", (0.1,), (0.1,), (0.1,), 0.5, 0.01, None, True)
]


def test_rank_in_density_matrix_mode_reports_the_margin_over_the_probe() -> None:
    rows = _dm_rows({"a": (0.30, 0.90), "b": (0.10, 0.95), "c": (0.20, 0.92)})
    outcome = ablation.rank(rows, [], DM_PROBE, mode="density_matrix")
    assert outcome.winner == "b"
    assert outcome.candidates == ("b", "c", "a")
    assert outcome.margin == pytest.approx(0.10)
    assert outcome.margin_over_probe == pytest.approx(0.20)


def test_identical_models_are_one_candidate() -> None:
    rows = _dm_rows({"a": (0.30, 0.90), "b": (0.10, 0.95), "c": (0.10, 0.95)})
    tied = ablation.rank(rows, [], DM_PROBE, mode="density_matrix")
    assert tied.winner is None
    assert "Margin does not exceed" in tied.reason
    merged = ablation.rank(rows, [], DM_PROBE, mode="density_matrix", identical=[("b", "c")])
    assert merged.winner == "b = c"
    assert merged.candidates == ("b = c", "a")
    assert merged.margin == pytest.approx(0.20)


def test_the_target_is_feature_target_fn_in_microseconds_at_the_median_sx_length(
    survey: ablation.SurveyTable,
) -> None:
    snapshot = _load_snapshot(FIXTURE)
    lengths = gate_lengths(snapshot.properties)
    parsed = ablation.parse_snapshot({"properties": dict(snapshot.properties)}, source="fixture")
    targets = qubit_targets(parsed, lengths)
    usable = [lengths[q.index] for q, ok in zip(parsed.qubits, targets.usable, strict=True) if ok]
    summary = snapshot_target(targets)
    assert summary is not None
    target, duration, spread = ablation.snapshot_target_fn(snapshot)
    assert duration == float(np.median(usable))
    np.testing.assert_array_equal(spread, summary.std)
    for x in survey.samples[:5]:
        expected = feature_target_fn(x, t_seconds=duration, coherence_unit="us")
        np.testing.assert_array_equal(target(x), expected)


def _git(repo: Path, *args: str) -> None:
    subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args],
        cwd=repo,
        check=True,
        capture_output=True,
    )


def test_the_code_state_is_dirty_only_for_tracked_changes(tmp_path: Path) -> None:
    _git(tmp_path, "init", "-q")
    (tmp_path / "a.txt").write_text("one\n", encoding="utf-8")
    _git(tmp_path, "add", "a.txt")
    _git(tmp_path, "-c", "commit.gpgsign=false", "commit", "-q", "-m", "a")
    state = ablation._code_state(tmp_path)
    assert state["dirty"] is False
    assert len(state["commit"]) == 40
    (tmp_path / "evidence.txt").write_text("output\n", encoding="utf-8")
    assert ablation._code_state(tmp_path)["dirty"] is False
    (tmp_path / "a.txt").write_text("two\n", encoding="utf-8")
    assert ablation._code_state(tmp_path)["dirty"] is True


def test_the_survey_is_recorded_by_posix_path_and_hash(tmp_path: Path) -> None:
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "survey.tsv").write_bytes(b"a\tb\n1\t2\n")
    record = ablation._survey_record(tmp_path, Path("docs") / "survey.tsv")
    assert record == {
        "path": "docs/survey.tsv",
        "sha256": hashlib.sha256(b"a\tb\n1\t2\n").hexdigest(),
    }


def test_the_thread_setting_is_recorded(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OMP_NUM_THREADS", "1")
    assert ablation._environment_record() == {"omp_num_threads": "1"}
    monkeypatch.delenv("OMP_NUM_THREADS")
    assert ablation._environment_record() == {"omp_num_threads": None}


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


def _small_suite() -> list[QuantumCircuit]:
    rng = np.random.default_rng(42)
    return [
        random_clifford_circuit(2, 3, rng=rng),
        ghz_state_circuit(2),
        qft_circuit(2),
        vqe_ansatz_circuit(2, rng=rng),
    ]


@pytest.mark.slow
def test_resolved_rows_follow_the_floor_once_the_probe_separates(
    survey: ablation.SurveyTable,
) -> None:
    snapshot = _load_snapshot(FIXTURE)
    reference = build_reference(snapshot, scope="single_qubit_relaxation")
    circuits = _small_suite()
    floors = ablation.measure_floor(circuits, reference, shots=128, repeats=3, seed=42, members=2)
    maxima = ablation._floor_maxima(floors)
    base = ablation.build_rule_base("GaussianMF", survey, _target)
    options: dict[str, Any] = dict(clamp=survey.clamp, members=2, shots=128, seed=42, floors=floors)
    for mode in ablation.MODES:
        rows = ablation.run_shape(
            "GaussianMF",
            base,
            snapshot,
            reference,
            circuits,
            mode=mode,
            probe_resolved=True,
            **options,
        )
        for row in rows:
            bound = maxima[row.circuit, row.metric] if mode == "counts" else 0.0
            assert row.resolved == ("yes" if abs(row.delta) > bound else "no")
        if mode == "density_matrix":
            assert any(row.resolved == "yes" for row in rows)
        unresolved = ablation.run_shape(
            "GaussianMF",
            base,
            snapshot,
            reference,
            circuits,
            mode=mode,
            probe_resolved=False,
            **options,
        )
        assert all(row.resolved == "no" for row in unresolved)


def _tables(survey: ablation.SurveyTable) -> tuple[bytes, bytes, bytes]:
    snapshot = _load_snapshot(FIXTURE)
    reference = build_reference(snapshot, scope="single_qubit_relaxation")
    circuits = _small_suite()
    floors = ablation.measure_floor(circuits, reference, shots=128, repeats=3, seed=42, members=2)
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
    base = ablation.build_rule_base("TriangularMF", survey, _target)
    rows = [
        row
        for mode in ablation.MODES
        for row in ablation.run_shape(
            "TriangularMF",
            base,
            snapshot,
            reference,
            circuits,
            mode=mode,
            clamp=survey.clamp,
            members=2,
            shots=128,
            seed=42,
            floors=floors,
            probe_resolved=True,
        )
    ]
    return (
        ablation._tsv(rows, ablation.ResultRow),
        ablation._tsv(floors, ablation.FloorRow),
        ablation._tsv(probe, ablation.ProbeRow),
    )


@pytest.mark.slow
def test_two_runs_with_one_seed_give_byte_identical_tables(survey: ablation.SurveyTable) -> None:
    assert _tables(survey) == _tables(survey)
