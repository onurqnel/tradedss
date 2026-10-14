"""Validated construction of the #1 contracts and their canonical hash forms.

This module is the input boundary where decimal-v1 (`numeric.py`) and utc-v1
(`timebase.py`) are applied: every instant passes `to_utc_instant`, every market number
enters as `MarketDecimalText` through `to_policy_decimal`, and contract-boundary values
are fixed by `quantize_contract_value`. It is pure: no network, database, file system or
clock.
"""

import dataclasses
import hashlib
import json
import re
from collections.abc import Mapping, Sequence
from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from typing import Final

from swing.calculation.numeric import (
    CONTRACT_QUANTUM,
    NUMERIC_POLICY_VERSION,
    MarketDecimalText,
    quantize_contract_value,
    to_policy_decimal,
)
from swing.calculation.timebase import (
    TIME_POLICY_VERSION,
    canonical_instant_text,
    to_optional_utc_instant,
    to_utc_instant,
)
from swing.calculation.types import (
    BarKey,
    BarRevision,
    CalculationRunManifest,
    ContentRevision,
    CorporateActionRevision,
    CorporateActionType,
    DatasetManifest,
    DatasetManifestInput,
    ExtractionRun,
    IdentifierHistory,
    IndexMembership,
    IngestionAttempt,
    InputKind,
    Instrument,
    MarketSession,
    PriceBasis,
    QualityStatus,
    RawObjectRef,
    RunMode,
    SectorMembership,
    SessionKind,
    SetupInstance,
    SetupVersion,
    SourceRecord,
    Timeframe,
)

CANONICAL_OUTPUT_CONTRACT_VERSION: Final = "canonical-output-v1"
"""Names the canonical result form (#5/#6 compare it) of a definition without the `gates` key;
a run manifest names the version its result carries, this one or v2 below (#39)."""
CANONICAL_OUTPUT_V2_CONTRACT_VERSION: Final = "canonical-output-v2"
"""The result form under the `gates` `leader_and_market` (#36, design 07 "Output and data
contracts"): v1's document with nullable watchlist values, the reference levels beside each event
(#38) and, under the context section (#37), a context block on each row; `evaluate_daily` names it
on the snapshot."""

type CanonicalValue = str | int | bool | None | list[CanonicalValue] | dict[str, CanonicalValue]

_SHA256_HEX: Final = re.compile(r"^[0-9a-f]{64}$")
_GIT_COMMIT_HEX: Final = re.compile(r"^[0-9a-f]{40}$")
_MIN_EXPONENT: Final = int(CONTRACT_QUANTUM.as_tuple().exponent)
"""The decimal-v1 quantum as an exponent (-8): a value written with more decimals is refused
where it enters, the ingestion grammar's bound applied to OHLCV (`make_bar_revision`), the
dividend amount (`make_corporate_action_revision`) and every setup threshold (`setup._decimal`,
#15), so none of these three sites admits a finer value than the file grammars do, nor a wider
one than decimal-v1 renders; a computed setup value (`make_setup_instance`) is quantized
instead."""
_KEY_SEPARATOR: Final = "|"
"""The join of `bar_logical_key_text`; no key part may contain it, so the text is injective."""


class ContractError(ValueError):
    """A value violates a #1 contract rule that is not a decimal-v1 or utc-v1 rule."""


def canonical_json_bytes(document: Mapping[str, CanonicalValue]) -> bytes:
    """Sorted keys, no whitespace, ASCII escapes, UTF-8: one byte form per document."""
    return json.dumps(document, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode(
        "utf-8"
    )


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def bar_content_hash(
    *,
    open_text: MarketDecimalText,
    high_text: MarketDecimalText,
    low_text: MarketDecimalText,
    close_text: MarketDecimalText,
    volume_text: MarketDecimalText,
    is_closed: bool,
) -> str:
    """Hash the source texts as received, never a quantized or normalised value."""
    document: dict[str, CanonicalValue] = {
        "open": str(open_text),
        "high": str(high_text),
        "low": str(low_text),
        "close": str(close_text),
        "volume": str(volume_text),
        "is_closed": is_closed,
    }
    return sha256_hex(canonical_json_bytes(document))


def bar_logical_key_text(key: BarKey) -> str:
    """The manifest `input_ref` form of a logical bar key; no part contains the separator."""
    return _KEY_SEPARATOR.join(
        (
            key.instrument_id,
            key.feed,
            key.timeframe.value,
            canonical_instant_text(key.interval_start),
            key.price_basis.value,
        )
    )


def make_instrument(
    *, instrument_id: str, instrument_type: str, currency: str, issuer_name: str | None
) -> Instrument:
    return Instrument(
        instrument_id=_require_key_text("instrument_id", instrument_id),
        instrument_type=require_text("instrument_type", instrument_type),
        currency=require_text("currency", currency),
        issuer_name=optional_text("issuer_name", issuer_name),
    )


def make_identifier_history(
    *,
    instrument_id: str,
    symbol: str,
    exchange: str,
    valid_from: datetime,
    valid_to: datetime | None,
    known_at: datetime,
    source: str,
    mapping_version: str,
) -> IdentifierHistory:
    start, end = _validity_window(valid_from, valid_to)
    return IdentifierHistory(
        instrument_id=_require_key_text("instrument_id", instrument_id),
        symbol=require_text("symbol", symbol),
        exchange=require_text("exchange", exchange),
        valid_from=start,
        valid_to=end,
        known_at=to_utc_instant(known_at),
        source=require_text("source", source),
        mapping_version=require_text("mapping_version", mapping_version),
    )


def make_sector_membership(
    *,
    instrument_id: str,
    sector: str,
    valid_from: datetime,
    valid_to: datetime | None,
    known_at: datetime,
    source: str,
    mapping_version: str,
) -> SectorMembership:
    start, end = _validity_window(valid_from, valid_to)
    return SectorMembership(
        instrument_id=_require_key_text("instrument_id", instrument_id),
        sector=require_text("sector", sector),
        valid_from=start,
        valid_to=end,
        known_at=to_utc_instant(known_at),
        source=require_text("source", source),
        mapping_version=require_text("mapping_version", mapping_version),
    )


def make_index_membership(
    *,
    instrument_id: str,
    index_id: str,
    valid_from: datetime,
    valid_to: datetime | None,
    known_at: datetime,
    source: str,
) -> IndexMembership:
    start, end = _validity_window(valid_from, valid_to)
    return IndexMembership(
        instrument_id=_require_key_text("instrument_id", instrument_id),
        index_id=require_text("index_id", index_id),
        valid_from=start,
        valid_to=end,
        known_at=to_utc_instant(known_at),
        source=require_text("source", source),
    )


def make_market_session(
    *,
    exchange: str,
    session_date: date,
    session_kind: SessionKind,
    open_at: datetime | None,
    close_at: datetime | None,
    calendar_version: str,
    tzdata_version: str,
) -> MarketSession:
    """A holiday has no instants; every other kind has an open strictly before its close."""
    _require_calendar_date("session_date", session_date)
    kind = _vocabulary(SessionKind, "session_kind", session_kind)
    open_instant = to_optional_utc_instant(open_at)
    close_instant = to_optional_utc_instant(close_at)
    if kind is SessionKind.HOLIDAY:
        if open_instant is not None or close_instant is not None:
            raise ContractError("a holiday session carries no open or close instant")
    else:
        if open_instant is None or close_instant is None:
            raise ContractError(f"a {kind.value} session needs both open_at and close_at")
        if close_instant <= open_instant:
            raise ContractError("close_at must be after open_at")
    return MarketSession(
        exchange=require_text("exchange", exchange),
        session_date=session_date,
        session_kind=kind,
        open_at=open_instant,
        close_at=close_instant,
        calendar_version=require_text("calendar_version", calendar_version),
        tzdata_version=require_text("tzdata_version", tzdata_version),
    )


def make_raw_object_ref(
    *,
    content_hash: str,
    uri: str,
    provider: str,
    media_type: str,
    byte_length: int,
    received_at: datetime,
    ready_at: datetime,
) -> RawObjectRef:
    if isinstance(byte_length, bool) or not isinstance(byte_length, int) or byte_length < 0:
        raise ContractError("byte_length must be a non-negative int")
    received, ready = _receipt_window(received_at, ready_at)
    return RawObjectRef(
        content_hash=require_sha256("content_hash", content_hash),
        uri=require_text("uri", uri),
        provider=require_text("provider", provider),
        media_type=require_text("media_type", media_type),
        byte_length=byte_length,
        received_at=received,
        ready_at=ready,
    )


def make_bar_key(
    *,
    instrument_id: str,
    feed: str,
    timeframe: Timeframe,
    interval_start: datetime,
    price_basis: PriceBasis,
) -> BarKey:
    return BarKey(
        instrument_id=_require_key_text("instrument_id", instrument_id),
        feed=_require_key_text("feed", feed),
        timeframe=_vocabulary(Timeframe, "timeframe", timeframe),
        interval_start=to_utc_instant(interval_start),
        price_basis=_vocabulary(PriceBasis, "price_basis", price_basis),
    )


def make_bar_revision(
    key: BarKey,
    *,
    interval_end: datetime,
    open_text: MarketDecimalText,
    high_text: MarketDecimalText,
    low_text: MarketDecimalText,
    close_text: MarketDecimalText,
    volume_text: MarketDecimalText,
    is_closed: bool,
    quality_status: QualityStatus,
    provider_available_at: datetime | None,
    received_at: datetime,
    ready_at: datetime,
    raw_object_hash: str,
) -> BarRevision:
    """Read OHLCV through decimal-v1 without quantizing; hash the source texts.

    A closed revision is ready no earlier than its interval ends (decided with #4): a
    "closed" bar that is usable before its interval is over would let stage 6 trigger
    before the close it claims to report. No value has more than eight decimals (decided
    with #12): the canonical document renders eight, so a finer value would let a state
    rest on a close the document cannot show.
    """
    if not isinstance(is_closed, bool):
        raise ContractError("is_closed must be a bool")
    end = to_utc_instant(interval_end)
    if end <= key.interval_start:
        raise ContractError("interval_end must be after interval_start")
    open_value = require_contract_decimals("open", to_policy_decimal(open_text))
    high = require_contract_decimals("high", to_policy_decimal(high_text))
    low = require_contract_decimals("low", to_policy_decimal(low_text))
    close = require_contract_decimals("close", to_policy_decimal(close_text))
    volume = require_contract_decimals("volume", to_policy_decimal(volume_text))
    if low > high:
        raise ContractError("low must not exceed high")
    if not (low <= open_value <= high and low <= close <= high):
        raise ContractError("open and close must lie within [low, high]")
    if volume < 0:
        raise ContractError("volume must not be negative")
    received, ready = _receipt_window(received_at, ready_at)
    if is_closed and ready < end:
        raise ContractError("a closed revision cannot be ready before its interval_end")
    return BarRevision(
        key=key,
        interval_end=end,
        open=open_value,
        high=high,
        low=low,
        close=close,
        volume=volume,
        is_closed=is_closed,
        quality_status=_vocabulary(QualityStatus, "quality_status", quality_status),
        provider_available_at=to_optional_utc_instant(provider_available_at),
        received_at=received,
        ready_at=ready,
        raw_object_hash=require_sha256("raw_object_hash", raw_object_hash),
        content_hash=bar_content_hash(
            open_text=open_text,
            high_text=high_text,
            low_text=low_text,
            close_text=close_text,
            volume_text=volume_text,
            is_closed=is_closed,
        ),
    )


def make_setup_version(
    *,
    setup_id: str,
    setup_version: str,
    definition_hash: str,
    approved_by: str | None,
    effective_from: datetime,
) -> SetupVersion:
    return SetupVersion(
        setup_id=require_text("setup_id", setup_id),
        setup_version=require_text("setup_version", setup_version),
        definition_hash=require_sha256("definition_hash", definition_hash),
        approved_by=optional_text("approved_by", approved_by),
        effective_from=to_utc_instant(effective_from),
    )


def make_setup_instance(
    *,
    setup_instance_id: str,
    setup_id: str,
    setup_version: str,
    instrument_id: str,
    calculation_run_id: str,
    pivot_text: MarketDecimalText,
    invalidation_boundary_text: MarketDecimalText,
    epsilon_text: MarketDecimalText,
    as_of: datetime,
    created_at: datetime,
    expires_at: datetime,
) -> SetupInstance:
    """Pivot, boundary and epsilon are contract-boundary values: eight decimals, half-even."""
    cutoff = to_utc_instant(as_of)
    expiry = to_utc_instant(expires_at)
    if expiry <= cutoff:
        raise ContractError("expires_at must be after as_of")
    return SetupInstance(
        setup_instance_id=require_text("setup_instance_id", setup_instance_id),
        setup_id=require_text("setup_id", setup_id),
        setup_version=require_text("setup_version", setup_version),
        instrument_id=_require_key_text("instrument_id", instrument_id),
        calculation_run_id=require_run_id("calculation_run_id", calculation_run_id),
        pivot=quantize_contract_value(to_policy_decimal(pivot_text)),
        invalidation_boundary=quantize_contract_value(
            to_policy_decimal(invalidation_boundary_text)
        ),
        epsilon=quantize_contract_value(to_policy_decimal(epsilon_text)),
        as_of=cutoff,
        created_at=to_utc_instant(created_at),
        expires_at=expiry,
    )


def make_corporate_action_revision(
    *,
    instrument_id: str,
    action_type: CorporateActionType,
    announced_date: date,
    effective_date: date,
    ratio_numerator: int | None,
    ratio_denominator: int | None,
    amount_text: MarketDecimalText | None,
    currency: str,
    known_at: datetime,
    source: str,
) -> CorporateActionRevision:
    """A split names its share ratio and no amount; a cash dividend the reverse.

    The amount is bounded like OHLCV (#15): at most eight decimals and renderable at the
    28-digit precision, so this constructor admits no finer value than the file grammar does
    and no wider one than decimal-v1 renders.
    """
    kind = _vocabulary(CorporateActionType, "action_type", action_type)
    _require_calendar_date("announced_date", announced_date)
    _require_calendar_date("effective_date", effective_date)
    if effective_date < announced_date:
        raise ContractError("effective_date must not precede announced_date")
    amount = (
        None
        if amount_text is None
        else require_contract_decimals("amount", to_policy_decimal(amount_text))
    )
    if kind is CorporateActionType.SPLIT:
        if ratio_numerator is None or ratio_denominator is None or amount is not None:
            raise ContractError("a split carries a share ratio and no amount")
        for ratio_name, ratio_value in (
            ("ratio_numerator", ratio_numerator),
            ("ratio_denominator", ratio_denominator),
        ):
            if isinstance(ratio_value, bool) or not isinstance(ratio_value, int) or ratio_value < 1:
                raise ContractError(f"{ratio_name} must be a positive int")
    else:
        if ratio_numerator is not None or ratio_denominator is not None or amount is None:
            raise ContractError("a cash dividend carries an amount and no share ratio")
        if amount <= 0:
            raise ContractError("a cash dividend amount must be positive")
    return CorporateActionRevision(
        instrument_id=_require_key_text("instrument_id", instrument_id),
        action_type=kind,
        announced_date=announced_date,
        effective_date=effective_date,
        ratio_numerator=ratio_numerator,
        ratio_denominator=ratio_denominator,
        amount=amount,
        currency=require_text("currency", currency),
        known_at=to_utc_instant(known_at),
        source=require_text("source", source),
    )


def make_dataset_manifest_input(
    *, input_kind: InputKind | str, input_ref: str, content_hash: str
) -> DatasetManifestInput:
    """`input_kind` maps onto `InputKind` (the text of a manifest file or a run record, or the
    member itself); anything else is a `ContractError`. The schema enum guards only files."""
    return DatasetManifestInput(
        input_kind=_vocabulary(InputKind, "input_kind", input_kind),
        input_ref=require_text("input_ref", input_ref),
        content_hash=require_sha256("content_hash", content_hash),
    )


def make_dataset_manifest(
    *,
    dataset_id: str,
    dataset_version: str,
    coverage_start: date,
    coverage_end: date,
    feed: str,
    instrument_ids: Sequence[str],
    inputs: Sequence[DatasetManifestInput],
    numeric_policy_version: str,
    time_policy_version: str,
) -> DatasetManifest:
    """Members and inputs are sorted so the hash does not depend on arrival order.

    The feed is hashed (2026-09-13): the same files loaded under another feed are another
    bar set, so they must be another dataset identity.
    """
    _require_calendar_date("coverage_start", coverage_start)
    _require_calendar_date("coverage_end", coverage_end)
    if coverage_end < coverage_start:
        raise ContractError("coverage_end must not precede coverage_start")
    _require_policy_versions(numeric_policy_version, time_policy_version)
    if isinstance(instrument_ids, str | bytes):
        raise ContractError("instrument_ids must be a sequence of instrument ids, not one text")
    ids = tuple(sorted(_require_key_text("instrument_id", value) for value in instrument_ids))
    if len(set(ids)) != len(ids):
        raise ContractError("instrument_ids must be unique")
    sorted_inputs = tuple(
        sorted(inputs, key=lambda item: (item.input_kind, item.input_ref, item.content_hash))
    )
    if len(set(sorted_inputs)) != len(sorted_inputs):
        raise ContractError("inputs must be unique")
    manifest = DatasetManifest(
        dataset_id=require_text("dataset_id", dataset_id),
        dataset_version=require_text("dataset_version", dataset_version),
        coverage_start=coverage_start,
        coverage_end=coverage_end,
        feed=_require_key_text("feed", feed),
        instrument_ids=ids,
        inputs=sorted_inputs,
        numeric_policy_version=numeric_policy_version,
        time_policy_version=time_policy_version,
        manifest_hash="",
    )
    return dataclasses.replace(
        manifest,
        manifest_hash=sha256_hex(canonical_json_bytes(dataset_manifest_document(manifest))),
    )


def dataset_manifest_document(manifest: DatasetManifest) -> dict[str, CanonicalValue]:
    """The hashed document; `manifest_hash` itself is not part of it."""
    input_documents: list[CanonicalValue] = [
        {
            "input_kind": item.input_kind,
            "input_ref": item.input_ref,
            "content_hash": item.content_hash,
        }
        for item in manifest.inputs
    ]
    return {
        "dataset_id": manifest.dataset_id,
        "dataset_version": manifest.dataset_version,
        "coverage_start": manifest.coverage_start.isoformat(),
        "coverage_end": manifest.coverage_end.isoformat(),
        "feed": manifest.feed,
        "instrument_ids": list(manifest.instrument_ids),
        "inputs": input_documents,
        "numeric_policy_version": manifest.numeric_policy_version,
        "time_policy_version": manifest.time_policy_version,
    }


def make_calculation_run_manifest(
    *,
    run_mode: RunMode,
    as_of: datetime,
    dataset_manifest_hash: str,
    setup_id: str,
    setup_version: str,
    setup_definition_hash: str,
    code_revision: str,
    code_revision_dirty: bool,
    dependency_lock_hash: str,
    configuration_hash: str,
    numeric_policy_version: str,
    time_policy_version: str,
    calendar_version: str | None,
    tzdata_version: str | None,
    canonical_output_contract_version: str,
) -> CalculationRunManifest:
    """A dirty working tree is recorded as such; it is never presented as the clean commit."""
    if not isinstance(code_revision_dirty, bool):
        raise ContractError("code_revision_dirty must be a bool")
    if not isinstance(code_revision, str) or _GIT_COMMIT_HEX.fullmatch(code_revision) is None:
        raise ContractError("code_revision must be a full 40-character lowercase commit hash")
    _require_policy_versions(numeric_policy_version, time_policy_version)
    manifest = CalculationRunManifest(
        run_mode=_run_mode(run_mode),
        as_of=to_utc_instant(as_of),
        dataset_manifest_hash=require_sha256("dataset_manifest_hash", dataset_manifest_hash),
        setup_id=require_text("setup_id", setup_id),
        setup_version=require_text("setup_version", setup_version),
        setup_definition_hash=require_sha256("setup_definition_hash", setup_definition_hash),
        code_revision=code_revision,
        code_revision_dirty=code_revision_dirty,
        dependency_lock_hash=require_sha256("dependency_lock_hash", dependency_lock_hash),
        configuration_hash=require_sha256("configuration_hash", configuration_hash),
        numeric_policy_version=numeric_policy_version,
        time_policy_version=time_policy_version,
        calendar_version=optional_text("calendar_version", calendar_version),
        tzdata_version=optional_text("tzdata_version", tzdata_version),
        canonical_output_contract_version=require_text(
            "canonical_output_contract_version", canonical_output_contract_version
        ),
        manifest_hash="",
    )
    document = calculation_run_manifest_document(manifest)
    return dataclasses.replace(manifest, manifest_hash=sha256_hex(canonical_json_bytes(document)))


def calculation_run_manifest_document(
    manifest: CalculationRunManifest,
) -> dict[str, CanonicalValue]:
    """The hashed document: run id, clock times and the result hash are never in it."""
    return {
        "run_mode": int(manifest.run_mode),
        "as_of": canonical_instant_text(manifest.as_of),
        "dataset_manifest_hash": manifest.dataset_manifest_hash,
        "setup_id": manifest.setup_id,
        "setup_version": manifest.setup_version,
        "setup_definition_hash": manifest.setup_definition_hash,
        "code_revision": manifest.code_revision,
        "code_revision_dirty": manifest.code_revision_dirty,
        "dependency_lock_hash": manifest.dependency_lock_hash,
        "configuration_hash": manifest.configuration_hash,
        "numeric_policy_version": manifest.numeric_policy_version,
        "time_policy_version": manifest.time_policy_version,
        "calendar_version": manifest.calendar_version,
        "tzdata_version": manifest.tzdata_version,
        "canonical_output_contract_version": manifest.canonical_output_contract_version,
    }


def _require_policy_versions(numeric_policy_version: str, time_policy_version: str) -> None:
    if numeric_policy_version != NUMERIC_POLICY_VERSION:
        raise ContractError(
            f"numeric_policy_version must be {NUMERIC_POLICY_VERSION!r}, "
            f"not {numeric_policy_version!r}"
        )
    if time_policy_version != TIME_POLICY_VERSION:
        raise ContractError(
            f"time_policy_version must be {TIME_POLICY_VERSION!r}, not {time_policy_version!r}"
        )


def _require_key_text(name: str, value: str) -> str:
    """A logical-key part: non-empty and free of the `|` that `bar_logical_key_text` joins
    with, so the key text is injective over valid keys (issue #12). Every constructor that
    names an instrument applies it, so one id is valid or refused everywhere."""
    text = require_text(name, value)
    if _KEY_SEPARATOR in text:
        raise ContractError(
            f"{name} must not contain '{_KEY_SEPARATOR}', the logical key separator"
        )
    return text


def require_contract_decimals(name: str, value: Decimal) -> Decimal:
    """Refuse a value written with more decimals than decimal-v1 renders, and one too wide to
    be rendered at all (`quantize_contract_value` raises); the value itself stays unquantized.
    Shared by the bar and corporate-action constructors and the setup definition (#15)."""
    exponent = value.as_tuple().exponent
    if isinstance(exponent, int) and exponent < _MIN_EXPONENT:
        raise ContractError(
            f"{name} {value!s} has more than eight decimals; decimal-v1 renders eight"
        )
    quantize_contract_value(value)
    return value


def require_text(name: str, value: str) -> str:
    """A non-empty string; shared by every contract and the setup definition (#10)."""
    if not isinstance(value, str) or value == "":
        raise ContractError(f"{name} must be a non-empty string")
    return value


def optional_text(name: str, value: str | None) -> str | None:
    return None if value is None else require_text(name, value)


def require_run_id(name: str, value: str) -> str:
    """A calculation run id: non-empty and free of the ':' that joins `setup_instance_id` as
    `<calculation_run_id>:<instrument_id>`, so the first ':' of a stored instance id splits it
    back and the join is injective (issue #5, folded from the #12 review)."""
    text = require_text(name, value)
    if ":" in text:
        raise ContractError(f"{name} must not contain ':', the separator of setup_instance_id")
    return text


def _require_calendar_date(name: str, value: date) -> date:
    """A local calendar date; a `datetime` is a `date` subclass and would hash as an instant."""
    if not isinstance(value, date) or isinstance(value, datetime):
        raise ContractError(f"{name} is a local calendar date, not an instant")
    return value


def _vocabulary[E: Enum](vocabulary: type[E], name: str, value: object) -> E:
    """Map a value onto its enum; a value outside the vocabulary is a contract error."""
    try:
        return vocabulary(value)
    except ValueError as error:
        raise ContractError(f"{name} must be one of {[m.value for m in vocabulary]}") from error


def _run_mode(value: object) -> RunMode:
    """`RunMode` is an `IntEnum`: a bool or float would coerce, so only an int is accepted."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise ContractError("run_mode must be an int run mode")
    return _vocabulary(RunMode, "run_mode", value)


def require_sha256(name: str, value: str) -> str:
    """A lowercase sha256 hex digest; shared with the run record (#12)."""
    if not isinstance(value, str) or _SHA256_HEX.fullmatch(value) is None:
        raise ContractError(f"{name} must be a 64-character lowercase sha256 hex digest")
    return value


def _validity_window(
    valid_from: datetime, valid_to: datetime | None
) -> tuple[datetime, datetime | None]:
    start = to_utc_instant(valid_from)
    end = to_optional_utc_instant(valid_to)
    if end is not None and end <= start:
        raise ContractError("valid_to must be after valid_from")
    return start, end


def _receipt_window(received_at: datetime, ready_at: datetime) -> tuple[datetime, datetime]:
    received = to_utc_instant(received_at)
    ready = to_utc_instant(ready_at)
    if ready < received:
        raise ContractError("ready_at must not precede received_at")
    return received, ready


def make_ingestion_attempt(
    *,
    raw_object_hash: str,
    input_kind: InputKind | str,
    feed: str | None,
    grammar_version: str,
    started_at: datetime,
    finished_at: datetime,
    status: str,
    rows_read: int,
    revisions_inserted: int,
    revisions_existing: int,
    error: str | None,
) -> IngestionAttempt:
    if status not in ("succeeded", "rejected"):
        raise ContractError("status must be 'succeeded' or 'rejected'")
    if (status == "rejected") != (error is not None):
        raise ContractError("a rejected attempt carries an error text and a succeeded one none")
    start = to_utc_instant(started_at)
    end = to_utc_instant(finished_at)
    if end < start:
        raise ContractError("finished_at must not precede started_at")
    for name, value in (
        ("rows_read", rows_read),
        ("revisions_inserted", revisions_inserted),
        ("revisions_existing", revisions_existing),
    ):
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise ContractError(f"{name} must be a non-negative int")
    return IngestionAttempt(
        raw_object_hash=require_sha256("raw_object_hash", raw_object_hash),
        input_kind=_vocabulary(InputKind, "input_kind", input_kind),
        feed=optional_text("feed", feed),
        grammar_version=require_text("grammar_version", grammar_version),
        started_at=start,
        finished_at=end,
        status=status,
        rows_read=rows_read,
        revisions_inserted=revisions_inserted,
        revisions_existing=revisions_existing,
        error=error,
    )


def make_source_record(
    *,
    source_id: str,
    platform: str,
    platform_user_id: str,
    display_name: str | None,
    rights_collection: bool,
    rights_model_transmission: bool,
    rights_storage: bool,
    rights_display: bool,
    rights_note: str,
    rights_decided_at: datetime,
) -> SourceRecord:
    for name, value in (
        ("rights_collection", rights_collection),
        ("rights_model_transmission", rights_model_transmission),
        ("rights_storage", rights_storage),
        ("rights_display", rights_display),
    ):
        if not isinstance(value, bool):
            raise ContractError(f"{name} must be a bool")
    return SourceRecord(
        source_id=require_text("source_id", source_id),
        platform=require_text("platform", platform),
        platform_user_id=require_text("platform_user_id", platform_user_id),
        display_name=optional_text("display_name", display_name),
        rights_collection=rights_collection,
        rights_model_transmission=rights_model_transmission,
        rights_storage=rights_storage,
        rights_display=rights_display,
        rights_note=require_text("rights_note", rights_note),
        rights_decided_at=to_utc_instant(rights_decided_at),
    )


def make_content_revision(
    *,
    content_revision_id: str,
    source_id: str,
    platform_content_id: str,
    language: str,
    published_at: datetime | None,
    edited_at: datetime | None,
    received_at: datetime,
    ready_at: datetime,
    raw_object_hash: str,
    content_hash: str,
    retention_until: datetime | None,
) -> ContentRevision:
    received, ready = _receipt_window(received_at, ready_at)
    return ContentRevision(
        content_revision_id=require_text("content_revision_id", content_revision_id),
        source_id=require_text("source_id", source_id),
        platform_content_id=require_text("platform_content_id", platform_content_id),
        language=require_text("language", language),
        published_at=to_optional_utc_instant(published_at),
        edited_at=to_optional_utc_instant(edited_at),
        received_at=received,
        ready_at=ready,
        raw_object_hash=require_sha256("raw_object_hash", raw_object_hash),
        content_hash=require_sha256("content_hash", content_hash),
        retention_until=to_optional_utc_instant(retention_until),
    )


def make_extraction_run(
    *,
    extraction_run_id: str,
    extractor_type: str,
    model_identity: str | None,
    prompt_version: str | None,
    schema_version: str,
    input_hash: str,
    output_hash: str,
    started_at: datetime,
    finished_at: datetime,
) -> ExtractionRun:
    """A fixture run names no model and no prompt; it is never presented as an LLM run."""
    if extractor_type not in ("fixture", "llm"):
        raise ContractError("extractor_type must be 'fixture' or 'llm'")
    if (extractor_type == "fixture") != (model_identity is None and prompt_version is None):
        raise ContractError("a fixture run has no model or prompt; an llm run names both")
    start = to_utc_instant(started_at)
    end = to_utc_instant(finished_at)
    if end < start:
        raise ContractError("finished_at must not precede started_at")
    return ExtractionRun(
        extraction_run_id=require_text("extraction_run_id", extraction_run_id),
        extractor_type=extractor_type,
        model_identity=optional_text("model_identity", model_identity),
        prompt_version=optional_text("prompt_version", prompt_version),
        schema_version=require_text("schema_version", schema_version),
        input_hash=require_sha256("input_hash", input_hash),
        output_hash=require_sha256("output_hash", output_hash),
        started_at=start,
        finished_at=end,
    )
