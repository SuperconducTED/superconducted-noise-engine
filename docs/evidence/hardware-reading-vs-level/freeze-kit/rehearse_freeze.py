"""Rehearse the freeze and the preflight on a throwaway merge. Never push what this makes.

    python <this file> --work <empty folder>

Run from the root of a throwaway worktree whose HEAD merges #165, #169, #173 and this kit onto
``main``, with ``PYTHONPATH=".;src"``. ``freeze.py`` must have run there and its result must be
committed. IBM is a fake service built from an archived file; every case names what it expects.
"""

from __future__ import annotations

import argparse
import contextlib
import importlib.util
import io
import json
import shutil
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any

from scripts import hardware_submit as hs

KIT = Path(__file__).resolve().parent
PREREG = Path("docs/roadmap/2026-10-24-issue-125-preregistration.md")
TOKEN = "not-a-real-token-0123456789"


def load(name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, KIT / f"{name}.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def git(*args: str, cwd: Path | None = None) -> str:
    identity = [
        "-c",
        "user.name=mock",
        "-c",
        "user.email=mock@localhost",
        "-c",
        "commit.gpgsign=false",
    ]
    done = subprocess.run(["git", *identity, *args], cwd=cwd, check=True, capture_output=True)
    return done.stdout.decode("utf-8").strip()


class Service:
    """What the preflight may call. Anything else, a submit above all, raises AttributeError."""

    def __init__(
        self, document: dict[str, Any], *, remaining: int = 600, past: bool = True
    ) -> None:
        self.calls: list[str] = []
        body = document["properties"]
        properties = SimpleNamespace(
            last_update_date=body["last_update_date"], to_dict=lambda: body
        )

        def read(refresh: bool = False, datetime: Any = None) -> Any:
            self.calls.append("past" if datetime is not None else "live")
            return properties if past or datetime is None else None

        self._backend = SimpleNamespace(
            status=lambda: SimpleNamespace(operational=True, status_msg="active", pending_jobs=3),
            configuration=lambda: SimpleNamespace(rep_delay_range=[0.0, 0.0005]),
            properties=read,
        )
        self._remaining = remaining

    def backend(self, name: str) -> Any:
        assert name == "ibm_fez"
        return self._backend

    def usage(self) -> dict[str, Any]:
        return {"usage_remaining_seconds": self._remaining}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, required=True)
    work: Path = parser.parse_args().work
    preflight = load("preflight")
    hs.serialize_configuration = lambda configuration: {}  # the fake has no full one
    head = git("rev-parse", "HEAD")
    controls = next(
        Path("docs/evidence/hardware-reading-vs-level").glob("freeze-20*/controls.json")
    )
    frozen = json.loads(controls.read_text(encoding="utf-8"))
    digest = hs.load_controls(controls, backend="ibm_fez")[1]
    text = PREREG.read_text(encoding="utf-8")
    first = str(preflight.header_values(text))
    newest = git("ls-tree", "-r", "--name-only", frozen["ref_sha"], "snapshots").splitlines()
    path = max(p for p in newest if "/ibm_fez/" in p)
    document = json.loads(git("show", f"{frozen['ref_sha']}:{path}"))

    bare, jobs = work / "data.git", work / "jobs"
    git("init", "-q", "--bare", str(bare))
    git("init", "-q", "-b", "data/hardware-125", str(jobs))
    for key, value in (("user.name", "mock"), ("user.email", "mock@localhost")):
        git("config", key, value, cwd=jobs)
    git("commit", "-q", "--allow-empty", "-m", "empty", cwd=jobs)
    git("remote", "add", "origin", bare.as_uri(), cwd=jobs)
    git("push", "-q", "-u", "origin", "data/hardware-125", cwd=jobs)
    env_file = work / "env"
    env_file.write_text(f"IBM_QUANTUM_TOKEN={TOKEN}\n", encoding="utf-8")
    shim = work / "t1.cmd"
    shim.write_text("@echo 0.14.2\n", encoding="utf-8")

    base = {
        "--first-day": first,
        "--jobs-dir": str(jobs),
        "--controls": controls.as_posix(),
        "--frozen-at": head,
        "--prereg": PREREG.as_posix(),
        "--t1-python": str(shim),
        "--sealed-dir": str(work / "sealed"),
        "--env-file": str(env_file),
    }

    def run(factory: Callable[..., Any], **changed: str) -> tuple[int, str]:
        values = {**base, **{f"--{k.replace('_', '-')}": v for k, v in changed.items()}}
        argv = [x for pair in values.items() for x in pair] + ["--commit-data", "--push-data"]
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = preflight.main(argv, factory=factory)
        return code, out.getvalue()

    results: list[tuple[str, bool]] = []

    def expect(name: str, code: int, found: tuple[int, str], fragment: str) -> None:
        good = found[0] == code and fragment in found[1] and TOKEN not in found[1]
        results.append((name, good))
        if not good:
            print(f"--- {name}\n{found[1]}")

    service = Service(document)
    passed = run(lambda **_: service)
    print(passed[1])
    expect("a frozen commit and a working account pass", 0, passed, "0 failed")
    results.append(("only reads were made", service.calls == ["live", "past"]))

    def refused(**kwargs: Any) -> Any:
        raise RuntimeError(f"401 for {kwargs['token']}")

    expect("an account that refuses fails, token hidden", 1, run(refused), "[token]")
    low = Service(document, remaining=300)
    expect("too little QPU time fails", 1, run(lambda **_: low), "300 s of QPU time left")
    silent = Service(document, past=False)
    expect("no past-time read fails", 1, run(lambda **_: silent), "returned nothing")
    both = run(lambda **_: Service(document, remaining=300, past=False))
    expect("no past-time read does not hide too little QPU time", 1, both, "FAIL  past-time read")
    results.append(("and both are reported", "FAIL  QPU time" in both[1] and "2 failed" in both[1]))
    ok = lambda **_: Service(document)  # noqa: E731
    expect("a short commit fails", 1, run(ok, frozen_at=head[:8]), "40-character")
    expect("another first day fails", 1, run(ok, first_day="2027-02-01"), "the pre-registration")
    dry = "docs/evidence/hardware-reading-vs-level/dry-run-2026-11-05/controls.json"
    expect("other controls fail", 1, run(ok, controls=dry), "is not the frozen")
    stray = Path("stray.txt")
    stray.write_text("x", encoding="utf-8")
    expect("an untracked file fails", 1, run(ok), "not clean")
    stray.unlink()
    (jobs / "left.txt").write_text("x", encoding="utf-8")
    expect("a jobs folder in use fails", 1, run(ok), "is not clean")
    (jobs / "left.txt").unlink()

    # The hash beside a header that still says DRAFT: the code's guard accepts it, the header check
    # does not. The unfrozen draft has no hash, and the guard refuses it.
    draft = git("show", "origin/mert/issue-125-prereg-39-41:" + PREREG.as_posix()) + "\n"
    line = f"**Controls SHA-256**: `{digest}`\n\n## 1."
    for name, body, guard_accepts in (
        ("DRAFT header with the hash", draft.replace("## 1.", line, 1), True),
        ("the unfrozen draft", draft, False),
    ):
        clone = work / name.replace(" ", "-")
        (clone / PREREG).parent.mkdir(parents=True)
        (clone / PREREG).write_text(body, encoding="utf-8", newline="\n")
        git("init", "-q", str(clone))
        git("add", "-A", cwd=clone)
        git("commit", "-qm", "x", cwd=clone)
        try:
            hs.check_frozen(clone, git("rev-parse", "HEAD", cwd=clone), PREREG, digest)
            accepted = True
        except hs.RefusedError:
            accepted = False
        verdict = "accepts" if guard_accepts else "refuses"
        results.append((f"{name}: check_frozen {verdict}", accepted is guard_accepts))
        try:
            preflight.header_values(body)
            header_ok = True
        except preflight.CheckError:
            header_ok = False
        results.append((f"{name}: the header check refuses", not header_ok))

    shutil.rmtree(work / "sealed", ignore_errors=True)
    for name, good in results:
        print(f"{'held  ' if good else 'BROKEN'} {name}")
    broken = sum(not good for _, good in results)
    print(f"{len(results)} cases, {broken} broken")
    return int(broken > 0)


if __name__ == "__main__":
    raise SystemExit(main())
