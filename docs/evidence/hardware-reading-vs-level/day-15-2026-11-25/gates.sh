#!/usr/bin/env bash
# Criterion 48 at one head: the four static gates and the full suite, from a clean clone (2026-12-01).
#
#   bash gates.sh <clone> <python> <out file> <pytest base temp>
#
# <python> holds the project's exact pins. Writes the same lines as the earlier gates.txt files: the
# head and whether its tree is clean, where `superconducted` is imported from, each gate's output and
# its exit code, and the tail of the suite. Also writes the free memory at the start (the crash rule
# of 2026-12-01) and the start and end times. pytest's temporary folders go under <pytest base temp>,
# so no user-profile path reaches the output.

set -u
CLONE=$1
PY=$2
OUT=$3
BASETEMP=$4
export PYTHONPATH="src" PYTHONIOENCODING=utf-8
unset PYTEST_ADDOPTS

cd "$CLONE" || exit 1
{
    echo "head $(git rev-parse HEAD), tree: [$(git status --porcelain | wc -l)] changed"
    echo "start $(date -u +%Y-%m-%dT%H:%M:%SZ), free memory $("$PY" -c "import ctypes
class M(ctypes.Structure):
    _fields_ = [('l', ctypes.c_ulong), ('m', ctypes.c_ulong)] + [(n, ctypes.c_ulonglong) for n in 'abcdefg']
s = M(); s.l = ctypes.sizeof(M); ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(s))
print(f'{s.b / 2**30:.1f} of {s.a / 2**30:.1f} GB')" 2>/dev/null || echo unknown)"
    echo "import from $("$PY" -c "import superconducted; print(superconducted.__file__)")"
    "$PY" -m ruff check . 2>&1
    echo "GATE ruff check exit $?"
    "$PY" -m ruff format --check . 2>&1 | tail -n 3
    echo "GATE ruff format exit ${PIPESTATUS[0]}"
    "$PY" -m mypy --strict 2>&1 | tail -n 3
    echo "GATE mypy exit ${PIPESTATUS[0]}"
    "$PY" scripts/check_ids.py 2>&1
    echo "GATE check_ids exit $?"
    "$PY" -m pytest tests/ -q -rs -o addopts= -p no:cacheprovider --basetemp "$BASETEMP" 2>&1 | tail -n 12
    echo "GATE pytest exit ${PIPESTATUS[0]}"
    echo "end $(date -u +%Y-%m-%dT%H:%M:%SZ), tree: [$(git status --porcelain | wc -l)] changed"
} > "$OUT"
cat "$OUT"
