# A check for Rule 4: which registered numbers are past 90 days (Issue #153)

**Date:** 2026-12-23. **Author:** Mert Efe Şensoy. **Issue:** #153, opened by Bengisu from #92 section 5. **Branch:** `mert/issue-153-stale-claims`, on
PR #176's branch, because the overdue rows NC-020 and NC-022 stand beside the NC-021 row that PR edits.

This part, down to "Predictions", is committed before any test or code.

## Problem

Rule 4 of `docs/numerical-claims.md` says a row not re-verified within 90 days carries a `STALE` flag. Nothing checks it. On `main` @ `fa727925`, on
2026-12-23, 46 of 91 active rows are past 90 days: 20 carry a dated Rule 7 line, 26 do not, and no row carries a flag. The article will quote these numbers.

## Answers to the issue's five questions

1. **Fail or warn.** Both, split by cause. **The calendar only warns:** a date passing must never turn a pull request red that did not touch the row. **An
   edit can fail:** the check exits 1 for S1 to S5 below, and none of them can begin to hold for a row nobody edited.
2. **Rule 7 anchors.** Exempt by the explicit marker `**Rule 7, YYYY-MM-DD` in Notes, the form #92 gave 35 rows, and by nothing else. The 17 rows that state
   the rule in their own words (NC-077 to NC-086, NC-088 to NC-094) were found to meet clauses (a) to (c) in
   `2026-11-14-issue-92-rows.md`; each gets the marker appended. Rule 7's text says they "are not edited", so a dated note there says why this
   one addition was made.
3. **`Last verified`.** The latest valid ISO date in the cell. Cells split on an unescaped `|`, as GitHub splits them, **even inside backticks**. So NC-069 (`\|`)
   is well formed, and NC-089 and NC-093 (bare `|d|` in code) are broken on GitHub too: their pipes are escaped here.
4. **Who writes the flag.** A person, in a pull request. The check says where one is missing. The written form is `**STALE**` in Notes.
5. **Clock.** `--today`, by default the UTC date. No test reads the real register against the real date.

## The check: `scripts/check_stale_claims.py`

A row is **overdue** when today minus its latest `Last verified` date is more than 90 days and it has no Rule 7 marker. Overdue rows with no flag are listed, with one
GitHub warning naming them all (GitHub shows at most ten warnings a step), and the exit code stays 0.

| Code | Exit 1 when | Why it is an edit's fault |
| --- | --- | --- |
| S1 | an active row does not have six cells | only an edit changes the cells |
| S2 | `Last verified` holds no valid ISO date | the same |
| S3 | the date is more than one day after today | time can only cure it; one day allows for UTC against Istanbul |
| S4 | a `**STALE**` flag stands on a row that is not overdue | rows only grow older, so an unedited one cannot stop being overdue |
| S5 | with `--base`, a row that differs from the base file is overdue and has no flag | Rule 4: whoever touches the claim re-verifies it |

In CI the base is the first parent of the commit under test: for a pull request that is the target branch as merged, for a push to `main` the previous
`main`. The checkout needs `fetch-depth: 2` for it.

## The rows

Each of the 26 overdue rows is checked against its source. A row whose value still holds gets today's date. One whose source has moved is corrected with
its date (Rules 3 and 6). One that cannot be checked here gets the flag. Rows that cross by mid-January and are cheap to check are done too.

| Row | Found before any edit |
| --- | --- |
| NC-005 | 15 tests at `927a87ed`; the file now collects 25 |
| NC-017 | 8 issues at `bedb10ba`; `c85fcc00` added four, so the row needs its commit |
| NC-008 | `:37` is one of four hourly entries since `5fb38f54` (2026-09-10) |
| NC-010 | 24 a day followed from one poll an hour, which ended with `5fb38f54` |
| NC-055 | a laptop timing whose desktop record is owed: the flag, not a new laptop run |

## Alternatives rejected

- **Failing on every overdue row:** breaks unrelated pull requests on day 91, this week the ones the hardware test waits for.
- **A scheduled workflow writing to a tracking issue:** a second writer to maintain, for a list the CI log already shows.
- **Computing staleness and dropping the flag:** a reader of the file would no longer see it.
- **Exempting any mention of "Rule 7":** prose about the rule would then exempt a row that does not meet it.

## Predictions

1. The tests cannot be collected before the script exists.
2. At `667972c5` on 2026-11-14: 91 rows, 18 overdue. At `6994b406` the same day: 90 rows, 16 overdue. These are the issue's own figures.
3. At `fa727925` on 2026-12-23: 26 overdue, 20 past 90 days but exempt, exit 1, with S1 on NC-089 and NC-093 only.
4. After the row edits: no overdue row without a flag, exit 0, and one flag (NC-055).
5. With `--base` at `main`, none of the open pull requests' own register edits raises S5.
6. Every mutant is killed, apart from any the mutation script itself predicts to survive.
