"""Independent references for migration discovery and the psycopg migration runner.

The checksum expectation is `sha256sum` over the literal file bytes (worklog 2026-09-10);
the table list is the DDL of `migrations/0001_core.sql` read as a specification.
"""

import hashlib
import threading
import time
from pathlib import Path
from typing import Any

import pytest
from psycopg import Connection, errors

from swing.infrastructure.database import connect
from swing.infrastructure.migrations import (
    ADVISORY_LOCK_KEY,
    SCHEMA_MIGRATION_DDL,
    MigrationChecksumError,
    MigrationDiscoveryError,
    MigrationError,
    MigrationOutcome,
    apply_migrations,
    discover_migrations,
)
from swing.infrastructure.settings import DatabaseSettings

MIGRATIONS_DIR = Path(__file__).resolve().parents[2] / "migrations"
PROBE_SQL = "CREATE TABLE probe (id integer PRIMARY KEY);\n"
PROBE_CHECKSUM = "dd7a46da58364dabfdb9d26645e7a8369d6f7c8df5fd61cd369257952d050f54"

CORE_TABLES = {
    "instrument",
    "identifier_history",
    "sector_membership",
    "market_session",
    "raw_object",
    "bar_revision",
    "setup_version",
    "dataset_manifest",
    "dataset_manifest_input",
    "calculation_run",
    "setup_instance",
    "feature_value",
    "signal_event",
}

# migrations/0002_ingestion_text.sql (issue #2).
INGESTION_TEXT_TABLES = {
    "ingestion_attempt",
    "source",
    "content_revision",
    "extraction_run",
    "claim",
}


def _tables(connection: Connection[tuple[Any, ...]]) -> set[str]:
    rows = connection.execute(
        "SELECT table_name FROM information_schema.tables "
        "WHERE table_schema = 'public' AND table_type = 'BASE TABLE'"
    ).fetchall()
    connection.commit()
    return {str(row[0]) for row in rows}


def _columns(connection: Connection[tuple[Any, ...]]) -> list[tuple[Any, ...]]:
    rows = connection.execute(
        "SELECT table_name, column_name, data_type, is_nullable, column_default "
        "FROM information_schema.columns WHERE table_schema = 'public' "
        "ORDER BY table_name, ordinal_position"
    ).fetchall()
    connection.commit()
    return rows


def _applied(connection: Connection[tuple[Any, ...]]) -> list[tuple[Any, ...]]:
    rows = connection.execute(
        "SELECT version, name, checksum FROM schema_migration ORDER BY version"
    ).fetchall()
    connection.commit()
    return rows


def test_discovery_reads_the_repository_migrations() -> None:
    migrations = discover_migrations(MIGRATIONS_DIR)
    assert [(m.version, m.name) for m in migrations] == [(1, "core"), (2, "ingestion_text")]
    assert migrations[0].checksum == hashlib.sha256(migrations[0].path.read_bytes()).hexdigest()
    assert "BEGIN" not in migrations[0].sql.upper().split()
    assert "COMMIT" not in migrations[0].sql.upper().split()


def test_checksum_is_the_sha256_of_the_file_bytes(tmp_path: Path) -> None:
    (tmp_path / "0001_probe.sql").write_text(PROBE_SQL, encoding="utf-8", newline="\n")
    (migration,) = discover_migrations(tmp_path)
    assert migration.checksum == PROBE_CHECKSUM
    assert migration.version == 1
    assert migration.name == "probe"


@pytest.mark.parametrize(
    "names",
    [
        (),
        ("0001_a.sql", "0003_b.sql"),
        ("0002_a.sql",),
        ("0001_a.sql", "0001_b.sql"),
        ("01_a.sql",),
        ("0001-a.sql",),
        ("0001_A.sql",),
    ],
)
def test_discovery_rejects_gaps_duplicates_and_bad_names(
    tmp_path: Path, names: tuple[str, ...]
) -> None:
    for name in names:
        (tmp_path / name).write_text(PROBE_SQL, encoding="utf-8")
    with pytest.raises(MigrationDiscoveryError):
        discover_migrations(tmp_path)


def test_a_missing_directory_is_a_discovery_error(tmp_path: Path) -> None:
    with pytest.raises(MigrationDiscoveryError):
        discover_migrations(tmp_path / "absent")


@pytest.mark.postgres
def test_upgrade_creates_the_core_tables(db_connection: Connection[tuple[Any, ...]]) -> None:
    assert _tables(db_connection) == set()
    outcomes = apply_migrations(db_connection, discover_migrations(MIGRATIONS_DIR))
    assert [(o.version, o.name, o.status) for o in outcomes] == [
        (1, "core", "applied"),
        (2, "ingestion_text", "applied"),
    ]
    assert _tables(db_connection) == CORE_TABLES | INGESTION_TEXT_TABLES | {"schema_migration"}
    assert _applied(db_connection) == [
        (
            version,
            name,
            hashlib.sha256((MIGRATIONS_DIR / f"{version:04d}_{name}.sql").read_bytes()).hexdigest(),
        )
        for version, name in ((1, "core"), (2, "ingestion_text"))
    ]


@pytest.mark.postgres
def test_a_second_run_changes_nothing(db_connection: Connection[tuple[Any, ...]]) -> None:
    migrations = discover_migrations(MIGRATIONS_DIR)
    apply_migrations(db_connection, migrations)
    columns_before = _columns(db_connection)
    applied_before = _applied(db_connection)
    outcomes = apply_migrations(db_connection, migrations)
    assert [o.status for o in outcomes] == ["skipped", "skipped"]
    assert _columns(db_connection) == columns_before
    assert _applied(db_connection) == applied_before
    assert len(columns_before) > 0


@pytest.mark.postgres
def test_a_changed_applied_migration_is_rejected(
    db_connection: Connection[tuple[Any, ...]], tmp_path: Path
) -> None:
    copy = tmp_path / "0001_core.sql"
    copy.write_bytes((MIGRATIONS_DIR / "0001_core.sql").read_bytes())
    apply_migrations(db_connection, discover_migrations(tmp_path))
    applied_before = _applied(db_connection)
    with copy.open("ab") as handle:
        handle.write(b"-- edited after it was applied\n")
    with pytest.raises(MigrationChecksumError, match="0001"):
        apply_migrations(db_connection, discover_migrations(tmp_path))
    assert _applied(db_connection) == applied_before
    assert _tables(db_connection) == CORE_TABLES | {"schema_migration"}


@pytest.mark.postgres
def test_a_failing_migration_leaves_no_record_and_no_partial_table(
    db_connection: Connection[tuple[Any, ...]], tmp_path: Path
) -> None:
    (tmp_path / "0001_core.sql").write_bytes((MIGRATIONS_DIR / "0001_core.sql").read_bytes())
    (tmp_path / "0002_broken.sql").write_text(
        "CREATE TABLE partial_probe (id integer PRIMARY KEY);\nINSERT INTO nowhere VALUES (1);\n",
        encoding="utf-8",
    )
    with pytest.raises(errors.UndefinedTable):
        apply_migrations(db_connection, discover_migrations(tmp_path))
    assert "partial_probe" not in _tables(db_connection)
    assert [row[0] for row in _applied(db_connection)] == [1]
    assert db_connection.execute("SELECT 1").fetchone() == (1,)


@pytest.mark.postgres
def test_an_open_transaction_is_refused(db_connection: Connection[tuple[Any, ...]]) -> None:
    db_connection.execute("SELECT 1")
    with pytest.raises(MigrationError):
        apply_migrations(db_connection, discover_migrations(MIGRATIONS_DIR))
    db_connection.rollback()
    assert _tables(db_connection) == set()


@pytest.mark.postgres
def test_percent_in_migration_text_is_literal(
    db_connection: Connection[tuple[Any, ...]], tmp_path: Path
) -> None:
    (tmp_path / "0001_pct.sql").write_text(
        "CREATE TABLE pct (t text CHECK (t LIKE '%x'));\nINSERT INTO pct VALUES ('100%x');\n",
        encoding="utf-8",
    )
    apply_migrations(db_connection, discover_migrations(tmp_path))
    assert db_connection.execute("SELECT t FROM pct").fetchone() == ("100%x",)


@pytest.mark.postgres
def test_a_second_runner_waits_for_the_lock_and_then_skips(
    isolated_database: DatabaseSettings,
) -> None:
    """Two runners serialise: the second blocks on the advisory lock and never applies twice.

    The holder plays the first runner inside one open transaction (lock, DDL, version
    row); the real runner on a second connection must wait as a `Lock` in
    `pg_stat_activity` and, once the holder commits, report `skipped`.
    """
    migration = discover_migrations(MIGRATIONS_DIR)[0]
    outcomes: list[tuple[MigrationOutcome, ...]] = []
    with connect(isolated_database) as holder, connect(isolated_database) as second:
        with holder.transaction():
            holder.execute(SCHEMA_MIGRATION_DDL)
        with holder.transaction():
            holder.execute("SELECT pg_advisory_xact_lock(%s)", (ADVISORY_LOCK_KEY,))
            holder.execute(migration.sql)
            holder.execute(
                "INSERT INTO schema_migration (version, name, checksum, applied_at) "
                "VALUES (%s, %s, %s, now())",
                (migration.version, migration.name, migration.checksum),
            )
            runner = threading.Thread(
                target=lambda: outcomes.append(apply_migrations(second, (migration,)))
            )
            runner.start()
            waited_on_lock = False
            for _ in range(200):
                row = holder.execute(
                    "SELECT wait_event_type FROM pg_stat_activity WHERE pid = %s",
                    (second.info.backend_pid,),
                ).fetchone()
                if row is not None and row[0] == "Lock":
                    waited_on_lock = True
                    break
                time.sleep(0.05)
            assert waited_on_lock, "the second runner did not block on the advisory lock"
            assert runner.is_alive()
            assert holder.execute("SELECT count(*) FROM schema_migration").fetchone() == (1,)
        runner.join(timeout=10)
        assert not runner.is_alive()
        assert outcomes == [(MigrationOutcome(1, "core", "skipped"),)]
        assert _applied(holder) == [(1, "core", migration.checksum)]
        assert _tables(holder) == CORE_TABLES | {"schema_migration"}
