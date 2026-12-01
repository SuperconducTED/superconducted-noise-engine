# 2026-11-05: the #125 hardware test, submission and scoring (step 1d)

> Status at this commit: **built, not frozen.** Criteria 1 to 7 hold on the laptop (provisional); 8 and
> 9 are open, and "Results" below says what each rests on. The plan was written before the code, as the
> project's rule asks, and is kept as written. The planning probes and the rehearsal are about the
> pipeline, not the device. Nothing here has touched the QPU or read the IBM token.

## Problem / Motivation

The hardware test (#125) has its selection rules on `main` (PR #132), its offline half and Aer dry run
in review (PR #140) and its pre-registration in review (PR #135). Nothing can yet send a job to
`ibm_fez`, read the result back or score it. Pre-registration amendment 7 assigns this step the
`build` and `score` modes, `rep_delay`, `init_qubits` and design §6's `T1` characterisation, and §6 of
that document lists it as one of the things the freezing commit waits on.

Reading the code for this plan found gaps that amendment 7 did not name:

1. `build_job` needs the execution-time rows, which cannot exist before the job runs.
2. The pre-registration never pins dynamical decoupling or twirling. Decoupling would put pulses inside
   Arm A's `delay` if it were ever on.
3. It scores "a missed or failed job" as an empty day and never says what one is.
4. The live-properties path had never run end to end: the dry run passes `live=None`. A probe has now
   run it with the latest archived state fed as the live document, and none of the 780 rows differ, but
   that state was already in the archive, so a genuinely new state is still untested (criterion 4).

## What changed

Completed as the work landed, 2026-11-06. The last row is still owed.

| File | One-sentence description |
| --- | --- |
| `docs/implementations/2026-11-05-hardware-test-submission.md` | This plan, then the record. |
| `docs/evidence/hardware-reading-vs-level/planning-probes-2026-11-05/` | The five probes behind this plan and their outputs; local only, nothing about the device. |
| `scripts/hardware_reading_vs_level.py` | Splits building a job from scoring it, so circuits and sealed forecasts exist at `t_s` and the execution control is added afterwards, and lets the block bootstrap's calendar reach empty days at either end. |
| `scripts/hardware_submit.py` | New: the `build`, `score` and `report` modes, the guards and the pinned options. |
| `scripts/hardware_t1_check.py` | New: design §6's `T1` check on the first and last jobs, run from its own environment. |
| `scripts/hardware_daily.py` | New: one morning of the run in order, each step a process with a time limit. |
| `scripts/hardware_schedule.ps1` | New: prints the Windows scheduled task, and registers it only when told to. |
| `tests/test_hardware_reading_vs_level.py` | Three tests for the split. |
| `tests/test_hardware_submit.py` | New: offline tests on `FakeFez` and synthetic documents, no token and no network. |
| `tests/test_hardware_t1_check.py` | New: the check's guards and bookkeeping on the pins, and its real fits where Qiskit Experiments is installed. |
| `tests/test_hardware_daily.py` | New: the morning's order on a scripted runner, and the watchdog on real processes. |
| `docs/roadmap/2026-10-24-issue-125-preregistration.md` | **Owed:** the dated amendments listed under "Owed to the pre-registration", on PR #135 on the lead's word. |

## Implementation approach

**The daily routine.** Forecasts are sealed before the job runs and opened after it.

`build`, at `t_s` = 03:45 UTC (06:45 Istanbul), in this order:

1. Fetch the `calibration-data` tip; its commit is that job's archive ref. Run from a full clone: the
   archive walk is about 97% of the work. It took 517 s and 533 s in two runs in a worktree of the
   laptop's partial clone, while the whole `--mode controls` step, which walks the same archive, took
   122 s from a full clone in the rehearsal of PR #140's runbook. Every other step together took 13 s.
2. Capture the live `backend.properties()` and the live target, and write them to the job folder with
   their SHA-256. This is the `reading` the pre-registration's §2 names.
3. Run the predictors with that document, select qubits, and build circuits against the **live** target,
   so a coupler disabled overnight cannot produce a non-ISA `cz`. Validate with the Runtime's own
   `validate_isa_circuits`.
4. Fix the Sampler options explicitly: decoupling off, gate and measurement twirling off,
   `init_qubits` on, `rep_delay` 500 µs (refused if outside the live `rep_delay_range`), classified
   measurement, a job tag. Defaults are never relied on, because they can change between versions.
5. Submit in job mode, one job, seven PUBs on job 1 (Arm A only) and thirteen after that. Write the job
   id to disk before anything else, then the manifest: archive ref, live document's hash, options, the
   live `rep_delay_range`, code commit, `t_s` and `t_submit`.

`score`, the next morning before the next `build`:

1. Fetch the job's status, results, `metrics()` (`timestamps.running` is `t_execute`, `usage` is the QPU
   time) and `job.inputs`, which on job 1 confirms the options IBM actually received.
2. Fetch `calibration-data`, refuse unless its latest file is later than `t_execute`, and compute the
   `reading_at_execution` control from the file at or before `t_execute`. Save
   `backend.properties(datetime=t_execute)` beside it as an unscored cross-check.
3. Score both arms with the offline half's existing functions. Arm A's register is `c` and Arm B's is
   `meas`, so the scorer reads each circuit's own register and a test pins it.
4. Commit the raw results and the scores to the data branch below.

**Where the outputs live.** The run's worktree stays pinned at the freezing commit, because the guard
requires it. Each job's folder is committed to a dedicated branch, `data/hardware-125`, touching nothing
else, and merges with the PR that records L2.

**Guards, in the code and not in a checklist.** Any backend other than a local simulator is refused
unless `HEAD` is the commit passed as `--frozen-at`, the tree is clean, the pre-registration's status
line at that commit reads Frozen, and the controls file's hash matches the one it names. A second
submission for one UTC day is refused. The token is read from `.env` and never logged, and a test
scans every file a job writes for a fake token's value.

**The `T1` check** (design §6) is a separate job right after the main one on the first and last jobs,
using Qiskit Experiments in its own environment with its version recorded, and the same `rep_delay`.

**Rehearsal without the QPU.** IBM's local testing mode, `SamplerV2(mode=AerSimulator.from_backend(...))`
on a backend rebuilt from an archived snapshot, runs the whole `build` and `score` cycle. A later
archived snapshot plays the live document, so the live path sees a genuinely new state. Two limits are
known from the probes and are designed around:

- **It ignores the options.** Local mode warns that decoupling, twirling, `rep_delay` and `init_qubits`
  have no effect there, so a rehearsal cannot prove they apply. A unit test pins what is sent, and job 1
  reads them back from `job.inputs`.
- **Aer can corrupt a batched run.** See "A defect in Aer" below. The rehearsal sends each PUB as its own
  local job, keeping the rule the dry run already follows, and a test compares a batched Arm B to the
  same circuit run alone, so a change in this behaviour is seen.

**Stacking and merge order.** The branch sits on `mert/issue-125-offline-half` because it imports from
it, takes `main` after #140 merges, and opens its PR then. The freezing commit cannot land before #140,
this PR and #135 have merged, and those wait on Burak and Bengisu. So section 8.4 of the phase-4 plan's
target of L1 in the week of 2026-11-04 is no longer realistic, and this plan sets the real floor.

## Mathematical / Statistical details

**Shot time per job.** With `dt` 4 ns, `measure` 1.56 µs and `x` 24 ns, and the delays of the committed
dry run (longest per slot 0, 85.3, 170.6, 341.3, 110.7, 221.4 and 442.8 µs):
`T_A = sum over the 7 slots of 2048 x (longest delay + x + measure + rep_delay)`, and
`T_B = 6 x 4096 x (idle + gates + measure + rep_delay)`, with idle and gates taken as about 100 µs.

| `rep_delay` | Arm A | Arm B | Both | 14 jobs, job 1 Arm A only |
| --- | --- | --- | --- | --- |
| 250 µs | 6.4 s | about 8.6 s | about 15.1 s | about 3.4 min |
| 500 µs | 10.0 s | about 14.8 s | about 24.8 s | about 5.5 min |

This is shot time only, an estimate from one day's delays. Per-circuit and per-job overhead is unknown
until job 1 measures it. The lead has said the budget is not a constraint, so nothing gates on it, but
the design's own figure for the Open Plan is 10 minutes per window, and overhead could make the margin
narrow. Job 1's report states it.

**Why `rep_delay` matters at all.** A shot that ends in `|1>` relaxes during `rep_delay`, then
`init_qubits` resets it. What survives is about `exp(-rep_delay / T1)` times the reset's error. It raises
`p_1` by the same amount for every predictor, and the zero-delay slot shows it directly. At 500 µs the
excited fraction before the reset is at most about 8% for `T1` up to 200 µs, against up to about 29% at
250 µs. The lead chose the cleaner start at the cost of about 65% more shot time.

**Interim looks and no early stop.** The scores are computed daily (lead's decision). The decision rule
is still applied once, after job 14, to all rows. Repeatedly testing and stopping when a result looks
good would inflate the false-positive rate beyond the null values of the pre-registration's §3.8, so the
run is always 14 days, with no early stop and no extension based on the scores. A change during the run
is a dated amendment that reports both the frozen and the amended rule, as §1 of that document requires.

## Design decisions

**The lead's decisions, 2026-11-05.** Each goes into the pre-registration as a dated amendment.

| Question | Decision | Note |
| --- | --- | --- |
| `rep_delay` | 500 µs, the bundled configuration's maximum, with `init_qubits` on | Checked against the live range at every `build`. |
| Missed or failed job | Strict, no re-runs | Missed: not submitted by 04:45 UTC. Failed: an IBM error or cancellation, or still queued at the next day's 03:45, when it is cancelled. That day stays empty under amendment 8. |
| What fires the job | The laptop, scheduled | Task Scheduler with a wake timer, a full clone and a watchdog; the token stays in `.env`. |
| Scores during the run | Computed and visible every day | The safeguard below was added by this plan, not asked for: flagged for the lead to confirm. |

**Decided by this plan, open to the lead's objection:**

- **No early stop or extension,** as above. Daily scoring without it would bias the result.
- **The control's source is the archive,** as in the dry run, with IBM's historical read saved as an
  unscored cross-check.
- **Decoupling and twirling are off,** because the test measures the bare decay and layout.
- **The `T1` check stays as the design says,** separate job and separate environment. Version 0.14.2's
  stated requirements (`qiskit>=1.3`, `qiskit-ibm-runtime>=0.34`) fit the pins; it has not been installed.

**Alternatives set aside.**

- *Starting `build` before 03:45 so the job leaves on the minute.* A full clone leaves about two minutes
  between capture and submission. `t_s` is the capture instant and `t_submit` is logged.
- *A session instead of one job.* Nothing is adaptive between circuits, so job mode is enough.
- *GitHub Actions.* No laptop needed, and the poller already uses a repo secret there, but it breaks the
  lead's rule on the token and gives CI the power to spend QPU time.

**Risks named.** The laptop must be plugged in and reachable every morning for 14 days. A hung run looks
exactly like a working one, which cost two hours on 2026-11-05, so the watchdog is part of the routine.
On that day the laptop's committed memory also reached 33.2 of 34.7 GB during an Aer dry run, though
`build` itself used about 3 GB and simulates no truth. A missed morning is an empty day by the rule above. The second account is
still to be named, before job 2.

### A defect in Aer found while planning

On Aer 0.17.2, in one `run()` with noise and the default automatic method, a circuit Aer simulates by
density matrix gives a wrong result if a circuit it simulates by statevector came first. An Arm B GHZ
that gives `000` 0.49 and `111` 0.08 alone gives `000` 0.93 to 0.96 and `111` 0.000 after an Arm A
circuit. The reverse order, Arm B alone, and six Arm B circuits together are all correct, and so are
seven Arm A circuits together within shot noise. Forcing `method="statevector"` removes it, and so does
removing the noise.

**What it does not reach.** The QPU runs no Aer. The committed dry run runs one circuit per `run()`
(`simulate_truth`). A search of `src/` and `scripts/` at `2aea1e18` finds no `run()` given a list of
circuits, and the calls read there pass one circuit each. So no committed result is affected, as far as
that search reaches. Local mode shows the defect when one job's PUBs share a shot count. A job with Arm A
at 2,048 and Arm B at 4,096 was correct, apparently because those go to separate runs, and this plan does
not rely on that. The mechanism inside Aer is not established, and no minimal reproduction outside this
project's circuits exists yet.

**Correction, later on 2026-11-05.** "No committed result is affected" above was too wide, and so was
the same claim in `e91239fd`'s message. Lines 21 and 22 of `probe_build_time.out.txt`, committed with this
plan, are the defect's own output: that probe sends `job.arm_a[2]` and `job.arm_b[0]` to one local job at
one shot count, so its `000` 242 of 256 and fidelity 0.473 are wrong. The file stays as run, because it is
how the defect was first seen, and this plan quotes neither figure. A separate session has since reduced
the defect to a small script and traced the code path. Its finding is on branch
`claude/recursing-northcutt-28be4c`, not pushed as of this note, and it supersedes the last sentence above.

## What the build added to the plan, 2026-11-06

Written as the code landed. The plan above is not edited; where the two differ, this section is the
later one.

**The morning runs `build` first, not `score`.** The plan had `score` before the next `build`. `score`
walks the archive for minutes, so that order would have pushed every capture past 03:45, and `t_s` is the
capture instant. So `scripts/hardware_daily.py` runs `build`, then the `T1` check where one is due, then
scores earlier days, then rewrites the report. One consequence: "still queued at the next day's 03:45" is
acted on when the routine reaches that job, minutes after 03:45, and a job that started in those minutes
is scored normally.

**The strict missed rule is checked twice.** The rule is on submission, and a build takes minutes, so one
that began before 04:45 and finished after it is now recorded as missed at the moment of submitting.

**A `report` mode.** The plan's "the decision rule is applied once, after job 14" had no code. The first
day is declared with `--first-day`, not read from the folders, so a first day the laptop slept through
cannot move the calendar. A job folder outside the run's 14 days is refused, because the run is never
extended and a stray folder must not be dropped or scored in silence. Before day 15 the output is marked
interim. Three things stay visibly open in it: the block length is amendment 8's proposed 3 days, both
readings of "`level` or `band`" are printed, and A3 is a comparison of paired rows, so a row one predictor
cannot predict counts for neither side.

**The `T1` check runs its circuits itself.** Qiskit Experiments builds the circuits and fits the results,
but the job goes through the same device object and the same pinned options as the main job, in place of
the library's own `run()`. As far as the code read here goes, that `run()` submits and waits in one
process and writes no job id to disk, and a job can sit in a queue for hours, while this way the fit waits
for the next morning in a new process. Each `T1` circuit
has one classical register per qubit, so counts are joined across registers, with a test pinning the order
because a swap would quietly trade two qubits' fits. The check takes no part in the decision rule.

**A short calendar gives no interval.** With three days and three-day blocks, every draw holds all three
days, so the bootstrap's interval has zero width: the rehearsal's interim report showed exactly that. Such
an interval says nothing about uncertainty, so A1 and A2 cannot pass on it. The first interim day with a
real interval is day 4. The final report is not affected.

**The rehearsal's live document must be a new state.** The first attempt took the first archived file after
each `t_s`. Both repeated a state already in the archive, with no `T1` value changed, because `T1` often
does not change until many hours after 03:45 (`20261101T050830` against `20261101T033045`, and
`20261103T070610` against `20261103T032455`). That run passed every check it had while leaving the live path
untested, so the check now requires `reading` and the execution reading to differ. Also, 15 of the archive
tip's last 40 files have no `configuration` block. A real capture always has one, so only the rehearsal has
to pick around that.

**The watchdog is the routine's own design.** Each step is a process with a time limit, killed with its
children. Its output goes to a file and never to a pipe, because the hang of 2026-11-05 was a `MemoryError`
in a pipe's reader thread. The routine also asks Windows to stay awake, because a wake timer alone does not
keep an unattended machine from going back to sleep.

### Owed to the pre-registration

Not yet written there. These go in as dated amendments on PR #135, section 3.11, on the lead's word. None
changes a threshold or a null value. Numbered from 16 because amendment 15 is the last there today; if
Bengisu's review adds one first, these numbers move, so cite them by title until they land.

16. **`rep_delay`.** 500 µs with `init_qubits` on, refused at submission if outside the live range. The
    lead's decision, 2026-11-05.
17. **Options fixed explicitly.** Dynamical decoupling off, gate and measurement twirling off, classified
    measurement. Decoupling would put pulses inside Arm A's `delay`; twirling would change the circuits the
    forecasts were computed for.
18. **Missed and failed jobs.** Missed: not submitted by 04:45 UTC, including a build that began in time
    and finished late. Failed: an IBM error or cancellation, or still queued when the next morning's routine
    reaches it, when it is cancelled. No re-runs. The day stays on the calendar with no rows (amendment 8).
    The lead's decision, 2026-11-05.
19. **Always 14 days.** The scores are computed and visible daily (the lead's decision, 2026-11-05). The
    run neither stops early nor extends on what they show. **Added by this plan, flagged for the lead to
    confirm.**
20. **A selected qubit missing from the live target.** The job is refused and the day stays empty.
    **Open for the lead:** the pre-registration has no replacement rule, and writing one means choosing
    between an empty day and a selection that no longer follows the frozen rule. Refusing is the one that
    cannot bias the result.
21. **The `T1` check's delays.** The design fixes eight delays and 1,024 shots but not their spacing: evenly
    from 1 µs to three times the qubit's `level` `T1`.
22. **The status line the guard reads.** Section 1 says the freezing commit writes "Frozen at `<commit>`",
    which cannot name its own hash. The guard requires `**Status**: **Frozen` and
    `**Controls SHA-256**: <hash>`, with the frozen commit passed as `--frozen-at`.
23. **The first day is declared.** The run's first calendar day is written in the freezing commit and passed
    to `report`. Job `n` runs on day `n`, whatever happened before it.

## Verification

Written before the code. Step 1d is ready for the freezing commit when all of these hold. Laptop
results are provisional until Burak's run.

| # | Criterion |
| --- | --- |
| 1 | After the split, the dry run's command gives output identical to `dry-run-2026-11-05/`, checked with `compare_dry_run.py`. |
| 2 | `build` at a past instant, in local mode, gives the same selection, slots and layouts as the dry run on the same inputs. |
| 3 | The whole cycle runs on three consecutive archived days, one of them missing, and scoring keeps the missing day as an empty day. |
| 4 | With a later snapshot as the live document, `reading` comes from it, and the manifest names its hash. |
| 5 | Every guard is mutation-checked: removing each one fails a test. Includes `HEAD` not at the frozen commit, a dirty tree, the status line not reading Frozen, a second job in one day, and `rep_delay` out of range. |
| 6 | A fake token's value appears in no file a job writes. |
| 7 | The options sent are pinned by a test, and the batching guard fails if a batched Arm B stops matching the same circuit alone. |
| 8 | A scheduled local-mode run fires unattended at 06:45 Istanbul with the laptop asleep, from the full clone, with its watchdog. |
| 9 | Gates clean on the exact pins; Burak reproduces criteria 1 to 7 on the desktop with a runbook, no token needed. |

On job 1, reported at L1: QPU seconds, `job.inputs` against the options sent, the zero-delay slot's
`p_1` against the readout errors, and queue delay.

The probes, from the branch root with `PYTHONPATH=.;src`, using the folder
`docs/evidence/hardware-reading-vs-level/planning-probes-2026-11-05/`. Each `<name>.py` has its output in
`<name>.out.txt`:

- `probe_local_mode.py <manifest.json>`: Arm A through the ISA check and local mode, with the shot-time table.
- `probe_build_time.py <controls.json>`: build timing, the live path, Arm B's ISA check, and job metrics.
- `probe_arm_b_routes.py`: one Arm B circuit through five routes.
- `probe_batching.py` and `probe_batch_scope.py`: the defect and how far it reaches.

**Not checked:** anything on the QPU, what `job.inputs` holds on a real job, the live `rep_delay_range`,
real overhead and queue time, Linux or Burak's desktop.

## Results

Laptop, Windows, exact pins, 2026-11-06 Istanbul time, all provisional until Burak's run. The folder is
`docs/evidence/hardware-reading-vs-level/rehearsal-2026-11-06/`. **Every figure from the rehearsal describes
Aer, built from the very reading it is compared to. None is a result about the device, and none takes an
NC row.** In particular "S1 fails" in `report.json` is the expected output when the simulator's truth is the
reading, and it shows the rule's code reaching a verdict, not the verdict.

| # | Result | Rests on |
| --- | --- | --- |
| 1 | **Holds.** Every output file byte-identical to `dry-run-2026-11-05/`, and `compare_dry_run.py` exits 0. | Run twice: at `087b9c7e` right after the split, 49 minutes in a worktree of the partial clone, and at `3f062d4f`, the final code, 15.5 minutes from the full clone. |
| 2 | **Holds.** `build` at the dry run's instant gives the same selection, controls, slots and layouts, and names the same archive commit and controls hash. | `check.out.txt`, at `9745583e`. |
| 3 | **Holds.** Days 2026-11-02, 03 and 04 read scored, empty and scored. The empty day holds no folder and no rows, and both other days' rows reach the report: 112 discriminating and 56 control. Job 1 has no Arm B and job 3 has. | `check.out.txt`, `report.json`, `status.txt`. |
| 4 | **Holds.** Live documents stamped 20:18 on 11-02 and 11:29 on 11-04, against captures at 03:45. `reading` comes from them, the manifest names their hash, and `reading` differs from the execution reading on 60 and 66 of 84 rows. | `check.out.txt`. |
| 5 | **Holds.** 74 of 74 on `hardware_submit.py` and 56 of 60 on the routine and the check at `9745583e`. The other four, a stale pattern, a test that could not fail and two missing tests, were fixed in `3f062d4f` and re-ran caught, with one new mutant for the guard that commit added. | `mutation.out.txt`. |
| 6 | **Holds.** `test_the_token_reaches_the_service_and_no_file_a_job_writes` and its counterpart for the check. | Tests, mutation-checked. |
| 7 | **Holds.** `test_pinned_options_are_the_decided_ones_and_the_sampler_accepts_them`, the fast one-circuit spy and the slow batching test. | Tests, mutation-checked. The mutation run uses the spy; the batching test ran in the gates. |
| 8 | **Open.** The scheduled run has not fired. Registering a task needs the lead's word. | See "What the laptop allows". |
| 9 | **Open.** Gates are below. Burak's desktop run and its runbook are owed. | |

**The `T1` check on Aer.** All eight fits land within 1.7 standard errors of the `T1` the simulator was built
from, across qubits from 5.9 to 272 µs, so the bits reach the right qubits. Standard errors run from 2.9% to
10.5%. The library marked one fit `bad`, on the 5.9 µs qubit, whose fit still agreed. Whether a real fit's
error stays this small is what the check is for.

**The Aer defect.** The separate session's finding, which the correction above places on a local branch, is
now PR #141 (`mert/aer-batching-defect`), with Burak's runbook posted. Nothing here depends on its merging:
the rehearsal still sends one circuit per run.

**The real path refuses.** From the full clone, with no rehearsal flags and no `.env` present: no freeze
arguments, another commit named, and this commit named with the pre-registration absent all exit 2 with
their reason. So does the check, and the whole morning reports `build` as exit 2 and exits 1. That covers the
refusals, not a submission: the guard's passing case runs only against throwaway repositories in the tests.

**Time and memory.** Rehearsal stages on the laptop: `build` with Aer 3 min 27 s; morning 1 (`build`, Arm A on
Aer, the check) 4 min 14 s; morning 3 (`build`, both arms, scoring day 1, the fit) 6 min 17 s; 16.6 minutes
whole. Committed memory peaked at 37.2 of 39.1 GB, which counts everything else on the laptop and the
simulator. A real morning runs no simulator, but anyone rehearsing on this laptop should close other work
first.

### What the laptop allows

Read from `powercfg`, 2026-11-06, with nothing changed. Wake timers are on for mains power and off for
battery, so the laptop must stay plugged in. On mains it never sleeps from idling, though closing the lid may
still put it to sleep. Its only standby is S0 low power idle ("Modern Standby"). How a wake timer behaves in
that state is what criterion 8 tests, and it may not match the plan's picture of a sleeping laptop waking.
The zone is Turkey Standard Time, UTC+3, with no daylight saving. No `.env` exists under the project folder
yet, and the lead creates one before job 1, from `.env.example`, in the run's clone. That template names the
same three variables `ibm_device` and the poller read (`IBM_QUANTUM_TOKEN`, `IBM_QUANTUM_CHANNEL`,
`IBM_QUANTUM_INSTANCE`), and git ignores the file, so it does not trip the clean-tree guard.

### Not checked by any of this

- **The data branch.** `--commit-data` and `--push-data` have only run against a scripted runner, never a real
  `git` in a real `data/hardware-125` worktree, so the plan's step of committing each job's folder there is
  untested end to end. Turning on `--push-data` also means an unattended daily push, which is the lead's call
  when the task is registered.
- **Linux.** `_kill_tree`'s process-group path and the routine as a whole have run on Windows only.
- **The guard's passing case on the real command.** It runs only against throwaway repositories in the tests,
  because no frozen commit exists yet.
- **Anything the plan already lists:** the QPU, `job.inputs`, the live `rep_delay_range`, overhead and queue time.

### Gates

At `3f062d4f`, on the exact pins, with `PYTHONPATH=.;src`: `ruff check .` and `ruff format --check .` clean
(ruff 0.15.12); `check_ids.py` finds no duplicate or colliding identifier; `mypy --strict` clean on 52 files;
`pytest tests/` 1267 passed, 2 skipped, in 6 min 58 s. The two skipped need Qiskit Experiments, so CI will skip
them too. In the check's own environment `tests/test_hardware_t1_check.py` gives 38 passed. The batching test
on the pins alone gives 1 passed, 87 deselected.

## Related docs

- `docs/roadmap/2026-10-23-hardware-reading-vs-level-test.md` (the design, §5, §6, §8)
- `docs/roadmap/2026-10-24-issue-125-preregistration.md` on PR #135 (amendments 7, 8, 14, 15; §6.2)
- `docs/implementations/2026-10-28-hardware-test-offline-half.md` on PR #140
- `docs/roadmap/2026-10-23-phase-4-plan.md` §8 on PR #131 (step 1d, gates L1 and L2)
- `docs/findings/2026-10-28-aer-per-shot-seeding-and-simulation-lessons.md` (the one-circuit-per-run rule)
- NC-026 (historical properties); Issue #125

## Decisions of 2026-11-07, and amendment 20's rule changed: plan, before its code

Appended; nothing above is edited. Where this section and "Owed to the pre-registration" differ, this one is
the later.

**Amendment 19 is accepted as drafted.** The lead confirmed it on 2026-11-07: always 14 days, nothing decided
on what the daily scores show. Its "flagged for the lead to confirm" no longer applies.

**Amendment 20 is replaced.** The draft refused the job when a selected qubit was missing from the live target,
and said refusing is the one choice that cannot bias the result. The lead chose a different rule after seeing
what follows.

**What was found.** Read from every capture on `calibration-data` at `fafbc8f5` with scratch scripts, on the
laptop, provisional, and to be re-run from a committed script before any figure here is cited in the
pre-registration. 2,706 captures over 170 UTC days:

- No qubit was ever absent from the `target` field's `x`, `sx` or `measure`. The draft's guard had nothing to
  fire on.
- `ibm_fez` marks a dead qubit by leaving it in the target with `x` and `sx` `gate_error` set to 1: qubit 72 on
  every capture, qubit 17 on 208 (05-13 to 05-18 and 06-22 to 07-13), qubit 149 on 6 (05-13). The draft's guard
  does not see this.
- What keeps them out today is proposal A's window floor, indirectly. Qubit 72 is admitted on 0 of 132 days at
  `w >= 15` (NC-088). Qubit 17's `T1` date stayed at 2026-04-13 through its dead span, so its window cannot have
  held many distinct values; this is inferred from the date field, and its window count was not computed.
- A qubit that dies during the run with a fresh `T1` would stay above the floor for about 15 days (about 30
  distinct values, floor 15), and frozen controls are never re-checked. The record has no example of this, so
  it is a gap in the rule, not a measured rate.

The draft's reason also needs correcting. It said a replacement "no longer follows the frozen rule", but nothing
is frozen yet, so a rule written now is the frozen rule. It reads only the device's status at `t_s`, never a
result, and treats `level` and `reading` alike. Arm B already drops dead `cz` links the same way (amendment 9).

**The rule, as the lead decided it.** A qubit is *not operational* at `t_s` when it is absent from the live
target's `x`, `sx` or `measure`, or when its `x` or `sx` `gate_error` in the live properties document is at least
1. Such a qubit gives no rows that morning, and the job is not refused on this ground:

- It is not a candidate for the discriminating stratum, so the frozen ranking runs over the remaining candidates
  and the next qubit by the same rule takes the place.
- A frozen control that is not operational is left out that day. It is not replaced, and the frozen set still
  stays out of the discriminating stratum. A3 uses the control rows that exist; if the whole run has none, A3 is
  not met.
- It is not eligible for an Arm B triple.
- The qubits affected are logged in that job's `selection.json`.

**What it does not cover.** A qubit that dies after `t_s` while the job is queued keeps its rows. A dead `measure`
is not a signal, because the record shows none and the device's marker is on `x` and `sx`.

**The change.**

- `scripts/hardware_reading_vs_level.py`: a new function `not_operational_qubits(properties, target)`. Inputs: the
  live document's `properties` and the live `Target`. Output: a sorted list of qubit indices. No side effects. A
  missing or null `gate_error` is not a dead signal. `build_job` uses it for Arm B's eligibility and for its own
  guard, which stays as the last check and still raises if it is handed such a qubit. With no live target, as in
  the dry run, nothing changes.
- `scripts/hardware_submit.py`: `run_build` removes the not-operational qubits' rows before `select_balanced`,
  passes the frozen set as `controls` to that call, passes the running controls to `build_job`, and logs
  `not_operational` and `controls_left_out`.
- `tests/test_hardware_submit.py`: `test_a_selected_qubit_missing_from_the_live_target_refuses_the_job` pinned the
  old rule, so it changes with it.

**Expected, written before the code.** Laptop results stay provisional until Burak's run.

| # | Criterion |
| --- | --- |
| 10 | The dry run's outputs stay identical to `dry-run-2026-11-05/`, checked with `compare_dry_run.py`, because the path with no live target does not change. |
| 11 | The rehearsal's checks all hold. Criterion 2's selection, controls, slots and layouts do not change, because qubit 72 is the only not-operational qubit expected on those mornings and the floor already excludes it. |
| 12 | A dead discriminating qubit gives way to the next by the same rule; the result equals the frozen rule applied to the remaining candidates. |
| 13 | A dead control is left out, the job still runs, no circuit uses it, the other three stay out of the discriminating stratum, and a run with no control rows does not meet A3. |
| 14 | Each signal is tested alone: absent from each of `x`, `sx` and `measure`, and `gate_error` 1 on each of `x` and `sx`. A `gate_error` just under 1, or a null one, is not a signal. |
| 15 | Every new line is mutation-checked: removing it fails a test, and each mutant asserts its pattern was found. |
| 16 | Gates clean on the exact pins. |

**Results so far, 2026-11-07.** Laptop, provisional.

| # | State | Evidence |
| --- | --- | --- |
| 10 | **Not run.** The dry run waits until the lead has freed memory: 0 to 1 GB of RAM and 5 to 9 GB of commit free today. | |
| 11 | **Not run**, for the same reason. | |
| 12 | **Holds.** `test_a_dead_discriminating_qubit_gives_way_to_the_next_by_the_same_rule`. | At `ea646d3d`. |
| 13 | **Holds.** `test_a_dead_control_is_left_out_and_the_job_still_runs`, `test_a_job_with_a_control_left_out_scores_on_the_rest`, `test_a_run_with_no_control_rows_does_not_meet_a3`, `test_a3_uses_the_control_rows_that_exist`. | At `ea646d3d`. |
| 14 | **Holds.** The tests named for each signal, including just under 1, null, missing, and another gate. | At `ea646d3d`. |
| 15 | **Holds.** 25 of 25 caught, each mutant asserting its pattern was found once. | `docs/evidence/hardware-reading-vs-level/not-operational-2026-11-07/`. |
| 16 | **Holds.** At `4595f3f2`: `ruff check .` and `ruff format --check .` clean, `check_ids.py` clean, `mypy --strict` clean on 52 files, `pytest tests/` 1285 passed, 2 skipped. It took 19 min 28 s against 6 min 58 s on 2026-11-06, because the laptop was also carrying other sessions' work. | |

Amendments 16 to 23 are not on PR #135 yet: a session was analysing that PR at `51e9f425` today, and the lead asked to
hold the push until it finishes. The wake test is not registered either, until the lead has freed memory.

## Criterion 8, first attempt, 2026-11-08

Appended; nothing above is edited.

Two one-off tasks were registered on the lead's word on 2026-11-07: the morning routine at 06:45 Istanbul with
its wake flag on, replaying the archived morning of 2026-11-02 in local mode from the full clone at `fa140cda`, and a
memory logger at the same time with its wake flag off, so the logger could not wake the machine and hide whether the
routine's own timer worked. Before registering, the exact command ran once awake (exit 0, 9.9 min with the laptop
loaded), and a throwaway task proved the Task Scheduler launch (exit 0). Laptop, provisional.

| What | Result |
| --- | --- |
| The routine fired unattended | **Yes.** Both tasks started at 06:45:00 and returned 0. The routine's first output is 06:45:10 and its last 06:49:21. |
| The routine's steps | `build`, `t1 submit` and `report` each exit 0. `not_operational` is `[72]`, the four controls all ran, none left out. |
| Memory on a quiet laptop | Commit used rose from 17.94 to a peak of 27.12 GB against a 42.14 GB limit; Python's private memory peaked at 9.92 GB; free RAM stayed at or above 4.96 GB. This is a simulated morning; a real one runs no simulator. |
| The laptop was asleep | **No.** The System log has no Kernel-Power sleep or standby transition (ids 42, 107, 506, 507) between 2026-11-07 21:00 and the read at 08:46; the last ones are from 2026-11-05 21:05. `powercfg /lastwake` shows no wake source. AC idle sleep is "never" in the current scheme, and the lid action does not show there. |

**Criterion 8 stays open.** What this attempt proves: Task Scheduler fires the routine at the hour with the app closed,
and the routine completes on its own. What it does not prove: that a sleeping laptop wakes for it, which is the part only
a sleep can test. Both tasks are unregistered, and the outputs stay in `C:\t\wake1` outside the repository.

## Criterion 8, second attempt, 2026-11-08: the wake timer does not wake this laptop

Appended. The first attempt could not test the wake, because the laptop never slept. This one used a deliberate sleep:
a one-off task, wake flag on, registered for 10:04 Istanbul with the same command and a new output folder, then the lead
chose Start, Power, Sleep. Read from the System log:

| Time, Istanbul | Event |
| --- | --- |
| 09:46:14 | Kernel-Power 506: entering Modern Standby, reason Screen Off Request |
| 10:04 | the task's start time: no event, no output |
| 10:24:20 | the task starts |
| 10:24:22 | Kernel-Power 507: exiting Modern Standby, reason Input Keyboard (the lead woke it) |

No Power-Troubleshooter event, and `powercfg /lastwake` shows no wake source. The task ran only because "start as soon
as possible after a missed start" fired it on resume. **Criterion 8 as written fails on this laptop:** in Modern Standby,
its only standby state, the task's wake timer does not wake it.

What the two attempts together show: with the laptop awake on mains, idle and logged in, the routine fires at the hour and
completes (06:45:00 on 2026-11-08, about 4.5 minutes); asleep, it does not fire until someone wakes it. A late start is not
a late submission: the strict missed rule (amendment 18) refuses a build after 04:45 UTC, so a sleeping morning becomes an
empty day, not a mistimed job. The way the run is fired is now the lead's decision.

**The lead's decision, 2026-11-08: the laptop stays awake.** For the 14 nights the laptop stays on mains, logged in,
lid open, and is never put to sleep; a locked screen is fine. Its power plan already never turns the display off or
sleeps on mains. A night it sleeps through is a missed morning under amendment 18, an empty day, never a late job.

**Criterion 8, restated.** The original wording ("fires unattended at 06:45 Istanbul with the laptop asleep") tested a
wake this laptop does not do. The restated criterion is: the routine fires unattended at 06:45 with the laptop awake on
mains, logged in, lid open and the app closed, and completes. The 2026-11-08 06:45 run meets it (first attempt above;
the lead confirmed the lid was open). This restatement is written after that run, so it is disclosed as such: the run was
set up to test the wake, and it is counted for the awake case it actually exercised. Still owed in the code:
`scripts/hardware_schedule.ps1` describes the wake timer as how the job is fired, and that text is corrected in stage 2.

## Stage 2 plan, 2026-11-08, before the code: the rule of PR #135's sections 3.11 and 3.12

Appended. The lead decided four rules on 2026-11-07 and two more on 2026-11-08; PR #135 now states them as amendments 16 to
35 (`d7909de3`). This section plans the code that applies them. Nothing above is edited. Three phases, each committed with
its tests before the next starts.

**Phase 2a, the decision rule in `report`.**

- **Sign.** Every comparison uses amendment 25's `D = |p_hat - p_level| - |p_hat - p_other|`, negative favouring `level`.
  Today's `_gaps` is `other - level`, positive favouring `level`, so `mean_difference` and `execution_gap` change sign. The
  flip is deliberate, and a test pins it on a hand-made row.
- **A1 and A2** by batch means: the declared 14-day calendar in batches of days 1-4, 5-8, 9-11, 12-14; a batch's value is the
  mean of `D` over its discriminating rows; empty batches dropped while at least three remain, `t` with `q - 1` degrees of
  freedom, critical values taken from SciPy's values written in the pre-registration, `sd = 0` fails. Block 3 stays in the
  output as a sensitivity, never in the decision.
- **A3** unchanged in meaning: the controls' mean `D` below zero against both readings.
- **A4** becomes descriptive: on `tau > 0` discriminating rows, coverage, widened coverage, mean width, and the no-information
  coverage of amendment 24 (each row's band moved in `log T1` by the difference to every other discriminating qubit's `log level`
  that day, turned into `p_1` at the row's `tau` with the row's own `level` readout). It leaves the S1 decision.
- **Arm B** by a paired Spearman difference: per Arm B job `rho_level - rho_reading`, jobs 2-5, 6-8, 9-11, 12-14, the same batch
  rule with the opposite side. "Or band" and B1, B2 leave the decision; best-pick hits, regret and near ties stay descriptive.
- **Minimum completed jobs:** at least 10 days with discriminating rows and at least 10 Arm B jobs, else inconclusive.
- **The reading** is amendment 29's two tables, first match top to bottom, as an `if` chain that names the row it chose.
- **`c` and `s_res`** as amendment 30 defines them, from each day's `sealed.json` sources and the `tau > 0` rows' counts.

**Phase 2b, sealing (amendment 27).** The jobs folder is the data branch's worktree (`--commit-data` runs `git add -A` there),
so a sealed file cannot live inside it. A new required `--sealed-dir`, refused when it is inside the jobs folder or the clone,
receives everything that reads as a score: raw counts, `arm-a.tsv`, `arm-b.json`, the scores part of the daily summary, the
interim report, and the `T1` fit. The jobs folder keeps the job ids, submissions, sealed forecasts, metrics, inputs read back,
and a new `operations.json` per day: status, QPU seconds, queue delay, row counts, and whether the `T1` check ran and its fit
converged. The routine prints only operations. On day 15 the routine copies the sealed folder into the jobs folder, so the
final commit holds everything. `hardware_schedule.ps1`'s description stops calling the wake timer the mechanism.

**Phase 2c, verification.** Mutation check of every new line, gates on the exact pins, then criteria 10 and 11 once.

**Criteria, written before the code.**

| # | Criterion |
| --- | --- |
| 17 | A hand-made row where `level` is closer gives a negative `D` and a negative `mean_difference` for A1 and A2. |
| 18 | Batch means reproduce `rule_values.py`'s statistic on the same day means (a test builds the rows from a known matrix and compares `t` to a direct computation), including `V2` with one empty batch and inconclusive with two. |
| 19 | With 9 completed days the report is inconclusive; with 10 it decides; the same for Arm B jobs. |
| 20 | A4 counts no `tau = 0` row, and its no-information coverage on a hand-made day equals a direct computation. |
| 21 | Each row of amendment 29's tables is reached by a constructed report, and the report names the row. |
| 22 | `c` and `s_res` recover a planted slope and spread on synthetic counts within their tolerance. |
| 23 | No file a morning writes inside the jobs folder holds a score, a count or a `T1` fit value (a test scans every file for the planted values); `--sealed-dir` inside the jobs folder or the clone is refused. |
| 24 | Day 15 copies the sealed folder into the jobs folder, and only then. |
| 25 | Every new line mutation-checked, each mutant asserting its pattern was found. |
| 26 | Gates clean on the exact pins; then criteria 10 and 11 re-run once, the rehearsal's checks updated for the sealed folder. |

**Stage 2, phases 2a and 2b done (2026-11-08).** `21e025d5` adds the statistics helpers with
`tests/test_hardware_report_rule.py` (each value checked against a direct computation); `c083377b` rewrites `run_report`
and `_arm_b_report` to decide by amendments 25 to 29 and report A4 and `c`, `s_res` as amendments 24 and 30 say, and turns
the tests that pinned the old rule into tests of the new one. Criteria 17 to 22 hold on the laptop; 184 tests pass across the
three hardware test files; `mypy --strict` is clean; `scripts/hardware_reading_vs_level.py` is untouched. Two points the
text left open were settled in code and written back to PR #135 as amendment 36: shortfalls apply per arm (too few Arm B
jobs leaves S1 readable), and an inconclusive Arm B adds nothing. The definitions the code pins: `D` is `level`'s absolute
error minus the other's; a day's batch index is its offset from the declared first day; Arm B job `j` is batch item `j - 2`;
the no-information band moves each row's band by `level_o / level_q` and uses the row's own `level` readout.

**Stage 2, phase 2c done (2026-11-08): the scores are sealed (amendment 27).** `950eed50`, with a follow-up `92f008ce`.

| File | What changed |
| --- | --- |
| `scripts/hardware_submit.py` | `score` writes `results.json`, `arm-a.tsv`, `arm-b.json` and `daily-summary.json` to `<sealed>/<day>` and leaves `operations.json` in the job folder, written last; `report` reads the sealed folder, writes `report.json` there and prints only its path; `--sealed-dir` is required and refused inside the jobs folder or the clone before any network (`refuse_sealed_inside`). |
| `scripts/hardware_t1_check.py` | `score` writes `t1-results.json` and `t1-check.json` to the sealed folder and leaves `t1-operations.json` (qubit count and fit quality counts, no value), written last. |
| `scripts/hardware_daily.py` | `--sealed-dir` is required, refused inside the jobs folder or the clone, and passed to every score and the report; `operations.json` and `t1-operations.json` are the scored markers, so the routine never reads the sealed folder; day 15 copies the sealed folder into `jobs/sealed` after the report and before the commit. |
| `scripts/hardware_schedule.ps1` | The wake timer is no longer described as how the run is fired: the laptop stays awake (the lead's decision above). |
| `tests/test_hardware_*.py` | The sealing tests below, and the old tests moved to the sealed layout. |

How a leak was looked for (criterion 23). A planted device returns counts whose values no other file holds: 1271 of 2048
ones on every Arm A circuit, so `p_hat` is `0.6206054688` as the TSV writes it (ten significant digits) and
`0.62060546875` as JSON would, and 2939 of 4096 on Arm B. The test gathers every score-derived value the sealed day holds
(`ones`, `p_hat`, each `abs_err_` and `log_score_` cell, Arm B's measured values, each summary figure), first shows that
each one is in the sealed folder, then looks for each, as a whole number (not inside a longer one), in every file of the jobs
folder and in what `score` printed. The `T1` check's test does the same with planted fits. The routine's log is each
step's stdout and stderr, so these tests cover only the stdout part; the rehearsal checks the log itself.

What came out of the review before the mutation pass (`92f008ce`): `t1-operations.json` had been written before
`t1-check.json`, so a write failing in between would have marked a day fitted with no fit and no later morning would have
scored it; `score` and the check's `score` refused a sealed folder inside the jobs folder but not inside the clone; and no
test called a command without `--sealed-dir`. All three fixed, each with a test that fails on `950eed50`.

One edge recorded, not changed. Amendment 27 ties the unseal to the date ("committed on day 15"), and the routine does that.
If job 14 is still running on day 15's morning, or the archive has no file after its execution yet, day 15 reports and
unseals without it and day 16 does nothing, so job 14 would have to be scored by hand and copied in by hand
(`unseal` copies with `dirs_exist_ok`, so running it again adds the day). Job 14 runs at 06:45 on day 14, a day earlier, so
this needs a job to run for a day or the archive to stop for a day. The lead may want a rule for it.

237 tests pass and 2 skip across the four hardware test files at `950eed50`; ruff, `ruff format`, `check_ids.py` and
`mypy --strict` are clean on the exact pins; `scripts/hardware_reading_vs_level.py` is identical to `999acee9`.

**Stage 2, phase 2d done (2026-11-09): mutation, gates, the dry run and the sealed rehearsal.** Commits `1e434118`
(tests for what the first mutation pass found), `47acd745` (the reading texts), `2514b260` and `5bafd1ba` (two more
tests and the mutation script's fixes), `55f05ea0` (the mutation record and the rehearsal scripts, committed before they
ran) and the commit that adds this record and the rehearsal's outputs.

| Criterion | Result | Evidence |
| --- | --- | --- |
| 17 to 22 | **Hold**, as recorded for phases 2a and 2b; every test kept passing through 2c and 2d. | `tests/test_hardware_report_rule.py`, `tests/test_hardware_submit.py` |
| 23 | **Holds.** Planted values in the unit tests, and on the real path the rehearsal's scan of every file, log, record, stdout and commit before day 15 (1,288 values and 7,530 raw count entries); `--sealed-dir` inside the jobs folder or the clone is refused before any network by the routine, `score` and the check's `score`; `report`, which takes no clone, refuses one inside the jobs folder, and the routine checks the clone before calling it. | `rehearsal-2026-11-08/check.out.txt`, `check.planted.out.txt` |
| 24 | **Holds.** Day 15 unseals after the report and before the commit, no earlier day does, a second unseal adds a day, and the rehearsal's day-15 commit holds the sealed folder byte for byte. | Tests; `rehearsal-2026-11-08/check.out.txt` |
| 25 | **Holds.** 598 mutants of every added line that can be changed alone (the 58 that cannot, closing brackets, `def`, `try` and `except` lines and comprehension parts, are listed in the record): 294 caught by an assertion, 292 by a crash (224 of them deletions), 12 survive, each equivalent for a stated reason. | `docs/evidence/hardware-reading-vs-level/mutation-2026-11-08/` |
| 26 | **Holds.** Gates at `5bafd1ba`: ruff, `ruff format --check`, `check_ids.py` and `mypy --strict` on 52 files clean, `pytest tests/` 1,378 passed and 2 skipped in 7 min 37 s. Then criterion 10 (the dry run identical, 8 of 8 files) and criterion 11 (the rehearsal's 66 checks) once each, at `55f05ea0`. | `rehearsal-2026-11-08/` |

What the mutation pass changed in the code, not only in the tests: the report's reading texts were paraphrases of
amendment 29 (the S1 pass had lost "A4 reports how well the band is calibrated; c and s_res (amendment 30) say how much
of the scatter is physical", the A3 failure "with no claim about the chip"); `47acd745` makes them the amendment's
words, Markdown backticks dropped, with a test against the tables as copied from #135 at `ae2f4884`. The row names are
unchanged. One row, "neither passes", is not in amendment 29's second table; with no row that applies, Arm B adds
nothing, as amendment 36 says for an inconclusive Arm B.

What the passes showed about the tests themselves: the first no-information fixture gave every row 0.5, so a row read
against the wrong qubit went unseen; the first pass could not tell an assertion from a crash, because pytest at 80
columns drops a long summary line's message; and two guard mutants were caught only because a later `git` call
crashed. Each is fixed and recorded in the mutation folder's README.

The rehearsal's checker was changed once after its first run, and the first output is kept (`check.out.first.txt`):
values that are fractions of shots appear both in scores and in a build's calibration copy and predictions, so the
second version excuses a hit only in a file whose bytes are those its build morning committed, before that day's counts
existed, and a planted-leak run shows it still catches a leak in a log, in `operations.json` and in a changed build
file. Two observations, neither changed: the rehearsal's simulator keeps its raw counts in `jobs/local-jobs/`, which a
rehearsal's data commit includes (a real run has no such folder); and `predictors.tsv` is written with CRLF while every
other build file is LF.

Laptop, provisional: Burak's desktop is the source of truth, and his runbook for #142 is owed after #140 merges. Nothing
of stage 2 is pushed yet; that, and #142's and #135's stale PR bodies, are stage 3, on the lead's word.

**As of 2026-11-09 morning:** stage 2 is pushed to #142 at `6f745934` and its body rewritten, both on the lead's word;
CI is green there. #135's body is still stale.

## Amendment 34 plan, 2026-11-09, before the code

Appended; nothing above is edited. PR #135's section 3.13 lists amendment 34 among those still to build ("24 to 30 and
34"). Stage 2 built 24 to 30 and 36, not 34; this was found while drafting #142's body. Amendment 34 (#135 at
`ae2f4884`): "A bad live document is a missed job. It stops the run (`LiveDocumentError`, exit 2), while a bad archived
document is counted and skipped; on a job day the first is a missed morning under amendment 18."

**What happens today**, reproduced at `6f745934` by the tests below before any code change. `run_build` saves the live
capture, then `predictor_rows` raises `LiveDocumentError` when the document names another device, names none, has
neither document shape, or its qubits do not parse. `main` catches only `RefusedError`, so the build ends in a
traceback with exit 1 and no `missed.json`. The day then holds no job, so the report counts it "empty", which is the
amendment's outcome. But the routine records exit 1, nothing names the day missed, and a second `build` the same day
would be allowed, against amendment 18's "no re-runs".

**The change.**

1. `run_build` catches `LiveDocumentError` from `predictor_rows`, writes `missed.json` with the reason ("the live
   document is unusable: " and the message) and the capture's time, and raises `RefusedError`. `main` then exits 2 and
   prints "refused: ...", as it does for a closed window; the routine records the build's exit 2, submits no `T1`
   check and still scores and reports. The saved live document stays, to show what was wrong.
2. `run_build` refuses a day that already holds `missed.json` before any capture: amendment 18 allows no re-run.

Nothing else changes. The good path is the same code, so the dry run (which never calls `run_build`) and the rehearsal
(whose live documents are good) are not re-run; the existing build tests stand for that path.

| # | Criterion |
| --- | --- |
| 27 | A live document that names another device, names none, has neither shape, or does not parse makes `build` record `missed.json` with its reason and time, submit nothing, write no `job_id.txt` or `submission.json`, keep `live-properties.json`, and raise `RefusedError`; the report reads the day "missed". |
| 28 | A day recorded missed is refused by a later `build` that day, before any capture, and nothing is submitted. |
| 29 | Every new line is mutation-checked, each mutant caught (by an assertion where it can be) or shown equivalent; the four hardware test files and the gates pass on the exact pins. |

**Amendment 34 done (2026-11-09).** Plan `a1e1b22a`, code and tests `48718a91`, one test tightened `8341e32d`.

| # | Result | Evidence |
| --- | --- | --- |
| 27 | **Holds.** The four bad documents (another device named, none named, neither shape, qubits that do not parse) each record `missed.json` with the reason and the capture's time, submit nothing, write no `job_id.txt` or `submission.json`, keep `live-properties.json`, and raise `RefusedError`; `_day_status` reads the day "missed". The five tests failed at `6f745934` with `LiveDocumentError` escaping `run_build`, before the code changed. | `test_a_bad_live_document_is_a_missed_morning` |
| 28 | **Holds.** After a bad document, a good one five minutes later that day is refused before any capture (`captures == 0`), and nothing is submitted. | `test_a_day_recorded_missed_is_not_built_again` |
| 29 | **Holds.** 11 mutants of the new lines, all caught: two by an assertion, nine by the crash each mutant makes (a missing name or argument, `rows` unbound, a path multiplied). Gates at `8341e32d`: ruff, `ruff format --check`, `check_ids.py` and `mypy --strict` on 52 files clean, `pytest tests/` 1,383 passed and 2 skipped in 7 min 2 s. | `docs/evidence/hardware-reading-vs-level/missed-live-2026-11-09/` |

The dry run and the rehearsal were not re-run: the dry run never calls `run_build`, and on a good live document
`run_build` runs the same code as before (the new guard finds no `missed.json` and the new `except` is not entered),
which every existing build test still passes.

## Stage 3 plan, 2026-11-09, before the code: amendment 37's three code items

Appended; nothing above is edited. PR #135 merged on 2026-11-09 as `d929424a`, so the pre-registration is on `main`.
This branch, stacked on PR #140, does not carry it, and `main` is not merged in here, because that would put #135's
diff into this stacked PR. Amendment 37 (section 3.12 on `main`) leaves three code items to this PR before the freezing
commit: the first reading table's third row, `c`'s interval, and the control test at the freeze. This section is the
plan; the code follows it.

**The lead's decisions, 2026-11-09, taken before this section was written.**

- The control test is built inside `--mode controls`, as amendment 37 says. That changes
  `scripts/hardware_test_predictors.py`, the file amendment 14 pins at `5c98f264`, and amendment 14 says that moving the
  pin takes another dated amendment. Amendment 37 did not say so. The move is amendment 38, written on `main` after this
  code exists: it names this PR's merge commit as the new pin (given at the freezing commit, as amendment 13 did for PR
  #132) and lists, definition by definition, what changed against `5c98f264`.
- A candidate that fails the test is skipped and the ranking is kept: the median and the order are those proposal D
  gives without the test, and the next qubit in that order takes the place. This reads amendment 37 literally ("The
  next candidate by proposal D's rule takes its place"). The other reading, dropping the qubit before the median as the
  window floor does, can move the median, and the frozen controls sit within a few thousandths of it, so near-tied
  candidates could swap. Read literally, the test can only remove a qubit, never reorder the others.

**1. The third row's text.** `S1_READINGS["A1 and A2 pass, A3 fails"]` becomes amendment 37's sentence, Markdown
backticks dropped: "S1 not supported: the controls disagree in sign, or the run has no control rows. The
discriminating result is reported as specific to the selected qubits, with no claim about the chip." The second
table's fifth row is a row of the table since amendment 37, so its key "neither passes", chosen when it had no name,
becomes the table's own words, "S1 does not pass and Arm B does not", and the comment saying it is not a row goes. No
other row name changes. The hand copies in `tests/test_hardware_report_rule.py` are re-cited to `main` at `d929424a`
and gain that row; `test_a_run_with_no_control_rows_does_not_meet_a3` also checks that the reading names the empty case.

**2. `c`'s 90% interval.** Amendment 37: "`c` is reported with a 90% interval from the same circular 3-day calendar
blocks as A1's and A2's sensitivity (amendment 25), with `c` refitted on each draw and the percentile ends taken." No
interval is given while the calendar is no longer than one block, so not before day 4. A new function in
`scripts/hardware_submit.py` draws exactly as PR #140's `calendar_block_bootstrap` does: the run's whole calendar from
the first day, empty days kept at zero rows, `ceil(n_days / 3)` circular blocks per draw, 10,000 draws, the 5th and 95th
percentiles by NumPy's default. Only the statistic differs: each draw's value is the slope through the origin over the
drawn days' qubit-days. `calendar_block_bootstrap` is not changed. The report's `c_and_s_res` gains `c_interval_90`
(`null` when there is none) and `c_interval_block_days`; `slope_and_spread` and its `c`, `s_res` and `qubit_days` do not
change, and `s_res` stays a point estimate. The seed is the third word of the `SeedSequence` that gives A1's and A2's
(`generate_state(3)`, whose first two words equal `generate_state(2)`'s, checked on 2026-11-09), so A1's and A2's draws
do not move.

**3. The control test at the freeze.** In `--mode controls`, the newest archived file at or before `--at`, the file
`reading` comes from (`_latest_file`), is read again by its path. Amendment 20's own function, `not_operational_qubits`
in PR #140's `scripts/hardware_reading_vs_level.py`, is applied to it: `x` or `sx` `gate_error` at least 1, or absent
from the target's `x`, `sx` or `measure` when the file has a `configuration`, whose target `archived_backend` builds as
the dry run does. When the file has no configuration, the function gets a target that holds every qubit, so only the
`gate_error` rule can fire. `freeze_controls` takes the marked set, asks `propose_controls` (unchanged) for that many
more candidates, and skips the marked ones. `controls.json` gains `not_operational_at_freeze`: the file's path and time,
whether it had a configuration, the qubits marked and the candidates skipped. `load_controls` reads only `controls` and
`requested_controls`, so `--mode submission` is unaffected. The import is made inside the function, because PR #140's
script imports this one at load; PR #140's script is not edited. The test reads the device's status in one file, never
a result.

**What is not re-run, and why.** The rehearsal does not run `--mode controls`, and its checks read only the row names
"too few completed days" and "Arm B inconclusive", which do not change. The dry run takes its `controls.json` from the
committed reference and runs `--mode submission` only (`dry_run.sh`, line 29), so none of the three changes reaches it.
It is still run once (criterion 33), because amendment 38 cites it as the proof that the pinned file's change leaves
submission output alone.

| # | Criterion |
| --- | --- |
| 30 | `S1_READINGS`'s third row is amendment 37's sentence and the second table's fifth row carries the table's name; both hand copies are re-cited to `main` at `d929424a`; a run with no control rows reads the third row, with the words "or the run has no control rows". |
| 31 | With every `x` equal to 1, `c`'s interval equals `calendar_block_bootstrap`'s for the same values, dates, seed and span, to the float; a planted exact slope gives a zero-width interval at that slope; a three-day calendar gives none and a four-day one gives one; no points, or `sum(x^2) = 0`, gives none; A1's and A2's `block3_sensitivity` do not change with the third seed. |
| 32 | A candidate marked in the newest file at or before `--at`, by `x` or by `sx`, is skipped and the next in the unchanged order takes its place; the median and the remaining order do not change; a marker in an older file, or in a file after `--at`, is not read; absence from the target counts only when that file has a configuration; `controls.json` records the file, its time, the configuration flag, the marked qubits and the skipped candidates; with nothing marked, the frozen controls are those of today's code. |
| 33 | Against `5c98f264`, `scripts/hardware_test_predictors.py` differs only on the controls path (expected: `freeze_controls`, `main` and one new function); `collect`, `predictor_rows`, `execution_rows`, `select_balanced`, `load_controls` and `write_outputs` are unchanged; the dry run is 8 of 8 identical. |
| 34 | Every new line is mutation-checked, with predictions written before the run; each mutant is caught (by an assertion where it can be) or shown equivalent; ruff, `ruff format --check`, `check_ids.py`, `mypy --strict` and `pytest tests/` pass on the exact pins. |
| 35 | Amendment 37's last clause: `--mode controls` with this code and with `e639cf86`'s, at the same `--ref` and `--at`, once at the section 3.9 rehearsal's instant (`calibration-data` `7adda803`, `--at 2026-10-28T18:40:46Z`) and once at the archive tip; the predictions below are committed before either run; the record says which controls changed, if any. |

**Predictions for criterion 35, committed before the runs.** Read literally, a marked qubit outside the four chosen
changes nothing, so the four change only if one of them is itself marked in the newest file at or before `--at`. At the
rehearsal's instant both codes are predicted to give 144, 110, 140 and 77 and to differ only in the new
`not_operational_at_freeze` field; the 2026-11-07 preflight, replaying 2026-11-02, marked only qubit 72, which is not one
of them. At the archive tip, both codes are predicted to give the same four, again unless one of them is marked there; a
difference would be the test doing its job, not a failure, and is recorded as found.

**Stage 3 done (2026-11-09): amendment 37's three code items.** Plan `59ba1fd0`; the third row's words and `c`'s
interval `399be046`; the control test `d45edaac`; three tests for paths the first ones left unreached `a9321ed1`; the
mutation script with its predictions `558732f8`, before it ran; the report test given more power `78dbaf78`; the
controls runs' script `b611e312`, before it ran; the results `14fbcf05`. Evidence in
`docs/evidence/hardware-reading-vs-level/stage-3-2026-11-09/`.

| # | Result | Evidence |
| --- | --- | --- |
| 30 | **Holds.** The third row is amendment 37's sentence and the second table's last row carries its name; the hand copies, re-cited to `main` at `d929424a`, equal the code's tables; a run with no control rows (0 rows) reads the third row, with "or the run has no control rows". | `test_the_readings_are_amendment_29s_words`, `test_a_run_with_no_control_rows_does_not_meet_a3` |
| 31 | **Holds.** With every `x` equal to 1 the interval equals `calendar_block_bootstrap`'s to the float, on a 14-day calendar with two empty days; the draws computed in the test match for general `x`; an exact slope gives zero width; three days give none and four give one; no points or `sum(x^2) = 0` give none; a draw with no points is drawn again; the third seed word leaves the first two alone; the report's interval is the function's over its own qubit-days with the third word, and A1's or A2's word would give other ends. | `tests/test_hardware_report_rule.py` |
| 32 | **Holds.** A candidate marked by `x` or by `sx` in the newest file at or before `--at` is skipped and the next in the same order takes its place, with the median unchanged (dropping it before the median would move it, which the test checks); a marker in an older file, after `--at`, or at 0.999 is not read; absence from the target counts only with a configuration (a FakeFez document with qubit 3's `operational` at 0); `controls.json` records the file, its time, the configuration flag, the marked qubits and the skipped candidates; with nothing marked the controls are today's; nothing archived by `--at` refuses with exit 2. | `tests/test_hardware_test_predictors.py` |
| 33 | **Holds** for the comparison: against `5c98f264` only the module docstring (one sentence), `freeze_controls` and `main`'s controls branch differ, and two functions are added (`not_operational_in`, `_not_operational_at_freeze`; the plan expected one); the imports, the `__main__` guard and the other 32 top-level definitions are unchanged, `collect`, `predictor_rows`, `execution_rows`, `select_balanced`, `load_controls`, `write_outputs` and `propose_controls` among them. The dry run from the full clone at `14fbcf05`: 8 of 8 files identical and `compare_dry_run.py` exit 0 (all must-match rows hold), in 29 minutes. | an `ast` comparison of the top-level definitions; `dry-run.*` |
| 34 | **Holds.** Gates at `14fbcf05`: ruff, `ruff format --check`, `check_ids.py` and `mypy --strict` on 52 files clean; `pytest tests/` collected 1,403, 1,401 passed and 2 skipped (the two that need the `T1` library) in 8 min 48 s. Mutation: 42 mutants of the new lines. First run: 37 caught, 5 survived, 2 against the prediction. H15 (A1's seed word for `c`) survived: with four days the draws repeat and every seed gives the same ends, so the report test could not tell the words apart; nine days still could not; the test now uses fourteen and checks the other words give other ends. P19 (`collected.files[-1]` for `_latest_file`) was predicted equivalent and is caught: with nothing archived by `--at` the list is empty and indexing it crashes. Re-run of the 21 report mutants with the stronger test: 20 caught, H02 survives. Four survivors in all, each equivalent as predicted: H02 (no points leave every `sum(x^2)` at 0, and the next guard returns `None`), P11 (an extra qubit in the stand-in target has no gate entry), P14 and P16 (the listing is given the exact path, or the path filter keeps the one file). 38 caught: 28 by an assertion, 9 by a crash, 1 by a timeout (H05: with no `x` the guard's absence draws for ever). | `mutation-first-run.tsv`, `mutation-rerun-H.tsv` |
| 35 | **Holds, as predicted.** With and without the test: at the section 3.9 rehearsal's instant both give 144, 110, 140, 77, identical in every field; the test read `20261028T184046000000Z.json` (with a configuration), marked qubit 72 and skipped nothing. At the archive tip (`60d082b0`, 2026-11-09T12:11:46Z) both give 45, 147, 42, 142; the test read `20261109T114744000000Z.json`, marked 72, 148 and 149 (each by `x` and `sx` `gate_error` 1, all three still in the target) and skipped nothing. | `controls-*.compare.txt`, `controls-*/` |

What the tip run shows beyond the criterion: two more qubits, 148 and 149, carry `ibm_fez`'s dead marker beside 72; and the
four controls at the tip are not section 3.9's (2,817 archived files against 2,398), as expected of a rehearsal that was
never the freeze. One limit, recorded and not changed: without a configuration the newest file has no target, so a qubit
flagged only by `operational = 0` is not marked there; `ibm_fez` marks its dead qubits by `gate_error` 1, which is read
either way.

The rehearsal was not re-run, as the plan says. Owed, each on the lead's word: amendment 38 on `main` (drafted), the push
to PR #142 and its body. Laptop, provisional; Burak's desktop is the source of truth.

**Correction, 2026-11-09, before the push.** The stage 3 plan says the dry run "runs `--mode submission` only
(`dry_run.sh`, line 29)". It does not. Line 29 writes the reference's `controls.json` from the commit's blob, and lines 33
and 34 run PR #140's `python -m scripts.hardware_reading_vs_level`. That script imports from
`scripts/hardware_test_predictors.py` exactly `MIN_WINDOW_DISTINCT`, `Collected`, `PredictorRow`, `collect`,
`execution_rows`, `load_controls`, `predictor_rows` and `select_balanced`, all unchanged against `5c98f264` by the
definition comparison, and none of `freeze_controls`, `not_operational_in`, `_not_operational_at_freeze` or `main`; it
does not import `scripts/hardware_submit.py`. So the plan's conclusion holds for this reason: none of the three changes
reaches the dry run, and its 8 identical files show that those functions write what they wrote. That `--mode submission`
and `--mode execution` themselves are unchanged rests on the definition comparison (`main` differs only in its controls
branch), not on the dry run. Found in review before anything left the laptop.

## After PR #140's merge, 2026-11-20, before the code: main merged in, the reference moved, the band's Arm B coverage

Appended; nothing above is edited. PR #140 merged on 2026-11-20 as `0971c143`, and this PR was retargeted to `main`
the same day on the lead's word. PR #140's record ("Owed elsewhere, not fixed here", 2026-11-16) leaves this PR three
things: merge #140's head, move criteria 1 and 10 from `dry-run-2026-11-05/` to `dry-run-2026-11-16/`, and report the
band's coverage in Arm B, which amendment 26 asks for ("The band is reported in Arm B with its coverage"). This section
is the plan; the code follows it.

**1. The merge.** `main` at `b9fcddea` is merged in by a merge commit (`213edfe3`), not rebased, so the branch's history
and every SHA this record cites stay valid. Its tree is `99126ccc`, the same object `git merge-tree --write-tree` gave
for `b9fcddea` and `bbb209bb` before the merge, with no conflict. Both sides edited
`scripts/hardware_reading_vs_level.py` after `2aea1e18`: this PR in `Job`, `build_job` and the not-operational path,
#140's `a704f063` in `score_arm_b` and the new `score_band`. Read after the merge: `build_job` still predicts every name
in `SOURCES`, `band_lo` and `band_hi` included; `score_arm_b` keeps the five per-source entries this PR's report reads
and adds `band` beside them; `with_execution` adds only `reading_at_execution`. Neither change edits the other's lines.

**2. Criteria 1 and 10 move to the new reference.** The dry run's command does not change: the same `--ref`, `--at`,
`--execution-ref` and controls, as `dry-run-2026-11-16/manifest.json` records them, and that folder's `controls.json`
is byte-identical to `dry-run-2026-11-05/`'s. A copy of `rehearsal-2026-11-08/dry_run.sh` whose reference is
`dry-run-2026-11-16` goes in a new folder, `docs/evidence/hardware-reading-vs-level/merge-2026-11-20/`. Criteria 1 and
10 as written are not edited; criterion 37 restates them against the new reference.

**3. The band's coverage in Arm B.** `_arm_b_report`'s `descriptive` gains `band_coverage`, with three fields:

- `layouts`: the sum over every Arm B job in the report of `score_band`'s `n_predicted`.
- `covered`: the sum of its `n_covered`.
- `share`: `covered / layouts`, or `null` when no layout has a band.

They are read from each job's `band` entry, the one `score_band` wrote into `arm-b.json`, and never recomputed here.
That leaves one definition of a covered layout, #140's: the measured fidelity lies in the closed interval between the
two ends' predicted fidelities, and a layout missing either end has no band. The figures are pooled over layouts, not
averaged over jobs, because jobs keep different numbers of layouts. They are taken over every Arm B job, as the other
descriptive figures are, not only over completed ones.

A job whose `arm-b.json` has no `band` entry was scored before #140's change. It is refused with a `ValueError` naming
the day, never read as zero coverage. Nothing compares the share with 80% or with any other level: Arm B has no nominal
level (#140's record, "Coverage is reported, not judged").

Unchanged: the paired Spearman test, `passes`, `inconclusive` and the band's midpoint ranking. The midpoint is still
computed from `band_lo` and `band_hi`'s `predicted` lists. It equals `score_band`'s midpoint by construction, because
the mean of the two ends does not depend on their order.

The test helper `_arm_b` builds the `band` entry with the real `score_band` whenever both ends are given, so every
existing Arm B test reads the shape `run_score` writes.

**What is re-run, and why.**

- The dry run: the merge brought #140's scoring into this branch, and its reference moved (criterion 37).
- The rehearsal: it is the one end-to-end path through `score` and `report`, and `arm-b.json` now carries the `band`
  entry the report reads (criterion 40).

Both run from the full clone `C:/t1dfull`, one after the other, because the rehearsal peaked at 37.2 of 39.1 GB
committed memory on 2026-11-08.

| # | Criterion |
| --- | --- |
| 36 | The merge commit's tree equals `git merge-tree --write-tree` of `b9fcddea` and `bbb209bb`, with no conflict; `src/` equals `main`'s; none of this PR's commit messages carries a closing keyword. |
| 37 | Criteria 1 and 10 against `dry-run-2026-11-16/`. At the head that carries this section's code, `compare_dry_run.py` exits 0, and the eight files the run writes are byte-identical to the reference's, line endings normalised. The ninth file, `dry-run.log`, is a hand copy of the 2026-11-16 run's log, not an output of the run, so the comparison loop reports it as differing. That is predicted, not a failure. |
| 38 | `band_coverage` behaves as section 3 says. On hand-made jobs with known intervals, `layouts`, `covered` and `share` equal the counts made by hand. A layout missing an end counts in neither. A report with no banded layout gives `share` `null`. A job without `band` is refused, naming its day. The paired test's output is identical with and without the new entry. |
| 39 | Every new line is mutation-checked, with predictions committed before the run. Each mutant is caught (by an assertion where it can be) or shown equivalent, with a reason. |
| 40 | The rehearsal, re-run at the same head into `merge-2026-11-20/` with `rehearsal-2026-11-08/`'s days, archive commit and checker. Every check that held on 2026-11-08 holds, and the day-15 report's `arm_b.descriptive.band_coverage.layouts` equals the sum of `band.n_predicted` over the sealed `arm-b.json` files. |
| 41 | ruff, `ruff format --check`, `check_ids.py`, `mypy --strict` and `pytest tests/` pass on the exact head, with the exact pins and `PYTHONPATH=src`, and the run prints a `superconducted.__file__` inside the head's own tree. |

**Not in this section; each is owed on the lead's word.**

- The push and the PR body.
- Burak's runbook for criterion 9, now against `dry-run-2026-11-16/`, dry-run from GitHub before it is posted.
- The team's rule for a job 14 that cannot be scored on day 15's morning.
- The controls re-run at the freezing ref, after this PR merges.

### Results, 2026-11-20 (laptop, provisional)

Every run was at `20e7345d`, from the exact pins (`C:/t/pin125`). This results commit changes only `docs/`, so its
`scripts/`, `tests/` and `src/` trees are the ones measured. The outputs are in
`docs/evidence/hardware-reading-vs-level/merge-2026-11-20/`.

| # | Result |
| --- | --- |
| 36 | **Holds.** Merge `213edfe3`, parents `bbb209bb` and `b9fcddea`. Its tree is `99126ccc`, the object `git merge-tree --write-tree` gave before the merge, with no conflict. `src/` equals `main`'s. No commit message on `origin/main..HEAD` carries a closing keyword. |
| 37 | **Holds, as predicted.** From the full clone `C:/t1dfull`, the dry run exits 0 in 14 min 28 s (10:37:40 to 10:52:08 UTC). `compare_dry_run.py` exits 0. The eight outputs are byte-identical to `dry-run-2026-11-16/`'s, line endings normalised. `dry-run.log`, the reference's hand copy of its log, is reported as differing. |
| 38 | **Holds.** Four new tests in `tests/test_hardware_submit.py` cover four cases. Two hand-made jobs pool to 4 layouts, 3 covered, a share of 0.75 (the mean of the two jobs' shares would be 0.8333). There is no share without a banded layout, with one job or with none. A job without a `band` entry is refused, naming its day. The decision is identical with every layout covered and with none. The file: 143 passed. |
| 39 | **Holds.** 16 mutants, with predictions committed first (`20e7345d`), run in a `git archive` copy. All 16 are caught, 13 by an assertion and 3 by a crash, each as its comment predicted; none goes against the prediction. |
| 40 | **Holds.** The rehearsal ran from 10:52:10 to 11:07:09, with every stage exiting 0, and the checker reads "all checks pass", the same 66 checks as on 2026-11-08. The interim and day-15 reports both give `band_coverage` 6 layouts, 5 covered, share 0.8333. The one sealed `arm-b.json` (day 3) has `band.n_predicted` 6 and `band.n_covered` 5. Day 15 copies the sealed folder into `jobs/sealed`, and the two copies are byte-identical. These are Aer truths built from the same snapshot, not a figure about the device. |
| 41 | **Holds.** The gates ran in a throwaway worktree with `PYTHONPATH=src`, and `superconducted.__file__` was the worktree's own `src`. ruff, `ruff format --check` and `check_ids.py` are clean, and `mypy --strict` finds no issues in 54 source files. `pytest tests/`: 1,742 passed and 2 skipped (the two that need the `T1` library), in 7 min 47 s. |

**Found while running.** The first attempt of the dry run and the rehearsal stopped at its fetch. The full clone could
not fetch this branch from `C:/t1d`, a worktree of a `blob:none` clone, which cannot serve blobs it never downloaded.
Updating the full clone's refs from GitHub first fixed it. Nothing had run, and nothing in the results comes from that
attempt.

**Not changed by this section.** NC-021: this branch measures 1,742 at `20e7345d`, a branch tip, not a merge commit.
The register is re-measured at this PR's merge under Rule 6. Criterion 9 is still open: it is Burak's desktop run,
against `dry-run-2026-11-16/`, with a runbook dry-run from GitHub before it is posted.

## After Burak's review of `1ec698f8`, 2026-11-23, before the code: day 15 is final, the sealed folder's relations, criterion 9

Appended; nothing above is edited. Written before the code it describes.

### What the review found

@BurakOztekin reviewed `1ec698f8` on his desktop on 2026-11-20 (21:24 UTC) and requested changes for two
defects, and asked for criterion 9's acceptance to be made clear. Both defects were reproduced on the laptop at
`1ec698f8` on 2026-11-23, with the `score` step stubbed to return `EXIT_NOT_YET` and the routine and the report
as the real code:

| Finding | Input | Result at `1ec698f8` |
| --- | --- | --- |
| Day 15 closes on an incomplete result | job 14 and its `T1` check not ready on day 15 | the routine exits 0; the unsealed `report.json` says `complete: true` with no interim note; day 14 appears only as `submitted, not scored` in the day list; no field names the unscored job or the unscored check; on day 16 the routine prints "nothing to do" and runs no step |
| The sealed folder may contain the jobs folder | `--sealed-dir` a parent of `--jobs-dir` | `hardware_daily.main` and `refuse_sealed_inside` both accept it; `unseal` copies the folder into itself (19 nested copies at a recursion limit of 150) |

### Decisions this section implements (the lead, 2026-11-23)

- **Day 15 is final** (option A; Issue #125, comment 7102582590; open to @bengisucvd's objection on power until
  the freezing commit). A job the day-15 routine cannot score counts as a failed day. It is not scored later and
  not added by hand. The same holds for the last job's `T1` check. The pre-registration's paragraph goes in
  under its own amendment number in its own PR; this section does not number it.
- **Criterion 9 across machines is the MUST MATCH tier of `compare_dry_run.py`**, exit 0. Byte identity is asked
  only of two runs on one machine. See "Criterion 9" below.

### Design

**1. The sealed folder and the folders it must stay apart from (F1).** `refuse_sealed_inside` refuses three
relations instead of two: the sealed folder is the other folder, is inside it, or contains it. Inside it, a
commit would publish the scores (the existing reason). Containing the jobs folder, day 15's `unseal` would copy
the sealed folder into its own subfolder. `hardware_daily.main` stops keeping its own copy of the check and
calls `refuse_sealed_inside`, so the routine and both scorers apply one rule. `unseal` also refuses on its own
when its destination lies inside its source, and returns `EXIT_REFUSED`, so the copy cannot recurse even if a
caller skips the entry check.

**2. The report names what closed unscored (F2).** `run_report` gains a top-level `closed_unscored`. While the
run is open it is `null`. Once `complete` is true it is
`{"days": [...], "t1_checks": [...]}`: the ISO dates of days whose main job was submitted and has no outcome
(status `submitted, not scored`), and of days whose `T1` check was submitted and has no outcome. Both lists are
empty when everything was scored. `complete` keeps its meaning: the calendar has passed the last day. The exit
code of a day-15 morning with an unscorable job stays 0: under the rule this is a defined outcome, not a failure
of the routine.

**3. The run is closed by a marker, and nothing is scored after it (F2, F3).** On day 15, after the report and
before `unseal`, the routine writes `closed.json` in the jobs folder:
`{"closed_on": <day 15's date>, "closed_unscored": {"days": [...], "t1_checks": [...]}}`, computed by the
routine from the jobs folder's own markers, not read from the sealed report. The morning's `routine-*.json`
carries the same object. `hardware_submit.py score` and `hardware_t1_check.py score` refuse, before any network,
when the job's parent folder holds `closed.json`. A morning that starts with `closed.json` present does nothing
and exits 0, on any day.

This differs from the plan posted on PR #142 earlier the same day (comment 7111701341), which keyed the refusal
on `jobs/sealed/report.json`. That file exists only if `unseal` succeeded; `closed.json` is written whether or
not it did, needs no clock, and is one rule for both scorers. It also puts the closure and its unscored list on
the data branch as a committed statement.

**4. The mutation script counts only real test failures (F4).** The new script counts a mutant as caught only
when pytest exits 1. Any other non-zero exit is a harness error and fails the script. @BurakOztekin found on
PR #143 that a script may count a broken test run as a kill; `mutate_merge.py`'s `_classify` here has the same
shape (any non-zero exit without an assertion is "caught: crash"). The earlier scripts are dated evidence and
are not edited. Their recorded results are unaffected: of 2026-11-20's 16, 13 are assertions and the 3 crashes
each carry a pytest summary reading "1 failed".

### Criterion 9, as of 2026-11-23

Criterion 9 asks for criteria 1 to 7 to be reproduced on the desktop. For the dry run (criteria 1 and 10), the
test across machines is `compare_dry_run.py` exiting 0, which is its MUST MATCH tier: the selection and circuit
keys of `manifest.json` and the five verdicts under each truth in `criteria.json`. The script's docstring
already places byte identity in a REPORTED tier that "has not been checked across platforms". @BurakOztekin's
run is the first such check: MUST MATCH held, and 6 files were byte-identical where the laptop has 8, the
additional two being `manifest.json` (Python 3.12.3 against 3.12.10) and `criteria.json` (small floating-point
differences). On the laptop the one file of nine that differs between two runs is `dry-run.log`. No tolerance
is introduced, because MUST MATCH compares no floats. The size of the float differences is not measured here;
his two files were asked for on PR #142.

### Acceptance criteria 42 to 48

| # | Criterion |
| --- | --- |
| 42 | `refuse_sealed_inside` refuses each of the three relations (same, inside, contains) against the jobs folder and against the clone, at all three entry points (`hardware_daily.main`, `hardware_submit.py score` and `report`, `hardware_t1_check.py score`), and accepts a sibling folder. `unseal` refuses a destination inside its source and copies nothing. |
| 43 | On day 15 with a job and its `T1` check not ready: the routine exits 0; `closed.json` and the morning's record name that day in `days` and in `t1_checks`; the report, run on the same folders, gives the same two lists with `complete: true`. With everything scored, both lists are empty. Before day 15 the report's `closed_unscored` is `null` and no `closed.json` is written. |
| 44 | With `closed.json` in the jobs folder, `hardware_submit.py score` and `hardware_t1_check.py score` exit `EXIT_REFUSED` before the device or the archive is touched, and a morning on any day runs no step and exits 0. Without it, day 15's own score steps run as before. |
| 45 | The two reproductions above, kept as tests, fail at `1ec698f8` and pass at the head. |
| 46 | Every new line is mutation-checked, with predictions committed before the run. A mutant is caught only by pytest exit 1; a harness error fails the script. Each mutant is caught or shown equivalent, with a reason. |
| 47 | The rehearsal, re-run at the head with `rehearsal-2026-11-08/`'s days, archive commit and checker: every check that held on 2026-11-20 holds; the day-15 report carries `closed_unscored` with two empty lists; `closed.json` exists in the rehearsal's jobs folder. `scripts/hardware_reading_vs_level.py` is unchanged from `1ec698f8`, so criterion 37's dry run is not re-run; that is stated, not measured. |
| 48 | ruff, `ruff format --check`, `check_ids.py`, `mypy --strict` and `pytest tests/` pass on the exact head, with the exact pins and `PYTHONPATH=src`, and the run prints a `superconducted.__file__` inside the head's tree. |

### What this does not do

- It does not write the pre-registration's day-15 paragraph or the `reading_at_execution` paragraph (option 1,
  decided the same day). Those go in their own PR before the freeze.
- It does not edit the dated mutation scripts of earlier stages, or PR #156's.
- It does not measure the power lost when the last batch empties; that question is @bengisucvd's, on #125.
- Criterion 9 itself stays open until the desktop reproduction is repeated at the new head, with a runbook
  pinned to it.

### Results, 2026-11-23 (laptop, provisional)

Head `d62e3a60`: the plan (`50c6aca5`), the code and tests (`c5b9b70f`), the mutation script (`d62e3a60`). The
evidence is in `docs/evidence/hardware-reading-vs-level/day-15-2026-11-23/`. Windows laptop, exact pins,
`PYTHONPATH=src`. The desktop reproduction at this head is owed (criterion 9).

| # | Result |
| --- | --- |
| 42 | **Holds.** `tests/test_hardware_day_15.py`: the three relations are refused by `refuse_sealed_inside` (same, inside, a parent, an ancestor) and a sibling is accepted, including a sibling whose name starts with the other's. `hardware_daily.main` refuses a sealed folder that contains the jobs folder, the clone, or both, and accepts three siblings. `hardware_submit.py score`, `hardware_submit.py report` and `hardware_t1_check.py score` each exit `EXIT_REFUSED` for a sealed folder that contains the jobs folder, with the archive fetch and the device replaced by functions that fail the test if reached. `unseal` returns `EXIT_REFUSED` for the parent layout and for the identical folder, and the tree on disk is unchanged afterwards. |
| 43 | **Holds.** Day 15 with job 14 and its check not ready: the routine exits 0 after `score`, `t1 score` and `report`; `closed.json` is `{"closed_on": "2026-11-24", "closed_unscored": {"days": ["2026-11-23"], "t1_checks": ["2026-11-23"]}}` for a run that starts on 2026-11-10; the morning's record carries the same lists; `run_report` on the same folders gives the same lists with `complete: true`. With everything scored both lists are empty. A failed job and a failed check are outcomes, not unscored. The job and the check are listed separately. On days 1, 7 and 14 there is no `closed.json`, the record has no `closed_unscored` key, and the report's field is `null`. `closed.json` is written even when there is no sealed folder to open. |
| 44 | **Holds.** With `closed.json` present, `hardware_submit.py score` and `hardware_t1_check.py score` exit `EXIT_REFUSED` and say when the run was closed, before the archive fetch or the device is reached. A morning on day 2 or day 15 runs no step and writes no record; day 16 after a real day 15 runs no step, and the late job stays unscored. The existing test of day 15's own steps (`score`, `t1 score`, `report`) is unchanged and passes. |
| 45 | **Holds.** The 27 tests were run against the scripts of `1ec698f8` in a throwaway worktree: 21 fail and 6 pass. The 6 are behaviours that already held there: the same and inside relations, the two sibling cases, a closed morning on day 16 (outside the run), and day 16 doing nothing. At the head all 27 pass. |
| 46 | **Holds.** 27 mutants, predictions committed first (`d62e3a60`), run in a throwaway worktree of that commit. 24 are caught, each by a failing test (pytest exit 1). 3 survive, each predicted to: two drop an equality test that `Path.is_relative_to` already implies (S02, D06), and one drops a sort over days that both callers already pass in ascending order (S13). No harness error, none against its prediction. Output: `mutation.tsv`. |
| 47 | **Holds.** The rehearsal ran at `d62e3a60` from the full clone, 19:42 to 20:04 UTC, every stage exiting 0, and `check_rehearsal.py` reads "all checks pass", the same 66 checks. The day-15 report is `complete: true` with `closed_unscored` two empty lists, and equals 2026-11-20's day-15 report (`merge-2026-11-20/rehearsal-report-day-15.json`) once that one new key is removed. The interim report's `closed_unscored` is `null`. `closed.json` is in the jobs repository's day-15 commit, with `closed_on` 2026-11-16 and two empty lists. `scripts/hardware_reading_vs_level.py` is unchanged from `1ec698f8`, so the dry run of criterion 37 was not re-run; that is a statement about the file, not a measurement. |
| 48 | **Holds.** At `d62e3a60`, clean tree, `superconducted.__file__` inside `C:\t1d\src`: ruff, `ruff format --check` (169 files) and `check_ids.py` are clean, `mypy --strict` finds no issue in 54 files, and `pytest tests/` gives 1769 passed, 2 skipped, in 775 s. That is 27 more than 2026-11-20's 1742 with the same 2 skips. Output: `gates.txt`. |

Three things the numbers do not say:

- **The rehearsal has no unscorable job.** Its day 15 closes with two empty lists, so it shows the closure is
  written and published, not that a late job is handled. The late-job path is covered by the tests of
  criteria 43 and 44, with the `score` step scripted to return `EXIT_NOT_YET`.
- **The rehearsal shared the machine with the full suite**, which is why it took 22 minutes against 15 on
  2026-11-20. Its outputs do not depend on the wall clock.
- **Nothing here ran on the QPU or on a second machine.**

Not done in this section: the pre-registration's two paragraphs; the runbook pinned to the new head; the
power question on Issue #125.

## The same evening, 2026-11-23: a closed run's mornings, second design

Appended; nothing above is edited. Unlike the section above, this one is written after its code: the gap was
found in a review of `c5b9b70f` before anything was pushed, and the code, the tests and this record were
written together.

### What was wrong with the first design

Design item 3 above ends: "A morning that starts with `closed.json` present does nothing and exits 0, on any
day." Two failures hide behind that sentence.

| Case | First design (`c5b9b70f`) | Why it is wrong |
| --- | --- | --- |
| Day 15's unseal, commit or push fails, and the morning is run again | the second pass prints "nothing to do" and exits 0 | `closed.json` is written before those steps, so the failed step is never repeated and the task's last result reads clean. This is the shape of the review's first finding: a clean exit over an incomplete result. |
| `closed.json` is in the jobs folder before day 15 | the morning submits no job and exits 0 | The comment at `ALLOWED` says a morning with no job must be seen by whoever reads the task's last result. |

### Design

With `closed.json` present when a morning starts:

- **Day 15** runs no `score` and no `t1 score` step, because day 15 is final and both scorers would refuse. It
  still runs the report, the unseal and, if asked, the commit and the push. It does not write a new closure: the
  first one stands, and the morning's record repeats its lists. Its exit code follows its steps as on any
  morning, so an unseal that fails again fails the morning again.
- **Days 1 to 14** run nothing and exit 1. No job is built, because with the marker there it could never be
  scored.
- **From day 16** nothing happens and the exit code is 0, as before the marker existed.

### Acceptance criterion 49

| # | Criterion |
| --- | --- |
| 49 | With `closed.json` present: a day-15 morning runs `report` and the unseal and no score step, repeats the commit and the push when asked, leaves `closed.json` byte for byte as it was even when the late day's markers have changed since, and exits non-zero while the unseal still fails. A morning on day 1, 2 or 14 runs no step, writes no record and exits 1. A morning on day 16 runs no step and exits 0. `closed.json` is on disk when `unseal` is called. Each new line is mutation-checked under criterion 46's rule, with predictions committed before the run. |

Criteria 45 to 48 are re-measured at the head that carries this section's code; the results below this section
replace the figures of the table above for those four rows, and the table above stays as the record of
`d62e3a60`.

### What is still not covered

- **A day 15 that never runs closes nothing.** If the laptop is off that morning, no `closed.json` is written,
  day 16 does nothing, and the scores stay sealed. That predates today's changes and is not addressed here.
- **The rule itself is open to objection until the freeze** (Issue #125, comment 7102582590). If it changes to
  "the unseal waits", `closed.json` moves to the day the wait ends and the criteria above are rewritten.

### Results for the second design, 2026-11-23 (laptop, provisional)

Commits: the second design and criterion 49 (`6d9ded33`), its mutation script (`aa4fe26f`), and the script's
correction (`2700a1ad`). The evidence is in
`docs/evidence/hardware-reading-vs-level/day-15-2026-11-23/second-design/`. Windows laptop, exact pins,
`PYTHONPATH=src`. The stages ran one after another, so none shared the machine with another.

Two heads are named below. `2700a1ad` differs from `aa4fe26f` in one file, `mutate_day_15.py`; `scripts/`,
`tests/` and `src/` are the same objects at both. So what was measured at `aa4fe26f` holds at `2700a1ad` by
tree identity, not by a second run.

| # | Measured at | Result |
| --- | --- | --- |
| 45 | `aa4fe26f` | **Holds.** The 32 tests of `tests/test_hardware_day_15.py`, run against the scripts of `1ec698f8` in a throwaway worktree: 26 fail, 6 pass. The 6 are behaviours that already held there (the same and inside relations, the two sibling cases, and the two day-16 cases). At the head all 32 pass. Output: `old-commit.txt`. |
| 46 | `2700a1ad` | **Holds, after a correction to the script.** 33 mutants: 30 caught, 3 survived as predicted (S02, S13, D06, each equivalent for the reason its entry gives), no harness error, none against its prediction. Every catch shows failed tests in its pytest summary. The self-test passes: a module that does not parse is reported as a harness error (pytest exit 2), not as caught. Output: `mutation.tsv`, `mutation.selftest.txt`. |
| 47 | `aa4fe26f` | **Holds.** The rehearsal ran from 20:38 to 21:05 UTC, every stage exiting 0, and `check_rehearsal.py` reads "all checks pass", the same 66 checks. The day-15 report is byte-for-byte the content recorded for `d62e3a60` (`../rehearsal-report-day-15.json`), which equals 2026-11-20's once `closed_unscored` is removed; the interim report's `closed_unscored` is `null`; `closed.json` is in the jobs repository's day-15 commit with two empty lists. The dry run was not re-run: `scripts/hardware_reading_vs_level.py` is unchanged from `1ec698f8`. |
| 48 | `aa4fe26f` | **Holds.** Clean tree, `superconducted.__file__` inside `C:\t1d\src`: ruff, `ruff format --check`, `check_ids.py` and `mypy --strict` are clean, and `pytest tests/` gives 1774 passed, 2 skipped, in 993 s. That is 32 more than 2026-11-20's 1742 with the same 2 skips. `mutate_day_15.py` at `2700a1ad` passes `ruff check` and `ruff format --check` on its own. Output: `gates.txt`. |
| 49 | `aa4fe26f` | **Holds.** Day 15 run again after a failed unseal: only `report` runs, the unseal then succeeds, the exit code is 0, and `closed.json` is as the first pass wrote it although the late day gained a `failed.json` in between. While the unseal still fails the second pass exits 1. With `--commit-data --push-data` the second pass adds, commits and pushes again. A morning on day 1, 2 or 14 with the marker runs no step, writes no record and exits 1. Day 16 with the marker runs no step and exits 0. `closed.json` is on disk when `unseal` is called. Mutants D07 and D14 to D19 cover these lines and are all caught. |

**What the script's correction was.** `aa4fe26f` ran pytest with `-x`. With `-x` a collection error counts toward
the first failure and pytest exits 1, so the rule "caught only when pytest exits 1" let a broken test run pass as
a catch. The self-test added in that same commit showed it on its first run: X00 came back `caught` with pytest
reporting "1 error" (`first-run/mutation.selftest.txt`). Measured on the exact pins: a collection error exits 2
without `-x` and 1 with it. `2700a1ad` drops `-x`. The first run's 33 results were all test failures by their
summaries (`first-run/mutation.tsv`), so no result changed between the two runs; the rule did.

The table of `d62e3a60` above stays as the record of the first design. Its rows 45 to 48 are superseded by
this table; its rows 42 to 44 still describe the head, except the three cases of the first design's
"a morning with the run closed runs no step", which criterion 49 replaces.

Limits, as before: the rehearsal has no unscorable job, so the late-job paths rest on tests with a scripted
`score` step; nothing ran on the QPU or on a second machine; the desktop reproduction at the final head is owed.

## 2026-11-25, before the code: a submit that dies before its job id is written (F6)

Appended; nothing above is edited. Found in the rehearsal of the runbook pinned to `883c061b`, step 11, second
pass (2026-11-24): day 1's `build` step exited `3221225477` (0xC0000005, an access violation) after 23 minutes.
The folder held `submission.json` and no `job_id.txt`, and that `submission.json` has no `t_submit`, so the
process died inside `device.submit` (in a rehearsal, the local Aer run). The cause of the crash is not known and
it was seen once. What it showed is a gap in the record, which this section closes.

### What was wrong

| Where | At `883c061b` | Why it is wrong |
| --- | --- | --- |
| `run_build` | `submission.json` is written before `device.submit`, `job_id.txt` after it | Correct order (criterion of 2026-11-05), but a crash between the two leaves a folder that says "a submit was attempted" and no id. On the device a job tagged `issue-125-job-NN` may exist, run and be paid for. |
| `_day_status` | such a folder reads `"empty"` | the same word as a day with no folder at all; the report hides that a submit was attempted |
| `closed_unscored` | lists only days with `job_id.txt` | day 15 closes the run without naming the day, and the report says `complete: true` |
| `hardware_t1_check.py run_submit` | `t1-sealed.json` before the submit, `t1-job_id.txt` after | the same gap for a `T1` check |

### Design

- `submit_unconfirmed(job_dir)`: `submission.json` exists and `job_id.txt` does not.
  `check_submit_unconfirmed(job_dir)`: `t1-sealed.json` exists and `t1-job_id.txt` does not. Both read markers
  only, never a score.
- `_day_status` returns `"submit unconfirmed"` for such a day. Order: scored, failed, missed, submitted not
  scored, submit unconfirmed, empty.
- `closed_unscored` lists such a day under `days` and such a check under `t1_checks`, beside the ones that have
  an id and no outcome. Its keys do not change, so `closed.json`, the report and the routine's record keep their
  shape; the day list says which of the two a day is.
- No retry and no device query: the morning that crashed already exits non-zero, and looking a job up by its tag
  is the operator's step (the runbook says so). The scorers still score only days with an id.

### Acceptance criteria 50 to 53

| # | Criterion |
| --- | --- |
| 50 | A day folder with `submission.json` and no `job_id.txt` reads `"submit unconfirmed"` in the report; with `job_id.txt` too it reads `"submitted, not scored"`; with `missed.json` too it reads `"missed"`; an empty folder reads `"empty"`. |
| 51 | `closed_unscored` lists that day under `days`, and a check with `t1-sealed.json` and no `t1-job_id.txt` under `t1_checks`; a scored day and a scored check whose folders also hold `submission.json` and `t1-sealed.json` are not listed. A day-15 morning writes them into `closed.json`. |
| 52 | End to end: a `build` whose device raises inside `submit` leaves `submission.json` and no `job_id.txt`, and the report then reads `"submit unconfirmed"` for that day; a `T1` `submit` whose device raises leaves `t1-sealed.json` and no `t1-job_id.txt`, and `closed_unscored` lists the check. |
| 53 | The tests for criteria 50 to 52 fail at `883c061b` where they test new behaviour; every new line is mutation-checked with predictions committed before the run; criteria 45 to 48 are re-measured at the new head (gates, full suite, rehearsal). |

### What this does not do

- It does not explain the crash. Whether it recurs is checked by re-running step 11 alone, on an otherwise idle
  machine (on 2026-11-25 an Android emulator held most of the laptop's memory during a suite run that timed out).
- A native crash ends the process, so no code in this script can run after it; the record is all that can carry it.

## 2026-12-01, before the code: F6's control, main merged in, S07 and S08 retargeted, and criterion 53's runs

Appended; nothing above is edited. The F6 section above has its plan (`6b8fd33f`), its tests (`efe81d87`), its code
(`bc4a34b4`) and one mutation run (`33eeeabb`), and no results. This section states what is left and how each part
will be measured, before any of it runs.

### Where F6 stood on 2026-11-25

- `mutate_f6.py` ran once (`mutate_f6.out.txt`): U01 to U06 killed, U07 survived as predicted (equivalent), and the
  control S00 came back `harness error (pytest exit 4)` against its prediction `harness error (pytest exit 2)`, so
  the script exited 1.
- Not done: the record of which of F6's 8 tests (five functions, one with four cases) fail at `883c061b`. The
  subject of `efe81d87` says "4 of 8", but no output was kept, so the count is measured again below, not inherited.
  Also not done: the re-measures of criteria 45 to 48 that criterion 53 asks for, and a results section.

### The control's exit code, explained before anything changes

Probed on 2026-12-01 in a throwaway worktree of `33eeeabb`, with S00's edit applied (`import no_such_module_f6`
after `import numpy as np` in `scripts/hardware_submit.py`), the exact pins, `-o addopts=`:

| Selection | pytest exit | What pytest printed |
| --- | --- | --- |
| `mutate_f6.py`'s three selections (one file, two node ids) | 4 | `ERROR: found no collectors for ...`, once per node id |
| `tests/test_hardware_day_15.py` alone | 2 | `Interrupted: 1 error during collection` |
| one of the node ids alone | 4 | `found no collectors` |
| the three files as paths, narrowed by `-k` | 2 | `Interrupted: 3 errors during collection` |

A node id whose module cannot be imported is a usage error (exit 4); a file path whose module cannot be imported is
a collection error (exit 2). The prediction "exit 2" was carried over from `mutate_day_15.py`, whose selections are
file paths. The control did what it is there for: a module that does not import was not counted as killed. The
probe is committed beside the script as `control_probe.sh` with its output, so the table can be re-run.

**Decision.** S00's prediction becomes `harness error (pytest exit 4)`, with this reason in its entry, and the
docstring's sentence about exit 2 is corrected. The selection is not changed: taking the two files whole would add
the tests that run Aer, which the script leaves out on purpose. **The corrected prediction is written after the
first run's outcome and after the probe, so it is not a blind prediction**, and the results will say so. The first
run's output, `mutate_f6.out.txt`, is kept as it is; the re-run writes `mutate_f6.run2.out.txt`.

### Main merged in (the lead's decision, 2026-12-01)

`main` @ `95886511` is merged as `6130a92c`: #160, #162 and #164 (`types.py`'s read-only training results, 7 tests,
two NC-021 records). No file is changed on both sides. The reason: every run below and Burak's runbook pin one head,
and that head should be the tree #142 would land. The ruleset does not require an up-to-date branch.

### S07 and S08 retargeted (beyond the list in criterion 53)

At the F6 head, 31 of the 33 mutants of `day-15-2026-11-23/mutate_day_15.py` still occur exactly once in their
files; S07 and S08 occur zero times (counted by loading the script and searching, without running pytest), because
F6 extended the two lines of `closed_unscored` they mutate. Each is retargeted at its extended line with the same
swap of `awaits_score` and `check_awaits_score` and the same prediction, caught by the test whose job is scored and
whose check is not. The script stops at a missing pattern, and the runbook runs it at the new head, so the change is
needed although criterion 53 names criteria 45 to 48 only for gates, suite and rehearsal. Stage 3's script (42
mutants), 2026-11-20's (16) and F6's (8 entries) all occur exactly once at the F6 head.

F6's six new executable lines each have a mutant: `submit_unconfirmed`'s return (U04, U06),
`check_submit_unconfirmed`'s (U05), the closure's day list (U02) and check list (U03), and `_day_status`'s new branch
(U01, U07). No mutant is added. Not mutated on its own: the first operand of `check_submit_unconfirmed`, the file it
keys on, which has no counterpart of U06; that line is checked through U05 and U03.

### What will be measured, at one head

The head is the commit after the two script corrections. Every `.py` file is committed before the first run, and
the results commit after it changes only documents and outputs, so what is measured holds at the final head by tree
identity. Clean clone at `C:\t1d`, made from this repository because the head is not pushed, with `calibration-data`
fetched into it; two venvs outside it, built from the pins: `C:\t1d-env\venv`, and `C:\t1d-env\venv-t1` with
`qiskit-experiments==0.14.2` and the four packages the 2026-11-20 runbook adds. The two `pip freeze` lists are
compared so that no pin moved. Outputs go to `C:\t1d-out` and are copied into `day-15-2026-11-25/`.

| Criterion | Run | Expected |
| --- | --- | --- |
| 50 to 52 | F6's 8 tests at the head | all pass (inside the full suite below) |
| 53, first part | F6's 8 tests from the head against the scripts of `883c061b`, in a throwaway worktree | the tests of new behaviour fail; the count goes in `old-commit.txt` |
| 53, mutation | `mutate_f6.py` | U01 to U06 killed, U07 survives, S00 `harness error (pytest exit 4)`; none against the prediction; exit 0 |
| 46 | `mutate_day_15.py`, then `--selftest` | 30 caught; 3 survive (S02, S13, D06); no harness error; none against the prediction; the self-test passes |
| runbook step 11 | `mutate_stage_3.py`, `mutate_merge.py` | 42: 38 caught, 4 survived, 1 against (P19, recorded 2026-11-09); 16: 16 caught, none against |
| 48 | ruff, `ruff format --check`, `mypy --strict`, `check_ids.py`, `pytest tests/` | clean; `superconducted.__file__` inside `C:\t1d\src`; the count recorded against 1774 plus F6's 8 plus the merge's 7, with the same 2 skips |
| 37 (runbook step 9) | `merge-2026-11-20/dry_run.sh` | `compare_dry_run exit 0`, `8 identical, 1 differ` (`dry-run.log`). `scripts/hardware_reading_vs_level.py` is unchanged since `1ec698f8`, but `src/` changed with the merge, so the dry run is re-run instead of argued |
| 47 (runbook step 10) | `rehearsal-2026-11-08/rehearse_1d.sh`, then `check_rehearsal.py` | every stage exit 0 and `RUN END`; `all checks pass`, same check names and verdicts as `merge-2026-11-20/rehearsal.check.out.txt`; the day-15 report equal to `../rehearsal-report-day-15.json`; `closed.json` with two empty lists |

### A rule for a crash, fixed before the runs

On 2026-12-01, before any of this, a full run of `main`'s suite on this laptop stopped about 4% in with "Windows
fatal exception: access violation" inside Aer's `cpp_execute_circuits` (`harness.py` line 160, in
`test_aer_serialises_once.py::test_the_harness_serialises_once_per_member_and_circuit`), with about 3 GB of 15.6 GB
free. That file then passed 28 runs of 28 on its own, and the next full run passed (1439, none skipped, 291 s). F6's
crash of 2026-11-24 has the same exception code (0xC0000005) during a local Aer run, but no stack was kept then, so
whether the two have one cause is not known. The rule: heavy runs go one at a time on an otherwise idle laptop, with
free memory written at the start; a native crash is recorded with its dump and the run is repeated once; both are
reported; a crash is not a test failure and is not read as one. The 2026-12-01 dump is committed with the results,
with the user-profile part of its paths replaced by `<clone>` and `<python>` (the only edit).

### What this does not do

Nothing runs on the QPU or on the desktop; every figure is laptop and provisional. Burak's run of the runbook pinned
to the new head is criterion 9. The cause of the access violation is not looked for.

### Results, 2026-12-01 (laptop, provisional)

Measured at `609fc67b`, where every `.py` file of this section was already committed. The commit that adds these results
changes only documents and outputs: `scripts/`, `src/` and `tests/` are the objects of `609fc67b`. Clean clone at
`C:\t1d`, import from `C:\t1d\src`; the two venvs' `pip freeze` lists differ only by the five packages the `T1` venv
adds (`pip-freeze.txt`, `pip-freeze-t1.txt`). Times are UTC; the evening of 2026-11-30 UTC is the night of 2026-12-01 in
Istanbul. Outputs are in `docs/evidence/hardware-reading-vs-level/day-15-2026-11-25/`, with the user-profile part of
any path replaced by `<clone>` or `<python>`. Two drivers, `gates.sh` and `old_commit.sh`, were written for these runs
and are committed with the results; they are not part of the measured tree. `gates.sh` ran with one more line than
it is committed with, a removal of the pytest base folder before the suite; it was taken out afterwards because pytest
clears its `--basetemp` folder itself, and nothing in `gates.txt` depends on it.

| # | Result |
| --- | --- |
| 50 to 52 | **Hold.** F6's 8 tests pass at the head, inside the full suite (criterion 48). |
| 53, first part | **Holds.** F6's 8 tests from the head against the scripts of `883c061b`: 4 fail and 4 pass. The 4 that fail test the new behaviour (the folder with no id, the closure naming an unconfirmed day and check, the dying check, the dying build); the 4 that pass are behaviours that already held (the with-id, missed and empty-folder cases, and scored days that keep their submission files). That is the "4 of 8" of `efe81d87`'s subject, now with its output. `old-commit.txt`. |
| 53, the re-measure of 45 to 48 | **Open on its rehearsal clause.** 45 (the day-15 tests pass at the head, inside 48), 46 and 48 are re-measured and hold; 47, the rehearsal, is not measured (below). Criterion 53 as a whole does not hold yet. |
| 53, mutation | **Holds, with the control's prediction written after the first run** (section above). U01 to U06 killed, U07 survived as the predicted equivalent, S00 `harness error (pytest exit 4)`; none against the prediction; the script exits 0, and `scripts/hardware_submit.py` is restored byte for byte. `mutate_f6.run2.out.txt`; the first run's `mutate_f6.out.txt` is kept. |
| 46 | **Holds.** `mutate_day_15.py`, S07 and S08 retargeted: 33 mutants, 30 caught, 3 survived as predicted (S02, S13, D06), no harness error, none against the prediction. S07 is caught by 2 failing tests and S08 by 1. The self-test passes: the module that does not parse is a harness error (pytest exit 2). `mutation-day-15.tsv`, `mutation-day-15.selftest.txt`. |
| runbook step 11 | **As expected.** Stage 3: 42 mutants, 38 caught, 4 survived (H02, P11, P14, P16), 1 against the prediction (P19, as recorded on 2026-11-09). 2026-11-20's: 16 of 16 caught. `mutation-stage-3.tsv`, `mutation-merge.tsv`. |
| 48 | **Holds.** Clean tree before and after; ruff clean; `ruff format --check` 172 files; `mypy --strict` no issue in 54 files; `check_ids.py` clean; `pytest tests/` 1789 passed, 2 skipped (both need `qiskit_experiments`, as before), in 430 s. 1789 is 1774 plus F6's 8 plus the merge's 7. `pytest --collect-only` at the head: 1791 collected, exit 0 (run afterwards, from the working repository, whose `tests/` are the objects of `609fc67b`). Free memory at the start: 1.8 of 15.6 GB. `gates.txt`. |
| 37 | **Holds.** The dry run at `609fc67b`: `dry run exit 0`, `compare_dry_run exit 0` with every MUST MATCH row holding, `8 identical, 1 differ` (`dry-run.log`, as before), 18 minutes, tree clean. `dry-run.status.txt`, `dry-run.compare.txt`. |
| 47 | **Not measured. Three runs; none completed.** Details below. |

**The three rehearsals.** All three at `609fc67b`, from the same clone, with the same command
(`rehearsal-2026-11-08/rehearse_1d.sh`).

| Run | Start | Memory at the start | What happened |
| --- | --- | --- | --- |
| 1 | 2026-11-30 23:02 | 2.7 of 15.6 GB free | The criterion 2 build exits 1: a `git show` of an archive file inside `iter_archive` exits 128, and the same command succeeds when run by hand afterwards. Day 1's `build` and `report` both exit 0xC0000005 within 10 seconds. Day 3's `build` exits 0xC0000005 inside `device.submit`. The checker stops at the missing `sealed.json`. **Not on an idle machine:** in its first minutes this session ran, beside it, three commands of `pytest --collect-only` (six collections, each importing the test modules and so Qiskit and Aer), the first from inside `C:\t1d` itself. None of them printed anything, and their exit codes were not kept. That breaks this section's own rule, and the run's first failures fall in that window. `rehearsal/` |
| 2 | 2026-11-30 23:10 | 2.6 GB free; commit 6.6 of 32.8 GB free | The criterion 2 build exits 0. Day 1's `build` exits 0xC0000005 after 5 minutes. Day 3's `build` exits 1 on a Python `MemoryError` raised inside `device.submit`, where `qiskit_ibm_runtime`'s local service (`fake_provider/local_service.py`, a rehearsal's stand-in for IBM's service) deep-copies the job's circuits (`rehearsal-2/routine-2026-11-04.log`). The checker gives 17 pass and 7 FAIL, all on the missing scores, then stops at a missing `metrics.json`. Beside it, this session only read run 1's files. `rehearsal-2/` |
| 3 | 2026-12-01 03:41 | 4.6 GB free; commit 4.0 of 24.1 GB free | Run after the lead closed the heavy applications: a third run, against this section's own rule of one repeat, on the lead's decision, with run 2's `MemoryError` as the reason. The criterion 2 build ends in a segmentation fault (exit 139) after 5 minutes. Every `build` and `report` step of every morning then exits 0xC0000005 within seconds, day 15's `report` included; day 15's `unseal` exits 0. It started with less commit headroom than run 2 (4.0 of 24.1 GB free against 6.6 of 32.8 GB): closing the applications raised free physical memory, but the system-managed page file had shrunk in between, so this run did not test more memory. Nothing of this session ran beside it; Edge stayed open. `rehearsal-3/` |

**What the failures are not, and what they are.** The code the rehearsal runs is, in every path that holds memory, the
code that passed this rehearsal on this laptop on 2026-11-23 (`aa4fe26f`): F6 changes four marker-reading functions,
and the merge changes `types.py` only. The failures include a process that reads only JSON files (`report`, in runs 1
and 3) and a `git` subprocess. After run 3, 10 fresh processes each imported `scripts.hardware_submit` without a crash.
The suite's crash on `main` (`aer-crash-2026-12-01.txt`) is the `python.exe` crash that Windows' application log
records at 2026-11-30 21:47:31, the second its log stops; within eight seconds the same log records crashes of the
telemetry service (21:47:28) and of the audio device host (21:47:36, in a Realtek module), and one more `python.exe`
crash at 21:46:33 whose process is not identified. No resource-exhaustion event is logged between about 20:15 on
2026-11-30 and 03:50 on 2026-12-01, the span read. Disk space is not short (755 GB free), and the page file is system-managed. Reading: on this
laptop, as it stands after its reset, the rehearsal's heavy build is followed by a burst of native crashes in whatever
starts during it, and one run raised `MemoryError`. Memory pressure is consistent with all of it and is not
established; RAM, drivers and the Windows build (26300) are not checked. No run met the condition "an otherwise idle
laptop": run 1 had this session's collections beside it, and all three had the user's applications open.

**F6 on a real crash.** Runs 1 and 2 are the first time F6's path ran on a process that really died inside
`device.submit`, not on a test's raised exception. In run 1, day 3's folder holds `submission.json` without `t_submit`
and no `job_id.txt`; the interim report reads `submit unconfirmed` for 2026-11-04; day 15's report is complete with
`closed_unscored` `{"days": ["2026-11-04"], "t1_checks": []}`, and `closed.json` and the morning's record carry the same
lists. In run 2 both days are named that way. At `883c061b` such a folder read `empty` and the run closed without
naming it. This is an observation from a failed rehearsal, not a criterion.

**What follows.**

- **Criterion 47 is open at this head.** Burak's run (criterion 9) carries the rehearsal. The runbook compares his
  checker output with the last laptop pass of the same, unchanged checker: `day-15-2026-11-23/second-design/`
  `rehearsal.check.out.txt` (`aa4fe26f`), since there is none at this head.
- **The laptop and the live run.** Criterion 8 puts the 14 mornings on this laptop. Today's crashes hit steps that run
  no simulator. Whether the laptop is fit for the run, or a second machine is named, is the lead's decision before the
  freeze; it is not decided here.
- **F6's operator step is not written anywhere.** The F6 section says that looking a job up by its tag is "the
  operator's step (the runbook says so)". No document in the repository says it: the live run's operator notes do not
  exist yet. It is carried to the freeze, together with the question it opens: what is done with a day whose job did
  run on the device but has no id in the folder. The code scores only days with an id.
- Not done: CI on the new head (the branch is not pushed); Burak's run; a rehearsal on the laptop after a clean
  restart with nothing else open, the condition this section's rule names and no run met.

**Corrections before the push.** This section was first committed in `07567ad5`, whose subject says "criteria 50 to
53 ... hold". Criterion 53 holds in its first part and its mutation; its re-measure of 45 to 48 is open on the
rehearsal, as the table now says. Corrected in the same commit as this paragraph, before the branch was pushed: run 1
was not on an idle machine; run 3 started with less commit headroom, not more; the `MemoryError` was raised in the
runtime's local service, not in Aer itself; and the collected count is added to row 48.

## 2026-12-01, evening: the rehearsal after a restart (run 4)

Appended; nothing above is edited. This is the run the section above lists as not done: "a rehearsal on the laptop
after a clean restart with nothing else open". It was run on the lead's word.

**Conditions.**

- **Boot.** The laptop last booted at 2026-12-01T15:08:41Z. Between the boot and the run, this session ran only
  light commands (`git`, `gh`, reading files); nothing imported Qiskit or Aer.
- **Applications.** Before the start the lead closed Chrome, Edge and WhatsApp. WD Discovery (about 250 MB) and
  Copilot (about 160 MB) stayed running in the background. The Claude app was open, since this session runs in it.
- **Nothing else.** Nothing of this session ran beside the rehearsal.
- **Memory at the start:** 7.5 of 15.6 GB free, commit 24.1 of 34.6 GB free. Runs 1 to 3 started with 2.6 to 4.6 GB
  free, and commit 6.6 and 4.0 GB free for runs 2 and 3.

**The command** was runs 1 to 3's: `rehearsal-2026-11-08/rehearse_1d.sh`, then `check_rehearsal.py`. Both scripts
were copied out of `cfe6353f` before the run, so the clone's checkout could not change a script bash was reading. The
clean clone `C:\t1d` was checked out at `cfe6353f`, the PR's head, whose code equals `609fc67b`'s (no change under
`scripts/`, `src/` or the rehearsal folder between them).

**Result: criterion 47 holds at `cfe6353f` on the laptop (provisional).** Measured against the bar of runbook step 10
(criterion 53's table):

| Part of the bar | Run 4 |
| --- | --- |
| Every stage exits 0, `RUN END` | **Holds.** 18:51:26 to 19:16:20 UTC. The criterion 2 build took 4.6 minutes, day 1's morning 7, day 3's morning 9.2, and the day 3 score 3.9. |
| `all checks pass`, with the same names and verdicts as the last passes | **Holds.** 66 checks, 0 FAIL. Against `day-15-2026-11-23/second-design/rehearsal.check.out.txt` (`aa4fe26f`) and `day-15-2026-11-23/rehearsal.check.out.txt` (`d62e3a60`), every name and verdict is the same. Two details differ: the T1 check's local job id, which is random per run, and the output folder in `report`'s stdout. |
| The day-15 report equals the recorded one | **Holds.** `sealed/report.json` is byte-identical to `day-15-2026-11-23/rehearsal-report-day-15.json`, and to its unsealed copy in `jobs/sealed/`. It is `complete: true`, with `closed_unscored` two empty lists. The interim report's `closed_unscored` is `null`. |
| `closed.json` with two empty lists | **Holds.** It is in the jobs repository's day-15 commit (`data(issue-125): morning of 2026-11-16`), with `closed_on` 2026-11-16. |

- **The clone** stayed clean (no file changed).
- **Windows' logs** hold no Application Error, hang or WER event, and no resource-exhaustion event, from 18:50 to
  19:21 UTC. The only Application Error events since the boot are three at 15:09 to 15:10 UTC, before the run: two
  name `HxTsr.exe`, the mail client's sync process, and the third names no application. Memory at the end: 7.8 GB
  free, commit 24.1 GB free.

**Criterion 53** now holds as a whole, on the laptop: its first part, its mutation, and the re-measure of 45 to 48.
That last part is 45 to 48 from the section above plus this run's 47. Burak's desktop run (criterion 9) remains
the canonical one.

**What this does and does not establish.**

- **The code passes on this laptop.** The rehearsal's code passes when the laptop starts with about 7.5 GB free and
  the heavy applications closed. Runs 1 to 3, all failed, had 2.6 to 4.6 GB free, and the user's applications
  open in all three.
- **The cause is not established.** One pass fits memory pressure as the cause of runs 1 to 3's crashes, and
  does not establish it. RAM, drivers and the Windows build are still not checked.
- **The live mornings.** For the 14 mornings, the observation is this: the morning routine ran clean with the heavy
  applications closed. Whether "close them before 06:45" becomes an operator step, and whether the laptop is fit
  for the run at all (criterion 8), stays the lead's decision before the freeze.

## 2026-12-02, review follow-up: unconfirmed submissions and partial scores

- A main job with `submission.json` but no job id, and a T1 check with `t1-sealed.json` but no id,
  refuse another submission. The operator must investigate the tagged job; the files are not overwritten
  and the script does not query the device or decide whether to retry.
- `report` reads scores only for days with `operations.json`. An interrupted score can leave partial
  files in the sealed folder, but those files do not affect either arm or the final decision. The
  completion marker is written to a temporary file and renamed only after the score is complete;
  an already scored job cannot be scored again over its completed files.
- The new failure-path tests use a scripted device and no hardware. Criterion 9's desktop
  reproduction, the rehearsal and the mutation runs must be repeated at the new code head; earlier
  results do not establish them for these changes.
