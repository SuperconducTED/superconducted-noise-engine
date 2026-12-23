"""The fit script (Issue #60 FR-15 and FR-16): the two cuts, what each row set may influence, files."""

from __future__ import annotations

import csv
import json
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from qiskit import QuantumCircuit
from scripts import mf_ablation as ablation
from scripts import train_anfis
from scripts.first_ensemble_run import _load_snapshot

from superconducted.fuzzy.parameterization import partition_anchors
from superconducted.training.anfis import _predict
from superconducted.training.dataset import load_training_tsv
from superconducted.training.parameters import count_trainable_parameters
from superconducted.training.targets import feature_target_fn

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests/fixtures/calibration/ibm_fez_20260513T121322Z_with_gates.json"
REF = "ab" * 20
START = datetime(2026, 7, 1, tzinfo=UTC)
SPLIT, UNTIL = START + timedelta(days=30), START + timedelta(days=40)
GRADIENT, EARLY, AFTER = 30, 10, 8
SECONDS = 24e-9
Row = dict[str, Any]


def _rows() -> list[Row]:
    rng = np.random.default_rng(7)
    rows = []
    for day in range(GRADIENT + EARLY + AFTER):
        t1, t2 = float(rng.uniform(120, 170)), float(rng.uniform(80, 115))
        gamma, lam = feature_target_fn(
            np.array([t1, t2, 0.02]), t_seconds=SECONDS, coherence_unit="us"
        )
        rows.append(
            {
                "last_update_date": (START + timedelta(days=day)).isoformat(),
                "qubit_digest": f"digest-{day}",
                "mean_T1": t1,
                "mean_T2": t2,
                "mean_readout_error": float(rng.uniform(0.015, 0.03)),
                "gamma": float(gamma) * 1.2,
                "lambda": float(lam) * 1.3,
                "weight_uniform": 1.0,
                "weight_hour_of_day": 1.0,
                # A step at the split: a median that reads past it cannot equal the gradient rows'.
                "T1_qubit_std": 20.0 + (day >= GRADIENT) * 30.0 + day * 0.01,
                "T2_qubit_std": 15.0 + (day >= GRADIENT) * 30.0 + day * 0.01,
                "readout_error_qubit_std": 0.004 + (day >= GRADIENT) * 0.01 + day * 1e-6,
            }
        )
    return rows


def _write(path: Path, rows: list[Row]) -> Path:
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, list(rows[0]), delimiter="\t", lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    return path


def _args(dataset: Path, out: Path, *extra: str) -> list[str]:
    fixed = ["--shape", "GaussianMF", "--type", "t1", "--epochs", "2", "--premise-lr", "1.0"]
    cuts = ["--split", SPLIT.isoformat(), "--until", UNTIL.isoformat()]
    source = ["--dataset", str(dataset), "--archive-ref", REF, "--gate-length-ns", "24"]
    return [*source, *fixed, *cuts, "--seed", "0", "--out", str(out), *extra]


def _run(folder: Path, rows: list[Row], *extra: str) -> tuple[dict[str, Any], dict[str, Any]]:
    folder.mkdir()
    out = folder / "fit"
    assert train_anfis.main(_args(_write(folder / "rows.tsv", rows), out, *extra)) == 0
    model = json.loads((folder / "fit.model.json").read_text(encoding="utf-8"))
    metrics = json.loads((folder / "fit.metrics.json").read_text(encoding="utf-8"))
    return model, metrics


def _changed(rows: list[Row], start: int, stop: int) -> list[Row]:
    copy = [dict(row) for row in rows]
    for row in copy[start:stop]:
        row["mean_T1"] = row["mean_T1"] * 1.05
        row["gamma"], row["lambda"] = row["gamma"] * 9.0, row["lambda"] * 9.0
        row["T1_qubit_std"] = 500.0
    return copy


def _fitted(model: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in model.items() if key != "provenance"}


def test_the_two_cuts_give_three_disjoint_row_sets(tmp_path: Path) -> None:
    data = load_training_tsv(_write(tmp_path / "rows.tsv", _rows()), archive_ref=REF)
    cut = train_anfis.cut_rows(data, split=SPLIT, until=UNTIL)
    assert (len(cut.gradient.timestamps), len(cut.early.timestamps), cut.dropped) == (30, 10, 8)
    assert cut.gradient.timestamps[-1] < SPLIT == cut.early.timestamps[0]
    assert cut.early.timestamps[-1] < UNTIL


def test_a_dataset_that_ends_before_until_drops_nothing(tmp_path: Path) -> None:
    rows = _rows()[: GRADIENT + EARLY]
    data = load_training_tsv(_write(tmp_path / "rows.tsv", rows), archive_ref=REF)
    assert train_anfis.cut_rows(data, split=SPLIT, until=UNTIL).dropped == 0


def test_rows_at_or_after_until_influence_nothing(tmp_path: Path) -> None:
    rows = _rows()
    model, metrics = _run(tmp_path / "a", rows)
    changed_model, changed = _run(tmp_path / "b", _changed(rows, GRADIENT + EARLY, len(rows)))
    assert _fitted(model) == _fitted(changed_model)
    for key in ("rmse", "loss_history", "clamp_box", "rows", "diagnostics"):
        assert metrics[key] == changed[key]


def test_early_rows_do_not_touch_a_fit_that_has_no_epoch_to_choose(tmp_path: Path) -> None:
    rows = _rows()
    model, metrics = _run(tmp_path / "a", rows, "--epochs", "0")
    changed_model, changed = _run(
        tmp_path / "b", _changed(rows, GRADIENT, GRADIENT + EARLY), "--epochs", "0"
    )
    assert _fitted(model) == _fitted(changed_model)
    assert metrics["clamp_box"] == changed["clamp_box"]
    for name in train_anfis.MODELS:
        assert metrics["rmse"][name]["gradient"] == changed["rmse"][name]["gradient"]
        assert metrics["rmse"][name]["early"] != changed["rmse"][name]["early"]


def test_early_rows_are_the_trainers_validation_set(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: list[Any] = []
    real: Callable[..., Any] = train_anfis.HybridANFISTrainer

    def spy(**kwargs: Any) -> Any:
        seen.append(kwargs)
        return real(**kwargs)

    monkeypatch.setattr(train_anfis, "HybridANFISTrainer", spy)
    _run(tmp_path / "a", _rows(), "--ridge", "0.5", "--patience", "3", "--max-halvings", "4")
    (kwargs,) = seen
    assert kwargs["validation"].provenance == tuple(f"digest-{day}" for day in range(30, 40))
    assert (kwargs["epochs"], kwargs["premise_lr"], kwargs["ridge"]) == (2, 1.0, 0.5)
    assert (kwargs["patience"], kwargs["max_halvings"], kwargs["fd_step"]) == (3, 4, 6e-6)


def test_the_grid_the_clamp_box_and_the_anchors_come_from_gradient_rows(tmp_path: Path) -> None:
    rows = _rows()
    samples = np.array([[row[name] for name in ablation.FEATURES] for row in rows[:GRADIENT]])
    path = _write(tmp_path / "rows.tsv", rows)
    data = load_training_tsv(path, archive_ref=REF)
    cut = train_anfis.cut_rows(data, split=SPLIT, until=UNTIL)
    survey = train_anfis.gradient_survey(path, cut.gradient)
    assert np.array_equal(survey.samples, samples)
    base, seed = train_anfis.warm_start("GaussianMF", survey, SECONDS, init="anchored")
    assert seed is None
    first = np.array(
        [partition_anchors(column, k=3, placement="quantile")[0] for column in samples.T]
    )
    expected = feature_target_fn(first, t_seconds=SECONDS, coherence_unit="us")
    assert np.array_equal(base.rules[0].consequent_params[:, -1], expected)
    _, metrics = _run(tmp_path / "a", rows)
    assert metrics["clamp_box"]["low"] == np.quantile(samples, 0.01, axis=0).tolist()
    assert metrics["clamp_box"]["high"] == np.quantile(samples, 0.99, axis=0).tolist()


def test_the_interval_footprint_reads_the_gradient_rows_spread_only(tmp_path: Path) -> None:
    rows = _rows()
    path = _write(tmp_path / "rows.tsv", rows)
    data = load_training_tsv(path, archive_ref=REF)
    cut = train_anfis.cut_rows(data, split=SPLIT, until=UNTIL)
    spread = train_anfis.gradient_survey(path, cut.gradient).qubit_spread
    names = ("T1_qubit_std", "T2_qubit_std", "readout_error_qubit_std")
    assert spread.tolist() == [float(np.median([r[n] for r in rows[:GRADIENT]])) for n in names]


def test_the_references_are_fitted_on_gradient_rows(tmp_path: Path) -> None:
    rows = _rows()
    _, metrics = _run(tmp_path / "a", rows)
    y = np.array([[row["gamma"], row["lambda"]] for row in rows])
    x = np.array([[*(row[name] for name in ablation.FEATURES), 1.0] for row in rows])
    early = slice(GRADIENT, GRADIENT + EARLY)
    constant = np.sqrt(np.mean((y[early] - y[:GRADIENT].mean(axis=0)) ** 2, axis=0))
    weights = np.linalg.lstsq(x[:GRADIENT], y[:GRADIENT], rcond=None)[0]
    linear = np.sqrt(np.mean((y[early] - x[early] @ weights) ** 2, axis=0))
    assert metrics["rmse"]["constant"]["early"] == pytest.approx(constant.tolist(), rel=1e-12)
    assert metrics["rmse"]["linear"]["early"] == pytest.approx(linear.tolist(), rel=1e-6)


@pytest.mark.parametrize(
    ("shape", "kind", "premise"), [("GaussianMF", "t1", 18), ("IntervalGaussianMF", "it2", 27)]
)
def test_the_model_file_round_trips_into_the_engine(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, shape: str, kind: str, premise: int
) -> None:
    kept: list[Any] = []
    real = ablation.dump_rule_base

    def spy(base: Any, path: Path, **kwargs: Any) -> None:
        kept.append(base)
        real(base, path, **kwargs)

    monkeypatch.setattr(ablation, "dump_rule_base", spy)
    model, metrics = _run(tmp_path / "a", _rows(), "--shape", shape, "--type", kind)
    loaded = ablation.load_rule_base(tmp_path / "a" / "fit.model.json")
    data = load_training_tsv(tmp_path / "a" / "rows.tsv", archive_ref=REF)
    features = train_anfis.cut_rows(data, split=SPLIT, until=UNTIL).gradient.features
    assert np.allclose(_predict(loaded, features), _predict(kept[0], features), rtol=0, atol=1e-12)
    assert count_trainable_parameters(loaded) == count_trainable_parameters(kept[0])
    assert count_trainable_parameters(loaded).premise == premise
    assert metrics["parameter_count"]["total"] == premise + 216
    assert set(model["standardization"]) == {
        "feature_mean",
        "feature_scale",
        "target_mean",
        "target_scale",
    }
    box = tuple(np.array(metrics["clamp_box"][side]) for side in ("low", "high"))
    ensemble, _ = ablation.build_ensemble(
        _load_snapshot(FIXTURE), loaded, members=1, clamp=(box[0], box[1])
    )
    circuit = QuantumCircuit(1)
    circuit.sx(0)
    _, noise = next(iter(ensemble)).prepare(circuit)
    assert not noise.is_ideal()


def test_two_runs_write_the_same_bytes(tmp_path: Path) -> None:
    dataset = _write(tmp_path / "rows.tsv", _rows())
    for name in ("one", "two"):
        assert train_anfis.main(_args(dataset, tmp_path / name)) == 0
    for suffix in (".model.json", ".metrics.json", ".results.tsv"):
        one, two = (tmp_path / f"{name}{suffix}" for name in ("one", "two"))
        assert one.read_bytes() == two.read_bytes()


def test_the_results_table_repeats_the_metrics(tmp_path: Path) -> None:
    _, metrics = _run(tmp_path / "a", _rows())
    with (tmp_path / "a" / "fit.results.tsv").open(encoding="utf-8", newline="") as stream:
        table = list(csv.DictReader(stream, delimiter="\t"))
    assert len(table) == len(train_anfis.MODELS) * 2 * 2
    for row in table:
        value = metrics["rmse"][row["model"]][row["rows"]][("gamma", "lambda").index(row["output"])]
        assert float(row["rmse"]) == value


def test_the_provenance_names_the_inputs_and_every_setting(tmp_path: Path) -> None:
    model, metrics = _run(tmp_path / "a", _rows())
    provenance = model["provenance"]
    assert provenance == metrics["provenance"]
    assert provenance["archive_ref"] == REF
    assert len(provenance["dataset"]["sha256"]) == 64
    assert provenance["settings"] == {
        "shape": "GaussianMF",
        "type": "t1",
        "init": "anchored",
        "selected_seed": None,
        "seed": 0,
        "epochs": 2,
        "premise_lr": 1.0,
        "ridge": 1e-6,
        "patience": 10,
        "max_halvings": 20,
        "fd_step": 6e-6,
        "gate_length_ns": 24.0,
        "split": SPLIT.isoformat(),
        "until": UNTIL.isoformat(),
    }


def test_a_random_start_walks_seeds_past_a_degenerate_draw(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = _write(tmp_path / "rows.tsv", _rows())
    data = load_training_tsv(path, archive_ref=REF)
    cut = train_anfis.cut_rows(data, split=SPLIT, until=UNTIL)
    survey = train_anfis.gradient_survey(path, cut.gradient)
    verdicts = iter([True, True, False])
    monkeypatch.setattr(train_anfis, "_is_identity", lambda base, features: next(verdicts))
    base, seed = train_anfis.warm_start("GaussianMF", survey, SECONDS, init="random")
    assert seed == 2
    again = np.random.default_rng(2).standard_normal(8)
    drawn = np.concatenate([rule.consequent_params.ravel() for rule in base.rules])[:8]
    assert np.allclose(drawn / drawn[0], again / again[0])


def test_identity_means_no_damping_on_every_row(tmp_path: Path) -> None:
    path = _write(tmp_path / "rows.tsv", _rows())
    data = load_training_tsv(path, archive_ref=REF)
    cut = train_anfis.cut_rows(data, split=SPLIT, until=UNTIL)
    survey = train_anfis.gradient_survey(path, cut.gradient)
    base, _ = train_anfis.warm_start("GaussianMF", survey, SECONDS, init="anchored")
    assert not train_anfis._is_identity(base, survey.samples)
    for rule in base.rules:
        rule.consequent_params[:] = -1.0 * np.abs(rule.consequent_params)
    assert train_anfis._is_identity(base, survey.samples)


def test_the_fitted_and_anchored_figures_are_their_own_models(tmp_path: Path) -> None:
    rows = _rows()
    _, metrics = _run(tmp_path / "a", rows)
    path = tmp_path / "a" / "rows.tsv"
    cut = train_anfis.cut_rows(load_training_tsv(path, archive_ref=REF), split=SPLIT, until=UNTIL)
    survey = train_anfis.gradient_survey(path, cut.gradient)
    anchored, _ = train_anfis.warm_start("GaussianMF", survey, SECONDS, init="anchored")
    fitted = ablation.load_rule_base(tmp_path / "a" / "fit.model.json")
    for name, base in (("trained", fitted), ("anchored", anchored)):
        for label, part in (("gradient", cut.gradient), ("early", cut.early)):
            error = _predict(base, part.features) - part.targets
            expected = np.sqrt(np.mean(error**2, axis=0)).tolist()
            assert metrics["rmse"][name][label] == pytest.approx(expected, rel=1e-9)
    assert metrics["rmse"]["trained"] != metrics["rmse"]["anchored"]


def test_a_draw_that_is_identity_on_some_rows_only_is_viable(tmp_path: Path) -> None:
    path = _write(tmp_path / "rows.tsv", _rows())
    cut = train_anfis.cut_rows(load_training_tsv(path, archive_ref=REF), split=SPLIT, until=UNTIL)
    survey = train_anfis.gradient_survey(path, cut.gradient)
    base, _ = train_anfis.warm_start("GaussianMF", survey, SECONDS, init="anchored")
    middle = float(np.median(survey.samples[:, 0]))
    for rule in base.rules:
        # Both outputs are T1 minus its median: negative, so identity, on half of the rows.
        rule.consequent_params[:] = [[1.0, 0.0, 0.0, -middle]] * 2
    assert not train_anfis._is_identity(base, survey.samples)
    assert train_anfis._is_identity(base, survey.samples[survey.samples[:, 0] < middle])


@pytest.mark.parametrize(
    ("extra", "message"),
    [
        (("--split", UNTIL.isoformat()), "split must be before until"),
        (("--split", "2026-07-31T00:00:00"), "UTC offset"),
        (("--type", "it2"), "not an interval type-2 shape"),
        (("--shape", "IntervalGaussianMF"), "interval type-2 shape"),
        (("--gate-length-ns", "0"), "gate length must be positive"),
    ],
)
def test_misuse_is_refused_before_anything_is_written(
    tmp_path: Path, extra: tuple[str, ...], message: str
) -> None:
    dataset = _write(tmp_path / "rows.tsv", _rows())
    with pytest.raises(ValueError, match=message):
        train_anfis.main(_args(dataset, tmp_path / "fit", *extra))
    assert [path.name for path in tmp_path.iterdir()] == ["rows.tsv"]


def test_an_existing_result_is_not_overwritten(tmp_path: Path) -> None:
    dataset = _write(tmp_path / "rows.tsv", _rows())
    (tmp_path / "fit.results.tsv").write_text("kept", encoding="utf-8")
    with pytest.raises(FileExistsError):
        train_anfis.main(_args(dataset, tmp_path / "fit"))
    assert (tmp_path / "fit.results.tsv").read_text(encoding="utf-8") == "kept"
    assert not (tmp_path / "fit.model.json").exists()
