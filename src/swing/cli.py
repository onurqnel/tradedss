"""The `swing` console entry point.

`db upgrade` is the only command; #5 adds the application commands to this same parser.
Importing this module and printing help open no database connection; settings are read
from the process environment only when a command runs.
"""

import argparse
import os
import sys
from collections.abc import Sequence
from pathlib import Path

import psycopg

from swing.infrastructure.database import connect
from swing.infrastructure.migrations import (
    MigrationError,
    apply_migrations,
    discover_migrations,
)
from swing.infrastructure.settings import ConfigurationError, DatabaseSettings

DEFAULT_MIGRATIONS_DIR = Path("migrations")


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
            "by POSTGRES_HOST (default 127.0.0.1), POSTGRES_PORT, POSTGRES_DB, POSTGRES_USER "
            "and POSTGRES_PASSWORD. Applied files are checked by sha256 and never re-run."
        ),
    )
    upgrade.add_argument(
        "--migrations-dir",
        type=Path,
        default=DEFAULT_MIGRATIONS_DIR,
        help="directory of NNNN_name.sql files (default: ./migrations)",
    )
    upgrade.set_defaults(handler=_db_upgrade)
    return parser


def _db_upgrade(arguments: argparse.Namespace) -> int:
    settings = DatabaseSettings.from_environment(os.environ)
    migrations = discover_migrations(arguments.migrations_dir)
    with connect(settings) as connection:
        outcomes = apply_migrations(connection, migrations)
    for outcome in outcomes:
        print(f"{outcome.version:04d} {outcome.name} {outcome.status}")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    arguments = parser.parse_args(argv)
    try:
        result: int = arguments.handler(arguments)
    except ConfigurationError as error:
        print(f"swing: {error}", file=sys.stderr)
        return 2
    except MigrationError as error:
        print(f"swing: {error}", file=sys.stderr)
        return 1
    except psycopg.OperationalError as error:
        print(f"swing: database connection failed: {error}", file=sys.stderr)
        return 1
    return result


if __name__ == "__main__":
    sys.exit(main())
