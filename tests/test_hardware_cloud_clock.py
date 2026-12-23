"""The clock and the workflow of the #125 cloud mornings agree with the wrapper.

The Worker's own tests are JavaScript (``cloudflare/h125-clock/test``); they run here where Node is
installed, so CI runs them without a second toolchain.
"""

from __future__ import annotations

import re
import shutil
import subprocess
import tomllib
from pathlib import Path

import pytest
from scripts import hardware_cloud as hc

ROOT = Path(__file__).resolve().parents[1]
CLOCK = ROOT / "cloudflare/h125-clock"
WORKFLOW = ROOT / ".github/workflows/hardware-125.yml"


def _job(name: str) -> str:
    """One job's text: PyYAML is not a dependency, and the file's layout is ours."""
    body = WORKFLOW.read_text(encoding="utf-8").split("\njobs:\n")[1]
    found = re.search(rf"^  {name}:\n(.*?)(?=^  \w+:\n|\Z)", body, re.S | re.M)
    assert found is not None
    return found.group(1)


def test_the_clock_and_the_workflow_name_the_same_things() -> None:
    config = tomllib.loads((CLOCK / "wrangler.toml").read_text(encoding="utf-8"))["vars"]
    assert config["DATA_BRANCH"] == hc.DATA_BRANCH
    assert (ROOT / ".github/workflows" / config["WORKFLOW"]) == WORKFLOW
    assert f"ref: {hc.DATA_BRANCH}\n" in _job("morning")


def test_the_requests_leave_time_to_install_and_none_comes_too_early() -> None:
    crons = tomllib.loads((CLOCK / "wrangler.toml").read_text(encoding="utf-8"))["triggers"]
    times = [
        int(hour) * 60 + int(minute)
        for cron in crons["crons"]
        for minute in cron.split()[0].split(",")
        for hour in cron.split()[1].split(",")
    ]
    opens = hc.WINDOW_OPENS.hour * 60 + hc.WINDOW_OPENS.minute
    assert len(crons["crons"]) <= 5, "the free plan's limit"
    assert opens - hc.LONGEST_WAIT.total_seconds() / 60 < min(times) <= opens - 30
    assert sum(opens - 30 <= t <= opens + 30 for t in times) == 5
    repeat = opens + hc.CLAIM_AGAIN_AFTER.total_seconds() / 60
    assert max(times) >= repeat, "day 15 can be claimed again by the last request"


def test_the_workflow_has_no_schedule_and_cancels_nothing() -> None:
    text = WORKFLOW.read_text(encoding="utf-8")
    assert not re.search(r"^\s*(schedule|concurrency):", text, re.M)
    assert "\npermissions: {}\n" in text


def test_only_a_requested_morning_sees_a_secret_or_can_write() -> None:
    assert "github.event_name == 'workflow_dispatch'" in _job("morning")
    assert "inputs.mode == 'check' || (vars.H125_FREEZE != ''" in _job("morning")
    assert "contents: write" in _job("morning")
    rehearsal = _job("rehearsal")
    assert "secrets." not in rehearsal and "write" not in rehearsal


def test_the_job_limit_is_the_wait_before_a_second_claim() -> None:
    minutes = re.search(r"timeout-minutes: (\d+)", _job("morning"))
    assert minutes is not None
    assert int(minutes.group(1)) * 60 == hc.CLAIM_AGAIN_AFTER.total_seconds()


@pytest.mark.parametrize("name", ["venv", "venv-t1"])
def test_the_locked_packages_agree_with_the_projects_pins(name: str) -> None:
    lines = (ROOT / f"scripts/hardware_cloud_lock/{name}.txt").read_text(encoding="utf-8").split()
    locked = dict(line.lower().split("==") for line in lines)
    assert "cryptography" in locked
    pins = re.findall(
        r"^([\w-]+)==([\w.]+)",
        (ROOT / "requirements.txt").read_text(encoding="utf-8")
        + (ROOT / "requirements-dev.txt").read_text(encoding="utf-8"),
        re.M,
    )
    assert pins and {n.lower(): v for n, v in pins}.items() <= locked.items()
    assert ("qiskit-experiments" in locked) == (name == "venv-t1")


@pytest.mark.skipif(shutil.which("node") is None, reason="Node is not installed")
def test_the_clocks_own_tests_pass() -> None:
    node = shutil.which("node")
    assert node is not None
    command = [node, "--test", "test/clock.test.js"]
    done = subprocess.run(command, cwd=CLOCK, capture_output=True, text=True, encoding="utf-8")
    assert done.returncode == 0, done.stdout[-3000:]
