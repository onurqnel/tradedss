"""Generate the synthetic `leader_reclaim` dataset under `fixtures/leader_reclaim/` (issue #42).

Decimal and int arithmetic only: no float, no clock, no zoneinfo, no network. The parameters below
are the hand design of `fixtures/leader_reclaim/README.md`; every expected value under
`tests/reference/` is derived from it by hand, never by running this script. The checked-in tree
must equal this script's output byte for byte (`tests/reference/test_leader_reclaim_fixture.py`).
The session list, the bar and CSV writers and the receipt rule are the demo generator's, imported
unchanged, so both datasets share one grammar. The note holds no instruction-like text; the demo's
note carries one on purpose, which `tests/reference/test_cli_demo.py` asserts.

Usage: uv run --frozen --offline python scripts/generate_leader_reclaim_fixtures.py [--output DIR]
"""

import argparse
import json
from collections.abc import Mapping, Sequence
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Final

from generate_demo_fixtures import (
    BASES,
    EXCHANGE,
    FALL_BACK,
    FEED,
    MAPPING_VERSION,
    READY_AFTER_END,
    RECEIVED_AFTER_END,
    SESSIONS,
    SPRING_FORWARD,
    Bar,
    InstrumentSpec,
    Session,
    bar_row,
    csv_bytes,
    zulu,
)

from swing.calculation.contracts import (
    dataset_manifest_document,
    make_dataset_manifest,
    make_dataset_manifest_input,
    sha256_hex,
)
from swing.calculation.timebase import canonical_instant_text
from swing.calculation.types import InputKind
from swing.ingestion.dataset import MEDIA_TYPES
from swing.ingestion.market_data import BAR_COLUMNS

GENERATOR_VERSION: Final = "leader-reclaim-fixtures-v1"
DATASET_ID: Final = "leader_reclaim"
DATASET_VERSION: Final = "1"
SECTOR: Final = "T"
INDEX_ID: Final = "nasdaq-100"
# bound to INDEX_ID from 2025-01-01, open; LR-X, the sixth stock of sector T, has no binding
INDEX_MEMBERS: Final = ("LR-1", "LR-2", "LR-3", "LR-4", "LR-5")

# --- Sessions: the first 251 of the demo's hand list, 2025-08-15 .. 2026-08-14 --------------------
LISTED: Final = SESSIONS[:251]
CUTOFF_INDEX: Final = 249  # `d` = 2026-08-13, session 250
NEXT_INDEX: Final = 250  # the reclaim session 2026-08-14, session 251
assert LISTED[CUTOFF_INDEX].day == date(2026, 8, 13)
assert LISTED[NEXT_INDEX].day == date(2026, 8, 14)
# a VIX close is published about 16:15 ET, so the volatility bars arrive 15 minutes later than
# the receipt rule's 5 s and 60 s
VOLATILITY_RECEIVED_AFTER_END: Final = RECEIVED_AFTER_END + timedelta(minutes=15)
VOLATILITY_READY_AFTER_END: Final = READY_AFTER_END + timedelta(minutes=15)
DAILY_VOLUME: Final = 1_000_000
REFERENCE_RECEIPT: Final = datetime(2025, 8, 14, 12, 0, tzinfo=UTC)


def _bar(close: Decimal) -> Bar:
    """The README's bar not given in full: O = C, H = C + 1, L = C - 1 on 1,000,000 shares."""
    return Bar(close, close + 1, close - 1, close, DAILY_VOLUME)


def _series(closes: Sequence[Decimal], last: Bar) -> dict[int, Bar]:
    """Sessions 1-249 from `closes`, then `last` on `d`."""
    series = {n: _bar(close) for n, close in enumerate(closes)}
    assert len(series) == CUTOFF_INDEX
    series[CUTOFF_INDEX] = last
    return series


def _flat(last: Bar) -> dict[int, Bar]:
    return _series([Decimal(100)] * CUTOFF_INDEX, last)


def _same(series: dict[int, Bar]) -> dict[str, dict[int, Bar]]:
    return {basis: series for basis in BASES}


def build_instruments() -> tuple[InstrumentSpec, ...]:
    flat = {n: _bar(Decimal(100)) for n in range(CUTOFF_INDEX + 1)}
    index = {n: _bar(Decimal(400 + n)) for n in range(CUTOFF_INDEX + 1)}
    volatility = {
        n: Bar(Decimal("15.50"), Decimal("16.50"), Decimal("14.50"), Decimal("15.50"), 0)
        for n in range(CUTOFF_INDEX + 1)
    }
    lr_1 = Bar(Decimal("128.50"), Decimal(131), Decimal(128), Decimal(130), 3_000_000)
    lr_3 = Bar(Decimal(101), Decimal(106), Decimal("100.50"), Decimal(105), DAILY_VOLUME)
    rising = [Decimal(100 + n) for n in range(CUTOFF_INDEX)]
    stock = "sector T, nasdaq-100 member"
    return (
        InstrumentSpec(
            "BENCH",
            "BNCH",
            "etf",
            None,
            "Synthetic Benchmark Trust",
            "benchmark (the demo's instrument and identifier rows)",
            "flat: C = 100",
            _same(flat),
        ),
        InstrumentSpec(
            "PROXY-T",
            "PROXY-T",
            "etf",
            None,
            "Synthetic Sector T Proxy Trust",
            "proxy of sector T",
            "flat: C = 100",
            _same(flat),
        ),
        InstrumentSpec(
            "MKT-IDX",
            "MKT-IDX",
            "etf",
            None,
            "Synthetic Market Index Trust",
            "the market gate's index: close 649 above its EMA50 624.50",
            "linear: C = 400 + i",
            _same(index),
        ),
        InstrumentSpec(
            "MKT-VOL",
            "MKT-VOL",
            "etf",
            None,
            "Synthetic Market Volatility Index",
            "the market gate's volatility index: close 15.50 below 17; ready 16 min after a close",
            "flat: C = 15.50, volume 0",
            _same(volatility),
        ),
        InstrumentSpec(
            "LR-1",
            "LR-1",
            "common_stock",
            SECTOR,
            "Synthetic Leader One Inc.",
            f"{stock}: R60 0.30, the first watchlist row; reclaimed on 2026-08-14",
            "flat 100, then O 128.50 H 131 L 128 C 130 on 3,000,000",
            _same(_flat(lr_1)),
        ),
        InstrumentSpec(
            "LR-2",
            "LR-2",
            "common_stock",
            SECTOR,
            "Synthetic Leader Two Inc.",
            f"{stock}: R60 0.10, position 2, fails the EMA50 leg",
            "linear: C = 100 + i to 348, then 317.90",
            _same(_series(rising, _bar(Decimal("317.90")))),
        ),
        InstrumentSpec(
            "LR-3",
            "LR-3",
            "common_stock",
            SECTOR,
            "Synthetic Leader Three Inc.",
            f"{stock}: R60 0.05, the second watchlist row; expires on 2026-08-14",
            "flat 100, then O 101 H 106 L 100.50 C 105",
            _same(_flat(lr_3)),
        ),
        InstrumentSpec(
            "LR-4",
            "LR-4",
            "common_stock",
            SECTOR,
            "Synthetic Leader Four Inc.",
            f"{stock}: R60 0.04, position 4, below the cut of 3",
            "flat 100, then 104",
            _same(_flat(_bar(Decimal(104)))),
        ),
        InstrumentSpec(
            "LR-5",
            "LR-5",
            "common_stock",
            SECTOR,
            "Synthetic Leader Five Inc.",
            f"{stock}: R60 0.02, position 5, below the cut of 3",
            "flat 100, then 102",
            _same(_flat(_bar(Decimal(102)))),
        ),
        InstrumentSpec(
            "LR-X",
            "LR-X",
            "common_stock",
            SECTOR,
            "Synthetic Leader X Inc.",
            "sector T, no nasdaq-100 binding: R60 0.50, outside the universe",
            "flat 100, then 150",
            _same(_flat(_bar(Decimal(150)))),
        ),
    )


# --- Minutes of the reclaim session: every minute of an interval alike, O = C ------------------

# (high, low, close, shares a minute) per 30-minute interval
LR_1_INTERVALS: Final = (
    ("131.70", "131.30", "131.50", 1_000),
    ("130.80", "130.20", "130.50", 2_000),
    *(("131.60", "131.20", "131.40", 1_000),) * 11,
)
LR_3_INTERVALS: Final = (("105.20", "104.80", "105.00", 1_000),) * 13
# the first minute of LR-1's interval 4 (15:00Z), after the trigger: its low is 129.00
LR_1_DIP: Final = {90: "129.00"}


def minute_rows(
    instrument_id: str,
    session: Session,
    intervals: Sequence[tuple[str, str, str, int]],
    dips: Mapping[int, str],
) -> list[list[str]]:
    rows: list[list[str]] = []
    for k in range(len(intervals) * 30):
        high, low, close, volume = intervals[k // 30]
        start = session.open_at + timedelta(minutes=k)
        price = Decimal(close)
        bar = Bar(price, Decimal(high), Decimal(dips.get(k, low)), price, volume)
        rows.append(bar_row(instrument_id, "1m", "raw", start, start + timedelta(minutes=1), bar))
    assert len(rows) == (session.close_at - session.open_at) // timedelta(minutes=1)
    return rows


# --- Text slice --------------------------------------------------------------------------------

NOTE_TEXT: Final = """# Note 0001: LR-1 after the 2026-08-13 close

LR-1 jumped from a flat 100 to 130 on about three times its usual volume.
Its high of 131 is the line: if a 30-minute close loses it and a later one
takes it back, I want the row with the pivot and the epsilon shown, not a
recommendation.
"""
CLAIM_PAYLOAD: Final = {
    "source_revision_id": "lr-note-0001-r1",
    "extraction_run_id": "xr-lr-0001",
    "raw_value_text": "about three times",
    "evidence_start": 84,
    "evidence_end": 101,
    "published_at": "2026-08-13T21:10:00-04:00",
    "received_at": "2026-08-13T21:12:00-04:00",
}
assert NOTE_TEXT[84:101] == "about three times"
NOTE_RECEIVED: Final = datetime(2026, 8, 14, 1, 12, tzinfo=UTC)
CLAIM_RECEIVED: Final = datetime(2026, 8, 14, 1, 13, tzinfo=UTC)


def generate(output: Path) -> None:
    """Write the whole dataset under `output`; identical parameters give identical bytes."""
    output.mkdir(parents=True, exist_ok=True)
    files: dict[str, bytes] = {}
    kinds: dict[str, InputKind] = {}
    receipts: dict[str, tuple[datetime, str]] = {}
    instruments = build_instruments()

    # Reference files, received the day before the first session.
    files["instruments/instruments.csv"] = csv_bytes(
        ("instrument_id", "instrument_type", "currency", "issuer_name"),
        [(s.instrument_id, s.instrument_type, "USD", s.issuer_name) for s in instruments],
    )
    kinds["instruments/instruments.csv"] = InputKind.INSTRUMENT_FILE
    files["instruments/identifier_history.csv"] = csv_bytes(
        (
            "instrument_id",
            "symbol",
            "exchange",
            "valid_from",
            "valid_to",
            "known_at",
            "source",
            "mapping_version",
        ),
        [
            (
                s.instrument_id,
                s.symbol,
                EXCHANGE,
                "2025-01-01T00:00:00Z",
                "",
                "2025-01-01T00:00:00-05:00",
                FEED,
                MAPPING_VERSION,
            )
            for s in instruments
        ],
    )
    kinds["instruments/identifier_history.csv"] = InputKind.IDENTIFIER_HISTORY_FILE
    files["instruments/sector_membership.csv"] = csv_bytes(
        (
            "instrument_id",
            "sector",
            "valid_from",
            "valid_to",
            "known_at",
            "source",
            "mapping_version",
        ),
        [
            (
                s.instrument_id,
                s.sector,
                "2025-01-01T00:00:00Z",
                "",
                "2025-01-01T00:00:00-05:00",
                FEED,
                MAPPING_VERSION,
            )
            for s in instruments
            if s.sector is not None
        ],
    )
    kinds["instruments/sector_membership.csv"] = InputKind.SECTOR_MEMBERSHIP_FILE
    files["instruments/index_membership.csv"] = csv_bytes(
        ("instrument_id", "index_id", "valid_from", "valid_to", "known_at", "source"),
        [
            (s.instrument_id, INDEX_ID, "2025-01-01T00:00:00Z", "", "2025-01-01T00:00:00Z", FEED)
            for s in instruments
            if s.instrument_id in INDEX_MEMBERS
        ],
    )
    kinds["instruments/index_membership.csv"] = InputKind.INDEX_MEMBERSHIP_FILE
    for name in list(kinds):
        receipts[name] = (
            REFERENCE_RECEIPT,
            "reference data as of the day before the first session",
        )

    # Daily files: sessions 1-250 per instrument and basis.
    for spec in instruments:
        received_after, ready_after = (
            (VOLATILITY_RECEIVED_AFTER_END, VOLATILITY_READY_AFTER_END)
            if spec.instrument_id == "MKT-VOL"
            else (RECEIVED_AFTER_END, READY_AFTER_END)
        )
        for basis in BASES:
            rows = [
                bar_row(
                    spec.instrument_id,
                    "1d",
                    basis,
                    LISTED[index].open_at,
                    LISTED[index].close_at,
                    spec.bases[basis][index],
                    received_at=LISTED[index].close_at + received_after,
                    ready_at=LISTED[index].close_at + ready_after,
                )
                for index in range(CUTOFF_INDEX + 1)
            ]
            name = f"bars/daily/{spec.instrument_id}.{basis}.csv"
            files[name] = csv_bytes(BAR_COLUMNS, rows)
            kinds[name] = InputKind.BAR_FILE
            receipts[name] = (
                LISTED[CUTOFF_INDEX].close_at + ready_after,
                f"daily bars of {spec.instrument_id} on the {basis} basis, sessions 2025-08-15 "
                "to 2026-08-13",
            )

    # Minute files of the two watchlist rows, raw basis.
    reclaim_session = LISTED[NEXT_INDEX]
    minutes = {
        "LR-1": minute_rows("LR-1", reclaim_session, LR_1_INTERVALS, LR_1_DIP),
        "LR-3": minute_rows("LR-3", reclaim_session, LR_3_INTERVALS, {}),
    }
    for instrument_id, minute_file in minutes.items():
        name = f"bars/minute/{instrument_id}.{reclaim_session.day.isoformat()}.csv"
        files[name] = csv_bytes(BAR_COLUMNS, minute_file)
        kinds[name] = InputKind.BAR_FILE
        receipts[name] = (
            reclaim_session.close_at + READY_AFTER_END,
            f"minute bars of {instrument_id} on the reclaim session 2026-08-14",
        )

    # Data-only files.
    files["sessions.csv"] = csv_bytes(
        ("session_date", "session_kind", "open_at", "close_at", "utc_offset"),
        [
            (
                s.day.isoformat(),
                s.kind,
                zulu(s.open_at),
                zulu(s.close_at),
                "-05:00" if FALL_BACK < s.day < SPRING_FORWARD else "-04:00",
            )
            for s in LISTED
        ],
    )
    files["corporate_actions.csv"] = csv_bytes(
        (
            "instrument_id",
            "action_type",
            "announced_date",
            "effective_date",
            "ratio",
            "amount",
            "currency",
            "known_at",
            "source",
        ),
        [
            (
                "LR-Z",
                "cash_dividend",
                "2026-07-15",
                "2026-07-30",
                "",
                "0.25",
                "USD",
                "2026-07-15T21:00:00Z",
                FEED,
            )
        ],
    )

    # Text slice.
    files["text/note-0001.md"] = NOTE_TEXT.encode("utf-8")
    kinds["text/note-0001.md"] = InputKind.NOTE
    receipts["text/note-0001.md"] = (NOTE_RECEIVED, "one owner note about LR-1; zero weight")
    files["text/note-0001.claim.json"] = (json.dumps(CLAIM_PAYLOAD, indent=2) + "\n").encode(
        "utf-8"
    )
    kinds["text/note-0001.claim.json"] = InputKind.CLAIM
    receipts["text/note-0001.claim.json"] = (
        CLAIM_RECEIVED,
        "one prepared raw-claim payload (extractor_type=fixture on the run, not in the payload)",
    )

    # Manifest.
    manifest = make_dataset_manifest(
        dataset_id=DATASET_ID,
        dataset_version=DATASET_VERSION,
        coverage_start=LISTED[0].day,
        coverage_end=LISTED[NEXT_INDEX].day,
        feed=FEED,
        instrument_ids=[s.instrument_id for s in instruments],
        inputs=[
            make_dataset_manifest_input(
                input_kind=kinds[name], input_ref=name, content_hash=sha256_hex(files[name])
            )
            for name in sorted(kinds)
        ],
        numeric_policy_version="decimal-v1",
        time_policy_version="utc-v1",
    )
    document: dict[str, object] = dict(dataset_manifest_document(manifest))
    document["manifest_hash"] = manifest.manifest_hash
    document["fixture"] = {
        "generator": {
            "script": "scripts/generate_leader_reclaim_fixtures.py",
            "version": GENERATOR_VERSION,
        },
        "bar_file_grammar": "fixture-csv-v1",
        "receipt_rule": {
            "received_after_interval_end_seconds": RECEIVED_AFTER_END // timedelta(seconds=1),
            "ready_after_interval_end_seconds": READY_AFTER_END // timedelta(seconds=1),
            "description": "Simulated live collection: every bar is received 5 s and ready 60 "
            "s after its interval end, except MKT-VOL's daily bars, received 905 s and ready "
            "960 s after the close (a VIX close is published about 16:15 ET); a raw object is "
            "received when its last row is ready. Nothing is backdated.",
        },
        "sessions_file": "sessions.csv",
        "corporate_actions_file": "corporate_actions.csv",
        "cutoff": {
            "session_date": LISTED[CUTOFF_INDEX].day.isoformat(),
            # after MKT-VOL's 20:16Z readiness on `d` (open point 4)
            "suggested_as_of": canonical_instant_text(
                LISTED[CUTOFF_INDEX].close_at + timedelta(minutes=20)
            ),
            "next_session_date": LISTED[NEXT_INDEX].day.isoformat(),
            "suggested_reclaim_as_of": canonical_instant_text(
                LISTED[NEXT_INDEX].close_at + timedelta(minutes=5)
            ),
        },
        "sectors": {SECTOR: {"proxy": "PROXY-T"}},
        "benchmark": "BENCH",
        "market_instruments": {"index": "MKT-IDX", "volatility": "MKT-VOL"},
        "instruments": {
            s.instrument_id: {
                "symbol": s.symbol,
                "instrument_type": s.instrument_type,
                "sector": s.sector,
                "role": s.role,
                "series": s.series,
            }
            for s in instruments
        },
        "inputs": {
            name: {
                "media_type": MEDIA_TYPES[kinds[name]],
                "received_at": canonical_instant_text(receipts[name][0]),
                "ready_at": canonical_instant_text(receipts[name][0]),
                "description": receipts[name][1],
            }
            for name in sorted(kinds)
        },
        "later_revisions": [],
        "data_only_files": [
            {
                "input_ref": "sessions.csv",
                "content_hash": sha256_hex(files["sessions.csv"]),
                "description": "The fixture's own session list (dates, kinds, UTC bounds); not "
                "loaded, calendars/nyse-v1.json reproduces it.",
            },
            {
                "input_ref": "corporate_actions.csv",
                "content_hash": sha256_hex(files["corporate_actions.csv"]),
                "description": "One cash dividend of LR-Z, an id outside the dataset: it moves "
                "no series, and a header-only file is refused.",
            },
        ],
        "text": {
            "source": {
                "source_id": "lr-owner-notes",
                "platform": "owner_note",
                "platform_user_id": "owner",
                "display_name": "Owner notes",
                "rights": {
                    "collection": True,
                    "model_transmission": False,
                    "storage": True,
                    "display": True,
                    "note": "Original note by the owner: collection, storage and display "
                    "permitted; no model transmission while no model is called (design 04, "
                    "step 1).",
                    "decided_at": canonical_instant_text(datetime(2026, 8, 14, 1, 0, tzinfo=UTC)),
                },
            },
            "content_revision": {
                "content_revision_id": "lr-note-0001-r1",
                "platform_content_id": "lr-note-0001",
                "language": "en",
                "published_at": canonical_instant_text(datetime(2026, 8, 14, 1, 10, tzinfo=UTC)),
                "edited_at": None,
                "received_at": canonical_instant_text(NOTE_RECEIVED),
                "ready_at": canonical_instant_text(NOTE_RECEIVED),
                "retention_until": None,
                "input_ref": "text/note-0001.md",
            },
            "extraction_run": {
                "extraction_run_id": "xr-lr-0001",
                "extractor_type": "fixture",
                "model_identity": None,
                "prompt_version": None,
                "schema_version": "urn:swing-trade:schema:extracted-raw-data:v1",
                "started_at": canonical_instant_text(CLAIM_RECEIVED),
                "finished_at": canonical_instant_text(CLAIM_RECEIVED),
                "claim_ref": "text/note-0001.claim.json",
            },
        },
    }
    files["manifest.json"] = (json.dumps(document, indent=2, sort_keys=True) + "\n").encode("utf-8")

    for name, data in files.items():
        path = output / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("fixtures/leader_reclaim"),
        help="target directory (default: fixtures/leader_reclaim)",
    )
    arguments = parser.parse_args()
    generate(arguments.output)
    print(f"wrote the leader_reclaim dataset under {arguments.output}")


if __name__ == "__main__":
    main()
