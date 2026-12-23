# Ranking the membership functions over many days (ADR-019 item 2, #62): draft

**Status: draft, not adopted. No further snapshot may be run on it.** Moving ADR-019's item 2 from one snapshot to
many is approved by the lead's signature under Dr. Akba's delegation (register entry of 2026-12-23). That approval does
not cover this rule, and @bengisucvd has not reviewed it. On
adoption it is frozen in a dated note, and only then does anyone write or run the scoring script.

## 1. What is already known

The ten snapshots of `docs/evidence/mf-ablation/snapshot-dependence-2026-12-23/` have been seen, and this rule was written
after seeing them:

- Five shapes win at least one day.
- Best to worst, the shapes differ by 3% to 11% of the day's best mean Hellinger distance. The winner leads the runner-up
  by 0.07% to 5.8%.
- So **"not resolved" is the likely outcome** under the margin in section 5.

**The reference sits on unusual qubits.** The four circuits have no layout, so they run on physical qubits 0 to 3. The
engine applies one `(gamma, lambda)` pair, read from the device's mean features. On the ten days, the mean `lambda` of
qubits 0 to 3 is 0.42 of the mean over all usable qubits (0.25 to 0.87, below 1 on all ten); for `gamma` the ratio is 1.08
(0.87 to 1.34). Source: `docs/evidence/mf-ablation/reference-qubits-2026-12-23/`, exploratory. More days do not average
this away: a shape whose error leans towards those four qubits would win for that reason.

## 2. Questions for @bengisucvd, which block adoption

1. **Which qubits does the reference use?**
   - (a) Qubits 0 to 3 every day, as the runner does now. Simplest, and keeps the offset above.
   - (b) Four usable qubits drawn afresh each day with a fixed seed. **Proposed**: over many days the reference then stands
     for the device. It needs a change to the runner, with its own plan and tests.
   - (c) Every qubit at the target at the mean features. No offset, but it measures only how well a shape interpolates a
     function we already know in closed form.
2. **Is 5% the right margin** (section 5)?
3. **Is the block-length procedure sound** (section 6)?

## 3. The days

- **Archive.** `calibration-data` at `b6c5cc031889fe859cc08e78c37c06cb9786ff89`, `ibm_fez` only.
- **Out of sample.** The grid, the clamp and the IT2 spread come from the survey of 2026-09-08, whose last snapshot is
  2026-09-06. Only UTC days after that date rank: 86 days, 2026-09-07 to 2026-12-05.
- **Seen days are out.** Six of the ten swept days fall in that range (09-19, 10-05, 10-20, 11-03, 11-22, 12-05). They
  are excluded, which leaves **80**. The earlier days may be reported, in a separate table that ranks nothing.
- **One snapshot per day**, the first by file name.
- **Repeats.** If the chosen snapshot's per-qubit `T1` and `T2` equal those of the previous chosen day, the day is dropped.
- **Unusable days.** A day is dropped if its features or its reference qubits have no usable target. No value is filled in.
- Every dropped day is listed with its reason. Below 40 remaining days the result is "not resolved". Clamped days stay and
  are counted.

## 4. The candidates and the figure

Six candidates: the seven shapes, with `TanhMF` and `TanhBellMF` as one because they are the same model on this survey.
Mode, scope and sizes as ADR-019's note of 2026-12-23. For shape `s` and day `d`, `H(s, d)` is the mean over the four
circuits of the diagonal Hellinger distance to the reference. `M(s)` is its mean over the days.

## 5. The rule

The leader is the shape with the smallest `M`. It is named the winner only if both hold against **each** of the other five:

1. **Difference.** The simultaneous 95% interval of the mean paired difference `H(leader, d) - H(other, d)` lies below 0.
   The interval comes from a day-block bootstrap (10,000 draws, seed 42) with the maximum studentized statistic over all
   15 pairs, because the leader is chosen from the same data.
2. **Size.** `M(other)` is at least 5% above `M(leader)`. Below that, the choice of shape is not worth a design decision.
   The number is a proposal, not derived. It replaces the runner's 1e-9, which only guards against rounding.

Otherwise the result is **"not resolved at this protocol"**, and every shape that fails a condition against the leader is
listed as tied with it. Mean fidelity is reported beside `M` and decides nothing.

**For ADR-009**, one contrast is named in advance: `IntervalGaussianMF` against `GaussianMF`, with its own 95% interval
and the same 5%. It is one input to ADR-009 and does not decide it.

## 6. The block length

Neighbouring days are alike, so days are resampled in blocks. The length is fixed by a simulation on synthetic numbers,
before any further snapshot is run:

- Six equal shapes, 80 days, day effects with lag-1 correlation 0, 0.5 and 0.8, 2,000 runs each, blocks of 3, 7 and 14 days.
- Record how often condition 1 alone names a winner, when there is none.
- Use the shortest length whose rate is at most 5% plus two Monte Carlo standard errors in all three cases. If none
  qualifies, the rule comes back for review; it is not run with a looser rate.

## 7. What is reported either way

The table of `M`, all 15 intervals, the dropped days, the clamped days, wins per shape as a description only, and the
ranking on the earlier in-sample days, marked as such. Laptop figures are provisional until the desktop repeats them.

## 8. Limits

One device and one three-month period. Four small circuits. Single-qubit relaxation only, so the reference is itself a
model and not the hardware. The rule bases are anchored and not trained, so the result is about shapes on this grid, not
about a trained engine.
