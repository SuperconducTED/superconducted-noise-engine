# Issue #57 follow-up verification · Burak desktop · 2026-11-09

**Measured source tree**: `main` at `d929424a` plus the documentation-only PR #147 changes
**Scope**: Follow-up verification of issue #57 contract surfaces after PR #69 merge and ADR-027 acceptance.

## Machine and toolchain

| Field | Value |
| --- | --- |
| Host OS | Linux 6.18.54.1-microsoft-standard-WSL2 |
| Python | 3.12.3 |
| pytest | 9.0.3 |
| Qiskit | 2.4.1 |
| Qiskit Aer | 0.17.2 |

## Commands and outcomes

| Command | Outcome |
| --- | --- |
| `.venv/bin/python -m pytest -q tests/training/test_targets.py tests/training/test_aer_pin.py tests/training/test_parameters.py tests/training/test_types.py tests/test_interfaces.py` | `93 passed in 0.91s` |
| `.venv/bin/ruff check src/superconducted/training src/superconducted/interfaces.py src/superconducted/types.py tests/training tests/test_interfaces.py` | All checks passed |
| `.venv/bin/ruff format --check src/superconducted/training src/superconducted/interfaces.py src/superconducted/types.py tests/training tests/test_interfaces.py` | 13 files already formatted |
| `.venv/bin/mypy --strict src/superconducted/training src/superconducted/interfaces.py src/superconducted/types.py` | Success, no issues in 7 source files |

## Full-suite status

A full run (`.venv/bin/python -m pytest -q`) collected and passed all `1,138` tests in `176.66s`.

## Conclusion

Issue #57's contract-related repository surfaces passed targeted verification. ADR-027 is already Accepted on `main`, and the 2026-10-21 advisor record includes the D1/D3/D4 ratification and `TSKTrainer`/value-type owner read. This verification does not claim that every Issue #57 checkbox was met without deviation; the [closure audit](https://github.com/SuperconducTED/superconducted-noise-engine/issues/57#issuecomment-6750630369) assesses them and tracks the `types.py` fix in #148.

## Follow-up verification, 2026-11-12

The original run did not record the host name, NumPy, Ruff or mypy versions, or how the environment was installed. The repository's `requirements.txt` and `requirements-dev.txt` specify pinned dependencies; installation from those files for the original run has not been verified.

The targeted checks were re-run at PR #147 head `6fca3ffb` on host `DESKTOP-2CST637`, Linux `6.18.58.1-microsoft-standard-WSL2`, using the existing repository `.venv`. Its observed versions were Python 3.12.3, NumPy 2.4.4, pytest 9.0.3, Qiskit 2.4.1, Qiskit Aer 0.17.2, Ruff 0.15.12 and mypy 1.20.2; the listed package versions match the requirements pins. These observations do not establish the original run's missing provenance.

From the PR worktree root, with `VENV` set to the existing repository `.venv`:

```bash
PYTHONPATH=src "$VENV/bin/python" -m pytest -q -p no:cacheprovider tests/training/test_targets.py tests/training/test_aer_pin.py tests/training/test_parameters.py tests/training/test_types.py tests/test_interfaces.py
"$VENV/bin/ruff" check src/superconducted/training src/superconducted/interfaces.py src/superconducted/types.py tests/training tests/test_interfaces.py
"$VENV/bin/ruff" format --check src/superconducted/training src/superconducted/interfaces.py src/superconducted/types.py tests/training tests/test_interfaces.py
"$VENV/bin/mypy" --strict src/superconducted/training src/superconducted/interfaces.py src/superconducted/types.py
```

Results: 93 passed in 2.03s; Ruff check passed; 13 files already formatted; mypy found no issues in 7 source files. The full suite was not re-run for this follow-up.

## As of 2026-12-01

Appended; nothing above is edited, and this verification's results stand as run on their date. The
conclusion above says the closure audit tracks the `types.py` fix in #148. That fix is on `main`:
PR #162, merged as `1869d858` on 2026-11-23, makes `TrainingDiagnostics` and `TrainingResult` keep private read-only copies of their arrays, as `TrainingSet` does. It was verified on this desktop at PR #162's head before the merge, as recorded in [the review](https://github.com/SuperconducTED/superconducted-noise-engine/pull/162#pullrequestreview-5999827994). Its implementation record is `docs/implementations/2026-11-20-issue-148-freeze-training-results.md`, with a laptop run, and CI ran on the merge commit.

## Issue #148 verification, 2026-12-02

The checks below ran on this desktop at PR #166 head `97246b18941c5237a0fb7c6bfcd9a8b777289b4d`,
before this documentation update, not at the #162 merge commit. The `types.py`, `test_types.py`
and `test_anfis.py` files are identical to those at merge commit `1869d858`. The import resolved
inside the PR worktree. The host was `DESKTOP-2CST637`, Linux
`6.18.58.1-microsoft-standard-WSL2` x86-64, Python 3.12.3, NumPy 2.4.4, pytest 9.0.3,
Ruff 0.15.12 and mypy 1.20.2. The existing repository `.venv` was used with `VENV` set to its
absolute path and the working directory set to the PR worktree.

```bash
PYTHONPATH=src "$VENV/bin/python" -m pytest tests/training/test_types.py tests/test_anfis.py -q -o addopts='' -p no:cacheprovider
"$VENV/bin/ruff" check --no-cache src/superconducted/training src/superconducted/interfaces.py src/superconducted/types.py tests/training tests/test_interfaces.py tests/test_anfis.py
"$VENV/bin/ruff" format --check --no-cache src/superconducted/training src/superconducted/interfaces.py src/superconducted/types.py tests/training tests/test_interfaces.py tests/test_anfis.py
"$VENV/bin/mypy" --strict --no-incremental src/superconducted/training src/superconducted/interfaces.py src/superconducted/types.py
"$VENV/bin/python" scripts/check_ids.py
```

Results: 97 passed in 8.43s; Ruff check passed; 14 files already formatted; mypy found no issues
in 7 source files; no duplicate or colliding ADR / NC identifiers. The full suite was not run.

A separate probe used a finite `np.longdouble` value greater than `float64`'s maximum. On this
machine `longdouble` has 63 mantissa bits versus 52 for `float64`. Each of `standardization`,
`train_rmse` and `validation_rmse` rejected the converted value with its expected finiteness
`ValueError`; the probe suppressed NumPy's conversion overflow warning. To reproduce:

```bash
PYTHONPATH=src "$VENV/bin/python" - <<'PY'
import warnings
import numpy as np
from superconducted.fuzzy.membership import GaussianMF
from superconducted.fuzzy.tsk import TSKRuleBase
from superconducted.training import ParameterCount, TrainingDiagnostics, TrainingResult

assert np.finfo(np.longdouble).max > np.finfo(np.float64).max
large = np.array([np.finfo(np.longdouble).max])
assert np.isfinite(large).all()
diag = TrainingDiagnostics(0.0, 0, 0, 1.0, 0, 1, False, ())
rule_base = TSKRuleBase.from_grid([[GaussianMF(0.0, 1.0)]], output_dim=1)
for field in ("standardization", "train_rmse", "validation_rmse"):
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            if field == "standardization":
                TrainingDiagnostics(0.0, 0, 0, 1.0, 0, 1, False, (large,))
            else:
                TrainingResult(rule_base, large if field == "train_rmse" else np.zeros(1),
                               large if field == "validation_rmse" else None, (), diag,
                               ParameterCount(2, 2, 4))
    except ValueError as exc:
        assert field in str(exc) and "finite" in str(exc), (field, exc)
        print(field, ":", exc)
    else:
        raise AssertionError(f"{field} accepted an overflowing longdouble")
PY
```
