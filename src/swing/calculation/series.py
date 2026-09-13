"""Point-in-time bar selection and session-aligned daily series (issues #3 and #4).

The engine receives every bar revision it may consider and the ordered session list, and
selects here what was closed and ready at the cutoff: per logical key the revision with the
latest `ready_at` not after `as_of` (ties by `received_at`, then `content_hash`). Bars are
then aligned to the sessions by their `interval_start`; a session without a bar is `None`,
and a window that contains such a gap is unknown as a whole.
"""

from collections.abc import Iterable, Mapping, Sequence
from datetime import datetime

from swing.calculation.contracts import ContractError
from swing.calculation.timebase import to_utc_instant
from swing.calculation.types import BarRevision, PriceBasis, SessionWindow, Timeframe

type AlignedSeries = tuple[BarRevision | None, ...]
type SelectedBars = dict[tuple[str, PriceBasis], dict[datetime, BarRevision]]


def validate_sessions(sessions: Sequence[SessionWindow]) -> tuple[SessionWindow, ...]:
    """Sessions must be strictly ascending by date with UTC bounds that do not overlap."""
    ordered = tuple(sessions)
    for previous, current in zip(ordered, ordered[1:], strict=False):
        if current.session_date <= previous.session_date:
            raise ContractError("sessions must be strictly ascending by session_date")
        if current.open_at < previous.close_at:
            raise ContractError("sessions must not overlap")
    for session in ordered:
        if session.close_at <= session.open_at:
            raise ContractError(f"session {session.session_date} closes before it opens")
    return ordered


def cutoff_index(sessions: Sequence[SessionWindow], as_of: datetime) -> int | None:
    """Index of the last session whose close is not after `as_of`; None when none has closed."""
    cutoff = to_utc_instant(as_of)
    index: int | None = None
    for position, session in enumerate(sessions):
        if session.close_at <= cutoff:
            index = position
    return index


def select_bars(
    bars: Iterable[BarRevision], *, as_of: datetime, feed: str, timeframe: Timeframe
) -> SelectedBars:
    """Closed, `ok`, ready-at-or-before-`as_of` revisions of one feed and timeframe, one per key.

    A bar of another feed is a different logical bar (the key includes the feed) and never
    competes as a revision; the run names its feed and sees only that (#10). #4 applies the
    same rule to minute revisions before aggregating them.
    """
    cutoff = to_utc_instant(as_of)
    selected: SelectedBars = {}
    for bar in bars:
        if bar.key.feed != feed:
            continue
        if bar.key.timeframe is not timeframe or not bar.is_closed:
            continue
        if bar.quality_status.value != "ok" or bar.ready_at > cutoff:
            continue
        by_start = selected.setdefault((bar.key.instrument_id, bar.key.price_basis), {})
        current = by_start.get(bar.key.interval_start)
        if current is None or _revision_order(bar) > _revision_order(current):
            by_start[bar.key.interval_start] = bar
    return selected


def select_daily_bars(bars: Iterable[BarRevision], *, as_of: datetime, feed: str) -> SelectedBars:
    """The daily-bar selection of #3: `select_bars` with `Timeframe.DAY`."""
    return select_bars(bars, as_of=as_of, feed=feed, timeframe=Timeframe.DAY)


def align(
    by_start: Mapping[datetime, BarRevision] | None, sessions: Sequence[SessionWindow]
) -> AlignedSeries:
    """One slot per session, matched by `interval_start == open_at`; a missing bar is None."""
    if by_start is None:
        return tuple(None for _ in sessions)
    return tuple(by_start.get(session.open_at) for session in sessions)


def window(series: AlignedSeries, length: int) -> tuple[BarRevision, ...] | None:
    """The last `length` bars, or None when the series is shorter or has a gap inside."""
    if length <= 0:
        raise ContractError("a window needs a positive length")
    if len(series) < length:
        return None
    tail = series[-length:]
    if any(bar is None for bar in tail):
        return None
    return tuple(bar for bar in tail if bar is not None)


def _revision_order(bar: BarRevision) -> tuple[datetime, datetime, str]:
    return (bar.ready_at, bar.received_at, bar.content_hash)
