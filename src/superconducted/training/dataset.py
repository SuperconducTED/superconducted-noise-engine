"""Pinned, read-only archive extraction with one row per distinct qubit block.

Documents are streamed through git show. Only digests and numeric row summaries
are retained; selection uses (last_update_date, full path), never iteration order.
"""

from __future__ import annotations

import csv
import hashlib
import json
import re
import subprocess
from collections import Counter
from collections.abc import Iterable, Iterator
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from itertools import pairwise
from pathlib import Path
from typing import Any, Literal

import numpy as np
import numpy.typing as npt

from ..calibration.features import ArchiveUnitFeatureExtractor, _coerce_finite_float
from ..calibration.loader import parse_snapshot
from ..calibration.storage import _decode_filename_stem
from ..interfaces import CalibrationFeatureExtractor
from ..types import CalibrationSnapshot, TrainingSet
from .public_archive import (
    PUBLIC_MIN_TARGET_QUBITS,
    PUBLIC_SOURCE,
    PublicReplayReport,
    iter_public_archive,
    projected_digest,
)
from .targets import gate_lengths, qubit_targets, snapshot_target

# The public surface. SPREAD_NAMES and TARGET_SPREAD_NAMES are consumed by
# scripts/build_training_set.py, not by this module, so they are listed here.
__all__ = [
    "SPREAD_NAMES",
    "TARGET_SPREAD_NAMES",
    "ArchiveRefError",
    "ArchiveTimestampError",
    "BuildReport",
    "NoUsableRowsError",
    "build_training_set",
    "dedup_by_qubit_block",
    "hour_of_day_weights",
    "iter_archive",
    "load_training_tsv",
    "qubit_block_digest",
    "resolve_archive_ref",
]

# Fixed TSV columns: usable count, sample std and quantiles in archive units
# (T1/T2 microseconds, readout_error dimensionless). No I/O or X columns added.
SPREAD_NAMES: tuple[str, ...] = tuple(
    f"{name}_{stat}"
    for name in ("T1", "T2", "readout_error")
    for stat in ("n_usable", "qubit_std", "qubit_p10", "qubit_p50", "qubit_p90")
)
# Fixed TSV columns for dimensionless gamma summaries from snapshot_target.
TARGET_SPREAD_NAMES: tuple[str, ...] = tuple(
    f"gamma_{stat}" for stat in ("std", "p10", "p50", "p90")
)
# The name scripts/build_training_set.py gives its TSV: run date, then archive_ref[:8].
_BUILDER_TSV_NAME = re.compile(r"\d{4}-\d{2}-\d{2}-([0-9a-f]{8})\.tsv")


class ArchiveRefError(ValueError):
    """The requested local archive commit cannot be resolved."""


class NoUsableRowsError(ValueError):
    """The archive was read successfully, but no usable training rows remain."""


class ArchiveTimestampError(ValueError):
    """Distinct device states share a row timestamp; the archive is ambiguous."""


def load_training_tsv(
    path: Path,
    *,
    archive_ref: str,
    weighting: Literal["uniform", "hour_of_day"] = "uniform",
) -> TrainingSet:
    """Load builder TSV rows in archive units, with the caller's full archive commit SHA.

    The TSV does not embed its archive commit; callers must obtain it from the
    accompanying evidence record. A file named as the builder names it
    (``YYYY-MM-DD-<first eight of the ref>.tsv``) must agree with ``archive_ref``;
    beyond those eight characters, and for any other file name, this function
    cannot verify the association.

    The rows must be what the builder writes: one cell per header column, in
    strictly increasing ``last_update_date`` order. The builder sorts by timestamp
    and raises ``ArchiveTimestampError`` on a tie, so a tied, repeated or misordered
    row means the file was edited or concatenated, and it is refused rather than
    loaded as two device states.
    """
    if len(archive_ref) not in (40, 64) or any(
        character not in "0123456789abcdef" for character in archive_ref
    ):
        raise ValueError("archive_ref must be a full lowercase commit SHA")
    named = _BUILDER_TSV_NAME.fullmatch(path.name)
    if named is not None and not archive_ref.startswith(named.group(1)):
        raise ValueError(
            f"archive_ref does not start with {named.group(1)}, the short SHA in the TSV file name"
        )
    if weighting not in ("uniform", "hour_of_day"):
        raise ValueError("Unknown weighting")
    feature_names = ("mean_T1", "mean_T2", "mean_readout_error")
    target_names = ("gamma", "lambda")
    weight_column = f"weight_{weighting}"
    required = (*feature_names, *target_names, "last_update_date", "qubit_digest", weight_column)
    with path.open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream, delimiter="\t")
        if reader.fieldnames is None or len(reader.fieldnames) != len(set(reader.fieldnames)):
            raise ValueError("TSV must have a unique header")
        missing = set(required) - set(reader.fieldnames)
        if missing:
            raise ValueError(f"TSV missing required columns: {', '.join(sorted(missing))}")
        features, targets, timestamps, provenance, weights = [], [], [], [], []
        for row in reader:
            # DictReader files surplus cells under the key None and fills missing ones with None.
            if None in row or None in row.values():
                raise ValueError(
                    f"Invalid TSV row at line {reader.line_num}: "
                    "expected one cell per header column"
                )
            try:
                features.append([float(row[name]) for name in feature_names])
                targets.append([float(row[name]) for name in target_names])
                timestamps.append(datetime.fromisoformat(row["last_update_date"]))
                provenance.append(row["qubit_digest"])
                weights.append(float(row[weight_column]))
            except (TypeError, ValueError) as exc:
                raise ValueError(f"Invalid TSV row at line {reader.line_num}") from exc
    if not features:
        raise ValueError("TSV has no training rows")
    data = TrainingSet(
        features=np.asarray(features, dtype=np.float64),
        targets=np.asarray(targets, dtype=np.float64),
        timestamps=tuple(timestamps),
        provenance=tuple(provenance),
        feature_names=feature_names,
        target_names=target_names,
        archive_ref=archive_ref,
        weights=np.asarray(weights, dtype=np.float64),
    )
    # Compared after TrainingSet has refused naive timestamps, so every pair is comparable.
    if any(later <= earlier for earlier, later in pairwise(data.timestamps)):
        raise ValueError("TSV rows must be in strictly increasing last_update_date order")
    return data


def _git(repo: Path, *args: str) -> bytes:
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, check=True).stdout


def resolve_archive_ref(repo: Path, ref: str) -> str:
    """Resolve ``ref`` in local ``repo`` to its full commit SHA.

    Invokes git rev-parse only; never fetches or checks out data. Any ref spelling
    is accepted, but the returned identifier always names an immutable commit.
    Raise ArchiveRefError if git is absent or the ref is unreachable.
    """
    try:
        return (
            _git(repo, "rev-parse", "--verify", "--end-of-options", f"{ref}^{{commit}}")
            .decode()
            .strip()
        )
    except (subprocess.CalledProcessError, FileNotFoundError) as exc:
        raise ArchiveRefError(f"Unreachable archive ref: {ref}") from exc


def iter_archive(
    repo: Path, ref: str, *, prefix: str = "snapshots/"
) -> Iterator[tuple[str, dict[str, Any]]]:
    """Yield JSON documents in path order at a pinned local commit, without checkout.

    One ls-tree covers the entire prefix (all months by default), followed by
    one git show per file. Invalid JSON yields an empty mapping so callers can
    count it as parse_error rather than silently losing an archive document.
    """
    sha = resolve_archive_ref(repo, ref)
    paths = _git(repo, "ls-tree", "-r", "--name-only", sha, "--", prefix).decode().splitlines()
    for path in sorted(paths):
        if path.endswith(".json"):
            try:
                doc = json.loads(_git(repo, "show", f"{sha}:{path}"))
            except (ValueError, UnicodeError):
                doc = {}
            yield path, doc if isinstance(doc, dict) else {}


def _strip_parameter_dates(node: Any) -> Any:
    """Mirror the stdlib dashboard normalizer without importing unshipped scripts."""
    if isinstance(node, list):
        return [_strip_parameter_dates(item) for item in node]
    if not isinstance(node, dict):
        return node
    is_parameter = "value" in node
    return {
        key: _strip_parameter_dates(value)
        for key, value in node.items()
        if not (is_parameter and key == "date")
    }


def qubit_block_digest(doc: dict[str, Any]) -> str:
    """Hash the bare qubit list by dashboard normalization; pure, no I/O.

    Dates on parameters provide provenance and are stripped out only in cases where there is a
    value key. Names, units, values, list order and other metadata are untouched.
    Conformance tests tie this packaged implementation to the stdlib-only
    scripts.canonical_snapshot_digest.qubit_digest implementation.
    """
    properties = doc.get("properties")
    if not isinstance(properties, dict) or not isinstance(properties.get("qubits"), list):
        raise ValueError("properties.qubits must be a list")
    body = json.dumps(
        _strip_parameter_dates(properties["qubits"]), sort_keys=True, separators=(",", ":")
    )
    return hashlib.sha256(body.encode("utf-8")).hexdigest()


def _timestamp(doc: dict[str, Any]) -> datetime:
    stamp = datetime.fromisoformat(doc["properties"]["last_update_date"].replace("Z", "+00:00"))
    if stamp.tzinfo is None:
        raise ValueError("last_update_date must be timezone aware")
    return stamp.astimezone(UTC)


def _parameter_date(value: str) -> str:
    stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=UTC)
    return stamp.astimezone(UTC).isoformat()


def dedup_by_qubit_block(
    docs: Iterable[tuple[str, dict[str, Any]]],
) -> list[tuple[str, dict[str, Any]]]:
    """Select earliest document per digest, sorted by UTC timestamp then full path.

    Helper function for small inputs only, as the builder stores summaries
    not entire documents. Incorrect input results in ValueError or KeyError.
    """
    first: dict[str, tuple[str, dict[str, Any]]] = {}
    for path, doc in docs:
        digest = qubit_block_digest(doc)
        previous = first.get(digest)
        if previous is None or (_timestamp(doc), path) < (_timestamp(previous[1]), previous[0]):
            first[digest] = path, doc
    return sorted(first.values(), key=lambda item: (_timestamp(item[1]), item[0]))


def hour_of_day_weights(timestamps: Iterable[datetime]) -> npt.NDArray[np.float64]:
    """Map aware row timestamps to finite positive inverse UTC-hour weights.

    Return one float64 weight per input, with equal total weight per populated
    hour and mean one. Empty input returns an empty array. No I/O or mutations;
    reject naive timestamps rather than depending on the machine's timezone.
    """
    hours = []
    for stamp in timestamps:
        if stamp.tzinfo is None or stamp.utcoffset() is None:
            raise ValueError("Hour weighting requires timezone-aware timestamps")
        hours.append(stamp.astimezone(UTC).hour)
    counts = Counter(hours)
    weights = np.array([1.0 / counts[hour] for hour in hours], dtype=np.float64)
    return weights / weights.mean() if hours else weights


@dataclass
class BuildReport:
    """Caller-supplied audit output; reset and populated by build_training_set.

    Fields, all counted over documents in the selected backend. With the
    optional public source, ``documents`` also counts non-overlapping complete
    distinct public representatives (not every hourly replay mark). The
    separate ``public`` audit records marks, completeness and overlap before
    target admissibility:

    - ``documents``: every ``*.json`` document read at the ref.
    - ``duplicates``: documents whose qubit-block digest an earlier-keyed
      document already carries.
    - ``skipped``: dropped documents keyed by reason. A document whose digest or
      timestamp cannot be read counts once as ``parse_error``; otherwise the
      selected representative of a dropped state counts once as
      ``parse_error``, ``features_unusable``, ``target_unusable`` or
      ``target_coverage_insufficient`` (public representatives only).
    - ``missingness``: loader missingness totals over kept rows only.
    - ``target_skips``: per-qubit target skip counts over every selected
      representative that reached the target step, kept or not.
    - ``target_skips_by_source``: the same counts separated by source, so a
      unit-error guard's effect on IBM and public measurements can be audited.
    - ``rows``: one dict per kept row, in timestamp order, holding the TSV columns.

    Invariant after a successful build:
    ``len(rows) + sum(skipped.values()) + duplicates == documents``.
    """

    documents: int = 0
    duplicates: int = 0
    skipped: Counter[str] = field(default_factory=Counter)
    missingness: Counter[str] = field(default_factory=Counter)
    target_skips: Counter[str] = field(default_factory=Counter)
    target_skips_by_source: dict[str, Counter[str]] = field(default_factory=dict)
    rows: list[dict[str, Any]] = field(default_factory=list)
    public: PublicReplayReport | None = None


def _row(
    path: str,
    doc: dict[str, Any],
    digest: str,
    extractor: CalibrationFeatureExtractor,
    *,
    minimum_target_qubits: int = 1,
) -> tuple[dict[str, Any], Counter[str], Counter[str], str | None]:
    parsed = parse_snapshot(doc, source=path)
    props = doc["properties"]
    stamp = _decode_filename_stem(Path(path).stem)
    raw = CalibrationSnapshot(
        backend=parsed.backend_name,
        timestamp=stamp,
        schema_version=str(doc.get("schema_version", "1.0.0")),
        properties=props,
        target=doc.get("target"),
        configuration=doc.get("configuration"),
    )
    row: dict[str, Any] = {
        "path": path,
        "stem": Path(path).stem,
        "qubit_digest": digest,
        "last_update_date": _timestamp(doc).isoformat(),
        "hour_utc": _timestamp(doc).hour,
        "source": "calibration-data",
        "source_revision": "",
        "source_sha256": "",
    }
    try:
        x = extractor.extract(raw)
        if x.shape != (extractor.output_dim,) or not np.all(np.isfinite(x)):
            raise ValueError("Unusable extractor output")
    except ValueError:
        return row, Counter(), Counter(), "features_unusable"
    row.update(zip(extractor.feature_names, x.tolist(), strict=True))
    for name in ("T1", "T2", "readout_error"):
        values = [
            value
            for qubit in props["qubits"]
            for entry in qubit
            if entry.get("name") == name
            and (value := _coerce_finite_float(entry.get("value"))) is not None
        ]
        row[f"{name}_n_usable"] = len(values)
        row[f"{name}_qubit_std"] = float(np.std(values, ddof=1)) if len(values) > 1 else None
        quantiles = np.quantile(values, (0.1, 0.5, 0.9)).tolist() if values else [None] * 3
        row.update(zip((f"{name}_qubit_p{p}" for p in (10, 50, 90)), quantiles, strict=True))
    dates = sorted(
        _parameter_date(entry["date"])
        for qubit in props["qubits"]
        for entry in qubit
        if isinstance(entry.get("date"), str)
    )
    row.update(qubit_date_min=dates[0] if dates else "", qubit_date_max=dates[-1] if dates else "")
    targets = qubit_targets(parsed, gate_lengths(props, "sx"))
    skipped = Counter(asdict(targets.skipped))
    target = snapshot_target(targets)
    if target is None:
        if minimum_target_qubits > 1:
            row["n_usable_qubits_target"] = 0
            return row, Counter(), skipped, "target_coverage_insufficient"
        return row, Counter(), skipped, "target_unusable"
    row["n_usable_qubits_target"] = target.n_usable
    if target.n_usable < minimum_target_qubits:
        return row, Counter(), skipped, "target_coverage_insufficient"
    row.update({"gamma": float(target.mean[0]), "lambda": float(target.mean[1])})
    row.update(
        zip(
            TARGET_SPREAD_NAMES,
            [float(target.std[0]), *target.quantiles[:, 0].tolist()],
            strict=True,
        )
    )
    missingness = Counter(
        {
            f"{name}_{kind}": value
            for name, stats in asdict(parsed.missingness).items()
            for kind, value in zip(("absent", "explicit_null", "nan_present"), stats, strict=True)
        }
    )
    return row, missingness, skipped, None


def build_training_set(
    repo: Path,
    ref: str,
    *,
    backend: str | None = None,
    extractor: CalibrationFeatureExtractor | None = None,
    weighting: Literal["uniform", "hour_of_day"] = "uniform",
    report: BuildReport | None = None,
    public_parquet: Path | None = None,
) -> TrainingSet:
    """Load a pinned archive into trainer inputs; mutate an optional audit report.

    Keep only numeric summaries, replacing a representative when a document
    with an earlier (last_update_date, path) arrives. Count duplicates before usability:
    a subsequently usable one cannot replace an unusable first representative.
    The default ArchiveUnitFeatureExtractor explicitly converts ADR-010's SI
    vectorizer output back to archive microseconds, matching the survey and
    quantile stack. Spread columns use archive units too. Injected extractors
    must follow this unit contract. ADR-027 owns the dimensionless targets.
    Raise NoUsableRowsError for zero rows and ArchiveTimestampError for ties.
    No network, archive writes, or checkouts; subprocess side effects are git reads.
    ``public_parquet`` opts into ADR-029's pinned ibm_fez replay. Original IBM
    digests remain unchanged; an all7 projection is used only to remove public
    overlap, with IBM authoritative even if that state's target is unusable.
    Every report row carries its source and immutable revision; public rows
    additionally carry the registered parquet hash and tagged provenance.
    """
    if weighting not in ("uniform", "hour_of_day"):
        raise ValueError("Unknown weighting")
    if public_parquet is not None and backend != "ibm_fez":
        raise ValueError("Public archive requires backend='ibm_fez'")
    extractor = extractor or ArchiveUnitFeatureExtractor()
    if any("init_error" in name for name in extractor.feature_names):
        raise ValueError("init_error is excluded from training features")
    sha = resolve_archive_ref(repo, ref)
    audit = report if report is not None else BuildReport()
    audit.documents = audit.duplicates = 0
    audit.skipped.clear()
    audit.missingness.clear()
    audit.target_skips.clear()
    audit.target_skips_by_source.clear()
    audit.rows.clear()
    audit.public = PublicReplayReport() if public_parquet is not None else None
    archive_projections: set[str] = set()
    first: dict[
        str, tuple[datetime, str, dict[str, Any], Counter[str], Counter[str], str | None]
    ] = {}
    for path, doc in iter_archive(repo, sha):
        if backend is not None and Path(path).parent.name != backend:
            continue
        audit.documents += 1
        try:
            digest, timestamp = qubit_block_digest(doc), _timestamp(doc)
            if public_parquet is not None:
                archive_projections.add(projected_digest(doc))
        except (ValueError, KeyError, TypeError, AttributeError):
            audit.skipped["parse_error"] += 1
            continue
        previous = first.get(digest)
        if previous is not None:
            audit.duplicates += 1
            if (timestamp, path) >= previous[:2]:
                continue
        try:
            row, missingness, target_skips, reason = _row(path, doc, digest, extractor)
        except (ValueError, KeyError, TypeError, AttributeError):
            row, missingness, target_skips, reason = {}, Counter(), Counter(), "parse_error"
        first[digest] = timestamp, path, row, missingness, target_skips, reason
        row["source_revision"] = sha
    if public_parquet is not None:
        if audit.public is None:
            raise RuntimeError("Public audit not initialized")
        if not first:
            raise NoUsableRowsError("Public replay needs an IBM archive window")
        archive_start = min(item[0] for item in first.values())
        for path, doc in iter_public_archive(public_parquet, audit.public, end=archive_start):
            projection = projected_digest(doc)
            if projection in archive_projections:
                audit.public.overlap_states += 1
                continue
            audit.documents += 1
            digest = f"{PUBLIC_SOURCE}@{audit.public.revision}:{projection}"
            timestamp = _timestamp(doc)
            try:
                row, missingness, target_skips, reason = _row(
                    path,
                    doc,
                    digest,
                    extractor,
                    minimum_target_qubits=PUBLIC_MIN_TARGET_QUBITS,
                )
            except (ValueError, KeyError, TypeError, AttributeError):
                row, missingness, target_skips, reason = {}, Counter(), Counter(), "parse_error"
            row.update(
                source=PUBLIC_SOURCE,
                source_revision=audit.public.revision,
                source_sha256=audit.public.sha256,
            )
            first[digest] = timestamp, path, row, missingness, target_skips, reason
            if reason == "target_coverage_insufficient":
                audit.public.target_coverage_skips += 1
    ordered = sorted(first.values(), key=lambda item: item[:2])
    for previous, current in pairwise(ordered):
        if previous[0] == current[0]:
            raise ArchiveTimestampError(
                f"Distinct states share last_update_date: {previous[1]} and {current[1]}"
            )
    timestamps = []
    for timestamp, _, row, missingness, target_skips, reason in ordered:
        audit.target_skips.update(target_skips)
        audit.target_skips_by_source.setdefault(
            row.get("source", "calibration-data"), Counter()
        ).update(target_skips)
        if reason:
            audit.skipped[reason] += 1
        else:
            timestamps.append(timestamp)
            audit.rows.append(row)
            audit.missingness.update(missingness)
    accounted = len(audit.rows) + sum(audit.skipped.values()) + audit.duplicates
    if accounted != audit.documents:
        # FR-10's identity. An explicit raise rather than assert, so it still
        # holds under python -O; reaching it means a bookkeeping bug here.
        raise RuntimeError(
            f"Accounting identity broken: {accounted} rows, skips and duplicates "
            f"for {audit.documents} documents"
        )
    if not audit.rows:
        raise NoUsableRowsError("Archive has no usable rows")
    hourly = hour_of_day_weights(timestamps)
    for row, weight in zip(audit.rows, hourly.tolist(), strict=True):
        row.update(weight_uniform=1.0, weight_hour_of_day=weight)
    return TrainingSet(
        features=np.array([[row[name] for name in extractor.feature_names] for row in audit.rows]),
        targets=np.array([[row["gamma"], row["lambda"]] for row in audit.rows]),
        timestamps=tuple(timestamps),
        provenance=tuple(row["qubit_digest"] for row in audit.rows),
        feature_names=extractor.feature_names,
        target_names=("gamma", "lambda"),
        archive_ref=sha,
        weights=hourly if weighting == "hour_of_day" else np.ones(len(audit.rows)),
    )
