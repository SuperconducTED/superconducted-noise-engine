# 2026-12-23: #125, the 14 mornings run on GitHub's runners

**Author:** Mert Efe Şensoy. **Issue:** #125. **Branch:** `mert/issue-125-cloud-mornings`, from `main` @ `fa727925`. This part is committed before any test or code.

## Problem

Burak cannot host the run on his desktop, and Dr. Akba has no machine for it (the lead, 2026-12-23). The laptop slept for three hours the same afternoon. The lead asks for a cloud
machine and points at the IBM key the repository's Actions already hold (`IBM_QUANTUM_TOKEN`, used by the calibration poller).

## What was measured first

`evidence/hardware-reading-vs-level/cloud-mornings-2026-12-23/poll-scheduled-runs.tsv`: the start of all 1,787 scheduled poll runs from 2026-09-11 to 2026-12-23 (four cron entries an
hour; 1,786 succeeded). On how many of 103 mornings did GitHub start at least one run early enough to submit between 03:45 and 04:25 UTC?

| A run may start and wait from | Mornings with none | Worst 14 days |
| --- | ---: | ---: |
| 03:45, no waiting | 90 | 14 |
| 01:45 | 38 | 11 |
| 00:45 | 9 | 6 |
| 22:45 the evening before | 4 | 4 |

The four are all in the last month. Amendment 28 needs 10 completed days of 14, so **the schedule alone cannot carry the run**.

## Options

| Option | For | Against |
| --- | --- | --- |
| Actions, scheduled | nothing to set up | the table above |
| **Actions, 15 runs queued in advance, each behind an environment's wait timer; the schedule and a person as backups** | does not need the scheduler; the key stays where it is; each morning is independent; 4 CPUs and 16 GB; free for a public repository | the runner is new every day, so state must be carried; a public repository, so nothing unsealed may be stored |
| A rented server with cron | an ordinary machine | an account and a card, the key copied onto it, one more machine to look after |
| A run that sleeps and starts the next | no scheduler | a chain breaks once and stays broken; a runner idle all day |

**Chosen: the second.** GitHub's documentation, read 2026-12-23: a wait timer is 1 to 43,200 minutes and is available to public repositories
(https://docs.github.com/en/actions/reference/workflows-and-actions/deployments-and-environments); a run may last 35 days, waiting included, and a job six hours
(https://docs.github.com/en/actions/reference/limits). A rented server stays the fallback if the cloud rehearsal fails.

## Design

**The run's code does not change.** `scripts/hardware_daily.py` already runs on Linux: Burak's rehearsal of 2026-12-02 was under WSL2. A new `scripts/hardware_cloud.py` wraps one morning, and
`.github/workflows/hardware-125.yml` starts it.

1. **Three ways to start, one morning.** The queued run for the day, due at 02:45 UTC; backup schedule entries through the night; and a person pressing "Run workflow". Whoever comes first
   does the morning. A run started early waits for 03:45.
2. **At most one submission a day.** Runs share one concurrency group. Before the routine starts, the morning is *claimed*: a file for the day is pushed to `data/hardware-125`, and a run that
   finds the claim, or whose push is refused, does nothing. A morning that dies after its claim is not tried again, as amendment 18 says of any failed morning. A run that dies before its
   claim (a failed install, no network) leaves the morning to the next one.
3. **The job id is pushed as soon as it exists**, while the routine is still scoring, so a runner that dies later does not take it along.
4. **The sealed folder is carried encrypted.** Scores must stay unread until day 15 (amendment 27), and the branch is public. After each morning the folder is packed, encrypted with a key that only
   the repository's secrets hold (`H125_SEAL_KEY`), and committed; the next morning restores it. If it cannot be restored, nothing is submitted over it: the morning fails before its claim.
5. **The frozen commit is what runs.** The runner checks out the commit in the repository variable `H125_FREEZE`, and `check_frozen` tests it as on any machine. With the variable unset, nothing runs.
6. **Rehearsal in the cloud**, on a push to `rehearse-125/**`: archived mornings on Aer, no key, its data on a throwaway repository inside the runner.

## Owed to the pre-registration, before the freeze

Amendment 44 (the freeze kit) names a desktop. It becomes: the machine is a GitHub-hosted Linux runner, a new one each morning; the claim; the encrypted sealed folder on the data branch, which amendment 27's "only job
ids and that operational summary" does not mention.

## Predictions

1. The tests cannot be collected before the script exists.
2. With a scripted routine and a real bare repository: two runs for one day make one submission; a claim that is refused submits nothing; a sealed folder comes back byte for byte the next morning; with a wrong key nothing is claimed; no
   file on the branch but the encrypted one carries a score.
3. A rehearsal of days 1, 3 and 15 through the wrapper on this laptop passes the committed checker's rules on sealing.
4. In the cloud: the same rehearsal passes, and a morning's build ends within 20 minutes of its start.

## Changed after a review of the plan, before any test or code

- **The timers are tested first.** Nothing has measured whether they release on time. A small workflow on `rehearse-125/timer-test` uses three test environments: 20 minutes, 3 hours, and until
  02:45 UTC. If they release late, the design changes. The timer belongs to the environment, so 15 mornings need 15 environments, each set just before its run is queued.
- **No concurrency group.** By default a newer pending run cancels an older one in the same group, so the queued mornings could cancel each other. The claim's push is the lock.
- **The claim** carries the run's id and stands outside the day folders. After a push that failed or timed out, the branch is fetched: ours, go on; another's, stop; none, try again. It is taken last, after the
  installs, the guard and a read of the account.
- **Day 15 has no claim that stops a second run.** The routine is built to repeat that day, and a crash must not leave the run unclosed.
- **The wrapper owns every git step** and runs the routine without `--commit-data`. It pushes when `submission.json` appears, which the operator's look-up needs, pushes the whole day folder when `job_id.txt` appears, which
  the next runner needs to score, and always pushes at the end.
- **A failed restore of the sealed folder does not stop a submission**, because `build` does not read it. Point 4's last sentence is withdrawn. One bundle is written per morning and never overwritten, with authenticated encryption;
  a bundle that cannot be read turns the run red.
- **Dates and limits.** A run that starts at 23:45 UTC is for the next day; the wrapper does the long wait, because the routine waits at most 15 minutes. A job lasts six hours, so backups start no earlier than 23:45 UTC. A run that
  starts late with no claim still runs the routine, which records the missed day and scores the earlier ones.
- **The wrapper runs from `main`**, beside the frozen checkout, so it can be repaired without a new freeze. It decides nothing that the pre-registration fixes.
- The rehearsal job is given no secret, and the key's file is written outside both checkouts.
- More tests: a push that landed but timed out; a runner that dies after `submission.json` and one that dies after `job_id.txt`, each followed by a new runner the next day; day 15 twice; a start before midnight UTC; an unreadable bundle.

## Changed again: Cloudflare instead of GitHub's timers (the lead, 2026-12-23), before any test or code

The lead does not want the mornings to depend on GitHub's scheduler and names Cloudflare. **The wait-timer design is withdrawn.** Its test was never pushed and no environment was created. What was found:

- The skipping is in GitHub's scheduler. Of the 1,787 scheduled poll runs that did start, 1,786 succeeded. All 28 runs in this repository that were started by a request (`workflow_dispatch`) began: median 4 s after the request,
  longest 204 s (`dispatched-start-delay.tsv`). None of the 28 is evidence about 03:45 UTC in particular.
- GitHub's documentation says scheduled runs can be delayed or dropped under load; its `workflow_dispatch` section says nothing of the kind.
- Cloudflare's own scheduler: a cron trigger runs on UTC, and a Durable Object's alarm has "guaranteed at-least-once execution" (https://developers.cloudflare.com/durable-objects/api/alarms/). Neither page promises punctuality.

| | A. Cloudflare is the clock, GitHub's machine does the work | B. Cloudflare does everything, in a container |
| --- | --- | --- |
| Skipped schedules | gone: the run is requested, and requested again if the morning is not claimed | gone |
| IBM key | stays in the repository's secrets | typed again into Cloudflare; GitHub does not show a stored value |
| Other key | a GitHub token that can start workflows, held by Cloudflare | a GitHub token that can write to the repository, held by Cloudflare |
| Cost | free plan | 5 USD a month, plus about 1 to 2 USD of use for 15 mornings of 20 minutes on 4 vCPU and 12 GiB (estimate) |
| To build | a small Worker, the workflow, the wrapper | a Worker, a container image, the wrapper; no Docker on the lead's laptop |
| Stops in the middle | not seen in 1,787 short runs | "does not guarantee that any container instance will run for a set period" (Cloudflare's containers FAQ) |

**Recommended: A.** It removes the fault that was measured, with the least that is new. B is the fallback, or the lead's choice. `scripts/hardware_cloud.py` (the claim, the encrypted sealed folder, the early pushes, day 15
repeatable) is the same for both, because it is an ordinary Linux process.

Under A, Cloudflare asks for the run at 03:15 UTC and looks again at 03:30, 03:46, 04:00 and 04:15: if the day has no claim on `data/hardware-125`, it asks again. The wrapper waits for 03:45. A second run finds the claim and does nothing. The
schedule in GitHub is not used, and a person can still press the button.

Not yet verified: the permission name a fine-grained GitHub token needs for the request, and the run on Cloudflare itself, which needs the lead's account.

## Final design: Cloudflare is the clock (the lead, 2026-12-23), before any test or code

| Part | File | What it does |
| --- | --- | --- |
| The clock | `cloudflare/h125-clock/` | a Worker on cron triggers. On the run's days it asks GitHub for the morning, unless `data/hardware-125` already shows it as claimed |
| The start | `.github/workflows/hardware-125.yml` | `workflow_dispatch` only, no `schedule`. Prepares two environments and three checkouts (wrapper from `main`, the frozen commit, the data branch) and runs the wrapper. A push to `rehearse-125/**` runs the rehearsal instead, with no secret |
| The morning | `scripts/hardware_cloud.py` | claims the day, runs the frozen commit's own `hardware_daily.py`, carries its state |

**The clock.** Requests at 03:15, 03:30, 03:46, 04:00, 04:15 and 06:00 UTC. The first is early because a new machine needs minutes to install. The one at 06:00 is after the window: it cannot submit, but a morning nobody claimed is then
recorded as missed and earlier jobs are scored. If GitHub's answer about the claim is unclear, the clock asks for the run: an extra run finds the claim and stops, a missing one loses a day.

**The wrapper, in order.**

1. The day is the UTC date. Outside days 1 to 15 it does nothing. More than 75 minutes before 03:45 it refuses, without a claim.
2. A check that costs nothing and claims nothing: the freeze guard, and the device's status with the key. If it fails, the day stays free for the next request.
3. It waits for 03:45, and only then claims: `claims/<day>.json`, committed and pushed. A push is accepted from one run only. After a push that failed, the branch is fetched: our run's claim, go on; another's, stop with success; none, try again.
   Run and attempt are both in the claim, so GitHub's "re-run" of a dead morning is another run.
4. Day 15 may be claimed again when the last claim is two hours old, because the routine is built to repeat that day. The workflow's time limit is two hours too, so two never work at once.
5. The sealed folder is restored from the encrypted bundles. One that cannot be read makes the run end red, and does not stop the submission.
6. The frozen routine runs without `--commit-data`. Meanwhile today's folder, and only that, is pushed when `submission.json` appears and again when `job_id.txt` does.
7. At the end one commit carries everything together: the day's outputs, the `operations.json` of the jobs scored, and the new bundle. So no job can look scored on the branch while its scores are lost. Before day 15 the commit is refused
   if the unsealed folder is in it.
8. Exit 0 only if the routine, every bundle and every push were good.

**Encryption.** Fernet from `cryptography` (AES-128-CBC with HMAC-SHA256), which `qiskit-ibm-runtime` already brings. Each morning's bundle holds the whole sealed folder and is never overwritten, so one damaged bundle is covered by the next.
The key file for IBM is written outside every checkout and removed at the end; the routine is started without either secret in its environment.

**Not covered.** A machine that dies between the claim and `submission.json` loses that day, as on any machine. One that dies between `submission.json` and `job_id.txt` leaves the operator's look-up (amendment 41, PR #173).

### Predictions, replacing the earlier four

1. `tests/test_hardware_cloud.py` and the clock's tests fail before the code exists.
2. With a stand-in routine and a real bare repository every rule above holds, including: two runs for one day make one submission; a push that landed but reported failure is recognised as ours; a runner dead after `submission.json` or after
   `job_id.txt` is followed by a clean next morning; no file on the branch before day 15 carries a planted score in the clear.
3. The real routine of `fc31b7c0`, on Aer, for days 1, 3 and 15, each morning on a **new** set of folders with only the branch carried over, gives the same scores and report as the committed rehearsal on one machine.
4. On GitHub's machine the same rehearsal passes and day 1's build ends within 20 minutes.

## Changed after a review of the code (`397c104a`)

- **The check before the claim had never run.** It was a string started in another process and rehearsals skip it. It is now `scripts/hardware_cloud_check.py`, tested against a real git freeze and a fake IBM service, and it reads the first day
  from the document's header only.
- **The account can be checked before the freeze.** Mode `check` runs without `H125_FREEZE` and reports the device, a live capture, a past-time read and the QPU time left (366 s needed), the seal key and a dry push.
- A day's second bundle was read before its first, because of how the names sort. They are read by day and number.
- The workflow refuses a frozen commit that does not hold exactly one freeze folder.
- **Open:** each morning installs its packages anew and `requirements.txt` pins the direct ones only. The rehearsal on GitHub prints both environments in full; those lists are to be committed and every morning installed from them.

## Proposed amendment for the freeze, to replace the desktop text (the lead decides; not in force)

> **The machine.** Every morning runs on a new GitHub-hosted Linux runner. What builds, submits, scores and reports is the frozen commit's code, with the package versions listed in the freezing commit. The workflow and the wrapper that start it come
> from `main` on that day; they decide nothing fixed here, and any change to them during the run is recorded with its date and reason. A Cloudflare Worker asks for the run; a person may ask as well. The first
> run to push the day's claim to `data/hardware-125` does the morning and any other run stops, so the routine's submission step runs at most once a day. A morning that fails after its claim is a failed day in amendment 18's sense and is not run again. Day 15,
> which submits nothing, may be repeated.
>
> **The sealed folder.** Besides what amendment 27 names, the data branch receives, each morning, the sealed folder in encrypted form. The key is a secret of the repository. It is not printed or used before day 15 except by the morning's own run. Anyone who can change
> the repository's workflows could read it, so until day 15 the seal rests on the team's agreement as well as on the encryption.

## Rehearsal 1 failed, and why (laptop, at `397c104a`)

Days 1 and "1 again" were good. Day 3 submitted its job and then refused to score day 1's: `sealed.json no longer matches the hash written at submission`. The file day 1 wrote and the file in git are the same (`8c32fa78...`); the clone of day 3 had 6,400
carriage returns added, by the `core.autocrlf=true` of Git for Windows. GitHub's Linux machines do not set it, so this would probably not have happened there. It must not depend on that: the first claim now commits a `.gitattributes` with
`* -text`, and the tests clone with the Windows setting on every platform. Prediction 3 did not hold on the first run; rehearsal 2 repeats it.

## Results on the laptop, 2026-12-23 (provisional)

| # | Prediction | Outcome |
| --- | --- | --- |
| 1 | the tests fail before the code | held |
| 2 | every rule holds with a stand-in routine and a real bare repository | held at the end; two faults were found on the way: the order of a day's bundles (review) and the line ends (rehearsal 1) |
| 3 | days 1, 3 and 15 on new folders give the scores and report of one machine | did not hold in rehearsal 1, held in rehearsal 2 at `75f2ff11` (`rehearsal-2/check.out.txt`). The reference is the run of 2026-12-06 at `a4c6cc5c`, its report made again with `fc31b7c0`'s code |
| 4 | the same on GitHub's machine, day 1's build within 20 minutes | see the next section |

Planted faults: 26 of 26 killed, as predicted (`mutate.out.txt`, at `1abfea1b`, before the line-end rule). Full suite at `554ae3a5`: 2,641 passed, 2 skipped, 1 warning, in two halves; 48 of the 2,643 are new.

## Results on GitHub's machine, 2026-12-23

[Run 51385400557](https://github.com/SuperconducTED/superconducted-noise-engine/actions/runs/51385400557) at `75f2ff11`, a push to `rehearse-125/cloud-mornings`, the routine at `fc31b7c0`: every check held (`github-run-51385400557/output.txt`). **Prediction 4 held.**

| Part | GitHub | Laptop, rehearsal 2 |
| --- | ---: | ---: |
| both environments installed | 38 s | |
| day 1, build, submit and the `T1` check | 3 min 37 s | 10 min 28 s |
| day 3, both arms, day 1 scored | 4 min 24 s | 15 min 42 s |
| day 15, day 3 scored, the report, the seal opened | 1 min 13 s | 7 min 26 s |

That run did not compare the scores with the run on one machine. The expected ones are now in `one-machine/` and the rehearsal compares them, to one part in 1e9; **on GitHub this comparison has not run yet.**

**Package versions.** The run printed both environments. They are now `scripts/hardware_cloud_lock/` and every morning installs exactly that list or stops before its claim. A test found that the list lacked `pyarrow`, because the rehearsed commit is older
than that requirement; it is added. The Python version is held to 3.12.16. **The locked install has not run on GitHub yet either.**

**Added after a second review:** the operator's check fetches the archive as a real morning does, which no rehearsal does, and shows only the field names of an unexpected usage answer, because this repository's logs are public. The proposed amendment
above said that everything is the frozen commit's code, and "one job a day", which days 1 and 14 with their `T1` job are not; both are corrected.

**Second run on GitHub**, [51397927461](https://github.com/SuperconducTED/superconducted-noise-engine/actions/runs/51397927461) at `1bc885ec`: the locked install and the score comparison, both named above as not yet run there, now have. Both environments equal their lists; the
scores of days 1 and 3 and the report equal the run on one machine to one part in 1e9; every other check held (`github-run-51397927461/output.txt`). Day 1 took 4 min 23 s, day 3 5 min 17 s, day 15 1 min 26 s.

## What Changed

| File | Change |
| --- | --- |
| `scripts/hardware_cloud.py` | the wrapper: claim, sealed bundles, early pushes, the frozen routine |
| `scripts/hardware_cloud_check.py` | the check before a claim, and the operator's fuller check |
| `scripts/hardware_cloud_install.sh`, `scripts/hardware_cloud_lock/` | the two environments, every package pinned |
| `.github/workflows/hardware-125.yml` | the morning and the check by request; the rehearsal on `rehearse-125/**` |
| `cloudflare/h125-clock/` | the Worker, its tests, the lead's setup steps |
| `tests/test_hardware_cloud.py`, `_check.py`, `_clock.py` | 52 tests |
| `docs/evidence/hardware-reading-vs-level/cloud-mornings-2026-12-23/` | GitHub's schedule history, both rehearsals, the planted faults |

## Mathematical / Statistical Details

None changes: the frozen routine computes everything. The schedule table counts, for each of 103 mornings, the scheduled runs that started between the given time and 04:25 UTC.

## Not checked

- Anything on Cloudflare, and anything with the IBM key or on the device.
- A real morning's wait for 03:45 on a runner, and a push to this repository's own data branch, which does not exist yet.
- Whether Cloudflare asks on time. The README's trial measures it before the freeze.

## Related Docs

Pre-registration amendments 18, 27, 28, 39 and 41; PR #177 (the desktop runbook, superseded if this is adopted); PRs #165, #169, #173; Issue #125.
