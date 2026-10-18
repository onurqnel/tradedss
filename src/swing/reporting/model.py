"""The report model of issue #5: what a report shows, built from stored typed outputs.

A report is built from the engine's typed result (`EvaluationResult`), the run record that pins
its inputs, the setup the run froze and the provenance the storage layer returned (the raw
inputs of every instrument, the stage-6 finality, the stored signal events). Nothing here
computes an indicator, a threshold, a rank, a state or a finality: every number is a value the
engine computed, rendered in decimal-v1 text by `computed_text`, and a missing value stays a
missing name, never a zero. Every row carries the identifiers of its run, setup, dataset and
code and the raw inputs of its instrument (design 06, criterion 7); a replay row also names the
replay run whose code computed its values, beside the recorded identifiers.

Source notes are a separate section of untrusted text with zero weight: a note is shown only
with a recorded display right and once it was ready at the run's information cutoff, a claim
only once the claim and its extraction were, and a claim's text never becomes a computed cell
(`ComputedText` is minted from computed values only). A replay report is labelled an
observation, never a live entry signal, and a data failure is never an empty result.

A run recorded as `canonical-output-v2` gets `report-v5` (#55): `report-v3`'s keys (#41), the
market gate as stage 5 recorded it, with the engine's own reason and no comparison made here; the
context label on stages 1, 3 and 4 and the pivot distance, the v1 reference label on their
thresholds; a row's block and null values as missing names; the values beside each event; the
gate funnel the engine counted (#54); and each market leg's verdict the engine gave (#55). The
layout follows the recorded contract version, never the setup's id.
"""

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum
from typing import Final, NewType, TypedDict, final

from swing.calculation.contracts import (
    CANONICAL_OUTPUT_V2_CONTRACT_VERSION,
    ContractError,
    bar_logical_key_text,
)
from swing.calculation.numeric import canonical_numeric_text
from swing.calculation.reasons import ReasonCode, Stage, StageStatus
from swing.calculation.setup import (
    MARKET_INDEX_CLOSE,
    MARKET_INDEX_EMA_PREFIX,
    MARKET_REASONS,
    MAX_PIVOT_DISTANCE,
    MAX_VOLATILITY_CLOSE,
    PIVOT_DISTANCE,
    PROXY_SHARE_PREFIX,
    VOLATILITY_CLOSE,
    SetupDefinition,
)
from swing.calculation.timebase import canonical_instant_text
from swing.calculation.types import (
    CandidateSnapshot,
    ComputedNumericResult,
    ContextValue,
    EvaluationResult,
    FunnelEvaluation,
    GateFunnel,
    LLMExtractedRawData,
    ReclaimSnapshot,
    SectorEvaluation,
    SignalEvent,
    ThresholdValue,
    WatchlistRow,
)
from swing.replay.original import ReplayOutcome, ReplayStatus
from swing.replay.record import RunRecord
from swing.reporting.templates import (
    CONTEXT_LABEL,
    EDGE_ABOVE,
    EDGE_BELOW,
    LEVELS_LABEL,
    MARKET_NO_REASON,
    MARKET_NOT_RECORDED,
    PROXY_LABEL,
    REASON_TEXT,
    REFERENCE_LABEL,
    VWAP_LABEL,
    reason_text,
)

REPORT_VERSION: Final = "report-v2"
# the report of a run recorded as `canonical-output-v2`: report-v2's document plus report-v3's keys
# (#41), the gate funnel (#54) and each market leg's verdict (#55); this code writes report-v3 and
# report-v4 no more, older sets keep them
REPORT_V5_VERSION: Final = "report-v5"
# what a v2 run computes as zero-weight context (design 07): stages 1, 3 and 4, and in stage 5 the
# pivot distance with its v1 reference (`PIVOT_DISTANCE`, `MAX_PIVOT_DISTANCE`, the setup module's)
_CONTEXT_STAGES: Final = frozenset({Stage.SECTOR, Stage.CONSOLIDATION, Stage.ACCUMULATION})
FINALITY_STORED: Final = "stored"
FINALITY_DERIVED: Final = "derived, not stored"
REPLAY_NOTE_STATEMENT: Final = (
    "Source notes are not rendered in a replay: the display right is recorded in the database, "
    "which a replay does not read."
)
NO_NOTE_STATEMENT: Final = "The dataset carries no source note."

ComputedText = NewType("ComputedText", str)
"""Decimal-v1 text of a value the engine computed, or the ISO text of a session it chose; never the
text of a claim."""


def computed_text(value: ComputedNumericResult | ThresholdValue | Decimal | date) -> ComputedText:
    """The decimal-v1 text of a computed value, or the ISO text of a session the engine chose
    (#41: the largest jump's date); the only way a computed cell is made."""
    if isinstance(value, datetime):  # a `datetime` is a `date`: utc-v1 owns an instant's text
        raise ContractError(f"a computed cell takes a session date, not an instant: {value!r}")
    if isinstance(value, date):
        return ComputedText(value.isoformat())
    number = value if isinstance(value, Decimal) else value.value
    return ComputedText(canonical_numeric_text(number))


class ReportKind(StrEnum):
    ORIGINAL = "original"
    REPLAY = "replay"


class OutcomeKind(StrEnum):
    """The headline classes: an empty valid result is never a data shortage or failure."""

    CANDIDATES = "candidates"
    VALID_EMPTY = "valid_empty"
    INSUFFICIENT_DATA = "insufficient_data"
    DATA_FAILURE = "data_failure"


# --- inputs the orchestration supplies ----------------------------------------------------


@final
@dataclass(frozen=True, slots=True)
class RawInput:
    """One retained input file of the dataset: its kind, reference and content hash."""

    input_kind: str
    input_ref: str
    content_hash: str


@final
@dataclass(frozen=True, slots=True)
class StoredEventView:
    """How the database holds an event key after the run (original runs only)."""

    signal_event_id: int
    recorded_by_run: str
    recorded_here: bool
    triggering_bar_revision_id: int
    event_time: datetime
    observed_bar_revision_id: int


@final
@dataclass(frozen=True, slots=True)
class Provenance:
    """What the storage layer and the resolved inputs add to a result; data, never computed."""

    raw_inputs: Mapping[str, tuple[RawInput, ...]]
    finality: Mapping[str, bool]
    finality_stored: bool
    events: Mapping[str, StoredEventView]


@final
@dataclass(frozen=True, slots=True)
class NoteInput:
    """The facts the source-note gate reads: the right, the readiness times, the texts."""

    source_id: str
    display_name: str | None
    rights_display: bool
    content_revision_id: str
    published_at: datetime | None
    note_ready_at: datetime
    note_text: str
    claim: LLMExtractedRawData | None
    claim_ready_at: datetime | None
    extraction_finished_at: datetime | None
    extractor_type: str


@final
@dataclass(frozen=True, slots=True)
class ReplayExecution:
    """The replay's own execution identity, kept apart from the recorded run's."""

    calculation_run_id: str
    started_at: datetime
    finished_at: datetime
    code_revision: str
    code_revision_dirty: bool
    dependency_lock_hash: str


# --- the report ----------------------------------------------------------------------------


@final
@dataclass(frozen=True, slots=True)
class ValueCell:
    name: str
    value: ComputedText
    unit: str
    # a report-v3's label on a context value or a v1 reference value (#41), else None
    label: str | None = None


@final
@dataclass(frozen=True, slots=True)
class StageCell:
    stage: str
    status: str
    reason_code: str | None
    reason_text: str | None
    values: tuple[ValueCell, ...]
    thresholds: tuple[ValueCell, ...]
    missing: tuple[str, ...]
    # the context label of a report-v3's stage 1, 3 or 4 (#41), else None
    context: str | None


@final
@dataclass(frozen=True, slots=True)
class ComputedBy:
    """The replay execution that recomputed a row; the row's recorded identifiers stay."""

    calculation_run_id: str
    code_revision: str
    code_revision_dirty: bool
    dependency_lock_hash: str


@final
@dataclass(frozen=True, slots=True)
class RowProvenance:
    """The identifiers every report row carries, and the raw inputs of its instrument.

    `computed_by` is None in an original report, whose recorded run computed the values; in a
    replay it names the replay run and code that recomputed them.
    """

    calculation_run_id: str
    run_manifest_hash: str
    setup_id: str
    setup_version: str
    setup_definition_hash: str
    dataset_id: str
    dataset_version: str
    dataset_manifest_hash: str
    code_revision: str
    code_revision_dirty: bool
    dependency_lock_hash: str
    configuration_hash: str
    snapshot_as_of: str
    as_of: str
    raw_inputs: tuple[RawInput, ...]
    computed_by: ComputedBy | None


@final
@dataclass(frozen=True, slots=True)
class ContextCell:
    """One value of a report-v3 row's context block (#37, #41): eight-decimal text, an ISO date
    or None beside its own name in `missing`, never 0; `label` names what the proxy's value is."""

    name: str
    value: ComputedText | None
    unit: str
    missing: tuple[str, ...]
    label: str | None


@final
@dataclass(frozen=True, slots=True)
class ContextBlock:
    label: str
    values: tuple[ContextCell, ...]


@final
@dataclass(frozen=True, slots=True)
class CandidateRow:
    rank: int
    instrument_id: str
    sector: str
    # None only in a report-v3, its name then in `ranking_missing` (#36, #41)
    sector_relative_strength: ComputedText | None
    relative_return: ComputedText
    base_width: ComputedText | None
    median_dollar_volume: ComputedText
    # report-v3's names of the row's null values (#41), None in a report-v2
    ranking_missing: tuple[str, ...] | None
    context: ContextBlock | None
    setup_instance_id: str
    pivot: ComputedText
    invalidation_boundary: ComputedText
    epsilon: ComputedText
    setup_as_of: str
    expires_at: str
    stages: tuple[StageCell, ...]
    provenance: RowProvenance


@final
@dataclass(frozen=True, slots=True)
class BeyondLimitRow:
    """An instrument that cleared every stage but ranks beyond the row limit (engine order)."""

    instrument_id: str
    reason_code: str
    reason_text: str


@final
@dataclass(frozen=True, slots=True)
class InstrumentRow:
    instrument_id: str
    stages: tuple[StageCell, ...]
    provenance: RowProvenance


@final
@dataclass(frozen=True, slots=True)
class SectorRow:
    sector: str
    proxy_instrument_id: str | None
    status: str
    reason_code: str | None
    reason_text: str | None
    selected: bool
    selection_rank: int | None
    relative_strength: ComputedText | None
    breadth: ComputedText | None
    member_count: int
    above_count: int | None
    thresholds: tuple[ValueCell, ...]
    provenance: RowProvenance
    context: str | None


@final
@dataclass(frozen=True, slots=True)
class StageCountCell:
    stage: str
    passed: int
    failed: int
    unknown: int
    context: str | None


@final
@dataclass(frozen=True, slots=True)
class BarCell:
    interval_start: str
    interval_end: str
    close: ComputedText
    state: str


@final
@dataclass(frozen=True, slots=True)
class StoredEventCell:
    signal_event_id: int
    recorded_by_run: str
    recorded_here: bool
    triggering_bar_revision_id: int
    observed_bar_revision_id: int
    event_time: str
    trigger_moved: bool


@final
@dataclass(frozen=True, slots=True)
class LevelsCell:
    """The values beside a report-v3's reclaim event (#38, #41): reference levels for the trader's
    stop, never a simulated trade; the VWAP is None, named in `missing`, when no share traded."""

    session_low_to_signal: ComputedText
    previous_session_low: ComputedText
    session_vwap_to_signal: ComputedText | None
    missing: tuple[str, ...]
    label: str
    vwap_label: str


@final
@dataclass(frozen=True, slots=True)
class EventCell:
    event_kind: str
    label: str
    instrument_id: str
    event_time: str
    interval_start: str
    interval_end: str
    close: ComputedText
    ready_at: str
    idempotency_key: str
    bar_source_hash: str
    closing_revision_key: str
    closing_revision_hash: str
    stored: StoredEventCell | None
    reference_levels: LevelsCell | None


@final
@dataclass(frozen=True, slots=True)
class ReclaimRow:
    rank: int
    instrument_id: str
    setup_instance_id: str
    state: str
    status: str
    reason_code: str | None
    reason_text: str | None
    missing: tuple[str, ...]
    intervals_expected: int
    intervals_available: int
    final: bool
    finality: str
    bars: tuple[BarCell, ...]
    events: tuple[EventCell, ...]
    provenance: RowProvenance


@final
@dataclass(frozen=True, slots=True)
class ReclaimSection:
    as_of: str
    session_date: str | None
    feed: str
    price_basis: str
    timeframe: str
    rows: tuple[ReclaimRow, ...]


@final
@dataclass(frozen=True, slots=True)
class ClaimSection:
    shown: bool
    statement: str
    raw_value_text: str | None
    evidence_start: int | None
    evidence_end: int | None
    evidence_text: str | None
    extraction_run_id: str
    extractor_type: str


@final
@dataclass(frozen=True, slots=True)
class SourceNoteSection:
    shown: bool
    statement: str
    source_id: str | None
    display_name: str | None
    content_revision_id: str | None
    published_at: str | None
    ready_at: str | None
    text: str | None
    claim: ClaimSection | None


@final
@dataclass(frozen=True, slots=True)
class RunSection:
    calculation_run_id: str
    run_mode: int
    run_manifest_hash: str
    snapshot_as_of: str
    as_of: str
    started_at: str
    finished_at: str | None
    dataset_id: str
    dataset_version: str
    dataset_manifest_hash: str
    feed: str
    setup_id: str
    setup_version: str
    setup_definition_hash: str
    # False when a replay was given a setup file that is not the recorded one: the title,
    # status and approval of the recorded setup are then unknown, never read from that file
    setup_matches_record: bool
    setup_title: str
    setup_status: str
    setup_approved_by: str | None
    setup_approved_at: str | None
    code_revision: str
    code_revision_dirty: bool
    dependency_lock_hash: str
    configuration_hash: str
    numeric_policy_version: str
    time_policy_version: str
    calendar_version: str | None
    tzdata_version: str | None
    canonical_output_contract_version: str
    result_hash: str | None
    calendar_hash: str
    corporate_actions_hash: str | None
    benchmark_instrument_id: str
    sector_proxies: tuple[tuple[str, str], ...]
    dataset_inputs: tuple[RawInput, ...]


@final
@dataclass(frozen=True, slots=True)
class ReplaySection:
    status: str
    problems: tuple[str, ...]
    recorded_result_hash: str | None
    replayed_result_hash: str | None
    resolved_inputs: int
    code_revision_matches: bool | None
    dependency_lock_matches: bool | None
    execution: ReplayExecution


@final
@dataclass(frozen=True, slots=True)
class Outcome:
    kind: OutcomeKind
    headline: str
    notices: tuple[str, ...]


@final
@dataclass(frozen=True, slots=True)
class MarketLeg:
    """One leg of the market gate as stage 5 recorded it (#41): its value and reference, each
    None when stage 5 named it in `missing` instead, and the leg's fixed edge word; `status` is
    the engine's verdict of the leg, as the snapshot carries it, None when it carries none (#55)."""

    value: ValueCell | None
    edge: str
    reference: ValueCell | None
    missing: tuple[str, ...]
    status: str | None


@final
@dataclass(frozen=True, slots=True)
class MarketSection:
    """The market gate of a `report-v3` (#41): the values stage 5 recorded once per run and the
    engine's own verdict, a market reason it recorded, and since `report-v5` each leg's verdict
    (#55); the report compares nothing."""

    statement: str | None
    index: MarketLeg | None
    volatility: MarketLeg | None
    reason_code: str | None
    reason_text: str | None


@final
@dataclass(frozen=True, slots=True)
class Report:
    kind: ReportKind
    version: str
    banner: tuple[str, ...]
    run: RunSection
    replay: ReplaySection | None
    outcome: Outcome
    # None in a report-v2, and in a report-v5 whose replay produced no result
    market: MarketSection | None
    # the engine's gate funnel (#54); None also in a report-v5 whose snapshot carries none
    funnel: GateFunnel | None
    stage_counts: tuple[StageCountCell, ...]
    candidates: tuple[CandidateRow, ...]
    beyond_limit: tuple[BeyondLimitRow, ...]
    instruments: tuple[InstrumentRow, ...]
    sectors: tuple[SectorRow, ...]
    stage_6: ReclaimSection | None
    source_note: SourceNoteSection


# --- builders ------------------------------------------------------------------------------


def build_original_report(
    *,
    record: RunRecord,
    result: EvaluationResult,
    setup: SetupDefinition,
    provenance: Provenance,
    note: NoteInput | None,
) -> Report:
    """The report of a run as it was recorded: the demo's original run."""
    run = _run_section(record, setup)
    label = (
        f"Reclaim observation recorded by run {run.calculation_run_id} at its stage-6 cutoff "
        f"{run.as_of}; no notification was sent."
    )
    return Report(
        kind=ReportKind.ORIGINAL,
        version=_report_version(run),
        banner=(
            f"Original run {run.calculation_run_id} over dataset {run.dataset_id} "
            f"{run.dataset_version} (feed {run.feed}).",
            *_feed_line(run.feed),
            "No notification was sent and no order exists; this is not investment advice, and "
            "the decision stays with the reader.",
            _setup_line(run),
        ),
        run=run,
        replay=None,
        outcome=_outcome(result, notices=()),
        **_result_parts(result, run, provenance, label, computed_by=None),
        source_note=_source_note(note, record.manifest.as_of),
    )


def build_replay_report(
    *,
    outcome: ReplayOutcome,
    setup: SetupDefinition,
    provenance: Provenance,
    execution: ReplayExecution,
) -> Report:
    """The report of a replay: an observation of the recorded run, never a live signal."""
    run = _run_section(outcome.record, setup)
    label = (
        f"Replay observation of run {run.calculation_run_id} — not a live entry signal; no "
        "notification was sent."
    )
    replay = ReplaySection(
        status=outcome.status.value,
        problems=outcome.problems,
        recorded_result_hash=outcome.record.result_hash,
        replayed_result_hash=outcome.result_hash,
        resolved_inputs=outcome.resolved_inputs,
        code_revision_matches=outcome.code_revision_matches,
        dependency_lock_matches=outcome.dependency_lock_matches,
        execution=execution,
    )
    banner = (
        f"Replay observation of run {run.calculation_run_id} — not a live entry signal.",
        f"Replay run {execution.calculation_run_id} re-evaluated the recorded inputs from the "
        f"raw archive; status {outcome.status.value}; no notification was sent.",
        *_feed_line(run.feed),
        _setup_line(run),
    )
    if outcome.result is None:
        failure = Outcome(
            kind=OutcomeKind.DATA_FAILURE,
            headline=(
                f"Data failure: the replay is {outcome.status.value}; no result was produced and "
                "nothing was substituted."
            ),
            notices=outcome.problems,
        )
        return Report(
            kind=ReportKind.REPLAY,
            version=_report_version(run),
            banner=banner,
            run=run,
            replay=replay,
            outcome=failure,
            market=None,
            funnel=None,
            stage_counts=(),
            candidates=(),
            beyond_limit=(),
            instruments=(),
            sectors=(),
            stage_6=None,
            source_note=_source_note(None, outcome.record.manifest.as_of, REPLAY_NOTE_STATEMENT),
        )
    notices: tuple[str, ...] = ()
    if outcome.status is ReplayStatus.DIVERGED:
        notices = (
            "The replayed result's hash differs from the recorded one; swing verify lists "
            "every difference.",
        )
    elif outcome.status is ReplayStatus.UNVERIFIED:
        notices = ("The record carries no result hash, so the replay cannot be verified.",)
    # the values are the replay's recomputation: every row names the run and code that made them
    computed_by = ComputedBy(
        calculation_run_id=execution.calculation_run_id,
        code_revision=execution.code_revision,
        code_revision_dirty=execution.code_revision_dirty,
        dependency_lock_hash=execution.dependency_lock_hash,
    )
    return Report(
        kind=ReportKind.REPLAY,
        version=_report_version(run),
        banner=banner,
        run=run,
        replay=replay,
        outcome=_outcome(outcome.result, notices=notices),
        **_result_parts(outcome.result, run, provenance, label, computed_by=computed_by),
        source_note=_source_note(None, outcome.record.manifest.as_of, REPLAY_NOTE_STATEMENT),
    )


def _feed_line(feed: str) -> tuple[str, ...]:
    if feed != "fixture":
        return ()
    return ("Synthetic fixture data: every receipt and readiness time is simulated.",)


def _setup_line(run: RunSection) -> str:
    if not run.setup_matches_record:
        return (
            f"Setup {run.setup_id} {run.setup_version} {run.setup_definition_hash} is the recorded "
            f"setup, but {run.setup_title}: its status and approval are unknown, so approved_by "
            "and approved_at stay null; its thresholds are not verified trading rules."
        )
    approved = "null (unreviewed)" if run.setup_approved_by is None else run.setup_approved_by
    return (
        f"Setup {run.setup_id} {run.setup_version} ({run.setup_title}) has status "
        f"{run.setup_status} and approved_by {approved}; its thresholds are a hypothesis to "
        "calibrate, not verified trading rules."
    )


def _instant(value: datetime) -> str:
    return canonical_instant_text(value)


def _report_version(run: RunSection) -> str:
    """`report-v5` for a run recorded as `canonical-output-v2` (#55; `report-v4` before it, #54,
    `report-v3` before that, #41), else `report-v2`: the layout follows the recorded contract
    version, never the setup's id."""
    if run.canonical_output_contract_version == CANONICAL_OUTPUT_V2_CONTRACT_VERSION:
        return REPORT_V5_VERSION
    return REPORT_VERSION


def _run_section(record: RunRecord, setup: SetupDefinition) -> RunSection:
    manifest = record.manifest
    configuration = record.configuration
    dataset = record.dataset_manifest
    execution = record.execution
    # a replay reports an incompatible setup file too: the identity always comes from the
    # record, the title, status and approval only from a setup file that is the recorded one
    matches = (setup.setup_id, setup.setup_version, setup.definition_hash) == (
        manifest.setup_id,
        manifest.setup_version,
        manifest.setup_definition_hash,
    )
    title = (
        setup.title
        if matches
        else (
            f"the setup file given is {setup.setup_id} {setup.setup_version} "
            f"{setup.definition_hash}, not the recorded setup"
        )
    )
    status = setup.status if matches else "not the recorded setup"
    approved_by = setup.approved_by if matches else None
    approved_at = None if not matches or setup.approved_at is None else _instant(setup.approved_at)
    return RunSection(
        calculation_run_id=execution.calculation_run_id,
        run_mode=int(manifest.run_mode),
        run_manifest_hash=manifest.manifest_hash,
        snapshot_as_of=_instant(configuration.snapshot_as_of),
        as_of=_instant(manifest.as_of),
        started_at=_instant(execution.started_at),
        finished_at=None if execution.finished_at is None else _instant(execution.finished_at),
        dataset_id=dataset.dataset_id,
        dataset_version=dataset.dataset_version,
        dataset_manifest_hash=dataset.manifest_hash,
        feed=dataset.feed,
        setup_id=manifest.setup_id,
        setup_version=manifest.setup_version,
        setup_definition_hash=manifest.setup_definition_hash,
        setup_matches_record=matches,
        setup_title=title,
        setup_status=status,
        setup_approved_by=approved_by,
        setup_approved_at=approved_at,
        code_revision=manifest.code_revision,
        code_revision_dirty=manifest.code_revision_dirty,
        dependency_lock_hash=manifest.dependency_lock_hash,
        configuration_hash=manifest.configuration_hash,
        numeric_policy_version=manifest.numeric_policy_version,
        time_policy_version=manifest.time_policy_version,
        calendar_version=manifest.calendar_version,
        tzdata_version=manifest.tzdata_version,
        canonical_output_contract_version=manifest.canonical_output_contract_version,
        result_hash=record.result_hash,
        calendar_hash=configuration.calendar_hash,
        corporate_actions_hash=configuration.corporate_actions_hash,
        benchmark_instrument_id=configuration.benchmark_instrument_id,
        sector_proxies=tuple(sorted(configuration.sector_proxies.items())),
        dataset_inputs=tuple(
            RawInput(item.input_kind, item.input_ref, item.content_hash) for item in dataset.inputs
        ),
    )


def _row_provenance(
    run: RunSection, raw_inputs: tuple[RawInput, ...], computed_by: ComputedBy | None
) -> RowProvenance:
    return RowProvenance(
        calculation_run_id=run.calculation_run_id,
        run_manifest_hash=run.run_manifest_hash,
        setup_id=run.setup_id,
        setup_version=run.setup_version,
        setup_definition_hash=run.setup_definition_hash,
        dataset_id=run.dataset_id,
        dataset_version=run.dataset_version,
        dataset_manifest_hash=run.dataset_manifest_hash,
        code_revision=run.code_revision,
        code_revision_dirty=run.code_revision_dirty,
        dependency_lock_hash=run.dependency_lock_hash,
        configuration_hash=run.configuration_hash,
        snapshot_as_of=run.snapshot_as_of,
        as_of=run.as_of,
        raw_inputs=raw_inputs,
        computed_by=computed_by,
    )


def _stage_cell(evaluation: FunnelEvaluation, *, v3: bool = False) -> StageCell:
    """One stage of one instrument; in a report-v3 (#41) the context stages carry the context
    label and their thresholds the reference label, and in stage 5 only the pivot distance and its
    `max_pivot_distance` do."""
    context = v3 and evaluation.stage in _CONTEXT_STAGES
    setup = v3 and evaluation.stage is Stage.SETUP
    return StageCell(
        stage=evaluation.stage.value,
        status=evaluation.status.value,
        reason_code=None if evaluation.reason_code is None else evaluation.reason_code.value,
        reason_text=reason_text(evaluation.reason_code),
        values=tuple(
            ValueCell(
                value.feature_name,
                computed_text(value),
                value.unit,
                CONTEXT_LABEL if setup and value.feature_name == PIVOT_DISTANCE else None,
            )
            for value in evaluation.values
        ),
        thresholds=_thresholds(
            evaluation.thresholds,
            lambda name: context or (setup and name == MAX_PIVOT_DISTANCE),
        ),
        missing=evaluation.missing,
        context=CONTEXT_LABEL if context else None,
    )


def _thresholds(
    thresholds: Sequence[ThresholdValue], reference: Callable[[str], bool]
) -> tuple[ValueCell, ...]:
    return tuple(
        ValueCell(
            threshold.name,
            computed_text(threshold),
            threshold.unit,
            REFERENCE_LABEL if reference(threshold.name) else None,
        )
        for threshold in thresholds
    )


def _sector_row(
    sector: SectorEvaluation,
    run: RunSection,
    provenance: Provenance,
    computed_by: ComputedBy | None,
    *,
    v3: bool,
) -> SectorRow:
    proxy = sector.proxy_instrument_id
    return SectorRow(
        sector=sector.sector,
        proxy_instrument_id=proxy,
        status=sector.status.value,
        reason_code=None if sector.reason_code is None else sector.reason_code.value,
        reason_text=reason_text(sector.reason_code),
        selected=sector.selected,
        selection_rank=sector.selection_rank,
        relative_strength=None
        if sector.relative_strength is None
        else computed_text(sector.relative_strength),
        breadth=None if sector.breadth is None else computed_text(sector.breadth),
        member_count=sector.member_count,
        above_count=sector.above_count,
        thresholds=_thresholds(sector.thresholds, lambda _: v3),
        provenance=_row_provenance(
            run, () if proxy is None else provenance.raw_inputs.get(proxy, ()), computed_by
        ),
        context=CONTEXT_LABEL if v3 else None,
    )


class _ResultParts(TypedDict):
    """The sections every report with a result shares, as keyword arguments of `Report`."""

    market: MarketSection | None
    funnel: GateFunnel | None
    stage_counts: tuple[StageCountCell, ...]
    candidates: tuple[CandidateRow, ...]
    beyond_limit: tuple[BeyondLimitRow, ...]
    instruments: tuple[InstrumentRow, ...]
    sectors: tuple[SectorRow, ...]
    stage_6: ReclaimSection | None


def _result_parts(
    result: EvaluationResult,
    run: RunSection,
    provenance: Provenance,
    label: str,
    *,
    computed_by: ComputedBy | None,
) -> _ResultParts:
    """Build the shared sections from the result and the provenance, computing nothing."""
    snapshot = result.snapshot
    v3 = _report_version(run) == REPORT_V5_VERSION  # report-v3's keys, which report-v5 keeps
    stages_of: dict[str, list[StageCell]] = {}
    for evaluation in snapshot.evaluations:  # already in stage order, then instrument id
        stages_of.setdefault(evaluation.instrument_id, []).append(_stage_cell(evaluation, v3=v3))

    def row_provenance(instrument_id: str) -> RowProvenance:
        return _row_provenance(run, provenance.raw_inputs.get(instrument_id, ()), computed_by)

    def row_value(row: WatchlistRow, name: str, value: Decimal | None) -> ComputedText | None:
        # report-v3 shows a null as its missing name (#41); report-v2 has no null row value, so a
        # canonical-output-v2 result under a run recorded as v1 is refused (#36 decision 3)
        if value is None and not v3:
            raise ContractError(
                f"the {snapshot.canonical_output_contract_version} row {row.instrument_id} has no "
                f"{name}; {REPORT_VERSION} renders no null watchlist value"
            )
        return None if value is None else computed_text(value)

    candidates = tuple(
        CandidateRow(
            rank=row.rank,
            instrument_id=row.instrument_id,
            sector=row.sector,
            sector_relative_strength=row_value(
                row, "sector_relative_strength", row.sector_relative_strength
            ),
            relative_return=computed_text(row.relative_return),
            base_width=row_value(row, "base_width", row.base_width),
            median_dollar_volume=computed_text(row.median_dollar_volume),
            ranking_missing=tuple(
                name
                for name, value in (
                    ("sector_relative_strength", row.sector_relative_strength),
                    ("base_width", row.base_width),
                )
                if value is None
            )
            if v3
            else None,
            context=None if row.context is None or not v3 else _context_block(row.context),
            setup_instance_id=row.setup_instance.setup_instance_id,
            pivot=computed_text(row.setup_instance.pivot),
            invalidation_boundary=computed_text(row.setup_instance.invalidation_boundary),
            epsilon=computed_text(row.setup_instance.epsilon),
            setup_as_of=_instant(row.setup_instance.as_of),
            expires_at=_instant(row.setup_instance.expires_at),
            stages=tuple(stages_of.get(row.instrument_id, ())),
            provenance=row_provenance(row.instrument_id),
        )
        for row in snapshot.watchlist
    )
    beyond_limit = tuple(
        BeyondLimitRow(
            instrument_id=instrument_id,
            reason_code=ReasonCode.RANK_BEYOND_LIMIT.value,
            reason_text=REASON_TEXT[ReasonCode.RANK_BEYOND_LIMIT],
        )
        for instrument_id in snapshot.beyond_limit
    )
    instruments = tuple(
        InstrumentRow(
            instrument_id=instrument_id,
            stages=tuple(stages),
            provenance=row_provenance(instrument_id),
        )
        for instrument_id, stages in sorted(stages_of.items())
    )
    sectors = tuple(
        _sector_row(sector, run, provenance, computed_by, v3=v3)
        for sector in sorted(snapshot.sectors, key=lambda s: s.sector)
    )
    counts = tuple(
        StageCountCell(
            count.stage.value,
            count.passed,
            count.failed,
            count.unknown,
            CONTEXT_LABEL if v3 and count.stage in _CONTEXT_STAGES else None,
        )
        for count in snapshot.stage_counts
    )
    instance_of = {
        row.instrument_id: row.setup_instance.setup_instance_id for row in snapshot.watchlist
    }
    stage_6 = (
        None
        if result.reclaim is None
        else _reclaim_section(result.reclaim, instance_of, provenance, label, row_provenance, v3=v3)
    )
    return {
        "market": _market_section(snapshot) if v3 else None,
        "funnel": snapshot.funnel if v3 else None,
        "stage_counts": counts,
        "candidates": candidates,
        "beyond_limit": beyond_limit,
        "instruments": instruments,
        "sectors": sectors,
        "stage_6": stage_6,
    }


def _context_block(values: tuple[ContextValue, ...]) -> ContextBlock:
    """A row's #37 block in the engine's order; a null value stays null beside its own name."""
    return ContextBlock(
        label=CONTEXT_LABEL,
        values=tuple(
            ContextCell(
                name=value.name,
                value=None if value.value is None else computed_text(value.value),
                unit=value.unit,
                missing=(value.name,) if value.value is None else (),
                label=PROXY_LABEL if value.name.startswith(PROXY_SHARE_PREFIX) else None,
            )
            for value in values
        ),
    )


def _market_section(snapshot: CandidateSnapshot) -> MarketSection:
    """The market gate as stage 5 recorded it, once per run, so every stage-5 evaluation carries
    the same values; reporting compares none of them."""
    setups = [e for e in snapshot.evaluations if e.stage is Stage.SETUP]
    if not setups:  # no instrument passed the universe: stage 5 runs for every member
        return MarketSection(
            statement=MARKET_NOT_RECORDED,
            index=None,
            volatility=None,
            reason_code=None,
            reason_text=None,
        )
    first = _stage_cell(setups[0])

    def is_close(name: str) -> bool:
        return name == MARKET_INDEX_CLOSE

    def is_ema(name: str) -> bool:
        return name.startswith(MARKET_INDEX_EMA_PREFIX)

    def is_volatility(name: str) -> bool:
        return name == VOLATILITY_CLOSE

    def pick(cells: tuple[ValueCell, ...], named: Callable[[str], bool]) -> ValueCell | None:
        return next((cell for cell in cells if named(cell.name)), None)

    def records_market(evaluation: FunnelEvaluation) -> bool:
        if evaluation.reason_code in MARKET_REASONS:
            return True
        # an unknown market value is `bars_missing` naming it (#35)
        return evaluation.reason_code is ReasonCode.BARS_MISSING and any(
            is_close(name) or is_ema(name) or is_volatility(name) for name in evaluation.missing
        )

    # the engine's own verdict: a market reason one of them recorded (a passing market records
    # none; an earlier stage's reason, or a later known failure such as a split's, hides one)
    reason = next((e.reason_code for e in setups if records_market(e)), None)
    legs = snapshot.market_legs  # each leg's own verdict, as the engine gave it (#55)
    return MarketSection(
        statement=MARKET_NO_REASON if reason is None else None,
        index=MarketLeg(
            value=pick(first.values, is_close),
            edge=EDGE_ABOVE,
            reference=pick(first.values, is_ema),
            missing=tuple(name for name in first.missing if is_close(name) or is_ema(name)),
            status=None if legs is None else legs.index.value,
        ),
        volatility=MarketLeg(
            value=pick(first.values, is_volatility),
            edge=EDGE_BELOW,
            reference=pick(first.thresholds, lambda name: name == MAX_VOLATILITY_CLOSE),
            missing=tuple(name for name in first.missing if is_volatility(name)),
            status=None if legs is None else legs.volatility.value,
        ),
        reason_code=None if reason is None else reason.value,
        reason_text=reason_text(reason),
    )


def _reclaim_section(
    reclaim: ReclaimSnapshot,
    instance_of: Mapping[str, str],
    provenance: Provenance,
    label: str,
    row_provenance: Callable[[str], RowProvenance],
    *,
    v3: bool,
) -> ReclaimSection:
    rows: list[ReclaimRow] = []
    for evaluation in sorted(reclaim.evaluations, key=lambda e: (e.rank, e.instrument_id)):
        final = provenance.finality.get(evaluation.instrument_id)
        if final is None:
            raise ContractError(
                f"no stage-6 finality was supplied for {evaluation.instrument_id}; finality is "
                "derived by the persistence layer, never guessed here"
            )
        rows.append(
            ReclaimRow(
                rank=evaluation.rank,
                instrument_id=evaluation.instrument_id,
                setup_instance_id=instance_of[evaluation.instrument_id],
                state=evaluation.state.value,
                status=evaluation.status.value,
                reason_code=None
                if evaluation.reason_code is None
                else evaluation.reason_code.value,
                reason_text=reason_text(evaluation.reason_code),
                missing=evaluation.missing,
                intervals_expected=evaluation.intervals_expected,
                intervals_available=evaluation.intervals_available,
                final=final,
                finality=FINALITY_STORED if provenance.finality_stored else FINALITY_DERIVED,
                bars=tuple(
                    BarCell(
                        interval_start=_instant(bar.interval_start),
                        interval_end=_instant(bar.interval_end),
                        close=computed_text(bar.close),
                        state=bar.state.value,
                    )
                    for bar in evaluation.bars
                ),
                events=tuple(
                    _event_cell(event, provenance.events.get(event.idempotency_key), label, v3=v3)
                    for event in evaluation.events
                ),
                provenance=row_provenance(evaluation.instrument_id),
            )
        )
    return ReclaimSection(
        as_of=_instant(reclaim.as_of),
        session_date=None if reclaim.session_date is None else reclaim.session_date.isoformat(),
        feed=reclaim.feed,
        price_basis=reclaim.price_basis.value,
        timeframe=reclaim.timeframe.value,
        rows=tuple(rows),
    )


def _event_cell(
    event: SignalEvent, stored: StoredEventView | None, label: str, *, v3: bool
) -> EventCell:
    levels = event.reference_levels
    vwap = None if levels is None else levels.session_vwap_to_signal
    return EventCell(
        event_kind=event.event_kind.value,
        label=label,
        instrument_id=event.instrument_id,
        event_time=_instant(event.event_time),
        interval_start=_instant(event.interval_start),
        interval_end=_instant(event.interval_end),
        close=computed_text(event.close),
        ready_at=_instant(event.ready_at),
        idempotency_key=event.idempotency_key,
        bar_source_hash=event.bar_source_hash,
        closing_revision_key=bar_logical_key_text(event.closing_revision_key),
        closing_revision_hash=event.closing_revision_hash,
        stored=None
        if stored is None
        else StoredEventCell(
            signal_event_id=stored.signal_event_id,
            recorded_by_run=stored.recorded_by_run,
            recorded_here=stored.recorded_here,
            triggering_bar_revision_id=stored.triggering_bar_revision_id,
            observed_bar_revision_id=stored.observed_bar_revision_id,
            event_time=_instant(stored.event_time),
            trigger_moved=stored.triggering_bar_revision_id != stored.observed_bar_revision_id,
        ),
        reference_levels=None
        if levels is None or not v3
        else LevelsCell(
            session_low_to_signal=computed_text(levels.session_low_to_signal),
            previous_session_low=computed_text(levels.previous_session_low),
            session_vwap_to_signal=None if vwap is None else computed_text(vwap),
            missing=("session_vwap_to_signal",) if vwap is None else (),
            label=LEVELS_LABEL,
            vwap_label=VWAP_LABEL,
        ),
    )


def _outcome(result: EvaluationResult, *, notices: tuple[str, ...]) -> Outcome:
    snapshot = result.snapshot
    unknown_evaluations = sum(count.unknown for count in snapshot.stage_counts)
    unknown_sectors = sum(1 for sector in snapshot.sectors if sector.status is StageStatus.UNKNOWN)
    unknown_rows = (
        0
        if result.reclaim is None
        else sum(1 for e in result.reclaim.evaluations if e.status is StageStatus.UNKNOWN)
    )
    shortage: list[str] = []
    if unknown_evaluations:
        shortage.append(
            f"{unknown_evaluations} instrument evaluation(s) are unknown for want of data; an "
            "unknown is never counted as a pass or a fail."
        )
    if unknown_sectors:
        shortage.append(f"{unknown_sectors} sector evaluation(s) are unknown for want of data.")
    if unknown_rows:
        shortage.append(
            f"{unknown_rows} stage-6 row(s) are undecided because their data is not available."
        )
    # an instrument's candidacy rests on its last evaluation: stage 5 for a universe member (a
    # failure there wins over an unknown), the universe for every other instrument; an
    # unknown elsewhere stays a notice and leaves a decided candidacy decided
    decisive: dict[str, StageStatus] = {}
    for evaluation in snapshot.evaluations:
        if evaluation.stage is Stage.SETUP or (
            evaluation.stage is Stage.UNIVERSE and evaluation.instrument_id not in decisive
        ):
            decisive[evaluation.instrument_id] = evaluation.status
    undecided = sum(1 for status in decisive.values() if status is StageStatus.UNKNOWN)
    rows = len(snapshot.watchlist)
    cut = len(snapshot.beyond_limit)
    cutoff = _instant(snapshot.as_of)
    if rows:
        kind = OutcomeKind.CANDIDATES
        beyond = (
            f"; {cut} more instrument(s) cleared every stage but rank beyond the row limit"
            if cut
            else ""
        )
        headline = f"{rows} candidate(s) on the watchlist at the daily cutoff {cutoff}{beyond}."
    elif not undecided:
        kind = OutcomeKind.VALID_EMPTY
        headline = (
            f"Valid empty result: at the daily cutoff {cutoff} every instrument's candidacy was "
            "decided on the available data and no instrument cleared the funnel."
        )
    else:
        kind = OutcomeKind.INSUFFICIENT_DATA
        headline = (
            f"No candidates, and not a valid empty result: at the daily cutoff {cutoff} "
            f"{undecided} instrument(s) lack the data to decide their candidacy."
        )
    return Outcome(kind=kind, headline=headline, notices=(*notices, *shortage))


def _source_note(
    note: NoteInput | None, as_of: datetime, absent: str = NO_NOTE_STATEMENT
) -> SourceNoteSection:
    if note is None:
        return SourceNoteSection(
            shown=False,
            statement=absent,
            source_id=None,
            display_name=None,
            content_revision_id=None,
            published_at=None,
            ready_at=None,
            text=None,
            claim=None,
        )
    cutoff = _instant(as_of)
    shown = note.rights_display and note.note_ready_at <= as_of
    if not note.rights_display:
        statement = "Withheld: the source's recorded display right is not granted."
    elif not shown:
        statement = f"Withheld: the note was not ready at the run's information cutoff {cutoff}."
    else:
        statement = (
            "Untrusted source text, shown as recorded: zero weight in every stage, the ranking "
            "and stage 6, and never a computed value."
        )
    return SourceNoteSection(
        shown=shown,
        statement=statement,
        source_id=note.source_id,
        display_name=note.display_name,
        content_revision_id=note.content_revision_id,
        published_at=None if note.published_at is None else _instant(note.published_at),
        ready_at=_instant(note.note_ready_at),
        text=note.note_text if shown else None,
        claim=_claim(note, as_of) if shown and note.claim is not None else None,
    )


def _claim(note: NoteInput, as_of: datetime) -> ClaimSection:
    claim = note.claim
    if claim is None:  # the caller checks; kept for the type checker
        raise ContractError("no claim to render")
    ready = (
        note.claim_ready_at is not None
        and note.extraction_finished_at is not None
        and note.claim_ready_at <= as_of
        and note.extraction_finished_at <= as_of
    )
    kind = (
        "a prepared fixture payload (extractor_type=fixture), not an LLM run"
        if note.extractor_type == "fixture"
        else f"an extraction of type {note.extractor_type}"
    )
    if not ready:
        return ClaimSection(
            shown=False,
            statement=(
                f"Withheld: the claim or its extraction was not ready at the run's information "
                f"cutoff {_instant(as_of)}."
            ),
            raw_value_text=None,
            evidence_start=None,
            evidence_end=None,
            evidence_text=None,
            extraction_run_id=claim.extraction_run_id,
            extractor_type=note.extractor_type,
        )
    inside = 0 <= claim.evidence_start < claim.evidence_end <= len(note.note_text)
    return ClaimSection(
        shown=True,
        statement=(
            f"Raw claim text from {kind}: zero weight, never read as a number, never a "
            "computed value."
        ),
        raw_value_text=claim.raw_value_text,
        evidence_start=claim.evidence_start,
        evidence_end=claim.evidence_end,
        evidence_text=note.note_text[claim.evidence_start : claim.evidence_end] if inside else None,
        extraction_run_id=claim.extraction_run_id,
        extractor_type=note.extractor_type,
    )
