"""Independent references for file-only ingestion against a real, isolated PostgreSQL (#2, #11).

Counts are hand-derived from the fixture layout documented in `fixtures/demo/README.md`;
instants are offset arithmetic; hashes are `sha256sum` values or the plain `json` +
`hashlib` recipe over the manifest's hashed fields (never the contract under test).
"""

import hashlib
import json
import os
import shutil
import socket
import subprocess
from collections.abc import Callable, Iterator
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from conftest import DEMO_MANIFEST_HASH, MIGRATIONS_DIR, plain_manifest_hash
from psycopg import Connection

import swing.ingestion.dataset as dataset_module
from swing.infrastructure.archive import RawArchive
from swing.infrastructure.database import connect
from swing.infrastructure.migrations import apply_migrations, discover_migrations
from swing.infrastructure.settings import DatabaseSettings
from swing.ingestion.dataset import (
    IngestionError,
    IngestionReport,
    ingest_bar_file,
    ingest_dataset,
    load_manifest,
)

pytestmark = pytest.mark.postgres

ROOT = Path(__file__).resolve().parents[2]
FIXTURE_DIR = ROOT / "fixtures" / "demo"
MANIFEST = FIXTURE_DIR / "manifest.json"
SCHEMA_DIR = ROOT / "schemas"
INPUT_COUNT = 58
ROWS_PER_BASIS = 13 * 260 + 259 + 150
BAR_ROWS = 3 * ROWS_PER_BASIS + 45 + 2 * (210 + 390) + 1
TRAP_KEY = ("SYN-B1", "fixture", "1d", datetime(2026, 8, 27, 13, 30, tzinfo=UTC), "raw")
CORRECTION = FIXTURE_DIR / "corrections" / "SYN-B1.2026-08-27.csv"
CORRECTION_SEEN = datetime(2026, 8, 28, 6, 0, tzinfo=UTC)
TABLES = (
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
FIRST_LOAD_COUNTS = {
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


@pytest.fixture
def migrated(db_connection: Connection[tuple[Any, ...]]) -> Connection[tuple[Any, ...]]:
    apply_migrations(db_connection, discover_migrations(MIGRATIONS_DIR))
    return db_connection


@pytest.fixture
def archive(tmp_path: Path) -> RawArchive:
    return RawArchive(tmp_path / "raw")


@pytest.fixture(scope="module")
def ingested(
    module_database: DatabaseSettings, tmp_path_factory: pytest.TempPathFactory
) -> Iterator[tuple[Connection[tuple[Any, ...]], RawArchive]]:
    """The demo dataset loaded once for the read-only tests of this module."""
    archive = RawArchive(tmp_path_factory.mktemp("raw"))
    with connect(module_database) as connection:
        apply_migrations(connection, discover_migrations(MIGRATIONS_DIR))
        report = _ingest(connection, archive, MANIFEST, schema_dir=SCHEMA_DIR)
        assert report.dataset_registered is True
        yield connection, archive


def _ingest(
    connection: Connection[tuple[Any, ...]],
    archive: RawArchive,
    manifest: Path,
    *,
    schema_dir: Path,
) -> IngestionReport:
    """Load the manifest, then ingest it, as `swing ingest` does; a manifest fault raises here."""
    loaded = load_manifest(manifest, schema_dir=schema_dir)
    return ingest_dataset(connection, archive, loaded, schema_dir=schema_dir)


def _count(connection: Connection[tuple[Any, ...]], table: str) -> int:
    with connection.transaction():
        row = connection.execute(f"SELECT count(*) FROM {table}").fetchone()  # noqa: S608
    assert row is not None
    return int(row[0])


def _counts(connection: Connection[tuple[Any, ...]]) -> dict[str, int]:
    return {table: _count(connection, table) for table in TABLES}


def _manifest_copy(
    tmp_path: Path, mutate: Callable[[Path, dict[str, Any]], None], *, rehash: bool
) -> Path:
    """A copy of the demo tree with the manifest document changed by `mutate`."""
    copy = tmp_path / "demo"
    shutil.copytree(FIXTURE_DIR, copy)
    document: dict[str, Any] = json.loads((copy / "manifest.json").read_text(encoding="utf-8"))
    mutate(copy, document)
    if rehash:
        document["manifest_hash"] = plain_manifest_hash(document)
    (copy / "manifest.json").write_text(
        json.dumps(document, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return copy / "manifest.json"


def _attempts(connection: Connection[tuple[Any, ...]]) -> list[tuple[str, str | None]]:
    with connection.transaction():
        return [
            (str(status), None if error is None else str(error))
            for status, error in connection.execute(
                "SELECT status, error FROM ingestion_attempt ORDER BY ingestion_attempt_id"
            ).fetchall()
        ]


def test_two_loads_of_identical_bytes_create_no_new_bar_revision_or_raw_object(
    migrated: Connection[tuple[Any, ...]], archive: RawArchive, isolated_database: DatabaseSettings
) -> None:
    first = _ingest(migrated, archive, MANIFEST, schema_dir=SCHEMA_DIR)
    assert len(first.inputs) == INPUT_COUNT
    assert first.dataset_registered is True
    assert first.manifest_hash == DEMO_MANIFEST_HASH
    assert sum(r.inserted for r in first.inputs if r.input_kind == "bar_file") == BAR_ROWS
    assert all(r.raw_created for r in first.inputs)
    # Every input committed on its own: the connection is idle and another session sees it.
    assert migrated.info.transaction_status.name == "IDLE"
    with connect(isolated_database) as other:
        assert _count(other, "ingestion_attempt") == INPUT_COUNT
    counts = _counts(migrated)
    assert counts == FIRST_LOAD_COUNTS
    second = _ingest(migrated, archive, MANIFEST, schema_dir=SCHEMA_DIR)
    assert migrated.info.transaction_status.name == "IDLE"
    assert _counts(migrated) == counts
    assert _count(migrated, "ingestion_attempt") == 2 * INPUT_COUNT
    assert all(
        r.inserted == 0 and r.existing == r.rows_read and not r.raw_created for r in second.inputs
    )
    assert [(r.input_kind, r.input_ref, r.content_hash, r.rows_read) for r in second.inputs] == [
        (r.input_kind, r.input_ref, r.content_hash, r.rows_read) for r in first.inputs
    ]
    assert second.manifest_hash == first.manifest_hash
    assert second.dataset_registered is False
    assert {status for status, _ in _attempts(migrated)} == {"succeeded"}


def test_raw_archive_and_database_links_agree(
    ingested: tuple[Connection[tuple[Any, ...]], RawArchive],
) -> None:
    connection, archive = ingested
    with connection.transaction():
        objects = connection.execute(
            "SELECT content_hash, uri, provider, media_type, byte_length, received_at, ready_at "
            "FROM raw_object"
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
    with connection.transaction():
        linked = connection.execute(
            "SELECT count(*) FROM bar_revision b JOIN raw_object r ON r.content_hash = "
            "b.raw_object_hash"
        ).fetchone()
        (manifest_hash, canonical_document) = connection.execute(
            "SELECT manifest_hash, canonical_document FROM dataset_manifest"
        ).fetchone() or (None, None)
        note = connection.execute(
            "SELECT c.content_revision_id, c.raw_object_hash, e.extractor_type, "
            "e.model_identity, e.input_hash, e.output_hash, cl.raw_value_text, "
            "cl.evidence_start, cl.evidence_end, cl.review_status FROM content_revision c "
            "JOIN claim cl ON cl.source_revision_id = c.content_revision_id "
            "JOIN extraction_run e ON e.extraction_run_id = cl.extraction_run_id"
        ).fetchone()
    assert linked == (BAR_ROWS,)
    assert canonical_document["dataset_id"] == "demo"
    assert canonical_document["feed"] == "fixture"
    assert manifest_hash == DEMO_MANIFEST_HASH
    assert (
        manifest_hash
        == hashlib.sha256(
            json.dumps(canonical_document, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest()
    )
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
    _ingest(migrated, archive, MANIFEST, schema_dir=SCHEMA_DIR)
    report = ingest_bar_file(
        migrated,
        archive,
        CORRECTION.read_bytes(),
        uri="fixture://demo/1/corrections/SYN-B1.2026-08-27.csv",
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
    assert _count(migrated, "bar_revision") == BAR_ROWS + 3
    assert _count(migrated, "raw_object") == INPUT_COUNT + 1
    rows = migrated.execute(
        "SELECT bar_revision_id, close, high, content_hash, raw_object_hash, received_at FROM "
        "bar_revision "
        "WHERE instrument_id = %s AND feed = %s AND timeframe = %s AND interval_start = %s "
        "AND price_basis = %s ORDER BY bar_revision_id",
        TRAP_KEY,
    ).fetchall()
    migrated.commit()
    assert len(rows) == 2
    assert [row[1] for row in rows] == [Decimal("4.99"), Decimal("5.02")]
    assert [row[2] for row in rows] == [Decimal("5.04"), Decimal("5.04")]
    assert rows[0][3] != rows[1][3] and rows[0][4] != rows[1][4]
    assert rows[0][0] < rows[1][0]
    assert rows[1][5] == CORRECTION_SEEN
    assert rows[0][5] == datetime(2026, 8, 27, 20, 0, 5, tzinfo=UTC)
    for row in rows:
        assert hashlib.sha256(archive.read(row[4])).hexdigest() == row[4]
    # The old manifest does not list the correction, so a replay under it cannot select it.
    listed = migrated.execute(
        "SELECT count(*) FROM dataset_manifest_input WHERE content_hash = %s",
        (report.content_hash,),
    ).fetchone()
    migrated.commit()
    assert listed == (0,)
    again = ingest_bar_file(
        migrated,
        archive,
        CORRECTION.read_bytes(),
        uri="fixture://demo/1/corrections/SYN-B1.2026-08-27.csv",
        feed="fixture",
        received_at=CORRECTION_SEEN,
        ready_at=CORRECTION_SEEN,
    )
    assert (again.inserted, again.existing, again.raw_created) == (0, 3, False)
    assert _count(migrated, "bar_revision") == BAR_ROWS + 3


def test_the_open_snapshot_and_the_closed_bar_are_two_revisions_loaded_in_receipt_order(
    ingested: tuple[Connection[tuple[Any, ...]], RawArchive],
) -> None:
    """Inputs load in receipt order (item 15): the snapshot, received first, gets the lower id."""
    connection, _ = ingested
    with connection.transaction():
        rows = connection.execute(
            "SELECT is_closed, received_at, bar_revision_id FROM bar_revision WHERE "
            "instrument_id = 'SYN-A2' AND timeframe = '1m' AND interval_start = %s "
            "ORDER BY received_at",
            (datetime(2026, 8, 28, 19, 59, tzinfo=UTC),),
        ).fetchall()
    assert [row[:2] for row in rows] == [
        (False, datetime(2026, 8, 28, 19, 59, 30, tzinfo=UTC)),
        (True, datetime(2026, 8, 28, 20, 0, 5, tzinfo=UTC)),
    ]
    assert rows[0][2] < rows[1][2]


def test_a_rejected_file_keeps_its_raw_object_and_writes_no_bar(
    migrated: Connection[tuple[Any, ...]], archive: RawArchive
) -> None:
    _ingest(migrated, archive, MANIFEST, schema_dir=SCHEMA_DIR)
    good = CORRECTION.read_bytes()
    bad = good.replace(b"10000000", b"1e7")
    assert bad != good
    with pytest.raises(IngestionError, match="1e7"):
        ingest_bar_file(
            migrated,
            archive,
            bad,
            uri="fixture://demo/1/corrections/bad.csv",
            feed="fixture",
            received_at=CORRECTION_SEEN,
            ready_at=CORRECTION_SEEN,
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
    migrated.commit()
    assert attempt is not None and attempt[0] == "rejected" and "1e7" in attempt[1]
    assert (attempt[2], attempt[3]) == (0, 0)
    assert _count(migrated, "bar_revision") == BAR_ROWS


@pytest.mark.parametrize(
    ("mutation", "reason"),
    [
        pytest.param(
            lambda data: data.replace(b"instrument_id,", b"instrument_id\x00,", 1),
            "NUL",
            id="NUL byte in the header",
        ),
        pytest.param(
            lambda data: data.replace(b"SYN-B1,", b"SYN\x00-B1,", 1),
            "NUL",
            id="NUL byte in a value",
        ),
        pytest.param(
            lambda data: data + b'X,"' + b"x" * 140_000 + b"\n",
            "field larger",
            id="csv field over the parser limit with an unbalanced quote",
        ),
        pytest.param(
            lambda data: data.replace(b"2026-08-28T06:00:00Z", b"2026-08-29T06:00:00Z"),
            "received_at",
            id="row received after the raw object",
        ),
    ],
)
def test_a_malformed_correction_is_one_rejected_attempt_with_a_storable_error_text(
    migrated: Connection[tuple[Any, ...]],
    archive: RawArchive,
    mutation: Callable[[bytes], bytes],
    reason: str,
) -> None:
    bad = mutation(CORRECTION.read_bytes())
    with pytest.raises(IngestionError, match=reason):
        ingest_bar_file(
            migrated,
            archive,
            bad,
            uri="fixture://demo/1/corrections/bad.csv",
            feed="fixture",
            received_at=CORRECTION_SEEN,
            ready_at=CORRECTION_SEEN,
        )
    assert migrated.info.transaction_status.name == "IDLE"
    attempts = _attempts(migrated)
    assert len(attempts) == 1
    assert attempts[0][0] == "rejected"
    assert attempts[0][1] is not None and reason in attempts[0][1]
    assert "\x00" not in attempts[0][1]
    assert _count(migrated, "raw_object") == 1
    assert _count(migrated, "bar_revision") == 0


def test_rows_are_never_later_than_their_raw_object(
    migrated: Connection[tuple[Any, ...]], archive: RawArchive
) -> None:
    """Item 14: a row received or ready after the object that carries it rejects the file."""
    _ingest(migrated, archive, MANIFEST, schema_dir=SCHEMA_DIR)
    later_ready = CORRECTION.read_bytes().replace(
        b"Z,2026-08-28T06:00:00Z\n", b"Z,2026-08-28T06:00:30Z\n"
    )
    assert later_ready.count(b"06:00:30Z") == 3
    with pytest.raises(IngestionError, match="ready_at"):
        ingest_bar_file(
            migrated,
            archive,
            later_ready,
            uri="fixture://demo/1/corrections/late-ready.csv",
            feed="fixture",
            received_at=CORRECTION_SEEN,
            ready_at=CORRECTION_SEEN,
        )
    assert _attempts(migrated)[-1][0] == "rejected"
    assert _count(migrated, "bar_revision") == BAR_ROWS
    earlier = datetime(2026, 8, 28, 5, 59, 59, tzinfo=UTC)
    with pytest.raises(IngestionError, match="received_at"):
        ingest_bar_file(
            migrated,
            archive,
            CORRECTION.read_bytes(),
            uri="fixture://demo/1/corrections/SYN-B1.2026-08-27.csv",
            feed="fixture",
            received_at=earlier,
            ready_at=CORRECTION_SEEN,
        )
    assert _attempts(migrated)[-1][0] == "rejected"
    assert _count(migrated, "bar_revision") == BAR_ROWS
    # The object's own window is a caller fault, not the file's: no attempt row.
    attempts_before = len(_attempts(migrated))
    with pytest.raises(IngestionError, match="raw object"):
        ingest_bar_file(
            migrated,
            archive,
            CORRECTION.read_bytes(),
            uri="fixture://demo/1/corrections/SYN-B1.2026-08-27.csv",
            feed="fixture",
            received_at=CORRECTION_SEEN,
            ready_at=earlier,
        )
    assert len(_attempts(migrated)) == attempts_before
    report = ingest_bar_file(
        migrated,
        archive,
        later_ready,
        uri="fixture://demo/1/corrections/late-ready.csv",
        feed="fixture",
        received_at=CORRECTION_SEEN,
        ready_at=datetime(2026, 8, 28, 7, 0, tzinfo=UTC),
    )
    assert report.inserted == 3


def test_a_manifest_whose_file_bytes_do_not_match_writes_nothing(
    migrated: Connection[tuple[Any, ...]], archive: RawArchive, tmp_path: Path
) -> None:
    copy = tmp_path / "demo"
    shutil.copytree(FIXTURE_DIR, copy)
    target = copy / "bars" / "daily" / "SYN-A3.raw.csv"
    target.write_bytes(target.read_bytes().replace(b"125.90", b"125.91"))
    with pytest.raises(IngestionError, match="SYN-A3.raw.csv"):
        _ingest(migrated, archive, copy / "manifest.json", schema_dir=SCHEMA_DIR)
    assert _count(migrated, "raw_object") == 0 and _count(migrated, "bar_revision") == 0
    assert not (tmp_path / "raw").exists()


def test_a_manifest_under_another_feed_is_refused_before_any_write(
    migrated: Connection[tuple[Any, ...]], archive: RawArchive, tmp_path: Path
) -> None:
    """Item 11: the review doubled bar_revision to 25,226 through `fixture.feed`."""
    _ingest(migrated, archive, MANIFEST, schema_dir=SCHEMA_DIR)
    counts = _counts(migrated)

    def other_feed(_: Path, document: dict[str, Any]) -> None:
        document["feed"] = "other-feed"

    stale_hash = _manifest_copy(tmp_path / "stale", other_feed, rehash=False)
    with pytest.raises(IngestionError, match="manifest_hash"):
        _ingest(migrated, archive, stale_hash, schema_dir=SCHEMA_DIR)
    rehashed = _manifest_copy(tmp_path / "rehashed", other_feed, rehash=True)
    with pytest.raises(IngestionError, match=DEMO_MANIFEST_HASH) as excinfo:
        _ingest(migrated, archive, rehashed, schema_dir=SCHEMA_DIR)
    assert "dataset_version" in str(excinfo.value)
    assert _counts(migrated) == counts
    assert _count(migrated, "bar_revision") == BAR_ROWS
    assert _count(migrated, "ingestion_attempt") == INPUT_COUNT


def test_a_rehashed_manifest_under_a_registered_identity_is_refused_before_any_write(
    migrated: Connection[tuple[Any, ...]], archive: RawArchive, tmp_path: Path
) -> None:
    """Item 12: the review committed 57 inputs before `dataset_manifest_identity` fired."""
    _ingest(migrated, archive, MANIFEST, schema_dir=SCHEMA_DIR)

    def drop_one_input(_: Path, document: dict[str, Any]) -> None:
        dropped = document["inputs"].pop()
        del document["fixture"]["inputs"][dropped["input_ref"]]

    manifest = _manifest_copy(tmp_path, drop_one_input, rehash=True)
    with pytest.raises(IngestionError, match=DEMO_MANIFEST_HASH):
        _ingest(migrated, archive, manifest, schema_dir=SCHEMA_DIR)
    assert _count(migrated, "ingestion_attempt") == INPUT_COUNT
    assert _count(migrated, "raw_object") == INPUT_COUNT

    def bump_version(_: Path, document: dict[str, Any]) -> None:
        drop_one_input(_, document)
        document["dataset_version"] = "2"

    report = _ingest(
        migrated,
        archive,
        _manifest_copy(tmp_path / "v2", bump_version, rehash=True),
        schema_dir=SCHEMA_DIR,
    )
    assert report.dataset_registered is True and report.dataset_version == "2"
    assert _count(migrated, "dataset_manifest") == 2


@pytest.mark.parametrize(
    ("mutate", "reason"),
    [
        pytest.param(
            lambda _, d: d["fixture"]["inputs"]["bars/daily/BENCH.raw.csv"].update(
                ready_at="2026-08-27T20:00:00.000000Z"
            ),
            "BENCH.raw.csv",
            id="ready_at before received_at in the unhashed metadata",
        ),
        pytest.param(
            lambda _, d: d["fixture"]["inputs"]["bars/daily/BENCH.raw.csv"].update(
                media_type="text/markdown"
            ),
            "media_type",
            id="media type outside the kind's descriptor",
        ),
        pytest.param(
            lambda _, d: d["fixture"]["text"]["source"]["rights"].update(storage=False),
            "storage",
            id="storage right refused",
        ),
        pytest.param(
            lambda _, d: d["fixture"]["text"]["source"]["rights"].update(collection=False),
            "collection",
            id="collection right refused",
        ),
        pytest.param(
            lambda _, d: d["fixture"]["text"]["content_revision"].update(
                received_at="2026-09-01T00:00:00.000000Z", ready_at="2026-09-01T00:00:00.000000Z"
            ),
            "note-0001.md",
            id="note revision received after its raw object",
        ),
        pytest.param(
            lambda _, d: d["fixture"]["text"]["content_revision"].update(
                ready_at="2026-08-28T01:12:01.000000Z"
            ),
            "note-0001.md",
            id="note revision ready after its raw object",
        ),
    ],
)
def test_manifest_metadata_faults_are_refused_before_any_write(
    migrated: Connection[tuple[Any, ...]],
    archive: RawArchive,
    tmp_path: Path,
    mutate: Callable[[Path, dict[str, Any]], None],
    reason: str,
) -> None:
    manifest = _manifest_copy(tmp_path, mutate, rehash=False)
    with pytest.raises(IngestionError, match=reason):
        _ingest(migrated, archive, manifest, schema_dir=SCHEMA_DIR)
    assert migrated.info.transaction_status.name == "IDLE"
    assert _count(migrated, "raw_object") == 0
    assert _count(migrated, "ingestion_attempt") == 0
    assert _count(migrated, "source") == 0
    assert not (tmp_path / "raw").exists()


def test_a_manifest_with_two_note_inputs_is_refused_before_any_write(
    migrated: Connection[tuple[Any, ...]], archive: RawArchive, tmp_path: Path
) -> None:
    """One text slice per manifest: a second note could be bound under the revision id."""

    def add_note(copy: Path, document: dict[str, Any]) -> None:
        data = b"# Another note\n"
        (copy / "text" / "note-0000.md").write_bytes(data)
        document["inputs"].append(
            {
                "content_hash": hashlib.sha256(data).hexdigest(),
                "input_kind": "note",
                "input_ref": "text/note-0000.md",
            }
        )
        # the contract hashes the inputs in this order, so the rehashed copy passes its hash
        document["inputs"].sort(
            key=lambda item: (item["input_kind"], item["input_ref"], item["content_hash"])
        )
        document["fixture"]["inputs"]["text/note-0000.md"] = {
            "description": "an earlier note",
            "media_type": "text/markdown",
            "received_at": "2026-08-28T01:00:00.000000Z",
            "ready_at": "2026-08-28T01:00:00.000000Z",
        }

    manifest = _manifest_copy(tmp_path, add_note, rehash=True)
    with pytest.raises(IngestionError, match="lists more than one note input"):
        _ingest(migrated, archive, manifest, schema_dir=SCHEMA_DIR)
    assert _count(migrated, "raw_object") == 0
    assert _count(migrated, "content_revision") == 0


def test_a_row_the_server_cannot_index_is_the_files_rejected_attempt(
    migrated: Connection[tuple[Any, ...]], archive: RawArchive
) -> None:
    """A server limit hit by the file's own data (class 54) is the file's fault, not ours."""
    _ingest(migrated, archive, MANIFEST, schema_dir=SCHEMA_DIR)
    huge = CORRECTION.read_bytes().replace(b"SYN-B1,", b"X" * 3000 + b",")
    with pytest.raises(IngestionError, match="corrections/huge.csv"):
        ingest_bar_file(
            migrated,
            archive,
            huge,
            uri="fixture://demo/1/corrections/huge.csv",
            feed="fixture",
            received_at=CORRECTION_SEEN,
            ready_at=CORRECTION_SEEN,
        )
    assert migrated.info.transaction_status.name == "IDLE"
    assert _attempts(migrated)[-1][0] == "rejected"
    assert _count(migrated, "bar_revision") == BAR_ROWS


def test_a_missing_claim_schema_is_an_ingestion_error_before_any_write(
    migrated: Connection[tuple[Any, ...]], archive: RawArchive, tmp_path: Path
) -> None:
    schema_dir = tmp_path / "schemas"
    schema_dir.mkdir()
    shutil.copy(SCHEMA_DIR / "dataset-manifest.schema.json", schema_dir)
    with pytest.raises(IngestionError, match="extraction.schema.json"):
        _ingest(migrated, archive, MANIFEST, schema_dir=schema_dir)
    assert _count(migrated, "raw_object") == 0
    assert _count(migrated, "ingestion_attempt") == 0


def test_a_non_utf8_note_is_the_notes_rejected_attempt(
    migrated: Connection[tuple[Any, ...]], archive: RawArchive, tmp_path: Path
) -> None:
    def corrupt_note(copy: Path, document: dict[str, Any]) -> None:
        note = copy / "text" / "note-0001.md"
        data = note.read_bytes()[:-1] + b"\xff\n"
        note.write_bytes(data)
        for item in document["inputs"]:
            if item["input_ref"] == "text/note-0001.md":
                item["content_hash"] = hashlib.sha256(data).hexdigest()

    manifest = _manifest_copy(tmp_path, corrupt_note, rehash=True)
    with pytest.raises(IngestionError, match="note-0001.md") as excinfo:
        _ingest(migrated, archive, manifest, schema_dir=SCHEMA_DIR)
    assert "utf-8" in str(excinfo.value).lower()
    attempts = _attempts(migrated)
    assert attempts[-1][0] == "rejected" and attempts[-1][1] is not None
    assert "utf-8" in attempts[-1][1].lower()
    assert [status for status, _ in attempts[:-1]] == ["succeeded"] * (len(attempts) - 1)
    assert _count(migrated, "content_revision") == 0
    assert _count(migrated, "claim") == 0
    assert _count(migrated, "dataset_manifest") == 0


def test_ingest_works_when_the_roles_own_schema_exists(
    db_connection: Connection[tuple[Any, ...]], archive: RawArchive
) -> None:
    """Item 16: with a schema named after the role, unqualified names resolve there."""
    with db_connection.transaction():
        db_connection.execute("CREATE SCHEMA AUTHORIZATION CURRENT_USER")
    apply_migrations(db_connection, discover_migrations(MIGRATIONS_DIR))
    with db_connection.transaction():
        (schema,) = db_connection.execute(
            "SELECT table_schema FROM information_schema.tables WHERE table_name = 'raw_object'"
        ).fetchone() or (None,)
    assert schema == db_connection.info.user
    report = _ingest(db_connection, archive, MANIFEST, schema_dir=SCHEMA_DIR)
    assert report.dataset_registered is True
    assert _count(db_connection, "bar_revision") == BAR_ROWS


def test_a_backwards_clock_step_is_an_error_not_a_rejected_attempt(
    migrated: Connection[tuple[Any, ...]], archive: RawArchive, monkeypatch: pytest.MonkeyPatch
) -> None:
    ticks = iter(
        [
            datetime(2026, 9, 13, 12, 0, 0, tzinfo=UTC),
            datetime(2026, 9, 13, 11, 59, 59, tzinfo=UTC),
            datetime(2026, 9, 13, 11, 59, 58, tzinfo=UTC),
        ]
    )
    monkeypatch.setattr(dataset_module, "_now", lambda: next(ticks))
    with pytest.raises(IngestionError, match="clock"):
        ingest_bar_file(
            migrated,
            archive,
            CORRECTION.read_bytes(),
            uri="fixture://demo/1/corrections/SYN-B1.2026-08-27.csv",
            feed="fixture",
            received_at=CORRECTION_SEEN,
            ready_at=CORRECTION_SEEN,
        )
    assert migrated.info.transaction_status.name == "IDLE"
    assert _count(migrated, "ingestion_attempt") == 0
    assert _count(migrated, "raw_object") == 1
    assert _count(migrated, "bar_revision") == 0


def test_symbols_and_offset_receipt_times_round_trip(
    ingested: tuple[Connection[tuple[Any, ...]], RawArchive],
) -> None:
    connection, _ = ingested
    with connection.transaction():
        symbols = dict(
            connection.execute("SELECT instrument_id, symbol FROM identifier_history").fetchall()
        )
        known_at = connection.execute(
            "SELECT known_at FROM identifier_history WHERE instrument_id = 'SYN-B2'"
        ).fetchone()
        (close, received_at) = connection.execute(
            "SELECT close, received_at FROM bar_revision WHERE instrument_id = 'SYN-A3' AND "
            "price_basis = 'raw' AND interval_start = %s",
            (datetime(2025, 11, 3, 14, 30, tzinfo=UTC),),
        ).fetchone() or (None, None)
    assert symbols["SYN-B1"] == "0KILO" and symbols["SYN-B2"] == "LIMA.B"
    # written as 2025-01-01T00:00:00-05:00 in the fixture
    assert known_at == (datetime(2025, 1, 1, 5, 0, tzinfo=UTC),)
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
    report = _ingest(migrated, archive, MANIFEST, schema_dir=SCHEMA_DIR)
    assert report.dataset_registered is True
    assert _count(migrated, "claim") == 1


# --- the dated index-membership file (issue #40) ------------------------------------------

INDEX_MEMBERSHIP_REF = "instruments/index_membership.csv"
INDEX_HEADER = "instrument_id,index_id,valid_from,valid_to,known_at,source\n"
INDEX_ROWS = (
    "SYN-A1,IDX-NDX,2025-01-01T00:00:00Z,,2025-01-01T00:00:00Z,hand\n"
    "SYN-A2,IDX-NDX,2025-01-01T00:00:00Z,,2025-01-01T00:00:00Z,hand\n"
)
# SYN-A1's binding closed at 2026-03-02 in a row learned the next day: under owner decision 3 of
# 2026-10-14 a revision learned later, stored beside the open row rather than refused as a change
CLOSING_ROW = "SYN-A1,IDX-NDX,2025-01-01T00:00:00Z,2026-03-02T00:00:00Z,2026-03-03T00:00:00Z,hand\n"


def _with_index_membership(rows: str, version: str) -> Callable[[Path, dict[str, Any]], None]:
    """A manifest mutation adding the membership file of `rows` as dataset version `version`;
    `inputs` stays sorted by kind, reference and hash, as the contract hashes it."""

    def mutate(copy: Path, document: dict[str, Any]) -> None:
        data = (INDEX_HEADER + rows).encode("utf-8")
        (copy / INDEX_MEMBERSHIP_REF).write_bytes(data)
        document["dataset_version"] = version
        added = {
            "content_hash": hashlib.sha256(data).hexdigest(),
            "input_kind": "index_membership_file",
            "input_ref": INDEX_MEMBERSHIP_REF,
        }
        document["inputs"] = sorted(
            [*document["inputs"], added],
            key=lambda item: (item["input_kind"], item["input_ref"], item["content_hash"]),
        )
        document["fixture"]["inputs"][INDEX_MEMBERSHIP_REF] = {
            "description": "hand index bindings (issue #40)",
            "media_type": "text/csv",
            "ready_at": "2025-08-14T12:00:00.000000Z",
            "received_at": "2025-08-14T12:00:00.000000Z",
        }

    return mutate


def test_an_index_membership_file_stores_its_rows_once_and_a_later_row_beside_them(
    migrated: Connection[tuple[Any, ...]], archive: RawArchive, tmp_path: Path
) -> None:
    """Issue #40 case 7: the demo dataset plus a two-row membership file, ingested twice, stores
    its rows once (the second attempt reads two existing rows); the next dataset version, the same
    file with one row added, stores only that row. The added row closes SYN-A1's binding in a row
    learned later, so it is a second row of the binding (owner decision 3: `known_at` is part of
    the identity). Each attempt row names the kind."""
    first = _manifest_copy(tmp_path / "a", _with_index_membership(INDEX_ROWS, "1"), rehash=True)
    loads = [_ingest(migrated, archive, first, schema_dir=SCHEMA_DIR) for _ in range(2)]
    later = _manifest_copy(
        tmp_path / "b", _with_index_membership(INDEX_ROWS + CLOSING_ROW, "2"), rehash=True
    )
    loads.append(_ingest(migrated, archive, later, schema_dir=SCHEMA_DIR))
    entries = [
        next(entry for entry in load.inputs if entry.input_kind == "index_membership_file")
        for load in loads
    ]
    assert [(e.rows_read, e.inserted, e.existing) for e in entries] == [
        (2, 2, 0),
        (2, 0, 2),
        (3, 1, 2),
    ]
    january = datetime(2025, 1, 1, tzinfo=UTC)
    with migrated.transaction():
        stored = migrated.execute(
            "SELECT instrument_id, index_id, valid_from, valid_to, known_at, source "
            "FROM index_membership ORDER BY index_membership_id"
        ).fetchall()
        attempts = migrated.execute(
            "SELECT input_kind, status FROM ingestion_attempt WHERE raw_object_hash = ANY(%s) "
            "ORDER BY ingestion_attempt_id",
            (sorted({entry.content_hash for entry in entries}),),
        ).fetchall()
    assert stored == [
        ("SYN-A1", "IDX-NDX", january, None, january, "hand"),
        ("SYN-A2", "IDX-NDX", january, None, january, "hand"),
        (
            "SYN-A1",
            "IDX-NDX",
            january,
            datetime(2026, 3, 2, tzinfo=UTC),
            datetime(2026, 3, 3, tzinfo=UTC),
            "hand",
        ),
    ]
    assert attempts == [("index_membership_file", "succeeded")] * 3
