#!/usr/bin/env bash
# The two environments of a cloud morning (issue #125): the project's exact pins, and those pins plus
# qiskit-experiments for the T1 check. Neither is the machine's own Python, and the project itself is
# not installed: an egg-info folder in the frozen checkout would make its tree unclean.
#
#   bash hardware_cloud_install.sh <routine's checkout> <where>
#
# requirements.txt pins the direct packages only, and the run installs them anew on 15 mornings. So
# every package, direct or not, comes from hardware_cloud_lock/: the list GitHub's rehearsal of
# 2026-12-23 printed, and pyarrow, which the requirements gained later. A test holds the list to
# the requirements files. The routine's checkout, the frozen commit, wins over this one's copy.
# The two installs run at the same time.
set -euo pipefail
REPO=$1
WHERE=$2
LOCK=$REPO/scripts/hardware_cloud_lock
[ -d "$LOCK" ] || LOCK=$(cd "$(dirname "$0")" && pwd)/hardware_cloud_lock
install() {
    python -m venv "$WHERE/$1"
    "$WHERE/$1/bin/python" -m pip install -q --disable-pip-version-check --no-deps -r "$LOCK/$1.txt"
}
install venv &
MAIN=$!
install venv-t1
wait "$MAIN"
for env in venv venv-t1; do
    pip="$WHERE/$env/bin/python -m pip --disable-pip-version-check"
    $pip check
    if ! diff <(sort "$LOCK/$env.txt") <($pip freeze | sort); then
        echo "::error::$env is not the locked set of packages"
        exit 1
    fi
    echo "$env: the $(wc -l < "$LOCK/$env.txt") locked packages"
done
"$WHERE/venv/bin/python" -c "import cryptography, qiskit_aer, qiskit_ibm_runtime"
"$WHERE/venv-t1/bin/python" -c "import qiskit_experiments"
