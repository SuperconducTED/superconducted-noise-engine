#!/usr/bin/env bash
# PR #143, the desktop runbook of 2026-12-11, after @BurakOztekin's review 6157023450 (finding 2): the
# runbook of 2026-12-01 gave compare_sweep.py the committed file first, so the gap check read the wrong
# file, and its `| tail -1` steps reported tail's exit, not the step's.
#
#   bash docs/evidence/adr-011-type-reduction/runbook-2026-12-11.sh <python> <out dir>
#
# From the repository root, at the commit under review, in a clean tree. <out dir> must be outside the
# tree. Every step keeps its whole output in <out dir>/<step>.txt and prints its last two lines. The
# script stops at the first step that fails, with that step's exit code. The mutation runs in a
# `git archive` copy, because mutate.py edits the source file and restores it. That copy uses a unique
# temporary directory under <out dir> and is removed on exit.
set -euo pipefail

PY="$1"
mkdir -p "$2"
OUT="$(cd "$2" && pwd)"
E=docs/evidence/adr-011-type-reduction
SWEEP="$OUT/sweep.tsv"
COMMITTED="$E/2026-12-01-e5410b77.tsv"
SURVEY=survey:docs/evidence/feature-distribution/2026-09-08-3d1569d.tsv
unset PYTEST_ADDOPTS
export PYTHONPATH=src PYTHONIOENCODING=utf-8

step() {
    local name="$1"
    shift
    local code=0
    "$@" > "$OUT/$name.txt" 2>&1 || code=$?
    tail -n 2 "$OUT/$name.txt"
    if [ "$code" -ne 0 ]; then
        echo "STOPPED: step $name exited $code; its whole output is $OUT/$name.txt"
        exit "$code"
    fi
    echo "step $name: exit 0"
}

test -z "$(git status --porcelain)" || { echo "STOPPED: the tree is not clean"; exit 1; }
echo "commit $(git rev-parse HEAD)"

step tests "$PY" -m pytest tests/test_type_reduction.py tests/test_type_reduction_mutate.py -q -o addopts= -p no:cacheprovider
step sweep "$PY" -m scripts.type_reduction_discrepancy --range-source "$SURVEY" --footprint 0.1 --footprint 0.3 --footprint 0.6 --footprint g59 --points 2000 --seed 84 --out "$SWEEP"
step compare "$PY" "$E/compare_sweep.py" "$SWEEP" "$COMMITTED"

COPY="$(mktemp -d "$OUT/mutation-tree.XXXXXX")"
trap 'rm -rf -- "$COPY"' EXIT
git archive HEAD | tar -x -C "$COPY"
cd "$COPY"
step mutate "$PY" "$E/mutate.py" all
step selftest "$PY" "$E/mutate.py" --selftest
echo "RUNBOOK END: every step exited 0"
