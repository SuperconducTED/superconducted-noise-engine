"""Does the ADR-019 ablation's winner depend on the snapshot or on the circuit sizes? (#62)

    PYTHONPATH="src;." python docs/evidence/mf-ablation/snapshot-dependence-2026-12-23/sweep.py
        --ref b6c5cc031889fe859cc08e78c37c06cb9786ff89 --out <file>

Every case builds the rule bases, the reference and the circuits with ``scripts/mf_ablation.py``'s
own functions, in density-matrix mode and the ``single_qubit_relaxation`` scope, the two that rank
(#62 section 7, decisions 1 and 2). One member stands for the protocol's eight, which are identical
(#62 section 1.2), and the counts mode, its floors and the probe are not run. ``TanhBellMF`` is left
out: on this survey it is the same model as ``TanhMF``.

The snapshots are fixed by a rule, not chosen: of the archive's ibm_fez files in path order at the
pinned commit, every ``n // 8``-th from the first. The size cases change one setting at a time on
the snapshot of #171's recorded run.
"""

from __future__ import annotations

import argparse
import subprocess
from pathlib import Path

import numpy as np

from scripts import mf_ablation as mf

RECORDED = "snapshots/2026-09/ibm_fez/20260902T045624000000Z.json"
SHAPES = tuple(shape for shape in mf.SHAPES if shape != "TanhBellMF")
SIZES: tuple[tuple[str, dict[str, int]], ...] = (
    ("defaults", {}),
    *((f"n_qubits={n}", {"n_qubits": n}) for n in (2, 3, 5, 6)),
    ("depth=6", {"depth": 6}),
    ("reps=4", {"reps": 4}),
    *((f"seed={seed}", {"seed": seed}) for seed in (43, 44, 45)),
)


def mean_distances(
    sha: str, path: str, *, n_qubits: int = 4, depth: int = 3, reps: int = 2, seed: int = 42
) -> dict[str, float]:
    """``Hbar_s`` of #62 section 6.4 for every shape: mean diagonal Hellinger over the suite."""
    snapshot = mf.load_snapshot_at_ref(Path("."), sha, path)
    survey = mf.load_survey(mf.DEFAULT_SURVEY)
    target, _duration, _spread = mf.snapshot_target_fn(snapshot, source=path)
    rng = np.random.default_rng(seed)
    circuits = [
        mf.random_clifford_circuit(n_qubits, depth, rng=rng),
        mf.ghz_state_circuit(n_qubits),
        mf.qft_circuit(n_qubits),
        mf.vqe_ansatz_circuit(n_qubits, reps, rng=rng),
    ]
    reference = mf.build_reference(snapshot, scope=mf.SCOPES[0])
    out: dict[str, float] = {}
    for shape in SHAPES:
        rows = mf.run_shape(
            shape,
            mf.build_rule_base(shape, survey, target),
            snapshot,
            reference,
            circuits,
            mode="density_matrix",
            clamp=survey.clamp,
            members=1,
            shots=4096,
            seed=seed,
        )
        values = [row.engine_value for row in rows if row.metric == "diagonal_hellinger"]
        out[shape] = float(np.mean(values))
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--ref", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    listed = subprocess.run(
        ["git", "ls-tree", "-r", "--name-only", args.ref, "--", "snapshots"],
        capture_output=True,
        check=True,
        text=True,
    ).stdout.splitlines()
    files = sorted(path for path in listed if "/ibm_fez/" in path)
    step = len(files) // 8
    lines = [
        f"# archive {args.ref}; {len(files)} ibm_fez files, every {step}th from the first",
        "\t".join(("case", "winner", "runner_up", "margin", *SHAPES)),
    ]
    cases = [(name, RECORDED, options) for name, options in SIZES]
    cases += [(Path(path).stem, path, {}) for path in files[::step]]
    for name, path, options in cases:
        found = mean_distances(args.ref, path, **options)
        order = sorted(SHAPES, key=lambda shape: found[shape])
        margin = found[order[1]] - found[order[0]]
        cells = (f"{found[shape]:.6e}" for shape in SHAPES)
        lines.append("\t".join((name, order[0], order[1], f"{margin:.3e}", *cells)))
        print(lines[-1][:110], flush=True)
    args.out.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
