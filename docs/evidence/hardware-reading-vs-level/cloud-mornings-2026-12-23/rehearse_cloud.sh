#!/usr/bin/env bash
# Days 1, 3 and 15 of a rehearsal through scripts/hardware_cloud.py, on Aer. Every morning gets a new
# work folder and a new clone of the data branch, as a new runner would; only the branch, here a bare
# repository inside <out>, is carried over. The days, archive commit and controls are those of
# rehearsal-2026-11-08, so the scores can be compared with a run on one machine.
#
#   bash rehearse_cloud.sh <tool checkout> <routine's checkout> <out, new> <python> <T1 python>
set -u
TOOL=$1; FROZEN=$2; OUT=$3; PY=$4; T1PY=$5
TIP=b9279b994395ad2370ead4a269a037f3e4163266
FIRST=2026-11-02
CONTROLS=docs/evidence/hardware-reading-vs-level/dry-run-2026-11-05/controls.json
BRANCH=data/hardware-125
mkdir "$OUT" || exit 1
status() { echo "$(date -u +%H:%M:%S) $*" | tee -a "$OUT/status.txt"; }

git init -q --bare "$OUT/data.git"
EMPTY=$(git -C "$OUT/data.git" -c user.name=rehearsal -c user.email=r@localhost \
    commit-tree "$(git -C "$OUT/data.git" hash-object -w -t tree --stdin </dev/null)" -m "data: empty")
git -C "$OUT/data.git" update-ref "refs/heads/$BRANCH" "$EMPTY"
H125_SEAL_KEY=$("$PY" -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())")
export H125_SEAL_KEY PYTHONIOENCODING=utf-8

BAD=0
morning() { # <number> <date> <archived 'live' file> <hour it runs> <run id>
    local work="$OUT/runner-$5"
    mkdir "$work"
    git clone -q -b "$BRANCH" "$OUT/data.git" "$work/jobs"
    git -C "$FROZEN" show "$TIP:$3" > "$work/live.json"
    status "day $1, run $5: start"
    (cd "$TOOL" && "$PY" scripts/hardware_cloud.py --first-day "$FIRST" --frozen-repo "$FROZEN" \
        --controls "$CONTROLS" --t1-python "$T1PY" --jobs-dir "$work/jobs" --work "$work/h125" \
        --run-id "$5" --ref "$TIP" --at "$2T$4+00:00" --local-live "$work/live.json" \
        --local-execute-at "$2T05:45:00+00:00") > "$OUT/run-$5.log" 2>&1
    local code=$?
    status "day $1, run $5: exit $code"
    [ "$code" = 0 ] || BAD=1
}
A=snapshots/2026-11/ibm_fez/20261102T201836000000Z.json
B=snapshots/2026-11/ibm_fez/20261104T112936000000Z.json
morning 1 2026-11-02 $A 03:45:00 one
morning 1 2026-11-02 $A 03:46:00 again
morning 3 2026-11-04 $B 03:45:00 three
morning 15 2026-11-16 $B 03:45:00 fifteen
status "tree of the routine's checkout after the run: [$(git -C "$FROZEN" status --porcelain | wc -l)] changed"
"$PY" "$(dirname "$0")/check_cloud.py" "$OUT" "$(dirname "$0")/one-machine" || BAD=1
status "RUN END, exit $BAD"
exit $BAD
