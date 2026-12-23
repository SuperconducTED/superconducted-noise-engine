"""How far qubits 0 to 3 sit from the device, on the ten snapshots already swept (#62). Exploratory.

    PYTHONPATH="src;." python docs/evidence/mf-ablation/reference-qubits-2026-12-23/offset.py
        --ref b6c5cc031889fe859cc08e78c37c06cb9786ff89

The four benchmark circuits have no layout, so they run on the reference's physical qubits 0 to 3,
while the engine applies one ``(gamma, lambda)`` pair read from the device's mean features. For each
snapshot of ``snapshot-dependence-2026-12-23/sweep.tsv`` this prints the mean target of qubits 0 to
3 over the mean target of every usable qubit, and over the target at the mean features. It opens no
snapshot the sweep did not.
"""

from __future__ import annotations

import argparse
import csv
import subprocess
from pathlib import Path

import numpy as np
from scripts import mf_ablation as mf

from superconducted.calibration.loader import parse_snapshot
from superconducted.training.targets import qubit_targets

RECORDED = "snapshots/2026-09/ibm_fez/20260902T045624000000Z.json"
SWEEP = Path("docs/evidence/mf-ablation/snapshot-dependence-2026-12-23/sweep.tsv")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--ref", required=True)
    args = parser.parse_args()
    listed = subprocess.run(
        ["git", "ls-tree", "-r", "--name-only", args.ref, "--", "snapshots"],
        capture_output=True,
        check=True,
        text=True,
    ).stdout.split()
    files = {Path(path).stem: path for path in listed if "/ibm_fez/" in path}
    lines = [line for line in SWEEP.read_text(encoding="utf-8").splitlines() if line[0] != "#"]
    cases = [row["case"] for row in csv.DictReader(lines, delimiter="\t")]
    paths = [RECORDED, *(files[case] for case in cases if case in files)]
    print("snapshot\tgamma/device\tlambda/device\tgamma/at_mean\tlambda/at_mean")
    ratios = []
    for path in sorted(paths, key=lambda item: Path(item).stem):
        snapshot = mf.load_snapshot_at_ref(Path("."), args.ref, path)
        parsed = parse_snapshot({"properties": dict(snapshot.properties)}, source=path)
        targets = qubit_targets(parsed, mf.gate_lengths(snapshot.properties))
        if not targets.usable[:4].all():
            raise ValueError(f"{path}: qubits 0 to 3 are not all usable")
        four = targets.values[:4].mean(axis=0)
        device = targets.values[targets.usable].mean(axis=0)
        target, _duration, _spread = mf.snapshot_target_fn(snapshot, source=path)
        at_mean = np.asarray(target(mf.ArchiveUnitFeatureExtractor().extract(snapshot)))
        ratio = np.concatenate([four / device, four / at_mean])
        ratios.append(ratio)
        print("\t".join([Path(path).stem[:15], *(f"{value:.3f}" for value in ratio)]))
    table = np.array(ratios)
    print("\t".join(["mean", *(f"{value:.3f}" for value in table.mean(axis=0))]))
    print("\t".join(["days above 1", *(str(int(count)) for count in (table > 1).sum(axis=0))]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
