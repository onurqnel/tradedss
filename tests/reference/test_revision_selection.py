"""Independent reference for point-in-time revision selection on the SYN-A2 19:59 pair.

The #1/#2 review (issue #11, item 15) reproduced that `swing ingest` loads inputs in manifest
order, so the open snapshot of SYN-A2's 2026-08-28T19:59:00Z minute carries the higher
`bar_revision_id` (12568) than the closed bar (12567): "newest by id" is the snapshot. The
engine has no id and must never take an id, insertion or list position as recency:
`series.select_bars` keeps, per logical key, the closed `ok` revision with the latest
`ready_at` not after the cutoff, ties by `received_at` then `content_hash`. Expected values
are the fixture's CSV texts (closed: received 20:00:05Z, ready 20:01:00Z, volume 2000;
snapshot: received and ready 19:59:30Z, volume 900, `is_closed=false`), the generator's last
half hour of SYN-A2 (110.55/110.75/110.50/110.70, 30 x 2000) and shell `sha256sum` results
over the two hand-written 98-byte content-hash documents (worklog 2026-09-13). Nothing here
derives an expectation from the module under test.

The last section pins the comparison edges of the other two public checks of `series.py`, each
with a value exactly on the edge and the direction taken from the quoted words:
`validate_sessions` refuses a repeated session date ("strictly ascending"), accepts a session
that opens at the instant the previous one closes ("must not overlap"; a session is `[open,
close)`) and refuses a session whose close equals its open ("an open strictly before its
close", `contracts.make_market_session`); `window` refuses the length 0 ("a window needs a
positive length").
"""

import hashlib
import json
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from swing.calculation.aggregation import derive_interval_bars
from swing.calculation.contracts import ContractError
from swing.calculation.funnel import DailyInputs, RunIdentity, evaluate_daily
from swing.calculation.reasons import ReasonCode, ReclaimState, StageStatus
from swing.calculation.reclaim import evaluate_reclaim
from swing.calculation.series import select_bars, validate_sessions, window
from swing.calculation.sessions import session_on
from swing.calculation.types import (
    BarRevision,
    CandidateSnapshot,
    PriceBasis,
    ReclaimInputs,
    SessionWindow,
    Timeframe,
)
from swing.infrastructure.setups import load_setup_file
from swing.ingestion.market_data import (
    parse_bar_file,
    parse_corporate_actions_file,
    parse_instrument_file,
    parse_sector_membership_file,
    parse_session_file,
)

ROOT = Path(__file__).resolve().parents[2]
FIXTURE_DIR = ROOT / "fixtures" / "demo"
FEED = "fixture"
KEY = ("SYN-A2", PriceBasis.RAW)
MINUTE_START = datetime(2026, 8, 28, 19, 59, tzinfo=UTC)
LAST_INTERVAL_START = "2026-08-28T19:30:00.000000Z"
DAILY_AS_OF = datetime(2026, 8, 27, 20, 5, tzinfo=UTC)
BEFORE_READY = datetime(2026, 8, 28, 19, 59, 45, tzinfo=UTC)  # the snapshot is "ready" already
LAST_SECOND_BEFORE_READY = datetime(2026, 8, 28, 20, 0, 59, tzinfo=UTC)
AT_READY = datetime(2026, 8, 28, 20, 1, tzinfo=UTC)
AFTER_SESSION = datetime(2026, 8, 28, 20, 5, tzinfo=UTC)
# sha256sum over {"close":"110.70","high":"110.70","is_closed":true,"low":"110.70",
# "open":"110.70","volume":"2000"} and the same with is_closed false and volume "900".
CLOSED_HASH = "00ce26f8c8532bea40fb12573bd0a8478e45fc2a90a125f9f19c12f46a749819"
SNAPSHOT_HASH = "5ae3bced16ef1598f1d5d9087b9da8a7fd65a6101dfbad5d4ceb35a5e968ff03"
SESSIONS = parse_session_file((FIXTURE_DIR / "sessions.csv").read_bytes())
RUN = RunIdentity(
    calculation_run_id="run-selection-0001",
    dataset_manifest_hash="b0a59cd6" + "0" * 56,
    created_at=datetime(2026, 8, 28, 20, 6, tzinfo=UTC),
)


def _read_bars(relative: str) -> tuple[BarRevision, ...]:
    data = (FIXTURE_DIR / relative).read_bytes()
    return parse_bar_file(data, feed=FEED, raw_object_hash=hashlib.sha256(data).hexdigest())


def _closed_minutes() -> tuple[BarRevision, ...]:
    return _read_bars("bars/minute/SYN-A2.2026-08-28.csv")


def _snapshot() -> BarRevision:
    (snapshot,) = _read_bars("bars/minute/SYN-A2.2026-08-28.open-snapshot.csv")
    return snapshot


@pytest.fixture(scope="module")
def snapshot_daily() -> CandidateSnapshot:
    manifest = json.loads((FIXTURE_DIR / "manifest.json").read_text(encoding="utf-8"))
    sectors = manifest["fixture"]["sectors"]
    daily: list[BarRevision] = []
    for path in sorted((FIXTURE_DIR / "bars" / "daily").glob("*.csv")):
        daily.extend(_read_bars(f"bars/daily/{path.name}"))
    inputs = DailyInputs(
        instruments=parse_instrument_file(
            (FIXTURE_DIR / "instruments/instruments.csv").read_bytes()
        ),
        sector_memberships=parse_sector_membership_file(
            (FIXTURE_DIR / "instruments/sector_membership.csv").read_bytes()
        ),
        sector_proxies={name: item["proxy"] for name, item in sectors.items()},
        benchmark_instrument_id=manifest["fixture"]["benchmark"],
        sessions=SESSIONS,
        bars=tuple(daily),
        corporate_actions=parse_corporate_actions_file(
            (FIXTURE_DIR / "corporate_actions.csv").read_bytes()
        ),
        feed=FEED,
    )
    setup = load_setup_file(ROOT / "setups" / "base_reclaim_v1.json", schema_dir=ROOT / "schemas")
    return evaluate_daily(inputs, setup, as_of=DAILY_AS_OF, run=RUN)


def test_the_open_snapshot_listed_last_never_beats_the_closed_revision(
    snapshot_daily: CandidateSnapshot,
) -> None:
    closed_minutes = _closed_minutes()
    snapshot = _snapshot()
    (closed,) = [bar for bar in closed_minutes if bar.key.interval_start == MINUTE_START]
    # The pair as the fixture text states it: the snapshot is open, received and ready earlier.
    assert closed.key == snapshot.key and closed.content_hash == CLOSED_HASH
    assert snapshot.content_hash == SNAPSHOT_HASH and snapshot.is_closed is False
    assert (closed.received_at, closed.ready_at) == (
        datetime(2026, 8, 28, 20, 0, 5, tzinfo=UTC),
        AT_READY,
    )
    assert (
        snapshot.received_at == snapshot.ready_at == datetime(2026, 8, 28, 19, 59, 30, tzinfo=UTC)
    )
    assert (closed.volume, snapshot.volume) == (Decimal("2000"), Decimal("900"))

    # Selection: the closed revision wins in either list order, the snapshot never.
    for pair in ((closed, snapshot), (snapshot, closed)):
        for cutoff in (AT_READY, AFTER_SESSION):
            chosen = select_bars(pair, as_of=cutoff, feed=FEED, timeframe=Timeframe.MINUTE)
            assert chosen == {KEY: {MINUTE_START: closed}}
            assert chosen[KEY][MINUTE_START].content_hash == CLOSED_HASH
        for cutoff in (BEFORE_READY, LAST_SECOND_BEFORE_READY):
            assert select_bars(pair, as_of=cutoff, feed=FEED, timeframe=Timeframe.MINUTE) == {}

    # Aggregation: the last half hour exists only from the closed revision's readiness on.
    session = session_on(SESSIONS, date(2026, 8, 28))
    assert session is not None
    for minutes in (closed_minutes + (snapshot,), (snapshot, *closed_minutes)):
        pending = derive_interval_bars(
            minutes,
            session,
            instrument_id="SYN-A2",
            feed=FEED,
            price_basis=PriceBasis.RAW,
            as_of=BEFORE_READY,
        )
        assert pending[12] is None and pending[11] is not None
        ready = derive_interval_bars(
            minutes,
            session,
            instrument_id="SYN-A2",
            feed=FEED,
            price_basis=PriceBasis.RAW,
            as_of=AFTER_SESSION,
        )
        last = ready[12]
        assert last is not None
        assert (str(last.open), str(last.high), str(last.low), str(last.close)) == (
            "110.55",
            "110.75",
            "110.50",
            "110.70",
        )
        assert last.volume == Decimal("60000") and last.minute_count == 30
        assert last.closing_revision_hash == CLOSED_HASH != SNAPSHOT_HASH
        assert (last.received_at, last.ready_at) == (
            datetime(2026, 8, 28, 20, 0, 5, tzinfo=UTC),
            AT_READY,
        )

    # Stage 6: UNKNOWN naming the last interval before 20:01:00Z, EXPIRED after the session.
    inputs = ReclaimInputs(
        snapshot=snapshot_daily,
        sessions=SESSIONS,
        bars=closed_minutes + (snapshot,),
        corporate_actions=(),
        feed=FEED,
        price_basis=PriceBasis.RAW,
    )
    before = evaluate_reclaim(inputs, as_of=BEFORE_READY, run=RUN)
    (row,) = [e for e in before.evaluations if e.instrument_id == "SYN-A2"]
    assert (row.state, row.status, row.reason_code) == (
        ReclaimState.ABOVE,
        StageStatus.UNKNOWN,
        ReasonCode.INTERVAL_PENDING,
    )
    assert row.missing == (LAST_INTERVAL_START,)
    assert (row.intervals_expected, row.intervals_available, row.events) == (13, 12, ())
    after = evaluate_reclaim(inputs, as_of=AFTER_SESSION, run=RUN)
    (row,) = [e for e in after.evaluations if e.instrument_id == "SYN-A2"]
    assert (row.state, row.status, row.reason_code) == (
        ReclaimState.EXPIRED,
        StageStatus.FAIL,
        ReasonCode.SESSION_ENDED,
    )
    assert (row.intervals_available, len(row.bars), row.events) == (13, 13, ())
    assert str(row.bars[12].close) == "110.70"


# --- the session list and the window: the edges of `validate_sessions` and `window` ---------

MICROSECOND = timedelta(microseconds=1)
THURSDAY, FRIDAY = date(2026, 8, 27), date(2026, 8, 28)
MIDNIGHT = datetime(2026, 8, 28, 0, 0, tzinfo=UTC)  # the instant between the two dates


def test_a_repeated_session_date_is_refused() -> None:
    # "sessions must be strictly ascending by session_date": a date equal to the previous one
    # does not ascend. The two windows share the date and nothing else (13:30-16:00Z, then
    # 17:00-20:00Z), so neither the overlap rule nor the open-before-close rule can refuse them.
    morning = SessionWindow(
        FRIDAY, datetime(2026, 8, 28, 13, 30, tzinfo=UTC), datetime(2026, 8, 28, 16, tzinfo=UTC)
    )
    afternoon = SessionWindow(
        FRIDAY, datetime(2026, 8, 28, 17, tzinfo=UTC), datetime(2026, 8, 28, 20, tzinfo=UTC)
    )
    with pytest.raises(ContractError, match="strictly ascending by session_date"):
        validate_sessions((morning, afternoon))


def test_a_session_opening_at_the_previous_close_does_not_overlap_it() -> None:
    # "sessions must not overlap": a session is `[open_at, close_at)` (`sessions.Interval` is
    # "`[start, end)`" and a bar starting at `close_at` lies after the session), so the close
    # instant belongs to no session and a session opening exactly there shares no instant with
    # the previous one. One microsecond earlier it does.
    thursday = SessionWindow(THURSDAY, MIDNIGHT - timedelta(days=1), MIDNIGHT)
    friday = SessionWindow(FRIDAY, MIDNIGHT, MIDNIGHT + timedelta(days=1))
    assert validate_sessions((thursday, friday)) == (thursday, friday)
    early = SessionWindow(FRIDAY, MIDNIGHT - MICROSECOND, MIDNIGHT + timedelta(days=1))
    with pytest.raises(ContractError, match="sessions must not overlap"):
        validate_sessions((thursday, early))


def test_a_session_closing_at_its_open_is_refused() -> None:
    # The session contract (`contracts.make_market_session`): "every other kind has an open
    # strictly before its close", refused as "close_at must be after open_at"; the schema holds
    # the same rule (`market_session_shape`: `close_at > open_at`). A close equal to the open is
    # not after it; one microsecond later it is.
    opening = datetime(2026, 8, 28, 13, 30, tzinfo=UTC)
    with pytest.raises(ContractError, match="session 2026-08-28 closes before it opens"):
        validate_sessions((SessionWindow(FRIDAY, opening, opening),))
    shortest = SessionWindow(FRIDAY, opening, opening + MICROSECOND)
    assert validate_sessions((shortest,)) == (shortest,)


def test_a_window_of_length_zero_is_refused() -> None:
    # "a window needs a positive length": 0 is not positive. Read as a slice, `series[-0:]` is
    # the whole series (measured 2026-09-27: `(1, 2)[-0:] == (1, 2)`), never "no bar", so the
    # refusal is the only answer that invents nothing. Length 1 is the smallest window: the
    # last bar.
    bar = _snapshot()
    for series in ((), (bar,)):
        with pytest.raises(ContractError, match="a window needs a positive length"):
            window(series, 0)
    assert window((bar,), 1) == (bar,)
