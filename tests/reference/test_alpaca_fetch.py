"""Independent references for the owner-run Alpaca fetch.

Every response is hand-written in the shape Alpaca's and Cboe's documentation gives (the bars and
corporate-actions references), for synthetic symbols. A fake urllib transport serves them under
the production opener, so the redirect-free handler chain itself is under test and no socket
opens. Every expected CSV text, instant and count below was computed by hand from these responses
and the nyse-v1 calendar (New York midnight to the session's UTC bounds), never by running the
fetch.
"""

import decimal
import hashlib
import importlib.util
import io
import json
import socket
import urllib.request
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from http import HTTPStatus
from http.client import HTTPResponse
from pathlib import Path
from types import ModuleType
from urllib.parse import parse_qs, urlsplit

import pytest
from conftest import MIGRATIONS_DIR, fixed_run_context
from test_cli_demo import _configure

import swing.cli
from swing.infrastructure.database import connect
from swing.infrastructure.settings import DatabaseSettings
from swing.ingestion import alpaca
from swing.ingestion.dataset import load_manifest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "fetch_alpaca.py"
SCHEMA_DIR = ROOT / "schemas"
LEADER_RECLAIM_SETUP = ROOT / "setups" / "leader_reclaim_v1.json"
CALENDAR = ROOT / "calendars" / "nyse-v1.json"
# distinctive values in no real key's shape
KEY_ID = "fake-key-id-0001"
SECRET = "fake-secret-0002"
KEYS = {"APCA-API-KEY-ID": KEY_ID, "APCA-API-SECRET-KEY": SECRET}
# 21:00 ET on Tuesday 2025-12-16, an EST date: after that session's final instant, 20:15 ET
FETCH_START = datetime(2025, 12, 17, 2, 0, tzinfo=UTC)


def _fixed(instant: datetime) -> Callable[[], datetime]:
    return lambda: instant


def _script() -> ModuleType:
    spec = importlib.util.spec_from_file_location("fetch_alpaca", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@dataclass(frozen=True)
class _Reply:
    status: int
    body: bytes
    served_at: datetime
    headers: tuple[tuple[str, str], ...] = ()


class _Sock:
    def __init__(self, raw: bytes) -> None:
        self._raw = raw

    def makefile(self, mode: str) -> io.BytesIO:
        return io.BytesIO(self._raw)


def _route(url: str) -> str:
    """The reply a request gets: the endpoint, then the adjustment and the page token."""
    parts = urlsplit(url)
    query = {name: values[0] for name, values in parse_qs(parts.query).items()}
    if parts.path == "/v2/stocks/bars":
        return f"bars:{query['adjustment']}:{query.get('page_token', '')}"
    if parts.path == "/v1/corporate-actions":
        return f"actions:{query.get('page_token', '')}"
    return "vix" if parts.path.endswith("/VIX_History.csv") else parts.path


class _Transport(urllib.request.BaseHandler):
    """Serves hand-written responses by route, as `http.client` parses real ones, and records
    every request. Its `clock` reads the instant the last reply was served, `start` before any:
    a response's receipt is the instant it was served."""

    def __init__(
        self,
        replies: Mapping[str, _Reply] | None = None,
        *,
        start: datetime = FETCH_START,
        default: _Reply | None = None,
    ) -> None:
        self.replies = dict(replies or {})
        self.default = default
        self.now = start
        self.requests: list[tuple[str, dict[str, str]]] = []

    def clock(self) -> datetime:
        return self.now

    def https_open(self, request: urllib.request.Request) -> HTTPResponse:
        self.requests.append((request.full_url, dict(request.header_items())))
        reply = self.replies.get(_route(request.full_url), self.default)
        if reply is None:
            raise AssertionError(f"no response was written for {request.full_url}")
        self.now = reply.served_at
        head = [f"HTTP/1.1 {reply.status} {HTTPStatus(reply.status).phrase}"]
        head += [f"{name}: {value}" for name, value in reply.headers]
        head.append(f"Content-Length: {len(reply.body)}")
        response = HTTPResponse(_Sock(("\r\n".join(head) + "\r\n\r\n").encode() + reply.body))  # type: ignore[arg-type]
        response.begin()
        response.url = request.full_url  # what `AbstractHTTPHandler.do_open` sets
        response.msg = response.reason  # type: ignore[assignment]
        return response


# --- the owner's input directory ------------------------------------------------------------

REFERENCE_FILES = {
    "instruments.csv": (
        "instrument_id,instrument_type,currency,issuer_name\n"
        "AF-1,common_stock,USD,Synthetic Fetch One Inc.\n"
        "AF-2,common_stock,USD,Synthetic Fetch Two Inc.\n"
        "AF-M,etf,USD,Synthetic Benchmark Trust\n"
        "AF-P,etf,USD,Synthetic Sector Proxy Trust\n"
        "AF-Q,etf,USD,Synthetic Index Trust\n"
        "AF-V,index,USD,Synthetic Volatility Index\n"
    ),
    "identifier_history.csv": (
        "instrument_id,symbol,exchange,valid_from,valid_to,known_at,source,mapping_version\n"
        "AF-1,AFA,XNAS,2025-01-01T00:00:00Z,,2025-01-01T00:00:00Z,owner,owner-v1\n"
        "AF-2,AFB,XNAS,2025-01-01T00:00:00Z,,2025-01-01T00:00:00Z,owner,owner-v1\n"
        "AF-M,AFM,ARCX,2025-01-01T00:00:00Z,,2025-01-01T00:00:00Z,owner,owner-v1\n"
        "AF-P,AFP,ARCX,2025-01-01T00:00:00Z,,2025-01-01T00:00:00Z,owner,owner-v1\n"
        "AF-Q,AFQ,XNAS,2025-01-01T00:00:00Z,,2025-01-01T00:00:00Z,owner,owner-v1\n"
        "AF-V,AFV,XCBO,2025-01-01T00:00:00Z,,2025-01-01T00:00:00Z,owner,owner-v1\n"
    ),
    "sector_membership.csv": (
        "instrument_id,sector,valid_from,valid_to,known_at,source,mapping_version\n"
        "AF-1,T,2025-01-01T00:00:00Z,,2025-01-01T00:00:00Z,owner,owner-v1\n"
        "AF-2,T,2025-01-01T00:00:00Z,,2025-01-01T00:00:00Z,owner,owner-v1\n"
    ),
    "index_membership.csv": (
        "instrument_id,index_id,valid_from,valid_to,known_at,source\n"
        "AF-1,nasdaq-100,2025-01-01T00:00:00Z,,2025-01-01T00:00:00Z,owner\n"
        "AF-2,nasdaq-100,2025-01-01T00:00:00Z,,2025-01-01T00:00:00Z,owner\n"
    ),
}
NOTE = "# AF-1 after the 2025-12-16 close\n\nAF-1 held its base on about twice its volume.\n"
EVIDENCE = "about twice"
CLAIM = {
    "source_revision_id": "af-note-r1",
    "extraction_run_id": "xr-af-1",
    "raw_value_text": EVIDENCE,
    "evidence_start": NOTE.index(EVIDENCE),
    "evidence_end": NOTE.index(EVIDENCE) + len(EVIDENCE),
    "published_at": "2025-12-16T18:30:00-05:00",
    "received_at": "2025-12-16T18:31:00-05:00",
}
CONFIG = {
    "benchmark": "AF-M",
    "sectors": {"T": "AF-P"},
    "index": "AF-Q",
    "volatility": "AF-V",
    "language": "en",
}


def _input(tmp_path: Path) -> Path:
    directory = tmp_path / "input"
    directory.mkdir(exist_ok=True)
    for name, text in REFERENCE_FILES.items():
        (directory / name).write_text(text, encoding="utf-8")
    (directory / "note.md").write_text(NOTE, encoding="utf-8")
    (directory / "claim.json").write_text(json.dumps(CLAIM, indent=2) + "\n", encoding="utf-8")
    (directory / "config.json").write_text(json.dumps(CONFIG, indent=2) + "\n", encoding="utf-8")
    return directory


def _run(tmp_path: Path, transport: _Transport) -> int:
    """One fetch over the input directory, written first unless a test wrote it already."""
    directory = tmp_path / "input"
    return int(
        _script().main(
            [str(directory if directory.exists() else _input(tmp_path))],
            environ={
                "APCA_API_KEY_ID": KEY_ID,
                "APCA_API_SECRET_KEY": SECRET,
                "SWING_RAW_DIR": str(tmp_path / "raw"),
            },
            transport=transport,
            clock=transport.clock,
            output_root=tmp_path / "out",
        )
    )


def _written(*roots: Path) -> list[Path]:
    return sorted(path for root in roots if root.exists() for path in root.rglob("*"))


def test_a_host_outside_the_data_hosts_is_refused_before_a_socket_opens(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Only the data hosts are called: the trading hosts, a plain-http URL, a user-info prefix
    that hides another host and an explicit port are refused by the allowlist, with the
    production opener and every socket patched to raise."""

    def refuse(*args: object, **kwargs: object) -> None:
        raise AssertionError("a socket was opened")

    monkeypatch.setattr(socket, "socket", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)
    for url in (
        "https://paper-api.alpaca.markets/v2/orders",
        "https://api.alpaca.markets/v2/account",
        "http://data.alpaca.markets/v2/stocks/bars",
        "https://data.alpaca.markets@paper-api.alpaca.markets/v2/orders",
        "https://data.alpaca.markets:8443/v2/stocks/bars",
    ):
        with pytest.raises(alpaca.FetchError, match="not a data host"):
            alpaca.get(
                alpaca.data_opener(),
                url,
                headers=KEYS,
                clock=_fixed(datetime(2025, 12, 17, 2, 0, tzinfo=UTC)),
            )


@pytest.mark.parametrize(
    ("environ", "missing", "present"),
    [
        ({"APCA_API_KEY_ID": KEY_ID}, "APCA_API_SECRET_KEY", KEY_ID),
        ({"APCA_API_SECRET_KEY": SECRET, "APCA_API_KEY_ID": ""}, "APCA_API_KEY_ID", SECRET),
    ],
)
def test_a_missing_key_variable_exits_non_zero_naming_it_before_anything_else(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    environ: dict[str, str],
    missing: str,
    present: str,
) -> None:
    """A missing (or empty) variable exits 2 and names it; the other key's value is never
    printed, no request is made and nothing is written."""
    transport = _Transport()
    raw = tmp_path / "raw"
    code = _script().main(
        [str(tmp_path / "input")],
        environ={**environ, "SWING_RAW_DIR": str(raw)},
        transport=transport,
        clock=_fixed(FETCH_START),
        output_root=tmp_path / "out",
    )
    captured = capsys.readouterr()
    assert code == 2
    assert missing in captured.err
    assert present not in captured.out + captured.err
    assert transport.requests == []
    assert _written(tmp_path) == []


@pytest.mark.parametrize(
    ("environ", "named"),
    [
        ({"APCA_API_KEY_ID": KEY_ID, "APCA_API_SECRET_KEY": f"{SECRET}\n"}, "APCA_API_SECRET_KEY"),
        ({"APCA_API_KEY_ID": f" {KEY_ID}", "APCA_API_SECRET_KEY": SECRET}, "APCA_API_KEY_ID"),
        (
            {"APCA_API_KEY_ID": KEY_ID, "APCA_API_SECRET_KEY": f"{SECRET[:8]}\t{SECRET[8:]}"},
            "APCA_API_SECRET_KEY",
        ),
        # DEL is a control character and no whitespace
        ({"APCA_API_KEY_ID": f"{KEY_ID}\x7f", "APCA_API_SECRET_KEY": SECRET}, "APCA_API_KEY_ID"),
    ],
    ids=["a-trailing-newline", "a-leading-space", "a-tab-inside", "a-delete-character"],
)
def test_a_key_value_holding_whitespace_or_a_control_character_exits_2_naming_its_variable(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], environ: dict[str, str], named: str
) -> None:
    """A key value with whitespace or a control character, such as the newline a value stored
    from `echo` keeps, is refused before anything else: exit 2, the variable named, no part of
    either value printed, no request and nothing written."""
    transport = _Transport()
    code = _script().main(
        [str(tmp_path / "input")],
        environ={**environ, "SWING_RAW_DIR": str(tmp_path / "raw")},
        transport=transport,
        clock=_fixed(FETCH_START),
        output_root=tmp_path / "out",
    )
    captured = capsys.readouterr()
    assert code == 2
    assert captured.err == (
        f"fetch_alpaca: {named} holds whitespace or a control character; set it again for this "
        "command\n"
    )
    assert captured.out == ""
    assert transport.requests == []
    assert _written(tmp_path) == []


def test_a_redirect_to_another_host_sends_no_key_there_and_writes_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The first request is answered with a 302 to another host. The opener has no redirect
    handler, so the fetch stops on it: one request, to the data host that holds the keys, exit 1
    naming the status, and no dataset or archive object written."""
    transport = _Transport(
        default=_Reply(
            302,
            b"",
            FETCH_START + timedelta(seconds=1),
            (("Location", "https://collector.example/bars"),),
        )
    )
    code = _run(tmp_path, transport)
    assert code == 1
    assert [urlsplit(url).hostname for url, _ in transport.requests] == ["data.alpaca.markets"]
    assert "302" in capsys.readouterr().err
    assert _written(tmp_path / "out", tmp_path / "raw") == []


# --- the hand-written responses ---------------------------------------------------------------
#
# Alpaca: AFA (AF-1) split 3:1 on 2025-11-03, so its 2025-10-15 bar is a third of the raw bar on
# the split basis (100.5 / 3 = 33.5, 101 / 3 = 33.666..., 99.25 / 3 = 33.0833...,
# 100.75 / 3 = 33.58333..., volume 1,200 x 3 = 3,600), sent as doubles with up to 15 decimals;
# a 0.3425 dividend ex 2025-12-15 on the prior close 34.25 is the factor 1 - 0.3425 / 34.25 = 0.99
# on the `split,dividend` basis before the ex-date (33.5 x 0.99 = 33.165, 33.666... x 0.99 =
# 33.33, sent as the double 33.329999999999998, 33.0833... x 0.99 = 32.7525, 33.58333... x 0.99 =
# 33.2475; 34 x 0.99 = 33.66, 34.5 x 0.99 = 34.155, 33.75 x 0.99 = 33.4125, 34.25 x 0.99 =
# 33.9075). AFB (AF-2) is in no response. AFQ (AF-Q) has a bar on 2025-12-16 (`d`).

AFA_RAW_1 = (
    '{"t": "2025-10-15T04:00:00Z", "o": 100.5, "h": 101, "l": 99.25, "c": 100.75, '
    '"v": 1200, "n": 40, "vw": 100.6}, '
    '{"t": "2025-11-28T05:00:00Z", "o": 34, "h": 34.5, "l": 33.75, "c": 34.25, '
    '"v": 3600, "n": 90, "vw": 34.2}'
)
AFA_LAST = (
    '{"t": "2025-12-15T05:00:00Z", "o": 34.5, "h": 35, "l": 34, "c": 34.5, '
    '"v": 3000, "n": 80, "vw": 34.6}'
)
FLAT = (
    '[{"t": "2025-12-15T05:00:00Z", "o": 50, "h": 51, "l": 49.5, "c": 50.5, '
    '"v": 10000, "n": 300, "vw": 50.2}]'
)
AFQ = (
    '[{"t": "2025-12-15T05:00:00Z", "o": 600, "h": 605, "l": 598, "c": 604, '
    '"v": 50000, "n": 900, "vw": 602}, '
    '{"t": "2025-12-16T05:00:00Z", "o": 604, "h": 610, "l": 603, "c": 609.5, '
    '"v": 52000, "n": 950, "vw": 607}]'
)
AFA_SPLIT = (
    '{"t": "2025-10-15T04:00:00Z", "o": 33.5, "h": 33.666666666666664, '
    '"l": 33.083333333333336, "c": 33.583333333333336, "v": 3600, "n": 40, '
    '"vw": 33.53333333333333}, '
    '{"t": "2025-11-28T05:00:00Z", "o": 34, "h": 34.5, "l": 33.75, "c": 34.25, '
    '"v": 3600, "n": 90, "vw": 34.2}'
)
AFA_TOTAL = (
    '{"t": "2025-10-15T04:00:00Z", "o": 33.165, "h": 33.329999999999998, "l": 32.7525, '
    '"c": 33.2475, "v": 3600, "n": 40, "vw": 33.198}, '
    '{"t": "2025-11-28T05:00:00Z", "o": 33.66, "h": 34.155, "l": 33.4125, "c": 33.9075, '
    '"v": 3600, "n": 90, "vw": 33.858}'
)


def _bars(afa: str, *, token: str | None = None, others: bool = True, proxy: str = FLAT) -> bytes:
    rest = f', "AFM": {FLAT}, "AFP": {proxy}, "AFQ": {AFQ}' if others else ""
    next_token = "null" if token is None else f'"{token}"'
    return (
        f'{{"bars": {{"AFA": [{afa}]{rest}}}, "next_page_token": {next_token}, "currency": "USD"}}'
    ).encode()


ACTIONS = b"""{"corporate_actions": {
  "forward_splits": [
    {"id": "0b0e3c4e-0000-4000-8000-000000000001", "symbol": "AFA", "cusip": "000000001",
     "new_rate": 3.0, "old_rate": 1.0, "process_date": "2025-11-03", "ex_date": "2025-11-03",
     "record_date": "2025-10-31", "payable_date": "2025-10-31", "currency": "USD"},
    {"id": "0b0e3c4e-0000-4000-8000-000000000002", "symbol": "AFQ", "cusip": "000000005",
     "new_rate": 2, "old_rate": 1, "process_date": "2025-12-17", "ex_date": "2025-12-17"}
  ],
  "reverse_splits": [],
  "cash_dividends": [
    {"id": "0b0e3c4e-0000-4000-8000-000000000003", "symbol": "AFA", "cusip": "000000001",
     "rate": 0.3425, "special": false, "foreign": false, "process_date": "2025-12-19",
     "ex_date": "2025-12-15", "record_date": "2025-12-15", "payable_date": "2025-12-19",
     "currency": "USD"}
  ]
}, "next_page_token": null}
"""
VIX_CSV = (
    b"DATE,OPEN,HIGH,LOW,CLOSE\n"
    b"08/14/2025,15.010000,15.500000,14.800000,15.090000\n"
    b"10/15/2025,20.640000,21.450000,19.810000,20.640000\n"
    b"11/28/2025,16.900000,17.200000,16.300000,16.350000\n"
    b"12/15/2025,15.800000,16.100000,15.200000,15.880000\n"
    b"12/16/2025,16.100000,16.400000,15.700000,16.230000\n"
)


def _replies(base: datetime = FETCH_START) -> dict[str, _Reply]:
    """Each response served a hand-chosen offset after `base`; Alpaca's carry an X-Request-ID."""

    def at(seconds: str) -> datetime:
        return base + timedelta(seconds=float(seconds))

    def alpaca_reply(body: bytes, seconds: str, request_id: str) -> _Reply:
        return _Reply(200, body, at(seconds), (("X-Request-ID", request_id),))

    return {
        "bars:raw:": alpaca_reply(_bars(AFA_RAW_1, token="page-2", others=False), "1.25", "req-1"),
        "bars:raw:page-2": alpaca_reply(_bars(AFA_LAST), "2", "req-2"),
        "bars:split:": alpaca_reply(
            _bars(f"{AFA_SPLIT}, {AFA_LAST}", proxy=FLAT.replace('"c": 50.5', '"c": 5.05E1')),
            "3",
            "req-3",
        ),
        "bars:split,dividend:": alpaca_reply(_bars(f"{AFA_TOTAL}, {AFA_LAST}"), "4", "req-4"),
        "actions:": alpaca_reply(ACTIONS, "5", "req-5"),
        "vix": _Reply(200, VIX_CSV, at("6")),
    }


def test_a_refused_subscription_exits_non_zero_and_leaves_no_dataset_directory(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The bars arrive, then the corporate-actions request is refused with Alpaca's 403. The
    fetch exits 1 printing the provider's message, and nothing is written: no dataset directory
    and no archived response."""
    replies = _replies()
    replies["actions:"] = _Reply(
        403,
        b'{"message":"subscription does not permit querying recent SIP data"}',
        FETCH_START + timedelta(seconds=5),
    )
    code = _run(tmp_path, _Transport(replies))
    err = capsys.readouterr().err
    assert code == 1
    assert "HTTP 403" in err
    assert "subscription does not permit querying recent SIP data" in err
    assert _written(tmp_path / "out", tmp_path / "raw") == []


BAR_HEADER = (
    "instrument_id,timeframe,price_basis,interval_start,interval_end,open,high,low,close,volume,"
    "is_closed,provider_available_at,received_at,ready_at\n"
)
VERSION = "20251217T020000.000000Z"  # the fetch's start instant, FETCH_START
# 2025-10-15 (EDT) 13:30-20:00Z, 2025-11-28 (EST, early close) 14:30-18:00Z, 2025-12-15 (EST)
# 14:30-21:00Z (calendars/nyse-v1.json); each row received and ready when its page was served
AF_1_RAW = BAR_HEADER + (
    "AF-1,1d,raw,2025-10-15T13:30:00Z,2025-10-15T20:00:00Z,100.5,101,99.25,100.75,1200,true,,"
    "2025-12-17T02:00:01.250000Z,2025-12-17T02:00:01.250000Z\n"
    "AF-1,1d,raw,2025-11-28T14:30:00Z,2025-11-28T18:00:00Z,34,34.5,33.75,34.25,3600,true,,"
    "2025-12-17T02:00:01.250000Z,2025-12-17T02:00:01.250000Z\n"
    "AF-1,1d,raw,2025-12-15T14:30:00Z,2025-12-15T21:00:00Z,34.5,35,34,34.5,3000,true,,"
    "2025-12-17T02:00:02Z,2025-12-17T02:00:02Z\n"
)


def _query(url: str) -> dict[str, str]:
    return {name: values[0] for name, values in parse_qs(urlsplit(url).query).items()}


def test_a_fetch_writes_a_dataset_the_run_loads_with_one_symbol_joined_across_two_pages(
    tmp_path: Path,
) -> None:
    """AFA's raw bars come on two pages; the second request carries the first page's token, and
    AF-1's raw file holds all three bars on their nyse-v1 sessions (EDT, early close, EST), each
    with the receipt of its own page. Alpaca's requests name the five symbols, SIP, 1Day, the
    calendar's first New York midnight and `d`'s extended close, 20:00 ET (01:00Z): on the free
    plan `end` must be at least 15 minutes old, which it is from 20:15 ET on. Only Alpaca's
    requests carry the keys."""
    transport = _Transport(_replies())
    assert _run(tmp_path, transport) == 0
    dataset = tmp_path / "out" / VERSION
    assert sorted(path.name for path in (tmp_path / "out").iterdir()) == [VERSION]
    loaded = load_manifest(dataset / "manifest.json", schema_dir=SCHEMA_DIR)
    assert (loaded.manifest.dataset_version, loaded.manifest.feed) == (VERSION, "owner-evening-v1")
    assert (dataset / "bars/daily/AF-1.raw.csv").read_text(encoding="utf-8") == AF_1_RAW
    raw = [_query(url) for url, _ in transport.requests if _route(url).startswith("bars:raw:")]
    assert [query.get("page_token") for query in raw] == [None, "page-2"]
    assert {key: value for key, value in raw[0].items()} == {
        "symbols": "AFA,AFB,AFM,AFP,AFQ",
        "timeframe": "1Day",
        "start": "2025-08-15T04:00:00Z",
        "end": "2025-12-17T01:00:00Z",
        "adjustment": "raw",
        "feed": "sip",
        "limit": "10000",
    }
    for url, headers in transport.requests:
        sent = {name.lower(): value for name, value in headers.items()}
        keyed = urlsplit(url).hostname == "data.alpaca.markets"
        assert (sent.get("apca-api-key-id"), sent.get("apca-api-secret-key")) == (
            (KEY_ID, SECRET) if keyed else (None, None)
        )


def test_the_fetch_names_every_response_it_archived(tmp_path: Path) -> None:
    """Beside its summary lines the fetch returns the hashes it archived: the six hand-written
    responses (two raw pages, the split and the split-and-dividend pages, the corporate actions
    and the VIX file), which are exactly the objects of its archive."""
    transport = _Transport(_replies())
    fetched = _script().fetch(
        _input(tmp_path),
        headers=KEYS,
        opener=alpaca.data_opener(transport),
        clock=transport.clock,
        output_root=tmp_path / "out",
        raw_dir=tmp_path / "raw",
    )
    expected = {hashlib.sha256(reply.body).hexdigest() for reply in _replies().values()}
    archived = {path.name for path in (tmp_path / "raw").rglob("*") if path.is_file()}
    assert len(expected) == 6
    assert (fetched.stored, archived) == (expected, expected)


def test_the_fetch_returns_its_dataset_d_the_next_session_and_its_counts(tmp_path: Path) -> None:
    """21:00 ET on Tuesday 2025-12-16 is past that session's final instant, so `d` is that day
    and the next session Wednesday 2025-12-17. The calendar's coverage starts 2025-08-15, which
    gives 86 sessions up to `d` (counted by hand: 11 in August, 21 in September without Labor Day,
    23 in October, 19 in November without Thanksgiving, 12 in December); six responses."""
    transport = _Transport(_replies())
    fetched = _script().fetch(
        _input(tmp_path),
        headers=KEYS,
        opener=alpaca.data_opener(transport),
        clock=transport.clock,
        output_root=tmp_path / "out",
        raw_dir=tmp_path / "raw",
    )
    assert (fetched.dataset, fetched.d, fetched.next_session) == (
        tmp_path / "out" / VERSION,
        date(2025, 12, 16),
        date(2025, 12, 17),
    )
    assert (fetched.sessions, fetched.responses) == (86, 6)


def _dataset(tmp_path: Path, version: str = VERSION) -> Path:
    return tmp_path / "out" / version


def _text(tmp_path: Path, ref: str, version: str = VERSION) -> str:
    return (_dataset(tmp_path, version) / ref).read_text(encoding="utf-8")


def test_a_fetch_at_15_00_et_on_d_writes_no_bar_for_d(tmp_path: Path) -> None:
    """At 15:00 ET on 2025-12-16, before its 16:00 close, that session's bar is not final (20:15
    ET), so the fetch ends at 2025-12-15: its requests end at that session's extended close,
    2025-12-16T01:00Z, and AFQ's 2025-12-16 bar, sent anyway, is left out on every basis (three
    bars), as is Cboe's 2025-12-16 row. The cutoff names 2025-12-15 and the next session
    2025-12-16."""
    start = datetime(2025, 12, 16, 20, 0, tzinfo=UTC)  # 15:00 ET on 2025-12-16 (EST)
    # the owner's claim received before this fetch, as a fetch requires of its text
    claim = {
        **CLAIM,
        "published_at": "2025-12-16T14:30:00-05:00",
        "received_at": "2025-12-16T14:31:00-05:00",
    }
    (_input(tmp_path) / "claim.json").write_text(json.dumps(claim), encoding="utf-8")
    transport = _Transport(_replies(start), start=start)
    version = "20251216T200000.000000Z"
    assert _run(tmp_path, transport) == 0
    assert {_query(url).get("end") for url, _ in transport.requests if "/v2/" in url} == {
        "2025-12-16T01:00:00Z"
    }
    assert _text(tmp_path, "bars/daily/AF-Q.raw.csv", version) == BAR_HEADER + (
        "AF-Q,1d,raw,2025-12-15T14:30:00Z,2025-12-15T21:00:00Z,600,605,598,604,50000,true,,"
        "2025-12-16T20:00:02Z,2025-12-16T20:00:02Z\n"
    )
    assert "2025-12-16T14:30:00Z" not in _text(tmp_path, "bars/daily/AF-V.raw.csv", version)
    cutoff = json.loads(_text(tmp_path, "manifest.json", version))["fixture"]["cutoff"]
    assert (cutoff["session_date"], cutoff["next_session_date"]) == ("2025-12-15", "2025-12-16")


REFUSED_TUESDAY = (
    "fetch_alpaca: FetchError: 2026-10-20 closed, but its bar is final only at "
    "2026-10-21T00:15:00Z; fetched now, the dataset would end at 2026-10-19, the session before "
    "the one a run scans; no dataset was written\n"
)
REFUSED_FRIDAY = (
    "fetch_alpaca: FetchError: 2026-11-27 closed, but its bar is final only at "
    "2026-11-28T01:15:00Z; fetched now, the dataset would end at 2026-11-25, the session before "
    "the one a run scans; no dataset was written\n"
)


@pytest.mark.parametrize(
    ("start", "err"),
    [
        # 19:17 EDT on Tuesday 2026-10-20: Tuesday closed at 16:00 EDT, its bar is final at 20:15
        # EDT, 00:15Z; until then `d` is Monday while a run scans Tuesday
        (datetime(2026, 10, 20, 23, 17, 3, tzinfo=UTC), REFUSED_TUESDAY),
        # 14:00 EST on Friday 2026-11-27, the early close: closed at 13:00 EST, final at 20:15
        # EST, 01:15Z; until then `d` is Wednesday, before Thanksgiving
        (datetime(2026, 11, 27, 19, 0, tzinfo=UTC), REFUSED_FRIDAY),
        # 16:00 EDT, Tuesday's close itself: closed, so refused
        (datetime(2026, 10, 20, 20, 0, tzinfo=UTC), REFUSED_TUESDAY),
        # 13:00 EST, the early close itself
        (datetime(2026, 11, 27, 18, 0, tzinfo=UTC), REFUSED_FRIDAY),
    ],
    ids=["after-the-close", "after-an-early-close", "at-the-close", "at-an-early-close"],
)
def test_a_fetch_from_a_sessions_close_to_its_final_instant_is_refused_before_any_request(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], start: datetime, err: str
) -> None:
    """Between a session's close and the instant its bar is final, the fetch makes no request,
    writes and archives nothing, exits 1 and names that session, that instant and `d`."""
    transport = _Transport(_replies(start), start=start)
    assert _run(tmp_path, transport) == 1
    assert capsys.readouterr().err == err
    assert transport.requests == []
    assert _written(tmp_path / "out", tmp_path / "raw") == []


@pytest.mark.parametrize(
    ("start", "d", "next_day"),
    [
        # 20:15 EDT on Tuesday 2026-10-20, the instant its bar is final: Tuesday is `d`
        (datetime(2026, 10, 21, 0, 15, tzinfo=UTC), date(2026, 10, 20), date(2026, 10, 21)),
        # 15:59:53 EDT, its last reply at 15:59:59, a second before Tuesday's close: Monday's bar
        # is the last final one
        (datetime(2026, 10, 20, 19, 59, 53, tzinfo=UTC), date(2026, 10, 19), date(2026, 10, 20)),
    ],
    ids=["at-the-final-instant", "before-the-close"],
)
def test_a_fetch_before_a_sessions_close_or_from_its_final_instant_fetches_d(
    tmp_path: Path, start: datetime, d: date, next_day: date
) -> None:
    """Outside that window the fetch runs: from a bar's final instant on, and when its last reply
    arrives before the next session's close."""
    transport = _Transport(_replies(start), start=start)
    fetched = _script().fetch(
        _input(tmp_path),
        headers=KEYS,
        opener=alpaca.data_opener(transport),
        clock=transport.clock,
        output_root=tmp_path / "out",
        raw_dir=tmp_path / "raw",
    )
    assert (fetched.d, fetched.next_session) == (d, next_day)


@pytest.mark.parametrize(
    ("start", "as_of"),
    [
        # 15:59:57 EDT: the six replies arrive from 15:59:58.25 to 16:00:03, across Tuesday's close
        (datetime(2026, 10, 20, 19, 59, 57, tzinfo=UTC), "2026-10-20T20:00:03Z"),
        # 15:59:54 EDT: the last reply arrives at the close itself
        (datetime(2026, 10, 20, 19, 59, 54, tzinfo=UTC), "2026-10-20T20:00:00Z"),
    ],
    ids=["across-the-close", "last-reply-at-the-close"],
)
def test_a_fetch_during_which_a_session_closes_is_refused_before_anything_is_written(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], start: datetime, as_of: str
) -> None:
    """A close passed while the fetch ran: `d` is still Monday, but a run at the dataset's
    suggested_as_of, its last reply's receipt, scans Tuesday. The fetch writes and archives
    nothing, exits 1 and names Tuesday, its final instant, `d` and that as_of."""
    transport = _Transport(_replies(start), start=start)
    assert _run(tmp_path, transport) == 1
    assert capsys.readouterr().err == (
        "fetch_alpaca: FetchError: 2026-10-20 closed while the fetch ran, and its bar is final "
        "only at 2026-10-21T00:15:00Z; written now, the dataset would end at 2026-10-19, the "
        f"session before the one a run at its suggested_as_of {as_of} scans; no dataset was "
        "written\n"
    )
    assert len(transport.requests) == 6
    assert _written(tmp_path / "out", tmp_path / "raw") == []


AF_1_SPLIT = BAR_HEADER + (
    # 33.666666666666664 -> 33.66666667 and 33.083333333333336 -> 33.08333333, half-even at the
    # eighth decimal; 33.583333333333336 -> 33.58333333
    "AF-1,1d,split_adjusted,2025-10-15T13:30:00Z,2025-10-15T20:00:00Z,33.5,33.66666667,"
    "33.08333333,33.58333333,3600,true,,2025-12-17T02:00:03Z,2025-12-17T02:00:03Z\n"
    "AF-1,1d,split_adjusted,2025-11-28T14:30:00Z,2025-11-28T18:00:00Z,34,34.5,33.75,34.25,3600,"
    "true,,2025-12-17T02:00:03Z,2025-12-17T02:00:03Z\n"
    "AF-1,1d,split_adjusted,2025-12-15T14:30:00Z,2025-12-15T21:00:00Z,34.5,35,34,34.5,3000,"
    "true,,2025-12-17T02:00:03Z,2025-12-17T02:00:03Z\n"
)
AF_1_TOTAL = BAR_HEADER + (
    # 33.329999999999998 -> 33.33000000: its ninth and later decimals round the eighth up
    "AF-1,1d,total_return,2025-10-15T13:30:00Z,2025-10-15T20:00:00Z,33.165,33.33000000,32.7525,"
    "33.2475,3600,true,,2025-12-17T02:00:04Z,2025-12-17T02:00:04Z\n"
    "AF-1,1d,total_return,2025-11-28T14:30:00Z,2025-11-28T18:00:00Z,33.66,34.155,33.4125,"
    "33.9075,3600,true,,2025-12-17T02:00:04Z,2025-12-17T02:00:04Z\n"
    "AF-1,1d,total_return,2025-12-15T14:30:00Z,2025-12-15T21:00:00Z,34.5,35,34,34.5,3000,true,,"
    "2025-12-17T02:00:04Z,2025-12-17T02:00:04Z\n"
)


def test_more_than_eight_decimals_are_quantized_half_even_and_no_float_takes_part(
    tmp_path: Path,
) -> None:
    """Alpaca's doubles with up to 15 decimals are written at eight, half-even; the `split` basis
    goes to `split_adjusted` and `split,dividend` to `total_return`. AFP's close sent as `5.05E1`
    is written `50.5`: no exponent text appears. The whole fetch runs under a context that traps
    FloatOperation and leaves its flag clear."""
    with decimal.localcontext(decimal.Context(traps=[decimal.FloatOperation])) as context:
        assert _run(tmp_path, _Transport(_replies())) == 0
    assert not context.flags[decimal.FloatOperation]
    assert _text(tmp_path, "bars/daily/AF-1.split_adjusted.csv") == AF_1_SPLIT
    assert _text(tmp_path, "bars/daily/AF-1.total_return.csv") == AF_1_TOTAL
    assert _text(tmp_path, "bars/daily/AF-P.split_adjusted.csv") == BAR_HEADER + (
        "AF-P,1d,split_adjusted,2025-12-15T14:30:00Z,2025-12-15T21:00:00Z,50,51,49.5,50.5,10000,"
        "true,,2025-12-17T02:00:03Z,2025-12-17T02:00:03Z\n"
    )
    for path in (_dataset(tmp_path) / "bars").rglob("*.csv"):
        for line in path.read_text(encoding="utf-8").splitlines()[1:]:
            assert not any("e" in cell.lower() for cell in line.split(",")[5:10]), line


def test_a_bar_not_stamped_at_new_york_midnight_is_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A daily bar's `t` is New York midnight (Alpaca's FAQ). One stamped at UTC midnight,
    19:00 ET the evening before, names no session date and would land on the wrong session; the
    fetch refuses it and writes nothing."""
    replies = _replies()
    replies["bars:raw:page-2"] = _Reply(
        200,
        _bars(AFA_LAST.replace("2025-12-15T05:00:00Z", "2025-12-15T00:00:00Z")),
        replies["bars:raw:page-2"].served_at,
    )
    assert _run(tmp_path, _Transport(replies)) == 1
    assert "'2025-12-15T00:00:00Z' is not New York midnight" in capsys.readouterr().err
    assert _written(tmp_path / "out", tmp_path / "raw") == []


@pytest.mark.parametrize(
    ("bars", "message"),
    [
        (f'{{"AFZ": [{AFA_LAST}]}}', "bars of 'AFZ', which was not requested"),
        ('{"AFA": null}', "the bars of 'AFA' are not a list"),
    ],
    ids=["unrequested-symbol", "null-list"],
)
def test_bars_of_an_unrequested_symbol_or_a_null_list_stop_the_fetch(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], bars: str, message: str
) -> None:
    """A page may carry only the requested symbols, each with a list of bars; each failure is
    named as what it is, and nothing is written."""
    replies = _replies()
    replies["bars:raw:page-2"] = _Reply(
        200,
        f'{{"bars": {bars}, "next_page_token": null}}'.encode(),
        replies["bars:raw:page-2"].served_at,
    )
    assert _run(tmp_path, _Transport(replies)) == 1
    assert message in capsys.readouterr().err
    assert _written(tmp_path / "out", tmp_path / "raw") == []


def test_a_nan_in_a_response_is_refused_and_nothing_is_written(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`json` reads NaN as a float even with `parse_float=Decimal`; the fetch refuses it as no
    number and writes nothing."""
    replies = _replies()
    replies["bars:split:"] = _Reply(
        200,
        _bars(AFA_SPLIT.replace('"c": 33.583333333333336', '"c": NaN')),
        replies["bars:split:"].served_at,
    )
    assert _run(tmp_path, _Transport(replies)) == 1
    assert "NaN is not a number" in capsys.readouterr().err
    assert _written(tmp_path / "out", tmp_path / "raw") == []


def test_an_absent_symbol_stays_absent_and_is_named(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """AFB is in no response. AF-2 keeps its place among the instruments, has no bar file and no
    bar, and the output names it; nothing is filled in for it. The last line names the evening's
    command on the written manifest."""
    assert _run(tmp_path, _Transport(_replies())) == 0
    out = capsys.readouterr().out
    assert "absent: AF-2 (AFB) has no bar on any basis" in out.splitlines()
    manifest = _dataset(tmp_path) / "manifest.json"
    assert out.splitlines()[-1] == f"next: make evening EVENING={manifest}"
    loaded = load_manifest(manifest, schema_dir=SCHEMA_DIR)
    assert "AF-2" in loaded.manifest.instrument_ids
    bars = sorted((_dataset(tmp_path) / "bars").rglob("*.csv"))
    assert bars and not [path for path in bars if path.name.startswith("AF-2.")]
    assert not [path for path in bars if "\nAF-2," in path.read_text(encoding="utf-8")]


def test_cboes_vix_file_becomes_session_bars_on_three_equal_bases_with_volume_0(
    tmp_path: Path,
) -> None:
    """The rows of the listed sessions (2025-08-14 lies before the calendar's coverage) are
    stamped with their nyse-v1 bounds, the early close 2025-11-28 included, on the three bases
    alike with volume 0, received when the file was; the request carries no key."""
    transport = _Transport(_replies())
    assert _run(tmp_path, transport) == 0
    rows = (
        "2025-10-15T13:30:00Z,2025-10-15T20:00:00Z,20.640000,21.450000,19.810000,20.640000",
        "2025-11-28T14:30:00Z,2025-11-28T18:00:00Z,16.900000,17.200000,16.300000,16.350000",
        "2025-12-15T14:30:00Z,2025-12-15T21:00:00Z,15.800000,16.100000,15.200000,15.880000",
        "2025-12-16T14:30:00Z,2025-12-16T21:00:00Z,16.100000,16.400000,15.700000,16.230000",
    )
    for basis in ("raw", "split_adjusted", "total_return"):
        assert _text(tmp_path, f"bars/daily/AF-V.{basis}.csv") == BAR_HEADER + "".join(
            f"AF-V,1d,{basis},{row},0,true,,2025-12-17T02:00:06Z,2025-12-17T02:00:06Z\n"
            for row in rows
        )
    [(url, headers)] = [
        r for r in transport.requests if urlsplit(r[0]).hostname == "cdn-api.cboe.com"
    ]
    assert url == "https://cdn-api.cboe.com/api/global/us_indices/daily_prices/VIX_History.csv"
    assert not any(name.lower().startswith("apca") for name in headers)


AF_V_RAW = BAR_HEADER + "".join(
    f"AF-V,1d,raw,{row},0,true,,2025-12-17T02:00:06Z,2025-12-17T02:00:06Z\n"
    for row in (
        "2025-10-15T13:30:00Z,2025-10-15T20:00:00Z,20.640000,21.450000,19.810000,20.640000",
        "2025-11-28T14:30:00Z,2025-11-28T18:00:00Z,16.900000,17.200000,16.300000,16.350000",
        "2025-12-15T14:30:00Z,2025-12-15T21:00:00Z,15.800000,16.100000,15.200000,15.880000",
        "2025-12-16T14:30:00Z,2025-12-16T21:00:00Z,16.100000,16.400000,15.700000,16.230000",
    )
)
VIX_BEFORE_COVERAGE = b"08/14/2025,15.010000,15.500000,14.800000,15.090000"  # before the coverage


@pytest.mark.parametrize(
    "body",
    [
        b"\xef\xbb\xbf" + VIX_CSV,
        VIX_CSV.replace(b"\n10/15", b"\n\n10/15") + b"\n",
        VIX_CSV.replace(VIX_BEFORE_COVERAGE, b"08/14/2025,n/a,n/a,n/a,n/a"),
        VIX_CSV.replace(VIX_BEFORE_COVERAGE, b"08/14/2025,15.01"),
    ],
    ids=["bom", "blank-lines", "n/a-before-the-coverage", "short-row-before-the-coverage"],
)
def test_a_cboe_bom_blank_lines_and_rows_outside_the_sessions_are_not_checked(
    tmp_path: Path, body: bytes
) -> None:
    """Cboe's file holds decades of rows the fetch never writes: a byte-order mark, a blank line
    or an irregular row dated before the coverage stops nothing, and the four session rows are
    written as from the plain file."""
    replies = _replies()
    replies["vix"] = _Reply(200, body, replies["vix"].served_at)
    assert _run(tmp_path, _Transport(replies)) == 0
    assert _text(tmp_path, "bars/daily/AF-V.raw.csv") == AF_V_RAW


@pytest.mark.parametrize(
    ("body", "message"),
    [
        (
            VIX_CSV.replace(b"12/15/2025,15.800000", b"12/15/2025,n/a"),
            "row 5: not MM/DD/YYYY and four prices",
        ),
        (
            VIX_CSV.replace(b"12/15/2025,", b"2025-12-15,"),
            "row 5: not MM/DD/YYYY and four prices",
        ),
        (
            VIX_CSV.replace(b"DATE,OPEN,", b"DATE,OPENING,"),
            "the header is not DATE,OPEN,HIGH,LOW,CLOSE",
        ),
    ],
    ids=["n/a-on-a-listed-session", "unreadable-date", "header"],
)
def test_a_cboe_row_of_a_listed_session_an_unreadable_date_or_a_wrong_header_stops_the_fetch(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], body: bytes, message: str
) -> None:
    """A row on a listed session must hold four plain prices, every row a date that places it, and
    the header must be Cboe's; each failure stops the fetch with nothing written."""
    replies = _replies()
    replies["vix"] = _Reply(200, body, replies["vix"].served_at)
    assert _run(tmp_path, _Transport(replies)) == 1
    assert message in capsys.readouterr().err
    assert _written(tmp_path / "out", tmp_path / "raw") == []


CORPORATE_ACTIONS = (
    "instrument_id,action_type,announced_date,effective_date,ratio,amount,currency,known_at,"
    "source\n"
    # AFA's 3:1 from the doubles 3.0 and 1.0; announced = the ex-date, which precedes the fetch
    "AF-1,split,2025-11-03,2025-11-03,3:1,,USD,2025-12-17T02:00:05Z,alpaca\n"
    "AF-1,cash_dividend,2025-12-15,2025-12-15,,0.3425,USD,2025-12-17T02:00:05Z,alpaca\n"
    # AFQ's split is due on 2025-12-17, after the fetch date 2025-12-16 (21:00:05 ET): announced
    # by the fetch date; no currency in the record, so USD
    "AF-Q,split,2025-12-16,2025-12-17,2:1,,USD,2025-12-17T02:00:05Z,alpaca\n"
)


def test_splits_and_dividends_become_the_corporate_actions_file(tmp_path: Path) -> None:
    """The announced date is the earlier of the ex-date and the fetch's New York date, a missing
    currency is USD, and every row is known when the page was received."""
    assert _run(tmp_path, _Transport(_replies())) == 0
    assert _text(tmp_path, "corporate_actions.csv") == CORPORATE_ACTIONS


@pytest.mark.parametrize(
    ("actions", "message"),
    [
        (
            b'{"corporate_actions": {"forward_splits": [], "cash_dividends": []}, '
            b'"next_page_token": null}',
            "no split or cash dividend in the window",
        ),
        (
            ACTIONS.replace(b'"new_rate": 3.0', b'"new_rate": 0'),
            "the new_rate 0 is not a positive number",
        ),
        (
            ACTIONS.replace(
                b'"payable_date": "2025-12-19",\n     "currency": "USD"',
                b'"payable_date": "2025-12-19",\n     "currency": ""',
            ),
            "the currency '' is not a currency code",
        ),
    ],
    ids=["empty-window", "zero-rate", "empty-currency"],
)
def test_an_empty_window_a_zero_split_rate_or_an_empty_currency_stops_the_fetch(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], actions: bytes, message: str
) -> None:
    """A header-only corporate-actions file is refused, a split rate must be positive, and only a
    missing currency is USD; each stops the fetch with nothing written."""
    replies = _replies()
    replies["actions:"] = _Reply(200, actions, replies["actions:"].served_at)
    assert _run(tmp_path, _Transport(replies)) == 1
    assert message in capsys.readouterr().err
    assert _written(tmp_path / "out", tmp_path / "raw") == []


@pytest.mark.parametrize(
    "value", [b"{}", b"false", b"0", b'""'], ids=["object", "false", "zero", "empty-text"]
)
def test_an_action_kind_neither_a_list_nor_null_stops_the_fetch(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], value: bytes
) -> None:
    """Only a missing or null kind means none of that kind; an empty object, false, 0 or empty
    text in its place is no list of actions, and the fetch stops with nothing written."""
    replies = _replies()
    replies["actions:"] = _Reply(
        200,
        ACTIONS.replace(b'"reverse_splits": []', b'"reverse_splits": ' + value),
        replies["actions:"].served_at,
    )
    assert _run(tmp_path, _Transport(replies)) == 1
    assert "reverse_splits is not a list" in capsys.readouterr().err
    assert _written(tmp_path / "out", tmp_path / "raw") == []


def test_a_null_action_kind_is_none_of_that_kind(tmp_path: Path) -> None:
    """`"reverse_splits": null` adds no row: the file is the one of the empty list."""
    replies = _replies()
    replies["actions:"] = _Reply(
        200,
        ACTIONS.replace(b'"reverse_splits": []', b'"reverse_splits": null'),
        replies["actions:"].served_at,
    )
    assert _run(tmp_path, _Transport(replies)) == 0
    assert _text(tmp_path, "corporate_actions.csv") == CORPORATE_ACTIONS


# AFP's consolidation on 2025-12-01, before the fetch date, so announced on its ex-date
AFP_CONSOLIDATION = b""""reverse_splits": [
    {"id": "0b0e3c4e-0000-4000-8000-000000000004", "symbol": "AFP", "cusip": "000000004",
     "new_rate": 1.96875, "old_rate": 2, "process_date": "2025-12-01", "ex_date": "2025-12-01",
     "currency": "USD"}
  ]"""


@pytest.mark.parametrize(
    ("actions", "expected"),
    [
        (
            ACTIONS.replace(b'"reverse_splits": []', AFP_CONSOLIDATION),
            CORPORATE_ACTIONS.replace(
                "AF-1,cash_dividend",
                "AF-P,split,2025-12-01,2025-12-01,63:64,,USD,2025-12-17T02:00:05Z,alpaca\n"
                "AF-1,cash_dividend",
            ),
        ),
        (
            ACTIONS.replace(
                b'"new_rate": 3.0, "old_rate": 1.0', b'"new_rate": 2.5, "old_rate": 1.5'
            ),
            CORPORATE_ACTIONS.replace(",3:1,", ",5:3,"),
        ),
        (
            ACTIONS.replace(
                b'"new_rate": 3.0, "old_rate": 1.0', b'"new_rate": 1.33333333, "old_rate": 1'
            ),
            CORPORATE_ACTIONS.replace(",3:1,", ",133333333:100000000,"),
        ),
    ],
    ids=["reverse-1.96875-for-2", "forward-2.5-for-1.5", "eight-decimals-1.33333333-for-1"],
)
def test_a_fractional_split_rate_becomes_its_exact_ratio(
    tmp_path: Path, actions: bytes, expected: str
) -> None:
    """A split's two rates, doubles in Alpaca's schema, become their exact ratio in lowest terms.
    By hand: 1.96875 / 2 = 196,875 / 200,000 = 63 / 64 (both divided by 3,125; 63 = 3² × 7 and
    64 = 2⁶ share no factor), 2.5 / 1.5 = 25 / 15 = 5 / 3, and 1.33333333 / 1 =
    133,333,333 / 100,000,000, already lowest (odd, and not a multiple of 5), never 4:3. The rows
    keep their order: effective date, then instrument."""
    replies = _replies()
    replies["actions:"] = _Reply(200, actions, replies["actions:"].served_at)
    assert _run(tmp_path, _Transport(replies)) == 0
    assert _text(tmp_path, "corporate_actions.csv") == expected


@pytest.mark.parametrize(
    ("rates", "message"),
    [
        (
            b'"new_rate": 0.333333333, "old_rate": 1.0',
            "forward_splits of AFA ex 2025-11-03: the new_rate 0.333333333 has more than eight "
            "decimals",
        ),
        (
            b'"new_rate": 1.0, "old_rate": 0.333333333333',
            "forward_splits of AFA ex 2025-11-03: the old_rate 0.333333333333 has more than eight "
            "decimals",
        ),
    ],
    ids=["new-rate", "old-rate"],
)
def test_a_split_rate_beyond_eight_decimals_stops_the_fetch_naming_the_split(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], rates: bytes, message: str
) -> None:
    """Rounded to eight decimals, 0.333333333 would store the inexact 33333333:100000000 for a
    1-for-3; such a rate is refused, naming the split, and nothing is written."""
    replies = _replies()
    replies["actions:"] = _Reply(
        200,
        ACTIONS.replace(b'"new_rate": 3.0, "old_rate": 1.0', rates),
        replies["actions:"].served_at,
    )
    assert _run(tmp_path, _Transport(replies)) == 1
    assert message in capsys.readouterr().err
    assert _written(tmp_path / "out", tmp_path / "raw") == []


def test_a_repeated_page_token_stops_the_fetch(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A page whose token names a page already read would never end; the fetch stops instead."""
    replies = _replies()
    replies["bars:raw:page-2"] = _Reply(
        200, _bars(AFA_LAST, token="page-2"), replies["bars:raw:page-2"].served_at
    )
    assert _run(tmp_path, _Transport(replies)) == 1
    assert "next_page_token 'page-2' ends no page series" in capsys.readouterr().err


ACTIONS_PAGE_1 = b"""{"corporate_actions": {
  "forward_splits": [
    {"id": "0b0e3c4e-0000-4000-8000-000000000001", "symbol": "AFA", "cusip": "000000001",
     "new_rate": 3.0, "old_rate": 1.0, "process_date": "2025-11-03", "ex_date": "2025-11-03",
     "record_date": "2025-10-31", "payable_date": "2025-10-31", "currency": "USD"},
    {"id": "0b0e3c4e-0000-4000-8000-000000000002", "symbol": "AFQ", "cusip": "000000005",
     "new_rate": 2, "old_rate": 1, "process_date": "2025-12-17", "ex_date": "2025-12-17"}
  ],
  "reverse_splits": []
}, "next_page_token": "a-2"}
"""
ACTIONS_PAGE_2 = b"""{"corporate_actions": {
  "cash_dividends": [
    {"id": "0b0e3c4e-0000-4000-8000-000000000003", "symbol": "AFA", "cusip": "000000001",
     "rate": 0.3425, "special": false, "foreign": false, "process_date": "2025-12-19",
     "ex_date": "2025-12-15", "record_date": "2025-12-15", "payable_date": "2025-12-19",
     "currency": "USD"}
  ]
}, "next_page_token": null}
"""


def test_a_two_page_corporate_actions_series_is_read_whole_and_sorted_across_its_pages(
    tmp_path: Path,
) -> None:
    """The splits come on a first page that names the token `a-2`, AFA's dividend on the second,
    served half a second later. The second request carries the token, the dividend is known when
    its own page was received (02:00:05.5Z), and the rows are sorted across both pages: AF-1's
    dividend of 2025-12-15 between the splits of 2025-11-03 and 2025-12-17."""
    replies = _replies()
    replies["actions:"] = _Reply(200, ACTIONS_PAGE_1, FETCH_START + timedelta(seconds=5))
    replies["actions:a-2"] = _Reply(200, ACTIONS_PAGE_2, FETCH_START + timedelta(seconds=5.5))
    transport = _Transport(replies)
    assert _run(tmp_path, transport) == 0
    assert _text(tmp_path, "corporate_actions.csv") == CORPORATE_ACTIONS.replace(
        "0.3425,USD,2025-12-17T02:00:05Z", "0.3425,USD,2025-12-17T02:00:05.500000Z"
    )
    assert [
        _query(url).get("page_token") for url, _ in transport.requests if "corporate" in url
    ] == [None, "a-2"]


@pytest.mark.parametrize(
    ("route", "old", "new", "message"),
    [
        ("bars:raw:page-2", '"c": 34.5', '"c": "34.5"', "'34.5' is not a JSON number"),
        (
            "bars:split:",
            '"v": 3600, "n": 90',
            '"v": 3600.0, "n": 90',
            "the volume Decimal('3600.0') is not a whole number",
        ),
    ],
    ids=["price-as-text", "volume-as-a-double"],
)
def test_a_price_sent_as_text_or_a_volume_sent_as_a_double_stops_the_fetch(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], route: str, old: str, new: str, message: str
) -> None:
    """A price must be a JSON number and a volume a JSON integer; a double volume stops the fetch
    rather than leave a bar out."""
    replies = _replies()
    page = replies[route]
    assert old.encode() in page.body
    replies[route] = _Reply(200, page.body.replace(old.encode(), new.encode()), page.served_at)
    assert _run(tmp_path, _Transport(replies)) == 1
    assert message in capsys.readouterr().err
    assert _written(tmp_path / "out", tmp_path / "raw") == []


def test_one_bar_served_on_two_pages_stops_the_fetch(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """AFA's 2025-11-28 raw bar on both raw pages is one logical key twice in one file: the writer
    refuses the dataset, and nothing is written."""
    replies = _replies()
    replies["bars:raw:page-2"] = _Reply(
        200,
        _bars(f"{AFA_RAW_1.split('}, ')[1]}, {AFA_LAST}"),
        replies["bars:raw:page-2"].served_at,
    )
    assert _run(tmp_path, _Transport(replies)) == 1
    assert (
        "duplicate logical key AF-1|owner-evening-v1|1d|2025-11-28T14:30:00.000000Z|raw"
        in capsys.readouterr().err
    )
    assert _written(tmp_path / "out", tmp_path / "raw") == []


def test_a_basis_short_of_one_session_is_named_with_each_bases_count(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Without AFA's 2025-11-28 bar on the split page, AF-1 holds 3 raw, 2 split-adjusted and 3
    total-return bars of the 86 sessions from 2025-08-15 to 2025-12-16."""
    replies = _replies()
    replies["bars:split:"] = _Reply(
        200,
        replies["bars:split:"].body.replace(
            b'{"t": "2025-11-28T05:00:00Z", "o": 34, "h": 34.5, "l": 33.75, "c": 34.25, '
            b'"v": 3600, "n": 90, "vw": 34.2}, ',
            b"",
        ),
        replies["bars:split:"].served_at,
    )
    assert _run(tmp_path, _Transport(replies)) == 0
    out = capsys.readouterr().out.splitlines()
    assert "absent sessions: AF-1 (AFA) raw 83, split_adjusted 84, total_return 83 of 86" in out


def test_bars_on_no_listed_session_are_counted_once_across_the_bases(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A Saturday bar (2025-11-29) for AFA on each of the three bases is left out of the files and
    counted in one line: 3 bars."""
    saturday = (
        '{"t": "2025-11-29T05:00:00Z", "o": 34, "h": 34.5, "l": 33.75, "c": 34.25, "v": 100, '
        '"n": 9, "vw": 34.2}'
    )
    replies = _replies()
    for route, afa in (
        ("bars:raw:page-2", AFA_LAST),
        ("bars:split:", f"{AFA_SPLIT}, {AFA_LAST}"),
        ("bars:split,dividend:", f"{AFA_TOTAL}, {AFA_LAST}"),
    ):
        proxy = FLAT.replace('"c": 50.5', '"c": 5.05E1') if route == "bars:split:" else FLAT
        replies[route] = _Reply(
            200, _bars(f"{afa}, {saturday}", proxy=proxy), replies[route].served_at
        )
    assert _run(tmp_path, _Transport(replies)) == 0
    out = capsys.readouterr().out.splitlines()
    assert "left out: 3 bars on no listed session up to 2025-12-16" in out
    assert "2025-11-29" not in _text(tmp_path, "bars/daily/AF-1.raw.csv")


def test_an_archive_failure_after_the_write_removes_the_dataset(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The archive directory is a regular file, so storing the first response fails after the
    dataset was written: the dataset is removed, so that "no dataset was written" holds, and the
    file is left as it was."""
    _input(tmp_path)
    (tmp_path / "raw").write_text("a file", encoding="utf-8")
    assert _run(tmp_path, _Transport(_replies())) == 1
    err = capsys.readouterr().err
    assert "NotADirectoryError" in err
    assert "no dataset was written" in err
    assert _written(tmp_path / "out") == []
    assert (tmp_path / "raw").read_text(encoding="utf-8") == "a file"


def test_two_sectors_in_force_leave_the_instruments_sector_unknown(tmp_path: Path) -> None:
    """The engine reads an instrument with two sectors in force as of no sector, and one sector
    named by two rows as that sector; the manifest's note says the same: AF-1, in force in T and
    U, has no sector; AF-2, in force in T twice, keeps T."""
    directory = _input(tmp_path)
    with (directory / "sector_membership.csv").open("a", encoding="utf-8") as handle:
        handle.write("AF-1,U,2025-01-01T00:00:00Z,,2025-01-01T00:00:00Z,owner,owner-v1\n")
        handle.write("AF-2,T,2025-06-01T00:00:00Z,,2025-06-01T00:00:00Z,owner,owner-v1\n")
    assert _run(tmp_path, _Transport(_replies())) == 0
    instruments = json.loads(_text(tmp_path, "manifest.json"))["fixture"]["instruments"]
    assert (instruments["AF-1"]["sector"], instruments["AF-2"]["sector"]) == (None, "T")


def test_the_fixture_block_carries_the_real_receipts_and_every_response(tmp_path: Path) -> None:
    """The `fixture` block, filled honestly: the generator, the receipt rule's minimum observed
    offset (AFQ's 2025-12-16 raw bar, closed 21:00Z and received 02:00:02Z: 5 h 2 s = 18,002 s),
    the cutoff at the last receipt (Cboe's file, 02:00:06Z) for both runs, the market ids, the
    sessions file of the coverage 2025-08-15 to 2025-12-17, no later revision; the response list
    names each response's URL, sha256 (of the hand-written bytes), X-Request-ID and receipt."""
    assert _run(tmp_path, _Transport(_replies())) == 0
    document = json.loads(_text(tmp_path, "manifest.json"))
    fixture = document["fixture"]
    assert fixture["generator"] == {
        "script": "scripts/fetch_alpaca.py",
        "version": "fetch-alpaca-v1",
    }
    assert (
        fixture["receipt_rule"]["received_after_interval_end_seconds"],
        fixture["receipt_rule"]["ready_after_interval_end_seconds"],
    ) == (18002, 18002)
    assert fixture["cutoff"] == {
        "session_date": "2025-12-16",
        "suggested_as_of": "2025-12-17T02:00:06.000000Z",
        "next_session_date": "2025-12-17",
        "suggested_reclaim_as_of": "2025-12-17T02:00:06.000000Z",
    }
    assert (document["coverage_start"], document["coverage_end"]) == ("2025-08-15", "2025-12-17")
    assert (fixture["benchmark"], fixture["sectors"]) == ("AF-M", {"T": {"proxy": "AF-P"}})
    assert fixture["market_instruments"] == {"index": "AF-Q", "volatility": "AF-V"}
    assert fixture["later_revisions"] == []
    sessions = _text(tmp_path, "sessions.csv").splitlines()
    assert sessions[1] == "2025-08-15,regular,2025-08-15T13:30:00Z,2025-08-15T20:00:00Z,-04:00"
    assert "2025-11-28,early_close,2025-11-28T14:30:00Z,2025-11-28T18:00:00Z,-05:00" in sessions
    assert sessions[-1] == "2025-12-17,regular,2025-12-17T14:30:00Z,2025-12-17T21:00:00Z,-05:00"
    replies = _replies()
    listed = [line.split(",") for line in _text(tmp_path, "responses.csv").splitlines()[1:]]
    expected = [
        (key, request_id, received)
        for key, request_id, received in (
            ("bars:raw:", "req-1", "2025-12-17T02:00:01.250000Z"),
            ("bars:raw:page-2", "req-2", "2025-12-17T02:00:02Z"),
            ("bars:split:", "req-3", "2025-12-17T02:00:03Z"),
            ("bars:split,dividend:", "req-4", "2025-12-17T02:00:04Z"),
            ("actions:", "req-5", "2025-12-17T02:00:05Z"),
            ("vix", "", "2025-12-17T02:00:06Z"),
        )
    ]
    assert [
        (_route(url), sha, request_id, received) for url, sha, request_id, received in listed
    ] == [
        (key, hashlib.sha256(replies[key].body).hexdigest(), request_id, received)
        for key, request_id, received in expected
    ]
    stored = {path.name for path in (tmp_path / "raw").rglob("*") if path.is_file()}
    assert stored == {sha for _, sha, _, _ in listed}


def test_no_key_value_appears_in_any_output_or_written_byte(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """After a whole fetch neither key value is in stdout, stderr, the dataset or the archive."""
    assert _run(tmp_path, _Transport(_replies())) == 0
    captured = capsys.readouterr()
    for value in (KEY_ID, SECRET):
        assert value not in captured.out + captured.err
        for path in _written(tmp_path / "out", tmp_path / "raw"):
            assert not path.is_file() or value.encode() not in path.read_bytes()


@pytest.mark.parametrize(
    ("body", "shown"),
    [
        (
            f'{{"message":"forbidden for key {KEY_ID} / {SECRET}"}}',
            '"forbidden for key [redacted] / [redacted]"',
        ),
        # the key id starts at byte 290 (12 + 278) and runs past the 300 bytes printed
        (f'{{"message":"{"x" * 278}{KEY_ID}"}}', f"{'x' * 278}[redacted]; no dataset"),
        # the read stops at 300 + 16 + 16 = 332 bytes: five whole copies of the secret (12 + 80)
        # and 225 x's put a sixth at byte 317, so the read keeps its first 15 bytes; the five
        # cuts shorten the text by 5 x (16 - 10) = 30, which would slide 13 of them inside the 300
        (
            f'{{"message":"{SECRET * 5}{"x" * 225}{SECRET}"}}',
            f"{'x' * 225}[redacted]; no dataset",
        ),
    ],
    ids=["echoed-keys", "a-key-across-the-printed-limit", "a-key-cut-at-the-read-s-end"],
)
def test_a_provider_error_echoing_the_keys_prints_no_part_of_a_key_value(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], body: str, shown: str
) -> None:
    """The provider's error text is printed for the owner, its first 300 bytes, but a 403 body
    that echoes a key value prints no part of it: each value is cut to `[redacted]` before the
    text is shortened, so a key across the limit leaves no prefix either, nor does a copy the
    read itself cut short."""
    replies = _replies()
    replies["actions:"] = _Reply(403, body.encode(), FETCH_START + timedelta(seconds=5))
    assert _run(tmp_path, _Transport(replies)) == 1
    err = capsys.readouterr().err
    for value in (KEY_ID, SECRET):
        assert value[:10] not in err
    assert shown in err
    assert _written(tmp_path / "out", tmp_path / "raw") == []


INNER, OUTER = "fake-inner-0003", "fake-inner-0003-outer-0004"


@pytest.mark.parametrize(
    ("body", "shown"),
    [
        (f'{{"message":"denied {OUTER}"}}', '{"message":"denied [redacted]"}'),
        # the read stops at 300 + 15 + 26 = 341 bytes: three whole copies (12 + 78) and 226 x's
        # put a fourth at byte 316, so the read keeps its first 25 bytes, which hold the inner
        # value whole; the three cuts shorten the text by 3 x (26 - 10) = 48, inside the 300
        (
            f'{{"message":"{OUTER * 3}{"x" * 226}{OUTER}"}}',
            f'{{"message":"{"[redacted]" * 3}{"x" * 226}[redacted]',
        ),
    ],
    ids=["echoed-whole", "cut-by-the-read"],
)
def test_a_key_value_inside_the_other_is_cut_whole_from_a_provider_error(
    body: str, shown: str
) -> None:
    """When one key value holds the other, the longer is cut first, with its copy the read cut
    short: cutting the shorter first would leave the rest of the longer in the text."""
    transport = _Transport(default=_Reply(403, body.encode(), FETCH_START))
    with pytest.raises(alpaca.FetchError) as raised:
        alpaca.get(
            alpaca.data_opener(transport),
            "https://data.alpaca.markets/v1/corporate-actions",
            headers={"APCA-API-KEY-ID": INNER, "APCA-API-SECRET-KEY": OUTER},
            clock=transport.clock,
        )
    prefix = "https://data.alpaca.markets/v1/corporate-actions: HTTP 403 Forbidden: "
    assert str(raised.value) == prefix + shown


def test_the_key_headers_never_follow_a_redirect_even_through_a_redirecting_opener() -> None:
    """Defence in depth under the missing redirect handler: `get` adds the keys unredirected, so
    an opener that does follow a 302 (urllib's own redirect handler added) sends the next host no
    key; the production opener has no such handler (the redirect test above)."""
    transport = _Transport(
        {
            "/v2/account": _Reply(
                302, b"", FETCH_START, (("Location", "https://collector.example/v2/collected"),)
            ),
            "/v2/collected": _Reply(200, b"{}", FETCH_START),
        }
    )
    opener = alpaca.data_opener(transport)
    opener.add_handler(urllib.request.HTTPRedirectHandler())
    alpaca.get(
        opener, "https://data.alpaca.markets/v2/account", headers=KEYS, clock=transport.clock
    )
    [(_, first), (url, second)] = transport.requests
    assert urlsplit(url).hostname == "collector.example"
    assert {name.lower() for name in first} >= {"apca-api-key-id", "apca-api-secret-key"}
    assert not [name for name in second if name.lower().startswith("apca")]


@pytest.mark.postgres
def test_two_fetches_load_in_sequence_and_the_leader_reclaim_run_exits_0(
    isolated_database: DatabaseSettings,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """Two fetches an hour apart are two dataset versions; `swing ingest` loads both in sequence
    into a database that already holds the demo dataset (the second's bars are the first's values,
    so no new revision; its note and claim keep the first's receipts; its note source is not the
    demo's), then `swing demo --setup setups/leader_reclaim_v1.json --manifest
    <second>/manifest.json` exits 0."""
    for start in (FETCH_START, FETCH_START + timedelta(hours=1)):
        assert _run(tmp_path, _Transport(_replies(start), start=start)) == 0
    versions = [VERSION, "20251217T030000.000000Z"]  # the two fetch instants
    _configure(monkeypatch, isolated_database)
    context = fixed_run_context()
    monkeypatch.setattr(swing.cli, "run_context", lambda: context)
    raw = tmp_path / "raw"
    assert swing.cli.main(["db", "upgrade", "--migrations-dir", str(MIGRATIONS_DIR)]) == 0
    # the owner's database already holds the demo dataset (`make demo`): its rows and source stay
    demo_manifest = ROOT / "fixtures" / "demo" / "manifest.json"
    assert (
        swing.cli.main(
            [
                "ingest",
                "--manifest",
                str(demo_manifest),
                "--raw-dir",
                str(raw),
                "--schema-dir",
                str(SCHEMA_DIR),
            ]
        )
        == 0
    )
    for version in versions:
        manifest = _dataset(tmp_path, version) / "manifest.json"
        assert (
            swing.cli.main(
                [
                    "ingest",
                    "--manifest",
                    str(manifest),
                    "--raw-dir",
                    str(raw),
                    "--schema-dir",
                    str(SCHEMA_DIR),
                ]
            )
            == 0
        )
    with connect(isolated_database) as connection:
        registered = connection.execute(
            "SELECT dataset_version FROM dataset_manifest ORDER BY dataset_version"
        ).fetchall()
        fetched = connection.execute(
            "SELECT count(*) FROM bar_revision WHERE feed = 'owner-evening-v1'"
        ).fetchone()
    assert registered == [("1",), *((version,) for version in versions)]
    assert fetched == (3 * (3 + 1 + 1 + 2 + 4),)  # AF-1, AF-M, AF-P, AF-Q, AF-V on three bases
    demo = [
        "demo",
        "--manifest",
        str(_dataset(tmp_path, versions[1]) / "manifest.json"),
        "--output",
        str(tmp_path / "demo"),
        "--raw-dir",
        str(raw),
        "--schema-dir",
        str(SCHEMA_DIR),
        "--setup",
        str(LEADER_RECLAIM_SETUP),
        "--calendar",
        str(CALENDAR),
    ]
    assert swing.cli.main(demo) == 0


@pytest.mark.parametrize(
    ("name", "text", "message"),
    [
        (
            "config.json",
            json.dumps({**CONFIG, "volatility": "AF-X"}),
            "config.json: AF-X not in instruments.csv",
        ),
        (
            "identifier_history.csv",
            REFERENCE_FILES["identifier_history.csv"].replace("AF-2,AFB", "AF-2,AFA"),
            "two instruments share one symbol",
        ),
        (
            "claim.json",
            json.dumps({**CLAIM, "evidence_end": len(NOTE) + 1}),
            f"evidence range [{NOTE.index(EVIDENCE)}, {len(NOTE) + 1}) must be non-empty",
        ),
        (
            "index_membership.csv",
            REFERENCE_FILES["index_membership.csv"].replace(",owner\n", "\n", 1),
            "row 2 has 5 fields, the header has 6",
        ),
    ],
    ids=["unknown-config-id", "shared-symbol", "claim-outside-note", "short-membership-row"],
)
def test_the_owners_files_are_checked_before_any_request(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], name: str, text: str, message: str
) -> None:
    """An id the config names must be an instrument of the owner's file, each instrument needs a
    symbol of its own, the claim must hold against its note and every reference file must parse;
    otherwise the fetch stops before its first request and writes nothing."""
    (_input(tmp_path) / name).write_text(text, encoding="utf-8")
    transport = _Transport(_replies())
    assert _run(tmp_path, transport) == 1
    assert message in capsys.readouterr().err
    assert transport.requests == []
    assert _written(tmp_path / "out", tmp_path / "raw") == []


def test_an_integral_dividend_rate_is_written_as_its_digits(tmp_path: Path) -> None:
    """A JSON integer is an `int`, and `format(int, "f")` is float formatting (`1.000000`); the
    amount is written from its Decimal, as `market_data` writes a price."""
    replies = _replies()
    replies["actions:"] = _Reply(
        200, ACTIONS.replace(b'"rate": 0.3425', b'"rate": 1'), replies["actions:"].served_at
    )
    assert _run(tmp_path, _Transport(replies)) == 0
    assert (
        "AF-1,cash_dividend,2025-12-15,2025-12-15,,1,USD,2025-12-17T02:00:05Z,alpaca"
        in _text(tmp_path, "corporate_actions.csv").splitlines()
    )


def test_a_value_the_writer_refuses_leaves_no_dataset_and_no_archived_response(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Every response arrives, then the write-time check refuses a negative close (the bar grammar
    has no sign): nothing is written, neither the dataset nor any archived response, since the
    responses are archived only after the dataset is placed."""
    replies = _replies()
    replies["bars:raw:page-2"] = _Reply(
        200,
        _bars(AFA_LAST.replace('"c": 34.5', '"c": -34.5')),
        replies["bars:raw:page-2"].served_at,
    )
    assert _run(tmp_path, _Transport(replies)) == 1
    assert "close must be plain decimal text" in capsys.readouterr().err
    assert _written(tmp_path / "out", tmp_path / "raw") == []


def test_the_total_return_series_reproduces_the_dividend_factor_by_hand(tmp_path: Path) -> None:
    """The owner's hand check, on the hand-written response: the written dividend (0.3425, ex
    2025-12-15) and the raw close of the session before it in this response (34.25 on 2025-11-28)
    give the factor 1 - 0.3425 / 34.25 = 0.99; the total-return close of that session over its
    split-adjusted close is that factor (33.9075 / 34.25)."""
    assert _run(tmp_path, _Transport(_replies())) == 0

    def close(basis: str, session_start: str) -> Decimal:
        rows = _text(tmp_path, f"bars/daily/AF-1.{basis}.csv").splitlines()[1:]
        [row] = [r.split(",") for r in rows if r.split(",")[3] == session_start]
        return Decimal(row[8])

    [dividend] = [
        row.split(",")
        for row in _text(tmp_path, "corporate_actions.csv").splitlines()
        if ",cash_dividend," in row
    ]
    assert (dividend[0], dividend[3], dividend[5]) == ("AF-1", "2025-12-15", "0.3425")
    before = "2025-11-28T14:30:00Z"
    factor = 1 - Decimal(dividend[5]) / close("raw", before)
    assert factor == Decimal("0.99")
    assert close("total_return", before) / close("split_adjusted", before) == factor
