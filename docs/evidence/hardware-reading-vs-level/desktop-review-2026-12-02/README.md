# PR #142 desktop verification, 2026-12-02

Tested commit: `d11a7cb52f32892e5c618bdbaab20efc301bf971`. This record is a
documentation-only follow-up; the tested scripts and tests are unchanged.
No token or QPU was used.

The runbook at PR #142's 2026-12-01 comment was pinned to `cfe6353f`; the
commands below use the newer tested commit instead. The tests and static
checks ran on 2026-12-01 UTC; the dry run, mutations and rehearsal ran on
2026-12-02 UTC. System: Linux WSL2 x86_64, Python 3.12.3, 12 logical CPUs,
7.7 GiB available to Linux. At the start of the rehearsal, `free -g` showed
4 GiB free and 6 GiB available. The dry run and mutations ran concurrently;
the rehearsal ran after both finished. Other applications on the shared machine
were not controlled.

Unlike the runbook's clean clone and new environments, the tests used a clean
detached worktree and an existing project environment. That environment has an
editable install pointing at another checkout; `PYTHONPATH=.:src` gave the
tested worktree precedence. The T1 environment was installed separately from
the runbook's pins. Both environment manifests are included unchanged.

| Check | Result |
| --- | --- |
| `python -m ruff check .` | passed |
| `python -m ruff format --check .` | passed, 172 files |
| `python -m mypy --strict` | passed, 54 source files |
| `python scripts/check_ids.py` | passed |
| `python -m pytest tests/ -q -rs -o addopts='' -p no:cacheprovider` | 1,789 passed, 3 skipped: the Windows hold and two tests requiring Qiskit Experiments |
| T1 environment: `python -m pytest tests/test_hardware_t1_check.py -q -rs -o addopts='' -p no:cacheprovider` | 43 passed, none skipped |
| CI at `d11a7cb5` | six checks passed |
| `dry_run.sh d11a7cb5 ...` | dry run and `compare_dry_run` exit 0; all MUST MATCH rows hold; 6 of 9 files byte-identical |
| `rehearse_1d.sh d11a7cb5 ...` | all stages exit 0, `RUN END`, clean tree; `closed.json` has two empty lists |
| `check_rehearsal.py ...` | exit 0, 66 passes, 0 failures; names and verdicts match the 2026-11-23 reference |
| `mutate_stage_3.py ...` | 38 caught, 4 survived; P19 is the previously recorded prediction mismatch |
| `mutate_merge.py ...` | 16 caught, 0 survived, 0 against prediction |
| `mutate_day_15.py ...` | 30 caught, 3 predicted equivalent, 0 harness errors, 0 against prediction; self-test passed |
| `mutate_f6.py ...` | 6 caught, 1 predicted equivalent, 0 harness errors among mutants, 0 against prediction; control exit 4 as predicted |

The existing mutation scripts cover their recorded changes, not every line of
the later `d11a7cb5` fix. The three targeted regression tests added or extended
for that fix failed before it and passed after it. They exercise unconfirmed main
and T1 submits and a partial score excluded from the final report, including an
interrupted completion-marker write and successful retry.

The differing dry-run files are `criteria.json`, `manifest.json` and
`dry-run.log`. The two JSON files and comparison are included. The script's
missing `dry-run.log` byte-comparison warning is the one noted in the runbook.
In `check.out.txt` the local validation-root path is replaced with
`<validation-root>` and trailing spaces are removed; the check names and
verdicts are unchanged. In `mutation-stage-3.tsv`, the empty output field for
the timed-out H05 is rendered as `-`.

These are offline results, not evidence that the planned 14 live mornings will
run reliably. The operational decision about the laptop and the operator
procedure for unconfirmed IBM jobs remain pre-freeze work.
