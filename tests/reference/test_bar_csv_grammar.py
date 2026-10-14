"""Independent references for the `fixture-csv-v1` bar file grammar (issue #2).

The content hash of the reference bar is `sha256sum` over the hand-written canonical JSON
`{"close":"101.50","high":"102.00","is_closed":true,"low":"99.25","open":"100.00","volume":"12345"}`
recorded in the 2026-09-10 worklog for issue #1; expected instants are offset arithmetic.
"""

from datetime import UTC, datetime
from decimal import Decimal

import pytest

from swing.calculation.types import PriceBasis, QualityStatus, Timeframe
from swing.ingestion.market_data import (
    BAR_FILE_GRAMMAR_VERSION,
    BarFileError,
    parse_bar_file,
    parse_identifier_history_file,
    parse_index_membership_file,
    parse_instrument_file,
    parse_sector_membership_file,
)

RAW_HASH = "0" * 64
# The raw object carrying the rows: every row is received and ready no later than it.
OBJECT_RECEIVED = datetime(2026, 9, 12, 0, 0, tzinfo=UTC)
OBJECT_READY = datetime(2026, 9, 12, 0, 1, tzinfo=UTC)
CLOSED_BAR_HASH = "38cef1222de86bc3b30bd6ab04fdfbc2e6c0e586bd98ce26e37e5e73f5a8c3bb"
HEADER = (
    "instrument_id,timeframe,price_basis,interval_start,interval_end,open,high,low,close,"
    "volume,is_closed,provider_available_at,received_at,ready_at"
)
ROW = (
    "AAPL-SYN,1d,split_adjusted,2026-09-08T13:30:00Z,2026-09-08T20:00:00Z,100.00,102.00,"
    "99.25,101.50,12345,true,,2026-09-08T16:00:05-04:00,2026-09-08T20:01:00Z"
)


def _file(*rows: str, header: str = HEADER) -> bytes:
    return ("\n".join((header, *rows)) + "\n").encode("utf-8")


def _row(**changes: str) -> str:
    fields = dict(zip(HEADER.split(","), ROW.split(","), strict=True))
    fields.update(changes)
    return ",".join(fields[name] for name in HEADER.split(","))


def test_the_grammar_version_is_pinned() -> None:
    assert BAR_FILE_GRAMMAR_VERSION == "fixture-csv-v1"


def test_a_row_becomes_one_revision_with_the_source_texts_hashed() -> None:
    (revision,) = parse_bar_file(
        _file(ROW),
        feed="fixture",
        raw_object_hash=RAW_HASH,
        received_at=OBJECT_RECEIVED,
        ready_at=OBJECT_READY,
    )
    assert revision.key.instrument_id == "AAPL-SYN"
    assert revision.key.feed == "fixture"
    assert revision.key.timeframe is Timeframe.DAY
    assert revision.key.price_basis is PriceBasis.SPLIT_ADJUSTED
    assert revision.key.interval_start == datetime(2026, 9, 8, 13, 30, tzinfo=UTC)
    assert revision.interval_end == datetime(2026, 9, 8, 20, 0, tzinfo=UTC)
    assert (revision.open, revision.high, revision.low, revision.close, revision.volume) == (
        Decimal("100.00"),
        Decimal("102.00"),
        Decimal("99.25"),
        Decimal("101.50"),
        Decimal("12345"),
    )
    assert str(revision.open) == "100.00"  # unquantized source text
    assert revision.is_closed is True
    assert revision.quality_status is QualityStatus.OK
    assert revision.provider_available_at is None
    assert revision.received_at == datetime(2026, 9, 8, 20, 0, 5, tzinfo=UTC)
    assert revision.received_at.tzinfo is UTC
    assert revision.ready_at == datetime(2026, 9, 8, 20, 1, tzinfo=UTC)
    assert revision.raw_object_hash == RAW_HASH
    assert revision.content_hash == CLOSED_BAR_HASH


def test_reordered_columns_load_the_identical_revision() -> None:
    names = HEADER.split(",")
    values = ROW.split(",")
    order = list(reversed(range(len(names))))
    reordered = _file(",".join(values[i] for i in order), header=",".join(names[i] for i in order))
    assert parse_bar_file(
        reordered,
        feed="fixture",
        raw_object_hash=RAW_HASH,
        received_at=OBJECT_RECEIVED,
        ready_at=OBJECT_READY,
    ) == parse_bar_file(
        _file(ROW),
        feed="fixture",
        raw_object_hash=RAW_HASH,
        received_at=OBJECT_RECEIVED,
        ready_at=OBJECT_READY,
    )


def test_an_offset_receipt_time_equals_its_utc_form_and_stays_out_of_the_hash() -> None:
    (with_offset,) = parse_bar_file(
        _file(ROW),
        feed="fixture",
        raw_object_hash=RAW_HASH,
        received_at=OBJECT_RECEIVED,
        ready_at=OBJECT_READY,
    )
    (in_utc,) = parse_bar_file(
        _file(_row(received_at="2026-09-08T20:00:05Z")),
        feed="fixture",
        raw_object_hash=RAW_HASH,
        received_at=OBJECT_RECEIVED,
        ready_at=OBJECT_READY,
    )
    assert with_offset == in_utc
    assert in_utc.content_hash == CLOSED_BAR_HASH


def test_identifiers_are_kept_verbatim() -> None:
    revisions = parse_bar_file(
        _file(_row(instrument_id="BRK.B"), _row(instrument_id="0SYN6")),
        feed="fixture",
        raw_object_hash=RAW_HASH,
        received_at=OBJECT_RECEIVED,
        ready_at=OBJECT_READY,
    )
    assert [r.key.instrument_id for r in revisions] == ["BRK.B", "0SYN6"]


def test_a_gap_is_simply_absent_and_an_open_bar_is_marked() -> None:
    revisions = parse_bar_file(
        _file(
            ROW,
            _row(
                interval_start="2026-09-10T13:30:00Z",
                interval_end="2026-09-10T20:00:00Z",
                received_at="2026-09-10T20:00:05Z",
                ready_at="2026-09-10T20:01:00Z",
            ),
            _row(
                interval_start="2026-09-11T13:30:00Z",
                interval_end="2026-09-11T20:00:00Z",
                is_closed="false",
                received_at="2026-09-11T15:00:00Z",
                ready_at="2026-09-11T15:00:00Z",
            ),
        ),
        feed="fixture",
        raw_object_hash=RAW_HASH,
        received_at=OBJECT_RECEIVED,
        ready_at=OBJECT_READY,
    )
    assert [r.key.interval_start.day for r in revisions] == [8, 10, 11]
    assert [r.is_closed for r in revisions] == [True, True, False]


@pytest.mark.parametrize(
    "data",
    [
        pytest.param(b"", id="empty file"),
        pytest.param(_file(), id="header only"),
        pytest.param(_file(ROW, header=HEADER.replace(",volume", "")), id="missing column"),
        pytest.param(_file(ROW + ",x", header=HEADER + ",note"), id="extra column"),
        pytest.param(_file(ROW, header=HEADER.replace("close,", "open,")), id="duplicate column"),
        pytest.param(_file(ROW.rsplit(",", 1)[0]), id="short row"),
        pytest.param(_file(ROW + ",extra"), id="long row"),
        pytest.param(_file(_row(volume="123.0")), id="fractional volume text"),
        pytest.param(_file(_row(volume="1e3")), id="exponent volume text"),
        pytest.param(_file(_row(volume="-1")), id="negative volume"),
        pytest.param(_file(_row(volume="")), id="empty volume"),
        pytest.param(_file(_row(volume="012345")), id="leading zero volume"),
        pytest.param(_file(_row(close="1e2")), id="exponent price"),
        pytest.param(_file(_row(close="")), id="empty price is not zero"),
        pytest.param(_file(_row(close="100.")), id="trailing point"),
        pytest.param(_file(_row(close=".5")), id="leading point"),
        pytest.param(_file(_row(close="+101.50")), id="signed price"),
        pytest.param(_file(_row(close="101.123456789")), id="nine decimals"),
        pytest.param(_file(_row(close="NaN")), id="nan"),
        pytest.param(_file(_row(close="103.00")), id="close above high"),
        pytest.param(_file(_row(low="102.50")), id="low above high"),
        pytest.param(_file(_row(is_closed="yes")), id="is_closed vocabulary"),
        pytest.param(_file(_row(is_closed="TRUE")), id="is_closed case"),
        pytest.param(_file(_row(is_closed="")), id="is_closed empty"),
        pytest.param(_file(_row(interval_start="2026-09-08T13:30:00")), id="naive instant"),
        pytest.param(_file(_row(interval_start="2026-09-08 13:30:00Z")), id="space separator"),
        pytest.param(_file(_row(interval_end="2026-09-08T13:30:00Z")), id="end not after start"),
        pytest.param(_file(_row(received_at="")), id="empty received_at"),
        pytest.param(_file(_row(ready_at="2026-09-08T20:00:04Z")), id="ready before received"),
        pytest.param(_file(_row(timeframe="2h")), id="timeframe vocabulary"),
        pytest.param(_file(_row(price_basis="adjusted")), id="price_basis vocabulary"),
        pytest.param(_file(_row(instrument_id="")), id="empty instrument"),
        pytest.param(_file(ROW, ROW), id="duplicate identical rows"),
        pytest.param(_file(ROW, _row(close="101.55")), id="duplicate key different content"),
        pytest.param(_file(ROW)[:-1] + b"\xff\n", id="not utf-8"),
        pytest.param(_file(ROW).replace(b"instrument_id,", b"instrument_id\x00,"), id="NUL header"),
        pytest.param(_file(_row(instrument_id="X\x00")), id="NUL value"),
        pytest.param(_file(ROW, 'X,"' + "x" * 140_000), id="csv field over the parser limit"),
        pytest.param(
            _file(_row(received_at="2026-09-12T00:00:01Z", ready_at="2026-09-12T00:00:01Z")),
            id="row received after the raw object",
        ),
        pytest.param(
            _file(_row(ready_at="2026-09-12T00:01:01Z")), id="row ready after the raw object"
        ),
        pytest.param(
            _file(_row(received_at="2026-09-08T19:58:00Z", ready_at="2026-09-08T19:59:00Z")),
            id="closed bar ready before its interval ends",
        ),
    ],
)
def test_malformed_files_are_rejected_as_a_whole(data: bytes) -> None:
    with pytest.raises(BarFileError):
        parse_bar_file(
            data,
            feed="fixture",
            raw_object_hash=RAW_HASH,
            received_at=OBJECT_RECEIVED,
            ready_at=OBJECT_READY,
        )


def test_the_error_names_the_offending_row_number() -> None:
    with pytest.raises(BarFileError, match="row 3"):
        parse_bar_file(
            _file(
                ROW,
                _row(
                    interval_start="2026-09-09T13:30:00Z",
                    interval_end="2026-09-09T20:00:00Z",
                    volume="1e3",
                ),
            ),
            feed="fixture",
            raw_object_hash=RAW_HASH,
            received_at=OBJECT_RECEIVED,
            ready_at=OBJECT_READY,
        )


def test_instrument_files_use_the_same_header_rules() -> None:
    (instrument,) = parse_instrument_file(
        b"issuer_name,currency,instrument_type,instrument_id\n,USD,common_stock,SYN-B2\n"
    )
    assert instrument.instrument_id == "SYN-B2"
    assert instrument.issuer_name is None
    (history,) = parse_identifier_history_file(
        b"instrument_id,symbol,exchange,valid_from,valid_to,known_at,source,mapping_version\n"
        b"SYN-B2,LIMA.B,SYNX,2025-01-01T00:00:00Z,,2025-01-01T00:00:00-05:00,fixture,fixture-v1\n"
    )
    assert history.symbol == "LIMA.B"
    assert history.valid_to is None
    assert history.known_at == datetime(2025, 1, 1, 5, 0, tzinfo=UTC)
    (membership,) = parse_sector_membership_file(
        b"instrument_id,sector,valid_from,valid_to,known_at,source,mapping_version\n"
        b"SYN-B1,SYN-B,2025-01-01T00:00:00Z,,2025-01-01T00:00:00Z,fixture,fixture-v1\n"
    )
    assert membership.sector == "SYN-B"
    with pytest.raises(BarFileError):
        parse_instrument_file(b"instrument_id,currency\nSYN-B2,USD\n")
    with pytest.raises(BarFileError):
        parse_sector_membership_file(
            b"instrument_id,sector,valid_from,valid_to,known_at,source,mapping_version\n"
            b"SYN-B1,SYN-B,2025-01-01T00:00:00,,2025-01-01T00:00:00Z,fixture,fixture-v1\n"
        )


# --- the dated index-membership file (issue #40) ------------------------------------------

INDEX_HEADER = "instrument_id,index_id,valid_from,valid_to,known_at,source"
INDEX_ROW = "SYN-A1,IDX-NDX,2026-01-01T00:00:00Z,,2025-01-01T00:00:00-05:00,hand"


def test_an_index_membership_row_is_one_dated_binding_read_by_header() -> None:
    # Design 07 "Universe": a dated index-membership input with the sector-membership
    # predicate's fields; an offset instant is the same instant in UTC (utc-v1), and the
    # columns are matched by name in any order, as in every fixture-csv-v1 file.
    (membership,) = parse_index_membership_file(_file(INDEX_ROW, header=INDEX_HEADER))
    assert (membership.instrument_id, membership.index_id, membership.source) == (
        "SYN-A1",
        "IDX-NDX",
        "hand",
    )
    assert membership.valid_from == datetime(2026, 1, 1, tzinfo=UTC)
    assert membership.valid_to is None
    assert membership.known_at == datetime(2025, 1, 1, 5, 0, tzinfo=UTC)
    (reordered,) = parse_index_membership_file(
        _file(
            "hand,2025-01-01T05:00:00Z,,2026-01-01T00:00:00Z,IDX-NDX,SYN-A1",
            header="source,known_at,valid_to,valid_from,index_id,instrument_id",
        )
    )
    assert reordered == membership


@pytest.mark.parametrize(
    ("data", "message"),
    [
        # issue #40 case 6: a binding must end after it starts (`_validity_window`)
        pytest.param(
            _file(
                "SYN-A1,IDX-NDX,2026-01-01T00:00:00Z,2026-01-01T00:00:00Z,2025-01-01T00:00:00Z,hand",
                header=INDEX_HEADER,
            ),
            "^row 2: valid_to must be after valid_from$",
            id="valid-to-equals-valid-from",
        ),
        pytest.param(
            _file(
                "SYN-A1,IDX-NDX,2026-01-01T00:00:00Z,,2025-01-01T00:00:00Z",
                header="instrument_id,index_id,valid_from,valid_to,known_at",
            ),
            "the header must name exactly the columns",
            id="missing-column",
        ),
        pytest.param(
            _file(INDEX_ROW + ",SYN-A", header=INDEX_HEADER + ",sector"),
            "the header must name exactly the columns",
            id="unknown-column",
        ),
        pytest.param(
            _file(INDEX_ROW + ",hand", header=INDEX_HEADER + ",source"),
            "the header must name exactly the columns",
            id="duplicate-column",
        ),
        pytest.param(
            _file(header=INDEX_HEADER),
            "^the file has a header and no rows$",
            id="header-only",
        ),
        # utc-v1 never completes an offset-less instant (`timebase.parse_instant_text`)
        pytest.param(
            _file(
                "SYN-A1,IDX-NDX,2026-01-01T00:00:00,,2025-01-01T00:00:00Z,hand",
                header=INDEX_HEADER,
            ),
            "^row 2: utc-v1 rejects the offset-less text '2026-01-01T00:00:00'",
            id="offset-less-instant",
        ),
    ],
)
def test_a_faulty_index_membership_file_is_rejected_whole(data: bytes, message: str) -> None:
    with pytest.raises(BarFileError, match=message):
        parse_index_membership_file(data)
