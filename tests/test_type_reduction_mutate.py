"""The mutation runner of #61 Part A counts only real test failures as kills.

@BurakOztekin's review of PR #143 at ae8d2bf9 (2026-11-20): with an invalid ``PYTEST_ADDOPTS``
pytest never ran, yet ``mutate.py`` reported ``KILLED ((no output)) by ?`` and exited 0. Plan:
``docs/implementations/2026-12-01-issue-61-pr143-exact-reference.md``, criterion 6.
"""

import hashlib
import importlib.util
import os
import subprocess
import sys
from pathlib import Path
from types import ModuleType

import pytest

ROOT = Path(__file__).resolve().parents[1]
RUNNER = ROOT / "docs" / "evidence" / "adr-011-type-reduction" / "mutate.py"
TARGET = ROOT / "scripts" / "type_reduction_discrepancy.py"


def _runner() -> ModuleType:
    spec = importlib.util.spec_from_file_location("mutate_pr143", RUNNER)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize(
    ("code", "outcome"),
    [
        (1, "KILLED"),
        (0, "SURVIVED"),
        (2, "HARNESS ERROR"),
        (4, "HARNESS ERROR"),
        (5, "HARNESS ERROR"),
    ],
)
def test_only_a_test_failure_is_a_kill(code: int, outcome: str) -> None:
    """pytest exit 1 means tests ran and some failed; 2 interrupted, 4 usage error, 5 no tests."""
    assert _runner().classify(code) == outcome


def test_the_script_fails_unless_every_mutant_is_killed() -> None:
    exit_code = _runner().exit_code
    assert exit_code(["KILLED", "KILLED"]) == 0
    for bad in ("SURVIVED", "HARNESS ERROR (pytest exit 4)", "NOT APPLIED (pattern found 0 times)"):
        assert exit_code(["KILLED", bad]) == 1, bad


def test_it_refuses_to_start_while_pytest_addopts_is_set(tmp_path: Path) -> None:
    """Run from an empty folder: a runner that did not refuse finds nothing there to mutate."""
    before = hashlib.sha256(TARGET.read_bytes()).hexdigest()
    env = {**os.environ, "PYTEST_ADDOPTS": "--no-such-option"}
    done = subprocess.run(
        [sys.executable, str(RUNNER), "all"],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    assert done.returncode == 2
    assert "PYTEST_ADDOPTS" in done.stderr
    assert list(tmp_path.iterdir()) == []
    assert hashlib.sha256(TARGET.read_bytes()).hexdigest() == before
