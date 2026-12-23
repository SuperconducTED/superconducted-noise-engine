# The count of amendment 40, tried on a rehearsal's folder (Issue #125)

Evidence for `scripts/hardware_execution_read.py`. Laptop, provisional. The plan and the predictions are in
`docs/implementations/2026-12-23-issue-125-execution-read-count.md`.

The folder is the `jobs` folder of the Aer rehearsal of 2026-12-06 (`amendment-42-2026-12-06/`): two scored days, closed, scores unsealed. Both
runs used copies of it, with the script at `50d64be8`.

| File | What it is |
| --- | --- |
| `rehearsal-as-is.json` | The folder unchanged. The rehearsal device returns nothing at `t_execute`: 2 scored, 0 compared, no figure |
| `fill.py` | Puts real archived readings in a copy: day 1 gets the control file's own, day 2 the next file that differs |
| `rehearsal-filled.json` | The count on that copy: 2 compared, 1 differs, the second day |
| `mutate.py`, `mutation-run-1.txt` | A control and 16 mutants: the control survived, all 16 were killed, as predicted |

```sh
export PYTHONPATH="src;."     # "src:." outside Windows
python -m scripts.hardware_execution_read --jobs-dir <copy> --repo <clone with calibration-data> --out <file.json>
```

The filled day 2 is constructed. It shows that the script finds a real difference between two archived files, and says nothing about how often
IBM's read will differ.
