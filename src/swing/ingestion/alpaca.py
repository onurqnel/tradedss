"""The owner-run evening fetch: Alpaca's historical data API and Cboe's VIX file.

The only module of `swing.ingestion` that imports a network module. Requests go through a
standard-library opener with no redirect handler and no proxy handler, so any 3xx is an error; the
host is checked against `DATA_HOSTS` before a request is built, and the key headers are added
unredirected. The owner runs it through `scripts/fetch_alpaca.py`, never an agent; the agent tests
it offline against hand-written responses served by a fake transport.
"""

import csv
import http.client
import io
import json
import re
import urllib.request
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime, time
from decimal import Decimal
from fractions import Fraction
from typing import Final, final
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from zoneinfo import ZoneInfo

from swing.calculation.numeric import (
    MarketDecimalText,
    quantize_contract_value,
    to_policy_decimal,
)
from swing.calculation.timebase import TimePolicyError, parse_instant_text, to_utc_instant
from swing.calculation.types import CorporateActionType, PriceBasis, SessionWindow, Timeframe
from swing.ingestion.market_data import BarFileError, BarRow, instant_text, parse_calendar_date

DATA_HOSTS: Final = frozenset({"data.alpaca.markets", "cdn-api.cboe.com"})
FEED: Final = "owner-evening-v1"
BARS_URL: Final = "https://data.alpaca.markets/v2/stocks/bars"
ACTIONS_URL: Final = "https://data.alpaca.markets/v1/corporate-actions"
ACTION_TYPES: Final = "forward_split,reverse_split,cash_dividend"
VIX_URL: Final = "https://cdn-api.cboe.com/api/global/us_indices/daily_prices/VIX_History.csv"
VIX_HEADER: Final = ("DATE", "OPEN", "HIGH", "LOW", "CLOSE")
ACTION_SOURCE: Final = "alpaca"
# Alpaca's corporate actions give no announcement date and an optional currency: the announced
# date is the earlier of the ex-date and the fetch date, an upper bound on the announcement, and a
# missing currency is USD, the `region=us` request's; no engine rule reads either field
DEFAULT_CURRENCY: Final = "USD"
_ACTION_KINDS: Final = (
    ("forward_splits", CorporateActionType.SPLIT),
    ("reverse_splits", CorporateActionType.SPLIT),
    ("cash_dividends", CorporateActionType.CASH_DIVIDEND),
)
_CBOE_DATE: Final = re.compile(r"([0-9]{2})/([0-9]{2})/([0-9]{4})")
_CBOE_PRICE: Final = re.compile(r"(0|[1-9][0-9]*)(\.[0-9]+)?")
# a daily bar holds the trades to the 20:00 ET extended close and is final at
# `session_calendar.FINAL_AFTER`: a request ends at the close
EXTENDED_CLOSE: Final = time(20, 0)
TIMEOUT_SECONDS: Final = 60
_ERROR_TEXT_LIMIT: Final = 300


class FetchError(Exception):
    """A key value was refused, or a request, a response or a conversion failed; the fetch stops
    and writes nothing."""


@final
@dataclass(frozen=True, slots=True)
class Response:
    """One response body as received, with its URL, request id and receipt instant."""

    url: str
    body: bytes
    request_id: str | None
    received_at: datetime


def data_opener(
    transport: urllib.request.BaseHandler | None = None,
) -> urllib.request.OpenerDirector:
    """An opener of exactly three handlers: HTTPS (or the tests' `transport`), the default error
    handler and the error processor. Without a redirect handler a 3xx raises `HTTPError`."""
    opener = urllib.request.OpenerDirector()
    for handler in (
        urllib.request.HTTPSHandler() if transport is None else transport,
        urllib.request.HTTPDefaultErrorHandler(),
        urllib.request.HTTPErrorProcessor(),
    ):
        opener.add_handler(handler)
    return opener


def get(
    opener: urllib.request.OpenerDirector,
    url: str,
    *,
    headers: Mapping[str, str],
    clock: Callable[[], datetime],
) -> Response:
    """One GET of a data host; the receipt is read after the whole body arrived."""
    parts = urlsplit(url)
    if (
        parts.scheme != "https"
        or parts.hostname not in DATA_HOSTS
        or parts.username is not None
        or parts.port is not None
    ):
        raise FetchError(f"{parts.scheme}://{parts.netloc}: not a data host; nothing was requested")
    request = urllib.request.Request(url)
    for name, value in headers.items():
        request.add_unredirected_header(name, value)
    try:
        with opener.open(request, timeout=TIMEOUT_SECONDS) as reply:
            body = reply.read()
            request_id = reply.headers.get("X-Request-ID")
    except HTTPError as error:
        # a body may echo a key value: each is cut whole before the text is shortened, so a value
        # across the limit leaves no prefix; the longest first, since a value inside another,
        # cut first, would leave the rest of the longer
        values = sorted(headers.values(), key=len, reverse=True)
        read_size = _ERROR_TEXT_LIMIT + sum(map(len, values))
        detail = error.read(read_size)
        text = detail.decode("utf-8", "replace")
        for value in values:
            text = text.replace(value, "[redacted]")
            # the read may stop inside the body, a copy it cut short ending the text: a prefix no
            # whole cut matches, cut here before a shorter value inside it is cut
            if len(detail) == read_size:
                for size in range(len(value) - 1, 0, -1):
                    if text.endswith(value[:size]):
                        text = text[:-size] + "[redacted]"
                        break
        raise FetchError(
            f"{url}: HTTP {error.code} {error.reason}: {text[:_ERROR_TEXT_LIMIT]}"
        ) from error
    except (URLError, OSError, http.client.HTTPException) as error:
        raise FetchError(f"{url}: {error}") from error
    return Response(url, body, request_id, to_utc_instant(clock()))


def daily_bars(
    opener: urllib.request.OpenerDirector,
    symbols: list[str],
    adjustment: str,
    *,
    start: datetime,
    end: datetime,
    headers: Mapping[str, str],
    clock: Callable[[], datetime],
) -> list[Response]:
    """Every page of the SIP daily bars of `symbols` from `start` to `end`, both inclusive."""
    query = {
        "symbols": ",".join(symbols),
        "timeframe": "1Day",
        "start": instant_text(start),
        "end": instant_text(end),
        "adjustment": adjustment,
        "feed": "sip",
        "limit": "10000",
    }
    return _pages(opener, BARS_URL, query, headers=headers, clock=clock)


def corporate_actions(
    opener: urllib.request.OpenerDirector,
    symbols: list[str],
    *,
    start: date,
    end: date,
    headers: Mapping[str, str],
    clock: Callable[[], datetime],
) -> list[Response]:
    """Every page of the splits and cash dividends of `symbols` from `start` to `end`."""
    query = {
        "symbols": ",".join(symbols),
        "types": ACTION_TYPES,
        "start": start.isoformat(),
        "end": end.isoformat(),
        "limit": "1000",
    }
    return _pages(opener, ACTIONS_URL, query, headers=headers, clock=clock)


def _pages(
    opener: urllib.request.OpenerDirector,
    url: str,
    query: Mapping[str, str],
    *,
    headers: Mapping[str, str],
    clock: Callable[[], datetime],
) -> list[Response]:
    responses: list[Response] = []
    tokens: set[str] = set()
    token: object = None
    while True:
        page = dict(query) if token is None else {**query, "page_token": str(token)}
        response = get(opener, f"{url}?{urlencode(page)}", headers=headers, clock=clock)
        responses.append(response)
        token = document(response).get("next_page_token")
        if token is None:
            return responses
        if not isinstance(token, str) or token == "" or token in tokens:
            raise FetchError(f"{response.url}: next_page_token {token!r} ends no page series")
        tokens.add(token)


def document(response: Response) -> Mapping[str, object]:
    """A JSON object read with every number exact: a fraction as `Decimal`, an integer as `int`;
    NaN and infinity, which `json` would return as floats, are refused."""

    def refuse(name: str) -> object:
        raise FetchError(f"{response.url}: {name} is not a number")

    try:
        value = json.loads(
            response.body,
            parse_float=lambda text: to_policy_decimal(MarketDecimalText(text)),
            parse_constant=refuse,
        )
    except (ValueError, RecursionError) as error:
        raise FetchError(f"{response.url}: the body is not JSON: {error}") from error
    if not isinstance(value, dict):
        raise FetchError(f"{response.url}: the body is not a JSON object")
    return value


# --- conversions: provider records to the bar grammar's typed rows --------------------------


def bar_rows(
    responses: Sequence[Response],
    *,
    basis: PriceBasis,
    instrument_ids: Mapping[str, str],
    sessions: Mapping[date, SessionWindow],
    zone: ZoneInfo,
) -> tuple[list[BarRow], int]:
    """Every daily bar of the pages as a row on its session's UTC bounds, received and ready when
    its page was; a bar on no listed session (after `d`, say) is left out and counted."""
    rows: list[BarRow] = []
    outside = 0
    for response in responses:
        bars = document(response).get("bars")
        if not isinstance(bars, dict):
            raise FetchError(f"{response.url}: no bars object")
        for symbol, items in bars.items():
            instrument_id = instrument_ids.get(symbol)
            if instrument_id is None:
                raise FetchError(f"{response.url}: bars of {symbol!r}, which was not requested")
            if not isinstance(items, list):
                raise FetchError(f"{response.url}: the bars of {symbol!r} are not a list")
            for item in items:
                what = f"{response.url}: {symbol}"
                window = sessions.get(_new_york_date(_field(item, "t", what), zone, what))
                if window is None:
                    outside += 1
                    continue
                prices = [_number(_field(item, name, what), what) for name in "ohlc"]
                volume = _count(_field(item, "v", what), what)
                rows.append(_daily_row(instrument_id, basis, window, prices, volume, response))
    return rows, outside


def corporate_action_rows(
    responses: Sequence[Response], *, instrument_ids: Mapping[str, str], zone: ZoneInfo
) -> list[tuple[str, ...]]:
    """The splits and cash dividends as `corporate_actions.csv` rows, known when their page was
    received; none at all is refused, since a header-only file is."""
    rows: list[tuple[str, ...]] = []
    for response in responses:
        actions = document(response).get("corporate_actions")
        if not isinstance(actions, dict):
            raise FetchError(f"{response.url}: no corporate_actions object")
        fetch_date = response.received_at.astimezone(zone).date()
        for key, action_type in _ACTION_KINDS:
            items = actions.get(key)
            if items is None:
                continue
            if not isinstance(items, list):
                raise FetchError(f"{response.url}: {key} is not a list")
            for item in items:
                what = f"{response.url}: {key}"
                symbol = _field(item, "symbol", what)
                instrument_id = instrument_ids.get(symbol) if isinstance(symbol, str) else None
                if instrument_id is None:
                    raise FetchError(f"{what}: {symbol!r} was not requested")
                what = f"{what} of {symbol}"
                try:
                    effective = parse_calendar_date(str(_field(item, "ex_date", what)), "ex_date")
                except BarFileError as error:
                    raise FetchError(f"{what}: {error}") from error
                if action_type is CorporateActionType.SPLIT:
                    ratio = _ratio(item, f"{what} ex {effective}")
                    amount = ""
                else:
                    ratio, amount = "", format(_number(_field(item, "rate", what), what), "f")
                currency = item.get("currency")
                if currency is None:
                    currency = DEFAULT_CURRENCY
                elif not isinstance(currency, str) or not currency.strip():
                    raise FetchError(f"{what}: the currency {currency!r} is not a currency code")
                rows.append(
                    (
                        instrument_id,
                        action_type.value,
                        min(effective, fetch_date).isoformat(),
                        effective.isoformat(),
                        ratio,
                        amount,
                        currency,
                        instant_text(response.received_at),
                        ACTION_SOURCE,
                    )
                )
    if not rows:
        raise FetchError(
            "no split or cash dividend in the window; a corporate-actions file needs one row"
        )
    return sorted(rows, key=lambda row: (row[3], row[0], row[1]))


def vix_rows(
    response: Response, *, instrument_id: str, sessions: Mapping[date, SessionWindow]
) -> list[BarRow]:
    """Cboe's `VIX_History.csv` rows of the listed sessions, on the three price bases alike with
    volume 0, as the synthetic volatility rows (the volatility leg reads only the close). A
    byte-order mark and blank lines are skipped, and a row dated outside the sessions is not read
    past its date: one irregular row of the file's decades would otherwise stop every fetch."""
    try:
        lines = list(csv.reader(io.StringIO(response.body.decode("utf-8-sig"), newline="")))
    except (UnicodeDecodeError, csv.Error) as error:
        raise FetchError(f"{response.url}: not a CSV file: {error}") from error
    if not lines or tuple(lines[0]) != VIX_HEADER:
        raise FetchError(f"{response.url}: the header is not {','.join(VIX_HEADER)}")
    rows: list[BarRow] = []
    for number, line in enumerate(lines[1:], start=2):
        if not line:
            continue
        what = f"{response.url}: row {number}"
        match = _CBOE_DATE.fullmatch(line[0])
        if match is None:
            raise FetchError(f"{what}: not MM/DD/YYYY and four prices: {line!r}")
        try:
            day = date(int(match[3]), int(match[1]), int(match[2]))
        except ValueError as error:
            raise FetchError(f"{what}: {error}") from error
        window = sessions.get(day)
        if window is None:
            continue
        if len(line) != len(VIX_HEADER) or any(
            _CBOE_PRICE.fullmatch(cell) is None for cell in line[1:]
        ):
            raise FetchError(f"{what}: not MM/DD/YYYY and four prices: {line!r}")
        prices = [_number(to_policy_decimal(MarketDecimalText(cell)), what) for cell in line[1:]]
        rows.extend(
            _daily_row(instrument_id, basis, window, prices, 0, response) for basis in PriceBasis
        )
    return rows


def _daily_row(
    instrument_id: str,
    basis: PriceBasis,
    window: SessionWindow,
    prices: Sequence[Decimal],
    volume: int,
    response: Response,
) -> BarRow:
    """A closed daily bar on its session's bounds, received and ready when its response was."""
    open_, high, low, close = prices
    return BarRow(
        instrument_id=instrument_id,
        timeframe=Timeframe.DAY,
        price_basis=basis,
        interval_start=window.open_at,
        interval_end=window.close_at,
        open=open_,
        high=high,
        low=low,
        close=close,
        volume=volume,
        is_closed=True,
        provider_available_at=None,
        received_at=response.received_at,
        ready_at=response.received_at,
    )


def _field(item: object, name: str, what: str) -> object:
    if not isinstance(item, dict) or name not in item:
        raise FetchError(f"{what}: a record without {name!r}")
    return item[name]


def _new_york_date(value: object, zone: ZoneInfo, what: str) -> date:
    """A daily bar's `t` is New York midnight in UTC (Alpaca's FAQ); anything else is refused."""
    try:
        local = parse_instant_text(str(value)).astimezone(zone)
    except TimePolicyError as error:
        raise FetchError(f"{what}: {error}") from error
    if local.time() != time(0):
        raise FetchError(f"{what}: the bar time {value!r} is not New York midnight")
    return local.date()


def _number(value: object, what: str) -> Decimal:
    """A JSON number as read (`Decimal` or `int`) as a decimal-v1 `Decimal`; more than eight
    decimals are quantized to eight, half-even."""
    if isinstance(value, bool) or not isinstance(value, Decimal | int):
        raise FetchError(f"{what}: {value!r} is not a JSON number")
    number = to_policy_decimal(value)
    return quantize_contract_value(number) if int(number.as_tuple().exponent) < -8 else number


def _count(value: object, what: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise FetchError(f"{what}: the volume {value!r} is not a whole number")
    return value


def _ratio(item: object, what: str) -> str:
    """A split's `new_rate` and `old_rate`, doubles in Alpaca's schema, as their exact ratio in
    lowest terms: 3.0 and 1.0 are `3:1`, 1.96875 and 2 are `63:64`. A rate beyond eight decimals
    is refused: the eight-decimal rounding of every number would make its ratio inexact."""
    rates: list[Fraction] = []
    for name in ("new_rate", "old_rate"):
        sent = _field(item, name, what)
        value = _number(sent, what)
        if value != sent:
            raise FetchError(f"{what}: the {name} {sent} has more than eight decimals")
        if value <= 0:
            raise FetchError(f"{what}: the {name} {value} is not a positive number")
        rates.append(Fraction(value))
    ratio = rates[0] / rates[1]
    return f"{ratio.numerator}:{ratio.denominator}"
