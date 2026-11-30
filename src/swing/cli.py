"""The `swing` console entry point.

Importing this module and printing help open no database connection and read no clock or git.
One error boundary: exit 2 for a usage error or a missing or malformed setting, 1 for everything
else, never a traceback. An untrusted text the commands print, an error message included, passes
`printable_text`; catching `UnicodeError` is the backstop for a text that still cannot be encoded.
"""

import argparse
import os
import sys
from collections.abc import Sequence
from datetime import datetime
from pathlib import Path

import psycopg

from swing.calculation.contracts import ContractError
from swing.calculation.numeric import NumericPolicyError
from swing.calculation.timebase import TimePolicyError, parse_instant_text
from swing.calculation.track import verify_chain
from swing.infrastructure.archive import RawArchive, RawArchiveError
from swing.infrastructure.calendars import CalendarFileError, load_calendar_file
from swing.infrastructure.database import DatabaseSessionError, StoredRecordConflict, connect
from swing.infrastructure.migrations import (
    MigrationError,
    MigrationOutcome,
    apply_migrations,
    discover_migrations,
)
from swing.infrastructure.provenance import ProvenanceError, run_context
from swing.infrastructure.settings import (
    DEFAULT_HOST,
    HOST_VARIABLE,
    REQUIRED_VARIABLES,
    ConfigurationError,
    DatabaseSettings,
)
from swing.infrastructure.setups import SetupFileError
from swing.infrastructure.track import DatabaseTrack, directory_entries, directory_time_stamps
from swing.ingestion.dataset import IngestionError, ingest_dataset, load_manifest
from swing.replay.original import ReplayStatus
from swing.replay.record import RecordError
from swing.reporting.artifacts import ArtifactError
from swing.runs import (
    CommandError,
    printable_text,
    run_demo,
    run_measure,
    run_replay,
    run_verify,
)

DEFAULT_MIGRATIONS_DIR = Path("migrations")
DEFAULT_SCHEMA_DIR = Path("schemas")
DEFAULT_RAW_DIR = Path(".local/raw")
DEFAULT_ARTIFACT_DIR = Path("artifacts")
DEFAULT_SETUP = Path("setups/base_reclaim_v1.json")
DEFAULT_CALENDAR = Path("calendars/nyse-v1.json")
RAW_DIR_VARIABLE = "SWING_RAW_DIR"
ARTIFACT_DIR_VARIABLE = "SWING_ARTIFACT_DIR"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="swing",
        description=(
            "Swing-trade decision support: the database, ingestion, the offline demo "
            "(demo, replay, verify), the forward-return measurement (measure) and the track "
            "record's check (track verify)."
        ),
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
    _raw_dir_argument(ingest)
    ingest.add_argument(
        "--schema-dir",
        type=Path,
        default=DEFAULT_SCHEMA_DIR,
        help="directory of the manifest and claim schemas (default: ./schemas)",
    )
    ingest.set_defaults(handler=_ingest)
    _demo_parser(commands)
    _replay_parser(commands)
    verify = commands.add_parser(
        "verify",
        help="compare the canonical results of two artifact sets",
        description=(
            "Read each set's result.json, check that it is canonical and hashes to the hash its "
            "run.json or replay.json records, and compare the two documents. Exit 0 when they "
            "are equal; exit 1 listing every differing path with both values, or naming the "
            "status of a side that has no result."
        ),
    )
    verify.add_argument("--left", type=Path, required=True, help="an artifact set (demo or replay)")
    verify.add_argument(
        "--right", type=Path, required=True, help="an artifact set (demo or replay)"
    )
    verify.set_defaults(handler=_verify)
    _measure_parser(commands)
    _track_parser(commands)
    return parser


def _track_parser(commands: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    track = commands.add_parser("track", help="track record commands")
    track_commands = track.add_subparsers(dest="track_command", required=True, metavar="subcommand")
    verify = track_commands.add_parser(
        "verify",
        help="check one setup's track record chain and print its counts",
        description=(
            "Read the setup's track record entries and the time stamp tokens beside them from a "
            "directory (each *.json and *.tst, and each *.json.gz and *.tst.gz as the bucket's "
            "download gives it) or from the database (POSTGRES_*), recompute each entry's hash "
            "and check each link in the order of session, then version, and each token's "
            "imprint against its entry's hash. Print each token's time, then the counts "
            "(entries, first and last session, the calendar's sessions without an entry, "
            "signals, each signal's last stated outcome, entries with and without a token), or "
            "name the first entry that fails, never an instrument or a price. The token's "
            "signature is not checked here (openssl ts -verify). Exit 0 only for an intact chain "
            "of at least one entry; with none, print 'no entries' and exit 1."
        ),
    )
    verify.add_argument("--setup-id", required=True, help="the setup whose chain is checked")
    source = verify.add_mutually_exclusive_group(required=True)
    source.add_argument("--dir", type=Path, help="a directory holding the setup's entries")
    source.add_argument(
        "--database", action="store_true", help="the database's entries, through POSTGRES_*"
    )
    verify.add_argument(
        "--calendar",
        type=Path,
        default=DEFAULT_CALENDAR,
        help=f"versioned session calendar file (default: {DEFAULT_CALENDAR})",
    )
    verify.add_argument(
        "--schema-dir",
        type=Path,
        default=DEFAULT_SCHEMA_DIR,
        help="directory of the calendar schema (default: ./schemas)",
    )
    verify.set_defaults(handler=_track_verify)


def _measure_parser(commands: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    measure = commands.add_parser(
        "measure",
        help="measure the watchlists' forward returns on a later dataset, without a database",
        description=(
            "Read every original run set under --runs and the later dataset's total-return "
            "bars, and write forward.json and forward.csv: each watchlist row's return 5, 10 "
            "and 20 sessions after its run's session against the run's benchmark and its "
            "universe's mean, each horizon's session series with its Newey-West standard error, "
            "and the verdict of the rule fixed before the first real measurement. Runs of two "
            "setups, two runs of one session and runs of another feed or calendar are refused "
            "by name."
        ),
    )
    measure.add_argument(
        "--runs", type=Path, required=True, help="a directory holding one run set per directory"
    )
    measure.add_argument(
        "--manifest", type=Path, required=True, help="the later dataset's manifest JSON"
    )
    measure.add_argument("--output", type=Path, required=True, help="the measure set's directory")
    measure.add_argument(
        "--schema-dir",
        type=Path,
        default=DEFAULT_SCHEMA_DIR,
        help="directory of the manifest and calendar schemas (default: ./schemas)",
    )
    measure.add_argument(
        "--calendar",
        type=Path,
        default=DEFAULT_CALENDAR,
        help=f"versioned session calendar file (default: {DEFAULT_CALENDAR})",
    )
    measure.set_defaults(handler=_measure)


def _raw_dir_argument(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--raw-dir",
        type=Path,
        default=None,
        help=f"raw archive root (default: ${RAW_DIR_VARIABLE} or {DEFAULT_RAW_DIR})",
    )


def _demo_parser(commands: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    demo = commands.add_parser(
        "demo",
        help="run the offline demo: ingest, evaluate, store the run and write its artifacts",
        description=(
            "Check the output directory, ingest the manifest's files, archive the session "
            "calendar and the corporate actions, evaluate stages 1-6 through the recorded-input "
            "path the replay uses, store the run in one transaction and write run.json, "
            "result.json, report.json, report.html and setup.json. The cutoffs default to the "
            "manifest's fixture block; the database settings come from POSTGRES_*."
        ),
    )
    demo.add_argument("--manifest", type=Path, required=True, help="dataset manifest JSON")
    demo.add_argument(
        "--output",
        type=Path,
        default=None,
        help=f"artifact directory (default: ${ARTIFACT_DIR_VARIABLE}/demo or artifacts/demo)",
    )
    _raw_dir_argument(demo)
    demo.add_argument(
        "--schema-dir",
        type=Path,
        default=DEFAULT_SCHEMA_DIR,
        help="directory of the manifest, claim, setup and calendar schemas (default: ./schemas)",
    )
    demo.add_argument(
        "--setup",
        type=Path,
        default=DEFAULT_SETUP,
        help=f"versioned setup file (default: {DEFAULT_SETUP})",
    )
    demo.add_argument(
        "--calendar",
        type=Path,
        default=DEFAULT_CALENDAR,
        help=f"versioned session calendar file (default: {DEFAULT_CALENDAR})",
    )
    demo.add_argument(
        "--snapshot-as-of",
        type=_instant,
        default=None,
        help="daily cutoff (default: the manifest's fixture.cutoff.suggested_as_of)",
    )
    demo.add_argument(
        "--as-of",
        type=_instant,
        default=None,
        help=(
            "stage-6 cutoff, the run's information boundary (default: the manifest's "
            "fixture.cutoff.suggested_reclaim_as_of)"
        ),
    )
    demo.set_defaults(handler=_demo)


def _replay_parser(commands: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    replay = commands.add_parser(
        "replay",
        help="replay a recorded run from the raw archive, without a database",
        description=(
            "Load run.json, resolve every recorded input by content hash from the raw archive, "
            "run the same engine and write replay.json, report.json, report.html, setup.json "
            "and, when a result exists, result.json. Exit 0 only when the replay reproduces the "
            "recorded result hash; the report labels it an observation, not a live signal."
        ),
    )
    replay.add_argument(
        "--run-manifest", type=Path, required=True, help="the run.json of a demo artifact set"
    )
    replay.add_argument(
        "--output",
        type=Path,
        default=None,
        help=f"artifact directory (default: ${ARTIFACT_DIR_VARIABLE}/replay or artifacts/replay)",
    )
    _raw_dir_argument(replay)
    replay.add_argument(
        "--schema-dir",
        type=Path,
        default=DEFAULT_SCHEMA_DIR,
        help="directory of the setup schema (default: ./schemas)",
    )
    replay.add_argument(
        "--setup",
        type=Path,
        default=None,
        help="setup file (default: the setup.json beside --run-manifest, the setup the run froze)",
    )
    replay.set_defaults(handler=_replay)


def _instant(text: str) -> datetime:
    try:
        return parse_instant_text(text)
    except TimePolicyError as error:
        raise argparse.ArgumentTypeError(str(error)) from None


def _raw_dir(value: Path | None) -> Path:
    return value if value is not None else Path(os.environ.get(RAW_DIR_VARIABLE) or DEFAULT_RAW_DIR)


def _output(value: Path | None, name: str) -> Path:
    if value is not None:
        return value
    return Path(os.environ.get(ARTIFACT_DIR_VARIABLE) or DEFAULT_ARTIFACT_DIR) / name


def _db_upgrade(arguments: argparse.Namespace) -> int:
    settings = DatabaseSettings.from_environment(os.environ)
    migrations = discover_migrations(arguments.migrations_dir)
    with connect(settings) as connection:
        apply_migrations(connection, migrations, on_outcome=_print_outcome)
    return 0


def _print_outcome(outcome: MigrationOutcome) -> None:
    print(f"{outcome.version:04d} {outcome.name} {outcome.status}", flush=True)


def _ingest(arguments: argparse.Namespace) -> int:
    settings = DatabaseSettings.from_environment(os.environ)
    loaded = load_manifest(arguments.manifest, schema_dir=arguments.schema_dir)
    archive = RawArchive(_raw_dir(arguments.raw_dir))
    with connect(settings) as connection:
        report = ingest_dataset(connection, archive, loaded, schema_dir=arguments.schema_dir)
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


def _demo(arguments: argparse.Namespace) -> int:
    settings = DatabaseSettings.from_environment(os.environ)
    result = run_demo(
        manifest=arguments.manifest,
        output=_output(arguments.output, "demo"),
        raw_dir=_raw_dir(arguments.raw_dir),
        schema_dir=arguments.schema_dir,
        setup_path=arguments.setup,
        calendar_path=arguments.calendar,
        settings=settings,
        context=run_context(),
        snapshot_as_of=arguments.snapshot_as_of,
        as_of=arguments.as_of,
    )
    print(f"demo run {result.calculation_run_id} stored, result_hash={result.result_hash}")
    print(
        f"candidates={result.candidates} events recorded by this run={result.events_recorded_here} "
        f"already recorded={result.events_recorded_before}"
    )
    print(f"raw archive {printable_text(str(result.raw_dir))}")
    print(f"artifacts {printable_text(str(result.output))}")
    return 0


def _replay(arguments: argparse.Namespace) -> int:
    result = run_replay(
        run_manifest=arguments.run_manifest,
        output=_output(arguments.output, "replay"),
        raw_dir=_raw_dir(arguments.raw_dir),
        schema_dir=arguments.schema_dir,
        setup_path=arguments.setup,
        context=run_context(),
    )
    print(f"replay {result.replay_run_id}: {result.status.value}")
    for problem in result.problems:
        print(f"  {printable_text(problem)}")
    print(f"artifacts {printable_text(str(result.output))}")
    return 0 if result.status is ReplayStatus.REPRODUCED else 1


def _verify(arguments: argparse.Namespace) -> int:
    outcome = run_verify(arguments.left, arguments.right)
    for line in outcome.lines:
        print(line)
    return 0 if outcome.equal else 1


def _measure(arguments: argparse.Namespace) -> int:
    result = run_measure(
        runs=arguments.runs,
        manifest=arguments.manifest,
        output=arguments.output,
        schema_dir=arguments.schema_dir,
        calendar_path=arguments.calendar,
    )
    for line in result.lines:
        print(line)
    print(f"artifacts {printable_text(str(result.output))}")
    return 0


def _track_verify(arguments: argparse.Namespace) -> int:
    calendar = load_calendar_file(arguments.calendar, schema_dir=arguments.schema_dir)
    if arguments.database:
        with connect(DatabaseSettings.from_environment(os.environ)) as connection:
            track = DatabaseTrack(connection)
            entries = track.entries(arguments.setup_id)
            tokens = track.time_stamps(arguments.setup_id)
    else:
        entries = directory_entries(arguments.dir)
        tokens = directory_time_stamps(arguments.dir)
    check = verify_chain(arguments.setup_id, entries, calendar, tokens)
    for line in check.lines:
        print(printable_text(line))
    return 0 if check.intact else 1


# the failures a command reports as exit 1; a missing or malformed setting is its exit 2
FAILURES = (
    MigrationError,
    IngestionError,
    DatabaseSessionError,
    RecordError,
    SetupFileError,
    CalendarFileError,
    RawArchiveError,
    StoredRecordConflict,
    ContractError,
    NumericPolicyError,
    TimePolicyError,
    ProvenanceError,
    ArtifactError,
    CommandError,
    OSError,
    UnicodeError,
    psycopg.Error,
)


def exit_code(error: Exception) -> int | None:
    """The exit status a command ends with on `error`: 2 for a missing or malformed setting, 1
    for any other failure it reports, None for an error no command reports (a traceback)."""
    if isinstance(error, ConfigurationError):
        return 2
    return 1 if isinstance(error, FAILURES) else None


def failure_text(error: Exception) -> str:
    """The text a command prints for a failure it reports."""
    if isinstance(error, psycopg.Error):
        return f"database error: {type(error).__name__}: {printable_text(str(error))}"
    return printable_text(str(error))


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    arguments = parser.parse_args(argv)
    try:
        result: int = arguments.handler(arguments)
    except Exception as error:
        code = exit_code(error)
        if code is None:
            raise
        print(f"swing: {failure_text(error)}", file=sys.stderr)
        return code
    return result


if __name__ == "__main__":
    sys.exit(main())
