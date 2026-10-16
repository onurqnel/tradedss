"""File-only market-data boundary: the `fixture-csv-v1` grammar for bar and instrument files.

No provider is contacted. A file is parsed as a whole and either yields validated #1 contract
values (`make_bar_revision` and the instrument constructors bind decimal-v1 and utc-v1) or is
rejected with the offending row named; a partial load never happens here. Column names are
matched by header, never by position; unknown, missing or duplicate columns reject the file.
The write direction (#46) renders typed `BarRow`s by the same grammar (`bar_file_bytes`) and any
fixture CSV from its column constant (`csv_bytes`).
"""

import csv
import io
import re
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Final, final

from swing.calculation.contracts import (
    ContractError,
    bar_logical_key_text,
    make_bar_key,
    make_bar_revision,
    make_corporate_action_revision,
    make_identifier_history,
    make_index_membership,
    make_instrument,
    make_sector_membership,
)
from swing.calculation.numeric import MarketDecimalText, NumericPolicyError
from swing.calculation.timebase import TimePolicyError, canonical_instant_text, parse_instant_text
from swing.calculation.types import (
    BarKey,
    BarRevision,
    CorporateActionRevision,
    CorporateActionType,
    IdentifierHistory,
    IndexMembership,
    Instrument,
    PriceBasis,
    QualityStatus,
    SectorMembership,
    SessionWindow,
    Timeframe,
)

BAR_FILE_GRAMMAR_VERSION: Final = "fixture-csv-v1"

BAR_COLUMNS: Final = (
    "instrument_id",
    "timeframe",
    "price_basis",
    "interval_start",
    "interval_end",
    "open",
    "high",
    "low",
    "close",
    "volume",
    "is_closed",
    "provider_available_at",
    "received_at",
    "ready_at",
)
INSTRUMENT_COLUMNS: Final = ("instrument_id", "instrument_type", "currency", "issuer_name")
IDENTIFIER_HISTORY_COLUMNS: Final = (
    "instrument_id",
    "symbol",
    "exchange",
    "valid_from",
    "valid_to",
    "known_at",
    "source",
    "mapping_version",
)
SECTOR_MEMBERSHIP_COLUMNS: Final = (
    "instrument_id",
    "sector",
    "valid_from",
    "valid_to",
    "known_at",
    "source",
    "mapping_version",
)
INDEX_MEMBERSHIP_COLUMNS: Final = (
    "instrument_id",
    "index_id",
    "valid_from",
    "valid_to",
    "known_at",
    "source",
)
CORPORATE_ACTION_COLUMNS: Final = (
    "instrument_id",
    "action_type",
    "announced_date",
    "effective_date",
    "ratio",
    "amount",
    "currency",
    "known_at",
    "source",
)
SESSION_COLUMNS: Final = ("session_date", "session_kind", "open_at", "close_at", "utc_offset")

# Prices: plain decimal text, no sign, no exponent, no leading zeros, at most eight decimals
# (the decimal-v1 quantum). Volume: a plain non-negative integer literal. "123.0", "1e3" and
# "012345" are rejected rather than reinterpreted, because the content hash is over the text.
_PRICE_TEXT: Final = re.compile(r"^(0|[1-9][0-9]*)(\.[0-9]{1,8})?$")
_VOLUME_TEXT: Final = re.compile(r"^(0|[1-9][0-9]*)$")
_BOOL_TEXT: Final = {"true": True, "false": False}
# A split ratio is `new:old` in positive integers; a calendar date is extended ISO only
# (`date.fromisoformat` would also read the basic form 20260323).
_RATIO_TEXT: Final = re.compile(r"^([1-9][0-9]*):([1-9][0-9]*)$")
_DATE_TEXT: Final = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")


class BarFileError(ValueError):
    """The file as a whole is rejected; the message names the first offending row."""


def parse_bar_file(
    data: bytes,
    *,
    feed: str,
    raw_object_hash: str,
    received_at: datetime | None = None,
    ready_at: datetime | None = None,
) -> tuple[BarRevision, ...]:
    """Read every row as a `BarRevision`; a duplicate logical key in one file rejects the file.

    `received_at` and `ready_at` are the raw object's when the caller has them (ingestion
    does; the replay re-reads bytes ingestion accepted): a row received or ready after the
    object that carries it contradicts its own receipt and rejects the file (issue #11).
    """
    revisions: list[BarRevision] = []
    seen: set[BarKey] = set()
    for number, row in _rows(data, BAR_COLUMNS):
        revision = _guard(
            number, row, lambda r: _bar_revision(r, feed=feed, raw_object_hash=raw_object_hash)
        )
        if received_at is not None and revision.received_at > received_at:
            raise BarFileError(
                f"row {number}: received_at {canonical_instant_text(revision.received_at)} is "
                f"after the raw object's received_at {canonical_instant_text(received_at)}"
            )
        if ready_at is not None and revision.ready_at > ready_at:
            raise BarFileError(
                f"row {number}: ready_at {canonical_instant_text(revision.ready_at)} is after "
                f"the raw object's ready_at {canonical_instant_text(ready_at)}"
            )
        if revision.key in seen:
            raise BarFileError(
                f"row {number}: duplicate logical key {bar_logical_key_text(revision.key)} "
                "in one file"
            )
        seen.add(revision.key)
        revisions.append(revision)
    return tuple(revisions)


def parse_instrument_file(data: bytes) -> tuple[Instrument, ...]:
    return tuple(
        _guard(number, row, _instrument) for number, row in _rows(data, INSTRUMENT_COLUMNS)
    )


def parse_identifier_history_file(data: bytes) -> tuple[IdentifierHistory, ...]:
    return tuple(
        _guard(number, row, _identifier_history)
        for number, row in _rows(data, IDENTIFIER_HISTORY_COLUMNS)
    )


def parse_sector_membership_file(data: bytes) -> tuple[SectorMembership, ...]:
    return tuple(
        _guard(number, row, _sector_membership)
        for number, row in _rows(data, SECTOR_MEMBERSHIP_COLUMNS)
    )


def parse_index_membership_file(data: bytes) -> tuple[IndexMembership, ...]:
    """Read a dated index-membership file (#40, design 07 "Universe") into its contract."""
    return tuple(
        _guard(number, row, _index_membership)
        for number, row in _rows(data, INDEX_MEMBERSHIP_COLUMNS)
    )


def parse_corporate_actions_file(data: bytes) -> tuple[CorporateActionRevision, ...]:
    """Read `corporate_actions.csv` (data-only in #2) into the #3 corporate-action contract."""
    return tuple(
        _guard(number, row, _corporate_action)
        for number, row in _rows(data, CORPORATE_ACTION_COLUMNS)
    )


def parse_session_file(data: bytes) -> tuple[SessionWindow, ...]:
    """Read a hand-listed session list; a holiday row (no bounds) is not a session window.

    Since #7 a run derives its sessions from the versioned calendar; the fixture's list stays
    the reference that calendar reproduces and an input of the engine tests.
    """
    windows: list[SessionWindow] = []
    for number, row in _rows(data, SESSION_COLUMNS):
        window = _guard(number, row, _session_window)
        if window is not None:
            windows.append(window)
    return tuple(windows)


def _corporate_action(row: Mapping[str, str]) -> CorporateActionRevision:
    ratio = row["ratio"]
    numerator: int | None = None
    denominator: int | None = None
    if ratio != "":
        match = _RATIO_TEXT.fullmatch(ratio)
        if match is None:
            raise BarFileError(f"ratio must be new:old in positive integers, not {ratio!r}")
        numerator, denominator = int(match[1]), int(match[2])
    amount = row["amount"]
    return make_corporate_action_revision(
        instrument_id=row["instrument_id"],
        action_type=CorporateActionType(row["action_type"]),
        announced_date=parse_calendar_date(row["announced_date"], "announced_date"),
        effective_date=parse_calendar_date(row["effective_date"], "effective_date"),
        ratio_numerator=numerator,
        ratio_denominator=denominator,
        amount_text=None if amount == "" else _price(amount, "amount"),
        currency=row["currency"],
        known_at=_instant(row["known_at"]),
        source=row["source"],
    )


def _session_window(row: Mapping[str, str]) -> SessionWindow | None:
    """A trading session window, or None for a holiday row, which must carry no bounds."""
    kind = row["session_kind"]
    session_date = parse_calendar_date(row["session_date"], "session_date")
    if kind == "holiday":
        if row["open_at"] != "" or row["close_at"] != "":
            raise BarFileError(f"a holiday row carries no open_at or close_at ({session_date})")
        return None
    if kind not in ("regular", "early_close"):
        raise BarFileError(f"session_kind must be regular, early_close or holiday, not {kind!r}")
    window = SessionWindow(
        session_date=session_date,
        open_at=_instant(row["open_at"]),
        close_at=_instant(row["close_at"]),
    )
    if window.close_at <= window.open_at:
        raise BarFileError("close_at must be after open_at")
    if window.open_at.date() != session_date:
        raise BarFileError(f"open_at {window.open_at.date()} is not on session_date {session_date}")
    return window


def parse_calendar_date(text: str, name: str) -> date:
    """`YYYY-MM-DD` only; the basic form and single-digit fields are rejected."""
    if _DATE_TEXT.fullmatch(text) is None:
        raise BarFileError(f"{name} must be YYYY-MM-DD, not {text!r}")
    try:
        return date.fromisoformat(text)
    except ValueError as error:
        raise BarFileError(f"{name}: {error}") from error


def _instrument(row: Mapping[str, str]) -> Instrument:
    return make_instrument(
        instrument_id=row["instrument_id"],
        instrument_type=row["instrument_type"],
        currency=row["currency"],
        issuer_name=_optional_text(row["issuer_name"]),
    )


def _identifier_history(row: Mapping[str, str]) -> IdentifierHistory:
    return make_identifier_history(
        instrument_id=row["instrument_id"],
        symbol=row["symbol"],
        exchange=row["exchange"],
        valid_from=_instant(row["valid_from"]),
        valid_to=_optional_instant(row["valid_to"]),
        known_at=_instant(row["known_at"]),
        source=row["source"],
        mapping_version=row["mapping_version"],
    )


def _sector_membership(row: Mapping[str, str]) -> SectorMembership:
    return make_sector_membership(
        instrument_id=row["instrument_id"],
        sector=row["sector"],
        valid_from=_instant(row["valid_from"]),
        valid_to=_optional_instant(row["valid_to"]),
        known_at=_instant(row["known_at"]),
        source=row["source"],
        mapping_version=row["mapping_version"],
    )


def _index_membership(row: Mapping[str, str]) -> IndexMembership:
    return make_index_membership(
        instrument_id=row["instrument_id"],
        index_id=row["index_id"],
        valid_from=_instant(row["valid_from"]),
        valid_to=_optional_instant(row["valid_to"]),
        known_at=_instant(row["known_at"]),
        source=row["source"],
    )


def _bar_revision(row: Mapping[str, str], *, feed: str, raw_object_hash: str) -> BarRevision:
    key = make_bar_key(
        instrument_id=row["instrument_id"],
        feed=feed,
        timeframe=Timeframe(row["timeframe"]),
        interval_start=_instant(row["interval_start"]),
        price_basis=PriceBasis(row["price_basis"]),
    )
    is_closed = _BOOL_TEXT.get(row["is_closed"])
    if is_closed is None:
        raise BarFileError(f"is_closed must be 'true' or 'false', not {row['is_closed']!r}")
    return make_bar_revision(
        key,
        interval_end=_instant(row["interval_end"]),
        open_text=_price(row["open"], "open"),
        high_text=_price(row["high"], "high"),
        low_text=_price(row["low"], "low"),
        close_text=_price(row["close"], "close"),
        volume_text=_volume(row["volume"]),
        is_closed=is_closed,
        quality_status=QualityStatus.OK,
        provider_available_at=_optional_instant(row["provider_available_at"]),
        received_at=_instant(row["received_at"]),
        ready_at=_instant(row["ready_at"]),
        raw_object_hash=raw_object_hash,
    )


def _rows(data: bytes, columns: Sequence[str]) -> list[tuple[int, dict[str, str]]]:
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as error:
        raise BarFileError(f"the file is not UTF-8: {error}") from error
    if "\x00" in text:
        raise BarFileError(f"the file contains a NUL byte at offset {text.index(chr(0))}")
    reader = csv.reader(io.StringIO(text, newline=""))
    try:
        header = next(reader)
    except StopIteration:
        raise BarFileError("the file is empty") from None
    except csv.Error as error:
        raise BarFileError(f"the csv structure is invalid: {error}") from error
    if sorted(header) != sorted(columns):
        raise BarFileError(
            f"the header must name exactly the columns {', '.join(columns)} in any order; "
            f"got {', '.join(header) or '(nothing)'}"
        )
    rows: list[tuple[int, dict[str, str]]] = []
    try:
        for number, values in enumerate(reader, start=2):
            if len(values) != len(header):
                raise BarFileError(
                    f"row {number} has {len(values)} fields, the header has {len(header)}"
                )
            rows.append((number, dict(zip(header, values, strict=True))))
    except csv.Error as error:
        raise BarFileError(
            f"row {reader.line_num}: the csv structure is invalid: {error}"
        ) from error
    if not rows:
        raise BarFileError("the file has a header and no rows")
    return rows


def _guard[R, T](number: int, row: R, build: Callable[[R], T]) -> T:
    try:
        return build(row)
    except (BarFileError, ContractError, NumericPolicyError, TimePolicyError, ValueError) as error:
        raise BarFileError(f"row {number}: {error}") from error


def _price(text: str, name: str) -> MarketDecimalText:
    if _PRICE_TEXT.fullmatch(text) is None:
        raise BarFileError(
            f"{name} must be plain decimal text with at most eight decimals, not {text!r}"
        )
    return MarketDecimalText(text)


def _volume(text: str) -> MarketDecimalText:
    if _VOLUME_TEXT.fullmatch(text) is None:
        raise BarFileError(f"volume must be a plain non-negative integer literal, not {text!r}")
    return MarketDecimalText(text)


def _instant(text: str) -> datetime:
    if text == "":
        raise BarFileError("an instant is required and is empty")
    return parse_instant_text(text)


def _optional_instant(text: str) -> datetime | None:
    return None if text == "" else parse_instant_text(text)


def _optional_text(text: str) -> str | None:
    return None if text == "" else text


# --- Writing: the same grammar in the other direction (#46) ---------------------------------------


@final
@dataclass(frozen=True, slots=True)
class BarRow:
    """One bar row as a producer hands it to `bar_file_bytes`: the fields in `BAR_COLUMNS` order,
    every one required. Its receipt times are the producer's; none is derived from the interval."""

    instrument_id: str
    timeframe: Timeframe
    price_basis: PriceBasis
    interval_start: datetime
    interval_end: datetime
    open: Decimal | int
    high: Decimal | int
    low: Decimal | int
    close: Decimal | int
    volume: int
    is_closed: bool
    provider_available_at: datetime | None
    received_at: datetime
    ready_at: datetime


def bar_file_bytes(rows: Iterable[BarRow]) -> bytes:
    """A `fixture-csv-v1` bar file: the header, then each row's text in `BAR_COLUMNS` order. A row
    outside the grammar is refused as a `BarFileError` naming its row as the parser counts it."""
    return csv_bytes(
        BAR_COLUMNS, [_guard(number, row, _bar_cells) for number, row in enumerate(rows, start=2)]
    )


def csv_bytes(columns: Sequence[str], rows: Iterable[Sequence[str]]) -> bytes:
    """UTF-8 CSV with `\\n` line ends, the header first: the form of every fixture CSV file."""
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(columns)
    writer.writerows(rows)
    return buffer.getvalue().encode("utf-8")


def instant_text(value: datetime) -> str:
    """An instant as a fixture CSV file writes it: UTC, whole seconds as `YYYY-MM-DDTHH:MM:SSZ`,
    otherwise the canonical `…SS.ffffffZ`; a naive instant is refused (utc-v1)."""
    return canonical_instant_text(value).replace(".000000Z", "Z")


def _bar_cells(row: BarRow) -> list[str]:
    cells = {
        "instrument_id": row.instrument_id,
        "timeframe": Timeframe(row.timeframe).value,
        "price_basis": PriceBasis(row.price_basis).value,
        "interval_start": _instant_cell(row.interval_start, "interval_start"),
        "interval_end": _instant_cell(row.interval_end, "interval_end"),
        "open": _price_text(row.open, "open"),
        "high": _price_text(row.high, "high"),
        "low": _price_text(row.low, "low"),
        "close": _price_text(row.close, "close"),
        "volume": _volume_text(row.volume),
        "is_closed": _bool_text(row.is_closed),
        "provider_available_at": (
            ""
            if row.provider_available_at is None
            else _instant_cell(row.provider_available_at, "provider_available_at")
        ),
        "received_at": _instant_cell(row.received_at, "received_at"),
        "ready_at": _instant_cell(row.ready_at, "ready_at"),
    }
    return [cells[column] for column in BAR_COLUMNS]


def _instant_cell(value: datetime, name: str) -> str:
    """`instant_text` of one named cell: a value that is not a datetime, or one utc-v1 refuses,
    is refused naming the column."""
    if not isinstance(value, datetime):
        raise BarFileError(f"{name} must be a datetime, not {type(value).__name__}")
    try:
        return instant_text(value)
    except TimePolicyError as error:
        raise BarFileError(f"{name}: {error}") from error


def _bool_text(value: bool) -> str:
    """`is_closed` as the parser's literals; a truthy or falsy non-bool is refused, never read."""
    if not isinstance(value, bool):
        raise BarFileError(f"is_closed must be a bool, not {type(value).__name__}")
    return "true" if value else "false"


def _price_text(value: Decimal | int, name: str) -> str:
    """The digits as given (`format(value, "f")`), then the parser's own price check."""
    if isinstance(value, bool) or not isinstance(value, Decimal | int):
        raise BarFileError(f"{name} must be a Decimal or an int, not {type(value).__name__}")
    # an int goes through Decimal: format(int, "f") is float formatting (187 -> 187.000000)
    return _price(format(Decimal(value), "f"), name)


def _volume_text(value: int) -> str:
    if isinstance(value, bool) or not isinstance(value, int):
        raise BarFileError(f"volume must be an int, not {type(value).__name__}")
    return _volume(str(value))
