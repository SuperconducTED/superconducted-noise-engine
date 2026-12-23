"""Mutation check of the operator's look-up after a dead submit (#125 amendment 41, 2026-12-11).

    python docs/evidence/hardware-reading-vs-level/dead-submit-lookup-2026-12-11/mutate_lookup.py \
        --root . --python <interpreter> --out <file>

Each mutant replaces one piece of text in `scripts/hardware_lookup.py`, which must occur exactly
once. It then runs `tests/test_hardware_lookup.py` and restores the file from the bytes read before
the edit. The tests use a fake service and no Aer, so this needs no heavy applications closed.

Classification, as `mutate_a42.py` (PR #169):
- `killed`: pytest exits 1 with at least one `FAILED` line and no `ERROR` line in its `-rfE`
  summary;
- `survived`: exit 0;
- `harness error`: anything else.

The control `C00` makes the module fail to import. Its prediction is exit 2: the selection is a
test file, not node ids, and a test file whose import fails is a collection error ("Interrupted: 1
error during collection"), as `tests-before-code.txt` (beside this script) showed on 2026-12-11
when the module did not exist yet. The script exits 1 when any outcome differs from its
prediction, or when a mutant is a harness error.

Changed after run 1, before run 2: the code's fix `df212354` turned the tag check into
`if tag not in (job.tags or []):`, so `L09` matches that text, and `L25` takes the fix back out.

Changed after run 2, before run 3: the lead's answer 2 of 2026-12-11 (`8e3d310b`) moved the
cancel into `settle` and settles every job. `L13` now drops the more-than-one line, `L14` the
last line's 5, and `L16` makes listing cancel; `L26` to `L29` are new.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import re
import subprocess
from pathlib import Path

TARGET = "scripts/hardware_lookup.py"
TESTS = ("tests/test_hardware_lookup.py",)

WAITING_TEST = "    if status not in WAITING:\n"
MISSED_REFUSAL = (
    '    if (day_dir / "missed.json").exists():\n'
    "        raise RefusedError(\n"
    '            f"{day_dir.name} was recorded missed before its submit: no job was sent, none to'
    ' cancel"\n'
    "        )\n"
)

# (name, text to replace, replacement, prediction, why)
MUTANTS: tuple[tuple[str, str, str, str, str], ...] = (
    (
        "C00 control: the module does not import",
        "from __future__ import annotations\n",
        "from __future__ import annotations\nimport no_such_module_lookup\n",
        "harness error (pytest exit 2)",
        "a test file whose import fails is a collection error, exit 2 (tests-before-code.txt)",
    ),
    (
        "L01 the missed clause dropped from dead_submit",
        '        dead = submit_unconfirmed(day_dir) and not (day_dir / "missed.json").exists()\n',
        "        dead = submit_unconfirmed(day_dir)\n",
        "survived",
        "equivalent: dead_submit is read only by refuse_cancel, which refuses a missed day first",
    ),
    (
        "L02 the missed refusal dropped",
        MISSED_REFUSAL,
        "",
        "killed",
        "the missed day is still refused, by the dead-submit clause, but its message does not say "
        "missed: the missed test reads stderr",
    ),
    (
        "L03 the check read through the main job's test",
        "        dead = check_submit_unconfirmed(day_dir)\n",
        "        dead = submit_unconfirmed(day_dir)\n",
        "killed",
        "the check's folder has the main job's id, so its dead submit reads as healthy: the "
        "check-cancel test is refused",
    ),
    (
        "L04 the prefix guard dropped",
        "    if not tag.startswith(prefix):\n",
        "    if False:\n",
        "killed",
        "a foreign tag, a check's tag on the main job and the main tag on a check all connect: "
        "the factory that refuses to connect fails them",
    ),
    (
        "L05 two tags allowed, the first taken",
        "    if not isinstance(tags, list) or len(tags) != 1:\n",
        "    if not isinstance(tags, list) or not tags:\n",
        "killed",
        "the two-tag record connects",
    ),
    (
        "L06 no day of margin",
        "day - timedelta(days=1)",
        "day",
        "killed",
        "the query test expects created_after 2026-12-17T00:00Z",
    ),
    (
        "L07 the library's default limit of 10",
        "created_after=created_after, limit=None)",
        "created_after=created_after)",
        "killed",
        "the query test expects limit=None",
    ),
    (
        "L08 the backend filter dropped",
        "backend_name=BACKEND, created_after",
        "created_after",
        "killed",
        "the query test expects backend_name='ibm_fez'",
    ),
    (
        "L09 a returned job without the tag accepted",
        "        if tag not in (job.tags or []):\n",
        "        if False:\n",
        "killed",
        "the stray job is the one job found, and waiting: it is cancelled, exit 0",
    ),
    (
        "L10 RUNNING counted as waiting",
        WAITING_TEST,
        '    if status not in WAITING | {"RUNNING"}:\n',
        "killed",
        "the RUNNING case of the left test, and the re-read test, whose second read is RUNNING",
    ),
    (
        "L11 waiting narrowed to QUEUED",
        WAITING_TEST,
        '    if status != "QUEUED":\n',
        "killed",
        "the INITIALIZING and VALIDATING cases of the cancel test",
    ),
    (
        "L12 a cancel whatever the status",
        WAITING_TEST,
        "    if False:\n",
        "killed",
        "the four cases of the left test and the re-read test",
    ),
    (
        "L13 the more-than-one line not printed",
        "    if len(jobs) > 1:\n",
        "    if False:\n",
        "killed",
        "the more-than-one tests read the 'jobs carry' line and the #125 line",
    ),
    (
        "L14 more than one exits 0",
        "    return EXIT_MORE_THAN_ONE if len(jobs) > 1 else 0\n",
        "    return 0\n",
        "killed",
        "the more-than-one tests read the exit code",
    ),
    (
        "L15 none found exits 0",
        "        return EXIT_NONE_FOUND\n",
        "        return 0\n",
        "killed",
        "the none-found test reads the exit code",
    ),
    (
        "L16 listing alone goes on to the cancel",
        "    if cancel_waiting:\n        for job in jobs:\n",
        "    if True:\n        for job in jobs:\n",
        "killed",
        "both list-only tests' queued jobs are cancelled",
    ),
    (
        "L17 the cancel refusal skipped",
        "    if cancel_waiting:\n        refuse_cancel(day_dir, lookup)\n",
        "",
        "killed",
        "the three cancel-refused tests connect, and their factory refuses to connect",
    ),
    (
        "L18 the connection made before the folder is read",
        "    lookup = read_lookup(day_dir, t1_check=t1_check)\n",
        "    connect(env_file, service_factory)\n"
        "    lookup = read_lookup(day_dir, t1_check=t1_check)\n",
        "killed",
        "every refused-before-connecting test; the tests that read the first service's queries "
        "find none",
    ),
    (
        "L19 the usage entry not printed",
        '    usage = job.metrics().get("usage")\n',
        "    usage = None\n",
        "killed",
        "the printed-line test looks for both usage fields",
    ),
    (
        "L20 the creation time printed in its own zone",
        "created.astimezone(UTC).isoformat()",
        "created.isoformat()",
        "killed",
        "the printed-line test's job was created at +03:00",
    ),
    (
        "L21 a refused cancel not caught",
        "    except IBMRuntimeError as exc:\n",
        "    except ValueError as exc:\n",
        "killed",
        "the refused-cancel test: the library's error leaves main",
    ),
    (
        "L22 the connection's arguments printed",
        "        services.append(service)\n",
        "        services.append(service)\n        print(kwargs)\n",
        "killed",
        "the token test: the arguments hold the token",
    ),
    (
        "L23 the id on disk not printed",
        '        print(f"{lookup.id_file}: {lookup.id_on_disk}")\n',
        "        pass\n",
        "killed",
        "the healthy-day listing test",
    ),
    (
        "L24 a channel of its own",
        "        service = service_factory(**kwargs)\n",
        '        service = service_factory(**{**kwargs, "channel": "mutant-channel"})\n',
        "killed",
        "the same-arguments test compares with the morning's own call",
    ),
    (
        "L25 absent tags not guarded",
        "(job.tags or [])",
        "job.tags",
        "killed",
        "the no-tags test: the check raises TypeError instead of refusing",
    ),
    (
        "L26 more than one: only the first settled",
        "        for job in jobs:\n            refusal = settle(device, job.job_id())\n",
        "        for job in jobs[:1]:\n            refusal = settle(device, job.job_id())\n",
        "killed",
        "the each-job test's job-c and the refusal test's job-b stay uncancelled",
    ),
    (
        "L27 the first refusal stops the rest",
        "                refusals.append(refusal)\n",
        "                raise RefusedError(refusal)\n",
        "killed",
        "the refusal-among-several test: job-b is never tried",
    ),
    (
        "L28 a refusal not reported",
        "    if refusals:\n",
        "    if False:\n",
        "killed",
        "both refused-cancel tests expect exit 2",
    ),
    (
        "L29 the #125 instruction dropped",
        "post this output on #125 and say so.",
        "the lead decides.",
        "killed",
        "the #125 test",
    ),
)

FAILED = re.compile(r"^FAILED (\S+)", re.MULTILINE)
ERRORED = re.compile(r"^ERROR (\S+)", re.MULTILINE)


def classify(code: int, stdout: str) -> str:
    """The outcome alone; the count of ``ERROR`` lines goes in its own column."""
    if code == 0:
        return "survived"
    if code == 1 and FAILED.search(stdout) and not ERRORED.search(stdout):
        return "killed"
    return f"harness error (pytest exit {code})"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--python", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    target = args.root / TARGET
    original = target.read_bytes()
    digest = hashlib.sha256(original).hexdigest()
    text = original.decode("utf-8")
    for name, old, _new, _prediction, _why in MUTANTS:
        if text.count(old) != 1:
            raise SystemExit(f"{name}: the text occurs {text.count(old)} times in {TARGET}")
    env = {**os.environ, "PYTHONPATH": "src", "COLUMNS": "200"}
    env.pop("PYTEST_ADDOPTS", None)
    command = [args.python, "-m", "pytest", *TESTS, "-q", "-rfE", "-p", "no:cacheprovider"]
    command += ["-o", "addopts="]

    baseline = subprocess.run(command, cwd=args.root, env=env, capture_output=True, text=True)
    if baseline.returncode != 0:
        print(f"the unmutated tests do not pass (pytest exit {baseline.returncode})")
        return 1
    lines = [f"baseline: {baseline.stdout.strip().splitlines()[-1].strip('= ')}"]
    lines.append("mutant\tprediction\toutcome\tmatches\terrors\tfailing tests")
    outcomes: list[str] = []
    bad = 0
    for name, old, new, prediction, _why in MUTANTS:
        try:
            target.write_bytes(text.replace(old, new).encode("utf-8"))
            done = subprocess.run(command, cwd=args.root, env=env, capture_output=True, text=True)
        finally:
            target.write_bytes(original)
        if hashlib.sha256(target.read_bytes()).hexdigest() != digest:
            raise SystemExit(f"{name}: {TARGET} was not restored")
        outcome = classify(done.returncode, done.stdout)
        outcomes.append(outcome)
        matches = outcome == prediction
        bad += 0 if matches else 1
        failing = sorted({test.split("::", 1)[-1] for test in FAILED.findall(done.stdout)})
        errors = len(ERRORED.findall(done.stdout))
        lines.append(
            f"{name}\t{prediction}\t{outcome}\t{matches}\t{errors}\t{', '.join(failing) or '-'}"
        )
        print(lines[-1], flush=True)

    mutants = outcomes[1:]
    killed = mutants.count("killed")
    survived = mutants.count("survived")
    errors = len(mutants) - killed - survived
    summary = (
        f"{len(mutants)} mutants and 1 control: {killed} killed, {survived} survived, "
        f"{errors} harness errors among the mutants; control {outcomes[0]}; "
        f"{bad} against the prediction"
    )
    lines.append(summary)
    print(summary)
    args.out.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    return 1 if bad or errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
