# The clock of the #125 run

A Cloudflare Worker that asks GitHub for each morning's run (`.github/workflows/hardware-125.yml`). It computes nothing and never sees the IBM key. Plan and reasons:
`docs/implementations/2026-12-23-issue-125-cloud-mornings.md`.

| UTC | Istanbul | Why |
| --- | --- | --- |
| 03:15 | 06:15 | the morning's run: installs, then waits for 06:45 |
| 03:30, 03:46, 04:00, 04:15 | 06:30 to 07:15 | asked again unless the day is claimed |
| 06:00 | 09:00 | records a morning nobody claimed; repeats day 15 if the run was not closed |

## Set up, once (the account's owner; about 15 minutes)

**1. A GitHub token for the clock.** GitHub, Settings, Developer settings, Fine-grained tokens. Resource owner: SuperconducTED. Only this repository. Permissions: **Actions: read and write** and **Contents: read**, nothing else. Expiry: after
12 January 2027. If the organization asks for approval, the token does not work until an owner approves it.

**2. The key that encrypts the scores.** In PowerShell, with the project's Python:

    python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"

Save it in a password manager first, because GitHub never shows it again and without it the scores of a morning cannot be opened by the next. Then add it as the repository secret `H125_SEAL_KEY`.

**3. The Worker.** In this folder:

    npx wrangler login
    npx wrangler deploy
    npx wrangler secret put GITHUB_TOKEN

The last one asks for the token of step 1; type it there, never in a file or a chat.

**4. Two repository variables**, after the freeze only: `H125_FREEZE` (the frozen commit, 40 characters) and `H125_FIRST_DAY`. While they are unset, a request starts a run that does nothing.

## Trial before the freeze

Because an unset `H125_FREEZE` makes every run empty, the clock can be tried on real mornings: set `FIRST_DAY` in `wrangler.toml` to the next day and deploy. Each of the six requests should then show as a skipped run on GitHub, within
minutes of its time. **Set `FIRST_DAY` back to the run's first day and deploy again** before the freeze. A changed schedule may take 15 minutes to reach every machine.

## Look, and stop

The Worker's page on Cloudflare, Settings, Trigger Events, lists the last 100 requests. `npx wrangler delete` ends it; do that, and delete the GitHub token, after day 15.

A person can always press "Run workflow" on the workflow's page with mode `morning`: a claimed day is not run twice.

## Tests

    node --test test/clock.test.js
