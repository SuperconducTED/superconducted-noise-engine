"""#61 PR #143: the derivation the lead asked for (6877022015), in exact rationals.

    PYTHONPATH=src python docs/evidence/adr-011-type-reduction/derivation_2026_12_11.py

From the repository root. Plan and predictions:
``docs/implementations/2026-12-11-issue-61-pr143-derivation.md``.

The module gives two things and nothing else. First, the inputs: the sweep's survey, grids and
anchored rule base, whose ``evaluate`` returns the firing bounds and consequents at a point (that is
shipped engine code). Second, the script's values, set beside the derived ones. Every derived value
is computed here, in ``Fraction``, from the findings' section 2 definitions, with none of the
module's reducers:

- ``y_l`` by the switch condition. With the rules sorted by consequent, ``f_hi`` on the first ``k``
  and ``f_lo`` on the rest, it is the average of the ``k`` that lies between the ``k``-th and
  ``k+1``-th consequents; ``y_r`` is the mirror. The module's exhaustive route takes a minimum over
  every ``k`` instead.
- ``Y_lo``, ``Y_hi``, ``S_lo``, ``S_hi``, ``y_BMM = (Y_lo + Y_hi) / 2``, ``y_NT = Y(f_lo + f_hi)``,
  ``m = (y_l + y_r) / 2``, ``Db = |y - m| / (y_r - y_l)``.

Exits 0 when every prediction of the plan holds, 1 otherwise. Writes
``derivation_2026_12_11.out.txt`` beside itself.
"""

from __future__ import annotations

import sys
from collections.abc import Sequence
from fractions import Fraction
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path.cwd()))

from scripts.type_reduction_discrepancy import (
    CONVENTIONS,
    anchor_levels,
    bmm_half_reduce,
    build_grid,
    exhaustive_type_reduce,
    karnik_mendel_detailed,
    load_survey,
    nie_tan_reduce,
)

SURVEY = Path("docs/evidence/feature-distribution/2026-09-08-3d1569d.tsv")
OUT = Path(__file__).with_name("derivation_2026_12_11.out.txt")
ANCHORED = next(c for c in CONVENTIONS if c.name == "anchored")
EPS = Fraction(float(np.finfo(np.float64).eps))
HALF = Fraction(1, 2)


def average(weights: Sequence[Fraction], values: Sequence[Fraction]) -> Fraction:
    """``Y(w) = sum w c / sum w``, exactly."""
    return sum((w * c for w, c in zip(weights, values, strict=True)), Fraction(0)) / sum(
        weights, Fraction(0)
    )


def endpoint(
    lo: Sequence[Fraction], hi: Sequence[Fraction], c: Sequence[Fraction], side: str
) -> tuple[int, Fraction]:
    """The switch index ``k`` and the endpoint, by the switch condition.

    Left: ``f_hi`` on the ``k`` smallest consequents, ``f_lo`` on the rest. Right: the mirror. The
    endpoint is the average of the ``k`` consistent with its own switch:
    ``c_(k-1) <= y_k <= c_(k)``.
    ``g(y) = sum_r w_r(y) (c_r - y)`` is strictly decreasing in ``y`` with one root, so every
    consistent ``k`` gives the same value.
    """
    order = sorted(range(len(c)), key=lambda i: c[i])
    cs = [c[i] for i in order]
    first, rest = ([hi[i] for i in order], [lo[i] for i in order])
    if side == "right":
        first, rest = rest, first
    consistent: list[tuple[int, Fraction]] = []
    for k in range(len(cs) + 1):
        y = average(first[:k] + rest[k:], cs)
        if (k == 0 or cs[k - 1] <= y) and (k == len(cs) or y <= cs[k]):
            consistent.append((k, y))
    if not consistent or len({y for _, y in consistent}) != 1:
        raise RuntimeError(f"switch condition: {len(consistent)} consistent k, values not unique")
    return consistent[0]


def derive(lo_f: np.ndarray, hi_f: np.ndarray, c_f: np.ndarray) -> dict[str, Fraction | int]:
    lo = [Fraction(float(v)) for v in lo_f]
    hi = [Fraction(float(v)) for v in hi_f]
    c = [Fraction(float(v)) for v in c_f]
    k_l, y_l = endpoint(lo, hi, c, "left")
    k_r, y_r = endpoint(lo, hi, c, "right")
    s_lo, s_hi = sum(lo, Fraction(0)), sum(hi, Fraction(0))
    y_lo, y_hi = average(lo, c), average(hi, c)
    y_bmm = (y_lo + y_hi) / 2
    y_nt = average([a + b for a, b in zip(lo, hi, strict=True)], c)
    m, width = (y_l + y_r) / 2, y_r - y_l
    return {
        "k_l": k_l,
        "k_r": k_r,
        "y_l": y_l,
        "y_r": y_r,
        "S_lo": s_lo,
        "S_hi": s_hi,
        "Y_lo": y_lo,
        "Y_hi": y_hi,
        "y_bmm": y_bmm,
        "y_nt": y_nt,
        "m": m,
        "width": width,
        "Db_bmm": abs(y_bmm - m) / width,
        "Db_nt": abs(y_nt - m) / width,
        "tol": 64 * len(c) * EPS * max(abs(v) for v in c),
    }


def script_values(lo: np.ndarray, hi: np.ndarray, c: np.ndarray) -> dict[str, float | int]:
    """What the sweep computes at the point, ``Db`` formed as ``_summary_rows`` forms it."""
    ex_l, ex_r = exhaustive_type_reduce(lo, hi, c)
    km = karnik_mendel_detailed(lo, hi, c)
    y_bmm, y_nt = bmm_half_reduce(lo, hi, c), nie_tan_reduce(lo, hi, c)
    m, width = 0.5 * (ex_l + ex_r), ex_r - ex_l
    return {
        "y_l": ex_l,
        "y_r": ex_r,
        "y_bmm": y_bmm,
        "y_nt": y_nt,
        "Db_bmm": min(abs(y_bmm - m) / width, 0.5),
        "Db_nt": min(abs(y_nt - m) / width, 0.5),
        "passes_l": km.passes_l,
        "passes_r": km.passes_r,
    }


def main() -> int:
    survey = load_survey(SURVEY)
    anchors = anchor_levels(survey.samples)
    lines: list[str] = []
    failures: list[str] = []

    def say(text: str = "") -> None:
        lines.append(text)
        print(text)

    def check(ok: bool, what: str) -> None:
        if not ok:
            failures.append(what)

    def inputs(grid_token: str, row: int, output: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        rule_base = ANCHORED.build(build_grid(grid_token, survey), anchors)
        firing = rule_base.evaluate(np.asarray(survey.samples[row], dtype=np.float64))
        lo, hi = firing.firing_strengths_lower, firing.firing_strengths_upper
        assert lo is not None and hi is not None
        return lo, hi, firing.consequent_outputs[:, output]

    def point(label: str, grid_token: str, row: int, output: int) -> dict[str, float | int]:
        lo, hi, c = inputs(grid_token, row, output)
        d, s = derive(lo, hi, c), script_values(lo, hi, c)
        name = ANCHORED.outputs[output]
        say(f"## {label}: survey row {row}, grid {grid_token}, anchored {name}, R = {len(c)}")
        say(f"   x = {[float(v) for v in survey.samples[row]]}")
        say(f"   tolerance 64 R eps max|c| = {float(d['tol']):.3e}")
        say(f"   switch index: k_l = {d['k_l']}, k_r = {d['k_r']} (of {len(c)} sorted rules)")
        say("   quantity      derived (exact, shown as the nearest double)   script")
        for key in ("y_l", "y_r", "y_bmm", "y_nt", "Db_bmm", "Db_nt"):
            say(f"   {key:<8}  {float(d[key])!r:>40}   {s[key]!r}")
        say(f"   iterative KM passes: left {s['passes_l']}, right {s['passes_r']}")
        tol, width = d["tol"], d["width"]
        assert isinstance(tol, Fraction) and isinstance(width, Fraction)
        check(float(d["y_l"]) == s["y_l"] and float(d["y_r"]) == s["y_r"], f"{label}: 1, endpoints")
        for key in ("y_bmm", "y_nt"):
            check(abs(d[key] - Fraction(s[key])) <= tol, f"{label}: 2, {key}")
        for key in ("Db_bmm", "Db_nt"):
            check(abs(d[key] - Fraction(s[key])) <= tol / width, f"{label}: 3, {key} agreement")
            check(0 <= d[key] <= HALF and 0 <= s[key] <= 0.5, f"{label}: 3, {key} in [0, 1/2]")
        say()
        return s

    say("# Part 1: section 1's table at a few points (anchored convention)")
    say()
    for token in ("g59", "0.3"):
        for output in (0, 1):
            point(f"A, {token}", token, 0, output)

    lam = ANCHORED.outputs.index("lambda")
    g59_rule_base = ANCHORED.build(build_grid("g59", survey), anchors)
    passes, gaps = [], []
    for x in survey.samples:
        firing = g59_rule_base.evaluate(np.asarray(x, dtype=np.float64))
        lo, hi = firing.firing_strengths_lower, firing.firing_strengths_upper
        assert lo is not None and hi is not None
        c = firing.consequent_outputs[:, lam]
        km = karnik_mendel_detailed(lo, hi, c)
        passes.append(max(km.passes_l, km.passes_r))
        gaps.append(abs(bmm_half_reduce(lo, hi, c) - nie_tan_reduce(lo, hi, c)))
    b_row = int(np.argmax(passes))
    say(f"Point B: the row with the most passes at g59 anchored lambda, of {len(passes)} rows")
    b = point("B, g59", "g59", b_row, lam)
    check(max(int(b["passes_l"]), int(b["passes_r"])) >= 2, "B: 4, at least 2 passes")

    say("# Part 2: P9 on rows of g59 anchored lambda")
    say("   y_NT - y_BMM = (S_hi - S_lo)(Y_hi - Y_lo) / (2 (S_lo + S_hi))")
    say("   both sides in exact rationals")
    say()
    by_gap = np.argsort(np.asarray(gaps), kind="stable")
    rows = {
        "the first row": 0,
        "the largest |y_BMM - y_NT|": int(by_gap[-1]),
        "the median |y_BMM - y_NT|": int(by_gap[len(by_gap) // 2]),
    }
    for label, row in rows.items():
        lo, hi, c = inputs("g59", row, lam)
        d = derive(lo, hi, c)
        s_lo, s_hi, y_lo, y_hi = d["S_lo"], d["S_hi"], d["Y_lo"], d["Y_hi"]
        assert isinstance(s_lo, Fraction) and isinstance(s_hi, Fraction)
        assert isinstance(y_lo, Fraction) and isinstance(y_hi, Fraction)
        lhs = d["y_nt"] - d["y_bmm"]
        rhs = (s_hi - s_lo) * (y_hi - y_lo) / (2 * (s_lo + s_hi))
        sign_ok = (lhs > 0) == (y_hi > y_lo) and (lhs < 0) == (y_hi < y_lo)
        say(f"## {label}: survey row {row}")
        say(f"   S_lo = {float(s_lo)!r}, S_hi = {float(s_hi)!r}")
        say(f"   rho = S_hi / S_lo = {float(s_hi / s_lo):.4f}")
        say(f"   Y_lo = {float(y_lo)!r}, Y_hi = {float(y_hi)!r}")
        say(f"   Y_hi - Y_lo = {float(y_hi - y_lo):.4e}")
        say(f"   y_NT - y_BMM = {float(lhs):.6e}; right-hand side {float(rhs):.6e}")
        say(f"   the two sides equal exactly: {lhs == rhs}")
        say(f"   sign of y_NT - y_BMM is the sign of Y_hi - Y_lo: {sign_ok}")
        size = float(abs(lhs) / d["width"])
        say(f"   size against the band width: |y_NT - y_BMM| / (y_r - y_l) = {size:.4f}")
        say()
        check(lhs == rhs, f"P9 {label}: 5, identity exact")
        check(sign_ok and s_hi >= s_lo, f"P9 {label}: 5, sign")

    say(f"predictions that failed: {len(failures)}" + (f": {failures}" if failures else ""))
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
