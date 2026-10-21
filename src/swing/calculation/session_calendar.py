"""The versioned session calendar: a local date's session kind and UTC bounds, the session whose
daily bar is final by an instant, a closed session's final instant, and the session after a date.

`calendars/<exchange>-<version>.json` is schema-checked at the I/O boundary
(`swing.infrastructure.calendars`); both that boundary and a replay read the bytes with
`parse_calendar_json` (strict UTF-8, no repeated key), and a replay builds the calendar from the
archived bytes with `calendar_from_document` alone, so this module validates the document a
second time in code:
dates are `YYYY-MM-DD`, wall clocks `HH:MM`, holidays and early closes are ascending weekdays
inside the coverage and never both, an early close lies between the open and the regular close,
and `definition_hash` is recomputed as the sha256 of the canonical JSON of the `definition`
object. Every wall clock becomes an instant through `timebase.local_instant` with the zone read
from the packaged tzdata, so an ambiguous or non-existent local time is rejected, and a date
outside the coverage is a `ContractError`: unknown, never guessed. No clock, network or
database; the packaged zone file is the only data read.
"""

import json
import re
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from typing import Final, final
from zoneinfo import ZoneInfo

from swing.calculation.contracts import (
    CanonicalValue,
    ContractError,
    canonical_json_bytes,
    make_market_session,
    require_text,
    sha256_hex,
)
from swing.calculation.timebase import (
    TimePolicyError,
    local_instant,
    packaged_zone,
    to_utc_instant,
    tzdata_version,
)
from swing.calculation.types import MarketSession, SessionKind, SessionWindow

# a session's daily bar is final at 20:15 local time, after an early close too: it holds the trades
# to the 20:00 extended close, and the free plan delays them 15 minutes
FINAL_AFTER: Final = time(20, 15)
_TOP_KEYS: Final = frozenset(
    {"calendar_version", "title", "description", "sources", "definition", "definition_hash"}
)
_DEFINITION_KEYS: Final = frozenset(
    {"exchange", "time_zone", "coverage", "regular_session", "holidays", "early_closes"}
)
# `[0-9]` rather than `\d`, which also matches non-ASCII digits
_DATE_TEXT: Final = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
_TIME_TEXT: Final = re.compile(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]")


@final
@dataclass(frozen=True, slots=True)
class SessionCalendar:
    """A validated calendar file: its version, hash, zone, coverage and local wall clocks."""

    calendar_version: str
    definition_hash: str
    exchange: str
    time_zone: str
    coverage_start: date
    coverage_end: date
    regular_open: time
    regular_close: time
    holidays: frozenset[date]
    early_closes: Mapping[date, time]


def parse_calendar_json(data: bytes) -> Mapping[str, object]:
    """The JSON object of a calendar file's bytes, read alike by the file boundary and a replay:
    strict UTF-8 (a byte-order mark is refused) and no key repeated within an object, since a
    parser keeps the last of two keys while a reader sees the first. Raises `ValueError`."""
    document = json.loads(data.decode("utf-8"), object_pairs_hook=_unique_keys)
    if not isinstance(document, dict):
        raise ContractError("the calendar file must hold a JSON object")
    return document


def _unique_keys(pairs: list[tuple[str, object]]) -> dict[str, object]:
    document: dict[str, object] = {}
    for key, value in pairs:
        if key in document:
            raise ContractError(f"the calendar file has a repeated key {key!r}")
        document[key] = value
    return document


def calendar_from_document(document: Mapping[str, object]) -> SessionCalendar:
    """Build the calendar; every rule violation is a `ContractError` naming the field."""
    _object(document, "the calendar file", _TOP_KEYS)
    calendar_version = _text(document["calendar_version"], "calendar_version")
    _text(document["title"], "title")
    _text(document["description"], "description")
    sources = document["sources"]
    if not isinstance(sources, list) or not sources:
        raise ContractError("sources must name at least one source")
    definition = _object(document["definition"], "definition", _DEFINITION_KEYS)
    exchange = _text(definition["exchange"], "exchange")
    time_zone = _text(definition["time_zone"], "time_zone")
    try:
        packaged_zone(time_zone)
    except TimePolicyError as error:
        raise ContractError(f"time_zone: {error}") from error
    coverage = _object(definition["coverage"], "coverage", frozenset({"start", "end"}))
    start = _date(coverage["start"], "coverage.start")
    end = _date(coverage["end"], "coverage.end")
    if end < start:
        raise ContractError(f"the coverage ends on {end}, before its start {start}")
    regular = _object(
        definition["regular_session"], "regular_session", frozenset({"open", "close"})
    )
    regular_open = _time(regular["open"], "regular_session.open")
    regular_close = _time(regular["close"], "regular_session.close")
    if regular_close <= regular_open:
        raise ContractError("the regular close must be after the open")

    holidays: list[CanonicalValue] = []
    holiday_days: list[date] = []
    for number, entry in enumerate(_list(definition["holidays"], "holidays")):
        what = f"holidays[{number}]"
        item = _object(entry, what, frozenset({"date", "name"}))
        day = _listed_day(item["date"], what, holiday_days, start, end)
        name = _text(item["name"], f"{what}.name")
        holiday_days.append(day)
        holidays.append({"date": day.isoformat(), "name": name})
    early: list[CanonicalValue] = []
    early_closes: dict[date, time] = {}
    for number, entry in enumerate(_list(definition["early_closes"], "early_closes")):
        what = f"early_closes[{number}]"
        item = _object(entry, what, frozenset({"date", "close", "name"}))
        day = _listed_day(item["date"], what, list(early_closes), start, end)
        if day in holiday_days:
            raise ContractError(f"{day} is listed as a holiday and as an early close")
        close = _time(item["close"], f"{what}.close")
        if close <= regular_open:
            raise ContractError(f"the early close of {day} must be after the open")
        if close >= regular_close:
            raise ContractError(f"the early close of {day} must be before the regular close")
        name = _text(item["name"], f"{what}.name")
        early_closes[day] = close
        early.append({"date": day.isoformat(), "close": _hhmm(close), "name": name})

    canonical: dict[str, CanonicalValue] = {
        "exchange": exchange,
        "time_zone": time_zone,
        "coverage": {"start": start.isoformat(), "end": end.isoformat()},
        "regular_session": {"open": _hhmm(regular_open), "close": _hhmm(regular_close)},
        "holidays": holidays,
        "early_closes": early,
    }
    definition_hash = sha256_hex(canonical_json_bytes(canonical))
    recorded = document["definition_hash"]
    if recorded != definition_hash:
        raise ContractError(
            f"definition_hash {recorded!r} does not match the definition's canonical hash "
            f"{definition_hash}; a changed date is a new hash"
        )
    return SessionCalendar(
        calendar_version=calendar_version,
        definition_hash=definition_hash,
        exchange=exchange,
        time_zone=time_zone,
        coverage_start=start,
        coverage_end=end,
        regular_open=regular_open,
        regular_close=regular_close,
        holidays=frozenset(holiday_days),
        early_closes=early_closes,
    )


def market_session(calendar: SessionCalendar, day: date) -> MarketSession | None:
    """The session of a local date: `None` on a weekend, a `HOLIDAY` without bounds on a listed
    holiday, else the UTC open and close of the local wall clocks, with both versions."""
    return _session(calendar, day, packaged_zone(calendar.time_zone), tzdata_version())


def session_windows(calendar: SessionCalendar, start: date, end: date) -> tuple[SessionWindow, ...]:
    """The trading sessions from `start` to `end` inclusive, as the engine's session windows;
    a range that ends before it starts is refused, never read as empty."""
    if end < start:
        raise ContractError(f"the range ends on {end}, before its start {start}")
    zone = packaged_zone(calendar.time_zone)
    release = tzdata_version()
    windows: list[SessionWindow] = []
    # counted, not stepped past `end`: a step after date.max would overflow
    for offset in range((end - start).days + 1):
        day = start + timedelta(days=offset)
        session = _session(calendar, day, zone, release)
        if session is not None and session.open_at is not None and session.close_at is not None:
            windows.append(SessionWindow(day, session.open_at, session.close_at))
    return tuple(windows)


def final_session(calendar: SessionCalendar, now: datetime) -> date:
    """`d`: the last session whose daily bar is final at `now` (`FINAL_AFTER` on its date)."""
    zone = packaged_zone(calendar.time_zone)
    day = to_utc_instant(now).astimezone(zone).date()
    while True:
        session = market_session(calendar, day)
        if session is not None and session.open_at is not None:
            if local_instant(day, FINAL_AFTER, zone) <= now:
                return day
        day -= timedelta(days=1)


def closed_not_final(calendar: SessionCalendar, now: datetime) -> datetime | None:
    """The instant the session after `d` becomes final when it has closed by `now`, else `None`:
    from that close to that instant a run scans the closed session, whose bar is not final yet."""
    after = next_session(calendar, final_session(calendar, now))
    (window,) = session_windows(calendar, after, after)
    if window.close_at <= now:
        return local_instant(after, FINAL_AFTER, packaged_zone(calendar.time_zone))
    return None


def next_session(calendar: SessionCalendar, day: date) -> date:
    """The first trading session after `day`; a date past the coverage is a `ContractError`."""
    while True:
        day += timedelta(days=1)
        session = market_session(calendar, day)
        if session is not None and session.open_at is not None:
            return day


def _session(
    calendar: SessionCalendar, day: date, zone: ZoneInfo, release: str
) -> MarketSession | None:
    if not calendar.coverage_start <= day <= calendar.coverage_end:
        raise ContractError(
            f"{day} lies outside the coverage {calendar.coverage_start} to "
            f"{calendar.coverage_end} of calendar {calendar.calendar_version}; it is unknown"
        )
    if day.weekday() >= 5:
        return None
    if day in calendar.holidays:
        kind, open_at, close_at = SessionKind.HOLIDAY, None, None
    else:
        early = calendar.early_closes.get(day)
        kind = SessionKind.REGULAR if early is None else SessionKind.EARLY_CLOSE
        open_at = local_instant(day, calendar.regular_open, zone)
        close_at = local_instant(day, calendar.regular_close if early is None else early, zone)
    return make_market_session(
        exchange=calendar.exchange,
        session_date=day,
        session_kind=kind,
        open_at=open_at,
        close_at=close_at,
        calendar_version=calendar.calendar_version,
        tzdata_version=release,
    )


def _listed_day(value: object, what: str, before: list[date], start: date, end: date) -> date:
    day = _date(value, f"{what}.date")
    if day.weekday() >= 5:
        raise ContractError(f"{what}: {day} is a {day:%A}; a calendar lists weekdays only")
    if not start <= day <= end:
        raise ContractError(f"{what}: {day} lies outside the coverage {start} to {end}")
    if before and day <= before[-1]:
        raise ContractError(f"{what}: dates must be listed in ascending order without repeats")
    return day


def _object(value: object, what: str, keys: frozenset[str]) -> Mapping[str, object]:
    if not isinstance(value, Mapping):
        raise ContractError(f"{what} must be an object")
    present = frozenset(value)
    if present != keys:
        raise ContractError(
            f"{what} has missing keys: {', '.join(sorted(keys - present)) or 'none'}; "
            f"unknown keys: {', '.join(sorted(present - keys)) or 'none'}"
        )
    return value


def _list(value: object, what: str) -> list[object]:
    if not isinstance(value, list):
        raise ContractError(f"{what} must be a list")
    return value


def _text(value: object, what: str) -> str:
    if not isinstance(value, str):
        raise ContractError(f"{what} must be a non-empty string")
    return require_text(what, value)


def _date(value: object, what: str) -> date:
    if not isinstance(value, str) or _DATE_TEXT.fullmatch(value) is None:
        raise ContractError(f"{what} must be YYYY-MM-DD text, not {value!r}")
    try:
        return date.fromisoformat(value)
    except ValueError as error:
        raise ContractError(f"{what} is not a calendar date: {error}") from error


def _time(value: object, what: str) -> time:
    if not isinstance(value, str) or _TIME_TEXT.fullmatch(value) is None:
        raise ContractError(f"{what} must be HH:MM text, not {value!r}")
    hours, minutes = value.split(":")
    return time(int(hours), int(minutes))


def _hhmm(value: time) -> str:
    return f"{value.hour:02d}:{value.minute:02d}"
