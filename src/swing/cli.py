"""The `swing` console entry point.

`db upgrade` applies migrations and `ingest` loads a dataset manifest (#2); #5 adds the demo,
replay and verify commands to this same parser. Importing this module and printing help open
no database connection; settings are read from the process environment only when a command
runs.
"""

import argparse
import os
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import psycopg
from psycopg import Connection

from swing.infrastructure.archive import RawArchive
from swing.infrastructure.database import DatabaseSessionError, connect
from swing.infrastructure.migrations import (
    MigrationError,
    MigrationOutcome,
    apply_migrations,
    discover_migrations,
)
from swing.infrastructure.settings import (
    DEFAULT_HOST,
    HOST_VARIABLE,
    REQUIRED_VARIABLES,
    ConfigurationError,
    DatabaseSettings,
)
from swing.ingestion.dataset import IngestionError, ingest_dataset

DEFAULT_MIGRATIONS_DIR = Path("migrations")
DEFAULT_SCHEMA_DIR = Path("schemas")
DEFAULT_RAW_DIR = Path(".local/raw")
RAW_DIR_VARIABLE = "SWING_RAW_DIR"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="swing",
        description="Swing-trade decision support: database and, later, demo commands.",
    )
    commands = parser.add_subparsers(dest="command", required=True, metavar="command")
    db = commands.add_parser("db", help="database schema commands")
    db_commands = db.add_subparsers(dest="db_command", required=True, metavar="subcommand")
    upgrade = db_commands.add_parser(
        "upgrade",
        help="apply pending numbered migrations using the POSTGRES_* environment",
        description=(
            "Apply pending migrations from the migrations directory to the database named "
            f"by {HOST_VARIABLE} (default {DEFAULT_HOST}), {', '.join(REQUIRED_VARIABLES[:-1])} "
            f"and {REQUIRED_VARIABLES[-1]}. Applied files are checked by sha256 and never "
            "re-run; each outcome is printed as soon as it is committed."
        ),
    )
    upgrade.add_argument(
        "--migrations-dir",
        type=Path,
        default=DEFAULT_MIGRATIONS_DIR,
        help="directory of NNNN_name.sql files (default: ./migrations)",
    )
    upgrade.set_defaults(handler=_db_upgrade)
    ingest = commands.add_parser(
        "ingest",
        help="load a dataset manifest's local files into the raw archive and the database",
        description=(
            "Read the manifest, check every input file against its recorded hash, store the "
            "bytes content-addressed under the raw directory, load the rows idempotently and "
            "register the dataset. Identical bytes on a second run create nothing new; a "
            "malformed file is rejected as a whole with its raw object and error kept."
        ),
    )
    ingest.add_argument(
        "--manifest",
        type=Path,
        required=True,
        help="dataset manifest JSON (fixtures/demo/manifest.json)",
    )
    ingest.add_argument(
        "--raw-dir",
        type=Path,
        default=None,
        help=f"raw archive root (default: ${RAW_DIR_VARIABLE} or {DEFAULT_RAW_DIR})",
    )
    ingest.add_argument(
        "--schema-dir",
        type=Path,
        default=DEFAULT_SCHEMA_DIR,
        help="directory of the manifest and claim schemas (default: ./schemas)",
    )
    ingest.set_defaults(handler=_ingest)
    return parser


def _db_upgrade(arguments: argparse.Namespace) -> int:
    settings = DatabaseSettings.from_environment(os.environ)
    migrations = discover_migrations(arguments.migrations_dir)
    with _connect(settings) as connection:
        apply_migrations(connection, migrations, on_outcome=_print_outcome)
    return 0


def _connect(settings: DatabaseSettings) -> Connection[tuple[Any, ...]]:
    """Open the connection; a refused or unreachable server is reported as such, not raw."""
    try:
        return connect(settings)
    except psycopg.OperationalError as error:
        raise DatabaseSessionError(f"database connection failed: {error}") from error


def _print_outcome(outcome: MigrationOutcome) -> None:
    print(f"{outcome.version:04d} {outcome.name} {outcome.status}", flush=True)


def _ingest(arguments: argparse.Namespace) -> int:
    settings = DatabaseSettings.from_environment(os.environ)
    raw_dir = arguments.raw_dir
    if raw_dir is None:
        raw_dir = Path(os.environ.get(RAW_DIR_VARIABLE) or DEFAULT_RAW_DIR)
    archive = RawArchive(raw_dir)
    with _connect(settings) as connection:
        report = ingest_dataset(
            connection, archive, arguments.manifest, schema_dir=arguments.schema_dir
        )
    for item in report.inputs:
        print(
            f"{item.input_kind} {item.input_ref} rows={item.rows_read} inserted={item.inserted} "
            f"existing={item.existing} raw={'stored' if item.raw_created else 'present'}"
        )
    print(
        f"dataset {report.dataset_id} {report.dataset_version} "
        f"manifest_hash={report.manifest_hash} "
        f"{'registered' if report.dataset_registered else 'already registered'}"
    )
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    arguments = parser.parse_args(argv)
    try:
        result: int = arguments.handler(arguments)
    except ConfigurationError as error:
        print(f"swing: {error}", file=sys.stderr)
        return 2
    except (MigrationError, IngestionError, DatabaseSessionError) as error:
        print(f"swing: {error}", file=sys.stderr)
        return 1
    except psycopg.Error as error:
        print(f"swing: database error: {type(error).__name__}: {error}", file=sys.stderr)
        return 1
    return result


if __name__ == "__main__":
    sys.exit(main())
