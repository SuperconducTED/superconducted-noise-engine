"""The check before a cloud morning's claim: a real git freeze, a fake IBM service."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
import scripts.hardware_cloud_check as check
import scripts.hardware_submit as hs

from tests.test_hardware_submit import FAKE_TOKEN, _git, _plain_props

HEADER = "**Status**: **Frozen** by this commit\n**First day**: `{day}`\n"
LATER = "\n## 1. Text\n\nAmendment 22 quotes **Status**: **Frozen**. **First day**: `2020-01-01`\n"


@pytest.fixture(scope="module")
def properties() -> dict[str, Any]:
    return _plain_props()


class Service:
    """Only what a check may call: a submit, or anything else, raises ``AttributeError``."""

    def __init__(self, body: dict[str, Any], *, left: int = 600, past: bool = True) -> None:
        shown = SimpleNamespace(last_update_date=body["last_update_date"], to_dict=lambda: body)

        def read(refresh: bool = False, datetime: Any = None) -> Any:
            return shown if past or datetime is None else None

        self._left = left
        self._backend = SimpleNamespace(
            status=lambda: SimpleNamespace(status_msg="active", pending_jobs=3),
            configuration=lambda: SimpleNamespace(rep_delay_range=[0.0, 0.0005]),
            properties=read,
        )

    def backend(self, name: str) -> Any:
        assert name == hs.BACKEND
        return self._backend

    def usage(self) -> dict[str, Any]:
        return {"usage_remaining_seconds": self._left}


class Freeze:
    def __init__(self, root: Path, header: str) -> None:
        self.repo = root / "frozen"
        self.repo.mkdir()
        controls = {"backend": hs.BACKEND, "controls": [{"qubit": 12}], "requested_controls": 1}
        (self.repo / "controls.json").write_bytes(json.dumps(controls).encode())
        digest = hashlib.sha256((self.repo / "controls.json").read_bytes()).hexdigest()
        text = f"{header}**Controls SHA-256**: `{digest}`\n{LATER}"
        (self.repo / "prereg.md").write_text(text, encoding="utf-8")
        subprocess.run(["git", "init", "-q", str(self.repo)], check=True)
        _git(self.repo, "add", "-A")
        ident = ("-c", "user.name=t", "-c", "user.email=t@localhost", "-c", "commit.gpgsign=false")
        _git(self.repo, *ident, "commit", "-qm", "freeze")
        self.sha = _git(self.repo, "rev-parse", "HEAD")
        self.env = root / "ibm.env"
        self.env.write_text(f"IBM_QUANTUM_TOKEN={FAKE_TOKEN}\n", encoding="utf-8")

    def arguments(self, *extra: str, **changed: str) -> list[str]:
        given = {"--first-day": "2026-12-29", "--frozen-at": self.sha, "--prereg": "prereg.md"}
        given |= {f"--{name.replace('_', '-')}": value for name, value in changed.items()}
        words = [word for pair in given.items() for word in pair]
        return [*words, "--controls", "controls.json", "--env-file", str(self.env), *extra]


@pytest.fixture
def frozen(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Freeze:
    made = Freeze(tmp_path, HEADER.format(day="2026-12-29"))
    monkeypatch.chdir(made.repo)
    monkeypatch.setattr(hs, "serialize_configuration", lambda configuration: {})
    remote = tmp_path / "remote.git"
    subprocess.run(["git", "init", "-q", "--bare", str(remote)], check=True)
    _git(made.repo, "remote", "add", "origin", str(remote))
    _git(made.repo, "push", "-q", "origin", "HEAD:refs/heads/calibration-data")
    return made


def _refuses(**_: object) -> Any:
    raise RuntimeError(f"401 for {FAKE_TOKEN}")


def test_a_good_freeze_and_account_pass_in_both_uses(
    frozen: Freeze, properties: dict[str, Any], capsys: pytest.CaptureFixture[str]
) -> None:
    def factory(**_: object) -> Service:
        return Service(properties)

    assert check.main(frozen.arguments(), factory=factory) == 0
    out = capsys.readouterr().out
    assert out.count("ok    ") == 8 and "0 failed" in out
    assert check.main(frozen.arguments("--needed"), factory=factory) == 0
    assert capsys.readouterr().out.count("ok    ") == 3


@pytest.mark.parametrize(
    ("changed", "line"),
    [
        ({"first_day": "2026-12-30"}, "FAIL  first day"),
        ({"frozen_at": "a" * 40}, "FAIL  freeze"),
        ({"frozen_at": "abcdef12"}, "FAIL  freeze"),
    ],
)
def test_a_morning_that_is_not_the_declared_one_fails(
    frozen: Freeze,
    properties: dict[str, Any],
    capsys: pytest.CaptureFixture[str],
    changed: dict[str, str],
    line: str,
) -> None:
    argv = frozen.arguments("--needed", **changed)
    assert check.main(argv, factory=lambda **_: Service(properties)) == 1
    assert line in capsys.readouterr().out


@pytest.mark.parametrize(
    "header",
    [
        "**Status**: **DRAFT**, becomes **Status**: **Frozen**\n**First day**: `2026-12-29`\n",
        "**Status**: **Frozen** by this commit\n",
    ],
)
def test_only_the_header_counts(tmp_path: Path, header: str) -> None:
    text = header + LATER
    with pytest.raises(check.CheckError):
        check.declared_first_day(text)


@pytest.mark.parametrize(
    ("made", "failing"),
    [
        (lambda body: Service(body, left=300), {"QPU time"}),
        (lambda body: Service(body, left=300, past=False), {"QPU time", "past-time read"}),
    ],
)
def test_every_shortfall_is_reported_before_the_run_but_does_not_stop_a_morning(
    frozen: Freeze,
    properties: dict[str, Any],
    capsys: pytest.CaptureFixture[str],
    made: Callable[[dict[str, Any]], Service],
    failing: set[str],
) -> None:
    assert check.main(frozen.arguments(), factory=lambda **_: made(properties)) == 1
    lines = capsys.readouterr().out.splitlines()
    assert {x[6:].split(":")[0] for x in lines if x.startswith("FAIL")} == failing
    assert check.main(frozen.arguments("--needed"), factory=lambda **_: made(properties)) == 0


def test_a_refused_key_fails_and_is_not_printed(
    frozen: Freeze, capsys: pytest.CaptureFixture[str]
) -> None:
    assert check.main(frozen.arguments("--needed"), factory=_refuses) == 1
    out = capsys.readouterr().out
    assert "[token]" in out and FAKE_TOKEN not in out


def test_before_the_freeze_the_account_can_be_checked_alone(
    frozen: Freeze, properties: dict[str, Any], capsys: pytest.CaptureFixture[str]
) -> None:
    argv = ["--controls", "controls.json", "--env-file", str(frozen.env)]
    assert check.main(argv, factory=lambda **_: Service(properties)) == 0
    assert "there is no freeze yet" in capsys.readouterr().out


def test_as_a_program_it_uses_the_checkout_it_is_started_in(tmp_path: Path) -> None:
    """The wrapper's own ``scripts`` folder must not win over the frozen one."""
    (tmp_path / "scripts").mkdir()
    for name in ("hardware_submit", "hardware_test_predictors"):
        (tmp_path / "scripts" / f"{name}.py").write_text(
            "raise SystemExit('the frozen checkout was read')", encoding="utf-8"
        )
    env = {**os.environ, "PYTHONPATH": os.pathsep.join((".", "src"))}
    done = subprocess.run(
        [sys.executable, str(Path(check.__file__).resolve())],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
    )
    assert "the frozen checkout was read" in done.stderr


def test_an_archive_that_cannot_be_fetched_or_is_old_is_reported(
    frozen: Freeze,
    properties: dict[str, Any],
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(check, "OLDEST_ARCHIVE", -check.OLDEST_ARCHIVE)
    assert check.main(frozen.arguments(), factory=lambda **_: Service(properties)) == 1
    assert "FAIL  archive: CheckError: the newest archive commit" in capsys.readouterr().out
    _git(frozen.repo, "remote", "set-url", "origin", str(frozen.repo / "nowhere"))
    assert check.main(frozen.arguments(), factory=lambda **_: Service(properties)) == 1
    assert "FAIL  archive" in capsys.readouterr().out


def test_an_unknown_usage_answer_shows_its_fields_and_not_their_values(
    frozen: Freeze, properties: dict[str, Any], capsys: pytest.CaptureFixture[str]
) -> None:
    service = Service(properties)
    service.usage = lambda: {"plan": "private-value"}  # type: ignore[method-assign]
    assert check.main(frozen.arguments(), factory=lambda **_: service) == 1
    out = capsys.readouterr().out
    assert "FAIL  QPU time" in out and "plan" in out and "private-value" not in out
