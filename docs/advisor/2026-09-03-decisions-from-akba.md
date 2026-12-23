# Decisions from Dr. Akba

The single location where an advisor decision is recorded. Every phase-3 ticket cites
this path; none proposes another (Issue #56 FR-12).

Dr. Fırat Akba has no GitHub account and is not a repository collaborator (#25's
2026-08-28 comment). His sign-off cannot be a review request and must not be written as
one. It is obtained out of band via @mertefesensoy and recorded here.

> **NOTE · This file is append-only.** One dated entry per decision, appended below the
> previous. Nothing above a new entry is edited. A decision that has not been answered by
> its decision-by date is recorded as outstanding with the date it was asked, because a
> recorded gap is a record and a silence is not.

> **NOTE · Two tickets claim this file.** Issue #56 (FR-12) and Issue #84 (§5) both own
> creating it. Issue #56 created it on 2026-09-09. Issue #84 appends its ADR-027 entries
> below rather than re-creating the file. `scripts/check_ids.py` checks identifiers, not
> file creation, so it would not have caught a double create.

---

## Starting position, as of 2026-09-09

This is a verified fact, not an estimate.

**None of the ten questions in `docs/advisor/2026-05-25-questions-for-akba.md` has a
recorded answer anywhere in this repository or on GitHub.** The advisor loop has never
closed once in this project.

The only recorded advisor inputs on `main` are:

| Input | Where |
| --- | --- |
| "Advisor sign-off obtained" | `docs/decisions.md`, ADR-001 |
| The April-2026 tanh membership-function recommendation | Issue #2's body; `docs/decisions.md` ADR-006 and ADR-019 Context |

Nothing else. Every other statement about what the advisor thinks is inference.

---

## Outstanding items

The 2026-09-09 batch (`docs/advisor/2026-09-09-akba-brief/`) is the single message that
carries these. It was batched deliberately: thirteen separate asks to someone with no
GitHub account is how the 2026-05-25 set went unanswered for three months.

Items are triaged. **Ask** means the answer is his to give and we cannot get it by
measuring. **Ratify** means we have measured or will measure it and need his confirmation,
not his design. **Withdrawn** means Issue #56 listed it and this record removes it from the
ask, with the reason stated, because sending a question we can settle ourselves wastes the
one advisor channel this project has.

| # | Item | Class | Decision-by | Status |
| --- | --- | --- | --- | --- |
| 1 | ADR-027 target, decisions D1, D3, D4 (Issue #57 / #84) | Ratify | 2026-09-16 | Outstanding |
| 1b | ADR-027 decision D2 (where gate lengths are parsed) | Withdrawn | n/a | Internal ownership question between @mertefesensoy and @BahaJarad. Not an architectural decision. |
| 2 | ADR-025 `duplicate-partial` amendment (owed on PR #55) | Ask | 2026-09-16 | Outstanding |
| 3 | ADR-009, T1 vs Interval Type-2 | Ask (scope) + Ratify (evidence) | 2026-09-23 | Outstanding, evidence pending #60 / #62 |
| 4 | ADR-011, Nie-Tan vs Karnik-Mendel | Ratify | 2026-09-23 | Outstanding, measurement pending #61 |
| 5 | ADR-014 status flip, Deferred to Accepted | Ratify | 2026-09-30 | Outstanding, pending #60 |
| 6 | ADR-015, ensemble sampling mechanism | Ask | 2026-09-23 | Outstanding |
| 7 | ADR-016, interval aggregation semantics | Ask | 2026-09-30 | Outstanding, pending #64 |
| 8 | ADR-019 closure, ablation winner | Ratify | 2026-09-23 | Outstanding, measurement pending #62 |
| 9 | ADR-013 revisit, richer feature extractors | Withdrawn | n/a | Deferred by its own text until the floor is met; NC-025 records 504 distinct states against a floor this phase re-derives. Nothing to decide yet. |
| 10 | `interfaces.py` `TSKTrainer` owner read | Ask (authority) | 2026-09-16 | Outstanding |
| 11 | `interfaces.py` `MemberPerturbation` owner read | Withdrawn | n/a | **The contract does not exist.** `grep -rn MemberPerturbation src/ tests/ docs/` at `5f935ea` returns nothing. It is a planned ABC for ADR-015 and folds into item 6. |
| 12 | `MembershipFunction` docstring correction owner read | Ask (authority) | 2026-09-16 | Outstanding |
| 13 | The ten 2026-05-25 questions | Mixed, see below | 2026-09-23 | Outstanding |

### Item 13, the ten 2026-05-25 questions

Four are answered in practice by `docs/roadmap/2026-09-03-phase-3-plan.md` and are marked
as such in the brief rather than left hanging. Six remain genuinely open, and five of those
six are the questions only he can answer, because they are about what the field and its
reviewers expect rather than about anything this repository can measure.

| Q | Subject | Class |
| --- | --- | --- |
| Q1 | Is the ensemble architecturally sufficient, or is an escape hatch needed | Ask |
| Q2 | Which variance-injection mechanism to prioritize | Answered by the plan (folds into item 6) |
| Q3 | Metric ordering and the benchmark circuit suite | Ask |
| Q4 | Aggregation contract, mean versus sum | Answered by the plan (ADR-016 aligned 2026-09-07) |
| Q5 | Missing calibration data: skip versus fuzzy maximum entropy | Ask |
| Q6 | Realistic paper submission target and venue | Ask |
| Q7 | Resolve Type-1 versus Type-2 before or after the trainer | Answered by the plan (folds into item 3) |
| Q8 | Expand beyond a single backend before the paper | Ask |
| Q9 | Required level of real-hardware validation | Ask |
| Q10 | Division of cycle-2 work across the team | Answered by the plan (§4) |

---

## Decisions

*No decision has been recorded yet. Entries are appended below as answers arrive, each
naming the question, the answer, the date it was given, the medium it came through, and
the PR or ADR it unblocks.*

<!-- Append one dated entry per decision below this line. Do not edit anything above it. -->

## Outstanding items, as of 2026-09-10

Not a decision entry: an addition to the same circulation. Appended rather than added as
row 14 of the 2026-09-09 table, because that table sits above this file's append marker.
The table stands exactly as written; this section records what joined the batch after it.

| # | Item | Class | Decision-by | Status |
| --- | --- | --- | --- | --- |
| 14 | ADR-025 pipeline-health amendment (owed on PR #70, Issue #48) | Ask (principle + authority) x2, Ratify x1 | 2026-09-23 | Outstanding, **merged ahead of the answer**; deviation recorded on PR #70 |

**It travels with item 2.** Item 2 is PR #55's `duplicate-partial` amendment: also
ADR-025, also Outstanding. Both ask the same question from opposite sides, namely what a
ledger row records, and splitting them across two circulations invites two half-answers.

The brief is `docs/advisor/2026-09-09-akba-brief/06-olcum-birimi.html`, written as the
sibling of File 04's first question and placed inside the 2026-09-09 cluster rather than
sent on its own. That placement is deliberate and it is only defensible because **the
batch has not gone out**: no one has received a version of this cluster that lacks File
06. Had it been sent, the honest form would have been a separately dated file, since the
cluster would then be a record of something delivered.

**Why it merged before the answer**, in short; the full argument is in the brief and on
PR #70. The dashboard exists to make a scheduler collapse visible in days instead of a
quarter, that collapse is ongoing and tracked in #49, and waiting would have meant losing
the thing being measured while waiting for permission to measure it. The definition change
moves no number on today's archive: 894 documents to 504 states, 936 to 537, 994 to 563,
with zero merges under stripping at every one of the three refs. Reversal is one
`workflow_dispatch` with `backfill=true rebuild=true` plus one line in
`canonical_snapshot_digest.py`, and no data is lost, because the archive is untouched and
only the derived index is regenerated.

ADR-025's amendment status stays **Open** until an answer is recorded below.

## Outstanding items, as of 2026-09-18

Same form as the 2026-09-10 addition above: appended rather than added as a row
to the 2026-09-09 table, because that table sits above this file's append marker.

| # | Item | Class | Decision-by | Status |
| --- | --- | --- | --- | --- |
| 15 | ADR-021 amendment and ADR-028, gate eligibility (owed on PR #96, Issue #73) | Ask (principle) x1, Ratify x2 | 2026-09-23 | Outstanding, **not yet circulated**; deviation recorded in `docs/decisions.md` at "ADR-021 amendment status, 2026-09-18" |

**The three asks, in the order they matter.**

1. **Ask.** Does ADR-021 own the seventh injected dependency, or does ADR-028
   own the whole eligibility axis and ADR-021 merely note the arity change? This
   is the only one that is genuinely his to give: it is a question about how
   this ledger partitions a decision, not about physics, and we cannot settle it
   by measuring.
2. **Ratify.** That eligibility derives from the calibration snapshot's
   `properties.gates[*].parameters[gate_length]` rather than an injected
   allowlist. Measured and not in doubt: `rz` is 0 ns on all 156 qubits of the
   reference snapshot while `sx`, `x`, `rx` and `id` are 24 ns, so the virtual
   gate is excluded on physical grounds. We need his confirmation, not his
   design.
3. **Ratify.** That ADR-021's call-order clause is superseded now, while no
   caller in the tree satisfies the new ordering, rather than waiting for #58 to
   land and rewriting it once. The amendment states the gap in a table instead
   of hiding it.

**It travels with item 10.** Item 10 is the `interfaces.py` `TSKTrainer` owner
read: same file, same question of what an ABC's docstring may assert about a
decision that is not yet recorded. `docs/team.md` makes Dr. Akba primary owner
of `interfaces.py`, so ADR-028's new ABC needs his read on the same grounds.

**Why it is being merged ahead of the answer**, if it is: the engine currently
attaches a damping channel to zero-duration virtual gates, which makes every
engine-versus-reference number wrong in a direction #58 already documented.
Holding the fix for a circulation that has not gone out trades a measured defect
for a paperwork gap. The reversal is one commit: the policy is injected and
defaulted, so passing a permissive `GateEligibilityPolicy` restores the previous
behaviour without touching any construction site.

## Circulation, as-of 2026-09-14

Not a decision entry: the record of what happened to the batch itself. Appended rather
than written into the 2026-09-09 or 2026-09-10 tables, both of which sit above this
file's append marker and stand exactly as written.

### The batch did not go out on 2026-09-09

**The package has been ready since 2026-09-09 and unsent since 2026-09-09.** File 06
joined it on 2026-09-10. As of 2026-09-14 no version of it has reached Dr. Akba, and no
item in this register has an answer. Issue #84's own definition of done still carries
`@mertefesensoy has sent it to Dr. Akba` unchecked.

The cause is not a missing artifact. Every item's argument existed on `main` by
2026-09-10; what did not happen is the send. It is recorded here because a five-day slip
on the one channel this project has to its advisor is exactly the kind of thing that
becomes invisible once the dates pass, and the 2026-05-25 set went unanswered for three
months in precisely that way.

The message @mertefesensoy sends is `docs/advisor/2026-09-14-akba-batch-cover.md`,
committed so the repository records what was circulated rather than only that something
was. The send date and medium are appended below as their own line once the message has
actually gone out; **nothing in this repository asserts a send that has not happened.**

**The package is one plain-text e-mail with nothing attached.** The six HTML files of
`docs/advisor/2026-09-09-akba-brief/` were drafted as an attachment cluster and that plan
was **dropped on 2026-09-14, before anything went out**. They stay in the repository as
internal working documents: each is where one question's full argument was worked out, and
that work is what makes the one-sentence form of the question in the e-mail defensible.
None of them is sent.

The reason is worth recording, because the cluster cost real effort. Dr. Akba has never
answered a question from this project. Opening with six styled HTML attachments asks him to
open an archive before he can read a sentence, and the failure mode being fixed here is
not "he lacked detail", it is "nothing reached him in a form he could answer". So the
e-mail carries the state of the project, what is missing, what has landed since
2026-05-25, and all fourteen questions as single sentences, and it offers the detail on
request rather than shipping it unasked. If he asks for one item's background, the cluster
file for it is ready to send on its own, as a separately dated document.

### Revised decision-by dates

Each change carries its reason. Items not listed keep the date the 2026-09-09 and
2026-09-10 tables gave them.

| # | Item | Was | Now | Why |
| --- | --- | --- | --- | --- |
| 1, 2, 10, 12 | ADR-027 D1/D3/D4; ADR-025 `duplicate-partial`; the two `interfaces.py` owner reads | 2026-09-16 | **2026-09-21** | The original date assumed a 2026-09-09 send and gave him seven days. Sent on 2026-09-14 it gives him two. 2026-09-21 preserves the seven-day window the batch was designed around. None of the four gates M3. |
| 3, 4, 6, 8, 13, 14 | ADR-009; ADR-011; ADR-015; ADR-019 closure; the six open 2026-05-25 questions; ADR-025 pipeline-health | 2026-09-23 | **unchanged** | M3's gate is 2026-09-23 to 25. An answer after it cannot open the work it gates, so moving the date past the gate would defeat the date rather than extend it. The consequence of the slip is carried here instead: **his window on these six shrinks from 14 days to 9**, and that cost is ours. |
| 5 | ADR-014 status flip, Deferred to Accepted | 2026-09-30 | **2026-09-26** | Not a consequence of the slip. 2026-09-30 is the day phase 3 closes, and FR-11's close record reads ADR-014's status; an answer arriving that day cannot be carried by the record that reads it. This was wrong when it was written and is corrected here rather than repeated. |
| 7 | ADR-016 interval aggregation | 2026-09-30 | **unchanged** | Gated on #64, which is itself scheduled W3 to W4, and it does not gate the phase-3 exit artifact. |

The cluster's own `index.html` prints the superseded 16 Eylül and 30 Eylül rows. It is a
dated document and is left unedited. Since the cluster is no longer sent, nothing Dr. Akba
receives carries those rows: the e-mail states each question's date inline and this table
is the authority behind it. The stale calendar is now an internal-only discrepancy, which
is the weakest form it can take, but it is recorded here rather than silently tolerated so
that anyone who later sends a cluster file on its own knows to correct its date first.

### Two items had a date and no argument

Auditing the package against this register before circulation found two items carrying a
decision-by date that no file in `docs/advisor/2026-09-09-akba-brief/` argues:

| # | Item | What was missing |
| --- | --- | --- |
| 12 | `MembershipFunction` docstring correction owner read | File 01's D5 asks him to read `interfaces.py` and `types.py` for the `TSKTrainer` ABC and the four value types. PR #69 changed a **third** thing in `interfaces.py`, the `MembershipFunction` docstring naming the trainer's module, and D5 does not name it. Verified by search: `MembershipFunction` appears in no file of the cluster. |
| 5 | ADR-014 status flip | `ADR-014` appears only in `index.html`'s calendar row for 30 Eylül, in no content file. There is nothing to argue yet: the flip ratifies a trainer (#60) that merges at M3. |

Both are asked in the e-mail rather than by editing the dated cluster: item 12 is
question 6 and item 5 is question 13. In the one-sentence form the whole message uses,
their lack of a cluster file costs nothing, because no question in this message leans on an
attachment. Item 5 carries its own 2026-09-26 date and is phrased as what will be ready
then, so he is not asked to ratify a trainer that does not exist yet.

### What is still true

No decision has been recorded. Every item in this register is Outstanding. The
`## Decisions` section above remains empty, and the first entry appended under its marker
will be the first advisor answer this project has ever recorded.

## Merge reconciliation, as-of 2026-09-29

Both sections above stand exactly as written. This one records why they sit in this order
and what a reader of both needs to know, because neither was written with the other in
view.

**The order is merge order, not date order.** The 2026-09-18 section reached `main` with
PR #96, merged 2026-09-20 as `c19a31f`. The 2026-09-14 section was written on PR #98's
branch, which had not merged, and entered this file only when `main` @ `110cfad` was merged
into that branch as `727d5cd`. It is placed after the 2026-09-18 section rather than above
it so that, measured against `main`, this file only grows at its tail: text already on
`main` is never displaced by text that was not.

Three consequences follow for anyone reading both:

1. **Item 15 is not in the 2026-09-14 message.** `2026-09-14-akba-batch-cover.md` asks
   fourteen questions that map one-to-one onto items 1 to 14. Item 15 was registered four
   days later and appears nowhere in it, so the 2026-09-18 section's "not yet circulated"
   is its status, and sending that cover as committed would leave item 15 unasked.
2. **Item 15 travels with item 10, but on two dates.** The 2026-09-14 table moved item 10
   from 2026-09-16 to 2026-09-21. The 2026-09-18 section gave item 15 2026-09-23 without
   reference to that move. Neither section is edited to reconcile them.
3. **Every decision-by date in this file but one has passed.** As of 2026-09-29, items 1,
   2, 10 and 12 (2026-09-21), items 3, 4, 6, 8, 13, 14 and 15 (2026-09-23) and item 5
   (2026-09-26) are past; only item 7 (2026-09-30) is not. No send is recorded in this
   file, and Issue #84's `@mertefesensoy has sent it to Dr. Akba` is unchecked. By the
   2026-09-14 section's own rule, nothing here asserts a send. Re-dating any item is a
   judgement about what to ask and when, which belongs to whoever decides the send; a merge
   does not make it.

## Advisor loop reshaped, as-of 2026-10-03

Not a decision entry: the record of what replaced the circulation the 2026-09-14 section
prepared. Every section above stands exactly as written.

**The 2026-09-14 cover was never sent.** No version of the batch reached Dr. Akba by
e-mail. `docs/advisor/2026-09-14-akba-batch-cover.md` stays in the repository as the
record of what was prepared. It is not a record of anything delivered.

**On 2026-09-29 the lead replaced the batched ask.** Each teammate researched the brief
files assigned to them, the team decided on that evidence, and each file's decisions were
posted on Issue #84:

| File | Posted by | Date | Comment |
| --- | --- | --- | --- |
| 01 · Eğitim hedefi | @BahaJarad | 2026-09-21 | [#84, 5763872729](https://github.com/SuperconducTED/superconducted-noise-engine/issues/84#issuecomment-5763872729) |
| 02 · Tip sistemi | @mertefesensoy | 2026-09-29 | [#84, 5885404218](https://github.com/SuperconducTED/superconducted-noise-engine/issues/84#issuecomment-5885404218) |
| 03 · Topluluk ve varyans | @bengisucvd | 2026-10-03 | [#84, 5970300012](https://github.com/SuperconducTED/superconducted-noise-engine/issues/84#issuecomment-5970300012) |
| 04 · Veri dürüstlüğü | @BurakOztekin | 2026-10-02 | [#84, 5945384243](https://github.com/SuperconducTED/superconducted-noise-engine/issues/84#issuecomment-5945384243) |
| 05 · Yayın stratejisi | @mertefesensoy | 2026-09-29 | [#84, 5885405870](https://github.com/SuperconducTED/superconducted-noise-engine/issues/84#issuecomment-5885405870) |
| 06 · Ölçüm birimi | @yigit-arda, then @mertefesensoy | 2026-09-20, 2026-09-29 | [#84, 5750773289](https://github.com/SuperconducTED/superconducted-noise-engine/issues/84#issuecomment-5750773289); [#84, 5885407524](https://github.com/SuperconducTED/superconducted-noise-engine/issues/84#issuecomment-5885407524) |

**The approver changes; this file does not.** @mertefesensoy, as lead, takes on the
advisor's approval responsibility for these decisions and records his approvals here.
Issue #56 FR-12 made this path the single location phase-3 tickets cite, so a second
register would split the trail, and renaming this one would break every citation. Its
title still reads "Decisions from Dr. Akba". Read it as the advisor decision register:
from this section on, each entry names its approver.

**The decision-by dates are not re-dated.** Every date in the tables above has passed with
no e-mail sent. They described a circulation that did not happen, so moving them would
date an ask nobody is making. Each item now closes through an entry below, not through a
send.

## Decision, 2026-10-03: Dr. Akba approves the process and all six brief files, as presented

This is the first decision this register records. The `## Decisions` placeholder above ("No
decision has been recorded yet") sits above the append marker and stays as written; this
entry supersedes it.

| | |
| --- | --- |
| **Question** | (a) May the team decide the 2026-09-09 brief questions itself, with the lead approving in the advisor role? (b) Do the team's decisions on Files 01 to 06 stand? |
| **Answer** | Yes to both, for the decisions as @mertefesensoy presented them, with one direction (below). |
| **Approver** | Dr. Fırat Akba |
| **Date given** | Between 2026-09-29 and 2026-10-02. The exact day was not recorded. |
| **Medium** | In person, with @mertefesensoy, who recorded it here on 2026-10-03. |
| **Unblocks** | The lead's approval session, which maps these decisions onto the outstanding items above and lands each one's ledger form once that item's own evidence exists (ADR-019, for one, still waits on Issue #62's table). The ADR-025 amendments are the exception noted below. Tracked in Issue #109. |

**The direction: three engine modes.** Two fuzzy engines, Type-1 and Interval Type-2, and
one deep-learning model. Dr. Akba and @mertefesensoy plan the deep-learning model in detail
in the week of 2026-10-05. File 02's team decision (Q1d) proposed a hand-written,
parameter-matched NumPy MLP inside ADR-005 ("No ML frameworks"). That planning session
settles the design, and a design that needs an ML framework is an ADR-005 question, not a
detail.

**The scope of this approval, stated exactly.**

- Files 03 and 04 were posted on #84 on 2026-10-03 and 2026-10-02, after or close to the
  meeting. For those two files the approval covers what was presented in person, not the
  posted text verbatim.
- This entry flips no `**Status**` line in `docs/decisions.md`. Every item in the tables
  above stays Outstanding on the ledger until the lead's approval session records it, one
  entry per item, naming the decision and the ADR it lands in.
- **The ADR-025 amendments are not answered by this entry.** They were not discussed when
  Dr. Akba gave this approval (@mertefesensoy, 2026-10-03). Files 04 and 06 carry them:
  register items 2 (`duplicate-partial`) and 14 (the 2026-09-05 state definition), plus
  the 2026-09-17 heartbeat amendment and PR #105's capture amendment, which have no
  register item. All four stay Outstanding, and how they are answered is open in Issue
  #109.
- The deep-learning model's design is outstanding until the planning session in the week
  of 2026-10-05.

## Outstanding items, as of 2026-10-02

Not a decision entry and not a new item: a fact update on item 15 (the
2026-09-18 section above), appended here in the same form as the 2026-09-10
and 2026-09-18 additions, because the 2026-09-18 section stands as written.
It follows the 2026-10-03 sections because those reached `main` first, with
PR #98; as the 2026-09-29 reconciliation above records, this file's order is
merge order, not date order.

**Item 15, ask 3.** Issue #74 / PR #103 satisfies the ADR-021 amendment's
compile-before-prepare ordering for the smoke caller: it compiles once to the
calibrated basis before `prepare()` and runs the returned circuit without
another transpilation. The premise remains true for `benchmarks/harness.py`,
which is Issue #58 / PR #79's scope. This narrows the recorded gap; it does not
answer the ratification question or alter the item's Outstanding status, which
under the 2026-10-03 entry above closes only through the lead's approval
session (Issue #109).

## Decision, 2026-10-21: the ADR-013 revisit note for Issue #63 stands

| | |
| --- | --- |
| **Question** | Issue #63 decision 4: does the `> Revisited · 2026-10-21` note that PR #113 appends under ADR-013 in `docs/decisions.md` stand? |
| **Answer** | Yes, as amended on 2026-10-21 in PR #113. The amendment, approved by the same approver the same day, adds the evidence refs and row counts decision 4 asked for (504 rows at `f0930b9`, 797 at `e5688d2`), uses the ledger's separator and dates the note 2026-10-21; the sign-off covers the amended text. |
| **Approver** | @mertefesensoy, as lead in the advisor role (the 2026-10-03 reshape above) |
| **Date given** | 2026-10-21 |
| **Medium** | Chosen by @mertefesensoy during the PR #113 review and recorded here in that PR. This is the lead's sign-off, not a read from Dr. Akba. |
| **Unblocks** | Issue #63's decision 4 and the ADR-013 half of PR #113's definition of done. |

**The scope of this approval, stated exactly.** It covers the note's text only. ADR-013
stays Open / Deferred: the note decides nothing about richer extractors, and their
empirical comparison remains a future ADR. It flips no `**Status**` line. Issue #63's
decisions 1 and 5 (the row timestamp and the dashboard-aligned digest) were confirmed
separately, on Issue #63, on the same day; they are issue decisions, not advisor items.

## Outstanding items, as of 2026-10-23

Not a decision entry. Issue #58 section 10 asks for the advisor's read of the two
`docs/decisions.md` notes PR #79 appends, and for that ask to be recorded in this file.
It had no item here; @BurakOztekin's 2026-10-23 review of PR #79 asked for one. Recorded
without a register number, because PR #120 also appends to this file and numbers are
better given once both have merged.

**#58 notes, advisor read.** The ADR-016 "Density mode · 2026-10-21" note (the mixture
mean as the density-mode point estimate; Status stays Deferred) and the ADR-022 notes of
2026-09-06 and 2026-10-21 (the property set asserted on the density-matrix path; Status
stays Accepted). Ask: Read. Under the 2026-10-03 entry above this closes through the
lead's approval, recorded here by @mertefesensoy when given. Outstanding; it does not
block PR #79's merge, whose remaining gates are listed in that PR.

## Decision, 2026-10-21: Dr. Akba gives the fuzzy-engine approvals through the lead's signature

| | |
| --- | --- |
| **Question** | Who gives the advisor's approval on the register items still Outstanding? |
| **Answer** | For the two fuzzy engines, Type-1 and Interval Type-2, @mertefesensoy's signature is Dr. Akba's approval. The deep-learning model is excluded; its approvals stay with Dr. Akba. |
| **Approver** | Dr. Fırat Akba |
| **Date given** | The exact day was not recorded. First stated on the record on Issue #57 on 2026-10-13 ([comment 6140571135](https://github.com/SuperconducTED/superconducted-noise-engine/issues/57#issuecomment-6140571135)). |
| **Medium** | In person, with @mertefesensoy, who records it here. |
| **Unblocks** | The three entries that follow (items 1, 10 and 12), and every later fuzzy-engine entry, each of which names this one. Tracked in Issue #109. |

**The scope, stated exactly.**

- This entry flips no `**Status**` line and answers no item by itself. Each item still closes through its own entry, naming this delegation, the decision, and the ADR it lands in.
- Whether an item concerns the fuzzy engines is stated in that item's own entry, not inferred from this one.
- The ADR-025 amendments are not answered by this entry: items 2 and 14, the 2026-09-17 heartbeat amendment and PR #105's capture amendment. Whether they fall under it is open in Issue #109.

## Decision, 2026-10-21: Item 1, ADR-027 decisions D1, D3 and D4 stand as ADR-027 states them

| | |
| --- | --- |
| **Question** | Do ADR-027's proposed decisions stand: D1 (raw-space target), D3 (the skip rule) and D4 (the per-snapshot mean)? Register item 1; Issue #57 §7, decisions 1, 3 and 4; Issue #84 §3. |
| **Answer** | Yes, as ADR-027 states them at `main` @ `c33e438e`, with D3 made explicit below. |
| **Approver** | @mertefesensoy, under Dr. Akba's delegation (the entry above). |
| **Date given** | 2026-10-13, announced on Issue #57 ([comment 6140571135](https://github.com/SuperconducTED/superconducted-noise-engine/issues/57#issuecomment-6140571135), decision C and step 3). |
| **Medium** | GitHub, Issue #57; recorded here by @mertefesensoy. |
| **Unblocks** | ADR-027's Status flip from Open to Accepted in Issue #84's follow-up PR, and with it the close of Issue #57. Lands in ADR-027. |

**What each decision says.**

- **D1.** The target is raw-space; the inference projection stays responsible for probability clipping.
- **D3.** Each qubit is rejected by its first applicable reason, in this order: `t1_missing`, `t2_missing`, `gate_length_missing`, `nonpositive`, `t2_exceeds_2t1` (the counters of `SkipCounts` in `training/targets.py`). When no qubit is usable, `snapshot_target` returns `None` rather than raising.
- **D4.** The snapshot target is the mean of the usable per-qubit targets, with the standard deviation and the 10th, 50th and 90th percentiles retained. It is not the target evaluated at mean T1 and T2. A per-qubit target table is a separate future decision under ADR-027, not ADR-013.
- **D2** is not part of this item. It was withdrawn from the advisor ask as item 1b, an internal ownership question.

**Issue #58's obligation.** `benchmarks/reference.py` must apply the same ordered rule, so that the target and the reference model agree on which qubits exist. At PR #79's head `5400702` it does not: it has two reasons, `_SKIP_REASONS = ("missing_t1_t2", "t2_exceeds_2t1")`, and raises `ValueError` on a non-positive T1 or T2 and on a missing `gate_length`, where `training/targets.py` counts `nonpositive` and `gate_length_missing`. This stays Issue #58's obligation whatever happens to PR #79. It is not fixed before Issue #57 closes; ADR-027 records it.

**What this approval does not claim.** The team's File 01 decisions on Issue #84 ([comment 5763872729](https://github.com/SuperconducTED/superconducted-noise-engine/issues/84#issuecomment-5763872729)) attach a limit to each decision, and the limits carry over:

- D1 does not claim that raw-space training performs better. That has to be shown experimentally.
- D3's counters account for every rejected qubit. They do not make the usable qubits representative of the device.
- D4's mean is the best constant summary under equally weighted squared error. It does not in general describe the average channel.

## Decision, 2026-10-21: Item 10, owner read of `TSKTrainer` and the four training value types

| | |
| --- | --- |
| **Question** | As primary owner of `interfaces.py` and `types.py` (`docs/team.md`), does Dr. Akba accept the contracts PR #69 added: the `TSKTrainer` ABC in `interfaces.py`, and `TrainingSet` (with `time_split`), `TrainingResult`, `TrainingDiagnostics` and `ParameterCount` in `types.py`? Register item 10; Issue #84 §3, D5. |
| **Answer** | Yes. |
| **Approver** | Dr. Fırat Akba; signed by @mertefesensoy under the delegation above. |
| **Date given** | Between 2026-09-29 and 2026-10-02. The exact day was not recorded. |
| **Medium** | In person, with @mertefesensoy, who records it here. |
| **Unblocks** | Issue #57's definition-of-done item "Dr. Akba's read of the `interfaces.py` / `types.py` change recorded out of band", together with item 12. No ADR: this is an owner read under `docs/team.md`. |

The team's File 01 decision on D5 left owner approval as a separate requirement. This is that approval, given with the in-person approval the 2026-10-03 entry records, and written here in the per-item form that entry asks for. The approved text is the current text: `types.py` and `TSKTrainer` are unchanged from PR #69's merge (`2d66f7ab`) to `main` @ `c33e438e`. The only later change to `interfaces.py`, PR #96 (ADR-028), does not touch `TSKTrainer`.

## Decision, 2026-10-21: Item 12, owner read of the `MembershipFunction` docstring correction

| | |
| --- | --- |
| **Question** | As primary owner of `interfaces.py`, does Dr. Akba accept PR #69's correction to the `MembershipFunction` docstring, which now names `superconducted.training` as the ANFIS trainer's home instead of `superconducted.fuzzy.tsk`? Register item 12; Issue #57 FR-3. |
| **Answer** | Yes. |
| **Approver** | Dr. Fırat Akba; signed by @mertefesensoy under the delegation above. |
| **Date given** | Between 2026-09-29 and 2026-10-02. The exact day was not recorded. |
| **Medium** | In person, with @mertefesensoy, who records it here. |
| **Unblocks** | Issue #57's owner-read definition-of-done item, together with item 10. No ADR: this is an owner read under `docs/team.md`. |

Before PR #69 the docstring said the trainer "lives in :mod:`superconducted.fuzzy.tsk`", which contradicted `fuzzy/tsk.py`'s own docstring: the trainer is intentionally not in that module. Since PR #69 it reads "hybrid LSE/SGD ANFIS trainer in :mod:`superconducted.training`", unchanged at `main` @ `c33e438e`. No brief file argued this item (the 2026-09-14 section records the gap); it was put to Dr. Akba in person with the rest.

## Outstanding items, as of 2026-11-15

Not a decision entry. Two ADR-025 amendments merged with no register item; Issue #109 (item 1) asks
for them. They are numbered here, after item 15, and answered in the entries below.

| # | Item | Class | Decision-by | Status |
| --- | --- | --- | --- | --- |
| 16 | ADR-025 amendment, 2026-09-17: the renderer records that it ran (the heartbeat; PR #102) | Ratify | n/a | Answered below, 2026-11-15 |
| 17 | ADR-025 amendment, 2026-09-29: the capture record, `health/capture.tsv` (PR #105) | Ratify | n/a | Answered below, 2026-11-15 |

## Decision, 2026-11-15: Dr. Akba's delegation extends to the pipeline ADRs

| | |
| --- | --- |
| **Question** | Does the lead's signature, which is Dr. Akba's approval for the two fuzzy engines (the 2026-10-21 entry above), also cover the ADRs about the calibration pipeline? `docs/team.md` requires Dr. Akba's out-of-band sign-off for changes that touch ADR ledger semantics, and the 2026-10-21 entry left open, in Issue #109, whether its delegation reaches the ADR-025 amendments. |
| **Answer** | Yes. For every ADR about the calibration pipeline and the `calibration-data` branch, @mertefesensoy's signature is Dr. Akba's approval. On 2026-11-15 these are ADR-020 and ADR-025, with their amendments. The deep-learning model stays excluded, as in the 2026-10-21 entry. |
| **Approver** | Dr. Fırat Akba |
| **Date given** | Together with the fuzzy-engine delegation of the 2026-10-21 entry; the exact day was not recorded. First stated on the record here, on 2026-11-15. Issue #57's comment 6140571135, where the fuzzy-engine delegation was first stated on 2026-10-13, names the fuzzy engines only. |
| **Medium** | In person, with @mertefesensoy, who records it here. |
| **Unblocks** | Items 2, 14, 16 and 17 below, which concern ADR-025. Tracked in Issue #109. |

**The scope, stated exactly.**

- This entry flips no `**Status**` line and answers no item by itself. Each item still closes through its own entry, naming this delegation, the decision, and the ADR it lands in.
- Whether any other ADR is about the calibration pipeline is stated in that ADR's own entry, not inferred from this one.
- **Against the 2026-10-21 entry.** That entry records as open, in Issue #109, whether its delegation reaches the ADR-025 amendments. That was the record's state on that date. The lead states that Dr. Akba gave the pipeline scope at the same time as the fuzzy-engine delegation, and that it was not written down until this entry.

## Decision, 2026-11-15: Item 2, the `duplicate-partial` rule stands as ADR-025 states it

| | |
| --- | --- |
| **Question** | Register item 2. Does Dr. Akba accept ADR-025's `duplicate-partial` rule (added 2026-09-02, PR #55)? A historical re-read of an archived stamp is recorded as `duplicate-partial`, with the archived copy kept untouched and nothing written to `collisions/`, only when the run swept a historical window, the incoming payload lacks the `configuration` the archived copy has, and the calibration payload matches. |
| **Answer** | Yes, as ADR-025 states it. |
| **Approver** | Dr. Fırat Akba; signed by @mertefesensoy under the delegation above. |
| **Date given** | 2026-11-15, the lead's signature under the delegation above. Dr. Akba did not discuss the ADR-025 amendments when he approved the six brief files (the 2026-10-03 entry). |
| **Medium** | Written: @mertefesensoy's decision of 2026-11-15, recorded here by him. |
| **Unblocks** | ADR-025's `duplicate-partial` text; the PR #55 comment Issue #109 owes, which references this entry. |

## Decision, 2026-11-15: Item 14, the pipeline-health amendment, with File 06's corrected wording

| | |
| --- | --- |
| **Question** | Register item 14: ADR-025's 2026-09-05 pipeline-health amendment (PR #70, Issue #48), as the three questions of File 06's brief put it (`docs/advisor/2026-09-09-akba-brief/06-olcum-birimi.html`). Q1: is a device state defined by its measured values? Q2: may an append-only record have one permitted rewrite? Q3: is `is_new_state` an observation rather than a chronology? |
| **Answer** | Yes on all three, as File 06's team decision states them (Issue #84, comment 5885407524, section 1). **Q1:** yes, with dates stripped, and with the corrected wording: a distinct `qubit_digest` is a device state; a row of `health/state-index.tsv` is one filed snapshot path, not a state; counts are distinct states observed at the project's polling cadence. **Q2:** one rule for the whole branch: primary observations (`snapshots/`, `ledger/`) are append-only at the tip and corrected only by appended, dated notes; derived views (`health/`) may be rebuilt deterministically under a named definition version; inboxes (`collisions/`) are cleared only with a dated note. **Q3:** confirmed; `is_new_state` is never overwritten, readers derive first sightings from `last_update_date`, and `--rebuild` is only for a digest-definition change or a malformed index. The wording and the rules are appended to ADR-025 as its 2026-11-15 amendment. |
| **Approver** | Dr. Fırat Akba; signed by @mertefesensoy under the delegation above. |
| **Date given** | 2026-11-15, the lead's signature under the delegation above. |
| **Medium** | Written: @mertefesensoy's decision of 2026-11-15, recorded here by him. |
| **Unblocks** | The ratification ADR-025's 2026-09-10 status note records as open; ADR-025's 2026-11-15 amendment. File 06's other follow-ups (a merge counter in `health/metrics.json`, NC-060's dependency on the stripped definition) stay with Issue #109. |

File 06's figures were laptop measurements, provisional and not registered, as its comment says. This answer ratifies the rules, not those figures.

## Decision, 2026-11-15: Item 16, the heartbeat amendment stands as written

| | |
| --- | --- |
| **Question** | Register item 16. Does Dr. Akba accept ADR-025's 2026-09-17 amendment (PR #102)? `health/metrics.json` is written on every render, unconditionally, so that a quiet archive is distinguishable from a renderer that stopped. `health/progress.svg` keeps its commit-on-change guard, and the hourly poller reads the heartbeat against `DASHBOARD_MAX_AGE_HOURS` (NC-053). The amendment records the sign-off "as a question rather than assumed". |
| **Answer** | Yes, as written. |
| **Approver** | Dr. Fırat Akba; signed by @mertefesensoy under the delegation above. |
| **Date given** | 2026-11-15, the lead's signature under the delegation above. |
| **Medium** | Written: @mertefesensoy's decision of 2026-11-15, recorded here by him. |
| **Unblocks** | The sign-off question the 2026-09-17 amendment records in ADR-025. |

## Decision, 2026-11-15: Item 17, the capture-record amendment stands as written

| | |
| --- | --- |
| **Question** | Register item 17. Does Dr. Akba accept ADR-025's 2026-09-29 amendment (PR #105)? `health/capture.tsv`, written only by the `capture` job, holds one row per document proven to exist on an enumerated settled day. It is append-only, measures what the unattended pipeline retrieved, and records without ever recovering what it measures. The amendment records the sign-off "as a question rather than assumed". |
| **Answer** | Yes, as written. |
| **Approver** | Dr. Fırat Akba; signed by @mertefesensoy under the delegation above. |
| **Date given** | 2026-11-15, the lead's signature under the delegation above. |
| **Medium** | Written: @mertefesensoy's decision of 2026-11-15, recorded here by him. |
| **Unblocks** | The sign-off question the 2026-09-29 amendment records in ADR-025. |

## Decision, 2026-12-23: ADR-019's ablation may be ranked over many snapshots, not one

| | |
| --- | --- |
| **Question** | ADR-019's item 2 fixes "a single representative snapshot". The winner changes with the snapshot (`docs/evidence/mf-ablation/snapshot-dependence-2026-12-23/`). May item 2 become a set of snapshots? |
| **Answer** | Yes. |
| **Approver** | Dr. Fırat Akba; signed by @mertefesensoy under the delegation of the 2026-10-21 entry. ADR-019 compares the membership functions of the Type-1 and Interval Type-2 engines, so it is a fuzzy-engine item. |
| **Date given** | 2026-12-23, the lead's signature under that delegation. Dr. Akba was not shown this change. |
| **Medium** | Written: @mertefesensoy's decision of 2026-12-23, recorded here. |
| **Unblocks** | Writing the many-snapshot ranking rule for Issue #62. |

**The scope, stated exactly.**

- **Corrected the same day, before merge.** At `8b517a5e` this entry described a separate sign-off from Dr. Akba with no date or medium. There was none: the approval is the lead's, under the delegation.
- It approves the change from one snapshot to many. It approves no particular rule: which days, which statistic and what margin are not written yet.
- It does not answer register item 8, ADR-019's closure. That still waits for a ranking, and ADR-019's `**Status**` line stays Open.
