#!/usr/bin/env bash
# Why the control S00 of mutate_f6.py exits 4 and not 2 (2026-12-01).
#
#   bash control_probe.sh <commit> <python> <out file>
#
# Run from the repository root. Extracts <commit> with `git archive` into a throwaway folder, applies
# S00's edit (a second import line, of a module that does not exist, after `import numpy as np` in
# scripts/hardware_submit.py), and runs pytest on four selections of the same F6 tests: the three
# selections mutate_f6.py uses (one file and two node ids), the file alone, one node id alone, and the
# three files as paths narrowed by -k. For each it writes pytest's exit code and the lines that say
# why. The throwaway folder's path is replaced by <copy> in the output.

set -u
COMMIT=$1
PY=$2
OUT=$3
COPY=$(mktemp -d)
trap 'rm -rf "$COPY"' EXIT
WIN=$(cygpath -w "$COPY" 2>/dev/null || echo "$COPY")

git archive "$COMMIT" | tar -x -C "$COPY" || exit 1
"$PY" - "$COPY/scripts/hardware_submit.py" <<'EDIT' || exit 1
import pathlib, sys
path = pathlib.Path(sys.argv[1])
text = path.read_text(encoding="utf-8")
old = "import numpy as np\n"
assert text.count(old) == 1, text.count(old)
path.write_text(text.replace(old, old + "import no_such_module_f6\n"), encoding="utf-8", newline="\n")
EDIT

DAY15=tests/test_hardware_day_15.py
T1_NODE=tests/test_hardware_t1_check.py::test_a_check_whose_submit_dies_is_named_by_the_closure
SUBMIT_NODE=tests/test_hardware_submit.py::test_a_submit_that_dies_leaves_a_day_the_report_calls_unconfirmed
K="day_reads_what_its_folder_holds or ids_were_never_written or keep_their_submission_files"
K="$K or submit_that_dies or check_whose_submit_dies"

probe() {
    local label=$1
    shift
    local log
    log=$(cd "$COPY" && env -u PYTEST_ADDOPTS PYTHONPATH=src "$PY" -m pytest "$@" -q -rf \
        -p no:cacheprovider -o addopts= 2>&1)
    local code=$?
    local why
    why=$(printf '%s\n' "$log" | grep -E "^ERROR|Interrupted|error")
    why=${why//"$WIN"/<copy>}
    why=${why//"$COPY"/<copy>}
    {
        echo "== $label"
        echo "exit $code"
        printf '%s\n' "$why"
    } >> "$OUT"
}

: > "$OUT"
echo "commit $(git rev-parse "$COMMIT"), S00 applied to scripts/hardware_submit.py" >> "$OUT"
probe "mutate_f6.py's three selections (one file, two node ids)" "$DAY15" "$T1_NODE" "$SUBMIT_NODE"
probe "the file alone" "$DAY15"
probe "one node id alone" "$SUBMIT_NODE"
probe "the three files as paths, narrowed by -k" "$DAY15" tests/test_hardware_t1_check.py \
    tests/test_hardware_submit.py -k "$K"
cat "$OUT"
