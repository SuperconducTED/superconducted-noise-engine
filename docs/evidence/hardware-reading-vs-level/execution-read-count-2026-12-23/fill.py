"""Give a copied rehearsal folder real reads: day 1 the control file's own, day 2 a later one.

    PYTHONPATH="src;." python <this file> --jobs-dir <copy of the jobs folder> --repo <clone>

The rehearsal device returns nothing at ``t_execute``, so its folders can only show the empty case.
Day 2 takes the first later archived file whose five quantities differ from the control's on a qubit
with Arm A rows. Writes ``properties-at-execution.json`` in the copy, and nothing else.
"""

from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

import numpy as np
from scripts.hardware_execution_read import _arm_a_qubits
from scripts.hardware_reading_vs_level import _git_json, write_json_lf
from scripts.hardware_test_predictors import _record

parser = argparse.ArgumentParser()
parser.add_argument("--jobs-dir", type=Path, required=True)
parser.add_argument("--repo", type=Path, default=Path("."))
args = parser.parse_args()
for number, day in enumerate(("2026-11-02", "2026-11-04")):
    folder = args.jobs_dir / day
    operations = json.loads((folder / "operations.json").read_text(encoding="utf-8"))
    sha, path = operations["archive_sha"], operations["control_file"]["path"]
    document = _git_json(args.repo, sha, path)
    if number == 1:
        qubits = _arm_a_qubits(args.jobs_dir, day)
        control = _record(path, document).values[qubits]
        parent = str(Path(path).parent.as_posix()) + "/"
        listed = subprocess.check_output(
            ["git", "-C", str(args.repo), "ls-tree", "--name-only", sha, parent], text=True
        ).split()
        for later in sorted(name for name in listed if name > path):
            document = _git_json(args.repo, sha, later)
            if not np.array_equal(_record(later, document).values[qubits], control):
                path = later
                break
        else:
            raise SystemExit("no later file differs")
    write_json_lf(folder / "properties-at-execution.json", document["properties"])
    print(day, "reads", path)
