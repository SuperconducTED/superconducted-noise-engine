"""The mutation runner of #61 Part A counts only real test failures as kills.

@BurakOztekin's review of PR #143 at ae8d2bf9 (2026-11-20): with an invalid ``PYTEST_ADDOPTS``
pytest never ran, yet ``mutate.py`` reported ``KILLED ((no output)) by ?`` and exited 0. Plan:
``docs/implementations/2026-12-01-issue-61-pr143-exact-reference.md``, criterion 6.

His review of 08a375a5 (2026-12-02, 6157023450): with a plugin that breaks every test's setup,
M1 read KILLED with 679 errors and the runner exited 0; and the runbook gave ``compare_sweep.py``
its files in the wrong order. Plan: ``docs/implementations/2026-12-11-issue-61-pr143-runner-runbook-bound.md``.
"""

import hashlib
import importlib.util
import os
import shlex
import subprocess
import sys
from pathlib import Path
from types import ModuleType

import pytest

ROOT = Path(__file__).resolve().parents[1]
RUNNER = ROOT / "docs" / "evidence" / "adr-011-type-reduction" / "mutate.py"
TARGET = ROOT / "scripts" / "type_reduction_discrepancy.py"
RUNBOOK = ROOT / "docs" / "evidence" / "adr-011-type-reduction" / "runbook-2026-12-11.sh"

FAILED_LINE = "FAILED tests/test_type_reduction.py::test_one - AssertionError: assert 1 == 2"
ERROR_LINE = "ERROR tests/test_type_reduction.py::test_two - RuntimeError: setup broken"


def _runner() -> ModuleType:
    spec = importlib.util.spec_from_file_location("mutate_pr143", RUNNER)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize(
    ("code", "stdout", "outcome"),
    [
        (1, FAILED_LINE, "KILLED"),
        (1, ERROR_LINE, "HARNESS ERROR"),
        (1, f"{FAILED_LINE}\n{ERROR_LINE}", "HARNESS ERROR"),
        (1, "", "HARNESS ERROR"),
        (0, "", "SURVIVED"),
        (2, ERROR_LINE, "HARNESS ERROR"),
        (4, "", "HARNESS ERROR"),
        (5, "", "HARNESS ERROR"),
    ],
    ids=[
        "a failed test",
        "setup errors alone",
        "errors and a failure",
        "exit 1 with no summary line",
        "all passed",
        "interrupted",
        "usage error",
        "no tests collected",
    ],
)
def test_a_kill_needs_a_failed_test_and_no_error(code: int, stdout: str, outcome: str) -> None:
    """Exit 1 is a kill only with a FAILED line and no ERROR line in the -rfE summary."""
    assert _runner().classify(code, stdout) == outcome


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


# --- the runner itself, in a temporary tree --------------------------------------------------

STUB_TARGET = '''"""A stand-in for scripts/type_reduction_discrepancy.py: M1's text and nothing else."""

GAP = "route_gap=max(abs(km.y_l - exhaustive_l), abs(km.y_r - exhaustive_r)),"
'''

STUB_TEST = """from pathlib import Path


def test_the_stub_keeps_m1s_text() -> None:
    text = Path("scripts/type_reduction_discrepancy.py").read_text(encoding="utf-8")
    assert "route_gap=max(" in text
"""

BREAK_SETUP = """import pytest


@pytest.hookimpl(tryfirst=True)
def pytest_runtest_setup(item: pytest.Item) -> None:
    raise RuntimeError("setup broken on purpose")
"""


def _run_m1(tree: Path, *, break_setup: bool) -> subprocess.CompletedProcess[str]:
    """The real runner, on M1, in a tree whose stub test kills M1 in a second."""
    (tree / "scripts").mkdir()
    (tree / "tests").mkdir()
    (tree / "scripts" / "type_reduction_discrepancy.py").write_text(STUB_TARGET, encoding="utf-8")
    (tree / "tests" / "test_type_reduction.py").write_text(STUB_TEST, encoding="utf-8")
    env = {k: v for k, v in os.environ.items() if k not in ("PYTEST_ADDOPTS", "PYTEST_PLUGINS")}
    if break_setup:
        plugins = tree.parent / f"{tree.name}-plugins"
        plugins.mkdir()
        (plugins / "breaksetup.py").write_text(BREAK_SETUP, encoding="utf-8")
        env["PYTHONPATH"] = str(plugins)
        env["PYTEST_PLUGINS"] = "breaksetup"
    return subprocess.run(
        [sys.executable, str(RUNNER), "M1 route_gap=0.0"],
        cwd=tree,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )


def test_a_run_whose_setup_is_broken_stops_at_the_baseline(tmp_path: Path) -> None:
    """Burak's review of 08a375a5: a plugin breaking every setup made M1 read KILLED, exit 0."""
    tree = tmp_path / "tree"
    tree.mkdir()
    done = _run_m1(tree, break_setup=True)
    assert done.returncode == 1
    assert "KILLED" not in done.stdout
    assert "baseline" in done.stdout
    target = tree / "scripts" / "type_reduction_discrepancy.py"
    assert target.read_text(encoding="utf-8") == STUB_TARGET


def test_without_the_plugin_the_same_mutant_is_killed(tmp_path: Path) -> None:
    """The positive control: the stub test fails on M1, so the runner reports a kill and exits 0."""
    tree = tmp_path / "tree"
    tree.mkdir()
    done = _run_m1(tree, break_setup=False)
    assert done.returncode == 0, done.stdout + done.stderr
    m1 = next(line for line in done.stdout.splitlines() if line.startswith("M1 route_gap=0.0"))
    assert "KILLED" in m1


# --- the runbook -----------------------------------------------------------------------------


def _shell_lines(path: Path) -> list[list[str]]:
    """The script's command lines, comments and blank lines left out, split as a shell would."""
    lines = [line.strip() for line in path.read_text(encoding="utf-8").splitlines()]
    return [shlex.split(line) for line in lines if line and not line.startswith("#")]


def test_the_runbook_stops_on_a_failure_and_gives_compare_the_new_sweep_first() -> None:
    """Burak's review of 08a375a5: the runbook passed the committed file first, and tail hid exits."""
    lines = _shell_lines(RUNBOOK)
    assert ["set", "-euo", "pipefail"] in lines[:2]
    sweep = next(words for words in lines if "scripts.type_reduction_discrepancy" in words)
    written = sweep[sweep.index("--out") + 1]
    compare = next(words for words in lines if any(w.endswith("compare_sweep.py") for w in words))
    first = next(i for i, w in enumerate(compare) if w.endswith("compare_sweep.py")) + 1
    assert compare[first] == written


def test_the_runbook_uses_a_unique_temporary_mutation_tree() -> None:
    """A caller's pre-existing ``mutation-tree`` directory must never be recursively deleted."""
    text = RUNBOOK.read_text(encoding="utf-8")
    assert 'COPY="$(mktemp -d "$OUT/mutation-tree.XXXXXX")"' in text
    assert """trap 'rm -rf -- "$COPY"' EXIT""" in text
    assert 'rm -rf "$COPY"' not in text
