import csv
import importlib.util
from datetime import UTC, datetime
from pathlib import Path

SCRIPT = (
    Path(__file__).resolve().parents[1]
    / "docs/evidence/hardware-reading-vs-level/archive-timing-2026-11-20/archive_timing.py"
)
SPEC = importlib.util.spec_from_file_location("archive_timing", SCRIPT)
assert SPEC is not None and SPEC.loader is not None
ARCHIVE_TIMING = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(ARCHIVE_TIMING)


def stamp(value: str) -> datetime:
    return datetime.fromisoformat(value).replace(tzinfo=UTC)


def test_proxy_replay_names_proxy_columns(tmp_path: Path, capsys) -> None:
    times = sorted(
        [
            stamp("2026-10-10T02:00:00"),
            stamp("2026-10-10T03:30:00"),
            stamp("2026-10-10T04:00:00"),
            stamp("2026-10-20T10:00:00"),
        ]
    )
    added = {
        times[0]: stamp("2026-10-10T02:05:00"),
        times[1]: stamp("2026-10-12T11:00:00"),
        times[2]: stamp("2026-10-11T10:00:00"),
        times[3]: stamp("2026-10-20T12:00:00"),
    }
    paths = {
        value: f"snapshots/{value:%Y-%m}/ibm_fez/{value:%Y%m%dT%H%M%S}000000Z.json"
        for value in times
    }
    pairs = tmp_path / "pairs.tsv"

    ARCHIVE_TIMING.part_c(times, added, paths, pairs)

    assert "Commit-time proxy replay" in capsys.readouterr().out
    with pairs.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle, delimiter="\t")
        rows = list(reader)

    assert reader.fieldnames == [
        "queue_h",
        "day",
        "proxy_held_path",
        "tip_path",
        "proxy_held_time",
        "tip_time",
        "tip_add_commit_time",
    ]
    assert rows
    assert rows[0]["proxy_held_path"] != rows[0]["tip_path"]
