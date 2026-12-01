# F6, a submit that dies before its job id is written: evidence, 2026-11-25 and 2026-12-01

**Pipeline acceptance on Aer and on the laptop, not a measurement of the device, and no NC row.** Laptop, provisional
until Burak's desktop run (criterion 9). Record: `docs/implementations/2026-11-05-hardware-test-submission.md`,
sections "2026-11-25, before the code" and "2026-12-01, before the code", with its results.

Everything from 2026-12-01 was measured at `609fc67b` (`main` merged in as `6130a92c`), from a clean clone at
`C:\t1d` with two venvs built from the pins. Times are UTC. In every output the user-profile part of a path is
replaced by `<clone>` or `<python>`; nothing else is edited.

## Files

| File | What it is |
| --- | --- |
| `mutate_f6.py` | F6's mutation script: 7 mutants and the control S00. S00's prediction was changed from exit 2 to exit 4 on 2026-12-01, after the first run and the probe. |
| `mutate_f6.out.txt` | The first run, at `33eeeabb` (2026-11-25): the control against its prediction. Kept as it was. |
| `mutate_f6.run2.out.txt` | The re-run at `609fc67b`: none against the prediction. |
| `control_probe.sh`, `control_probe.out.txt` | Why the control exits 4: a node id whose module does not import is a usage error; a file path is a collection error (exit 2). |
| `old_commit.sh`, `old-commit.txt` | F6's 8 tests against the scripts of `883c061b`: 4 fail, 4 pass. |
| `mutation-day-15.tsv`, `mutation-day-15.selftest.txt` | `../day-15-2026-11-23/mutate_day_15.py` at `609fc67b`, S07 and S08 retargeted, and its self-test. |
| `mutation-stage-3.tsv`, `mutation-merge.tsv` | The stage-3 and 2026-11-20 mutation scripts at `609fc67b` (the runbook's step 11). |
| `gates.sh`, `gates.txt` | Criterion 48: ruff, format, mypy, `check_ids.py` and the full suite (1789 passed, 2 skipped). |
| `dry-run.status.txt`, `dry-run.compare.txt`, `dry-run.memory.txt` | Criterion 37: the dry run against `dry-run-2026-11-16/`. |
| `rehearsal/`, `rehearsal-2/`, `rehearsal-3/` | Criterion 47's three runs, none completed: each run's stage status, memory at the start, the routine's records, the reports and `closed.json` where written, and the checker's output. |
| `rehearsal-4/` | Criterion 47's fourth run, 2026-12-01 evening, at `cfe6353f` after a restart with the heavy applications closed: every stage exits 0 and the checker reads "all checks pass". The same files as run 3, and `memory.txt` adds the boot time, the exit codes and the memory at the end. |
| `aer-crash-2026-12-01.txt` | The full suite on `main` @ `95886511` stopping in an access violation inside Aer, 2026-11-30 21:47:31. |
| `pip-freeze.txt`, `pip-freeze-t1.txt` | The two venvs; they differ only by the five packages the `T1` venv adds. |

## To run them

From the repository root, with `<python>` holding the exact pins and `<T1 python>` those pins plus
`qiskit-experiments==0.14.2`, and a clean clone `<clone>` at the commit with `calibration-data` fetched. Run them one at
a time on an otherwise idle machine. Run the mutation scripts from a throwaway copy, such as `git archive`, never from
the clone itself.

    bash day-15-2026-11-25/control_probe.sh <commit> <python> <out file>
    bash day-15-2026-11-25/old_commit.sh 883c061b <commit> <python> <out file> <pytest base temp>
    bash day-15-2026-11-25/gates.sh <clone> <python> <out file> <pytest base temp>
    python day-15-2026-11-25/mutate_f6.py --root <copy> --python <python> --out <file>
    python day-15-2026-11-23/mutate_day_15.py --root <copy> --python <python> --out <file> [--selftest]
    bash merge-2026-11-20/dry_run.sh <commit> <out folder> <clone> <python> [fetch source]
    bash rehearsal-2026-11-08/rehearse_1d.sh <commit> <out root> <clone> <python> <T1 python> [fetch source]
    python rehearsal-2026-11-08/check_rehearsal.py <out root> <clone>

The paths in these commands are relative to `docs/evidence/hardware-reading-vs-level/`.
