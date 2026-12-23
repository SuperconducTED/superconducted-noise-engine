# 2026-12-11: #61 PR #143, Burak's review of `08a375a5`: the mutation runner's rule, the runbook, the stated bound

## Problem / Motivation

@BurakOztekin's review 6157023450 (2026-12-02, CHANGES_REQUESTED at `08a375a5`) confirms the exact reference and asks
for three more changes:

1. **The mutation runner counts every pytest exit 1 as a kill.** With a pytest plugin that breaks test setup, M1 read
   KILLED with 679 setup errors and the runner exited 0. Setup and teardown failures are a harness error, with a
   regression test.
2. **The last runbook passes `compare_sweep.py` its files in the wrong order.** The new sweep must come first: the
   check that the iterative route stays within tolerance reads the first file only. With a gap of 100 planted in the
   new file, the runbook's order passed and the right order failed. The command is to be fixed, and the steps piped
   through `tail` must not lose a failure.
3. **The module docstring says the float routes always stay within tolerance,** which the iterative KM counterexample
   in the same file contradicts. The statement is to be limited to the inputs that are verified.

**Reproduced, unchanged, at `08a375a5`** (`reproduce-2026-12-11.txt` in the evidence folder):

- Finding 1: with a plugin whose `pytest_runtest_setup` raises (loaded through `PYTEST_PLUGINS`, which the runner does
  not refuse), `mutate.py "M1 route_gap=0.0"` printed `KILLED (679 errors in 3.92s)` and exited 0.
- Finding 2: a copy of `2026-12-01-e5410b77.tsv` with `km_route_gap_over_tolerance_max` set to 100 in its first row
  passes in the runbook's order (exit 0) and fails in the usage's order (exit 1, "largest 100 tolerances").
- **Finding 2 reaches the committed record.** The laptop script of 2026-12-01 (`C:\t1d-local\run143.sh`, line 33) used
  the same reversed order, so `compare-2026-12-01.txt` and criterion 7 of
  `2026-12-01-issue-61-pr143-exact-reference.md` checked the gap column of `2026-11-11-35da0446.tsv`, not of the new
  sweep. Run in the right order, `2026-12-01-e5410b77.tsv` against `2026-11-11-35da0446.tsv` exits 0 with the same
  output, so the record's conclusion stands; its check did not test what it said.
- Finding 3: the unconditional sentence is in the module docstring (line 24) and in the 2026-12-01 record (line 70);
  the evidence README (line 287) reads as unconditional; findings section 18.3 is already limited to the review's
  inputs.

**Who decides now.** From 2026-12-11 the lead takes this PR over: Bengisu is busy with her senior thesis. The comment of
2026-12-01 (7307258971) said the decisions were hers and Mert's place here was comment only; that changes today. The
commits from here carry no `Co-authored-by` line for her, because she takes no part in them.

## What changes (planned)

| File | What it will do |
| --- | --- |
| `docs/evidence/adr-011-type-reduction/mutate.py` | A kill needs pytest exit 1, at least one `FAILED` line and no `ERROR` line in its `-rfE` summary; the unmutated tests must pass first (a baseline), or the runner stops before any mutant. |
| `tests/test_type_reduction_mutate.py` | The new rule by its cases, the runner run as a subprocess in a temporary tree with a setup-breaking plugin and without it, and the runbook's shape. |
| `docs/evidence/adr-011-type-reduction/runbook-2026-12-11.sh` | The desktop runbook as a script: `set -euo pipefail`, each step's whole output kept in a file, `compare_sweep.py` given the new sweep first. |
| `scripts/type_reduction_discrepancy.py` | The docstring's bound stated per route, only where a test or a sweep column checks it. |
| `docs/evidence/adr-011-type-reduction/README.md` | The same limit on line 287's sentence, and the corrected compare order. |
| `docs/implementations/2026-12-01-issue-61-pr143-exact-reference.md` | Dated correction markers on line 70's sentence and on criterion 7's compare, by addition. |
| `docs/evidence/adr-011-type-reduction/mutate_runner.py` | The mutation check of this change: mutants of `mutate.py`, each with its prediction, and a control. |
| evidence files | The reproduction, the failing run before the code, the mutation outputs, the runbook's run and the gates. |

Not changed: the reference, the reducers, the sweep and its committed TSVs, `compare_sweep.py`, anything under `src/`.

## Implementation approach

**The runner's rule** is `mutate_a42.py`'s (PR #169), which took it from this very finding:

- `killed`: exit 1, at least one `FAILED` line and no `ERROR` line in the `-rfE` short summary;
- `survived`: exit 0;
- `harness error`: anything else, an exit 1 from setup or teardown errors alone or mixed with failures included.

A mutant that breaks a fixture would read as a harness error under this rule. None of today's 24 kills does: every
line of `mutate.out.txt` reads "N failed, M passed", with no error. **The baseline** runs the unmutated tests once, in
the same environment and with the same command, before the first mutant. Anything but exit 0 stops the runner with
exit 1 and no file touched. That catches a broken environment however it was loaded (`PYTEST_PLUGINS`, an installed
entry point, a `conftest.py`), where the per-mutant rule alone would only see harness errors.

**The regression test** runs the real runner as a subprocess in a temporary tree with a stub target that contains M1's
text and a stub test that reads the target, so the mutant can be killed in seconds. Its cases:

- with the setup-breaking plugin, the run stops at the baseline, exit 1, and no line reads KILLED;
- without it, M1 is killed and the run exits 0, the positive control.

**The runbook** becomes a script, because the comment's block cannot be tested and depends on `tail` keeping quiet
about failures. It takes the interpreter and an output folder, refuses a dirty tree, and keeps each step's whole
output in a file. The mutation runs in a `git archive` copy, as the comment's block did.

## Mathematical / Statistical details

None: the rules here are about which outputs count as evidence. The bound itself is unchanged: `64 R eps max|c|` per
point, with `R` the rule count and `c` the consequents.

## Design decisions

- **A plugin refusal instead of the baseline:** refusing `PYTEST_PLUGINS`, as `PYTEST_ADDOPTS` is refused, would close
  the route Burak used and leave the others (entry points, a stray `conftest.py`). The baseline catches all of them, and
  the strict rule still covers a mutant that breaks setup only once applied.
- **A test that reads the runbook:** brittle in principle, but the defect was in a runbook, so the test checks only
  what went wrong: `set -euo pipefail`, and the sweep the script wrote as `compare_sweep.py`'s first argument.
- **Dated records** get correction markers by addition, as on PR #165; their figures stay.

## Verification (criteria, fixed before the tests)

1. **Reproduction first.** Findings 1 and 2 are reproduced at `08a375a5` and recorded before any change.
2. **Tests before code.** The new tests are committed before the code and fail for the predicted reason: the rule's
   cases on the old one-argument `classify`, the plugin case on the old exit 0, the runbook's on its absence.
3. **After the code:** `tests/test_type_reduction.py` and `tests/test_type_reduction_mutate.py` pass. `mutate.py all`
   gives 24 of 24 killed, as on 2026-12-01, and `--selftest` passes. With the plugin, `mutate.py "M1 route_gap=0.0"`
   stops at the baseline with exit 1.
4. **The runbook** runs end to end at this change's head on the laptop: every step exits 0, the sweep agrees with
   `2026-12-01-e5410b77.tsv` through `compare_sweep.py` in the right order, and 24 of 24 mutants are killed. Pointed at
   the planted gap, its compare step stops the script with exit 1.
5. **The bound** is stated per route only where a test or a sweep column checks it, in the docstring, the README and
   the 2026-12-01 record.
6. **Gates:** `ruff check .`, `ruff format --check .`, `mypy --strict`, `scripts/check_ids.py`, and the full suite.
   This laptop lacks `pyarrow`, so `tests/training/test_public_archive.py` (from #150) fails here for that reason
   alone; CI installs it.
7. **Mutation check of this change:** `mutate_runner.py`, with its predictions, is committed before its run, and every
   mutant comes out as predicted.

Laptop figures are provisional until Burak's desktop repeats them.

## Still open, outside this change

- The derivation the lead asked for in 6877022015: KM endpoints by hand at a few points, and P9's identity on a few
  `G59` anchored-lambda rows. A separate change follows.
- @BahaJarad's decision 2, which the register rows wait for.
- NC-021 at the merge commit (Rule 6).

## Related docs

- `docs/implementations/2026-12-01-issue-61-pr143-exact-reference.md` (the previous round).
- `docs/evidence/hardware-reading-vs-level/amendment-42-2026-12-06/mutate_a42.py` (the rule's source).
- PR #143 reviews 6157023450 and 5999774772; comments 7307258971 and 6877022015.

## Results, 2026-12-11 (laptop, provisional)

Commits, in order: `bdded16e` (`main` `e418900c` merged in, no conflict), `ecab699c` (this plan and the reproduction),
`ccdf0081` (the tests, failing first), `4859a7ac` (runner and runbook), `d7027345` (the bound per route), `92c08302`
(the runner's mutation script with predictions), `18752bb3` (its control's text made unique, before any run),
`17e2fe4e` (its run 1). Evidence in `docs/evidence/adr-011-type-reduction/`.

| # | Criterion | Result |
| --- | --- | --- |
| 1 | Reproduction first | **Holds.** `reproduce-2026-12-11.txt`, at `08a375a5`: M1 `KILLED (679 errors)` with exit 0; the planted gap of 100 passes in the runbook's order and fails in the usage's. |
| 2 | Tests before code | **Holds.** `tests-before-code.2026-12-11.txt`: 10 of 13 fail, the 8 rule cases on `classify()`'s one argument (`TypeError`), the plugin case on the old exit, the runbook's on its absence; the positive control and the two older tests pass. |
| 3 | After the code | **Holds.** 692 passed in the two files. `mutate.py all`: 24 of 24 killed under the new rule, every kill a line of "N failed, M passed" with no error; `--selftest` passes (X00 a harness error, exit 2). With the plugin, M1 stops at the baseline: "679 ERROR lines", "no mutant was run", exit 1, no file changed (`after-fix-2026-12-11.txt`). |
| 4 | The runbook | **Holds.** `runbook-2026-12-11.run.txt`: every step exits 0 at `17e2fe4e`; the sweep (390.6 s) against `2026-12-01-e5410b77.tsv`, new first, has a largest relative difference of 0 and no difference in the uncompared columns; 24 of 24 killed; self-test passes. Its step function pointed at the planted gap prints `STOPPED: step compare exited 1` and exits 1 (`after-fix-2026-12-11.txt`). |
| 5 | The bound | **Holds.** The module docstring states it per route, with what checks it and the counterexample's miss (about 1.0 against about 3e-14); the README's sentence and the 2026-12-01 record carry dated markers, which also correct that record's compare order. |
| 6 | Gates | **Holds, with the known exception.** At `17e2fe4e`: `ruff check .` clean, `ruff format --check .` 194 files, `mypy --strict` 58 source files, `check_ids.py` clean; `pytest tests` 2,524 passed, 2 skipped, 8 failed, the 8 all `No module named 'pyarrow'` in `tests/training/test_public_archive.py` (`gates-2026-12-11.txt`). 2,534 collected: `main`'s 1,842 plus this PR's 692. |
| 7 | Mutation check of this change | **Holds.** `mutate_runner.run1.out.txt`: the control a collection error (exit 2) and the 8 mutants as predicted, 7 killed and R06 (`-rfE` dropped) an equivalent survivor; 0 against the prediction. |

**One point beyond the plan.** The runner's mutation script refused to start on its first try: the control's text,
`import pytest`, also occurs in the plugin source the tests write. Its guard (each text exactly once) caught it before
any file was touched; `18752bb3` lengthened the text and recorded why, before run 1.

**Not done here.** The derivation of 6877022015 (a separate change). Baha's decision 2. NC-021 at the merge commit
(this PR adds 692 tests to `main`'s 1,842). Burak's desktop run of the runbook.
