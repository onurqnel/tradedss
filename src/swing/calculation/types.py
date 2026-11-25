"""Nominal data contracts only; no parsing, conversion, or numeric computation.

Validated construction lives in `contracts.py`, which binds the decimal-v1 and utc-v1
policy functions at the input boundary; these classes carry fields and nothing else, but
for the market gate's (status, reason) pair, which `MarketLegs` reads from its two legs.
Beside them, the `UNIT_*` strings are the one unit vocabulary of `ComputedNumericResult.unit`,
`ThresholdValue.unit` and `ContextValue.unit`: plain constants without behaviour; `date`
marks the context block's one non-numeric entry.
"""

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from enum import IntEnum, StrEnum
from typing import Final, final

from swing.calculation.reasons import (
    EventKind,
    FunnelStep,
    ReasonCode,
    ReclaimState,
    Stage,
    StageStatus,
)

UNIT_PRICE: Final = "price"
UNIT_RATIO: Final = "ratio"
UNIT_USD: Final = "usd"
UNIT_SESSIONS: Final = "sessions"
UNIT_COUNT: Final = "count"
UNIT_FLAG: Final = "flag"
UNIT_RANK: Final = "rank"
UNIT_DATE: Final = "date"


@final
@dataclass(frozen=True, slots=True)
class LLMExtractedRawData:
    """Untrusted claim tied to source evidence; a number in text is still text."""

    source_revision_id: str
    extraction_run_id: str
    raw_value_text: str
    evidence_start: int
    evidence_end: int
    published_at: datetime | None
    received_at: datetime


@final
@dataclass(frozen=True, slots=True)
class ComputedNumericResult:
    """Code-produced value tied to a run; never constructed by parsing an LLM claim."""

    feature_name: str
    value: Decimal
    unit: str
    instrument_id: str
    calculation_run_id: str
    dataset_manifest_id: str
    setup_version: str
    as_of: datetime


class PriceBasis(StrEnum):
    """Which basis a bar carries; the three are never mixed."""

    SPLIT_ADJUSTED = "split_adjusted"
    TOTAL_RETURN = "total_return"
    RAW = "raw"


class Timeframe(StrEnum):
    MINUTE = "1m"
    THIRTY_MINUTE = "30m"
    DAY = "1d"


class QualityStatus(StrEnum):
    OK = "ok"
    SUSPECT = "suspect"
    REJECTED = "rejected"


class SessionKind(StrEnum):
    REGULAR = "regular"
    EARLY_CLOSE = "early_close"
    HOLIDAY = "holiday"


class InputKind(StrEnum):
    """The `input_kind` vocabulary of `schemas/dataset-manifest.schema.json`, owned here: the
    schema enum, the ingestion table and both dispatches are pinned to it."""

    INSTRUMENT_FILE = "instrument_file"
    IDENTIFIER_HISTORY_FILE = "identifier_history_file"
    SECTOR_MEMBERSHIP_FILE = "sector_membership_file"
    INDEX_MEMBERSHIP_FILE = "index_membership_file"
    BAR_FILE = "bar_file"
    NOTE = "note"
    CLAIM = "claim"


class RunMode(IntEnum):
    """`calculation_run.run_mode`; the MVP writes only ORIGINAL."""

    ORIGINAL = 1
    NEW_RULE_EXPERIMENT = 2
    LATER_ACQUIRED_HISTORY = 3


@final
@dataclass(frozen=True, slots=True)
class Instrument:
    """Stable identity; the symbol is never the identity."""

    instrument_id: str
    instrument_type: str
    currency: str
    issuer_name: str | None


@final
@dataclass(frozen=True, slots=True)
class IdentifierHistory:
    """A dated symbol/exchange binding; `known_at` is when the binding was learned."""

    instrument_id: str
    symbol: str
    exchange: str
    valid_from: datetime
    valid_to: datetime | None
    known_at: datetime
    source: str
    mapping_version: str


@final
@dataclass(frozen=True, slots=True)
class SectorMembership:
    instrument_id: str
    sector: str
    valid_from: datetime
    valid_to: datetime | None
    known_at: datetime
    source: str
    mapping_version: str


@final
@dataclass(frozen=True, slots=True)
class IndexMembership:
    """A dated index binding (design 07 "Universe"); `known_at` is when it was learned and
    the source names the list, so no mapping version is carried."""

    instrument_id: str
    index_id: str
    valid_from: datetime
    valid_to: datetime | None
    known_at: datetime
    source: str


@final
@dataclass(frozen=True, slots=True)
class MarketSession:
    """One exchange session; the local date is separate from the UTC open/close instants."""

    exchange: str
    session_date: date
    session_kind: SessionKind
    open_at: datetime | None
    close_at: datetime | None
    calendar_version: str
    tzdata_version: str


@final
@dataclass(frozen=True, slots=True)
class RawObjectRef:
    """A content-addressed raw object; the hash is over the unmodified bytes."""

    content_hash: str
    uri: str
    provider: str
    media_type: str
    byte_length: int
    received_at: datetime
    ready_at: datetime


@final
@dataclass(frozen=True, slots=True)
class BarKey:
    """The logical bar key; a revision carries its own identity separately."""

    instrument_id: str
    feed: str
    timeframe: Timeframe
    interval_start: datetime
    price_basis: PriceBasis


@final
@dataclass(frozen=True, slots=True)
class BarRevision:
    """One observed revision of a bar; a correction never replaces its predecessor."""

    key: BarKey
    interval_end: datetime
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    volume: Decimal
    is_closed: bool
    quality_status: QualityStatus
    provider_available_at: datetime | None
    received_at: datetime
    ready_at: datetime
    raw_object_hash: str
    content_hash: str


@final
@dataclass(frozen=True, slots=True)
class SetupVersion:
    setup_id: str
    setup_version: str
    definition_hash: str
    approved_by: str | None
    effective_from: datetime


@final
@dataclass(frozen=True, slots=True)
class SetupInstance:
    """A setup on one instrument; pivot, boundary and epsilon are contract-boundary values.

    `previous_session_low` is `d`'s split-adjusted low, the session before the one the setup is
    watched in: frozen at stage 5 under the `gates` key (design 07 "Stop reference levels") as a
    contract-boundary value, else None. It is shown beside the event only; nothing compares it.
    """

    setup_instance_id: str
    setup_id: str
    setup_version: str
    instrument_id: str
    calculation_run_id: str
    pivot: Decimal
    invalidation_boundary: Decimal
    epsilon: Decimal
    as_of: datetime
    created_at: datetime
    expires_at: datetime
    previous_session_low: Decimal | None = None


@final
@dataclass(frozen=True, slots=True)
class DatasetManifestInput:
    input_kind: InputKind
    input_ref: str
    content_hash: str


@final
@dataclass(frozen=True, slots=True)
class DatasetManifest:
    """The hashed identity of a dataset; `feed` names the feed its bars are stored under."""

    dataset_id: str
    dataset_version: str
    coverage_start: date
    coverage_end: date
    feed: str
    instrument_ids: tuple[str, ...]
    inputs: tuple[DatasetManifestInput, ...]
    numeric_policy_version: str
    time_policy_version: str
    manifest_hash: str


@final
@dataclass(frozen=True, slots=True)
class CalculationRunManifest:
    """What a run depends on; the run's own id, clock times and result hash stay outside."""

    run_mode: RunMode
    as_of: datetime
    dataset_manifest_hash: str
    setup_id: str
    setup_version: str
    setup_definition_hash: str
    code_revision: str
    code_revision_dirty: bool
    dependency_lock_hash: str
    configuration_hash: str
    numeric_policy_version: str
    time_policy_version: str
    calendar_version: str | None
    tzdata_version: str | None
    canonical_output_contract_version: str
    manifest_hash: str


@final
@dataclass(frozen=True, slots=True)
class IngestionAttempt:
    """One attempt to load one raw object; a rejected file keeps its object and its error."""

    raw_object_hash: str
    input_kind: InputKind
    feed: str | None
    grammar_version: str
    started_at: datetime
    finished_at: datetime
    status: str
    rows_read: int
    revisions_inserted: int
    revisions_existing: int
    error: str | None


@final
@dataclass(frozen=True, slots=True)
class SourceRecord:
    """A text source with its four recorded rights decisions."""

    source_id: str
    platform: str
    platform_user_id: str
    display_name: str | None
    rights_collection: bool
    rights_model_transmission: bool
    rights_storage: bool
    rights_display: bool
    rights_note: str
    rights_decided_at: datetime


@final
@dataclass(frozen=True, slots=True)
class ContentRevision:
    """One observed revision of one piece of content; the bytes are the raw object."""

    content_revision_id: str
    source_id: str
    platform_content_id: str
    language: str
    published_at: datetime | None
    edited_at: datetime | None
    received_at: datetime
    ready_at: datetime
    raw_object_hash: str
    content_hash: str
    retention_until: datetime | None


@final
@dataclass(frozen=True, slots=True)
class ExtractionRun:
    """Run-level extraction metadata; `extractor_type=fixture` names no model or prompt."""

    extraction_run_id: str
    extractor_type: str
    model_identity: str | None
    prompt_version: str | None
    schema_version: str
    input_hash: str
    output_hash: str
    started_at: datetime
    finished_at: datetime


class CorporateActionType(StrEnum):
    SPLIT = "split"
    CASH_DIVIDEND = "cash_dividend"


@final
@dataclass(frozen=True, slots=True)
class CorporateActionRevision:
    """One observed corporate action; `known_at` is when it was learned.

    A split carries `ratio_numerator` new shares per `ratio_denominator` old shares (2:1 is
    2 and 1); a cash dividend carries `amount` per share. The other field stays None.
    """

    instrument_id: str
    action_type: CorporateActionType
    announced_date: date
    effective_date: date
    ratio_numerator: int | None
    ratio_denominator: int | None
    amount: Decimal | None
    currency: str
    known_at: datetime
    source: str


@final
@dataclass(frozen=True, slots=True)
class SessionWindow:
    """A trading session as the daily engine receives it: local date and UTC bounds.

    A run derives the values from the versioned calendar (`session_calendar.session_windows`).
    """

    session_date: date
    open_at: datetime
    close_at: datetime


@final
@dataclass(frozen=True, slots=True)
class ThresholdValue:
    """A versioned threshold as applied, quantized like the value it bounds."""

    name: str
    value: Decimal
    unit: str


@final
@dataclass(frozen=True, slots=True)
class FunnelEvaluation:
    """One stage of one instrument: status, reason, computed values and applied thresholds.

    `values` carry only what could be computed; the names of what could not are in
    `missing`. An UNKNOWN status always names at least one missing feature, and a PASS
    status names nothing missing.
    """

    stage: Stage
    instrument_id: str
    status: StageStatus
    reason_code: ReasonCode | None
    values: tuple[ComputedNumericResult, ...]
    thresholds: tuple[ThresholdValue, ...]
    missing: tuple[str, ...]


@final
@dataclass(frozen=True, slots=True)
class SectorEvaluation:
    """Stage 1 at sector level: relative strength, breadth and the selection outcome."""

    sector: str
    proxy_instrument_id: str | None
    status: StageStatus
    reason_code: ReasonCode | None
    selected: bool
    selection_rank: int | None
    relative_strength: Decimal | None
    breadth: Decimal | None
    member_count: int
    above_count: int | None
    thresholds: tuple[ThresholdValue, ...]


@final
@dataclass(frozen=True, slots=True)
class StageCounts:
    stage: Stage
    passed: int
    failed: int
    unknown: int


@final
@dataclass(frozen=True, slots=True)
class FunnelCount:
    """One step of the gate funnel: how many instruments reached it, and of them how many passed,
    failed or were unknown there."""

    step: FunnelStep
    reached: int
    passed: int
    failed: int
    unknown: int


@final
@dataclass(frozen=True, slots=True)
class GateFunnel:
    """A run's gate funnel: its steps in order and the zero-weight context stages no step reads,
    named beside them. The report shows it; the canonical output holds none of it."""

    steps: tuple[FunnelCount, ...]
    context: tuple[Stage, ...]


@final
@dataclass(frozen=True, slots=True)
class MarketLegs:
    """Each leg of a run's market gate with its own verdict on `d`: the index leg, its close above
    its EMA, and the volatility leg, its close below the maximum. The report shows them; the
    canonical output holds none of it, as with the gate funnel."""

    index: StageStatus
    volatility: StageStatus

    @property
    def pair(self) -> tuple[StageStatus, ReasonCode | None]:
        """The run's (status, reason) pair (design 07 "Market gate"), in the table's order, index
        first, a known failure winning over an unknown value: `MARKET_INDEX_NOT_ABOVE_EMA`, else
        `MARKET_VOLATILITY_NOT_BELOW_MAX`, else `BARS_MISSING` when a leg is UNKNOWN."""
        if self.index is StageStatus.FAIL:
            return StageStatus.FAIL, ReasonCode.MARKET_INDEX_NOT_ABOVE_EMA
        if self.volatility is StageStatus.FAIL:
            return StageStatus.FAIL, ReasonCode.MARKET_VOLATILITY_NOT_BELOW_MAX
        if StageStatus.UNKNOWN in (self.index, self.volatility):
            return StageStatus.UNKNOWN, ReasonCode.BARS_MISSING
        return StageStatus.PASS, None


@final
@dataclass(frozen=True, slots=True)
class MarketGate:
    """A run's market gate as the engine decided it once on `d`: each leg's own verdict, whose
    pair is the (status, reason) stage 5 reads, and the values compared, each quantized once and
    stamped with its index's id or named in `missing`, beside the maximum applied. The report
    builds its market section from it, so an evening with no stage-5 row shows the gate too; the
    canonical output holds none of it, as with the gate funnel."""

    legs: MarketLegs
    values: tuple[ComputedNumericResult, ...]
    thresholds: tuple[ThresholdValue, ...]
    missing: tuple[str, ...]

    @property
    def status(self) -> StageStatus:
        return self.legs.pair[0]

    @property
    def reason_code(self) -> ReasonCode | None:
        return self.legs.pair[1]


@final
@dataclass(frozen=True, slots=True)
class ContextValue:
    """One zero-weight context value of a watchlist row (design 07 "Context (zero weight)"):
    a quantized value, the session date of the largest jump (unit `date`), or None when it cannot
    be determined. Nothing filters, ranks or freezes it."""

    name: str
    value: Decimal | date | None
    unit: str


@final
@dataclass(frozen=True, slots=True)
class WatchlistRow:
    """One ranked candidate with its frozen setup and the four ranking keys.

    The sector relative strength and the base width are None only under the `gates`
    `leader_and_market`, where they are context that may be unknown. Under `move_and_base` the
    sector is context and may be None, there is no relative return, and `ranking_return`, the
    ranking window's total return, ranks; it is None under every other form. `context` holds the
    row's zero-weight context values under a definition with the context section, else None.
    """

    rank: int
    instrument_id: str
    sector: str | None
    sector_relative_strength: Decimal | None
    relative_return: Decimal | None
    base_width: Decimal | None
    median_dollar_volume: Decimal
    setup_instance: SetupInstance
    context: tuple[ContextValue, ...] | None = None
    ranking_return: Decimal | None = None


@final
@dataclass(frozen=True, slots=True)
class GainRank:
    """One universe member's gain rank over one window (design 08 R1): its total return, a
    contract value, and its rank among the members with a known return, 1 the highest, then
    instrument id; both None when the return is unknown. It gates nothing."""

    instrument_id: str
    window: int
    value: Decimal | None
    rank: int | None


@final
@dataclass(frozen=True, slots=True)
class CandidateSnapshot:
    """The daily scan's immutable result: what stage 6 reads and the report renders.

    `calculation_run_id`, `created_at` and the setup-instance ids are execution identity and
    stay outside the canonical document; everything else is semantic and in it, but for each
    setup's `previous_session_low`, which only the reclaim event's document shows.
    `canonical_output_contract_version` names the result document's form, which
    `canonical_result_document` writes beside the snapshot's own document, never inside it:
    `evaluate_daily` sets it from the definition, and the default is the
    `contracts.CANONICAL_OUTPUT_CONTRACT_VERSION` text. `funnel`, the gate funnel `evaluate_daily`
    counts under the definition's `gates` key and None without it, stays outside the canonical
    document too: only the report shows it. So does `market`, the run's market gate under a
    definition with the market section, None without one. `gain_ranks` holds every universe
    member's gain rank over each window under the `gates` `move_and_base`, by window then
    instrument id, and is empty under every other form.
    """

    as_of: datetime
    session_date: date
    next_session_date: date | None
    calculation_run_id: str
    dataset_manifest_hash: str
    setup_id: str
    setup_version: str
    setup_definition_hash: str
    numeric_policy_version: str
    time_policy_version: str
    created_at: datetime
    sectors: tuple[SectorEvaluation, ...]
    evaluations: tuple[FunnelEvaluation, ...]
    stage_counts: tuple[StageCounts, ...]
    watchlist: tuple[WatchlistRow, ...]
    beyond_limit: tuple[str, ...]
    canonical_output_contract_version: str = "canonical-output-v1"
    funnel: GateFunnel | None = None
    market: MarketGate | None = None
    gain_ranks: tuple[GainRank, ...] = ()


@final
@dataclass(frozen=True, slots=True)
class DerivedBar:
    """A bar aggregated from minute revisions; OHLCV stay unquantized.

    `source_hash` is a derived lineage identity, a third family beside the raw content hashes
    and the decimal-v1 value hashes: sha256 over the canonical list of the minute revisions'
    content hashes in interval order. It is never a `bar_revision.content_hash`. The closing
    minute's key and hash name the stored revision whose close ended the interval.
    """

    instrument_id: str
    feed: str
    timeframe: Timeframe
    price_basis: PriceBasis
    interval_start: datetime
    interval_end: datetime
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    volume: Decimal
    received_at: datetime
    ready_at: datetime
    minute_count: int
    source_hash: str
    closing_revision_key: BarKey
    closing_revision_hash: str


@final
@dataclass(frozen=True, slots=True)
class ReclaimInputs:
    """Everything stage 6 may look at; selection by the cutoff happens inside the engine.

    `corporate_actions=None` means no source was supplied, which makes every evaluation
    UNKNOWN; an empty tuple is a source that lists none.
    """

    snapshot: CandidateSnapshot
    sessions: tuple[SessionWindow, ...]
    bars: tuple[BarRevision, ...]
    corporate_actions: tuple[CorporateActionRevision, ...] | None
    feed: str
    price_basis: PriceBasis


@final
@dataclass(frozen=True, slots=True)
class BarObservation:
    """One closed 30-minute bar the state machine consumed and the state it left."""

    interval_start: datetime
    interval_end: datetime
    close: Decimal
    state: ReclaimState


@final
@dataclass(frozen=True, slots=True)
class ReferenceLevels:
    """The values beside a v2 reclaim event (design 07 "Stop reference levels"): the lowest
    raw minute low and the session VWAP from the open through the triggering interval, and `d`'s
    low frozen at stage 5. Contract-boundary values; the VWAP is None when no share traded."""

    session_low_to_signal: Decimal
    previous_session_low: Decimal
    session_vwap_to_signal: Decimal | None


@final
@dataclass(frozen=True, slots=True)
class SignalEvent:
    """The single reclaim event of a frozen setup (design 03) with its bar lineage.

    `idempotency_key` identifies the setup instance's event (setup identity, cutoff, expiry,
    pivot, epsilon); the triggering interval and revisions are provenance. The `reference_levels`
    beside a v2 event are computed values outside the key, None under an instance without a
    frozen low. `calculation_run_id` and `setup_instance_id` are execution identity and stay
    outside the canonical document. `signal_event_document` refuses an event whose key its own
    fields do not reproduce.
    """

    event_kind: EventKind
    instrument_id: str
    setup_id: str
    setup_version: str
    setup_definition_hash: str
    setup_as_of: datetime
    expires_at: datetime
    pivot: Decimal
    epsilon: Decimal
    session_date: date
    interval_start: datetime
    interval_end: datetime
    event_time: datetime
    ready_at: datetime
    close: Decimal
    feed: str
    price_basis: PriceBasis
    timeframe: Timeframe
    bar_source_hash: str
    closing_revision_key: BarKey
    closing_revision_hash: str
    idempotency_key: str
    calculation_run_id: str
    setup_instance_id: str
    reference_levels: ReferenceLevels | None = None


@final
@dataclass(frozen=True, slots=True)
class ReclaimEvaluation:
    """Stage 6 of one watchlist row: state, outcome, the bars consumed and the events.

    UNKNOWN always names what is missing: the pending interval starts, the corporate-action
    source or the session. `bars` stops at a terminal state.
    """

    instrument_id: str
    rank: int
    state: ReclaimState
    status: StageStatus
    reason_code: ReasonCode | None
    missing: tuple[str, ...]
    intervals_expected: int
    intervals_available: int
    bars: tuple[BarObservation, ...]
    events: tuple[SignalEvent, ...]


@final
@dataclass(frozen=True, slots=True)
class ReclaimSnapshot:
    """The stage-6 result at one cutoff; run id and `created_at` stay outside the document."""

    as_of: datetime
    session_date: date | None
    calculation_run_id: str
    created_at: datetime
    feed: str
    price_basis: PriceBasis
    timeframe: Timeframe
    evaluations: tuple[ReclaimEvaluation, ...]
    events: tuple[SignalEvent, ...]


@final
@dataclass(frozen=True, slots=True)
class EvaluationResult:
    """The daily snapshot and, when stage 6 ran, its reclaim snapshot."""

    snapshot: CandidateSnapshot
    reclaim: ReclaimSnapshot | None
