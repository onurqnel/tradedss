"""Independent references for the shipped `fixtures/demo/` dataset and its manifest (issue #2).

Every expectation is a hand-derived literal from the fixture parameters documented in
`fixtures/demo/README.md`: session dates from the NYSE holiday list, UTC offsets from the US
DST rule, closed-form prices from `close_0 + n * step`, aggregates by max/min/first/last/sum.
Nothing here calls the engine or the ingestion code; the files are read with `csv`/`json`.
"""

import hashlib
import json
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from conftest import fixture_rows
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[2]
FIXTURE_DIR = ROOT / "fixtures" / "demo"
MANIFEST_SCHEMA = ROOT / "schemas" / "dataset-manifest.schema.json"

STOCKS = [f"SYN-A{n}" for n in range(1, 11)] + ["SYN-B1", "SYN-B2"]
PROXIES = ["BENCH", "SECT-A", "SECT-B"]
INSTRUMENT_IDS = sorted(STOCKS + PROXIES)
BASES = ["raw", "split_adjusted", "total_return"]
FIRST_SESSION = date(2025, 8, 15)
CUTOFF_SESSION = date(2026, 8, 27)
NEXT_SESSION = date(2026, 8, 28)
EARLY_CLOSE_MINUTE_SESSION = date(2025, 11, 28)
HOLIDAYS_IN_WINDOW = {
    date(2025, 9, 1),
    date(2025, 11, 27),
    date(2025, 12, 25),
    date(2026, 1, 1),
    date(2026, 1, 19),
    date(2026, 2, 16),
    date(2026, 4, 3),
    date(2026, 5, 25),
    date(2026, 6, 19),
    date(2026, 7, 3),
}
EARLY_CLOSES_IN_WINDOW = {date(2025, 11, 28), date(2025, 12, 24)}
ROWS_PER_BASIS = 13 * 260 + 259 + 150  # SYN-A8 has one gap, SYN-B2 has 150 sessions
INPUT_COUNT = 3 + 45 + 3 + 5 + 2
# sha256sum over the 9,368 sorted-keys canonical bytes of the hashed fields below, produced
# in the shell with the plain json module (2026-09-13, issue #11: `feed` is hashed; the
# 2026-09-10 value b0a59cd6…8461 had no feed key).
MANIFEST_HASH = "de0b542f00f2d0ea42ec6346fd326275ec3f3814c6606fc177d8731fa80650b8"
MANIFEST_BYTES = 9368
HASHED_FIELDS = (
    "coverage_end",
    "coverage_start",
    "dataset_id",
    "dataset_version",
    "feed",
    "inputs",
    "instrument_ids",
    "numeric_policy_version",
    "time_policy_version",
)


def _dates(rows: list[dict[str, str]]) -> list[date]:
    return [date.fromisoformat(row["interval_start"][:10]) for row in rows]


@pytest.fixture(scope="module")
def manifest() -> dict[str, Any]:
    document: dict[str, Any] = json.loads(
        (FIXTURE_DIR / "manifest.json").read_text(encoding="utf-8")
    )
    return document


def test_the_manifest_validates_against_its_schema(manifest: dict[str, Any]) -> None:
    schema = json.loads(MANIFEST_SCHEMA.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    assert list(Draft202012Validator(schema).iter_errors(manifest)) == []


def test_the_hashed_fields_and_the_manifest_hash_follow_the_issue_1_contract(
    manifest: dict[str, Any],
) -> None:
    assert manifest["dataset_id"] == "demo"
    assert manifest["dataset_version"] == "1"
    assert manifest["coverage_start"] == "2025-08-15"
    assert manifest["coverage_end"] == "2026-08-28"
    assert manifest["feed"] == "fixture"
    assert manifest["instrument_ids"] == INSTRUMENT_IDS
    assert manifest["numeric_policy_version"] == "decimal-v1"
    assert manifest["time_policy_version"] == "utc-v1"
    assert len(manifest["inputs"]) == INPUT_COUNT
    assert manifest["manifest_hash"] == MANIFEST_HASH
    hashed = {name: manifest[name] for name in HASHED_FIELDS}
    hashed["inputs"] = [
        {key: item[key] for key in ("content_hash", "input_kind", "input_ref")}
        for item in manifest["inputs"]
    ]
    canonical = json.dumps(hashed, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    assert len(canonical.encode("utf-8")) == MANIFEST_BYTES
    assert hashlib.sha256(canonical.encode("utf-8")).hexdigest() == MANIFEST_HASH
    # The contract orders inputs by (input_kind, input_ref, content_hash).
    keys = [(item["input_kind"], item["input_ref"]) for item in manifest["inputs"]]
    assert keys == sorted(keys)
    assert len(set(keys)) == len(keys)


def test_every_input_hash_is_the_sha256_of_the_file(manifest: dict[str, Any]) -> None:
    for item in manifest["inputs"]:
        data = (FIXTURE_DIR / item["input_ref"]).read_bytes()
        assert hashlib.sha256(data).hexdigest() == item["content_hash"], item["input_ref"]
        assert ".." not in item["input_ref"] and not item["input_ref"].startswith("/")
    kinds = {item["input_kind"] for item in manifest["inputs"]}
    assert kinds == {
        "instrument_file",
        "identifier_history_file",
        "sector_membership_file",
        "bar_file",
        "note",
        "claim",
    }
    correction = manifest["fixture"]["later_revisions"]
    assert [item["input_ref"] for item in correction] == ["corrections/SYN-B1.2026-08-27.csv"]
    assert (
        correction[0]["content_hash"]
        == hashlib.sha256((FIXTURE_DIR / correction[0]["input_ref"]).read_bytes()).hexdigest()
    )
    assert correction[0]["input_ref"] not in {item["input_ref"] for item in manifest["inputs"]}


def test_the_fixture_block_records_what_the_hash_does_not(manifest: dict[str, Any]) -> None:
    fixture = manifest["fixture"]
    assert "feed" not in fixture  # hashed since issue #11
    assert fixture["bar_file_grammar"] == "fixture-csv-v1"
    assert fixture["receipt_rule"]["received_after_interval_end_seconds"] == 5
    assert fixture["receipt_rule"]["ready_after_interval_end_seconds"] == 60
    assert fixture["cutoff"]["session_date"] == "2026-08-27"
    assert fixture["cutoff"]["suggested_as_of"] == "2026-08-27T20:05:00.000000Z"
    assert fixture["sectors"] == {"SYN-A": {"proxy": "SECT-A"}, "SYN-B": {"proxy": "SECT-B"}}
    assert fixture["benchmark"] == "BENCH"
    assert fixture["text"]["extraction_run"]["extractor_type"] == "fixture"
    assert fixture["text"]["extraction_run"]["model_identity"] is None
    assert fixture["text"]["source"]["rights"]["model_transmission"] is False
    for item in manifest["inputs"]:
        meta = fixture["inputs"][item["input_ref"]]
        assert meta["received_at"].endswith("Z") and meta["ready_at"].endswith("Z")
        assert meta["ready_at"] >= meta["received_at"]


def test_the_session_list_is_the_nyse_window(manifest: dict[str, Any]) -> None:
    sessions = fixture_rows("sessions.csv")
    dates = [date.fromisoformat(row["session_date"]) for row in sessions]
    assert len(dates) == 261
    assert dates[0] == FIRST_SESSION
    assert dates[259] == CUTOFF_SESSION
    assert dates[260] == NEXT_SESSION
    assert dates == sorted(dates) and len(set(dates)) == 261
    assert all(day.weekday() < 5 for day in dates)
    assert HOLIDAYS_IN_WINDOW.isdisjoint(dates)
    assert {
        d for d, row in zip(dates, sessions, strict=True) if row["session_kind"] == "early_close"
    } == EARLY_CLOSES_IN_WINDOW
    by_date = {date.fromisoformat(row["session_date"]): row for row in sessions}
    assert (by_date[FIRST_SESSION]["open_at"], by_date[FIRST_SESSION]["close_at"]) == (
        "2025-08-15T13:30:00Z",
        "2025-08-15T20:00:00Z",
    )
    assert (by_date[date(2025, 10, 31)]["open_at"], by_date[date(2025, 11, 3)]["open_at"]) == (
        "2025-10-31T13:30:00Z",
        "2025-11-03T14:30:00Z",
    )  # fall back on 2025-11-02
    assert by_date[date(2025, 11, 28)]["close_at"] == "2025-11-28T18:00:00Z"
    assert by_date[date(2025, 12, 24)]["close_at"] == "2025-12-24T18:00:00Z"
    assert (by_date[date(2026, 3, 6)]["open_at"], by_date[date(2026, 3, 9)]["open_at"]) == (
        "2026-03-06T14:30:00Z",
        "2026-03-09T13:30:00Z",
    )  # spring forward on 2026-03-08
    assert (by_date[CUTOFF_SESSION]["open_at"], by_date[CUTOFF_SESSION]["close_at"]) == (
        "2026-08-27T13:30:00Z",
        "2026-08-27T20:00:00Z",
    )
    assert by_date[NEXT_SESSION]["session_kind"] == "regular"


@pytest.mark.parametrize("basis", BASES)
def test_daily_files_cover_the_260_sessions_with_the_documented_exceptions(basis: str) -> None:
    session_dates = [date.fromisoformat(r["session_date"]) for r in fixture_rows("sessions.csv")][
        :260
    ]
    total = 0
    for instrument_id in INSTRUMENT_IDS:
        rows = fixture_rows(f"bars/daily/{instrument_id}.{basis}.csv")
        dates = _dates(rows)
        expected = session_dates
        if instrument_id == "SYN-A8":
            expected = [d for d in session_dates if d != date(2026, 8, 14)]
        elif instrument_id == "SYN-B2":
            expected = session_dates[110:]
        assert dates == expected, instrument_id
        assert {r["instrument_id"] for r in rows} == {instrument_id}
        assert {r["timeframe"] for r in rows} == {"1d"}
        assert {r["price_basis"] for r in rows} == {basis}
        assert {r["is_closed"] for r in rows} == {"true"}
        assert {r["provider_available_at"] for r in rows} == {""}
        total += len(rows)
    assert total == ROWS_PER_BASIS


def test_daily_intervals_and_receipt_times_follow_the_session_and_the_rule() -> None:
    rows = {
        date.fromisoformat(r["interval_start"][:10]): r
        for r in fixture_rows("bars/daily/SYN-A3.raw.csv")
    }
    first = rows[FIRST_SESSION]
    assert (first["interval_start"], first["interval_end"]) == (
        "2025-08-15T13:30:00Z",
        "2025-08-15T20:00:00Z",
    )
    assert (first["received_at"], first["ready_at"]) == (
        "2025-08-15T20:00:05Z",
        "2025-08-15T20:01:00Z",
    )
    winter = rows[date(2025, 11, 3)]
    assert (winter["interval_start"], winter["interval_end"]) == (
        "2025-11-03T14:30:00Z",
        "2025-11-03T21:00:00Z",
    )
    early = rows[EARLY_CLOSE_MINUTE_SESSION]
    assert (early["interval_end"], early["received_at"], early["ready_at"]) == (
        "2025-11-28T18:00:00Z",
        "2025-11-28T18:00:05Z",
        "2025-11-28T18:01:00Z",
    )
    cutoff = rows[CUTOFF_SESSION]
    assert (cutoff["received_at"], cutoff["ready_at"]) == (
        "2026-08-27T20:00:05Z",
        "2026-08-27T20:01:00Z",
    )


def test_next_session_rows_are_ready_only_after_the_cutoff() -> None:
    for basis in BASES:
        rows = fixture_rows(f"bars/next_session/daily.{basis}.csv")
        assert sorted(r["instrument_id"] for r in rows) == INSTRUMENT_IDS
        assert {r["interval_start"] for r in rows} == {"2026-08-28T13:30:00Z"}
        assert {r["ready_at"] for r in rows} == {"2026-08-28T20:01:00Z"}
    trap = {r["instrument_id"]: r for r in fixture_rows("bars/next_session/daily.raw.csv")}[
        "SYN-B1"
    ]
    assert (trap["open"], trap["high"], trap["low"], trap["close"], trap["volume"]) == (
        "4.99",
        "5.06",
        "4.94",
        "5.01",
        "10000000",
    )


def test_the_trap_stock_sits_below_five_dollars_until_the_future_bar_or_the_correction() -> None:
    daily = {
        date.fromisoformat(r["interval_start"][:10]): r
        for r in fixture_rows("bars/daily/SYN-B1.raw.csv")
    }
    assert daily[CUTOFF_SESSION]["close"] == "4.99"
    assert daily[CUTOFF_SESSION]["high"] == "5.04"
    assert daily[FIRST_SESSION]["close"] == "2.40"
    assert all(Decimal(r["close"]) < Decimal("5") for r in daily.values())
    correction = fixture_rows("corrections/SYN-B1.2026-08-27.csv")
    assert sorted(r["price_basis"] for r in correction) == BASES
    for row in correction:
        assert (row["interval_start"], row["close"], row["high"]) == (
            "2026-08-27T13:30:00Z",
            "5.02",
            "5.04",
        )
        assert row["received_at"] == "2026-08-28T06:00:00Z"
        assert row["ready_at"] == "2026-08-28T06:00:00Z"
        assert row["received_at"] > "2026-08-27T20:05:00Z"


def test_universe_thresholds_hold_for_members_and_fail_for_the_documented_exclusions() -> None:
    session_dates = [date.fromisoformat(r["session_date"]) for r in fixture_rows("sessions.csv")][
        :260
    ]
    last20 = set(session_dates[240:])
    for instrument_id in STOCKS:
        rows = fixture_rows(f"bars/daily/{instrument_id}.raw.csv")
        window = sorted(
            Decimal(r["close"]) * Decimal(r["volume"])
            for r in rows
            if date.fromisoformat(r["interval_start"][:10]) in last20
        )
        assert len(window) in (19, 20), instrument_id
        median = (
            (window[len(window) // 2 - 1] + window[len(window) // 2]) / 2
            if len(window) % 2 == 0
            else window[len(window) // 2]
        )
        close = Decimal(rows[-1]["close"])
        history = len(rows)
        if instrument_id == "SYN-B1":
            assert close < 5 and median >= 20_000_000 and history >= 200
        elif instrument_id == "SYN-B2":
            assert close >= 5 and median < 20_000_000 and history == 150
        else:
            assert close >= 5 and median >= 20_000_000 and history >= 200, instrument_id


def test_the_price_bases_differ_only_where_a_corporate_action_says_so() -> None:
    actions = fixture_rows("corporate_actions.csv")
    assert [(a["instrument_id"], a["action_type"], a["effective_date"]) for a in actions] == [
        ("SYN-A6", "split", "2026-03-23"),
        ("SYN-A7", "cash_dividend", "2026-06-04"),
    ]
    split_raw = fixture_rows("bars/daily/SYN-A6.raw.csv")
    split_adj = fixture_rows("bars/daily/SYN-A6.split_adjusted.csv")
    split_tr = fixture_rows("bars/daily/SYN-A6.total_return.csv")
    assert (split_raw[0]["close"], split_raw[0]["volume"]) == ("60.00", "500000")
    assert (split_adj[0]["close"], split_adj[0]["volume"]) == ("30.00", "1000000")
    assert split_raw[150]["interval_start"][:10] == "2026-03-23"
    assert (
        Decimal(split_raw[149]["close"]) == 2 * Decimal(split_adj[149]["close"]) == Decimal("74.90")
    )
    assert split_raw[150]["close"] == split_adj[150]["close"] == "37.50"
    assert [r["close"] for r in split_tr] == [r["close"] for r in split_adj]
    div_adj = fixture_rows("bars/daily/SYN-A7.split_adjusted.csv")
    div_tr = fixture_rows("bars/daily/SYN-A7.total_return.csv")
    div_raw = fixture_rows("bars/daily/SYN-A7.raw.csv")
    assert [r["close"] for r in div_raw] == [r["close"] for r in div_adj]
    assert div_adj[200]["close"] == "50.00" and div_adj[201]["interval_start"][:10] == "2026-06-04"
    assert (div_tr[0]["close"], div_tr[200]["close"], div_tr[201]["close"]) == (
        "39.6000",
        "49.5000",
        "50.05",
    )
    assert div_tr[0]["volume"] == div_adj[0]["volume"] == "1000000"
    for instrument_id in [i for i in INSTRUMENT_IDS if i not in ("SYN-A6", "SYN-A7")]:
        closes = [
            [r["close"] for r in fixture_rows(f"bars/daily/{instrument_id}.{basis}.csv")]
            for basis in BASES
        ]
        assert closes[0] == closes[1] == closes[2], instrument_id


def _aggregate(rows: list[dict[str, str]]) -> tuple[str, str, str, str, str]:
    return (
        rows[0]["open"],
        str(max(Decimal(r["high"]) for r in rows)),
        str(min(Decimal(r["low"]) for r in rows)),
        rows[-1]["close"],
        str(sum(Decimal(r["volume"]) for r in rows)),
    )


@pytest.mark.parametrize(
    ("instrument_id", "session", "count", "first_start", "last_start", "daily"),
    [
        (
            "SYN-A1",
            "2025-11-28",
            210,
            "2025-11-28T14:30:00Z",
            "2025-11-28T17:59:00Z",
            ("58.00", "59.25", "57.25", "58.25", "1008000"),
        ),
        (
            "SYN-A2",
            "2025-11-28",
            210,
            "2025-11-28T14:30:00Z",
            "2025-11-28T17:59:00Z",
            ("74.40", "75.80", "73.40", "74.60", "1008000"),
        ),
        (
            "SYN-A1",
            "2026-08-28",
            390,
            "2026-08-28T13:30:00Z",
            "2026-08-28T19:59:00Z",
            ("99.60", "101.05", "99.50", "101.00", "780000"),
        ),
        (
            "SYN-A2",
            "2026-08-28",
            390,
            "2026-08-28T13:30:00Z",
            "2026-08-28T19:59:00Z",
            ("109.20", "110.75", "109.10", "110.70", "780000"),
        ),
    ],
)
def test_minute_files_are_consistent_with_their_daily_bar(
    instrument_id: str,
    session: str,
    count: int,
    first_start: str,
    last_start: str,
    daily: tuple[str, ...],
) -> None:
    rows = fixture_rows(f"bars/minute/{instrument_id}.{session}.csv")
    assert len(rows) == count
    assert rows[0]["interval_start"] == first_start
    assert rows[-1]["interval_start"] == last_start
    assert {r["timeframe"] for r in rows} == {"1m"} and {r["price_basis"] for r in rows} == {"raw"}
    assert {r["is_closed"] for r in rows} == {"true"}
    starts = [datetime.fromisoformat(r["interval_start"]) for r in rows]
    ends = [datetime.fromisoformat(r["interval_end"]) for r in rows]
    assert all((e - s).total_seconds() == 60 for s, e in zip(starts, ends, strict=True))
    assert all(b == a for a, b in zip(ends, starts[1:], strict=False))
    for row in rows:
        low, high = Decimal(row["low"]), Decimal(row["high"])
        assert low <= Decimal(row["open"]) <= high and low <= Decimal(row["close"]) <= high
    assert [r["open"] for r in rows][1:] == [r["close"] for r in rows][:-1]
    assert _aggregate(rows) == daily
    source = (
        "bars/next_session/daily.raw.csv"
        if session == "2026-08-28"
        else f"bars/daily/{instrument_id}.raw.csv"
    )
    daily_row = next(
        r
        for r in fixture_rows(source)
        if r["instrument_id"] == instrument_id and r["interval_start"][:10] == session
    )
    assert (
        daily_row["open"],
        daily_row["high"],
        daily_row["low"],
        daily_row["close"],
        daily_row["volume"],
    ) == daily


def test_the_open_snapshot_is_an_earlier_observation_of_the_last_minute_bar() -> None:
    (snapshot,) = fixture_rows("bars/minute/SYN-A2.2026-08-28.open-snapshot.csv")
    closed = fixture_rows("bars/minute/SYN-A2.2026-08-28.csv")[-1]
    assert (snapshot["instrument_id"], snapshot["interval_start"], snapshot["interval_end"]) == (
        "SYN-A2",
        "2026-08-28T19:59:00Z",
        "2026-08-28T20:00:00Z",
    )
    assert snapshot["is_closed"] == "false" and closed["is_closed"] == "true"
    assert snapshot["open"] == closed["open"]
    assert snapshot["close"] != closed["close"] or snapshot["volume"] != closed["volume"]
    assert (
        snapshot["received_at"] == "2026-08-28T19:59:30Z"
        and snapshot["ready_at"] == "2026-08-28T19:59:30Z"
    )
    assert closed["received_at"] == "2026-08-28T20:00:05Z"


def test_instrument_files_name_fifteen_instruments_and_two_sectors() -> None:
    instruments = fixture_rows("instruments/instruments.csv")
    assert sorted(r["instrument_id"] for r in instruments) == INSTRUMENT_IDS
    assert {r["instrument_type"] for r in instruments if r["instrument_id"] in STOCKS} == {
        "common_stock"
    }
    assert {r["instrument_type"] for r in instruments if r["instrument_id"] in PROXIES} == {"etf"}
    symbols = {
        r["instrument_id"]: r["symbol"] for r in fixture_rows("instruments/identifier_history.csv")
    }
    assert symbols["SYN-B1"] == "0KILO" and symbols["SYN-B2"] == "LIMA.B"
    assert len(symbols) == 15 and len(set(symbols.values())) == 15
    sectors = {
        r["instrument_id"]: r["sector"] for r in fixture_rows("instruments/sector_membership.csv")
    }
    assert sectors == {
        **{f"SYN-A{n}": "SYN-A" for n in range(1, 11)},
        "SYN-B1": "SYN-B",
        "SYN-B2": "SYN-B",
    }
