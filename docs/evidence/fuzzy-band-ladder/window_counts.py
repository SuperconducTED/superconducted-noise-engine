"""Row counts per window for #161's pre-registration. Counts only: no band, no score, no model.

Issue #161 (gate L4). Plan: ``docs/implementations/2026-12-01-issue-161-preregistration.md``.

The pairs are the persistence ladder's own: this script imports ``build_pairs`` and the archive
walk from ``../persistence-band/measure_persistence_band.py``, so there is one definition of a
pair. For each horizon and component it prints:

- the training change pairs, split at 2026-08-10 into fit and calibration pairs, and the fit
  pairs whose outcome lands at or after 2026-08-10 (the straddlers the pre-registration drops);
- the test change pairs, which must equal ``pairs.tsv``'s, or the script stops;
- the test days with rows, and the calendar span they lie in;
- the size of the rolling conformal window at each test change row: change pairs with
  ``t - 30 d < t' + H <= t`` and ``t' >= 2026-08-10``;
- the archive files on either side of 2026-08-10.

From the committed training set it prints the states before 2026-07-20, 2026-08-10 and
2026-09-01. Nothing is random and nothing is timed, so two runs at one ref print the same bytes.

Run from the repository root with ``PYTHONPATH`` holding the root and ``src``::

    python docs/evidence/fuzzy-band-ladder/window_counts.py --repo . --ref 5828b4a2 \\
        --pairs docs/evidence/persistence-band/pairs.tsv \\
        --training-set docs/evidence/training-set/2026-10-17-e5688d2f.tsv
"""

from __future__ import annotations

import argparse
import csv
import importlib.util
import sys
from collections import Counter
from datetime import date
from pathlib import Path
from types import ModuleType

import numpy as np

CUT = "2026-09-01T00:00:00+00:00"
CALIBRATION_START = "2026-08-10T00:00:00+00:00"
EARLY_STOP_START = "2026-07-20"
WINDOW_DAYS = 30.0
MIN_WINDOW_PAIRS = 20
COMPONENTS = ("gamma", "lambda")


def _persistence_module(repo: Path) -> ModuleType:
    path = repo / "docs" / "evidence" / "persistence-band" / "measure_persistence_band.py"
    spec = importlib.util.spec_from_file_location("measure_persistence_band", path)
    if spec is None or spec.loader is None:
        raise SystemExit(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _pairs_tsv_counts(path: Path) -> dict[tuple[int, str], int]:
    counts: Counter[tuple[int, str]] = Counter()
    with path.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle, delimiter="\t"):
            for comp in COMPONENTS:
                if row[f"change_{comp}"] == "1":
                    counts[(round(float(row["horizon_h"])), comp)] += 1
    return dict(counts)


def _training_set_counts(path: Path) -> list[tuple[str, int]]:
    with path.open(encoding="utf-8", newline="") as handle:
        stamps = [row["last_update_date"] for row in csv.DictReader(handle, delimiter="\t")]
    bounds = (EARLY_STOP_START, CALIBRATION_START[:10], CUT[:10])
    out = [(f"before {b}", sum(1 for s in stamps if s < b)) for b in bounds]
    out.append(("total", len(stamps)))
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo", required=True, type=Path)
    ap.add_argument("--ref", required=True)
    ap.add_argument("--pairs", required=True, type=Path)
    ap.add_argument("--training-set", required=True, type=Path)
    ap.add_argument("--backend", default="ibm_fez")
    args = ap.parse_args()

    m = _persistence_module(args.repo)
    cut = m._epoch(CUT)
    cal = m._epoch(CALIBRATION_START)
    files = m.load_files(args.repo, args.ref, args.backend)
    states = m.distinct_states(files)
    as_of = m.AsOf(files)
    expected = _pairs_tsv_counts(args.pairs)

    print(f"ref {args.ref}, backend {args.backend}")
    print(f"files {len(files)}, distinct states {len(states)}")
    before = [f for f in files if f.time < cal]
    after = [f for f in files if f.time >= cal]
    print(f"last file before {CALIBRATION_START}: {m._iso(before[-1].time)} ({before[-1].path})")
    print(f"first file at or after it: {m._iso(after[0].time)} ({after[0].path})")

    for horizon in m.HORIZONS_H:
        h = round(horizon)
        pairs, _dropped = m.build_pairs(files, states, as_of, horizon, cut)
        for ci, comp in enumerate(COMPONENTS):
            train = m.rows_of(pairs, ci, "change", True)
            test = m.rows_of(pairs, ci, "change", False)
            fit = [p for p in train if files[p.state].time < cal]
            straddle = [p for p in fit if files[p.state].time + horizon * m.HOUR >= cal]
            calib = [p for p in train if files[p.state].time >= cal]
            if len(test) != expected.get((h, comp)):
                raise SystemExit(
                    f"H={h} {comp}: {len(test)} test change pairs, pairs.tsv has "
                    f"{expected.get((h, comp))}"
                )
            days = sorted({m._iso(files[p.state].time)[:10] for p in test})
            span = (date.fromisoformat(days[-1]) - date.fromisoformat(days[0])).days + 1
            pool = sorted(
                files[p.state].time + horizon * m.HOUR
                for p in train + test
                if files[p.state].time >= cal
            )
            resolved = np.asarray(pool)
            sizes = []
            for p in test:
                t = files[p.state].time
                lo = np.searchsorted(resolved, t - WINDOW_DAYS * 86400.0, side="right")
                hi = np.searchsorted(resolved, t, side="right")
                sizes.append(int(hi - lo))
            arr = np.asarray(sizes)
            print(
                f"H={h} {comp}: train change {len(train)} = fit {len(fit)} + calibration "
                f"{len(calib)}; fit pairs with t + H >= 2026-08-10: {len(straddle)}; "
                f"test change {len(test)} (pairs.tsv {expected[(h, comp)]})"
            )
            print(
                f"  test days with rows {len(days)}, calendar span {days[0]} to {days[-1]} "
                f"({span} days)"
            )
            print(
                f"  rolling window pairs at test rows: min {arr.min()}, median "
                f"{float(np.median(arr)):g}, max {arr.max()}; rows below {MIN_WINDOW_PAIRS}: "
                f"{int((arr < MIN_WINDOW_PAIRS).sum())}"
            )

    for label, count in _training_set_counts(args.training_set):
        print(f"training set {args.training_set.name}: {label}: {count}")


if __name__ == "__main__":
    main()
