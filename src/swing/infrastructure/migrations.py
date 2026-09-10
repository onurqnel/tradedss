"""Explicit psycopg migration runner: numbered SQL files, sha256 checksums, one transaction each.

Nothing here runs at import time or on connection; `swing db upgrade` is the only caller.
"""

import hashlib
import re
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final, Literal, final

from psycopg import Connection
from psycopg.pq import TransactionStatus

MIGRATION_FILE_NAME: Final = re.compile(r"^(?P<version>[0-9]{4})_(?P<name>[a-z0-9_]+)\.sql$")
ADVISORY_LOCK_KEY: Final = 7_233_001
"""Session-independent key for `pg_advisory_xact_lock`, so two runners serialise."""

SCHEMA_MIGRATION_DDL: Final = (
    "CREATE TABLE IF NOT EXISTS schema_migration ("
    "version integer PRIMARY KEY, "
    "name text NOT NULL, "
    "checksum text NOT NULL, "
    "applied_at timestamptz NOT NULL)"
)


class MigrationError(Exception):
    """Base class of the runner's own failures; SQL errors propagate as psycopg errors."""


class MigrationDiscoveryError(MigrationError):
    """The directory is missing, empty, or its file names are not contiguous 0001_name.sql."""


class MigrationChecksumError(MigrationError):
    """An applied migration file has changed; applied files are immutable."""


@final
@dataclass(frozen=True, slots=True)
class Migration:
    version: int
    name: str
    path: Path
    sql: str
    checksum: str


@final
@dataclass(frozen=True, slots=True)
class MigrationOutcome:
    version: int
    name: str
    status: Literal["applied", "skipped"]


def discover_migrations(directory: Path) -> tuple[Migration, ...]:
    """Read `NNNN_name.sql` files; versions must be exactly 1..n with no gap or duplicate."""
    if not directory.is_dir():
        raise MigrationDiscoveryError(f"migration directory {directory} does not exist")
    found: dict[int, Migration] = {}
    for path in sorted(directory.iterdir()):
        if path.suffix != ".sql":
            continue
        match = MIGRATION_FILE_NAME.fullmatch(path.name)
        if match is None:
            raise MigrationDiscoveryError(
                f"{path.name} is not a migration file name of the form 0001_name.sql"
            )
        version = int(match["version"])
        if version in found:
            raise MigrationDiscoveryError(
                f"version {version:04d} appears twice: {found[version].path.name} and {path.name}"
            )
        data = path.read_bytes()
        found[version] = Migration(
            version=version,
            name=match["name"],
            path=path,
            sql=data.decode("utf-8"),
            checksum=hashlib.sha256(data).hexdigest(),
        )
    if not found:
        raise MigrationDiscoveryError(f"no migration file in {directory}")
    expected = list(range(1, len(found) + 1))
    if sorted(found) != expected:
        raise MigrationDiscoveryError(
            f"migration versions must be contiguous from 0001; found {sorted(found)}"
        )
    return tuple(found[version] for version in expected)


def apply_migrations(
    connection: Connection[tuple[Any, ...]], migrations: Sequence[Migration]
) -> tuple[MigrationOutcome, ...]:
    """Apply each pending file and its version record together; skip identical applied ones.

    The connection must be idle (no open transaction) so that every file commits on its
    own; a failing file rolls back with its record and stops the run.
    """
    if not migrations:
        raise MigrationDiscoveryError("no migration to apply")
    if connection.info.transaction_status != TransactionStatus.IDLE:
        raise MigrationError("the migration connection must not have an open transaction")
    with connection.transaction():
        connection.execute(SCHEMA_MIGRATION_DDL)
    outcomes: list[MigrationOutcome] = []
    for migration in migrations:
        with connection.transaction():
            connection.execute("SELECT pg_advisory_xact_lock(%s)", (ADVISORY_LOCK_KEY,))
            row = connection.execute(
                "SELECT checksum FROM schema_migration WHERE version = %s", (migration.version,)
            ).fetchone()
            if row is not None:
                applied_checksum = str(row[0])
                if applied_checksum != migration.checksum:
                    raise MigrationChecksumError(
                        f"migration {migration.version:04d}_{migration.name} was applied with "
                        f"checksum {applied_checksum} but the file now hashes to "
                        f"{migration.checksum}; applied migrations are immutable"
                    )
                outcomes.append(MigrationOutcome(migration.version, migration.name, "skipped"))
                continue
            # A plain str with no parameters goes through the simple query protocol, so the
            # file may hold many statements and '%' stays literal.
            connection.execute(migration.sql)
            connection.execute(
                "INSERT INTO schema_migration (version, name, checksum, applied_at) "
                "VALUES (%s, %s, %s, now())",
                (migration.version, migration.name, migration.checksum),
            )
            outcomes.append(MigrationOutcome(migration.version, migration.name, "applied"))
    return tuple(outcomes)
