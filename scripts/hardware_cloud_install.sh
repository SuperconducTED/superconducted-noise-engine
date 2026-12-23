#!/usr/bin/env bash
# The two environments of a cloud morning (issue #125): the project's exact pins, and those pins plus
# qiskit-experiments for the T1 check. Neither is the machine's own Python, and the project itself is
# not installed: an egg-info folder in the frozen checkout would make its tree unclean.
#
#   bash hardware_cloud_install.sh <checkout that holds requirements*.txt> <where>
#
# T1_PACKAGES comes from the workflow. The two installs run at the same time.
set -euo pipefail
REPO=$1
WHERE=$2
install() {
    python -m venv "$WHERE/$1"
    "$WHERE/$1/bin/python" -m pip install -q --disable-pip-version-check \
        -r "$REPO/requirements.txt" -r "$REPO/requirements-dev.txt" "${@:2}"
}
install venv &
MAIN=$!
# shellcheck disable=SC2086  # a list of packages
install venv-t1 $T1_PACKAGES
wait "$MAIN"
"$WHERE/venv/bin/python" -c "import cryptography, qiskit_aer, qiskit_ibm_runtime"
"$WHERE/venv-t1/bin/python" -c "import qiskit_experiments"
# Printed so that a rehearsal's exact set can be committed and every morning installed from it.
for env in venv venv-t1; do
    echo "== $env"
    "$WHERE/$env/bin/python" -m pip freeze --disable-pip-version-check
done
