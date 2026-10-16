"""Independent references for the dataset writer (issue #46): the bar-row text, the derived
manifest fields, the write-time check and the placement.

Every expected byte is written by hand from the `fixture-csv-v1` grammar (`test_bar_csv_grammar.py`)
and the utc-v1 text rules; a content hash is `hashlib.sha256` over those hand bytes and the
manifest hash is `conftest.plain_manifest_hash` over a hand-built document, never
`make_dataset_manifest`.
"""

import hashlib
import json
import shutil
from dataclasses import fields, replace
from datetime import UTC, date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from conftest import FIXTURE_DIR, NoOffset, plain_manifest_hash

from swing.calculation.contracts import make_source_record
from swing.calculation.types import InputKind, PriceBasis, Timeframe
from swing.ingestion.dataset import (
    DataOnlyFile,
    FixtureRunDefaults,
    IngestionError,
    TextMetadata,
    check_dataset,
    load_manifest,
)
from swing.ingestion.dataset_writer import (
    BarFileContent,
    Cutoff,
    DataOnlyContent,
    DatasetContent,
    DatasetWriteError,
    InputContent,
    InstrumentNote,
    ReceiptRule,
    TextSlice,
    write_dataset,
)
from swing.ingestion.market_data import BarFileError, BarRow, bar_file_bytes

ROOT = Path(__file__).resolve().parents[2]
SCHEMA_DIR = ROOT / "schemas"

HEADER = (
    "instrument_id,timeframe,price_basis,interval_start,interval_end,open,high,low,close,"
    "volume,is_closed,provider_available_at,received_at,ready_at"
)
# The 2026-08-27 daily bar of SYN-W as a row and as the line it is written as.
ROW_1 = BarRow(
    instrument_id="SYN-W",
    timeframe=Timeframe.DAY,
    price_basis=PriceBasis.RAW,
    interval_start=datetime(2026, 8, 27, 13, 30, tzinfo=UTC),
    interval_end=datetime(2026, 8, 27, 20, 0, tzinfo=UTC),
    open=Decimal("100.00"),
    high=Decimal("101.50"),
    low=Decimal("99.25"),
    close=Decimal("101.00"),
    volume=12345,
    is_closed=True,
    provider_available_at=None,
    received_at=datetime(2026, 8, 27, 20, 0, 5, tzinfo=UTC),
    ready_at=datetime(2026, 8, 27, 20, 1, tzinfo=UTC),
)
LINE_1 = (
    "SYN-W,1d,raw,2026-08-27T13:30:00Z,2026-08-27T20:00:00Z,100.00,101.50,99.25,101.00,12345,"
    "true,,2026-08-27T20:00:05Z,2026-08-27T20:01:00Z"
)
EDT = timezone(timedelta(hours=-4))


def _file(*lines: str) -> bytes:
    return "".join(f"{line}\n" for line in (HEADER, *lines)).encode("utf-8")


def _line(**cells: str) -> str:
    """LINE_1 with the named cells replaced by hand-written text."""
    values = dict(zip(HEADER.split(","), LINE_1.split(","), strict=True))
    values.update(cells)
    return ",".join(values[name] for name in HEADER.split(","))


# --- item 2 and 3: the row text (`bar_file_bytes`) ------------------------------------------------


@pytest.mark.parametrize(
    ("changes", "cells"),
    [
        ({}, {}),
        (
            {"received_at": datetime(2026, 8, 27, 20, 0, 5, 123456, tzinfo=UTC)},
            {"received_at": "2026-08-27T20:00:05.123456Z"},
        ),
        (
            {"ready_at": datetime(2026, 8, 27, 20, 1, 0, 500000, tzinfo=UTC)},
            {"ready_at": "2026-08-27T20:01:00.500000Z"},
        ),
        (
            {"interval_start": datetime(2026, 8, 27, 9, 30, tzinfo=EDT)},
            {"interval_start": "2026-08-27T13:30:00Z"},
        ),
        (
            {"provider_available_at": datetime(2026, 8, 27, 20, 0, 1, tzinfo=UTC)},
            {"provider_available_at": "2026-08-27T20:00:01Z"},
        ),
        ({"close": Decimal("188")}, {"close": "188"}),
        ({"close": Decimal("188.00")}, {"close": "188.00"}),
        ({"close": Decimal("187.4312")}, {"close": "187.4312"}),
        ({"close": 187}, {"close": "187"}),
        ({"is_closed": False}, {"is_closed": "false"}),
    ],
    ids=[
        "whole-seconds",
        "microseconds",
        "half-second",
        "offset-in-utc",
        "provider-time",
        "188",
        "188.00",
        "187.4312",
        "int-187",
        "open-bar",
    ],
)
def test_a_row_is_written_in_the_grammar_the_parser_reads(
    changes: dict[str, Any], cells: dict[str, str]
) -> None:
    assert bar_file_bytes([replace(ROW_1, **changes)]) == _file(_line(**cells))


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        (
            {"received_at": datetime(2026, 8, 27, 20, 0, 5)},  # noqa: DTZ001
            r"^row 2: received_at: utc-v1 rejects",
        ),
        (
            {"interval_start": datetime(2026, 8, 27, 13, 30, tzinfo=NoOffset())},
            r"^row 2: interval_start: utc-v1 rejects",
        ),
        ({"interval_start": date(2026, 8, 27)}, r"^row 2: interval_start must be a datetime"),
        ({"ready_at": "2026-08-27T20:01:00Z"}, r"^row 2: ready_at must be a datetime"),
        ({"is_closed": "false"}, r"^row 2: is_closed must be a bool"),
        ({"close": 101.0}, r"^row 2: close "),
        ({"close": True}, r"^row 2: close "),
        ({"close": Decimal("101.000000001")}, r"^row 2: close "),
        ({"close": Decimal("-101.00")}, r"^row 2: close "),
        ({"volume": True}, r"^row 2: volume "),
        ({"volume": -1}, r"^row 2: volume "),
    ],
    ids=[
        "naive",
        "no-offset",
        "date-not-datetime",
        "text-instant",
        "text-flag",
        "float",
        "bool-price",
        "ninth-decimal",
        "negative-price",
        "bool-volume",
        "negative-volume",
    ],
)
def test_a_row_outside_the_grammar_is_refused_naming_its_row(
    changes: dict[str, Any], message: str
) -> None:
    with pytest.raises(BarFileError, match=message):
        bar_file_bytes([replace(ROW_1, **changes)])


def test_rows_are_numbered_as_the_parser_numbers_them() -> None:
    later = ROW_1.interval_start + timedelta(days=1)
    second = replace(ROW_1, interval_start=later, close=1.5)  # type: ignore[arg-type]
    with pytest.raises(BarFileError, match=r"^row 3: close "):
        bar_file_bytes([ROW_1, second])


def test_a_bar_rows_fields_are_the_header_in_order() -> None:
    assert [field.name for field in fields(BarRow)] == HEADER.split(",")


# --- item 8: `check_dataset`, offline -----------------------------------------------------------

# The demo's SYN-A1 raw row 2 is session 0 of its README series (close_0 40.00, step 0.25,
# a = 1.00): 39.75, 41.00, 39.00, 40.00; `4e1` is the close the parser refuses.
SYN_A1_REF = "bars/daily/SYN-A1.raw.csv"
SYN_A1_ROW = b"2025-08-15T20:00:00Z,39.75,41.00,39.00,40.00,1000000,"
SYN_A1_BROKEN_ROW = b"2025-08-15T20:00:00Z,39.75,41.00,39.00,4e1,1000000,"
# The hash the shipped manifest records for that file, read with the plain json module.
SYN_A1_RECORDED_HASH = next(
    item["content_hash"]
    for item in json.loads((FIXTURE_DIR / "manifest.json").read_bytes())["inputs"]
    if item["input_ref"] == SYN_A1_REF
)
CLAIM_FIXTURE_REF = "text/note-0001.claim.json"


def _demo_copy_with_broken_syn_a1(tmp_path: Path) -> tuple[Path, bytes]:
    """A copy of the demo tree with SYN-A1's row 2 close as `4e1`; the manifest as shipped."""
    copy = tmp_path / "demo"
    shutil.copytree(FIXTURE_DIR, copy)
    shipped = (copy / SYN_A1_REF).read_bytes()
    assert shipped.count(SYN_A1_ROW) == 1
    broken = shipped.replace(SYN_A1_ROW, SYN_A1_BROKEN_ROW)
    (copy / SYN_A1_REF).write_bytes(broken)
    return copy, broken


def _rehashed(loaded: Any, ref: str, data: bytes) -> Any:
    """`loaded` with one input's recorded hash replaced by the hash of `data`."""
    inputs = tuple(
        replace(item, content_hash=hashlib.sha256(data).hexdigest())
        if item.input_ref == ref
        else item
        for item in loaded.manifest.inputs
    )
    return replace(loaded, manifest=replace(loaded.manifest, inputs=inputs))


def test_check_dataset_refuses_offline_a_bar_file_the_parser_refuses(tmp_path: Path) -> None:
    """Only the broken input's hash is updated, so the hash check passes and the parse step must
    refuse the row."""
    copy, broken = _demo_copy_with_broken_syn_a1(tmp_path)
    loaded = load_manifest(copy / "manifest.json", schema_dir=SCHEMA_DIR)
    with pytest.raises(
        IngestionError,
        match=r"^bars/daily/SYN-A1\.raw\.csv: BarFileError: row 2: close must be plain decimal",
    ):
        check_dataset(_rehashed(loaded, SYN_A1_REF, broken), schema_dir=SCHEMA_DIR)


def test_check_dataset_refuses_offline_a_file_whose_bytes_differ_from_the_manifest(
    tmp_path: Path,
) -> None:
    """The same broken file under the manifest as shipped: the hash check refuses the input, naming
    both hashes, before any parse step runs."""
    copy, broken = _demo_copy_with_broken_syn_a1(tmp_path)
    loaded = load_manifest(copy / "manifest.json", schema_dir=SCHEMA_DIR)
    with pytest.raises(
        IngestionError,
        match=(
            rf"^bars/daily/SYN-A1\.raw\.csv: the file hashes to {_sha(broken)}, the manifest "
            rf"records {SYN_A1_RECORDED_HASH}; nothing was written$"
        ),
    ):
        check_dataset(loaded, schema_dir=SCHEMA_DIR)


def test_check_dataset_refuses_offline_a_claim_bound_to_another_run(tmp_path: Path) -> None:
    """The shipped claim names the fixture run `xr-fixture-0001`; bound to `xr-fixture-0002` and
    rehashed, the hash check passes and the claim's parse step must refuse the binding."""
    copy = tmp_path / "demo"
    shutil.copytree(FIXTURE_DIR, copy)
    loaded = load_manifest(copy / "manifest.json", schema_dir=SCHEMA_DIR)
    shipped = (copy / CLAIM_FIXTURE_REF).read_bytes()
    assert shipped.count(b'"xr-fixture-0001"') == 1
    rebound = shipped.replace(b'"xr-fixture-0001"', b'"xr-fixture-0002"')
    (copy / CLAIM_FIXTURE_REF).write_bytes(rebound)
    with pytest.raises(
        IngestionError,
        match=(
            r"^text/note-0001\.claim\.json: ClaimValidationError: extraction_run_id "
            r"'xr-fixture-0002' is not the fixture run 'xr-fixture-0001'$"
        ),
    ):
        check_dataset(_rehashed(loaded, CLAIM_FIXTURE_REF, rebound), schema_dir=SCHEMA_DIR)


# --- the small dataset of items 1, 4-7 ---------------------------------------------------------

ROW_2 = BarRow(
    instrument_id="SYN-W",
    timeframe=Timeframe.DAY,
    price_basis=PriceBasis.RAW,
    interval_start=datetime(2026, 8, 28, 13, 30, tzinfo=UTC),
    interval_end=datetime(2026, 8, 28, 20, 0, tzinfo=UTC),
    open=101,
    high=Decimal("102.5"),
    low=Decimal("100.75"),
    close=Decimal("102.25"),
    volume=23456,
    is_closed=True,
    provider_available_at=None,
    received_at=datetime(2026, 8, 28, 20, 0, 5, tzinfo=UTC),
    ready_at=datetime(2026, 8, 28, 20, 1, 0, 500000, tzinfo=UTC),
)
LINE_2 = (
    "SYN-W,1d,raw,2026-08-28T13:30:00Z,2026-08-28T20:00:00Z,101,102.5,100.75,102.25,23456,true,,"
    "2026-08-28T20:00:05Z,2026-08-28T20:01:00.500000Z"
)
CORRECTION_SEEN = datetime(2026, 8, 28, 6, 0, tzinfo=UTC)
CORRECTED = replace(
    ROW_1, close=Decimal("101.10"), received_at=CORRECTION_SEEN, ready_at=CORRECTION_SEEN
)
BAR_REF = "bars/daily/SYN-W.raw.csv"
CORRECTION_REF = "corrections/SYN-W.2026-08-27.csv"
NOTE_REF = "text/note-w.md"
CLAIM_REF = "text/note-w.claim.json"
BAR_BYTES = _file(LINE_1, LINE_2)
CORRECTION_BYTES = _file(
    _line(close="101.10", received_at="2026-08-28T06:00:00Z", ready_at="2026-08-28T06:00:00Z")
)
INSTRUMENTS = (
    b"instrument_id,instrument_type,currency,issuer_name\n"
    b"SYN-W,common_stock,USD,Whiskey Synthetic Inc.\n"
)
IDENTIFIERS = (
    b"instrument_id,symbol,exchange,valid_from,valid_to,known_at,source,mapping_version\n"
    b"SYN-W,WHSK,SYNX,2025-01-01T00:00:00Z,,2025-01-01T00:00:00Z,fixture,fixture-v1\n"
)
SECTORS = (
    b"instrument_id,sector,valid_from,valid_to,known_at,source,mapping_version\n"
    b"SYN-W,SYN-A,2025-01-01T00:00:00Z,,2025-01-01T00:00:00Z,fixture,fixture-v1\n"
)
SESSIONS = (
    b"session_date,session_kind,open_at,close_at,utc_offset\n"
    b"2026-08-27,regular,2026-08-27T13:30:00Z,2026-08-27T20:00:00Z,-04:00\n"
    b"2026-08-28,regular,2026-08-28T13:30:00Z,2026-08-28T20:00:00Z,-04:00\n"
)
CORPORATE_HEADER = (
    b"instrument_id,action_type,announced_date,effective_date,ratio,amount,currency,known_at,"
    b"source\n"
)
CORPORATE_ACTIONS = (
    CORPORATE_HEADER + b"SYN-W,cash_dividend,2026-08-20,2026-08-26,,0.10,USD,2026-08-20T21:00:00Z,"
    b"fixture\n"
)
RESPONSES = b"sha256,url_path,x_request_id\n" + b"0" * 64 + b",/v2/stocks/bars,req-1\n"
NOTE = "# Note W\n\nSYN-W held 101 on light volume.\n"
assert NOTE[28:40] == "light volume"
CLAIM = (
    b'{\n  "source_revision_id": "note-w-r1",\n  "extraction_run_id": "xr-w-1",\n'
    b'  "raw_value_text": "light volume",\n  "evidence_start": 28,\n  "evidence_end": 40,\n'
    b'  "published_at": "2026-08-27T21:10:00-04:00",\n'
    b'  "received_at": "2026-08-27T21:12:00-04:00"\n}\n'
)
REFERENCE_SEEN = datetime(2026, 8, 26, 12, 0, tzinfo=UTC)
NOTE_SEEN = datetime(2026, 8, 28, 1, 12, tzinfo=UTC)
CLAIM_SEEN = datetime(2026, 8, 28, 1, 13, tzinfo=UTC)
SCHEMA_VERSION = "urn:swing-trade:schema:extracted-raw-data:v1"
SOURCE = make_source_record(
    source_id="owner-notes",
    platform="owner_note",
    platform_user_id="owner",
    display_name="Owner notes",
    rights_collection=True,
    rights_model_transmission=False,
    rights_storage=True,
    rights_display=True,
    rights_note="The owner's own note: collection, storage and display permitted.",
    rights_decided_at=datetime(2026, 8, 28, 1, 0, tzinfo=UTC),
)
REFERENCE_INPUTS = (
    InputContent(
        InputKind.INSTRUMENT_FILE,
        "instruments/instruments.csv",
        INSTRUMENTS,
        REFERENCE_SEEN,
        REFERENCE_SEEN,
        "the instrument",
    ),
    InputContent(
        InputKind.IDENTIFIER_HISTORY_FILE,
        "instruments/identifier_history.csv",
        IDENTIFIERS,
        REFERENCE_SEEN,
        REFERENCE_SEEN,
        "its symbol",
    ),
    InputContent(
        InputKind.SECTOR_MEMBERSHIP_FILE,
        "instruments/sector_membership.csv",
        SECTORS,
        REFERENCE_SEEN,
        REFERENCE_SEEN,
        "its sector",
    ),
)
BAR_INPUT = BarFileContent(BAR_REF, (ROW_1, ROW_2), "two daily bars of SYN-W")
TEXT_INPUTS = (
    InputContent(InputKind.NOTE, NOTE_REF, NOTE.encode("utf-8"), NOTE_SEEN, NOTE_SEEN, "a note"),
    InputContent(InputKind.CLAIM, CLAIM_REF, CLAIM, CLAIM_SEEN, CLAIM_SEEN, "its claim"),
)
CONTENT = DatasetContent(
    dataset_id="writer-test",
    dataset_version="1",
    feed="fixture",
    coverage_start=date(2026, 8, 27),
    coverage_end=date(2026, 8, 28),
    instrument_ids=("SYN-W",),
    inputs=(*REFERENCE_INPUTS, BAR_INPUT, *TEXT_INPUTS),
    sessions=DataOnlyContent("sessions.csv", SESSIONS, "the two sessions"),
    corporate_actions=DataOnlyContent("corporate_actions.csv", CORPORATE_ACTIONS, "one dividend"),
    other_data_only=(DataOnlyContent("responses.csv", RESPONSES, "the response list"),),
    later_revisions=(BarFileContent(CORRECTION_REF, (CORRECTED,), "a later correction"),),
    generator_script="tests/reference/test_dataset_writer.py",
    generator_version="writer-test-v1",
    receipt_rule=ReceiptRule(5, 60, "received 5 s and ready 60 s after the interval end"),
    cutoff=Cutoff(
        date(2026, 8, 27),
        datetime(2026, 8, 27, 20, 5, tzinfo=UTC),
        date(2026, 8, 28),
        datetime(2026, 8, 28, 20, 5, tzinfo=UTC),
    ),
    sector_proxies={"SYN-A": "SYN-W"},
    benchmark="SYN-W",
    index_instrument_id=None,
    volatility_instrument_id=None,
    instruments={
        "SYN-W": InstrumentNote("WHSK", "common_stock", "SYN-A", "the only stock", "two bars")
    },
    text=TextSlice(
        source=SOURCE,
        content_revision_id="note-w-r1",
        platform_content_id="note-w",
        language="en",
        published_at=datetime(2026, 8, 28, 1, 10, tzinfo=UTC),
        edited_at=None,
        received_at=NOTE_SEEN,
        ready_at=NOTE_SEEN,
        retention_until=None,
        extraction_run_id="xr-w-1",
        schema_version=SCHEMA_VERSION,
        started_at=CLAIM_SEEN,
        finished_at=CLAIM_SEEN,
    ),
)
WRITTEN = {
    "bars/daily/SYN-W.raw.csv",
    "corporate_actions.csv",
    "corrections/SYN-W.2026-08-27.csv",
    "instruments/identifier_history.csv",
    "instruments/instruments.csv",
    "instruments/sector_membership.csv",
    "manifest.json",
    "responses.csv",
    "sessions.csv",
    "text/note-w.claim.json",
    "text/note-w.md",
}


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


# The hashed fields by hand, the inputs in the contract's order: kind, then reference.
HASHED: dict[str, Any] = {
    "coverage_end": "2026-08-28",
    "coverage_start": "2026-08-27",
    "dataset_id": "writer-test",
    "dataset_version": "1",
    "feed": "fixture",
    "inputs": [
        {"input_kind": "bar_file", "input_ref": BAR_REF, "content_hash": _sha(BAR_BYTES)},
        {"input_kind": "claim", "input_ref": CLAIM_REF, "content_hash": _sha(CLAIM)},
        {
            "input_kind": "identifier_history_file",
            "input_ref": "instruments/identifier_history.csv",
            "content_hash": _sha(IDENTIFIERS),
        },
        {
            "input_kind": "instrument_file",
            "input_ref": "instruments/instruments.csv",
            "content_hash": _sha(INSTRUMENTS),
        },
        {"input_kind": "note", "input_ref": NOTE_REF, "content_hash": _sha(NOTE.encode())},
        {
            "input_kind": "sector_membership_file",
            "input_ref": "instruments/sector_membership.csv",
            "content_hash": _sha(SECTORS),
        },
    ],
    "instrument_ids": ["SYN-W"],
    "numeric_policy_version": "decimal-v1",
    "time_policy_version": "utc-v1",
}


def _files(root: Path) -> set[str]:
    return {str(path.relative_to(root)) for path in root.rglob("*") if path.is_file()}


def _document(root: Path) -> dict[str, Any]:
    document: dict[str, Any] = json.loads((root / "manifest.json").read_bytes())
    return document


# --- item 1: the bytes and the independent manifest hash ----------------------------------------


def test_a_small_dataset_is_written_as_the_hand_bytes_under_the_independent_hash(
    tmp_path: Path,
) -> None:
    target = tmp_path / "ds"
    write_dataset(target, CONTENT, schema_dir=SCHEMA_DIR)
    given = {
        "instruments/instruments.csv": INSTRUMENTS,
        "instruments/identifier_history.csv": IDENTIFIERS,
        "instruments/sector_membership.csv": SECTORS,
        NOTE_REF: NOTE.encode("utf-8"),
        CLAIM_REF: CLAIM,
        "sessions.csv": SESSIONS,
        "corporate_actions.csv": CORPORATE_ACTIONS,
        "responses.csv": RESPONSES,
    }
    assert {ref: (target / ref).read_bytes() for ref in given} == given
    assert (target / BAR_REF).read_bytes() == BAR_BYTES
    assert (target / CORRECTION_REF).read_bytes() == CORRECTION_BYTES
    document = _document(target)
    assert {name: document[name] for name in HASHED} == HASHED
    assert document["manifest_hash"] == plain_manifest_hash(HASHED)
    text = (target / "manifest.json").read_bytes()
    assert text.startswith(
        b'{\n  "coverage_end": "2026-08-28",\n  "coverage_start": "2026-08-27",\n'
    )
    assert text.endswith(b"\n}\n")


# --- item 4: receipts ---------------------------------------------------------------------------


def test_a_bar_files_receipt_is_its_latest_rows_ready_at_whatever_the_row_order(
    tmp_path: Path,
) -> None:
    target = tmp_path / "ds"
    reversed_bars = replace(BAR_INPUT, rows=(ROW_2, ROW_1))
    content = replace(CONTENT, inputs=(*REFERENCE_INPUTS, reversed_bars, *TEXT_INPUTS))
    write_dataset(target, content, schema_dir=SCHEMA_DIR)
    assert (target / BAR_REF).read_bytes() == _file(LINE_2, LINE_1)
    assert _document(target)["fixture"]["inputs"][BAR_REF] == {
        "media_type": "text/csv",
        "received_at": "2026-08-28T20:01:00.500000Z",
        "ready_at": "2026-08-28T20:01:00.500000Z",
        "description": "two daily bars of SYN-W",
    }


# --- item 5: the derived fields -----------------------------------------------------------------


def test_the_writer_derives_media_types_hashes_receipts_and_the_four_references(
    tmp_path: Path,
) -> None:
    target = tmp_path / "ds"
    write_dataset(target, CONTENT, schema_dir=SCHEMA_DIR)
    fixture = _document(target)["fixture"]

    def receipt(media_type: str, instant: str, description: str) -> dict[str, str]:
        return {
            "media_type": media_type,
            "received_at": instant,
            "ready_at": instant,
            "description": description,
        }

    reference = "2026-08-26T12:00:00.000000Z"
    assert fixture["inputs"] == {
        "instruments/instruments.csv": receipt("text/csv", reference, "the instrument"),
        "instruments/identifier_history.csv": receipt("text/csv", reference, "its symbol"),
        "instruments/sector_membership.csv": receipt("text/csv", reference, "its sector"),
        BAR_REF: receipt("text/csv", "2026-08-28T20:01:00.500000Z", "two daily bars of SYN-W"),
        NOTE_REF: receipt("text/markdown", "2026-08-28T01:12:00.000000Z", "a note"),
        CLAIM_REF: receipt("application/json", "2026-08-28T01:13:00.000000Z", "its claim"),
    }
    assert fixture["later_revisions"] == [
        {
            "input_kind": "bar_file",
            "input_ref": CORRECTION_REF,
            "content_hash": _sha(CORRECTION_BYTES),
            "received_at": "2026-08-28T06:00:00.000000Z",
            "ready_at": "2026-08-28T06:00:00.000000Z",
            "description": "a later correction",
        }
    ]
    assert fixture["data_only_files"] == [
        {
            "input_ref": "sessions.csv",
            "content_hash": _sha(SESSIONS),
            "description": "the two sessions",
        },
        {
            "input_ref": "corporate_actions.csv",
            "content_hash": _sha(CORPORATE_ACTIONS),
            "description": "one dividend",
        },
        {
            "input_ref": "responses.csv",
            "content_hash": _sha(RESPONSES),
            "description": "the response list",
        },
    ]
    assert fixture["sessions_file"] == "sessions.csv"
    assert fixture["corporate_actions_file"] == "corporate_actions.csv"
    assert fixture["bar_file_grammar"] == "fixture-csv-v1"
    assert fixture["text"]["content_revision"]["input_ref"] == NOTE_REF
    assert fixture["text"]["extraction_run"] == {
        "extraction_run_id": "xr-w-1",
        "extractor_type": "fixture",
        "model_identity": None,
        "prompt_version": None,
        "schema_version": SCHEMA_VERSION,
        "started_at": "2026-08-28T01:13:00.000000Z",
        "finished_at": "2026-08-28T01:13:00.000000Z",
        "claim_ref": CLAIM_REF,
    }
    assert "market_instruments" not in fixture


# A bar file given as bytes whose receipt is after every row's: the reader would accept it, so
# only the writer's own rule (a bar file's receipt comes from its rows) can refuse it.
LATE = datetime(2026, 8, 29, tzinfo=UTC)
BAR_AS_BYTES = InputContent(InputKind.BAR_FILE, BAR_REF, BAR_BYTES, LATE, LATE, "bytes")


@pytest.mark.parametrize(
    ("inputs", "message"),
    [
        (
            (*REFERENCE_INPUTS, BAR_INPUT, TEXT_INPUTS[0]),
            r"^manifest\.json: fixture\.text binds exactly one claim input, not 0$",
        ),
        (
            (
                *REFERENCE_INPUTS,
                BAR_INPUT,
                *TEXT_INPUTS,
                replace(TEXT_INPUTS[0], ref="text/two.md"),
            ),
            r"^manifest\.json: fixture\.text binds exactly one note input, not 2$",
        ),
        (
            (*REFERENCE_INPUTS, BAR_AS_BYTES, *TEXT_INPUTS),
            r"^bars/daily/SYN-W\.raw\.csv: a bar file is given as rows",
        ),
    ],
    ids=["no-claim", "two-notes", "bar-file-as-bytes"],
)
def test_inputs_the_writer_cannot_derive_from_are_refused(
    tmp_path: Path, inputs: tuple[BarFileContent | InputContent, ...], message: str
) -> None:
    with pytest.raises(DatasetWriteError, match=message):
        write_dataset(tmp_path / "ds", replace(CONTENT, inputs=inputs), schema_dir=SCHEMA_DIR)
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        (
            {"ready_at": NOTE_SEEN - timedelta(minutes=1)},
            r"^text/note-w\.md: ContractError: ready_at must not precede received_at$",
        ),
        (
            {"finished_at": CLAIM_SEEN - timedelta(minutes=1)},
            r"^text/note-w\.claim\.json: ContractError: finished_at must not precede started_at$",
        ),
    ],
    ids=["ready-before-received", "finished-before-started"],
)
def test_a_text_slice_ingest_would_refuse_is_refused_before_anything_is_written(
    tmp_path: Path, changes: dict[str, Any], message: str
) -> None:
    text = replace(CONTENT.text, **changes)
    with pytest.raises(DatasetWriteError, match=message):
        write_dataset(tmp_path / "ds", replace(CONTENT, text=text), schema_dir=SCHEMA_DIR)
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize(
    ("ref", "message"),
    [
        ("sessions.csv", r"^sessions\.csv: the dataset names this file twice$"),
        ("manifest.json", r"^manifest\.json: the dataset names this file twice$"),
        ("bars", r"^bars/daily/SYN-W\.raw\.csv: bars is a file of the dataset, not a directory$"),
    ],
    ids=["twice", "the-manifest", "file-and-directory"],
)
def test_a_reference_named_twice_or_as_a_directory_is_refused(
    tmp_path: Path, ref: str, message: str
) -> None:
    clash = DataOnlyContent(ref, RESPONSES, "a clashing file")
    with pytest.raises(DatasetWriteError, match=message):
        write_dataset(
            tmp_path / "ds", replace(CONTENT, other_data_only=(clash,)), schema_dir=SCHEMA_DIR
        )
    assert list(tmp_path.iterdir()) == []


# --- item 6: placement --------------------------------------------------------------------------


def test_a_new_target_appears_complete_under_a_created_parent(tmp_path: Path) -> None:
    target = tmp_path / "parent" / "ds"
    write_dataset(target, CONTENT, schema_dir=SCHEMA_DIR)
    assert _files(target) == WRITTEN
    assert [path.name for path in target.parent.iterdir()] == ["ds"]


def test_a_failing_check_leaves_neither_target_nor_temporary_directory(tmp_path: Path) -> None:
    header_only = replace(CONTENT.corporate_actions, data=CORPORATE_HEADER)
    with pytest.raises(DatasetWriteError, match=r"corporate_actions\.csv: .*header and no rows"):
        write_dataset(
            tmp_path / "ds", replace(CONTENT, corporate_actions=header_only), schema_dir=SCHEMA_DIR
        )
    assert list(tmp_path.iterdir()) == []


def test_a_refused_row_names_its_file_and_row_and_leaves_nothing(tmp_path: Path) -> None:
    float_close = replace(ROW_2, close=102.25)  # type: ignore[arg-type]
    bars = replace(BAR_INPUT, rows=(ROW_1, float_close))
    with pytest.raises(DatasetWriteError, match=r"^bars/daily/SYN-W\.raw\.csv: row 3: close "):
        write_dataset(
            tmp_path / "ds",
            replace(CONTENT, inputs=(*REFERENCE_INPUTS, bars, *TEXT_INPUTS)),
            schema_dir=SCHEMA_DIR,
        )
    assert list(tmp_path.iterdir()) == []


def test_a_reference_outside_the_directory_is_refused_before_any_file_is_written(
    tmp_path: Path,
) -> None:
    outside = replace(REFERENCE_INPUTS[0], ref="../escape.csv")
    with pytest.raises(DatasetWriteError, match=r"\.\./escape\.csv"):
        write_dataset(
            tmp_path / "ds",
            replace(CONTENT, inputs=(*CONTENT.inputs, outside)),
            schema_dir=SCHEMA_DIR,
        )
    assert list(tmp_path.iterdir()) == []


def test_an_existing_target_keeps_its_other_files_and_gets_the_written_ones_replaced(
    tmp_path: Path,
) -> None:
    target = tmp_path / "ds"
    (target / "bars" / "daily").mkdir(parents=True)
    (target / "README.md").write_bytes(b"hand-written\n")
    (target / "bars" / "daily" / "OLD.raw.csv").write_bytes(b"stale\n")
    (target / BAR_REF).write_bytes(b"stale\n")
    write_dataset(target, CONTENT, schema_dir=SCHEMA_DIR)
    assert _files(target) == WRITTEN | {"README.md", "bars/daily/OLD.raw.csv"}
    assert (target / "README.md").read_bytes() == b"hand-written\n"
    assert (target / "bars" / "daily" / "OLD.raw.csv").read_bytes() == b"stale\n"
    assert (target / BAR_REF).read_bytes() == BAR_BYTES
    assert [path.name for path in tmp_path.iterdir()] == ["ds"]


def test_an_existing_target_that_is_not_a_directory_is_refused(tmp_path: Path) -> None:
    target = tmp_path / "ds"
    target.write_bytes(b"a file\n")
    with pytest.raises(DatasetWriteError, match="not a directory"):
        write_dataset(target, CONTENT, schema_dir=SCHEMA_DIR)
    assert target.read_bytes() == b"a file\n"
    assert [path.name for path in tmp_path.iterdir()] == ["ds"]


def test_a_dangling_symlink_target_is_refused_and_left_alone(tmp_path: Path) -> None:
    target = tmp_path / "ds"
    target.symlink_to(tmp_path / "nowhere")
    with pytest.raises(DatasetWriteError, match="exists and is not a directory"):
        write_dataset(target, CONTENT, schema_dir=SCHEMA_DIR)
    assert target.is_symlink() and not target.exists()
    assert [path.name for path in tmp_path.iterdir()] == ["ds"]


@pytest.mark.parametrize(
    ("stray", "kind", "message"),
    [
        pytest.param(
            "bars",
            "file",
            r"^bars/daily/SYN-W\.raw\.csv: bars is a file of the target, not a directory$",
            id="file-where-a-directory-is-needed",
        ),
        pytest.param(
            "sessions.csv",
            "directory",
            r"^sessions\.csv: the target has a directory at this path$",
            id="directory-where-a-file-is-needed",
        ),
    ],
)
def test_an_existing_target_whose_tree_conflicts_is_refused_with_nothing_replaced(
    tmp_path: Path, stray: str, kind: str, message: str
) -> None:
    target = tmp_path / "ds"
    (target / "instruments").mkdir(parents=True)
    stale = target / "instruments" / "instruments.csv"
    stale.write_bytes(b"stale\n")
    if kind == "file":
        (target / stray).write_bytes(b"a stray file\n")
    else:
        (target / stray).mkdir()
    with pytest.raises(DatasetWriteError, match=message):
        write_dataset(target, CONTENT, schema_dir=SCHEMA_DIR)
    assert stale.read_bytes() == b"stale\n"
    assert sorted(path.name for path in target.iterdir()) == sorted(["instruments", stray])
    assert [path.name for path in tmp_path.iterdir()] == ["ds"]


def test_a_refusal_at_the_manifest_stage_names_manifest_json_not_the_temporary_path(
    tmp_path: Path,
) -> None:
    spaced = DataOnlyContent("a b.csv", RESPONSES, "a reference outside the schema's pattern")
    with pytest.raises(
        DatasetWriteError, match=r"^manifest manifest\.json is outside its schema: .*'a b\.csv'"
    ) as info:
        write_dataset(
            tmp_path / "ds", replace(CONTENT, other_data_only=(spaced,)), schema_dir=SCHEMA_DIR
        )
    assert str(tmp_path) not in str(info.value)
    assert list(tmp_path.iterdir()) == []


# --- item 7: the round trip ---------------------------------------------------------------------


def test_the_returned_manifest_gives_back_the_run_defaults_and_the_text_slice(
    tmp_path: Path,
) -> None:
    target = tmp_path / "ds"
    content = replace(CONTENT, index_instrument_id="SYN-W", volatility_instrument_id="SYN-V")
    loaded = write_dataset(target, content, schema_dir=SCHEMA_DIR)
    assert (loaded.path, loaded.root) == (target / "manifest.json", target)
    assert loaded.manifest.manifest_hash == plain_manifest_hash(HASHED)
    assert _document(target)["fixture"]["market_instruments"] == {
        "index": "SYN-W",
        "volatility": "SYN-V",
    }
    assert loaded.run_defaults == FixtureRunDefaults(
        benchmark_instrument_id="SYN-W",
        sector_proxies={"SYN-A": "SYN-W"},
        snapshot_as_of=datetime(2026, 8, 27, 20, 5, tzinfo=UTC),
        reclaim_as_of=datetime(2026, 8, 28, 20, 5, tzinfo=UTC),
        corporate_actions=DataOnlyFile("corporate_actions.csv", _sha(CORPORATE_ACTIONS)),
        index_instrument_id="SYN-W",
        volatility_instrument_id="SYN-V",
    )
    assert loaded.text == TextMetadata(
        source=SOURCE,
        content_revision_id="note-w-r1",
        platform_content_id="note-w",
        language="en",
        published_at=datetime(2026, 8, 28, 1, 10, tzinfo=UTC),
        edited_at=None,
        received_at=NOTE_SEEN,
        ready_at=NOTE_SEEN,
        retention_until=None,
        note_ref=NOTE_REF,
        extraction_run_id="xr-w-1",
        extractor_type="fixture",
        model_identity=None,
        prompt_version=None,
        schema_version=SCHEMA_VERSION,
        started_at=CLAIM_SEEN,
        finished_at=CLAIM_SEEN,
        claim_ref=CLAIM_REF,
    )
