"""Independent references for the minute-to-30-minute and minute-to-daily aggregation (#4).

Expected bars are the scripted half hours of `scripts/generate_demo_fixtures.py`, which is
the fixture's definition (first open, the high touched at minute 10, the low at minute 20,
the last close, 30 times the constant minute volume), the daily rows #2 ships, and content
hashes computed in the shell with `sha256sum` over hand-written canonical documents (worklog
2026-09-13). Nothing here derives an expectation from the module under test.
"""

import hashlib
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from swing.calculation.aggregation import aggregate_interval, interval_bars_from_minutes
from swing.calculation.contracts import bar_logical_key_text, make_bar_key
from swing.calculation.series import select_bars, select_daily_bars
from swing.calculation.sessions import Interval, closed_intervals, session_on
from swing.calculation.types import (
    BarRevision,
    DerivedBar,
    PriceBasis,
    QualityStatus,
    SessionWindow,
    Timeframe,
)
from swing.ingestion.market_data import parse_bar_file, parse_session_file

FIXTURE_DIR = Path(__file__).resolve().parents[2] / "fixtures" / "demo"
SESSIONS = parse_session_file((FIXTURE_DIR / "sessions.csv").read_bytes())
FEED = "fixture"
NEXT_AS_OF = datetime(2026, 8, 28, 20, 5, tzinfo=UTC)
EARLY_AS_OF = datetime(2025, 11, 28, 18, 5, tzinfo=UTC)

# (open, high, low, close) of every half hour, from the generator's HALF_HOURS table.
A1_NEXT = [
    ("99.60", "100.50", "99.50", "100.40"),
    ("100.40", "100.45", "100.10", "100.17"),
    ("100.17", "100.20", "99.60", "99.70"),
    ("99.70", "99.90", "99.65", "99.83"),
    ("99.83", "100.55", "99.80", "100.50"),
    ("100.50", "100.70", "100.45", "100.60"),
    ("100.60", "100.65", "100.50", "100.55"),
    ("100.55", "100.75", "100.50", "100.70"),
    ("100.70", "100.75", "100.60", "100.65"),
    ("100.65", "100.85", "100.60", "100.80"),
    ("100.80", "100.85", "100.70", "100.75"),
    ("100.75", "100.95", "100.70", "100.90"),
    ("100.90", "101.05", "100.85", "101.00"),
]
A2_NEXT = [
    ("109.20", "109.85", "109.10", "109.80"),
    ("109.80", "110.05", "109.75", "110.00"),
    ("110.00", "110.25", "109.95", "110.20"),
    ("110.20", "110.25", "109.90", "109.95"),
    ("109.95", "110.15", "109.90", "110.10"),
    ("110.10", "110.35", "110.05", "110.30"),
    ("110.30", "110.45", "110.25", "110.40"),
    ("110.40", "110.45", "110.30", "110.35"),
    ("110.35", "110.55", "110.30", "110.50"),
    ("110.50", "110.55", "110.40", "110.45"),
    ("110.45", "110.65", "110.40", "110.60"),
    ("110.60", "110.65", "110.50", "110.55"),
    ("110.55", "110.75", "110.50", "110.70"),
]
A1_EARLY = [
    ("58.00", "58.60", "57.90", "58.40"),
    ("58.40", "59.00", "58.30", "58.90"),
    ("58.90", "59.25", "58.80", "59.00"),
    ("59.00", "59.10", "58.00", "58.20"),
    ("58.20", "58.30", "57.25", "57.60"),
    ("57.60", "58.10", "57.50", "58.00"),
    ("58.00", "58.35", "57.95", "58.25"),
]
A2_EARLY = [
    ("74.40", "75.00", "74.30", "74.90"),
    ("74.90", "75.60", "74.80", "75.50"),
    ("75.50", "75.80", "75.40", "75.60"),
    ("75.60", "75.70", "74.60", "74.80"),
    ("74.80", "74.90", "73.40", "73.90"),
    ("73.90", "74.40", "73.80", "74.30"),
    ("74.30", "74.70", "74.20", "74.60"),
]

# sha256sum in the shell over hand-written canonical documents (worklog 2026-09-13):
# the 15:30 minute of SYN-A1 on 2026-08-28 as {"close":"99.85","high":"99.85",
# "is_closed":true,"low":"99.83","open":"99.83","volume":"2000"}, the 15:59 minute likewise,
# and {"minute_revisions":[<the 30 hashes of 15:30..15:59 in order>]} (2032 bytes).
TRIGGER_FIRST_MINUTE_HASH = "706d401a37ac32bda8ea86e59cc97852261d69e2a9af49c38fbc7fe16d393589"
TRIGGER_CLOSING_HASH = "03a75093842e3d1f2aab8fa9991be046917dc6c38c9c8be3d65fb39471e928af"
TRIGGER_SOURCE_HASH = "6d7849ad1110f992b488f709752a3411a87290551b390ae3fb983499f6d6a3f3"


def _read_bars(relative: str) -> tuple[BarRevision, ...]:
    data = (FIXTURE_DIR / relative).read_bytes()
    return parse_bar_file(data, feed=FEED, raw_object_hash=hashlib.sha256(data).hexdigest())


def _minutes(instrument_id: str, session: str) -> tuple[BarRevision, ...]:
    return _read_bars(f"bars/minute/{instrument_id}.{session}.csv")


def _session(session_date: date) -> SessionWindow:
    session = session_on(SESSIONS, session_date)
    assert session is not None
    return session


def _selected(
    bars: tuple[BarRevision, ...], instrument_id: str, as_of: datetime
) -> dict[datetime, BarRevision]:
    selected = select_bars(bars, as_of=as_of, feed=FEED, timeframe=Timeframe.MINUTE)
    return selected.get((instrument_id, PriceBasis.RAW), {})


def _derive(
    bars: tuple[BarRevision, ...], session_date: date, instrument_id: str, as_of: datetime
) -> tuple[DerivedBar | None, ...]:
    # the composition `reclaim.evaluate_reclaim` performs for each row, here at `as_of` where
    # reclaim uses the row's `known_at` (issue #28)
    return interval_bars_from_minutes(
        _selected(bars, instrument_id, as_of), closed_intervals(_session(session_date)), as_of=as_of
    )


def _session_bar(
    bars: tuple[BarRevision, ...], session_date: date, instrument_id: str, as_of: datetime
) -> DerivedBar | None:
    """The whole session as one daily bar from the same minutes (issue #28). It holds no cutoff
    rule of its own: the bar exists only once `interval_bars_from_minutes` yields the last
    interval."""
    intervals = closed_intervals(_session(session_date))
    minutes = _selected(bars, instrument_id, as_of)
    if interval_bars_from_minutes(minutes, intervals[-1:], as_of=as_of)[0] is None:
        return None
    whole = Interval(start=intervals[0].start, end=intervals[-1].end)
    return aggregate_interval(minutes, whole, timeframe=Timeframe.DAY)


def _ohlc(bar: DerivedBar) -> tuple[str, str, str, str]:
    return (str(bar.open), str(bar.high), str(bar.low), str(bar.close))


@pytest.mark.parametrize(
    ("instrument_id", "session_date", "as_of", "expected", "volume"),
    [
        ("SYN-A1", date(2026, 8, 28), NEXT_AS_OF, A1_NEXT, "60000"),
        ("SYN-A2", date(2026, 8, 28), NEXT_AS_OF, A2_NEXT, "60000"),
        ("SYN-A1", date(2025, 11, 28), EARLY_AS_OF, A1_EARLY, "144000"),
        ("SYN-A2", date(2025, 11, 28), EARLY_AS_OF, A2_EARLY, "144000"),
    ],
)
def test_thirty_minute_bars_equal_the_scripted_half_hours(
    instrument_id: str,
    session_date: date,
    as_of: datetime,
    expected: list[tuple[str, str, str, str]],
    volume: str,
) -> None:
    bars = _derive(
        _minutes(instrument_id, session_date.isoformat()), session_date, instrument_id, as_of
    )
    assert len(bars) == len(expected)
    complete = [bar for bar in bars if bar is not None]
    assert len(complete) == len(bars)
    assert [_ohlc(bar) for bar in complete] == expected
    for bar in complete:
        assert bar.volume == Decimal(volume)
        assert bar.minute_count == 30
        assert bar.timeframe is Timeframe.THIRTY_MINUTE
        assert bar.price_basis is PriceBasis.RAW
        assert (bar.instrument_id, bar.feed) == (instrument_id, FEED)
        assert bar.interval_end - bar.interval_start == timedelta(minutes=30)
    session = _session(session_date)
    assert complete[0].interval_start == session.open_at
    assert complete[-1].interval_end == session.close_at


def test_the_triggering_bar_carries_readiness_and_lineage() -> None:
    bars = _derive(_minutes("SYN-A1", "2026-08-28"), date(2026, 8, 28), "SYN-A1", NEXT_AS_OF)
    bar = bars[4]
    assert bar is not None
    assert bar.interval_start == datetime(2026, 8, 28, 15, 30, tzinfo=UTC)
    assert bar.interval_end == datetime(2026, 8, 28, 16, 0, tzinfo=UTC)
    # the bar is usable when its last minute is: received 5 s and ready 60 s after 16:00:00Z
    assert bar.received_at == datetime(2026, 8, 28, 16, 0, 5, tzinfo=UTC)
    assert bar.ready_at == datetime(2026, 8, 28, 16, 1, tzinfo=UTC)
    assert bar.closing_revision_key == make_bar_key(
        instrument_id="SYN-A1",
        feed=FEED,
        timeframe=Timeframe.MINUTE,
        interval_start=datetime(2026, 8, 28, 15, 59, tzinfo=UTC),
        price_basis=PriceBasis.RAW,
    )
    assert (
        bar_logical_key_text(bar.closing_revision_key)
        == "SYN-A1|fixture|1m|2026-08-28T15:59:00.000000Z|raw"
    )
    assert bar.closing_revision_hash == TRIGGER_CLOSING_HASH
    assert bar.source_hash == TRIGGER_SOURCE_HASH
    first = next(
        m
        for m in _minutes("SYN-A1", "2026-08-28")
        if m.key.interval_start == datetime(2026, 8, 28, 15, 30, tzinfo=UTC)
    )
    assert first.content_hash == TRIGGER_FIRST_MINUTE_HASH


@pytest.mark.parametrize(
    ("instrument_id", "session_date", "as_of", "source", "minute_count"),
    [
        ("SYN-A1", date(2026, 8, 28), NEXT_AS_OF, "bars/next_session/daily.raw.csv", 390),
        ("SYN-A2", date(2026, 8, 28), NEXT_AS_OF, "bars/next_session/daily.raw.csv", 390),
        ("SYN-A1", date(2025, 11, 28), EARLY_AS_OF, "bars/daily/SYN-A1.raw.csv", 210),
        ("SYN-A2", date(2025, 11, 28), EARLY_AS_OF, "bars/daily/SYN-A2.raw.csv", 210),
    ],
)
def test_the_session_bar_equals_the_daily_row_the_fixture_ships(
    instrument_id: str, session_date: date, as_of: datetime, source: str, minute_count: int
) -> None:
    derived = _session_bar(
        _minutes(instrument_id, session_date.isoformat()), session_date, instrument_id, as_of
    )
    assert derived is not None
    assert derived.timeframe is Timeframe.DAY
    assert derived.minute_count == minute_count
    daily = next(
        bar
        for bar in _read_bars(source)
        if bar.key.instrument_id == instrument_id
        and bar.key.interval_start.date() == session_date
        and bar.key.price_basis is PriceBasis.RAW
    )
    assert (derived.open, derived.high, derived.low, derived.close, derived.volume) == (
        daily.open,
        daily.high,
        daily.low,
        daily.close,
        daily.volume,
    )
    assert (derived.interval_start, derived.interval_end) == (
        daily.key.interval_start,
        daily.interval_end,
    )


def test_an_interval_is_unavailable_until_its_last_minute_is_ready() -> None:
    minutes = _minutes("SYN-A1", "2026-08-28")
    at_end = _derive(
        minutes, date(2026, 8, 28), "SYN-A1", datetime(2026, 8, 28, 14, 0, 30, tzinfo=UTC)
    )
    assert all(bar is None for bar in at_end) and len(at_end) == 13
    ready = _derive(minutes, date(2026, 8, 28), "SYN-A1", datetime(2026, 8, 28, 14, 1, tzinfo=UTC))
    assert ready[0] is not None and ready[0].close == Decimal("100.40")
    assert all(bar is None for bar in ready[1:])


def test_a_missing_minute_leaves_the_interval_unavailable_never_partial() -> None:
    dropped = datetime(2026, 8, 28, 13, 45, tzinfo=UTC)
    minutes = tuple(m for m in _minutes("SYN-A1", "2026-08-28") if m.key.interval_start != dropped)
    assert len(minutes) == 389
    bars = _derive(minutes, date(2026, 8, 28), "SYN-A1", NEXT_AS_OF)
    assert bars[0] is None
    assert bars[1] is not None and bars[1].open == Decimal("100.40")
    assert sum(1 for bar in bars if bar is not None) == 12


def test_the_open_snapshot_cannot_complete_the_last_interval() -> None:
    closed = _minutes("SYN-A2", "2026-08-28")
    snapshot = _read_bars("bars/minute/SYN-A2.2026-08-28.open-snapshot.csv")
    last_start = datetime(2026, 8, 28, 19, 59, tzinfo=UTC)
    without_last = tuple(m for m in closed if m.key.interval_start != last_start)
    bars = _derive(without_last + snapshot, date(2026, 8, 28), "SYN-A2", NEXT_AS_OF)
    assert bars[12] is None and bars[11] is not None
    both = _derive(closed + snapshot, date(2026, 8, 28), "SYN-A2", NEXT_AS_OF)
    last = both[12]
    assert last is not None
    assert last.volume == Decimal("60000") and last.close == Decimal("110.70")
    assert last.closing_revision_hash == closed[-1].content_hash
    assert last.closing_revision_hash != snapshot[0].content_hash


def test_bars_of_another_feed_or_quality_are_ignored() -> None:
    minutes = _minutes("SYN-A1", "2026-08-28")
    other_feed = tuple(replace(m, key=replace(m.key, feed="other")) for m in minutes)
    assert all(bar is None for bar in _derive(other_feed, date(2026, 8, 28), "SYN-A1", NEXT_AS_OF))
    flagged = datetime(2026, 8, 28, 13, 40, tzinfo=UTC)
    suspect = tuple(
        replace(m, quality_status=QualityStatus.SUSPECT) if m.key.interval_start == flagged else m
        for m in minutes
    )
    bars = _derive(suspect, date(2026, 8, 28), "SYN-A1", NEXT_AS_OF)
    assert bars[0] is None and bars[1] is not None


def test_select_bars_generalises_the_daily_selection_without_changing_it() -> None:
    bars = (
        _read_bars("bars/daily/SYN-A1.raw.csv")
        + _read_bars("bars/next_session/daily.raw.csv")
        + _minutes("SYN-A1", "2026-08-28")
    )
    daily_as_of = datetime(2026, 8, 27, 20, 5, tzinfo=UTC)
    # bars/daily/SYN-A1.raw.csv ships 260 raw daily rows, the last for 2026-08-27 ready at
    # 20:01:00Z; the 15 next-session rows are ready at 2026-08-28T20:01:00Z (row counts by
    # grep -c '', 2026-09-13). Both selections must show exactly that, not merely each other.
    for selection in (
        select_daily_bars(bars, as_of=daily_as_of, feed=FEED),
        select_bars(bars, as_of=daily_as_of, feed=FEED, timeframe=Timeframe.DAY),
    ):
        assert set(selection) == {("SYN-A1", PriceBasis.RAW)}
        assert len(selection[("SYN-A1", PriceBasis.RAW)]) == 260
        assert max(selection[("SYN-A1", PriceBasis.RAW)]) == datetime(
            2026, 8, 27, 13, 30, tzinfo=UTC
        )
    minute = select_bars(bars, as_of=NEXT_AS_OF, feed=FEED, timeframe=Timeframe.MINUTE)
    assert set(minute) == {("SYN-A1", PriceBasis.RAW)}
    assert len(minute[("SYN-A1", PriceBasis.RAW)]) == 390
    assert select_bars(bars, as_of=daily_as_of, feed=FEED, timeframe=Timeframe.MINUTE) == {}


def test_no_bar_exists_for_an_interval_that_has_not_ended_at_the_cutoff() -> None:
    """Issue #12: the engine holds the rule itself. A closed minute usable before its own end
    cannot be built through `make_bar_revision` since #11, so the case is built with
    `dataclasses.replace`; at 14:59:45Z the third interval (14:30-15:00) has not ended. At
    19:59:59Z all 390 minutes are selected, so only the rule leaves out the session bar."""
    early = tuple(
        replace(m, ready_at=m.key.interval_start + timedelta(seconds=30))
        for m in _minutes("SYN-A1", "2026-08-28")
    )
    bars = _derive(
        early, date(2026, 8, 28), "SYN-A1", datetime(2026, 8, 28, 14, 59, 45, tzinfo=UTC)
    )
    assert [None if bar is None else str(bar.close) for bar in bars] == [
        "100.40",
        "100.17",
        *([None] * 11),
    ]
    session_bar = _session_bar(
        early, date(2026, 8, 28), "SYN-A1", datetime(2026, 8, 28, 19, 59, 59, tzinfo=UTC)
    )
    assert session_bar is None
