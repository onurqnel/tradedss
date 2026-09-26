"""Acceptance of the assembled local MVP: the point-in-time half of issue #6.

The #2-#5 tests already cover the walkthrough, idempotency, canonical comparison and the trust
boundaries; this module adds what they do not. A correction arrives after the run is recorded
and the original record still replays equal; original evidence removed while the correction
sits in the archive is an explicit `non_reproducible`, never a switch to the later revision; a
later daily cutoff through the same command does see the next session's bar, so the equality is
not vacuous; and every report row traces to the recorded run and to exactly the bar files of its
own instrument, the event to its stored revision.

Every command runs in-process through `swing.cli.main` against one isolated database, as in
`test_cli_demo.py`. The expected values are independent of the code under test: the baseline
hash measured before #5 existed (worklog 2026-09-13), the manifest's hashes read with the plain
json module, file hashes from `hashlib`, SYN-B1's closes from the fixture README (4.99 at the
cutoff, 5.01 on 2026-08-28, 5.02 in the correction), the README's bar files per instrument and
the universe counts derived by hand in `test_daily_funnel.py`.
"""

import functools
import hashlib
import json
import shutil
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from conftest import DEMO_MANIFEST_HASH, MIGRATIONS_DIR
from golden_master import BASELINE_RESULT_HASH
from test_cli_demo import (
    MANIFEST,
    _configure,
    _demo,
    _no_connection,
    _replay,
    _unconfigure,
    _verify,
)

import swing.cli
from swing.infrastructure.archive import RawArchive
from swing.infrastructure.database import connect
from swing.infrastructure.settings import DatabaseSettings
from swing.ingestion.dataset import ingest_bar_file

CORRECTION_REF = "corrections/SYN-B1.2026-08-27.csv"
# fixture.later_revisions: received and ready at 2026-08-28T06:00Z, after the demo's cutoff
CORRECTION_SEEN = datetime(2026, 8, 28, 6, 0, tzinfo=UTC)
LATER_CUTOFF = "2026-08-28T20:05:00Z"  # five minutes after the 2026-08-28 close
BASES = ("raw", "split_adjusted", "total_return")


@functools.cache
def _manifest() -> dict[str, Any]:
    document: dict[str, Any] = json.loads(MANIFEST.read_text(encoding="utf-8"))
    return document


def _input_hash(input_ref: str) -> str:
    [content_hash] = [
        item["content_hash"] for item in _manifest()["inputs"] if item["input_ref"] == input_ref
    ]
    return str(content_hash)


def _bar_files(instrument_id: str) -> set[str]:
    """The bar files the fixture README lists for one instrument: its three daily files, the
    three next-session files every instrument shares and, for SYN-A1 and SYN-A2, the minute
    files (SYN-A2's open snapshot among them)."""
    files = {f"bars/daily/{instrument_id}.{basis}.csv" for basis in BASES}
    files |= {f"bars/next_session/daily.{basis}.csv" for basis in BASES}
    if instrument_id in ("SYN-A1", "SYN-A2"):
        files |= {f"bars/minute/{instrument_id}.{day}.csv" for day in ("2025-11-28", "2026-08-28")}
    if instrument_id == "SYN-A2":
        files.add("bars/minute/SYN-A2.2026-08-28.open-snapshot.csv")
    return files


def _object(raw: Path, content_hash: str) -> Path:
    return raw / content_hash[:2] / content_hash


def _count(settings: DatabaseSettings, sql: str, *parameters: object) -> int:
    with connect(settings) as connection:
        row = connection.execute(sql, parameters).fetchone()
    assert row is not None
    return int(row[0])


@dataclass(frozen=True)
class _Recorded:
    settings: DatabaseSettings
    raw: Path
    demo: Path
    correction_hash: str


@pytest.fixture(scope="module")
def recorded(
    module_database: DatabaseSettings, tmp_path_factory: pytest.TempPathFactory
) -> Iterator[_Recorded]:
    """The demo records its run first; only then does the SYN-B1 correction arrive."""
    root = tmp_path_factory.mktemp("acceptance")
    with pytest.MonkeyPatch.context() as patch:
        _configure(patch, module_database)
        assert swing.cli.main(["db", "upgrade", "--migrations-dir", str(MIGRATIONS_DIR)]) == 0
        assert swing.cli.main(_demo(root / "demo", root / "raw")) == 0
    data = (MANIFEST.parent / CORRECTION_REF).read_bytes()
    [later] = _manifest()["fixture"]["later_revisions"]
    correction_hash = hashlib.sha256(data).hexdigest()
    assert (later["input_ref"], later["content_hash"]) == (CORRECTION_REF, correction_hash)
    with connect(module_database) as connection:
        report = ingest_bar_file(
            connection,
            RawArchive(root / "raw"),
            data,
            uri=f"fixture://demo/1/{CORRECTION_REF}",
            feed="fixture",
            received_at=CORRECTION_SEEN,
            ready_at=CORRECTION_SEEN,
        )
    assert (report.rows_read, report.inserted, report.existing, report.raw_created) == (
        3,
        3,
        0,
        True,
    )
    yield _Recorded(module_database, root / "raw", root / "demo", correction_hash)


@pytest.mark.postgres
def test_a_correction_appended_after_the_record_leaves_the_replay_equal(
    recorded: _Recorded,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    with connect(recorded.settings) as connection:
        closes = connection.execute(
            "SELECT price_basis, close FROM bar_revision WHERE instrument_id = 'SYN-B1' "
            "AND timeframe = '1d' AND interval_start = '2026-08-27T13:30:00Z' "
            "ORDER BY price_basis, received_at"
        ).fetchall()
    # the database now holds both observations of each cutoff-day key: 4.99, then 5.02
    assert closes == [
        (basis, Decimal(close))
        for basis in ("raw", "split_adjusted", "total_return")
        for close in ("4.99", "5.02")
    ]
    assert _object(recorded.raw, recorded.correction_hash).is_file()
    _unconfigure(monkeypatch)
    _no_connection(monkeypatch)
    replay = tmp_path / "replay"
    assert swing.cli.main(_replay(recorded.demo / "run.json", replay, recorded.raw)) == 0
    status = json.loads((replay / "replay.json").read_text(encoding="utf-8"))["status"]
    assert status == "reproduced"
    assert (replay / "result.json").read_bytes() == (recorded.demo / "result.json").read_bytes()
    assert hashlib.sha256((replay / "result.json").read_bytes()).hexdigest() == (
        BASELINE_RESULT_HASH
    )
    capsys.readouterr()
    assert swing.cli.main(_verify(recorded.demo, replay)) == 0
    assert f"equal: canonical-output-v1 {BASELINE_RESULT_HASH}" in capsys.readouterr().out
    # the record never names the correction, so an archive without it replays equal as well
    without = tmp_path / "without-correction"
    shutil.copytree(recorded.raw, without)
    _object(without, recorded.correction_hash).unlink()
    assert swing.cli.main(_replay(recorded.demo / "run.json", tmp_path / "again", without)) == 0
    assert swing.cli.main(_verify(recorded.demo, tmp_path / "again")) == 0


@pytest.mark.postgres
def test_removing_original_evidence_is_non_reproducible_never_the_later_revision(
    recorded: _Recorded,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    raw = tmp_path / "raw"
    shutil.copytree(recorded.raw, raw)
    original = _input_hash("bars/daily/SYN-B1.raw.csv")
    _object(raw, original).unlink()
    assert _object(raw, recorded.correction_hash).is_file()
    _unconfigure(monkeypatch)
    _no_connection(monkeypatch)
    output = tmp_path / "replay"
    capsys.readouterr()
    assert swing.cli.main(_replay(recorded.demo / "run.json", output, raw)) == 1
    assert "non_reproducible" in capsys.readouterr().out
    replay = json.loads((output / "replay.json").read_text(encoding="utf-8"))
    assert (replay["status"], replay["result_hash"]) == ("non_reproducible", None)
    [problem] = replay["problems"]
    assert "bars/daily/SYN-B1.raw.csv" in problem and original in problem
    assert not (output / "result.json").exists()
    assert swing.cli.main(_verify(recorded.demo, output)) == 1
    assert "right has no result: non_reproducible" in capsys.readouterr().out


@pytest.mark.postgres
def test_every_report_row_traces_to_the_recorded_run(recorded: _Recorded) -> None:
    record = json.loads((recorded.demo / "run.json").read_text(encoding="utf-8"))
    manifest = record["manifest"]
    assert manifest["dataset_manifest_hash"] == DEMO_MANIFEST_HASH
    run_id = record["execution"]["calculation_run_id"]
    identity = {
        "calculation_run_id": run_id,
        "run_manifest_hash": manifest["manifest_hash"],
        "setup_id": manifest["setup_id"],
        "setup_version": manifest["setup_version"],
        "setup_definition_hash": manifest["setup_definition_hash"],
        "dataset_id": record["dataset_manifest"]["dataset_id"],
        "dataset_version": record["dataset_manifest"]["dataset_version"],
        "dataset_manifest_hash": DEMO_MANIFEST_HASH,
        "code_revision": manifest["code_revision"],
        "code_revision_dirty": manifest["code_revision_dirty"],
        "dependency_lock_hash": manifest["dependency_lock_hash"],
        "configuration_hash": manifest["configuration_hash"],
        "as_of": manifest["as_of"],
        "snapshot_as_of": record["configuration"]["snapshot_as_of"],
        "computed_by": None,
    }
    report = json.loads((recorded.demo / "report.json").read_text(encoding="utf-8"))
    # each row with the instrument whose bars it shows; a sector row shows its proxy's
    rows = [
        *((row, row["instrument_id"]) for row in report["candidates"]),
        *((row, row["instrument_id"]) for row in report["instruments"]),
        *((row, row["proxy_instrument_id"]) for row in report["sectors"]),
        *((row, row["instrument_id"]) for row in report["stage_6"]["rows"]),
    ]
    # 2 candidates, 15 instruments, 2 sectors and 2 stage-6 rows (fixture README)
    assert len(rows) == 21
    for row, instrument_id in rows:
        provenance = row["provenance"]
        assert {name: provenance[name] for name in identity} == identity
        # exactly the bar files of the row's own instrument, each under its manifest hash
        cited = sorted(
            (item["input_ref"], item["content_hash"]) for item in provenance["raw_inputs"]
        )
        assert cited == sorted((ref, _input_hash(ref)) for ref in _bar_files(instrument_id))
    events = [event for row in report["stage_6"]["rows"] for event in row["events"]]
    [event] = events
    assert event["stored"]["recorded_by_run"] == run_id
    with connect(recorded.settings) as connection:
        stored = connection.execute(
            "SELECT content_hash, raw_object_hash FROM bar_revision WHERE bar_revision_id = %s",
            (event["stored"]["triggering_bar_revision_id"],),
        ).fetchone()
    # the event's closing minute is a stored revision of the manifest's SYN-A1 minute file
    assert stored == (
        event["closing_revision"]["content_hash"],
        _input_hash("bars/minute/SYN-A1.2026-08-28.csv"),
    )


@pytest.mark.postgres
def test_a_later_cutoff_run_sees_the_next_session_bar(
    recorded: _Recorded, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _configure(monkeypatch, recorded.settings)
    output = tmp_path / "later"
    later = [
        *_demo(output, recorded.raw),
        "--snapshot-as-of",
        LATER_CUTOFF,
        "--as-of",
        LATER_CUTOFF,
    ]
    assert swing.cli.main(later) == 0
    record = json.loads((output / "run.json").read_text(encoding="utf-8"))
    assert record["configuration"]["snapshot_as_of"] == "2026-08-28T20:05:00.000000Z"
    assert record["result_hash"] != BASELINE_RESULT_HASH
    report = json.loads((output / "report.json").read_text(encoding="utf-8"))
    b1 = next(row for row in report["instruments"] if row["instrument_id"] == "SYN-B1")
    [universe] = [cell for cell in b1["stages"] if cell["stage"] == "universe"]
    assert universe["status"] == "pass"
    assert {"name": "raw_close", "unit": "price", "value": "5.01000000"} in universe["values"]
    assert report["stage_counts"]["universe"] == {"pass": 10, "fail": 4, "unknown": 1}
    # the session list ends on 2026-08-28: no setup can be frozen, so nothing reaches stage 6
    assert report["candidates"] == []
    assert report["outcome"]["kind"] == "insufficient_data"
    assert (report["stage_6"]["rows"], report["stage_6"]["session_date"]) == ([], None)
    run_id = record["execution"]["calculation_run_id"]
    assert (
        _count(
            recorded.settings,
            "SELECT count(*) FROM reclaim_evaluation WHERE calculation_run_id = %s",
            run_id,
        )
        == 0
    )
    assert _count(recorded.settings, "SELECT count(*) FROM signal_event") == 1
    _unconfigure(monkeypatch)
    _no_connection(monkeypatch)
    assert swing.cli.main(_replay(output / "run.json", tmp_path / "replay", recorded.raw)) == 0
    replay = json.loads((tmp_path / "replay" / "replay.json").read_text(encoding="utf-8"))
    assert replay["status"] == "reproduced"
