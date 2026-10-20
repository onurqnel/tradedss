"""The evening job: once per trading session, unattended, the fetch, `swing demo` and the publish.

It runs the evening of `d`, the last session whose daily bar is final, only before the session
after `d` opens and only when no run for `d` is stored, so every later fire skips with its reason.
The fetch and the demo run in this process: each call is handed only its own secret (the key pair
as the fetch's headers, the database settings to the demo, the job user's password to the
sign-in), and the evening ends in one status line built from their typed results, which never
holds a key byte. Every text printed beside it has the job's secret values cut out.
"""

import hmac
import os
import sys
import tempfile
import urllib.request
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Final, final

import fetch_alpaca
from fastapi import FastAPI, Request
from fastapi.responses import PlainTextResponse
from fetch_alpaca import Fetched

from swing.calculation.reasons import StageStatus
from swing.calculation.session_calendar import (
    FINAL_AFTER,
    SessionCalendar,
    final_session,
    market_session,
    next_session,
)
from swing.calculation.timebase import canonical_instant_text, local_instant, packaged_zone
from swing.cli import exit_code, failure_text
from swing.infrastructure.archive import RawArchive, RawArchiveError
from swing.infrastructure.calendars import load_calendar_file
from swing.infrastructure.database import connect, try_session_lock
from swing.infrastructure.migrations import apply_migrations, discover_migrations
from swing.infrastructure.provenance import run_context
from swing.infrastructure.results import stored_run_for
from swing.infrastructure.settings import DatabaseSettings
from swing.infrastructure.setups import load_setup_file
from swing.infrastructure.supabase import (
    StorageError,
    SupabaseEvenings,
    SupabaseStorage,
    publish_run,
    sign_in,
)
from swing.ingestion import alpaca
from swing.reporting.artifacts import ArtifactError
from swing.runs import DemoResult, printable_text, run_demo

ROOT: Final = Path(__file__).resolve().parents[1]
SETUP: Final = ROOT / "setups" / "leader_reclaim_v1.json"
CALENDAR: Final = ROOT / "calendars" / "nyse-v1.json"
SCHEMA_DIR: Final = ROOT / "schemas"
MIGRATIONS_DIR: Final = ROOT / "migrations"
# the job's session advisory lock, held through a fire; the migrations hold 7233001
LOCK_KEY: Final = 7_233_002
INPUTS_BUCKET: Final = "inputs"
SUPABASE_VARIABLES: Final = (
    "SUPABASE_URL",
    "SUPABASE_PUBLISHABLE_KEY",
    "SUPABASE_JOB_EMAIL",
    "SUPABASE_JOB_PASSWORD",
)
SECRET_VARIABLES: Final = (
    *fetch_alpaca.KEY_VARIABLES,
    "POSTGRES_PASSWORD",
    "SUPABASE_JOB_PASSWORD",
    "CRON_SECRET",
)
_GATE_STATES: Final = {StageStatus.PASS: "open", StageStatus.FAIL: "closed"}


@final
@dataclass(frozen=True, slots=True)
class Run:
    """Run the evening of `d`; `next_session` opens after the run."""

    d: date
    next_session: date


@final
@dataclass(frozen=True, slots=True)
class Skip:
    reason: str


@final
@dataclass(frozen=True, slots=True)
class Outcome:
    """An evening's one status line, and whether the evening failed."""

    line: str
    failed: bool


def decide(calendar: SessionCalendar, now: datetime, *, done: Callable[[date], bool]) -> Run | Skip:
    """Run `d` from its final instant until the next session opens, once: `done` answers whether a
    run for a session is stored."""
    d = final_session(calendar, now)
    after = next_session(calendar, d)
    session = market_session(calendar, after)
    assert session is not None and session.open_at is not None and session.close_at is not None
    if session.open_at <= now:
        if now < session.close_at:
            return Skip(
                f"{after} opened at {canonical_instant_text(session.open_at)}: the run for {d} "
                "was due before it"
            )
        final_at = local_instant(after, FINAL_AFTER, packaged_zone(calendar.time_zone))
        return Skip(f"{after} closed, but it is final only at {canonical_instant_text(final_at)}")
    if done(d):
        return Skip(f"a run for {d} exists")
    return Run(d, after)


def publish_evening(storage: SupabaseStorage, fetched: Fetched, result: DemoResult) -> None:
    """The evening set first, so it is listed even when the evidence fails; then the run's
    evidence, the objects both steps archived and the dataset."""
    members = {path.name: path.read_bytes() for path in sorted(result.output.iterdir())}
    SupabaseEvenings(storage).publish(fetched.dataset.name, members)
    publish_run(
        storage,
        dataset=fetched.dataset,
        archive=RawArchive(result.raw_dir),
        stored=fetched.stored | result.stored,
    )


def run_decided(
    run: Run,
    environ: Mapping[str, str],
    *,
    settings: DatabaseSettings,
    clock: Callable[[], datetime],
    work: Path,
    fetch: Callable[..., Fetched] = fetch_alpaca.fetch,
    demo: Callable[..., DemoResult] = run_demo,
    publish: Callable[[SupabaseStorage, Fetched, DemoResult], None] = publish_evening,
    transport: urllib.request.BaseHandler | None = None,
) -> Outcome:
    """The evening of a decided run: the owner's inputs from Storage, the fetch, the demo, then
    the publish; a failed step ends the evening there, named in its status line."""
    variables = (*fetch_alpaca.KEY_VARIABLES, *SUPABASE_VARIABLES)
    missing = [name for name in variables if not environ.get(name)]
    if missing:
        print(f"evening: fetch: set {' and '.join(missing)} for this job", file=sys.stderr)
        return Outcome(_line(run.d, fetch=2), failed=True)
    try:
        storage = _storage(environ, transport)
        fetched = fetch(
            _inputs(storage, work / "input"),
            headers=fetch_alpaca.key_headers(environ),
            opener=alpaca.data_opener(),
            clock=clock,
            output_root=work / "alpaca",
            raw_dir=work / "raw",
        )
    except (StorageError, *fetch_alpaca.FAILURES) as error:
        _report("fetch", f"{type(error).__name__}: {error}", environ)
        return Outcome(_line(run.d, fetch=1), failed=True)
    try:
        result = demo(
            manifest=fetched.dataset / "manifest.json",
            output=work / "evening",
            raw_dir=work / "raw",
            schema_dir=SCHEMA_DIR,
            setup_path=SETUP,
            calendar_path=CALENDAR,
            settings=settings,
            context=run_context(),
        )
    except Exception as error:
        code = exit_code(error)
        if code is None:
            raise
        _report("demo", failure_text(error), environ)
        return Outcome(_line(run.d, fetch=0, demo=code), failed=True)
    try:
        publish(storage, fetched, result)
    except (StorageError, ArtifactError, RawArchiveError, OSError) as error:
        _report("publish", f"{type(error).__name__}: {error}", environ)
        return Outcome(_line(run.d, fetch=0, demo=0, published=False, result=result), failed=True)
    return Outcome(_line(run.d, fetch=0, demo=0, published=True, result=result), failed=False)


app: Final = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)


@app.get("/evening")
def endpoint(request: Request) -> PlainTextResponse:
    """The cron's one route: without `Authorization: Bearer $CRON_SECRET` nothing else happens.
    The answer and the function log carry the fire's status line."""
    if not authorized(request.headers.get("authorization"), os.environ.get("CRON_SECRET", "")):
        return PlainTextResponse("unauthorized\n", status_code=401)
    with tempfile.TemporaryDirectory(prefix="evening-") as work:
        outcome = evening(os.environ, clock=lambda: datetime.now(UTC), work=Path(work))
    print(outcome.line, flush=True)
    return PlainTextResponse(f"{outcome.line}\n", status_code=500 if outcome.failed else 200)


def authorized(header: str | None, secret: str) -> bool:
    """The header is exactly `Bearer <secret>`, compared in constant time; no secret, no fire."""
    if not secret or header is None:
        return False
    return hmac.compare_digest(header.encode(), f"Bearer {secret}".encode())


def evening(
    environ: Mapping[str, str],
    *,
    clock: Callable[[], datetime],
    work: Path,
    fetch: Callable[..., Fetched] = fetch_alpaca.fetch,
    demo: Callable[..., DemoResult] = run_demo,
    publish: Callable[[SupabaseStorage, Fetched, DemoResult], None] = publish_evening,
    transport: urllib.request.BaseHandler | None = None,
) -> Outcome:
    """One fire: the job's lock, the pending migrations, the decision, then the evening it
    decided, all on one connection, so the lock is held until the evening ends and a second fire
    skips meanwhile; the run it stores makes every later fire for `d` skip."""
    try:
        settings = DatabaseSettings.from_environment(environ)
        calendar = load_calendar_file(CALENDAR, schema_dir=SCHEMA_DIR)
        setup_id = load_setup_file(SETUP, schema_dir=SCHEMA_DIR).setup_id
        connection = connect(settings)
    except Exception as error:
        return _failed_before(error, environ)
    with connection:
        try:
            if not try_session_lock(connection, LOCK_KEY):
                return Outcome("evening skip: another run holds the lock", failed=False)
            apply_migrations(connection, discover_migrations(MIGRATIONS_DIR))
            decision = decide(
                calendar,
                clock(),
                done=lambda d: (
                    stored_run_for(connection, setup_id=setup_id, session_date=d) is not None
                ),
            )
        except Exception as error:
            return _failed_before(error, environ)
        if isinstance(decision, Skip):
            return Outcome(f"evening skip: {decision.reason}", failed=False)
        return run_decided(
            decision,
            environ,
            settings=settings,
            clock=clock,
            work=work,
            fetch=fetch,
            demo=demo,
            publish=publish,
            transport=transport,
        )


def _failed_before(error: Exception, environ: Mapping[str, str]) -> Outcome:
    """A failure the commands report, before any decision; any other error is raised."""
    if exit_code(error) is None:
        raise error
    _report("decision", f"{type(error).__name__}: {failure_text(error)}", environ)
    return Outcome(f"evening failed before the decision: {type(error).__name__}", failed=True)


def _storage(
    environ: Mapping[str, str], transport: urllib.request.BaseHandler | None
) -> SupabaseStorage:
    url, key = environ["SUPABASE_URL"], environ["SUPABASE_PUBLISHABLE_KEY"]
    email, password = environ["SUPABASE_JOB_EMAIL"], environ["SUPABASE_JOB_PASSWORD"]
    token = sign_in(url, key, email, password, transport=transport)
    return SupabaseStorage(url, key, token, transport=transport)


def _inputs(storage: SupabaseStorage, directory: Path) -> Path:
    """The owner's files from the `inputs` bucket, as uploaded, into the fetch's input directory."""
    directory.mkdir(parents=True)
    for name in fetch_alpaca.INPUT_FILES:
        data = storage.get_plain(INPUTS_BUCKET, name)
        if data is None:
            raise StorageError(f"the {INPUTS_BUCKET} bucket holds no {name}")
        (directory / name).write_bytes(data)
    return directory


def _line(
    d: date,
    *,
    fetch: int | None = None,
    demo: int | None = None,
    published: bool | None = None,
    result: DemoResult | None = None,
) -> str:
    publish = "-" if published is None else "ok" if published else "failed"
    if result is None:
        counts = "candidates=- events=- market=-"
    else:
        market = "-" if result.market is None else _GATE_STATES.get(result.market.status, "UNKNOWN")
        counts = (
            f"candidates={result.candidates} events={result.events_recorded_here} market={market}"
        )
    return (
        f"evening d={d} fetch={'-' if fetch is None else fetch} "
        f"demo={'-' if demo is None else demo} publish={publish} {counts}"
    )


def _report(step: str, text: str, environ: Mapping[str, str]) -> None:
    """A step's failure on stderr, every secret value of the job cut out."""
    for name in SECRET_VARIABLES:
        value = environ.get(name)
        if value:
            text = text.replace(value, "[redacted]")
    print(f"evening: {step}: {printable_text(text)}", file=sys.stderr)
