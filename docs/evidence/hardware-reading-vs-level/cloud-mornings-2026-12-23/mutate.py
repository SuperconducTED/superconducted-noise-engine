"""Plant one fault at a time in the cloud morning and see whether a test fails.

    python mutate.py <throwaway checkout> <first> <last>

Each fault has the one or two tests that should notice it, so a run is short. Before each fault
those tests run unchanged and must pass. Written before its first run; the prediction is that every fault
is killed.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve()
WRAPPER, CHECK = "scripts/hardware_cloud.py", "scripts/hardware_cloud_check.py"
M = "tests/test_hardware_cloud.py"
C = "tests/test_hardware_cloud_check.py"
FAULTS = [
    (
        "another run's claim is ignored",
        WRAPPER,
        "        if claims:\n",
        "        if False:\n",
        M,
        "loses",
    ),
    (
        "our own landed claim is not recognised",
        WRAPPER,
        'last["run"] == cloud.run_id',
        "False",
        M,
        "landed",
    ),
    (
        "day 15 is claimed once and for all",
        WRAPPER,
        "if not repeatable or now()",
        "if True or now()",
        M,
        "day_15",
    ),
    (
        "day 15 can be claimed again at once",
        WRAPPER,
        "timedelta(hours=2)",
        "timedelta(0)",
        M,
        "day_15",
    ),
    (
        "every day can be claimed again",
        WRAPPER,
        "    repeatable = day ==",
        "    repeatable = day <=",
        M,
        "ordinary_day",
    ),
    (
        "the claim comes before the check",
        WRAPPER,
        "    if not check():",
        "    take_claim(cloud, day, now)\n    if not check():",
        M,
        "failed_check",
    ),
    (
        "a failed check is ignored",
        WRAPPER,
        "    if not check():",
        "    if not check() and False:",
        M,
        "failed_check",
    ),
    ("no wait for the window", WRAPPER, "    if wait > 0:", "    if False:", M, "waits_for"),
    (
        "an unreachable branch is a claim",
        WRAPPER,
        "    if claimed is None:",
        "    if False:",
        M,
        "reached",
    ),
    (
        "no early pushes",
        WRAPPER,
        'MARKERS = ("submission.json", "job_id.txt")',
        "MARKERS: tuple[str, ...] = ()",
        M,
        "dies",
    ),
    (
        "the early push takes the whole folder",
        WRAPPER,
        "message, [day.isoformat()])",
        'message, ["."])',
        M,
        "arrive_in_one or unsealed",
    ),
    (
        "a leaked sealed folder is committed",
        WRAPPER,
        '(jobs / "sealed").exists()',
        "False",
        M,
        "unsealed",
    ),
    (
        "the bundle is not encrypted",
        WRAPPER,
        "return Fernet(key).encrypt(buffer.getvalue())",
        "return buffer.getvalue()",
        M,
        "come_back",
    ),
    (
        "an unreadable bundle is forgotten",
        WRAPPER,
        "            unreadable.append(path.name)",
        "            pass",
        M,
        "unreadable or another_key",
    ),
    ("a day's second bundle is read first", WRAPPER, ", key=bundle_order", "", M, "second_bundle"),
    (
        "the second bundle replaces the first",
        WRAPPER,
        "        while path.exists():",
        "        while False:",
        M,
        "day_15",
    ),
    (
        "the routine sees the secrets",
        WRAPPER,
        "env = {k: v for k, v in os.environ.items() if k not in SECRETS}\n    env[",
        "env = dict(os.environ)\n    env[",
        M,
        "waits_for",
    ),
    (
        "a failed routine ends green",
        WRAPPER,
        "return good and process.returncode == 0",
        "return good",
        M,
        "failed_routine",
    ),
    (
        "the key file stays behind",
        WRAPPER,
        "            env_file.unlink()",
        "            pass",
        M,
        "key_file",
    ),
    (
        "a morning asks for the optional checks",
        WRAPPER,
        "if not args.check_only:\n            command",
        "if args.check_only:\n            command",
        M,
        "asked",
    ),
    (
        "the first day is read from the whole text",
        CHECK,
        'text.split("\\n## 1.", 1)[0]',
        "text",
        C,
        "good_freeze or header",
    ),
    (
        "another first day passes",
        CHECK,
        "if declared != self._args.first_day:",
        "if False:",
        C,
        "declared_one",
    ),
    (
        "the freeze guard is skipped",
        CHECK,
        "        check_frozen(Path",
        "        (Path",
        C,
        "declared_one",
    ),
    ("the key is printed", CHECK, 'line.replace(token, "[token]")', "line", C, "refused_key"),
    ("too little QPU time passes", CHECK, "if left < NEEDED_S:", "if left < 0:", C, "shortfall"),
    (
        "a missing past reading passes",
        CHECK,
        "        if document is None:",
        "        if document is None:\n            return 'none'\n        if False:",
        C,
        "shortfall",
    ),
]


def tests(path: str, words: str) -> bool:
    env = {**os.environ, "PYTHONPATH": "src", "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1"}
    command = [sys.executable, "-B", "-m", "pytest", path, "-q", "-x", "-p", "no:cacheprovider"]
    done = subprocess.run(
        [*command, "-k", words], cwd=ROOT, env=env, capture_output=True, text=True
    )
    if done.returncode not in (0, 1) or "1455" in done.stdout or "3221225" in done.stdout:
        raise SystemExit(f"not a verdict on {words!r}:\n{done.stdout[-1500:]}")
    return done.returncode == 0


for number, (name, file, old, new, path, words) in enumerate(FAULTS, start=1):
    if not int(sys.argv[2]) <= number <= int(sys.argv[3]):
        continue
    target = ROOT / file
    clean = target.read_bytes()
    text = clean.decode("utf-8")
    if text.count(old) != 1:
        raise SystemExit(f"{number} {name}: {text.count(old)} places, not 1")
    if not tests(path, words):
        raise SystemExit(f"{number} {name}: the control failed")
    try:
        target.write_bytes(text.replace(old, new).encode("utf-8"))
        survived = tests(path, words)
    finally:
        target.write_bytes(clean)
    print(f"{number:2d} {'SURVIVED' if survived else 'killed'}  {name}", flush=True)
