"""Independent references for the #1 typed contracts.

Every expected value below is written by hand from the utc-v1 and decimal-v1 decisions,
plain offset arithmetic and `sha256sum` over hand-written bytes (recorded in the
2026-09-10 worklog), never produced by running the module under test.
"""

from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta, timezone
from decimal import Decimal

import pytest
from conftest import BAR_END as END
from conftest import BAR_READY as READY
from conftest import BAR_RECEIVED as RECEIVED
from conftest import BAR_START as START
from conftest import HEX64_ZERO, NoOffset, hand_bar_key, hand_bar_revision

from swing.calculation.contracts import (
    ContractError,
    bar_content_hash,
    bar_logical_key_text,
    make_bar_key,
    make_bar_revision,
    make_corporate_action_revision,
    make_dataset_manifest,
    make_extraction_run,
    make_identifier_history,
    make_ingestion_attempt,
    make_instrument,
    make_market_session,
    make_raw_object_ref,
    make_sector_membership,
    make_setup_instance,
    make_setup_version,
    make_source_record,
)
from swing.calculation.funnel import RunIdentity
from swing.calculation.numeric import (
    MarketDecimalText,
    NumericPolicyError,
    canonical_numeric_text,
)
from swing.calculation.timebase import TimePolicyError
from swing.calculation.types import (
    BarRevision,
    CorporateActionRevision,
    CorporateActionType,
    ExtractionRun,
    IdentifierHistory,
    IngestionAttempt,
    InputKind,
    PriceBasis,
    QualityStatus,
    RunMode,
    SectorMembership,
    SessionKind,
    Timeframe,
)

MINUS_FOUR = timezone(timedelta(hours=-4))
MINUS_FIVE = timezone(timedelta(hours=-5))

# sha256sum of the hand-written canonical bytes (worklog 2026-09-10):
# {"close":"101.50","high":"102.00","is_closed":true,"low":"99.25","open":"100.00","volume":"12345"}
CLOSED_BAR_HASH = "38cef1222de86bc3b30bd6ab04fdfbc2e6c0e586bd98ce26e37e5e73f5a8c3bb"
# same bytes with "close":"101.55"
CORRECTED_BAR_HASH = "50a77733c821aedfb003d1b350c9b0b34733668cfa65eb821f4f87d058d403a2"
# same bytes as the first with "is_closed":false
OPEN_BAR_HASH = "7b4a08583d0aa1c39e0de02bfe713dfcb95c48680502c25cb0548f8b77ba5579"


def _revision_with_open(open_text: MarketDecimalText) -> BarRevision:
    return make_bar_revision(
        hand_bar_key(),
        interval_end=END,
        open_text=open_text,
        high_text=MarketDecimalText("102.00"),
        low_text=MarketDecimalText("99.25"),
        close_text=MarketDecimalText("101.50"),
        volume_text=MarketDecimalText("12345"),
        is_closed=True,
        quality_status=QualityStatus.OK,
        provider_available_at=None,
        received_at=RECEIVED,
        ready_at=READY,
        raw_object_hash=HEX64_ZERO,
    )


def test_vocabularies_are_pinned() -> None:
    assert {member.value for member in PriceBasis} == {"split_adjusted", "total_return", "raw"}
    assert {member.value for member in Timeframe} == {"1m", "30m", "1d"}
    assert {member.value for member in QualityStatus} == {"ok", "suspect", "rejected"}
    assert {member.value for member in SessionKind} == {"regular", "early_close", "holiday"}
    assert {member.value for member in RunMode} == {1, 2, 3}
    assert int(RunMode.ORIGINAL) == 1


def test_a_naive_interval_start_is_rejected() -> None:
    with pytest.raises(TimePolicyError):
        hand_bar_key(datetime(2026, 9, 8, 13, 30))  # noqa: DTZ001


def test_a_tzinfo_without_an_offset_is_rejected() -> None:
    with pytest.raises(TimePolicyError):
        hand_bar_key(datetime(2026, 9, 8, 13, 30, tzinfo=NoOffset()))


def test_equivalent_offsets_give_equal_keys_in_utc() -> None:
    from_offset = hand_bar_key(datetime(2026, 9, 8, 13, 45, 30, tzinfo=MINUS_FOUR))
    from_utc = hand_bar_key(datetime(2026, 9, 8, 17, 45, 30, tzinfo=UTC))
    assert from_offset == from_utc
    assert from_offset.interval_start.tzinfo is UTC
    assert from_offset.interval_start == datetime(2026, 9, 8, 17, 45, 30, tzinfo=UTC)


def test_the_same_wall_clock_across_a_dst_boundary_gives_different_keys() -> None:
    """2026-11-01 01:30 exists twice in New York: 05:30Z under EDT and 06:30Z under EST."""
    first = hand_bar_key(datetime(2026, 11, 1, 1, 30, tzinfo=MINUS_FOUR))
    second = hand_bar_key(datetime(2026, 11, 1, 1, 30, tzinfo=MINUS_FIVE))
    assert first != second
    assert first.interval_start == datetime(2026, 11, 1, 5, 30, tzinfo=UTC)
    assert second.interval_start == datetime(2026, 11, 1, 6, 30, tzinfo=UTC)


def test_float_and_bool_ohlcv_texts_are_rejected() -> None:
    with pytest.raises(NumericPolicyError):
        _revision_with_open(1.5)  # type: ignore[arg-type]
    with pytest.raises(NumericPolicyError):
        _revision_with_open(True)  # type: ignore[arg-type]


@pytest.mark.parametrize("text", ["NaN", "Infinity", "-Infinity", "sNaN"])
def test_non_finite_ohlcv_text_is_rejected(text: str) -> None:
    with pytest.raises(NumericPolicyError):
        hand_bar_revision(text)


def test_ohlcv_stays_unquantized() -> None:
    # Changed 2026-09-13 (issue #12, owner decision): the boundary refuses more than eight
    # decimals, so "unquantized" shows as the text form staying as written, never padded.
    revision = hand_bar_revision("100.12345678")
    assert revision.close == Decimal("100.12345678")
    assert str(revision.close) == "100.12345678"
    assert revision.open == Decimal("100.00")
    assert str(revision.open) == "100.00"
    assert str(hand_bar_revision("100.5").close) == "100.5"


def test_more_than_eight_decimals_is_a_contract_error() -> None:
    """Issue #12: a value the decimal-v1 document cannot render is refused at the boundary."""
    with pytest.raises(ContractError, match="eight decimals"):
        hand_bar_revision("100.123456789")
    with pytest.raises(ContractError, match="eight decimals"):
        hand_bar_revision(volume_text="100.123456789")
    # 23 integer digits plus the eight-decimal quantum exceed the 28-digit decimal-v1 precision:
    # the value could never be rendered, so it is refused before any range check (review of #12)
    with pytest.raises(NumericPolicyError):
        hand_bar_revision("12345678901234567890123.5")


def _dividend(
    amount_text: str,
    *,
    announced_date: date = date(2026, 8, 21),
    effective_date: date = date(2026, 8, 28),
) -> CorporateActionRevision:
    return make_corporate_action_revision(
        instrument_id="AAPL-SYN",
        action_type=CorporateActionType.CASH_DIVIDEND,
        announced_date=announced_date,
        effective_date=effective_date,
        ratio_numerator=None,
        ratio_denominator=None,
        amount_text=MarketDecimalText(amount_text),
        currency="USD",
        known_at=datetime(2026, 8, 28, 12, 0, tzinfo=UTC),
        source="hand",
    )


def test_a_dividend_amount_is_bounded_like_ohlcv() -> None:
    """Issue #15: the amount takes the #12 bar rule; eight decimals stay as written."""
    accepted = _dividend("0.12345678")
    assert accepted.amount == Decimal("0.12345678")
    assert str(accepted.amount) == "0.12345678"
    assert str(_dividend("0.25").amount) == "0.25"  # a shorter text is not padded either
    with pytest.raises(ContractError, match="amount 0.123456789 has more than eight decimals"):
        _dividend("0.123456789")
    # 21 integer digits plus the eight-decimal quantum exceed the 28-digit decimal-v1 precision
    with pytest.raises(NumericPolicyError):
        _dividend("123456789012345678901")


def test_unknown_values_stay_none() -> None:
    assert hand_bar_revision().provider_available_at is None
    instrument = make_instrument(
        instrument_id="AAPL-SYN", instrument_type="common_stock", currency="USD", issuer_name=None
    )
    assert instrument.issuer_name is None
    history = make_identifier_history(
        instrument_id="AAPL-SYN",
        symbol="AAPL",
        exchange="XNAS",
        valid_from=datetime(2026, 1, 2, 14, 30, tzinfo=UTC),
        valid_to=None,
        known_at=datetime(2026, 1, 2, 14, 30, tzinfo=UTC),
        source="fixture",
        mapping_version="test-mapping-v0",
    )
    assert history.valid_to is None


def test_logical_key_equal_while_revisions_differ() -> None:
    original = hand_bar_revision("101.50")
    corrected = hand_bar_revision("101.55")
    assert original.key == corrected.key
    assert original.content_hash != corrected.content_hash
    assert original != corrected
    assert original.close == Decimal("101.50")
    assert corrected.close == Decimal("101.55")


def test_bar_content_hash_matches_hand_hashed_bytes() -> None:
    assert hand_bar_revision("101.50").content_hash == CLOSED_BAR_HASH
    assert hand_bar_revision("101.55").content_hash == CORRECTED_BAR_HASH
    assert hand_bar_revision("101.50", is_closed=False).content_hash == OPEN_BAR_HASH
    direct = bar_content_hash(
        open_text=MarketDecimalText("100.00"),
        high_text=MarketDecimalText("102.00"),
        low_text=MarketDecimalText("99.25"),
        close_text=MarketDecimalText("101.50"),
        volume_text=MarketDecimalText("12345"),
        is_closed=True,
    )
    assert direct == CLOSED_BAR_HASH


def test_bar_content_hash_is_over_the_source_text_not_the_value() -> None:
    """ "101.5" and "101.50" are one Decimal value but two source texts and two hashes."""
    assert hand_bar_revision("101.5").content_hash != CLOSED_BAR_HASH
    assert hand_bar_revision("101.5").close == hand_bar_revision("101.50").close


def test_bar_logical_key_text() -> None:
    key = hand_bar_key(datetime(2026, 9, 7, 20, 0, tzinfo=MINUS_FOUR))
    assert bar_logical_key_text(key) == (
        "AAPL-SYN|fixture|1d|2026-09-08T00:00:00.000000Z|split_adjusted"
    )


def test_ohlc_range_interval_receipt_and_volume_are_checked() -> None:
    hand_bar_revision()  # the baseline is valid
    with pytest.raises(ContractError):
        hand_bar_revision(low_text="103.00")  # low above high
    with pytest.raises(ContractError):
        hand_bar_revision(open_text="98.00")  # open below low
    with pytest.raises(ContractError):
        hand_bar_revision("102.50")  # close above high
    with pytest.raises(ContractError):
        hand_bar_revision(interval_end=START)  # end not after start
    with pytest.raises(ContractError):
        hand_bar_revision(
            ready_at=datetime(2026, 9, 8, 20, 0, 4, tzinfo=UTC)
        )  # ready before receipt
    with pytest.raises(ContractError):
        hand_bar_revision(volume_text="-1")
    with pytest.raises(ContractError):
        hand_bar_revision(raw_object_hash="not-a-hash")


def test_market_session_shapes() -> None:
    regular = make_market_session(
        exchange="XNYS",
        session_date=date(2026, 9, 8),
        session_kind=SessionKind.REGULAR,
        open_at=datetime(2026, 9, 8, 9, 30, tzinfo=MINUS_FOUR),
        close_at=datetime(2026, 9, 8, 16, 0, tzinfo=MINUS_FOUR),
        calendar_version="test-calendar-v0",
        tzdata_version="test-tzdata-v0",
    )
    assert regular.open_at == datetime(2026, 9, 8, 13, 30, tzinfo=UTC)
    assert regular.close_at == datetime(2026, 9, 8, 20, 0, tzinfo=UTC)
    holiday = make_market_session(
        exchange="XNYS",
        session_date=date(2026, 9, 7),
        session_kind=SessionKind.HOLIDAY,
        open_at=None,
        close_at=None,
        calendar_version="test-calendar-v0",
        tzdata_version="test-tzdata-v0",
    )
    assert holiday.open_at is None and holiday.close_at is None
    with pytest.raises(ContractError):
        make_market_session(
            exchange="XNYS",
            session_date=date(2026, 9, 7),
            session_kind=SessionKind.HOLIDAY,
            open_at=datetime(2026, 9, 7, 13, 30, tzinfo=UTC),
            close_at=None,
            calendar_version="test-calendar-v0",
            tzdata_version="test-tzdata-v0",
        )
    with pytest.raises(ContractError):
        make_market_session(
            exchange="XNYS",
            session_date=date(2026, 9, 8),
            session_kind=SessionKind.EARLY_CLOSE,
            open_at=datetime(2026, 9, 8, 13, 30, tzinfo=UTC),
            close_at=datetime(2026, 9, 8, 13, 30, tzinfo=UTC),
            calendar_version="test-calendar-v0",
            tzdata_version="test-tzdata-v0",
        )
    with pytest.raises(ContractError):
        make_market_session(
            exchange="XNYS",
            session_date=date(2026, 9, 8),
            session_kind=SessionKind.REGULAR,
            open_at=datetime(2026, 9, 8, 13, 30, tzinfo=UTC),
            close_at=datetime(2026, 9, 8, 20, 0, tzinfo=UTC),
            calendar_version="",
            tzdata_version="test-tzdata-v0",
        )


def test_raw_object_ref_is_content_addressed() -> None:
    ref = make_raw_object_ref(
        content_hash=HEX64_ZERO,
        uri="file:///raw/example.json",
        provider="fixture",
        media_type="application/json",
        byte_length=0,
        received_at=datetime(2026, 9, 8, 20, 0, 5, tzinfo=MINUS_FOUR),
        ready_at=datetime(2026, 9, 9, 0, 0, 5, tzinfo=UTC),
    )
    assert ref.received_at == datetime(2026, 9, 9, 0, 0, 5, tzinfo=UTC)
    assert ref.ready_at == ref.received_at
    with pytest.raises(ContractError):
        make_raw_object_ref(
            content_hash="ABC",
            uri="file:///raw/example.json",
            provider="fixture",
            media_type="application/json",
            byte_length=0,
            received_at=ref.received_at,
            ready_at=ref.ready_at,
        )


def test_setup_instance_values_are_fixed_at_the_contract_boundary() -> None:
    instance = make_setup_instance(
        setup_instance_id="inst-1",
        setup_id="base_reclaim_v1",
        setup_version="1",
        instrument_id="AAPL-SYN",
        calculation_run_id="run-1",
        pivot_text=MarketDecimalText("12.000000005"),
        invalidation_boundary_text=MarketDecimalText("11.5"),
        epsilon_text=MarketDecimalText("0.000000015"),
        as_of=datetime(2026, 9, 8, 20, 0, tzinfo=UTC),
        created_at=datetime(2026, 9, 8, 20, 0, 7, tzinfo=UTC),
        expires_at=datetime(2026, 9, 9, 20, 0, tzinfo=UTC),
    )
    # Ties go to the even last digit: ...0000 5 -> ...0000 0, ...0001 5 -> ...0002.
    # Decimal equality compares values; `str` would render 2E-8, so the canonical text
    # is checked through the decimal-v1 fixed-point form.
    assert instance.pivot == Decimal("12.00000000")
    assert canonical_numeric_text(instance.pivot) == "12.00000000"
    assert instance.invalidation_boundary == Decimal("11.50000000")
    assert canonical_numeric_text(instance.invalidation_boundary) == "11.50000000"
    assert instance.epsilon == Decimal("0.00000002")
    assert canonical_numeric_text(instance.epsilon) == "0.00000002"
    with pytest.raises(ContractError):
        make_setup_instance(
            setup_instance_id="inst-1",
            setup_id="base_reclaim_v1",
            setup_version="1",
            instrument_id="AAPL-SYN",
            calculation_run_id="run-1",
            pivot_text=MarketDecimalText("12"),
            invalidation_boundary_text=MarketDecimalText("11.5"),
            epsilon_text=MarketDecimalText("0.01"),
            as_of=datetime(2026, 9, 8, 20, 0, tzinfo=UTC),
            created_at=datetime(2026, 9, 8, 20, 0, 7, tzinfo=UTC),
            expires_at=datetime(2026, 9, 8, 20, 0, tzinfo=UTC),
        )


def test_a_run_id_with_a_colon_is_refused_so_the_setup_instance_join_is_injective() -> None:
    """Issue #5, folded from the #12 review: `setup_instance_id` joins the run id and the
    instrument id with ':', and the pairs ("run-a:b", "c") and ("run-a", "b:c") both gave
    "run-a:b:c". A run id never holds ':', so the first ':' of an instance id splits it back."""
    created = datetime(2026, 9, 8, 20, 0, 7, tzinfo=UTC)
    with pytest.raises(ContractError, match="':'"):
        RunIdentity(
            calculation_run_id="run-a:b", dataset_manifest_hash=HEX64_ZERO, created_at=created
        )
    with pytest.raises(ContractError):
        RunIdentity(calculation_run_id="", dataset_manifest_hash=HEX64_ZERO, created_at=created)
    assert RunIdentity("run-a", HEX64_ZERO, created).calculation_run_id == "run-a"

    def instance(run_id: str, instrument_id: str) -> object:
        return make_setup_instance(
            setup_instance_id="run-a:b:c",
            setup_id="base_reclaim",
            setup_version="v1",
            instrument_id=instrument_id,
            calculation_run_id=run_id,
            pivot_text=MarketDecimalText("12"),
            invalidation_boundary_text=MarketDecimalText("11.5"),
            epsilon_text=MarketDecimalText("0.01"),
            as_of=datetime(2026, 9, 8, 20, 0, tzinfo=UTC),
            created_at=created,
            expires_at=datetime(2026, 9, 9, 20, 0, tzinfo=UTC),
        )

    with pytest.raises(ContractError, match="':'"):
        instance("run-a:b", "c")
    accepted = make_setup_instance(
        setup_instance_id="run-a:b:c",
        setup_id="base_reclaim",
        setup_version="v1",
        instrument_id="b:c",
        calculation_run_id="run-a",
        pivot_text=MarketDecimalText("12"),
        invalidation_boundary_text=MarketDecimalText("11.5"),
        epsilon_text=MarketDecimalText("0.01"),
        as_of=datetime(2026, 9, 8, 20, 0, tzinfo=UTC),
        created_at=created,
        expires_at=datetime(2026, 9, 9, 20, 0, tzinfo=UTC),
    )
    assert accepted.setup_instance_id.split(":", 1) == ["run-a", "b:c"]
    assert instance("run-a", "b:c") == accepted


def test_a_closed_bar_is_never_ready_before_its_interval_ends() -> None:
    """Decided with #4: readiness of a closed revision cannot precede the interval end."""
    early = datetime(2026, 9, 8, 19, 59, 30, tzinfo=UTC)
    with pytest.raises(ContractError, match="interval_end"):
        hand_bar_revision(received_at=early, ready_at=early)
    snapshot = hand_bar_revision(is_closed=False, received_at=early, ready_at=early)
    assert snapshot.ready_at == early
    assert hand_bar_revision(received_at=early, ready_at=END).ready_at == END


@pytest.mark.parametrize(
    ("timeframe", "price_basis"),
    [("2h", "split_adjusted"), ("1d", "adjusted"), ("", "raw"), (None, "raw"), (1, "raw")],
)
def test_vocabulary_values_outside_the_enums_are_contract_errors(
    timeframe: object, price_basis: object
) -> None:
    with pytest.raises(ContractError):
        make_bar_key(
            instrument_id="AAPL-SYN",
            feed="fixture",
            timeframe=timeframe,  # type: ignore[arg-type]
            interval_start=START,
            price_basis=price_basis,  # type: ignore[arg-type]
        )


def test_quality_status_and_session_kind_outside_the_enums_are_contract_errors() -> None:
    with pytest.raises(ContractError, match="quality_status"):
        hand_bar_revision(quality_status="fine")
    with pytest.raises(ContractError, match="session_kind"):
        make_market_session(
            exchange="XNYS",
            session_date=date(2026, 9, 8),
            session_kind="weekend",  # type: ignore[arg-type]
            open_at=None,
            close_at=None,
            calendar_version="test-calendar-v0",
            tzdata_version="test-tzdata-v0",
        )


def test_a_session_date_that_is_an_instant_is_rejected() -> None:
    with pytest.raises(ContractError, match="session_date"):
        make_market_session(
            exchange="XNYS",
            session_date=datetime(2026, 9, 8, tzinfo=UTC),
            session_kind=SessionKind.HOLIDAY,
            open_at=None,
            close_at=None,
            calendar_version="test-calendar-v0",
            tzdata_version="test-tzdata-v0",
        )


def test_optional_texts_are_none_or_non_empty_never_empty() -> None:
    with pytest.raises(ContractError, match="issuer_name"):
        make_instrument(
            instrument_id="AAPL-SYN", instrument_type="common_stock", currency="USD", issuer_name=""
        )
    with pytest.raises(ContractError, match="approved_by"):
        make_setup_version(
            setup_id="base_reclaim_v1",
            setup_version="1",
            definition_hash=HEX64_ZERO,
            approved_by="",
            effective_from=START,
        )
    with pytest.raises(ContractError, match="display_name"):
        make_source_record(
            source_id="src-1",
            platform="fixture",
            platform_user_id="user-1",
            display_name="",
            rights_collection=True,
            rights_model_transmission=False,
            rights_storage=True,
            rights_display=True,
            rights_note="synthetic",
            rights_decided_at=START,
        )
    assert (
        make_setup_version(
            setup_id="base_reclaim_v1",
            setup_version="1",
            definition_hash=HEX64_ZERO,
            approved_by=None,
            effective_from=START,
        ).approved_by
        is None
    )


def test_the_logical_key_separator_is_refused_inside_its_parts() -> None:
    """Issue #12: `bar_logical_key_text` joins five parts with `|`; the join is injective only
    while no part contains the separator, so an instrument id or feed with `|` is refused."""
    for instrument_id, feed in (("AAPL|SYN", "fixture"), ("AAPL-SYN", "fix|ture")):
        with pytest.raises(ContractError, match=r"\|"):
            make_bar_key(
                instrument_id=instrument_id,
                feed=feed,
                timeframe=Timeframe.DAY,
                interval_start=START,
                price_basis=PriceBasis.SPLIT_ADJUSTED,
            )
    with pytest.raises(ContractError, match=r"\|"):
        make_instrument(
            instrument_id="AAPL|SYN", instrument_type="equity", currency="USD", issuer_name=None
        )
    for feed, instrument_ids in (("fixture", ("AAPL|SYN",)), ("fix|ture", ("AAPL-SYN",))):
        with pytest.raises(ContractError, match=r"\|"):
            make_dataset_manifest(
                dataset_id="demo",
                dataset_version="1",
                coverage_start=date(2026, 9, 8),
                coverage_end=date(2026, 9, 8),
                feed=feed,
                instrument_ids=instrument_ids,
                inputs=(),
                numeric_policy_version="decimal-v1",
                time_policy_version="utc-v1",
            )


def test_an_ingestion_attempt_names_its_input_kind_from_the_vocabulary() -> None:
    """Issue #14: the attempt row names a kind of `InputKind`, so a loader cannot record a kind
    the manifest contract would refuse; the text `bar_file` maps onto the member."""
    attempt = make_ingestion_attempt(
        raw_object_hash=HEX64_ZERO,
        input_kind="bar_file",
        feed="fixture",
        grammar_version="fixture-csv-v1",
        started_at=RECEIVED,
        finished_at=READY,
        status="succeeded",
        rows_read=1,
        revisions_inserted=1,
        revisions_existing=0,
        error=None,
    )
    assert attempt.input_kind is InputKind.BAR_FILE
    with pytest.raises(ContractError, match="input_kind"):
        make_ingestion_attempt(
            raw_object_hash=HEX64_ZERO,
            input_kind="bar_files",
            feed="fixture",
            grammar_version="fixture-csv-v1",
            started_at=RECEIVED,
            finished_at=READY,
            status="succeeded",
            rows_read=1,
            revisions_inserted=1,
            revisions_existing=0,
            error=None,
        )


# Comparison edges (worklog 2026-09-27, after finding 1 of that day's assessment). Each test
# below puts a value exactly on one edge and the nearest value on its other side; the direction
# is read from the quoted words, never from the constructor.


def test_a_zero_volume_is_accepted_and_the_nearest_negative_one_refused() -> None:
    """Edge `volume < 0` of `make_bar_revision`. Words: the error message "volume must not be
    negative" and the `bar_revision_range` CHECK `volume >= 0` (migrations 0001 and 0003). Zero is
    not negative, so a bar without a trade is valid; the nearest value below it that the
    eight-decimal bound admits is -0.00000001."""
    assert hand_bar_revision(volume_text="0").volume == Decimal("0")
    with pytest.raises(ContractError, match="volume must not be negative"):
        hand_bar_revision(volume_text="-0.00000001")


def test_an_action_effective_on_its_announcement_date_is_accepted() -> None:
    """Edge `effective_date < announced_date`. Words: the error message "effective_date must not
    precede announced_date". A date does not precede itself, so 2026-08-21 announced and
    effective is valid; 2026-08-20, one day earlier, precedes it."""
    same_day = _dividend("0.25", announced_date=date(2026, 8, 21), effective_date=date(2026, 8, 21))
    assert same_day.announced_date == date(2026, 8, 21)
    assert same_day.effective_date == date(2026, 8, 21)
    with pytest.raises(ContractError, match="effective_date must not precede announced_date"):
        _dividend("0.25", announced_date=date(2026, 8, 21), effective_date=date(2026, 8, 20))


def test_a_zero_dividend_amount_is_refused_and_the_smallest_positive_one_accepted() -> None:
    """Edge `amount <= 0`. Words: the error message "a cash dividend amount must be positive".
    Zero is not positive; the smallest positive amount of eight decimals is 0.00000001."""
    with pytest.raises(ContractError, match="a cash dividend amount must be positive"):
        _dividend("0")
    assert _dividend("0.00000001").amount == Decimal("0.00000001")


VALID_FROM = datetime(2026, 1, 2, 14, 30, tzinfo=UTC)


def _identifier_history(valid_to: datetime) -> IdentifierHistory:
    return make_identifier_history(
        instrument_id="AAPL-SYN",
        symbol="AAPL",
        exchange="XNAS",
        valid_from=VALID_FROM,
        valid_to=valid_to,
        known_at=VALID_FROM,
        source="fixture",
        mapping_version="test-mapping-v0",
    )


def _sector_membership(valid_to: datetime) -> SectorMembership:
    return make_sector_membership(
        instrument_id="AAPL-SYN",
        sector="technology",
        valid_from=VALID_FROM,
        valid_to=valid_to,
        known_at=VALID_FROM,
        source="fixture",
        mapping_version="test-mapping-v0",
    )


@pytest.mark.parametrize(
    "build", [_identifier_history, _sector_membership], ids=["identifier", "sector"]
)
def test_a_validity_window_ending_at_its_start_is_refused(
    build: Callable[[datetime], IdentifierHistory | SectorMembership],
) -> None:
    """Edge `end <= start` of the validity window both constructors share. Words: the error
    message "valid_to must be after valid_from" and the CHECK `valid_to > valid_from` of
    `identifier_history_validity` and `sector_membership_validity` (migration 0001). An instant
    is not after itself; 14:30:00.000001Z, one microsecond later, is."""
    with pytest.raises(ContractError, match="valid_to must be after valid_from"):
        build(datetime(2026, 1, 2, 14, 30, tzinfo=UTC))
    one_microsecond = build(datetime(2026, 1, 2, 14, 30, 0, 1, tzinfo=UTC))
    assert one_microsecond.valid_from == datetime(2026, 1, 2, 14, 30, tzinfo=UTC)
    assert one_microsecond.valid_to == datetime(2026, 1, 2, 14, 30, 0, 1, tzinfo=UTC)


def _ingestion_attempt(started_at: datetime, finished_at: datetime) -> IngestionAttempt:
    return make_ingestion_attempt(
        raw_object_hash=HEX64_ZERO,
        input_kind="bar_file",
        feed="fixture",
        grammar_version="fixture-csv-v1",
        started_at=started_at,
        finished_at=finished_at,
        status="succeeded",
        rows_read=1,
        revisions_inserted=1,
        revisions_existing=0,
        error=None,
    )


def _extraction_run(started_at: datetime, finished_at: datetime) -> ExtractionRun:
    return make_extraction_run(
        extraction_run_id="xr-hand-0001",
        extractor_type="fixture",
        model_identity=None,
        prompt_version=None,
        schema_version="test-schema-v0",
        input_hash=HEX64_ZERO,
        output_hash=HEX64_ZERO,
        started_at=started_at,
        finished_at=finished_at,
    )


@pytest.mark.parametrize(
    "build", [_ingestion_attempt, _extraction_run], ids=["ingestion_attempt", "extraction_run"]
)
def test_a_run_finishing_at_the_instant_it_started_is_accepted(
    build: Callable[[datetime, datetime], IngestionAttempt | ExtractionRun],
) -> None:
    """Edge `end < start` of `make_ingestion_attempt` and of `make_extraction_run`. Words: the
    error message "finished_at must not precede started_at" and the CHECK
    `finished_at >= started_at` of `ingestion_attempt_duration` and `extraction_run_duration`
    (migration 0002). An instant does not precede itself, so a run no clock tick long is valid;
    20:00:04.999999Z, one microsecond before 20:00:05Z, precedes it."""
    instant = build(
        datetime(2026, 9, 8, 20, 0, 5, tzinfo=UTC), datetime(2026, 9, 8, 20, 0, 5, tzinfo=UTC)
    )
    assert instant.started_at == datetime(2026, 9, 8, 20, 0, 5, tzinfo=UTC)
    assert instant.finished_at == datetime(2026, 9, 8, 20, 0, 5, tzinfo=UTC)
    with pytest.raises(ContractError, match="finished_at must not precede started_at"):
        build(
            datetime(2026, 9, 8, 20, 0, 5, tzinfo=UTC),
            datetime(2026, 9, 8, 20, 0, 4, 999999, tzinfo=UTC),
        )
