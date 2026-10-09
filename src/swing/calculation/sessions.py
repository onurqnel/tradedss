"""Closed intraday intervals of a trading session (stage 6, issue #4).

The count is derived from the session window's UTC bounds, never from a constant: a regular
NYSE session (09:30-16:00 America/New_York, 13:30-20:00Z in EDT and 14:30-21:00Z in EST) has
thirteen 30-minute intervals and a 13:00 early close seven. The `SessionWindow` values come
from the versioned calendar of #7 (`session_calendar.session_windows`) in a run, and also from
the fixture's hand-listed sessions in the engine tests; a holiday has no window, so it yields no
interval (issue #28). Pure: no clock, no time-zone data; the DST shift is already inside the
bounds.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Final, final

from swing.calculation.contracts import ContractError
from swing.calculation.timebase import to_utc_instant
from swing.calculation.types import SessionWindow

INTERVAL_LENGTH: Final = timedelta(minutes=30)
"""The stage-6 bar length of design 03; a different length is a new setup version, not a knob."""


@final
@dataclass(frozen=True, slots=True)
class Interval:
    """One closed interval `[start, end)` of a session, both UTC instants."""

    start: datetime
    end: datetime


def closed_intervals(
    session: SessionWindow, *, length: timedelta = INTERVAL_LENGTH
) -> tuple[Interval, ...]:
    """The consecutive intervals from the window's open to its close.

    A run's windows are those `session_calendar.session_windows` projects, none for a holiday,
    so a holiday yields no intervals because it has no window. The session span must be a whole
    number of intervals; anything else is a contract error, never a truncated or padded last
    interval.
    """
    if length <= timedelta(0):
        raise ContractError("an interval length must be positive")
    open_at, close_at = to_utc_instant(session.open_at), to_utc_instant(session.close_at)
    span = close_at - open_at
    if span <= timedelta(0):
        raise ContractError(f"session {session.session_date} closes before it opens")
    if span % length != timedelta(0):
        raise ContractError(
            f"session {session.session_date} spans {span}, not a whole number of {length} intervals"
        )
    count = span // length
    return tuple(
        Interval(start=open_at + number * length, end=open_at + (number + 1) * length)
        for number in range(count)
    )


def interval_ended(interval: Interval, cutoff: datetime) -> bool:
    """Whether the interval has ended at the cutoff (issue #12): no bar exists for one that has
    not, whatever a minute revision's readiness claims; the end itself counts as ended."""
    return interval.end <= cutoff


def session_on(sessions: Sequence[SessionWindow], session_date: date) -> SessionWindow | None:
    """The window listed for a local date; an absent date is a holiday or an uncovered day."""
    matches = [session for session in sessions if session.session_date == session_date]
    if len(matches) > 1:
        raise ContractError(f"the session list names {session_date} more than once")
    return matches[0] if matches else None


def session_closing_at(
    sessions: Sequence[SessionWindow], close_at: datetime
) -> SessionWindow | None:
    """The window whose close is the given instant (a frozen setup's `expires_at`), if any."""
    instant = to_utc_instant(close_at)
    matches = [session for session in sessions if session.close_at == instant]
    if len(matches) > 1:
        raise ContractError(f"the session list has several sessions closing at {instant}")
    return matches[0] if matches else None


def starts_between_sessions(
    sessions: Sequence[SessionWindow], session: SessionWindow, starts: Sequence[datetime]
) -> bool:
    """Whether a bar starts between the session and its listed neighbours (issue #6).

    Such a bar means the listed bounds and the bars disagree: a shifted session row or bars
    stamped in the wrong zone. A missing neighbour leaves that side unbounded; `session` is a
    window of the validated `sessions`.
    """
    # ponytail: a feed's pre/post-market minutes land here too, making every row unknown until
    # its adapter filters them
    index = sessions.index(session)
    after_previous = sessions[index - 1].close_at if index > 0 else None
    before_next = sessions[index + 1].open_at if index + 1 < len(sessions) else None
    for start in starts:
        if start < session.open_at and (after_previous is None or start >= after_previous):
            return True
        if start >= session.close_at and (before_next is None or start < before_next):
            return True
    return False
