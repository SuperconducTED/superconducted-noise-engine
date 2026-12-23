"""What a cloud morning of #125 checks before it claims the day. Submits nothing, claims nothing.

Started by ``hardware_cloud.py`` inside the frozen checkout, so every ``scripts`` import below is
the frozen commit's code. Two uses:

- ``--needed``: the freeze guard, the declared first day, and that the device answers. A failure
  leaves the day free for the next request. Anything else would only cost mornings: the routine
  decides about a paused device or a refused option itself.
- without it, everything an operator wants to know beforehand as well: the archive can be fetched
  and is fresh, the captures parse and are
  complete for the control qubits, IBM serves this account a past reading, and enough QPU time is
  left. The freeze is left out while there is none (no ``--frozen-at``).

Prints one line per check; exits 1 if any fails. The token is removed from every message.
"""

from __future__ import annotations

import argparse
import re
import subprocess
from collections.abc import Callable, Sequence
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

import numpy as np
from dotenv import dotenv_values

from scripts.hardware_submit import (
    ARCHIVE_REF,
    BACKEND,
    REP_DELAY_S,
    IbmDevice,
    _fetch_archive,
    check_frozen,
    check_rep_delay,
    ibm_device,
)
from scripts.hardware_test_predictors import _live_record, load_controls

OLDEST_ARCHIVE = timedelta(hours=26)
NEEDED_S = 366  # 14 jobs at the design's 25 s ceiling, and about 16 s for the two T1 checks


class CheckError(RuntimeError):
    """A check that did not hold."""


def declared_first_day(text: str) -> date:
    """From the header only: an amendment further down may quote the status or another day."""
    header = text.split("\n## 1.", 1)[0]
    if "**Status**: **Frozen**" not in header or "DRAFT" in header:
        raise CheckError("the header's own status line does not read Frozen")
    days = re.findall(r"\*\*First day\*\*: `(\d{4}-\d{2}-\d{2})`", header)
    if len(days) != 1:
        raise CheckError("the header does not declare one first day")
    return date.fromisoformat(days[0])


class Checks:
    def __init__(self, args: argparse.Namespace, factory: Callable[..., Any] | None) -> None:
        self._args, self._factory = args, factory
        self._service: Any = None
        self._device: IbmDevice | None = None

    def freeze(self) -> str:
        if not re.fullmatch(r"[0-9a-f]{40}", self._args.frozen_at):
            raise CheckError("the frozen commit must be given in full, 40 characters")
        _, digest = load_controls(self._args.controls, backend=BACKEND)
        check_frozen(Path("."), self._args.frozen_at, self._args.prereg, digest)
        return f"HEAD is {self._args.frozen_at[:8]}, clean, controls {digest[:12]}"

    def first_day(self) -> str:
        declared = declared_first_day(self._args.prereg.read_text(encoding="utf-8"))
        if declared != self._args.first_day:
            raise CheckError(f"declared {declared}, this run says {self._args.first_day}")
        return str(declared)

    def archive(self) -> str:
        """The fetch a real morning makes. Every rehearsal pins the archive and skips it."""
        _fetch_archive(Path("."))
        command = ["git", "log", "-1", "--format=%ct", ARCHIVE_REF]
        done = subprocess.run(command, check=True, capture_output=True, text=True)
        age = datetime.now(UTC) - datetime.fromtimestamp(int(done.stdout), UTC)
        if age > OLDEST_ARCHIVE:
            raise CheckError(f"the newest archive commit is {age} old")
        return f"fetched, newest commit {age.total_seconds() / 3600:.1f} h old"

    @property
    def _connected(self) -> IbmDevice:
        def connect(**kwargs: Any) -> Any:
            if self._factory is not None:
                self._service = self._factory(**kwargs)
            else:
                from qiskit_ibm_runtime import QiskitRuntimeService

                self._service = QiskitRuntimeService(**kwargs)
            return self._service

        if self._device is None:
            self._device = ibm_device(self._args.env_file, service_factory=connect)
        return self._device

    def device(self) -> str:
        status = self._connected.backend.status()
        return f"{BACKEND} {status.status_msg}, {status.pending_jobs} jobs waiting"

    def rep_delay(self) -> str:
        check_rep_delay(REP_DELAY_S, self._connected.rep_delay_range())
        return "allowed"

    def _complete(self, document: dict[str, Any]) -> None:
        loaded, _ = load_controls(self._args.controls, backend=BACKEND)
        values = _live_record(document, datetime.now(UTC), BACKEND).values
        qubits = [int(control["qubit"]) for control in loaded["controls"]]
        missing = [q for q in qubits if q >= len(values) or not np.isfinite(values[q]).all()]
        if missing:
            raise CheckError(f"no complete values for control qubits {missing}")

    def live(self) -> str:
        self._complete(self._connected.capture())
        return "parses, complete for the controls"

    def past(self) -> str:
        document = self._connected.properties_at(datetime.now(UTC) - timedelta(hours=24))
        if document is None:
            raise CheckError("IBM returned nothing for 24 hours ago")
        self._complete(document)
        return f"parses, of {document.get('last_update_date')}"

    def qpu_time(self) -> str:
        if self._service is None:
            raise CheckError("no connection")
        usage = self._service.usage()
        left = usage.get("usage_remaining_seconds")
        if left is None:
            # The names only: this repository's logs are public.
            raise CheckError(f"IBM's answer has no such field, only {sorted(usage)}")
        if left < NEEDED_S:
            raise CheckError(f"{left} s left, {NEEDED_S} needed")
        return f"{left} s left, {NEEDED_S} needed"


def main(argv: Sequence[str] | None = None, *, factory: Callable[..., Any] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--first-day", type=date.fromisoformat, default=None)
    parser.add_argument("--frozen-at", default=None)
    parser.add_argument("--prereg", type=Path, default=None)
    parser.add_argument("--controls", type=Path, required=True)
    parser.add_argument("--env-file", type=Path, required=True)
    parser.add_argument("--needed", action="store_true")
    args = parser.parse_args(argv)
    freeze = (args.first_day, args.frozen_at, args.prereg)
    if any(freeze) and not all(freeze):
        parser.error("--first-day, --frozen-at and --prereg go together")
    if args.needed and not args.frozen_at:
        parser.error("--needed is for a real morning, which needs a freeze")

    checks = Checks(args, factory)
    todo: list[tuple[str, Callable[[], str]]] = []
    if args.frozen_at:
        todo += [("freeze", checks.freeze), ("first day", checks.first_day)]
    else:
        print("--    there is no freeze yet: not checked")
    todo += [("device", checks.device)]
    if not args.needed:
        todo += [
            ("archive", checks.archive),
            ("repetition delay", checks.rep_delay),
            ("live capture", checks.live),
            ("past-time read", checks.past),
            ("QPU time", checks.qpu_time),
        ]
    token = dotenv_values(args.env_file).get("IBM_QUANTUM_TOKEN") or "[no token]"
    failed = 0
    for name, run in todo:
        try:
            line = f"ok    {name}: {run()}"
        except Exception as exc:  # every failure is a line, whatever IBM's client raised
            failed += 1
            line = f"FAIL  {name}: {type(exc).__name__}: {exc}"
        print(line.replace(token, "[token]"))
    print(f"{failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
