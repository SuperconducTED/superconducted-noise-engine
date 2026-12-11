#!/usr/bin/env bash
# Criterion 53, first part (2026-12-01): F6's 8 tests, taken from <head>, run against the scripts of
# <old>, the commit before F6.
#
#   bash old_commit.sh <old> <head> <python> <out file> <pytest base temp>
#
# Run from the repository root. Extracts <old> with `git archive` into a throwaway folder, puts the
# three test files of <head> over it (F6 only added tests to them, so they are <old>'s tests plus
# F6's), and runs F6's 8 tests by name. Writes each test's outcome and the summary line.

set -u
OLD=$1
HEAD_COMMIT=$2
PY=$3
OUT=$4
BASETEMP=$5
COPY=$(mktemp -d)
trap 'rm -rf "$COPY"' EXIT

git archive "$OLD" | tar -x -C "$COPY" || exit 1
for f in tests/test_hardware_day_15.py tests/test_hardware_t1_check.py tests/test_hardware_submit.py; do
    git show "$HEAD_COMMIT:$f" > "$COPY/$f" || exit 1
done
K="day_reads_what_its_folder_holds or ids_were_never_written or keep_their_submission_files"
K="$K or submit_that_dies or check_whose_submit_dies"
LOG=$(cd "$COPY" && env -u PYTEST_ADDOPTS PYTHONPATH=src "$PY" -m pytest tests/test_hardware_day_15.py \
    tests/test_hardware_t1_check.py tests/test_hardware_submit.py -k "$K" -rA --tb=no -q \
    -o addopts= -p no:cacheprovider --basetemp "$BASETEMP" 2>&1)
CODE=$?
{
    echo "scripts of $(git rev-parse "$OLD"); tests of $(git rev-parse "$HEAD_COMMIT")"
    printf '%s\n' "$LOG" | grep -E "^(PASSED|FAILED|ERROR) |passed|failed"
    echo "pytest exit $CODE"
} > "$OUT"
cat "$OUT"
