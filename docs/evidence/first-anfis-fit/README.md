# The first archive fit (Issue #60)

`2026-12-23-e5688d2f/` holds the first fuzzy model fitted to the archive: T1, `GaussianMF`, 3x3x3, 234 parameters. **Laptop,
provisional.** The plan, the rules it follows and the predictions are in
`docs/implementations/2026-12-23-issue-60-first-archive-fit.md`.

## Reproduce

From the repository root, at `3a945c2f`, with `PYTHONPATH=src` and one BLAS thread (`OMP_NUM_THREADS=1`, `OPENBLAS_NUM_THREADS=1`):

```sh
python -m scripts.train_anfis --dataset docs/evidence/training-set/2026-10-17-e5688d2f.tsv \
  --archive-ref e5688d2f6a333e98bb01f1c1d81b694ff69574f5 --shape GaussianMF --type t1 --gate-length-ns 24 \
  --split 2026-07-20T00:00:00+00:00 --until 2026-08-10T00:00:00+00:00 --seed 0 --epochs 200 --premise-lr 1.0 \
  --ridge 1e-6 --patience 10 --max-halvings 20 --fd-step 6e-6 --out <prefix>
```

About 105 s with two runs side by side. The two runs were byte-identical. A run at a later commit differs in the recorded commit.

| File | SHA-256 |
| --- | --- |
| `t1-gaussian.model.json` | `124578ed8f49992ea929cdfd06002bd7a0112fd9d4ad91963949fee47e7b71d8` |
| `t1-gaussian.metrics.json` | `ecd19c1a9ab349780b0cb5d6ecb1c10fa1b7b4c455292193b8f6584885051219` |
| `t1-gaussian.results.tsv` | `abfca5418046830a1501a90127da21e00193b2061ed31a221e3867ceeeb96e42` |

## Result

RMSE in units of 1e-6 (dimensionless), 330 gradient rows and 93 early-stopping rows; 374 later rows were dropped unread by the fit:

| Model | gamma, gradient | gamma, early | lambda, gradient | lambda, early |
| --- | --- | --- | --- | --- |
| **fitted** | 1.78 | 14.21 | 15.46 | 107.87 |
| anchored (before the fit) | 13.15 | 9.86 | 358.77 | 396.06 |
| constant (gradient rows' mean) | 27.58 | 11.26 | 57.97 | 66.40 |
| linear (least squares) | 8.04 | 5.73 | 30.72 | 78.80 |

The early-stopping rows also chose the epoch, so the fitted model's figures on them are not a clean out-of-sample result.

## Mutation check

`mutate.py`. Run 1 (`mutation-run-1.txt`, at `d8c455f9`): the control survived, 13 of 15 mutants were killed, and M10 and M12 survived as
predicted. M10 was a real gap: nothing checked that the fitted figure is the fitted model's. Two tests were added. Run 2
(`mutation-run-2.txt`, at `acb7d944`): all 15 killed.
