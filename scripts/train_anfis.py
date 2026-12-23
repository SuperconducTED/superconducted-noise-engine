"""Fit a fuzzy rule base to a training-set TSV and write its model, metrics and results table.

    python -m scripts.train_anfis --dataset <tsv> --archive-ref <full sha> --shape GaussianMF
        --type t1 --gate-length-ns 24 --split <ISO-8601> --until <ISO-8601> --seed 0 --out <prefix>

Issue #60 FR-15 and FR-16. Writes ``<out>.model.json`` through #62's ``dump_rule_base``,
``<out>.metrics.json`` and ``<out>.results.tsv``, and refuses to overwrite any of them.

The rows are cut twice, as section 4 of the ladder's pre-registration requires:

- gradient rows, before ``--split``: the grid's anchors, the interval footprint, the clamp box, the
  standardization, the references and every fitted parameter;
- early-stopping rows, from ``--split`` to before ``--until``: which epoch is returned;
- rows from ``--until`` on: dropped before anything is computed, and only counted.

``--type it2`` must not run on the archive before the reducer change of Issue #61: the ladder scores
the first interval type-2 archive fit, whichever it is.
"""

from __future__ import annotations

import argparse
import csv
import io
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from datetime import datetime
from functools import partial
from itertools import count
from pathlib import Path

import numpy as np
import numpy.typing as npt

from scripts import mf_ablation as ablation
from superconducted.fuzzy.defuzzification import NieTanDefuzzifier, WeightedAverageDefuzzifier
from superconducted.fuzzy.parameterization import grid_partition
from superconducted.fuzzy.tsk import TSKRuleBase
from superconducted.integration.aer_factory import is_identity_damping
from superconducted.training.anfis import HybridANFISTrainer, evaluate_rmse
from superconducted.training.dataset import load_training_tsv
from superconducted.training.targets import feature_target_fn
from superconducted.types import TrainingSet

Vector = npt.NDArray[np.float64]
MODELS = ("trained", "anchored", "constant", "linear")
SPREADS = ("T1_qubit_std", "T2_qubit_std", "readout_error_qubit_std")
ROOT = Path(__file__).resolve().parents[1]


@dataclass(frozen=True)
class CutRows:
    """The two row sets a fit may read, and how many later rows were dropped."""

    gradient: TrainingSet
    early: TrainingSet
    dropped: int


def cut_rows(data: TrainingSet, *, split: datetime, until: datetime) -> CutRows:
    """Cut at ``until`` first, then at ``split``; a row at a cut belongs to the later side."""
    if split.tzinfo is None or until.tzinfo is None:
        raise ValueError("split and until need a UTC offset")
    if split >= until:
        raise ValueError("split must be before until")
    fit = data.time_split(until)[0] if data.timestamps[-1] >= until else data
    gradient, early = fit.time_split(split)
    return CutRows(gradient, early, len(data.timestamps) - len(fit.timestamps))


def gradient_survey(path: Path, gradient: TrainingSet) -> ablation.SurveyTable:
    """The gradient rows' features and median qubit spreads, in archive units.

    ``load_training_tsv`` does not return the spread columns, so they are read here for the rows
    whose digest is in ``gradient``.
    """
    wanted = set(gradient.provenance)
    with path.open(encoding="utf-8", newline="") as stream:
        spreads = [
            [float(row[name]) for name in SPREADS]
            for row in csv.DictReader(stream, delimiter="\t")
            if row["qubit_digest"] in wanted
        ]
    if len(spreads) != len(gradient.provenance):
        raise ValueError("The TSV's qubit digests do not match its gradient rows one to one")
    return ablation.SurveyTable(gradient.features, np.median(np.array(spreads), axis=0))


def _is_identity(base: TSKRuleBase, features: Vector) -> bool:
    """Whether every row the base fires on is the identity channel (ADR-024)."""
    defuzzifier = NieTanDefuzzifier() if base.is_interval_type2 else WeightedAverageDefuzzifier()
    return all(is_identity_damping(defuzzifier.defuzzify(base.evaluate(row))) for row in features)


def warm_start(
    shape: str, survey: ablation.SurveyTable, t_seconds: float, *, init: str
) -> tuple[TSKRuleBase, int | None]:
    """The 27-rule quantile grid with anchored consequents, or the first viable random draw.

    Returns the rule base and the seed that ``init="random"`` selected. That walk tries seeds 0, 1,
    2, ... and skips a draw that is the identity channel on every gradient row (FR-15).
    """
    target = partial(feature_target_fn, t_seconds=t_seconds, coherence_unit="us")
    anchored = ablation.build_rule_base(shape, survey, target)
    if init == "anchored":
        return anchored, None
    cls = ablation.SHAPES[shape]
    for seed in count():
        partitions = [
            grid_partition(
                cls,
                values,
                qubit_spread=float(survey.qubit_spread[i]) if anchored.is_interval_type2 else None,
            )
            for i, values in enumerate(survey.samples.T)
        ]
        drawn = TSKRuleBase.from_grid(
            partitions, 2, consequent_init="random", rng=np.random.default_rng(seed)
        )
        if not _is_identity(drawn, survey.samples):
            return drawn, seed
    raise AssertionError("unreachable: count() does not end")


def _rmse(predictions: Vector, targets: Vector) -> list[float]:
    values: list[float] = np.sqrt(np.mean((predictions - targets) ** 2, axis=0)).tolist()
    return values


def reference_rmse(gradient: TrainingSet, rows: TrainingSet) -> dict[str, list[float]]:
    """RMSE on ``rows`` of the gradient rows' mean target and of their least-squares line."""

    def design(data: TrainingSet) -> Vector:
        return np.column_stack((data.features, np.ones(len(data.timestamps))))

    line = np.linalg.lstsq(design(gradient), gradient.targets, rcond=None)[0]
    mean = gradient.targets.mean(axis=0)
    return {
        "constant": _rmse(np.broadcast_to(mean, rows.targets.shape), rows.targets),
        "linear": _rmse(design(rows) @ line, rows.targets),
    }


def _results_table(rmse: dict[str, dict[str, list[float]]], names: Sequence[str]) -> bytes:
    stream = io.StringIO()
    writer = csv.writer(stream, delimiter="\t", lineterminator="\n")
    writer.writerow(("model", "rows", "output", "rmse"))
    for model in MODELS:
        for rows, values in rmse[model].items():
            writer.writerows((model, rows, *cell) for cell in zip(names, values, strict=True))
    return stream.getvalue().encode("utf-8")


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--archive-ref", required=True, help="full commit SHA of the TSV's archive")
    parser.add_argument("--shape", choices=ablation.SHAPES, required=True)
    parser.add_argument("--type", choices=("t1", "it2"), required=True)
    parser.add_argument("--gate-length-ns", type=float, required=True)
    parser.add_argument("--split", type=datetime.fromisoformat, required=True)
    parser.add_argument("--until", type=datetime.fromisoformat, required=True)
    parser.add_argument("--seed", type=int, required=True, help="recorded; the fit draws nothing")
    parser.add_argument("--init", choices=("anchored", "random"), default="anchored")
    parser.add_argument("--epochs", type=int, default=200)
    parser.add_argument("--premise-lr", type=float, default=1.0)
    parser.add_argument("--ridge", type=float, default=1e-6)
    parser.add_argument("--patience", type=int, default=10)
    parser.add_argument("--max-halvings", type=int, default=20)
    parser.add_argument("--fd-step", type=float, default=6e-6)
    parser.add_argument("--out", type=Path, required=True, help="prefix of the three files")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Run one fit; see the module docstring for what each row set may influence."""
    args = _parser().parse_args(argv)
    interval = args.shape == "IntervalGaussianMF"
    if interval != (args.type == "it2"):
        raise ValueError(
            f"--type {args.type}: {args.shape} is "
            f"{'an' if interval else 'not an'} interval type-2 shape"
        )
    if not args.gate_length_ns > 0:
        raise ValueError("gate length must be positive")
    outputs = [
        args.out.with_name(args.out.name + suffix)
        for suffix in (".model.json", ".metrics.json", ".results.tsv")
    ]
    for path in outputs:
        if path.exists():
            raise FileExistsError(path)

    data = load_training_tsv(args.dataset, archive_ref=args.archive_ref)
    cut = cut_rows(data, split=args.split, until=args.until)
    survey = gradient_survey(args.dataset, cut.gradient)
    base, selected_seed = warm_start(args.shape, survey, args.gate_length_ns * 1e-9, init=args.init)
    result = HybridANFISTrainer(
        epochs=args.epochs,
        premise_lr=args.premise_lr,
        ridge=args.ridge,
        seed=args.seed,
        validation=cut.early,
        fd_step=args.fd_step,
        patience=args.patience,
        max_halvings=args.max_halvings,
    ).fit(base, cut.gradient)
    fitted = result.rule_base
    assert isinstance(fitted, TSKRuleBase)

    # The anchored grid is the issue's baseline whatever the fit started from.
    anchored, _ = warm_start(args.shape, survey, args.gate_length_ns * 1e-9, init="anchored")
    rmse: dict[str, dict[str, list[float]]] = {name: {} for name in MODELS}
    for name, rows in (("gradient", cut.gradient), ("early", cut.early)):
        rmse["trained"][name] = evaluate_rmse(fitted, rows).tolist()
        rmse["anchored"][name] = evaluate_rmse(anchored, rows).tolist()
        for reference, values in reference_rmse(cut.gradient, rows).items():
            rmse[reference][name] = values

    provenance = {
        "archive_ref": args.archive_ref,
        "dataset": ablation._survey_record(Path(), args.dataset),
        "code": ablation._code_state(ROOT),
        "environment": ablation._environment_record(),
        "settings": {
            "shape": args.shape,
            "type": args.type,
            "init": args.init,
            "selected_seed": selected_seed,
            "seed": args.seed,
            "epochs": args.epochs,
            "premise_lr": args.premise_lr,
            "ridge": args.ridge,
            "patience": args.patience,
            "max_halvings": args.max_halvings,
            "fd_step": args.fd_step,
            "gate_length_ns": args.gate_length_ns,
            "split": args.split.isoformat(),
            "until": args.until.isoformat(),
        },
    }
    diagnostics = asdict(result.diagnostics)
    constants = [values.tolist() for values in diagnostics.pop("standardization")]
    low, high = survey.clamp
    # The model's parameters are already in raw units; these constants are a record, not a step
    # a reader applies (#62 section 6.3).
    ablation.dump_rule_base(
        fitted,
        outputs[0],
        label="trained",
        target_names=cut.gradient.target_names,
        standardization=dict(
            zip(
                ("feature_mean", "feature_scale", "target_mean", "target_scale"),
                constants,
                strict=True,
            )
        ),
        provenance=provenance,
    )
    outputs[1].write_bytes(
        ablation._json_bytes(
            {
                "rows": {
                    "gradient": len(cut.gradient.timestamps),
                    "early": len(cut.early.timestamps),
                    "dropped": cut.dropped,
                },
                "rmse": rmse,
                "rmse_unit": "raw target units (dimensionless)",
                "loss_history": list(result.loss_history),
                "loss_unit": "standardized units: squared error summed over outputs, "
                "mean over gradient rows",
                "diagnostics": diagnostics,
                "parameter_count": asdict(result.parameter_count),
                "clamp_box": {"low": low.tolist(), "high": high.tolist()},
                "provenance": provenance,
            }
        )
    )
    outputs[2].write_bytes(_results_table(rmse, cut.gradient.target_names))
    print("\n".join(str(path) for path in outputs))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
