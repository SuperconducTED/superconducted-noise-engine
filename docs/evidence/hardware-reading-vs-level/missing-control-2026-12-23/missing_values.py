"""How often an archived ibm_fez file lacks a value the execution-time reading needs (#125).

    PYTHONPATH="src;." python docs/evidence/hardware-reading-vs-level/missing-control-2026-12-23/missing_values.py
        --ref <calibration-data commit>

Evidence for amendment 43. Every JSON under ``snapshots/`` at the commit goes through the scorer's
own ``collect``. For each file it counts the non-finite cells of the five quantities, and asks
whether the qubit missing a value is marked not operational in that same file, by amendment 20's
``not_operational_qubits`` against a target that holds every qubit, so that only its ``gate_error``
rule can fire. Blobs are read through one ``git cat-file --batch``; ``iter_archive`` starts one
``git show`` per file.
"""  # noqa: E501

from __future__ import annotations

import argparse
import json
import subprocess
from collections import Counter
from collections.abc import Iterator
from datetime import UTC, datetime
from typing import Any

import numpy as np
from qiskit.circuit import Measure
from qiskit.circuit.library import SXGate, XGate
from qiskit.transpiler import Target

from scripts.hardware_reading_vs_level import not_operational_qubits
from scripts.hardware_test_predictors import QUANTITIES, collect

BACKEND = "ibm_fez"


def documents(sha: str) -> Iterator[tuple[str, dict[str, Any]]]:
    listed = subprocess.run(
        ["git", "ls-tree", "-r", sha, "--", "snapshots/"], capture_output=True, check=True
    ).stdout.decode()
    items = sorted(
        (line.split("\t")[1], line.split()[2])
        for line in listed.splitlines()
        if line.endswith(".json")
    )
    with subprocess.Popen(
        ["git", "cat-file", "--batch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE
    ) as git:
        assert git.stdin is not None and git.stdout is not None
        for path, blob in items:
            git.stdin.write(blob.encode() + b"\n")
            git.stdin.flush()
            size = int(git.stdout.readline().split()[2])
            raw = git.stdout.read(size)
            git.stdout.read(1)
            try:
                doc = json.loads(raw)
            except (ValueError, UnicodeError):
                doc = {}
            yield path, doc if isinstance(doc, dict) else {}
        git.stdin.close()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--ref", required=True)
    args = parser.parse_args()
    sha = subprocess.run(
        ["git", "rev-parse", "--verify", f"{args.ref}^{{commit}}"],
        capture_output=True, check=True, text=True,
    ).stdout.strip()  # fmt: skip

    targets: dict[int, Target] = {}
    dead: dict[str, set[int]] = {}

    def marked() -> Iterator[tuple[str, dict[str, Any]]]:
        for path, doc in documents(sha):
            if doc.get("backend") == BACKEND and isinstance(doc.get("properties"), dict):
                n = len(doc["properties"]["qubits"])
                if n not in targets:
                    target = Target(num_qubits=n)
                    for gate in (XGate(), SXGate(), Measure()):
                        target.add_instruction(gate, {(q,): None for q in range(n)})
                    targets[n] = target
                dead[path] = set(not_operational_qubits(doc["properties"], targets[n]))
            yield path, doc

    collected = collect(marked(), backend=BACKEND, until=datetime.now(UTC))
    cells: Counter[str] = Counter()
    qubits: Counter[int] = Counter()
    operational: list[str] = []
    for record in collected.files:
        for q, j in zip(*np.nonzero(~np.isfinite(record.values)), strict=True):
            cells[QUANTITIES[j]] += 1
            qubits[int(q)] += 1
            if int(q) not in dead[record.path]:
                operational.append(f"{record.path} qubit {q} {QUANTITIES[j]}")
    print(f"calibration-data {sha}")
    print(f"{BACKEND} files {len(collected.files)}; skipped {dict(collected.skipped)}")
    print(
        f"first {collected.files[0].time.isoformat()}, last {collected.files[-1].time.isoformat()}"
    )
    print(f"days with a file: {len({r.time.date() for r in collected.files})}")
    print(f"non-finite cells by quantity: {dict(sorted(cells.items()))}")
    print(f"non-finite cells by qubit: {dict(sorted(qubits.items()))}")
    print(f"of those, on a qubit its own file marks operational: {len(operational)}")
    for line in operational[:20]:
        print(f"  {line}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
