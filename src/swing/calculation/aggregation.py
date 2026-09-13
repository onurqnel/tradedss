"""Deterministic minute-to-30-minute and minute-to-daily aggregation (stage 6, issue #4).

A derived bar exists only when every minute of its interval has a closed, `ok` revision that
was ready at the cutoff (the #3 selection rule per logical key, applied to minute bars) and the
interval itself has ended at the cutoff (issue #12: the engine holds this rule itself, whatever
a revision's `ready_at` claims); one missing minute leaves the interval unavailable, never a
partial bar. OHLCV are the first open,
the highest high, the lowest low, the last close and the summed volume as exact Decimals,
unquantized. The bar is usable when its last-ready minute is, and its identity is the lineage
of the minute revisions it was built from. Pure: no clock, file, database or network.
"""

from collections.abc import Iterable, Mapping, Sequence
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Final

from swing.calculation.contracts import CanonicalValue, canonical_json_bytes, sha256_hex
from swing.calculation.numeric import numeric_localcontext
from swing.calculation.series import select_bars
from swing.calculation.sessions import Interval, closed_intervals, interval_ended
from swing.calculation.timebase import to_utc_instant
from swing.calculation.types import (
    BarRevision,
    DerivedBar,
    MarketSession,
    PriceBasis,
    SessionWindow,
    Timeframe,
)

MINUTE: Final = timedelta(minutes=1)


def source_hash(content_hashes: Sequence[str]) -> str:
    """The lineage identity of a derived bar: sha256 over its minute revisions' content hashes.

    A derived identity, never a `bar_revision.content_hash` (those hash source texts).
    """
    document: dict[str, CanonicalValue] = {"minute_revisions": list(content_hashes)}
    return sha256_hex(canonical_json_bytes(document))


def aggregate_interval(
    minutes: Mapping[datetime, BarRevision], interval: Interval, *, timeframe: Timeframe
) -> DerivedBar | None:
    """The bar of one interval from selected minute revisions, or None when a minute is absent."""
    revisions: list[BarRevision] = []
    cursor = interval.start
    while cursor < interval.end:
        bar = minutes.get(cursor)
        if bar is None or bar.key.timeframe is not Timeframe.MINUTE:
            return None
        if bar.interval_end != cursor + MINUTE:
            return None
        revisions.append(bar)
        cursor += MINUTE
    if not revisions:
        return None
    first, last = revisions[0], revisions[-1]
    with numeric_localcontext():
        high = max(bar.high for bar in revisions)
        low = min(bar.low for bar in revisions)
        volume = sum((bar.volume for bar in revisions), Decimal(0))
    return DerivedBar(
        instrument_id=first.key.instrument_id,
        feed=first.key.feed,
        timeframe=timeframe,
        price_basis=first.key.price_basis,
        interval_start=interval.start,
        interval_end=interval.end,
        open=first.open,
        high=high,
        low=low,
        close=last.close,
        volume=volume,
        received_at=max(bar.received_at for bar in revisions),
        ready_at=max(bar.ready_at for bar in revisions),
        minute_count=len(revisions),
        source_hash=source_hash([bar.content_hash for bar in revisions]),
        closing_revision_key=last.key,
        closing_revision_hash=last.content_hash,
    )


def derive_interval_bars(
    bars: Iterable[BarRevision],
    session: SessionWindow | MarketSession,
    *,
    instrument_id: str,
    feed: str,
    price_basis: PriceBasis,
    as_of: datetime,
) -> tuple[DerivedBar | None, ...]:
    """One slot per closed 30-minute interval of the session; None where a minute is missing."""
    minutes = _selected_minutes(
        bars, instrument_id=instrument_id, feed=feed, price_basis=price_basis, as_of=as_of
    )
    return interval_bars_from_minutes(minutes, closed_intervals(session), as_of=as_of)


def interval_bars_from_minutes(
    minutes: Mapping[datetime, BarRevision],
    intervals: Sequence[Interval],
    *,
    as_of: datetime,
) -> tuple[DerivedBar | None, ...]:
    """The bars of the given intervals from minutes already selected at the cutoff.

    The caller selects once per run (`series.select_bars` at the same `as_of`) and derives the
    intervals once per session. An interval that has not ended at `as_of` has no bar, whatever
    the minutes' readiness says.
    """
    cutoff = to_utc_instant(as_of)
    return tuple(
        aggregate_interval(minutes, interval, timeframe=Timeframe.THIRTY_MINUTE)
        if interval_ended(interval, cutoff)
        else None
        for interval in intervals
    )


def derive_session_bar(
    bars: Iterable[BarRevision],
    session: SessionWindow | MarketSession,
    *,
    instrument_id: str,
    feed: str,
    price_basis: PriceBasis,
    as_of: datetime,
) -> DerivedBar | None:
    """The whole session as one daily bar from the same minutes, for the consistency check."""
    intervals = closed_intervals(session)
    if not intervals or not interval_ended(intervals[-1], to_utc_instant(as_of)):
        return None
    minutes = _selected_minutes(
        bars, instrument_id=instrument_id, feed=feed, price_basis=price_basis, as_of=as_of
    )
    whole = Interval(start=intervals[0].start, end=intervals[-1].end)
    return aggregate_interval(minutes, whole, timeframe=Timeframe.DAY)


def _selected_minutes(
    bars: Iterable[BarRevision],
    *,
    instrument_id: str,
    feed: str,
    price_basis: PriceBasis,
    as_of: datetime,
) -> Mapping[datetime, BarRevision]:
    selected = select_bars(bars, as_of=as_of, feed=feed, timeframe=Timeframe.MINUTE)
    return selected.get((instrument_id, price_basis), {})
