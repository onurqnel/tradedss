"""Independent references for the evening job, `scripts/evening_job.py`.

The decision's expected values are the window table worked out by hand on `nyse-v1`: a session's
daily bar is final at 20:15 New York time and the next session opens at 09:30, under EDT (-04:00)
until 2026-11-01 and from 2027-03-14, EST (-05:00) between; Thanksgiving 2026-11-26 is a holiday
and 2026-11-27 closes at 13:00. After the decision the fetch, the demo and the publish are fakes
that record what they are handed; Supabase is the evening-store tests' hand-written fake with
Auth's password grant beside it; every key, password and secret is a fake value no real one has
the shape of. Only a `postgres` test reaches a server, its database through libpq; every other
test runs with Python's sockets refused.
"""

import hashlib
import importlib.util
import json
import socket
import ssl
import sys
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from http.client import HTTPResponse
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import pytest
from conftest import MIGRATIONS_DIR, fail_a_waiting_lock, fixed_run_context
from fastapi import Request
from test_evening_store import (
    JOB_EMAIL,
    JOB_PASSWORD,
    JOB_TOKEN,
    PROJECT_URL,
    PUBLISHABLE_KEY,
    _Auth,
    _FakeStorage,
    _Object,
)
from test_evenings_api import _load_script

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import evening_job  # noqa: E402
from evening_job import (  # noqa: E402
    Outcome,
    Run,
    Skip,
    decide,
    publish_evening,
    run_decided,
)
from fetch_alpaca import INPUT_FILES, Fetched  # noqa: E402

from swing.calculation.reasons import ReasonCode, StageStatus  # noqa: E402
from swing.calculation.types import MarketGate, MarketLegs  # noqa: E402
from swing.infrastructure.archive import RawArchive  # noqa: E402
from swing.infrastructure.calendars import load_calendar_file  # noqa: E402
from swing.infrastructure.database import connect, try_session_lock  # noqa: E402
from swing.infrastructure.migrations import apply_migrations, discover_migrations  # noqa: E402
from swing.infrastructure.settings import DatabaseSettings  # noqa: E402
from swing.infrastructure.supabase import (  # noqa: E402
    StorageError,
    SupabaseEvenings,
    SupabaseStorage,
)
from swing.ingestion.alpaca import FetchError  # noqa: E402
from swing.runs import CommandError, DemoResult, run_demo  # noqa: E402

NYSE = load_calendar_file(ROOT / "calendars" / "nyse-v1.json", schema_dir=ROOT / "schemas")


def _refuse(*args: object, **kwargs: object) -> None:
    raise AssertionError("a socket was opened")


@pytest.fixture(autouse=True)
def _no_socket(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> None:
    if request.node.get_closest_marker("postgres") is None:
        monkeypatch.setattr(socket, "socket", _refuse)
        monkeypatch.setattr(socket, "create_connection", _refuse)


def _utc(year: int, month: int, day: int, hour: int, minute: int) -> datetime:
    return datetime(year, month, day, hour, minute, tzinfo=UTC)


def _stored(*days: date) -> Callable[[date], bool]:
    return set(days).__contains__


@pytest.mark.parametrize(
    ("now", "done", "decision"),
    [
        # Tuesday 07:05 EDT: Monday's bar is final since 00:15Z, Tuesday opens at 13:30Z
        (_utc(2026, 10, 20, 11, 5), _stored(), Run(date(2026, 10, 19), date(2026, 10, 20))),
        # Thanksgiving's morning (06:05 EST) runs Wednesday's evening; the next session is Friday
        (_utc(2026, 11, 26, 11, 5), _stored(), Run(date(2026, 11, 25), date(2026, 11, 27))),
        # the morning after the holiday: Wednesday's run is there
        (
            _utc(2026, 11, 27, 11, 5),
            _stored(date(2026, 11, 25)),
            Skip("a run for 2026-11-25 exists"),
        ),
        # a missed Thanksgiving morning is run on Friday's, before its 14:30Z open
        (_utc(2026, 11, 27, 11, 5), _stored(), Run(date(2026, 11, 25), date(2026, 11, 27))),
        # Friday's 13:00 close is final at 20:15 EST too (01:15Z), so Saturday runs it
        (_utc(2026, 11, 28, 11, 5), _stored(), Run(date(2026, 11, 27), date(2026, 11, 30))),
        # Monday 06:05 EST, the day after daylight saving ended: Friday's evening, or skipped
        (_utc(2026, 11, 2, 11, 5), _stored(), Run(date(2026, 10, 30), date(2026, 11, 2))),
        (
            _utc(2026, 11, 2, 11, 5),
            _stored(date(2026, 10, 30)),
            Skip("a run for 2026-10-30 exists"),
        ),
        # Monday 07:05 EDT, the day after daylight saving began
        (_utc(2027, 3, 15, 11, 5), _stored(), Run(date(2027, 3, 12), date(2027, 3, 15))),
        # a manual start on Monday 11:00 EDT, after Friday's next session opened
        (
            _utc(2026, 10, 26, 15, 0),
            _stored(),
            Skip(
                "2026-10-26 opened at 2026-10-26T13:30:00.000000Z: the run for 2026-10-23 was "
                "due before it"
            ),
        ),
        # Monday 20:10 EDT: Monday closed at 20:00Z but is final only at 20:15 EDT
        (
            _utc(2026, 10, 20, 0, 10),
            _stored(),
            Skip("2026-10-19 closed, but it is final only at 2026-10-20T00:15:00.000000Z"),
        ),
        # the open instant itself: Tuesday has opened, so Monday's run was due before it
        (
            _utc(2026, 10, 20, 13, 30),
            _stored(),
            Skip(
                "2026-10-20 opened at 2026-10-20T13:30:00.000000Z: the run for 2026-10-19 was "
                "due before it"
            ),
        ),
        # the close instant itself: Monday has closed, and is final only at 20:15 EDT
        (
            _utc(2026, 10, 19, 20, 0),
            _stored(),
            Skip("2026-10-19 closed, but it is final only at 2026-10-20T00:15:00.000000Z"),
        ),
    ],
)
def test_the_job_runs_d_once_between_its_final_instant_and_the_next_open(
    now: datetime, done: Callable[[date], bool], decision: Run | Skip
) -> None:
    assert decide(NYSE, now, done=done) == decision


def test_a_weekend_runs_friday_on_saturday_and_skips_on_sunday_and_monday() -> None:
    stored: set[date] = set()
    saturday = decide(NYSE, _utc(2026, 10, 24, 11, 5), done=stored.__contains__)
    assert saturday == Run(date(2026, 10, 23), date(2026, 10, 26))
    stored.add(date(2026, 10, 23))
    for now in (_utc(2026, 10, 25, 11, 5), _utc(2026, 10, 26, 11, 5)):
        assert decide(NYSE, now, done=stored.__contains__) == Skip("a run for 2026-10-23 exists")


# --- the evening after the decision: inputs, fetch, demo, publish and the status line --------

KEY_ID = "fake-key-id-0101"
SECRET_KEY = "fake-secret-key-0102"
DB_PASSWORD = "fake-db-password-0103"
CRON = "fake-cron-secret-0104"
ENVIRON = {
    "APCA_API_KEY_ID": KEY_ID,
    "APCA_API_SECRET_KEY": SECRET_KEY,
    "POSTGRES_HOST": "pooler.example.invalid",
    "POSTGRES_PORT": "5432",
    "POSTGRES_DB": "postgres",
    "POSTGRES_USER": "postgres.abcdefghijklmnopqrst",
    "POSTGRES_PASSWORD": DB_PASSWORD,
    "SUPABASE_URL": PROJECT_URL,
    "SUPABASE_PUBLISHABLE_KEY": PUBLISHABLE_KEY,
    "SUPABASE_JOB_EMAIL": JOB_EMAIL,
    "SUPABASE_JOB_PASSWORD": JOB_PASSWORD,
    "CRON_SECRET": CRON,
}
SECRETS = (KEY_ID, SECRET_KEY, DB_PASSWORD, JOB_PASSWORD, CRON)
RUN = Run(date(2026, 10, 19), date(2026, 10, 20))
VERSION = "20261020T110500.000000Z"
INPUTS = {name: f"the owner's {name}\n".encode() for name in INPUT_FILES}
OPEN = MarketGate(
    legs=MarketLegs(index=StageStatus.PASS, volatility=StageStatus.PASS),
    status=StageStatus.PASS,
    reason_code=None,
    values=(),
    thresholds=(),
    missing=(),
)
CLOSED = MarketGate(
    legs=MarketLegs(index=StageStatus.FAIL, volatility=StageStatus.PASS),
    status=StageStatus.FAIL,
    reason_code=ReasonCode.MARKET_INDEX_NOT_ABOVE_EMA,
    values=(),
    thresholds=(),
    missing=(),
)
UNKNOWN = MarketGate(
    legs=MarketLegs(index=StageStatus.PASS, volatility=StageStatus.UNKNOWN),
    status=StageStatus.UNKNOWN,
    reason_code=None,
    values=(),
    thresholds=(),
    missing=("volatility_close",),
)
DONE = "evening d=2026-10-19 fetch=0 demo=0 publish=ok candidates=31 events=2 market=open"


@pytest.fixture(scope="module")
def members(tmp_path_factory: pytest.TempPathFactory) -> dict[str, bytes]:
    """A complete demo set, one of the four `scripts/make_evening_test_sets.py` writes."""
    root = tmp_path_factory.mktemp("sets")
    _load_script().write_sets(root)
    return {path.name: path.read_bytes() for path in (root / "4-candidates").iterdir()}


class _Project(urllib.request.BaseHandler):
    """The fake project: Auth's password grant and Storage, the owner's inputs uploaded."""

    def __init__(self, inputs: dict[str, bytes] = INPUTS) -> None:
        self.auth = _Auth()
        self.storage = _FakeStorage()
        for number, (name, data) in enumerate(inputs.items()):
            self.storage.objects[("inputs", name)] = _Object(data, "text/plain", f"in-{number}")

    def https_open(self, request: urllib.request.Request) -> HTTPResponse:
        auth = urlsplit(request.full_url).path.startswith("/auth/")
        return (self.auth if auth else self.storage).https_open(request)

    def sent(self) -> str:
        """Every request's URL, headers and body, as text."""
        auth = [f"{url} {headers} {data!r}" for _, url, headers, data in self.auth.requests]
        storage = [f"{method} {url} {headers}" for method, url, headers in self.storage.requests]
        return "\n".join(auth + storage)


@dataclass
class _Job:
    """The three calls, faked: each records what it is handed and does its part on disk."""

    members: dict[str, bytes]
    market: MarketGate | None = OPEN
    fetch_error: Exception | None = None
    demo_error: Exception | None = None
    publish_error: Exception | None = None
    fetched: list[dict[str, Any]] = field(default_factory=list)
    demos: list[dict[str, Any]] = field(default_factory=list)
    published: list[tuple[SupabaseStorage, Fetched, DemoResult]] = field(default_factory=list)

    def fetch(self, input_dir: Path, **arguments: Any) -> Fetched:
        inputs = {path.name: path.read_bytes() for path in input_dir.iterdir()}
        self.fetched.append({"input_dir": input_dir, "inputs": inputs, **arguments})
        if self.fetch_error is not None:
            raise self.fetch_error
        dataset = Path(arguments["output_root"]) / VERSION
        dataset.mkdir(parents=True)
        (dataset / "manifest.json").write_text(json.dumps({"dataset_version": VERSION}))
        stored = RawArchive(Path(arguments["raw_dir"])).store(b"one response").content_hash
        return Fetched(dataset, RUN.d, RUN.next_session, 296, 14, (), frozenset({stored}))

    def demo(self, **arguments: Any) -> DemoResult:
        self.demos.append(arguments)
        if self.demo_error is not None:
            raise self.demo_error
        output = Path(arguments["output"])
        output.mkdir()
        for name, data in self.members.items():
            (output / name).write_bytes(data)
        return DemoResult(
            calculation_run_id="run-fake-1",
            result_hash="ab" * 32,
            output=output,
            raw_dir=Path(arguments["raw_dir"]),
            candidates=31,
            events_recorded_here=2,
            events_recorded_before=0,
            stored=frozenset(),
            session_date=RUN.d,
            market=self.market,
        )

    def publish(self, storage: SupabaseStorage, fetched: Fetched, result: DemoResult) -> None:
        self.published.append((storage, fetched, result))
        if self.publish_error is not None:
            raise self.publish_error


def _evening(
    job: _Job,
    tmp_path: Path,
    environ: dict[str, str] = ENVIRON,
    project: _Project | None = None,
    *,
    fake_publish: bool = True,
) -> Outcome:
    return run_decided(
        RUN,
        environ,
        settings=DatabaseSettings.from_environment(ENVIRON),
        clock=lambda: datetime(2026, 10, 20, 11, 5, tzinfo=UTC),
        work=tmp_path / "work",
        fetch=job.fetch,
        demo=job.demo,
        publish=job.publish if fake_publish else publish_evening,
        transport=_Project() if project is None else project,
    )


def test_an_evening_takes_the_inputs_fetches_runs_the_demo_publishes_and_tells_its_line(
    members: dict[str, bytes], tmp_path: Path
) -> None:
    job = _Job(members)
    assert _evening(job, tmp_path) == Outcome(DONE, failed=False)
    [fetched] = job.fetched
    assert fetched["inputs"] == INPUTS
    assert (fetched["output_root"], fetched["raw_dir"]) == (
        tmp_path / "work" / "alpaca",
        tmp_path / "work" / "raw",
    )
    [demo] = job.demos
    assert demo["manifest"] == tmp_path / "work" / "alpaca" / VERSION / "manifest.json"
    assert (demo["setup_path"], demo["calendar_path"]) == (
        ROOT / "setups" / "leader_reclaim_v1.json",
        ROOT / "calendars" / "nyse-v1.json",
    )
    assert demo["raw_dir"] == tmp_path / "work" / "raw"
    assert len(job.published) == 1


@pytest.mark.parametrize("unset", ["APCA_API_SECRET_KEY", "SUPABASE_URL"])
def test_a_missing_variable_is_the_fetch_s_exit_2_and_nothing_else_runs(
    unset: str, members: dict[str, bytes], tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    environ = {name: value for name, value in ENVIRON.items() if name != unset}
    job, project = _Job(members), _Project()
    assert _evening(job, tmp_path, environ, project) == Outcome(
        "evening d=2026-10-19 fetch=2 demo=- publish=- candidates=- events=- market=-",
        failed=True,
    )
    assert (job.fetched, job.demos, job.published, project.sent()) == ([], [], [], "")
    assert f"evening: fetch: set {unset} for this job" in capsys.readouterr().err


def test_a_failed_fetch_is_its_exit_1_and_the_demo_never_runs(
    members: dict[str, bytes], tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    job = _Job(
        members, fetch_error=FetchError("https://data.alpaca.markets/v2/stocks/bars: HTTP 403")
    )
    assert _evening(job, tmp_path) == Outcome(
        "evening d=2026-10-19 fetch=1 demo=- publish=- candidates=- events=- market=-",
        failed=True,
    )
    assert (len(job.fetched), job.demos, job.published) == (1, [], [])
    assert "HTTP 403" in capsys.readouterr().err


def test_an_input_missing_from_the_bucket_fails_the_fetch_before_it_runs(
    members: dict[str, bytes], tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    project = _Project({name: data for name, data in INPUTS.items() if name != "claim.json"})
    job = _Job(members)
    outcome = _evening(job, tmp_path, project=project)
    assert (outcome.line.split()[2], outcome.failed, job.fetched) == ("fetch=1", True, [])
    assert "the inputs bucket holds no claim.json" in capsys.readouterr().err


def test_each_call_is_handed_only_its_own_secret(members: dict[str, bytes], tmp_path: Path) -> None:
    """The fetch gets the key pair as its headers, the demo the database settings, the project
    the job user's email and password and then its token; no call sees another's secret."""
    job, project = _Job(members), _Project()
    _evening(job, tmp_path, project=project)
    [fetched], [demo] = job.fetched, job.demos
    assert len(job.published) == 1
    assert fetched["headers"] == {"APCA-API-KEY-ID": KEY_ID, "APCA-API-SECRET-KEY": SECRET_KEY}
    assert [secret for secret in SECRETS if secret in repr(fetched)] == [KEY_ID, SECRET_KEY]
    assert demo["settings"].password == DB_PASSWORD
    assert [secret for secret in SECRETS if secret in repr(demo)] == []
    assert [secret for secret in SECRETS if secret in project.sent()] == [JOB_PASSWORD]
    assert f"Bearer {JOB_TOKEN}" in project.sent()


def test_no_secret_reaches_the_output_the_status_line_or_a_written_byte(
    members: dict[str, bytes], tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A whole evening, then a fetch whose error text echoes the key pair: the status lines, the
    printed texts, every file of the work directories and every uploaded object hold none."""
    project = _Project()
    good = _evening(_Job(members), tmp_path / "good", project=project, fake_publish=False)
    echo = FetchError(f"an answer echoing {KEY_ID} and {SECRET_KEY}")
    failed = _evening(_Job(members, fetch_error=echo), tmp_path / "failed")
    captured = capsys.readouterr()
    texts = [good.line, failed.line, captured.out, captured.err]
    written = [path.read_bytes() for path in tmp_path.rglob("*") if path.is_file()]
    uploaded = [held.data for held in project.storage.objects.values()]
    assert "[redacted]" in captured.err
    for secret in SECRETS:
        assert not any(secret in text for text in texts)
        assert not any(secret.encode() in data for data in written + uploaded)


@pytest.mark.parametrize(
    ("market", "state"), [(OPEN, "open"), (CLOSED, "closed"), (UNKNOWN, "UNKNOWN"), (None, "-")]
)
def test_the_status_line_s_counts_and_gate_state_are_the_demo_result_s(
    members: dict[str, bytes], tmp_path: Path, market: MarketGate | None, state: str
) -> None:
    outcome = _evening(_Job(members, market=market), tmp_path)
    assert outcome.line.split()[-3:] == ["candidates=31", "events=2", f"market={state}"]


def test_a_failed_demo_is_its_command_s_exit_and_nothing_is_published(
    members: dict[str, bytes], tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    job = _Job(members, demo_error=CommandError(["the evaluation failed: a hand error"]))
    assert _evening(job, tmp_path) == Outcome(
        "evening d=2026-10-19 fetch=0 demo=1 publish=- candidates=- events=- market=-",
        failed=True,
    )
    assert job.published == []
    assert "the evaluation failed: a hand error" in capsys.readouterr().err


def test_a_failed_publish_leaves_the_stored_evening_failed(
    members: dict[str, bytes], tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    job = _Job(members, publish_error=StorageError("POST raw/raw/ab/x: HTTP 500"))
    assert _evening(job, tmp_path) == Outcome(
        "evening d=2026-10-19 fetch=0 demo=0 publish=failed candidates=31 events=2 market=open",
        failed=True,
    )
    assert "POST raw/raw/ab/x: HTTP 500" in capsys.readouterr().err


def test_the_publish_puts_the_evening_set_first_then_the_evidence(
    members: dict[str, bytes], tmp_path: Path
) -> None:
    """The set's five members, then its manifest, go to `evenings`; then the fetch's one archived
    response and the dataset's one file to `raw`: the evening is listed even if the evidence
    fails."""
    project = _Project()
    assert _evening(_Job(members), tmp_path, project=project, fake_publish=False).line == DONE
    posts = [
        urlsplit(url).path.split("/")[4]
        for method, url, _ in project.storage.requests
        if method == "POST" and "/object/list/" not in url
    ]
    assert posts == ["evenings"] * 6 + ["raw"] * 2
    storage = SupabaseStorage(PROJECT_URL, PUBLISHABLE_KEY, JOB_TOKEN, transport=project.storage)
    assert [name for name, _ in SupabaseEvenings(storage).listing()] == [VERSION]


# --- the fire: the job's lock, the migrations, the decision, then the evening ----------------


def _environ(settings: DatabaseSettings) -> dict[str, str]:
    return {
        **ENVIRON,
        "POSTGRES_HOST": settings.host,
        "POSTGRES_PORT": str(settings.port),
        "POSTGRES_DB": settings.dbname,
        "POSTGRES_USER": settings.user,
        "POSTGRES_PASSWORD": settings.password,
    }


def _fire(job: _Job, environ: dict[str, str], now: datetime, tmp_path: Path) -> Outcome:
    return evening_job.evening(
        environ,
        clock=lambda: now,
        work=tmp_path / "work",
        fetch=job.fetch,
        demo=job.demo,
        publish=job.publish,
        transport=_Project(),
    )


def _migrations(settings: DatabaseSettings) -> int:
    with connect(settings) as connection:
        row = connection.execute("SELECT to_regclass('schema_migration') IS NOT NULL").fetchone()
        if row is None or row[0] is False:
            return 0
        counted = connection.execute("SELECT count(*) FROM schema_migration").fetchone()
    return 0 if counted is None else int(counted[0])


@pytest.mark.postgres
def test_a_fire_while_another_holds_the_job_s_lock_skips_before_it_migrates(
    isolated_database: DatabaseSettings, members: dict[str, bytes], tmp_path: Path
) -> None:
    job = _Job(members)
    fail_a_waiting_lock(isolated_database)
    with connect(isolated_database) as other:
        assert try_session_lock(other, evening_job.LOCK_KEY) is True
        outcome = _fire(job, _environ(isolated_database), _utc(2026, 10, 20, 11, 5), tmp_path)
    assert outcome == Outcome("evening skip: another run holds the lock", failed=False)
    assert (job.fetched, _migrations(isolated_database)) == ([], 0)


@pytest.mark.postgres
def test_a_fire_on_a_fresh_database_migrates_it_then_runs_the_evening(
    isolated_database: DatabaseSettings, members: dict[str, bytes], tmp_path: Path
) -> None:
    """Tuesday 2026-10-20 07:05 EDT: no run for Monday is stored, so the evening runs."""
    job = _Job(members)
    outcome = _fire(job, _environ(isolated_database), _utc(2026, 10, 20, 11, 5), tmp_path)
    assert outcome == Outcome(DONE, failed=False)
    assert _migrations(isolated_database) == len(list(MIGRATIONS_DIR.glob("*.sql")))


@pytest.mark.postgres
def test_a_fire_after_d_s_run_is_stored_skips_with_that_reason(
    isolated_database: DatabaseSettings, members: dict[str, bytes], tmp_path: Path
) -> None:
    """The leader_reclaim fixture's run is stored for its `d`, Thursday 2026-08-13; Friday's fire
    at 07:05 EDT, before the 13:30Z open, finds it."""
    with connect(isolated_database) as connection:
        apply_migrations(connection, discover_migrations(MIGRATIONS_DIR))
    run_demo(
        manifest=ROOT / "fixtures" / "leader_reclaim" / "manifest.json",
        output=tmp_path / "demo",
        raw_dir=tmp_path / "raw",
        schema_dir=ROOT / "schemas",
        setup_path=ROOT / "setups" / "leader_reclaim_v1.json",
        calendar_path=ROOT / "calendars" / "nyse-v1.json",
        settings=isolated_database,
        context=fixed_run_context(),
    )
    job = _Job(members)
    outcome = _fire(job, _environ(isolated_database), _utc(2026, 8, 14, 11, 5), tmp_path)
    assert outcome == Outcome("evening skip: a run for 2026-08-13 exists", failed=False)
    assert job.fetched == []


def test_a_fire_without_the_database_settings_fails_before_any_decision(
    members: dict[str, bytes], tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    environ = {name: value for name, value in ENVIRON.items() if name != "POSTGRES_PASSWORD"}
    job = _Job(members)
    outcome = _fire(job, environ, _utc(2026, 10, 20, 11, 5), tmp_path)
    assert outcome == Outcome("evening failed before the decision: ConfigurationError", failed=True)
    assert job.fetched == []
    assert "POSTGRES_PASSWORD" in capsys.readouterr().err


# --- the cron endpoint ---------------------------------------------------------------------------


def _request(authorization: str | None) -> Request:
    headers = [] if authorization is None else [(b"authorization", authorization.encode())]
    return Request(
        {
            "type": "http",
            "method": "GET",
            "path": "/evening",
            "headers": headers,
            "query_string": b"",
        }
    )


@pytest.mark.parametrize(
    "authorization", [None, "", "Bearer", "Bearer wrong", f"bearer {CRON}", CRON, f"Bearer {CRON}x"]
)
def test_a_request_without_the_cron_secret_is_refused_before_any_decision(
    monkeypatch: pytest.MonkeyPatch, authorization: str | None
) -> None:
    called: list[object] = []
    monkeypatch.setattr(evening_job, "evening", lambda *args, **kwargs: called.append(args))
    monkeypatch.setenv("CRON_SECRET", CRON)
    reply = evening_job.endpoint(_request(authorization))
    assert (reply.status_code, reply.body, called) == (401, b"unauthorized\n", [])


def test_without_a_cron_secret_every_request_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    called: list[object] = []
    monkeypatch.setattr(evening_job, "evening", lambda *args, **kwargs: called.append(args))
    monkeypatch.delenv("CRON_SECRET", raising=False)
    for authorization in ("Bearer ", "Bearer None", None):
        assert evening_job.endpoint(_request(authorization)).status_code == 401
    monkeypatch.setenv("CRON_SECRET", "")
    assert evening_job.endpoint(_request("Bearer ")).status_code == 401
    assert called == []


@pytest.mark.parametrize(
    ("outcome", "status"),
    [
        (Outcome("evening skip: a run for 2026-10-19 exists", failed=False), 200),
        (Outcome(DONE, failed=False), 200),
        (Outcome("evening d=2026-10-19 fetch=1 demo=- publish=-", failed=True), 500),
    ],
)
def test_the_cron_s_request_runs_the_fire_and_answers_its_status_line(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    outcome: Outcome,
    status: int,
) -> None:
    fired: list[Path] = []

    def fire(environ: object, *, clock: Callable[[], datetime], work: Path) -> Outcome:
        fired.append(work)
        assert clock().utcoffset() is not None
        return outcome

    monkeypatch.setattr(evening_job, "evening", fire)
    monkeypatch.setenv("CRON_SECRET", CRON)
    reply = evening_job.endpoint(_request(f"Bearer {CRON}"))
    assert (reply.status_code, reply.body) == (status, f"{outcome.line}\n".encode())
    assert capsys.readouterr().out == f"{outcome.line}\n"
    assert len(fired) == 1 and not fired[0].exists()


def test_the_vercel_entry_serves_the_job_s_one_route() -> None:
    spec = importlib.util.spec_from_file_location("vercel_entry", ROOT / "app.py")
    assert spec is not None and spec.loader is not None
    entry = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(entry)
    assert entry.app is evening_job.app
    assert [getattr(route, "path", None) for route in evening_job.app.routes] == ["/evening"]


# --- the job project's configuration ---------------------------------------------------------


def test_the_job_project_fires_its_route_daily_within_the_hobby_limit() -> None:
    """By hand: the one function, 300 s (Hobby's maximum), the cron at 11:00 UTC on the
    endpoint's path, in iad1 beside the Supabase project's us-east-1."""
    assert json.loads((ROOT / "vercel.json").read_text(encoding="utf-8")) == {
        "regions": ["iad1"],
        "functions": {"app.py": {"maxDuration": 300}},
        "crons": [{"path": "/evening", "schedule": "0 11 * * *"}],
    }


def test_the_upload_holds_what_the_function_reads_and_nothing_else() -> None:
    """By hand: `.vercelignore` drops every top-level entry, then allows back the entry, the
    build's files, the baked identity and each directory the job reads at run time, where the
    job's own paths lie."""
    lines = (ROOT / ".vercelignore").read_text(encoding="utf-8").splitlines()
    rules = [line for line in lines if line and not line.startswith("#")]
    allowed = {
        "app.py",
        "vercel.json",
        "pyproject.toml",
        "uv.lock",
        "README.md",
        ".python-version",
        "code-identity.json",
        "src",
        "scripts",
        "schemas",
        "calendars",
        "setups",
        "migrations",
        "certs",
    }
    assert rules[0] == "/*"
    assert {rule.removeprefix("!") for rule in rules[1:]} == allowed
    read = (
        evening_job.SETUP,
        evening_job.CALENDAR,
        evening_job.SCHEMA_DIR,
        evening_job.MIGRATIONS_DIR,
    )
    assert {path.relative_to(ROOT).parts[0] for path in read} <= allowed


def test_the_committed_root_certificate_is_supabase_s_2021_ca() -> None:
    """The SHA-256 of its DER bytes is the fingerprint openssl printed for a Supabase project's
    download, 80:70:25:AD…CA:FA (CN=Supabase Root 2021 CA, valid until 2031-04-26)."""
    pem = (ROOT / "certs" / "supabase-root-2021-ca.crt").read_text(encoding="ascii")
    assert hashlib.sha256(ssl.PEM_cert_to_DER_cert(pem)).hexdigest() == (
        "807025ad50d4ed219d2c9c7d299c004f824eb00cf7f65afef607d07b72e6cafa"
    )
