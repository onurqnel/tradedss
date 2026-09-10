"""Independent references for file-only ingestion against a real, isolated PostgreSQL (#2).

Counts are hand-derived from the fixture layout documented in `fixtures/demo/README.md`;
instants are offset arithmetic; hashes are `sha256sum` values.
"""

import hashlib
import os
import socket
import subprocess
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from psycopg import Connection

from swing.infrastructure.archive import RawArchive
from swing.infrastructure.migrations import apply_migrations, discover_migrations
from swing.ingestion.dataset import IngestionError, ingest_bar_file, ingest_dataset

pytestmark = pytest.mark.postgres

ROOT = Path(__file__).resolve().parents[2]
FIXTURE_DIR = ROOT / "fixtures" / "demo"
MANIFEST = FIXTURE_DIR / "manifest.json"
SCHEMA_DIR = ROOT / "schemas"
INPUT_COUNT = 58
ROWS_PER_BASIS = 13 * 260 + 259 + 150
BAR_ROWS = 3 * ROWS_PER_BASIS + 45 + 2 * (210 + 390) + 1
TRAP_KEY = ("SYN-B1", "fixture", "1d", datetime(2026, 8, 27, 13, 30, tzinfo=UTC), "raw")


@pytest.fixture
def migrated(db_connection: Connection[tuple[Any, ...]]) -> Connection[tuple[Any, ...]]:
    apply_migrations(db_connection, discover_migrations(ROOT / "migrations"))
    return db_connection


@pytest.fixture
def archive(tmp_path: Path) -> RawArchive:
    return RawArchive(tmp_path / "raw")


def _count(connection: Connection[tuple[Any, ...]], table: str) -> int:
    row = connection.execute(f"SELECT count(*) FROM {table}").fetchone()  # noqa: S608
    assert row is not None
    return int(row[0])


def _counts(connection: Connection[tuple[Any, ...]]) -> dict[str, int]:
    return {
        table: _count(connection, table)
        for table in (
            "instrument",
            "identifier_history",
            "sector_membership",
            "raw_object",
            "bar_revision",
            "dataset_manifest",
            "dataset_manifest_input",
            "source",
            "content_revision",
            "extraction_run",
            "claim",
        )
    }


def test_two_loads_of_identical_bytes_create_no_new_bar_revision_or_raw_object(
    migrated: Connection[tuple[Any, ...]], archive: RawArchive
) -> None:
    first = ingest_dataset(migrated, archive, MANIFEST, schema_dir=SCHEMA_DIR)
    assert len(first.inputs) == INPUT_COUNT
    assert first.dataset_registered is True
    assert sum(r.inserted for r in first.inputs if r.input_kind == "bar_file") == BAR_ROWS
    assert all(r.raw_created for r in first.inputs)
    counts = _counts(migrated)
    assert counts == {
        "instrument": 15,
        "identifier_history": 15,
        "sector_membership": 12,
        "raw_object": 58,
        "bar_revision": BAR_ROWS,
        "dataset_manifest": 1,
        "dataset_manifest_input": 58,
        "source": 1,
        "content_revision": 1,
        "extraction_run": 1,
        "claim": 1,
    }
    assert _count(migrated, "ingestion_attempt") == INPUT_COUNT
    second = ingest_dataset(migrated, archive, MANIFEST, schema_dir=SCHEMA_DIR)
    assert _counts(migrated) == counts
    assert _count(migrated, "ingestion_attempt") == 2 * INPUT_COUNT
    assert all(
        r.inserted == 0 and r.existing == r.rows_read and not r.raw_created for r in second.inputs
    )
    assert [(r.input_kind, r.input_ref, r.content_hash, r.rows_read) for r in second.inputs] == [
        (r.input_kind, r.input_ref, r.content_hash, r.rows_read) for r in first.inputs
    ]
    assert second.manifest_hash == first.manifest_hash
    statuses = migrated.execute(
        "SELECT status, count(*) FROM ingestion_attempt GROUP BY status"
    ).fetchall()
    assert statuses == [("succeeded", 2 * INPUT_COUNT)]


def test_raw_archive_and_database_links_agree(
    migrated: Connection[tuple[Any, ...]], archive: RawArchive
) -> None:
    ingest_dataset(migrated, archive, MANIFEST, schema_dir=SCHEMA_DIR)
    objects = migrated.execute(
        "SELECT content_hash, uri, provider, media_type, byte_length, received_at, ready_at FROM "
        "raw_object"
    ).fetchall()
    assert len(objects) == INPUT_COUNT
    for content_hash, uri, provider, media_type, byte_length, received_at, ready_at in objects:
        data = archive.read(content_hash)
        assert hashlib.sha256(data).hexdigest() == content_hash
        assert len(data) == byte_length
        assert uri.startswith("fixture://demo/1/")
        assert (FIXTURE_DIR / uri.removeprefix("fixture://demo/1/")).read_bytes() == data
        assert provider == "fixture"
        assert media_type in ("text/csv", "text/markdown", "application/json")
        assert received_at.tzinfo is UTC and ready_at >= received_at
    linked = migrated.execute(
        "SELECT count(*) FROM bar_revision b JOIN raw_object r ON r.content_hash = "
        "b.raw_object_hash"
    ).fetchone()
    assert linked == (BAR_ROWS,)
    (manifest_hash, canonical_document) = migrated.execute(
        "SELECT manifest_hash, canonical_document FROM dataset_manifest"
    ).fetchone() or (None, None)
    assert canonical_document["dataset_id"] == "demo"
    assert (
        manifest_hash
        == hashlib.sha256(
            __import__("json")
            .dumps(canonical_document, sort_keys=True, separators=(",", ":"))
            .encode()
        ).hexdigest()
    )
    note = migrated.execute(
        "SELECT c.content_revision_id, c.raw_object_hash, e.extractor_type, e.model_identity, "
        "e.input_hash, e.output_hash, cl.raw_value_text, cl.evidence_start, cl.evidence_end, "
        "cl.review_status FROM content_revision c JOIN claim cl ON cl.source_revision_id = "
        "c.content_revision_id JOIN extraction_run e ON e.extraction_run_id = cl.extraction_run_id"
    ).fetchone()
    assert note is not None
    assert note[0] == "note-0001-r1"
    assert note[1] == "8c203c156360b5dc78712f81b4e8f3e19ee28160c0bc9f22ad5d9d8fdf59d1dd"
    assert note[2] == "fixture" and note[3] is None
    assert note[4] == note[1]
    assert (
        note[5]
        == hashlib.sha256((FIXTURE_DIR / "text" / "note-0001.claim.json").read_bytes()).hexdigest()
    )
    assert note[6:] == ("about 3%", 113, 121, "pending")
    assert archive.read(note[1]) == (FIXTURE_DIR / "text" / "note-0001.md").read_bytes()


def test_changed_bytes_create_a_second_revision_and_keep_the_first_reachable(
    migrated: Connection[tuple[Any, ...]], archive: RawArchive
) -> None:
    ingest_dataset(migrated, archive, MANIFEST, schema_dir=SCHEMA_DIR)
    correction = FIXTURE_DIR / "corrections" / "SYN-B1.2026-08-27.csv"
    report = ingest_bar_file(
        migrated,
        archive,
        correction.read_bytes(),
        uri="fixture://demo/1/corrections/SYN-B1.2026-08-27.csv",
        feed="fixture",
        received_at=datetime(2026, 8, 28, 6, 0, tzinfo=UTC),
        ready_at=datetime(2026, 8, 28, 6, 0, tzinfo=UTC),
    )
    assert (report.rows_read, report.inserted, report.existing, report.raw_created) == (
        3,
        3,
        0,
        True,
    )
    assert _count(migrated, "bar_revision") == BAR_ROWS + 3
    assert _count(migrated, "raw_object") == INPUT_COUNT + 1
    rows = migrated.execute(
        "SELECT bar_revision_id, close, high, content_hash, raw_object_hash, received_at FROM "
        "bar_revision "
        "WHERE instrument_id = %s AND feed = %s AND timeframe = %s AND interval_start = %s "
        "AND price_basis = %s ORDER BY bar_revision_id",
        TRAP_KEY,
    ).fetchall()
    assert len(rows) == 2
    assert [row[1] for row in rows] == [Decimal("4.99"), Decimal("5.02")]
    assert [row[2] for row in rows] == [Decimal("5.04"), Decimal("5.04")]
    assert rows[0][3] != rows[1][3] and rows[0][4] != rows[1][4]
    assert rows[0][0] < rows[1][0]
    assert rows[1][5] == datetime(2026, 8, 28, 6, 0, tzinfo=UTC)
    assert rows[0][5] == datetime(2026, 8, 27, 20, 0, 5, tzinfo=UTC)
    for row in rows:
        assert hashlib.sha256(archive.read(row[4])).hexdigest() == row[4]
    # The old manifest does not list the correction, so a replay under it cannot select it.
    listed = migrated.execute(
        "SELECT count(*) FROM dataset_manifest_input WHERE content_hash = %s",
        (report.content_hash,),
    ).fetchone()
    assert listed == (0,)
    again = ingest_bar_file(
        migrated,
        archive,
        correction.read_bytes(),
        uri="fixture://demo/1/corrections/SYN-B1.2026-08-27.csv",
        feed="fixture",
        received_at=datetime(2026, 8, 28, 6, 0, tzinfo=UTC),
        ready_at=datetime(2026, 8, 28, 6, 0, tzinfo=UTC),
    )
    assert (again.inserted, again.existing, again.raw_created) == (0, 3, False)
    assert _count(migrated, "bar_revision") == BAR_ROWS + 3


def test_the_open_snapshot_and_the_closed_bar_are_two_revisions_of_one_key(
    migrated: Connection[tuple[Any, ...]], archive: RawArchive
) -> None:
    ingest_dataset(migrated, archive, MANIFEST, schema_dir=SCHEMA_DIR)
    rows = migrated.execute(
        "SELECT is_closed, received_at FROM bar_revision WHERE instrument_id = 'SYN-A2' AND "
        "timeframe = '1m' "
        "AND interval_start = %s ORDER BY received_at",
        (datetime(2026, 8, 28, 19, 59, tzinfo=UTC),),
    ).fetchall()
    assert rows == [
        (False, datetime(2026, 8, 28, 19, 59, 30, tzinfo=UTC)),
        (True, datetime(2026, 8, 28, 20, 0, 5, tzinfo=UTC)),
    ]


def test_a_rejected_file_keeps_its_raw_object_and_writes_no_bar(
    migrated: Connection[tuple[Any, ...]], archive: RawArchive
) -> None:
    ingest_dataset(migrated, archive, MANIFEST, schema_dir=SCHEMA_DIR)
    good = (FIXTURE_DIR / "corrections" / "SYN-B1.2026-08-27.csv").read_bytes()
    bad = good.replace(b"10000000", b"1e7")
    assert bad != good
    with pytest.raises(IngestionError, match="1e7"):
        ingest_bar_file(
            migrated,
            archive,
            bad,
            uri="fixture://demo/1/corrections/bad.csv",
            feed="fixture",
            received_at=datetime(2026, 8, 28, 6, 0, tzinfo=UTC),
            ready_at=datetime(2026, 8, 28, 6, 0, tzinfo=UTC),
        )
    # The rejection left no open transaction behind; the SELECTs below open their own.
    assert migrated.info.transaction_status.name == "IDLE"
    bad_hash = hashlib.sha256(bad).hexdigest()
    assert archive.read(bad_hash) == bad
    assert migrated.execute(
        "SELECT count(*) FROM raw_object WHERE content_hash = %s", (bad_hash,)
    ).fetchone() == (1,)
    attempt = migrated.execute(
        "SELECT status, error, rows_read, revisions_inserted FROM ingestion_attempt WHERE "
        "raw_object_hash = %s",
        (bad_hash,),
    ).fetchone()
    assert attempt is not None and attempt[0] == "rejected" and "1e7" in attempt[1]
    assert (attempt[2], attempt[3]) == (0, 0)
    assert _count(migrated, "bar_revision") == BAR_ROWS


def test_a_manifest_whose_file_bytes_do_not_match_writes_nothing(
    migrated: Connection[tuple[Any, ...]], archive: RawArchive, tmp_path: Path
) -> None:
    import shutil

    copy = tmp_path / "demo"
    shutil.copytree(FIXTURE_DIR, copy)
    target = copy / "bars" / "daily" / "SYN-A3.raw.csv"
    target.write_bytes(target.read_bytes().replace(b"125.90", b"125.91"))
    with pytest.raises(IngestionError, match="SYN-A3.raw.csv"):
        ingest_dataset(migrated, archive, copy / "manifest.json", schema_dir=SCHEMA_DIR)
    assert _count(migrated, "raw_object") == 0 and _count(migrated, "bar_revision") == 0
    assert not (tmp_path / "raw").exists()


def test_symbols_and_offset_receipt_times_round_trip(
    migrated: Connection[tuple[Any, ...]], archive: RawArchive
) -> None:
    ingest_dataset(migrated, archive, MANIFEST, schema_dir=SCHEMA_DIR)
    symbols = dict(
        migrated.execute("SELECT instrument_id, symbol FROM identifier_history").fetchall()
    )
    assert symbols["SYN-B1"] == "0KILO" and symbols["SYN-B2"] == "LIMA.B"
    assert migrated.execute(
        "SELECT known_at FROM identifier_history WHERE instrument_id = 'SYN-B2'"
    ).fetchone() == (
        datetime(2025, 1, 1, 5, 0, tzinfo=UTC),
    )  # written as 2025-01-01T00:00:00-05:00 in the fixture
    (close, received_at) = migrated.execute(
        "SELECT close, received_at FROM bar_revision WHERE instrument_id = 'SYN-A3' AND "
        "price_basis = 'raw' "
        "AND interval_start = %s",
        (datetime(2025, 11, 3, 14, 30, tzinfo=UTC),),
    ).fetchone() or (None, None)
    assert close == Decimal("105.50")  # 100.00 + 0.10 * 55 (2025-11-03 is row index 55)
    assert received_at == datetime(2025, 11, 3, 21, 0, 5, tzinfo=UTC)


def test_ingestion_makes_no_network_or_process_call(
    migrated: Connection[tuple[Any, ...]], archive: RawArchive, monkeypatch: pytest.MonkeyPatch
) -> None:
    def refuse(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError("the ingestion path reached a network or process boundary")

    monkeypatch.setattr(socket, "socket", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)
    monkeypatch.setattr(subprocess, "Popen", refuse)
    monkeypatch.setattr(subprocess, "run", refuse)
    monkeypatch.setattr(os, "system", refuse)
    monkeypatch.setattr(os, "execv", refuse)
    monkeypatch.setattr(os, "execvp", refuse)
    report = ingest_dataset(migrated, archive, MANIFEST, schema_dir=SCHEMA_DIR)
    assert report.dataset_registered is True
    assert _count(migrated, "claim") == 1
