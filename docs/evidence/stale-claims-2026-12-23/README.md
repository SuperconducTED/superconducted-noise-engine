# Mutation check of the Rule 4 check (Issue #153)

Laptop, provisional. Plan and results: `docs/implementations/2026-12-23-issue-153-stale-claims.md`.

| File | What it is |
| --- | --- |
| `mutate.py` | A control and 21 mutants of `scripts/check_stale_claims.py`, with a prediction for each |
| `mutation-run-1.txt` | **Void.** The control failed: the copies lacked `docs/numerical-claims.md`, which one test reads, so every mutant "died" |
| `mutation-run-2.txt` | The file list corrected, mutants and predictions unchanged: the control and M21 survived, 20 killed, as predicted |

M21 changes no behaviour: a retired row's id is `NC-R...`, which the row pattern does not match.
