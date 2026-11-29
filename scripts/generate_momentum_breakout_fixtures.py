"""Generate the synthetic `momentum_breakout` dataset under `fixtures/momentum_breakout/`.

Decimal and int arithmetic only: no float, no clock, no zoneinfo, no network. The parameters below
are the hand design of `fixtures/momentum_breakout/README.md`; every expected value under
`tests/reference/` is derived from it by hand, never by running this script. The checked-in tree
must equal this script's output byte for byte (`tests/reference/test_momentum_breakout_fixture.py`).
The session list, the receipt rule and the synthetic row builder are the demo generator's,
imported unchanged, and the dataset writer (`swing.ingestion.dataset_writer`) writes the tree, so
the three datasets share one grammar.

Usage:
  uv run --frozen --offline python scripts/generate_momentum_breakout_fixtures.py [--output DIR]
"""

import argparse
import json
from collections.abc import Mapping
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
    bar_row,
)

from swing.calculation.contracts import make_source_record
from swing.calculation.types import InputKind
from swing.ingestion.dataset_writer import (
    BarFileContent,
    Cutoff,
    DataOnlyContent,
    DatasetContent,
    InputContent,
    InstrumentNote,
    ReceiptRule,
    TextSlice,
    write_dataset,
)
from swing.ingestion.market_data import (
    CORPORATE_ACTION_COLUMNS,
    IDENTIFIER_HISTORY_COLUMNS,
    INDEX_MEMBERSHIP_COLUMNS,
    INSTRUMENT_COLUMNS,
    SECTOR_MEMBERSHIP_COLUMNS,
    SESSION_COLUMNS,
    csv_bytes,
    instant_text,
)

GENERATOR_VERSION: Final = "momentum-breakout-fixtures-v1"
DATASET_ID: Final = "momentum_breakout"
DATASET_VERSION: Final = "1"
SCHEMA_DIR: Final = Path(__file__).resolve().parents[1] / "schemas"
SECTOR: Final = "T"
INDEX_ID: Final = "nasdaq-100"
# bound to INDEX_ID from 2025-01-01, open; MB-X, the eighth stock of sector T, has no binding
INDEX_MEMBERS: Final = ("MB-1", "MB-2", "MB-3", "MB-4", "MB-5", "MB-6", "MB-7")

# --- Sessions: the demo's whole hand list, 2025-08-15 .. 2026-08-28 -----------------------------
LISTED: Final = SESSIONS[:261]
CUTOFF_INDEX: Final = 259  # `d` = 2026-08-27, session 260
NEXT_INDEX: Final = 260  # 2026-08-28, listed for the expiry, no bar
assert len(LISTED) == 261
assert LISTED[CUTOFF_INDEX].day == date(2026, 8, 27)
assert LISTED[NEXT_INDEX].day == date(2026, 8, 28)
DAILY_VOLUME: Final = 1_000_000
REFERENCE_RECEIPT: Final = datetime(2025, 8, 14, 12, 0, tzinfo=UTC)

# --- The README's series S(X), by k = sessions back from `d` -------------------------------------
# (from k, to k, C, H, L), oldest first; the first row's C, H and L are X, X + 1 and X - 1
PLATEAU: Final = (49, 20, "130", "131", "129")
BASE_PARTS: Final = (
    (19, 15, "134", "136", "132"),
    (14, 10, "135", "136.50", "133.50"),
    (9, 5, "136", "137", "135"),
    (4, 0, "137.20", "137.50", "136.50"),
)


def series(
    level: int, changes: Mapping[int, tuple[str, str, str]] | None = None, gap: int | None = None
) -> dict[int, Bar]:
    """`S(X)` with X = `level`: O = C on 1,000,000 shares; `changes` replaces the (C, H, L) of
    the session `k` sessions back from `d`; `gap` leaves out the bar at that `k`."""
    x = Decimal(level)
    out: dict[int, Bar] = {}
    for index in range(CUTOFF_INDEX + 1):
        k = CUTOFF_INDEX - index
        close, high, low = x, x + 1, x - 1
        for first, last, close_text, high_text, low_text in (PLATEAU, *BASE_PARTS):
            if first >= k >= last:
                close, high, low = Decimal(close_text), Decimal(high_text), Decimal(low_text)
        if changes and k in changes:
            close, high, low = (Decimal(text) for text in changes[k])
        if k != gap:
            out[index] = Bar(close, high, low, close, DAILY_VOLUME)
    return out


def _same(bars: dict[int, Bar]) -> dict[str, dict[int, Bar]]:
    return {basis: bars for basis in BASES}


def build_instruments() -> tuple[InstrumentSpec, ...]:
    flat = {
        index: Bar(Decimal(100), Decimal(101), Decimal(99), Decimal(100), DAILY_VOLUME)
        for index in range(CUTOFF_INDEX + 1)
    }
    member = "sector T, nasdaq-100 member"
    part_3, part_4 = range(9, 4, -1), range(4, -1, -1)
    stocks = (
        ("MB-1", "One", f"{member}: every step passes, the second row", "S(100)", series(100)),
        ("MB-2", "Two", f"{member}: every step passes, the first row", "S(95)", series(95)),
        ("MB-3", "Three", f"{member}: the move 0.26 fails", "S(110)", series(110)),
        (
            "MB-4",
            "Four",
            f"{member}: base part 3's low 133 fails the higher lows",
            "S(100), part 3's L 133",
            series(100, {k: ("136", "137", "133") for k in part_3}),
        ),
        (
            "MB-5",
            "Five",
            f"{member}: the close 136 equals its SMA10",
            "S(100), part 4 C 136, H 136.50, L 135.50",
            series(100, {k: ("136", "136.50", "135.50") for k in part_4}),
        ),
        (
            "MB-6",
            "Six",
            f"{member}: the stop width 8.5/145 is above its ADR20",
            "S(100), k 19's H 145",
            series(100, {19: ("134", "145", "132")}),
        ),
        (
            "MB-7",
            "Seven",
            f"{member}: the move is unknown on a gap",
            "S(100), no bar at k 30 (2026-07-16)",
            series(100, gap=30),
        ),
    )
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
        *(
            InstrumentSpec(
                instrument_id,
                instrument_id,
                "common_stock",
                SECTOR,
                f"Synthetic Breakout {name} Inc.",
                role,
                shape,
                _same(bars),
            )
            for instrument_id, name, role, shape, bars in stocks
        ),
        InstrumentSpec(
            "MB-X",
            "MB-X",
            "common_stock",
            SECTOR,
            "Synthetic Breakout X Inc.",
            "sector T, no nasdaq-100 binding: outside the universe",
            "S(100)",
            _same(series(100)),
        ),
    )


# --- Text slice --------------------------------------------------------------------------------

NOTE_TEXT: Final = """# Note 0001: MB-1 before the 2026-08-27 session

MB-1 jumped in June and has moved sideways for about four weeks since,
each week's low above the one before. I want to see whether the scan
lists it and how it says so, not a recommendation.
"""
CLAIM_PAYLOAD: Final = {
    "source_revision_id": "mb-note-0001-r1",
    "extraction_run_id": "xr-mb-0001",
    "raw_value_text": "about four weeks",
    "evidence_start": 96,
    "evidence_end": 112,
    "published_at": "2026-08-27T08:00:00-04:00",
    "received_at": "2026-08-27T08:02:00-04:00",
}
assert NOTE_TEXT[96:112] == "about four weeks"
NOTE_RECEIVED: Final = datetime(2026, 8, 27, 12, 2, tzinfo=UTC)
CLAIM_RECEIVED: Final = datetime(2026, 8, 27, 12, 3, tzinfo=UTC)


def generate(output: Path) -> None:
    """Write the whole dataset under `output`; identical parameters give identical bytes."""
    instruments = build_instruments()

    # Reference files, received the day before the first session.
    reference = "reference data as of the day before the first session"
    inputs: list[BarFileContent | InputContent] = [
        InputContent(
            InputKind.INSTRUMENT_FILE,
            "instruments/instruments.csv",
            csv_bytes(
                INSTRUMENT_COLUMNS,
                [(s.instrument_id, s.instrument_type, "USD", s.issuer_name) for s in instruments],
            ),
            REFERENCE_RECEIPT,
            REFERENCE_RECEIPT,
            reference,
        ),
        InputContent(
            InputKind.IDENTIFIER_HISTORY_FILE,
            "instruments/identifier_history.csv",
            csv_bytes(
                IDENTIFIER_HISTORY_COLUMNS,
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
            ),
            REFERENCE_RECEIPT,
            REFERENCE_RECEIPT,
            reference,
        ),
        InputContent(
            InputKind.SECTOR_MEMBERSHIP_FILE,
            "instruments/sector_membership.csv",
            csv_bytes(
                SECTOR_MEMBERSHIP_COLUMNS,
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
            ),
            REFERENCE_RECEIPT,
            REFERENCE_RECEIPT,
            reference,
        ),
        InputContent(
            InputKind.INDEX_MEMBERSHIP_FILE,
            "instruments/index_membership.csv",
            csv_bytes(
                INDEX_MEMBERSHIP_COLUMNS,
                [
                    (
                        s.instrument_id,
                        INDEX_ID,
                        "2025-01-01T00:00:00Z",
                        "",
                        "2025-01-01T00:00:00Z",
                        FEED,
                    )
                    for s in instruments
                    if s.instrument_id in INDEX_MEMBERS
                ],
            ),
            REFERENCE_RECEIPT,
            REFERENCE_RECEIPT,
            reference,
        ),
    ]

    # Daily files: sessions 1-260 per instrument and basis, MB-7's gap left out.
    for spec in instruments:
        for basis in BASES:
            inputs.append(
                BarFileContent(
                    f"bars/daily/{spec.instrument_id}.{basis}.csv",
                    tuple(
                        bar_row(
                            spec.instrument_id,
                            "1d",
                            basis,
                            LISTED[index].open_at,
                            LISTED[index].close_at,
                            bar,
                            received_at=LISTED[index].close_at + RECEIVED_AFTER_END,
                            ready_at=LISTED[index].close_at + READY_AFTER_END,
                        )
                        for index, bar in sorted(spec.bases[basis].items())
                    ),
                    f"daily bars of {spec.instrument_id} on the {basis} basis, sessions "
                    "2025-08-15 to 2026-08-27",
                )
            )

    # Text slice.
    inputs.append(
        InputContent(
            InputKind.NOTE,
            "text/note-0001.md",
            NOTE_TEXT.encode("utf-8"),
            NOTE_RECEIVED,
            NOTE_RECEIVED,
            "one owner note about MB-1; zero weight",
        )
    )
    inputs.append(
        InputContent(
            InputKind.CLAIM,
            "text/note-0001.claim.json",
            (json.dumps(CLAIM_PAYLOAD, indent=2) + "\n").encode("utf-8"),
            CLAIM_RECEIVED,
            CLAIM_RECEIVED,
            "one prepared raw-claim payload (extractor_type=fixture on the run, not in the "
            "payload)",
        )
    )

    # Data-only files.
    sessions = DataOnlyContent(
        "sessions.csv",
        csv_bytes(
            SESSION_COLUMNS,
            [
                (
                    s.day.isoformat(),
                    s.kind,
                    instant_text(s.open_at),
                    instant_text(s.close_at),
                    "-05:00" if FALL_BACK < s.day < SPRING_FORWARD else "-04:00",
                )
                for s in LISTED
            ],
        ),
        "The fixture's own session list (dates, kinds, UTC bounds); not loaded, "
        "calendars/nyse-v1.json reproduces it.",
    )
    corporate_actions = DataOnlyContent(
        "corporate_actions.csv",
        csv_bytes(
            CORPORATE_ACTION_COLUMNS,
            [
                (
                    "MB-Z",
                    "cash_dividend",
                    "2026-07-29",
                    "2026-08-13",
                    "",
                    "0.25",
                    "USD",
                    "2026-07-29T21:00:00Z",
                    FEED,
                )
            ],
        ),
        "One cash dividend of MB-Z, an id outside the dataset: it moves no series, and a "
        "header-only file is refused.",
    )

    write_dataset(
        output,
        DatasetContent(
            dataset_id=DATASET_ID,
            dataset_version=DATASET_VERSION,
            feed=FEED,
            coverage_start=LISTED[0].day,
            coverage_end=LISTED[NEXT_INDEX].day,
            instrument_ids=tuple(s.instrument_id for s in instruments),
            inputs=tuple(inputs),
            sessions=sessions,
            corporate_actions=corporate_actions,
            other_data_only=(),
            later_revisions=(),
            generator_script="scripts/generate_momentum_breakout_fixtures.py",
            generator_version=GENERATOR_VERSION,
            receipt_rule=ReceiptRule(
                RECEIVED_AFTER_END // timedelta(seconds=1),
                READY_AFTER_END // timedelta(seconds=1),
                "Simulated live collection: every bar is received 5 s and ready 60 s after its "
                "interval end; a raw object is received when its last row is ready. Nothing is "
                "backdated.",
            ),
            cutoff=Cutoff(
                LISTED[CUTOFF_INDEX].day,
                LISTED[CUTOFF_INDEX].close_at + timedelta(minutes=5),
                LISTED[NEXT_INDEX].day,
                # required by the manifest; a run of this setup is daily-only and reads none
                LISTED[NEXT_INDEX].close_at + timedelta(minutes=5),
            ),
            sector_proxies={SECTOR: "PROXY-T"},
            benchmark="BENCH",
            index_instrument_id=None,
            volatility_instrument_id=None,
            instruments={
                s.instrument_id: InstrumentNote(
                    s.symbol, s.instrument_type, s.sector, s.role, s.series
                )
                for s in instruments
            },
            text=TextSlice(
                source=make_source_record(
                    source_id="mb-owner-notes",
                    platform="owner_note",
                    platform_user_id="owner",
                    display_name="Owner notes",
                    rights_collection=True,
                    rights_model_transmission=False,
                    rights_storage=True,
                    rights_display=True,
                    rights_note="Original note by the owner: collection, storage and display "
                    "permitted; no model transmission while no model is called (design 04, "
                    "step 1).",
                    rights_decided_at=datetime(2026, 8, 27, 11, 0, tzinfo=UTC),
                ),
                content_revision_id="mb-note-0001-r1",
                platform_content_id="mb-note-0001",
                language="en",
                published_at=datetime(2026, 8, 27, 12, 0, tzinfo=UTC),
                edited_at=None,
                received_at=NOTE_RECEIVED,
                ready_at=NOTE_RECEIVED,
                retention_until=None,
                extraction_run_id="xr-mb-0001",
                schema_version="urn:swing-trade:schema:extracted-raw-data:v1",
                started_at=CLAIM_RECEIVED,
                finished_at=CLAIM_RECEIVED,
            ),
        ),
        schema_dir=SCHEMA_DIR,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("fixtures/momentum_breakout"),
        help="target directory (default: fixtures/momentum_breakout)",
    )
    arguments = parser.parse_args()
    generate(arguments.output)
    print(f"wrote the momentum_breakout dataset under {arguments.output}")


if __name__ == "__main__":
    main()
