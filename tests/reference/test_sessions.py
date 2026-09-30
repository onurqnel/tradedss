"""Independent references for the closed 30-minute intervals of stage 6 (issue #4).

The 13 / 7 / 0 counts come from the session contract's UTC bounds, never from a constant:
the fixture's hand-listed sessions (`fixtures/demo/sessions.csv`, offsets written by hand
from the US daylight-saving rule) and hand-built #1 `MarketSession` values. Every expected
instant below is written out by hand; nothing is read from the module under test.
"""

from datetime import UTC, date, datetime, time, timedelta, timezone
from pathlib import Path

import pytest

from swing.calculation.contracts import ContractError, make_market_session
from swing.calculation.sessions import (
    INTERVAL_LENGTH,
    Interval,
    closed_intervals,
    interval_ended,
    session_closing_at,
    session_on,
    starts_between_sessions,
)
from swing.calculation.types import SessionKind, SessionWindow
from swing.ingestion.market_data import parse_session_file

FIXTURE_DIR = Path(__file__).resolve().parents[2] / "fixtures" / "demo"
SESSIONS = parse_session_file((FIXTURE_DIR / "sessions.csv").read_bytes())


def _starts(intervals: tuple[Interval, ...]) -> list[str]:
    return [interval.start.strftime("%H:%M") for interval in intervals]


def _session(session_date: date) -> SessionWindow:
    session = session_on(SESSIONS, session_date)
    assert session is not None, session_date
    return session


def test_the_interval_length_is_thirty_minutes() -> None:
    assert INTERVAL_LENGTH == timedelta(minutes=30)


def test_a_regular_fixture_session_yields_thirteen_closed_intervals() -> None:
    intervals = closed_intervals(_session(date(2026, 8, 28)))
    assert len(intervals) == 13
    assert _starts(intervals) == [
        "13:30",
        "14:00",
        "14:30",
        "15:00",
        "15:30",
        "16:00",
        "16:30",
        "17:00",
        "17:30",
        "18:00",
        "18:30",
        "19:00",
        "19:30",
    ]
    assert intervals[0] == Interval(
        start=datetime(2026, 8, 28, 13, 30, tzinfo=UTC),
        end=datetime(2026, 8, 28, 14, 0, tzinfo=UTC),
    )
    assert intervals[-1] == Interval(
        start=datetime(2026, 8, 28, 19, 30, tzinfo=UTC),
        end=datetime(2026, 8, 28, 20, 0, tzinfo=UTC),
    )
    assert all(i.end - i.start == timedelta(minutes=30) for i in intervals)
    assert all(b.start == a.end for a, b in zip(intervals, intervals[1:], strict=False))


def test_the_thirteen_hundred_early_close_yields_seven() -> None:
    intervals = closed_intervals(_session(date(2025, 11, 28)))
    assert len(intervals) == 7
    assert _starts(intervals) == ["14:30", "15:00", "15:30", "16:00", "16:30", "17:00", "17:30"]
    assert intervals[-1].end == datetime(2025, 11, 28, 18, 0, tzinfo=UTC)


def test_a_holiday_yields_no_interval() -> None:
    # Thanksgiving 2025 has no row in the fixture list: no window, nothing to aggregate.
    assert session_on(SESSIONS, date(2025, 11, 27)) is None
    # The #1 contract's holiday shape (a kind without bounds) yields none as well.
    holiday = make_market_session(
        exchange="XNYS",
        session_date=date(2025, 11, 27),
        session_kind=SessionKind.HOLIDAY,
        open_at=None,
        close_at=None,
        calendar_version="hand",
        tzdata_version="hand",
    )
    assert closed_intervals(holiday) == ()


def test_a_market_session_early_close_from_the_contract_yields_seven() -> None:
    session = make_market_session(
        exchange="XNYS",
        session_date=date(2025, 11, 28),
        session_kind=SessionKind.EARLY_CLOSE,
        open_at=datetime(2025, 11, 28, 14, 30, tzinfo=UTC),
        close_at=datetime(2025, 11, 28, 18, 0, tzinfo=UTC),
        calendar_version="hand",
        tzdata_version="hand",
    )
    intervals = closed_intervals(session)
    assert len(intervals) == 7
    assert intervals[0].start == datetime(2025, 11, 28, 14, 30, tzinfo=UTC)
    assert intervals[-1].end == datetime(2025, 11, 28, 18, 0, tzinfo=UTC)


@pytest.mark.parametrize(
    ("session_date", "first_start", "offset_hours"),
    [
        (date(2025, 10, 31), datetime(2025, 10, 31, 13, 30, tzinfo=UTC), -4),  # last EDT session
        (date(2025, 11, 3), datetime(2025, 11, 3, 14, 30, tzinfo=UTC), -5),  # first EST session
        (date(2026, 3, 6), datetime(2026, 3, 6, 14, 30, tzinfo=UTC), -5),  # last EST session
        (date(2026, 3, 9), datetime(2026, 3, 9, 13, 30, tzinfo=UTC), -4),  # first EDT session
    ],
)
def test_dst_boundaries_keep_thirteen_intervals_anchored_at_the_local_open(
    session_date: date, first_start: datetime, offset_hours: int
) -> None:
    intervals = closed_intervals(_session(session_date))
    assert len(intervals) == 13
    assert intervals[0].start == first_start
    # The local wall clock is 09:30-16:00 on both sides of the change: UTC plus the hand-listed
    # offset of that day; only the UTC anchor moves by one hour.
    assert (intervals[0].start + timedelta(hours=offset_hours)).time() == time(9, 30)
    assert (intervals[-1].end + timedelta(hours=offset_hours)).time() == time(16, 0)


def test_the_count_follows_the_bounds_not_a_constant() -> None:
    short = SessionWindow(
        session_date=date(2026, 9, 1),
        open_at=datetime(2026, 9, 1, 13, 30, tzinfo=UTC),
        close_at=datetime(2026, 9, 1, 16, 0, tzinfo=UTC),
    )
    assert len(closed_intervals(short)) == 5
    odd = SessionWindow(
        session_date=date(2026, 9, 1),
        open_at=datetime(2026, 9, 1, 13, 30, tzinfo=UTC),
        close_at=datetime(2026, 9, 1, 16, 5, tzinfo=UTC),
    )
    with pytest.raises(ContractError):
        closed_intervals(odd)


def test_a_zero_interval_length_is_refused() -> None:
    # `closed_intervals`: "an interval length must be positive" (its error text); zero is not
    # positive. The smallest positive length, one microsecond, is accepted: a session of one
    # microsecond holds exactly one such interval, from its open to its close.
    regular = _session(date(2026, 8, 28))
    with pytest.raises(ContractError, match="an interval length must be positive"):
        closed_intervals(regular, length=timedelta(0))
    open_at = datetime(2026, 9, 1, 13, 30, tzinfo=UTC)
    close_at = datetime(2026, 9, 1, 13, 30, 0, 1, tzinfo=UTC)
    shortest = SessionWindow(session_date=date(2026, 9, 1), open_at=open_at, close_at=close_at)
    assert closed_intervals(shortest, length=timedelta(microseconds=1)) == (
        Interval(start=open_at, end=close_at),
    )


def test_a_session_closing_at_its_open_is_refused() -> None:
    # The session contract: "every other kind has an open strictly before its close"
    # (`make_market_session`), "a non-holiday session needs a non-NULL close after its open"
    # (ADR, `market_session_shape`); `closed_intervals` yields none for a holiday only. A
    # window whose close equals its open is no session, not a session of zero intervals.
    instant = datetime(2026, 9, 1, 13, 30, tzinfo=UTC)
    empty = SessionWindow(session_date=date(2026, 9, 1), open_at=instant, close_at=instant)
    with pytest.raises(ContractError, match="session 2026-09-01"):
        closed_intervals(empty)


def test_an_interval_ending_at_the_cutoff_has_ended() -> None:
    # `interval_ended`: "the end itself counts as ended" (issue #12). The 13:30-14:00Z
    # interval has ended at 14:00:00Z and not at 13:59:59.999999Z.
    interval = Interval(
        start=datetime(2026, 8, 28, 13, 30, tzinfo=UTC),
        end=datetime(2026, 8, 28, 14, 0, tzinfo=UTC),
    )
    assert interval_ended(interval, datetime(2026, 8, 28, 14, 0, tzinfo=UTC)) is True
    assert interval_ended(interval, datetime(2026, 8, 28, 13, 59, 59, 999999, tzinfo=UTC)) is False
    assert interval_ended(interval, datetime(2026, 8, 28, 14, 0, 0, 1, tzinfo=UTC)) is True


def test_the_reclaim_session_is_found_by_its_close() -> None:
    session = session_closing_at(SESSIONS, datetime(2026, 8, 28, 20, 0, tzinfo=UTC))
    assert session is not None and session.session_date == date(2026, 8, 28)
    assert session_closing_at(SESSIONS, datetime(2026, 8, 29, 20, 0, tzinfo=UTC)) is None
    same_instant = datetime(2026, 8, 28, 16, 0, tzinfo=timezone(timedelta(hours=-4)))
    found = session_closing_at(SESSIONS, same_instant)
    assert found is not None and found.session_date == date(2026, 8, 28)


def test_a_start_between_the_session_and_its_listed_neighbours_is_flagged() -> None:
    # Issue #6: a one-minute bar of the session starts from the open to one minute before the
    # close. A start in [previous listed close, open) or [close, next listed open) is flagged, a
    # start inside a neighbouring session is not, and a missing neighbour leaves its side open.
    friday = _session(date(2026, 8, 28))
    monday = SessionWindow(
        session_date=date(2026, 8, 31),
        open_at=datetime(2026, 8, 31, 13, 30, tzinfo=UTC),
        close_at=datetime(2026, 8, 31, 20, 0, tzinfo=UTC),
    )
    listed = (_session(date(2026, 8, 27)), friday, monday)
    starts = [
        datetime(2026, 8, 27, 19, 59, tzinfo=UTC),  # Thursday's last minute
        datetime(2026, 8, 27, 20, 0, tzinfo=UTC),  # Thursday's close
        datetime(2026, 8, 28, 13, 29, tzinfo=UTC),
        datetime(2026, 8, 28, 13, 30, tzinfo=UTC),  # Friday's open
        datetime(2026, 8, 28, 19, 59, tzinfo=UTC),  # Friday's last minute
        datetime(2026, 8, 28, 20, 0, tzinfo=UTC),  # Friday's close
        datetime(2026, 8, 31, 13, 29, tzinfo=UTC),
        datetime(2026, 8, 31, 13, 30, tzinfo=UTC),  # Monday's open
    ]
    assert [starts_between_sessions(listed, friday, (start,)) for start in starts] == [
        False,
        True,
        True,
        False,
        False,
        True,
        True,
        False,
    ]
    assert starts_between_sessions(listed, friday, ()) is False
    # listed alone, Thursday's last minute and Monday's open both lie beside it
    alone = (friday,)
    assert starts_between_sessions(alone, friday, (starts[0],)) is True
    assert starts_between_sessions(alone, friday, (starts[-1],)) is True
