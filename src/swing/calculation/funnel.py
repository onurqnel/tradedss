"""The daily funnel: initial universe, stages 1-5, deterministic ranking and the frozen setup.

`evaluate_daily` is the single entry point for the live scan and for replay (#4). It is pure:
it receives every bar revision it may consider, the ordered session list, point-in-time
sector and index memberships, the corporate actions known so far, the typed setup definition, the
information cutoff `as_of` and the run identity, and returns an immutable
`CandidateSnapshot`. It reads no clock, file, database or network. Beside it, the rules a
stage applies to its inputs are public and testable without the engine: `evaluate_sectors`
(stage 1), `evaluate_leaders` (stage 2), `corporate_action_status`, `market_verdict` and
`setup_verdict` (stage 5) and `rank_candidates` (the watchlist order); `output_contract_version`
names the result form a definition's runs carry, for the run manifest and the replay too (#39);
`gate_funnel` counts how far the instruments got through the definition's gates, a snapshot value
outside the canonical document that only the report shows (#54), as is the run's market gate: its
two legs, each with its own verdict from `market_legs`, which `market_verdict` reads (#55), its
pair and the values it compared, so the report shows the gate on an evening with no stage-5 row
(#57).

Under the definition's `universe.index_ids` (#40, design 07 "Universe") the universe checks a
stock's dated index membership right after its instrument type: without a binding to a named
index valid and known at the cutoff it fails, and a run with no membership source leaves it
unknown unless a known universe failure decides it.

Stage 5 checks, in this order: the prior stages; the market gate, under a definition with the
market section only, decided once per run from the cutoff session's index and volatility bars
(#35, design 07 "Market gate"); the pivot distance; the split; the next session; last, its own
features (#26). Under the definition's `gates` `leader_and_market` (#36, design 07 "Stage 5,
ranking and stage 6") the prior stage it reads is stage 2 alone and the pivot distance is
recorded but never compared: stages 1, 3 and 4 and the distance are zero-weight context, still
evaluated and recorded for every universe member. The watchlist is then ranked by relative
return, then id, and a row's sector relative strength and base width may be unknown; each frozen
setup also keeps `d`'s split-adjusted low, shown beside the reclaim event only (#38, design 07
"Stop reference levels"). Under the definition's context section (#37, design 07 "Context (zero
weight)") each displayed row then carries its zero-weight context values, computed after the
ranking from the row's own bars, the market index's total-return bars and its sector proxy's
split-adjusted and raw bars: nothing reads them back, so no status, reason, stage value, rank or
frozen value depends on them.

Rules implemented (docs/design/03-funnel-and-reclaim.md; owner decisions of 2026-09-11 in
the ADR): windows are the last n sessions of the session list and a missing session bar
inside a window makes the feature UNKNOWN; price bases are raw for the universe price and
every dollar volume, split-adjusted for levels, averages, true range, the base and the
up/down direction, total-return for the 20- and 60-session returns; a stage is FAIL when a
known component fails, else UNKNOWN when a component is unknown, else PASS; comparisons,
ranking and the frozen pivot, boundary and epsilon use the eight-decimal contract values,
while a value derived from another (epsilon from ATR20, the ATR ratio) is computed from the
unquantized intermediate and rounded once (#10). Missing data never raises: every UNKNOWN
evaluation names what could not be determined.
"""

from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date, datetime
from decimal import ROUND_CEILING, ROUND_FLOOR, Decimal
from typing import Final, final

from swing.calculation.contracts import (
    CANONICAL_OUTPUT_CONTRACT_VERSION,
    CANONICAL_OUTPUT_V2_CONTRACT_VERSION,
    CanonicalValue,
    ContractError,
    canonical_json_bytes,
    require_run_id,
    sha256_hex,
)
from swing.calculation.features import (
    EMA_WINDOW_FACTOR,
    accumulation_ratio,
    average_daily_range,
    average_true_range,
    base_width,
    dollar_volumes,
    exponential_moving_average,
    largest_return,
    median,
    n_session_return,
    ratio,
    simple_moving_average,
)
from swing.calculation.numeric import (
    NUMERIC_POLICY_VERSION,
    canonical_numeric_text,
    numeric_localcontext,
    quantize_contract_value,
)
from swing.calculation.reasons import FunnelStep, ReasonCode, Stage, StageStatus
from swing.calculation.series import (
    AlignedSeries,
    align,
    cutoff_index,
    select_daily_bars,
    validate_sessions,
    window,
)
from swing.calculation.setup import (
    MARKET_INDEX_CLOSE,
    MARKET_INDEX_EMA_PREFIX,
    PIVOT_DISTANCE,
    PROXY_SHARE_PREFIX,
    VOLATILITY_CLOSE,
    ContextRule,
    CountRounding,
    Gates,
    LeaderCountRule,
    MarketRule,
    SetupDefinition,
    check_context,
)
from swing.calculation.timebase import (
    TIME_POLICY_VERSION,
    canonical_instant_text,
    to_utc_instant,
)
from swing.calculation.types import (
    UNIT_COUNT,
    UNIT_DATE,
    UNIT_FLAG,
    UNIT_PRICE,
    UNIT_RANK,
    UNIT_RATIO,
    UNIT_SESSIONS,
    UNIT_USD,
    BarRevision,
    CandidateSnapshot,
    ComputedNumericResult,
    ContextValue,
    CorporateActionRevision,
    CorporateActionType,
    FunnelCount,
    FunnelEvaluation,
    GateFunnel,
    IndexMembership,
    Instrument,
    MarketGate,
    MarketLegs,
    PriceBasis,
    SectorEvaluation,
    SectorMembership,
    SessionWindow,
    SetupInstance,
    StageCounts,
    ThresholdValue,
    WatchlistRow,
)

_LEVELS: Final = PriceBasis.SPLIT_ADJUSTED
_RETURNS: Final = PriceBasis.TOTAL_RETURN
_DOLLAR: Final = PriceBasis.RAW

MISSING_PRIOR_STAGES: Final = "prior_stages"
"""Named in `missing` when stage 5 inherits UNKNOWN from the prior stages it reads: stages 1-4,
or stage 2 alone under the `gates` `leader_and_market` (#36)."""
MISSING_LEADER_STATUS: Final = "leader_status"
"""Named in `missing` when unknown members of the sector leave the cut band undecidable."""
MISSING_SECTOR_SELECTION: Final = "sector_selection"
"""Named in `missing` when an UNKNOWN sector could still outrank the stock's sector at the cut."""
MISSING_EXPIRES_AT: Final = "expires_at"
"""Named in `missing` when no session follows the cutoff, so stage 5 has no expiry."""
MISSING_INDEX_MEMBERSHIP: Final = "index_membership"
"""Named in `missing` when a definition naming indexes runs with no membership source (#40)."""


@final
@dataclass(frozen=True, slots=True)
class RunIdentity:
    """Execution identity supplied by the caller; the engine reads no clock and mints no id."""

    calculation_run_id: str
    dataset_manifest_hash: str
    created_at: datetime

    def __post_init__(self) -> None:
        # the setup-instance join `<run id>:<instrument id>` stays injective (issue #5)
        require_run_id("calculation_run_id", self.calculation_run_id)


@final
@dataclass(frozen=True, slots=True)
class DailyInputs:
    """Everything the daily scan may look at; selection by `as_of` happens inside the engine.

    `feed` names the one feed this run evaluates; a bar of another feed is not a revision of
    the same logical bar and is left out (#10). `corporate_actions=None` means no
    corporate-action source was supplied at all, which leaves stage 5 UNKNOWN for every stock
    no known failure decides; an empty tuple means a source that lists none.
    `index_instrument_id` and `volatility_instrument_id` name the market gate's instruments
    (#35), which only a definition with the market section reads; the context section (#37)
    reads the index's total-return bars as well, for each row's return against the market. An
    id left None leaves that leg's values unknown, as a missing bar does. `index_memberships`
    are the dated index bindings only a definition with `universe.index_ids` reads (#40): as
    for corporate actions, None means no source at all and an empty tuple a source listing none.
    """

    instruments: tuple[Instrument, ...]
    sector_memberships: tuple[SectorMembership, ...]
    sector_proxies: Mapping[str, str]
    benchmark_instrument_id: str
    sessions: tuple[SessionWindow, ...]
    bars: tuple[BarRevision, ...]
    corporate_actions: tuple[CorporateActionRevision, ...] | None
    feed: str
    index_instrument_id: str | None = None
    volatility_instrument_id: str | None = None
    index_memberships: tuple[IndexMembership, ...] | None = None


@final
@dataclass(frozen=True, slots=True)
class SectorValues:
    """Computed stage-1 inputs of one sector before the selection rule is applied.

    `proxy_instrument_id` is None for a sector that has members but no proxy mapping.
    """

    sector: str
    proxy_instrument_id: str | None
    relative_strength: Decimal | None
    breadth: Decimal | None
    member_count: int
    above_count: int | None
    benchmark_missing: bool = False


@final
@dataclass(frozen=True, slots=True)
class LeaderValues:
    """Computed stage-2 inputs of one sector member before the leader rule is applied.

    `relative_return` is the member's return minus its sector proxy's over the rule's return
    window, None when either is unknown; `sma_fast` and `sma_slow` are the averages of the share
    form's two windows, `ema` the count form's `EMA_n` (#34); the values the form does not read
    stay None. Values may be unquantized: the rule quantizes them (decimal-v1).
    """

    instrument_id: str
    relative_return: Decimal | None
    close: Decimal | None
    sma_fast: Decimal | None = None
    sma_slow: Decimal | None = None
    ema: Decimal | None = None


@final
@dataclass(frozen=True, slots=True)
class LeaderVerdict:
    """The stage-2 outcome of one member, with what the producer records beside it.

    `position` is the member's place among those with a known relative return (None without
    one) and `count` the sector's leader count. `in_band` is whether the member lies in the
    undecided band `count - u < position <= count`; it stays True when the trend chain then fails
    the member.
    """

    status: StageStatus
    reason_code: ReasonCode | None
    position: int | None
    count: int
    in_band: bool


@final
@dataclass(frozen=True, slots=True)
class RankingRecord:
    """A stage-5 survivor with its four ranking keys (design 01), all contract values.

    The sector relative strength and the base width are None only where stage 5 did not read
    stages 1 and 3, under the `gates` `leader_and_market` (#36): there they are context, never
    ranked, and may be unknown.
    """

    instrument_id: str
    sector: str
    sector_relative_strength: Decimal | None
    relative_return: Decimal
    base_width: Decimal | None
    median_dollar_volume: Decimal


@final
@dataclass(frozen=True, slots=True)
class SplitCheck:
    """Outcome of the stage-5 corporate-action check with what it could and could not verify."""

    status: StageStatus
    reason_code: ReasonCode | None
    checked: int
    before_window: int


@final
@dataclass(frozen=True, slots=True)
class MarketValues:
    """The market gate's inputs on the cutoff session `d`, computed once per run (#35).

    `index_close` and `volatility_close` are `d`'s split-adjusted closes and `index_ema` the
    index's `EMA_n` over design 07's `5n` closes ending at `d`; each is None when it cannot be
    determined (no id supplied, `d`'s bar not ready at `as_of`, a short or gapped window). Values
    may be unquantized: the rule quantizes them (decimal-v1).
    """

    index_close: Decimal | None
    index_ema: Decimal | None
    volatility_close: Decimal | None


@dataclass(frozen=True, slots=True)
class _Stock:
    instrument_id: str
    instrument_type: str
    sector: str | None
    levels: AlignedSeries
    returns: AlignedSeries
    dollar: AlignedSeries
    index_member: bool | None  # read under `universe.index_ids` only; None: no source (#40)


@dataclass(frozen=True, slots=True)
class _Context:
    setup: SetupDefinition
    run: RunIdentity
    as_of: datetime


@dataclass(frozen=True, slots=True)
class _StageOutcome:
    evaluation: FunnelEvaluation
    ranking_key: Decimal | None = None


@dataclass(frozen=True, slots=True)
class _SetupValues:
    pivot: Decimal
    boundary: Decimal
    epsilon: Decimal
    expires_at: datetime
    previous_session_low: Decimal | None


@dataclass(frozen=True, slots=True)
class _Market:
    """The run's market gate, decided once on `d`: its rule, its values, its verdict and each
    leg's own verdict (#55)."""

    rule: MarketRule
    values: MarketValues
    verdict: tuple[StageStatus, ReasonCode | None]
    legs: MarketLegs


# --- entry point -----------------------------------------------------------------------------


def output_contract_version(setup: SetupDefinition) -> str:
    """The result form a definition's runs carry (design 07 "Output and data contracts"):
    `canonical-output-v2` under the `gates` key (#36), else `canonical-output-v1`. The snapshot
    names it, and so do the run manifest and the replay's compatibility check (#39)."""
    if setup.gates is None:
        return CANONICAL_OUTPUT_CONTRACT_VERSION
    return CANONICAL_OUTPUT_V2_CONTRACT_VERSION


def evaluate_daily(
    inputs: DailyInputs, setup: SetupDefinition, *, as_of: datetime, run: RunIdentity
) -> CandidateSnapshot:
    cutoff = to_utc_instant(as_of)
    if cutoff < setup.valid_from or (setup.valid_to is not None and cutoff >= setup.valid_to):
        raise ContractError(
            f"as_of {canonical_instant_text(cutoff)} is outside the setup's valid range"
        )
    # a definition built in code past the builder meets the context section's rules here (#37)
    check_context(setup.context, setup.gates)
    sessions = validate_sessions(inputs.sessions)
    index = cutoff_index(sessions, cutoff)
    if index is None:
        raise ContractError("no session has closed at as_of; nothing can be evaluated")
    closed_sessions = sessions[: index + 1]
    cutoff_session = sessions[index]
    next_session = sessions[index + 1] if index + 1 < len(sessions) else None
    context = _Context(setup=setup, run=run, as_of=cutoff)

    selected = select_daily_bars(inputs.bars, as_of=cutoff, feed=inputs.feed)

    def series(instrument_id: str, basis: PriceBasis) -> AlignedSeries:
        return align(selected.get((instrument_id, basis)), closed_sessions)

    memberships = _memberships_by_instrument(inputs.sector_memberships)
    index_ids = setup.universe.index_ids
    index_members = (
        None
        if index_ids is None or inputs.index_memberships is None
        else _index_members_at(inputs.index_memberships, index_ids, cutoff)
    )
    stocks = tuple(
        _Stock(
            instrument_id=instrument.instrument_id,
            instrument_type=instrument.instrument_type,
            sector=_membership_at(memberships.get(instrument.instrument_id, ()), cutoff),
            levels=series(instrument.instrument_id, _LEVELS),
            returns=series(instrument.instrument_id, _RETURNS),
            dollar=series(instrument.instrument_id, _DOLLAR),
            index_member=(
                None if index_members is None else instrument.instrument_id in index_members
            ),
        )
        for instrument in sorted(inputs.instruments, key=lambda item: item.instrument_id)
    )

    evaluations: list[FunnelEvaluation] = []
    members: list[_Stock] = []
    liquidity_of: dict[str, Decimal] = {}
    for stock in stocks:
        universe = _evaluate_universe(stock, context)
        evaluations.append(universe.evaluation)
        if universe.evaluation.status is StageStatus.PASS:
            members.append(stock)
            liquidity_of[stock.instrument_id] = _known(universe.ranking_key)

    # Every sector with a proxy and every sector a member names; a sector without proxy is
    # evaluated too, so its members see one reason in stages 1 and 2.
    sector_names = sorted(
        set(inputs.sector_proxies) | {s.sector for s in members if s.sector is not None}
    )
    proxy_returns = {
        sector: series(proxy, _RETURNS) for sector, proxy in inputs.sector_proxies.items()
    }
    benchmark_returns = series(inputs.benchmark_instrument_id, _RETURNS)
    sectors = evaluate_sectors(
        (
            _sector_values(
                sector,
                inputs.sector_proxies.get(sector),
                proxy_returns.get(sector, ()),
                benchmark_returns,
                [stock for stock in members if stock.sector == sector],
                context,
            )
            for sector in sector_names
        ),
        setup,
    )
    sector_by_name = {sector.sector: sector for sector in sectors}

    market: _Market | None = None
    if setup.market is not None:
        # once per run, from `d`'s slot of the split-adjusted series: never `d - 1` (design 07)
        index_levels = (
            ()
            if inputs.index_instrument_id is None
            else series(inputs.index_instrument_id, _LEVELS)
        )
        volatility_levels = (
            ()
            if inputs.volatility_instrument_id is None
            else series(inputs.volatility_instrument_id, _LEVELS)
        )
        values = MarketValues(
            index_close=_last_close(index_levels),
            index_ema=_ema(index_levels, setup.market.index_ema_window),
            volatility_close=_last_close(volatility_levels),
        )
        legs = market_legs(values, setup.market)
        market = _Market(setup.market, values, _market_pair(legs), legs)

    leaders = _evaluate_leaders(members, proxy_returns, context)
    records: list[RankingRecord] = []
    setup_values: dict[str, _SetupValues] = {}
    for stock in members:
        stage_one = _evaluate_membership(stock, sector_by_name, context)
        stage_two = leaders[stock.instrument_id]
        stage_three = _evaluate_consolidation(stock, context)
        stage_four = _evaluate_accumulation(stock, context)
        prior = (stage_one.evaluation, stage_two.evaluation, stage_three.evaluation, stage_four)
        stage_five, frozen = _evaluate_setup(
            stock,
            prior,
            inputs.corporate_actions,
            closed_sessions,
            index,
            next_session,
            market,
            context,
        )
        evaluations.extend((*prior, stage_five))
        if stage_five.status is not StageStatus.PASS:
            continue
        setup_values[stock.instrument_id] = _known(frozen)
        records.append(
            RankingRecord(
                instrument_id=stock.instrument_id,
                sector=_known(stock.sector),
                sector_relative_strength=stage_one.ranking_key,
                relative_return=_known(stage_two.ranking_key),
                base_width=stage_three.ranking_key,
                median_dollar_volume=liquidity_of[stock.instrument_id],
            )
        )

    ranked, beyond = rank_candidates(records, max_rows=setup.ranking.max_rows, gates=setup.gates)
    # the zero-weight context of each displayed row, after the ranking it can no longer touch (#37)
    context_of: dict[str, tuple[ContextValue, ...]] = {}
    if setup.context is not None:
        member_of = {stock.instrument_id: stock for stock in members}
        index_id = inputs.index_instrument_id
        index_returns = () if index_id is None else series(index_id, _RETURNS)
        for record in ranked:
            # a ranked row's sector has a proxy: without one stage 2 is UNKNOWN
            proxy = _known(inputs.sector_proxies.get(record.sector))
            context_of[record.instrument_id] = _row_context(
                member_of[record.instrument_id],
                series(proxy, _LEVELS),
                series(proxy, _DOLLAR),
                index_returns,
                closed_sessions,
                setup.context,
            )
    watchlist = tuple(
        WatchlistRow(
            rank=position,
            instrument_id=record.instrument_id,
            sector=record.sector,
            sector_relative_strength=record.sector_relative_strength,
            relative_return=record.relative_return,
            base_width=record.base_width,
            median_dollar_volume=record.median_dollar_volume,
            setup_instance=_freeze(
                record.instrument_id, setup_values[record.instrument_id], context
            ),
            context=context_of.get(record.instrument_id),
        )
        for position, record in enumerate(ranked, start=1)
    )

    ordered = tuple(sorted(evaluations, key=lambda e: (_STAGE_ORDER[e.stage], e.instrument_id)))
    return CandidateSnapshot(
        as_of=cutoff,
        session_date=cutoff_session.session_date,
        next_session_date=None if next_session is None else next_session.session_date,
        calculation_run_id=run.calculation_run_id,
        dataset_manifest_hash=run.dataset_manifest_hash,
        setup_id=setup.setup_id,
        setup_version=setup.setup_version,
        setup_definition_hash=setup.definition_hash,
        numeric_policy_version=NUMERIC_POLICY_VERSION,
        time_policy_version=TIME_POLICY_VERSION,
        created_at=to_utc_instant(run.created_at),
        sectors=sectors,
        evaluations=ordered,
        stage_counts=_counts(ordered),
        watchlist=watchlist,
        beyond_limit=tuple(record.instrument_id for record in beyond),
        canonical_output_contract_version=output_contract_version(setup),
        funnel=None
        if setup.gates is None or market is None
        else gate_funnel(ordered, market.verdict[0], gates=setup.gates),
        market=None if market is None else _market_gate(market, inputs, context),
    )


# --- initial universe --------------------------------------------------------------------------


def _evaluate_universe(stock: _Stock, context: _Context) -> _StageOutcome:
    rule = context.setup.universe
    values, missing, record = _recorder(stock, context)
    fail: ReasonCode | None = None
    if stock.instrument_type not in rule.instrument_types:
        fail = ReasonCode.UNIVERSE_INSTRUMENT_TYPE_EXCLUDED

    # the index gate, right after the type (#40, owner decision 1 of 2026-10-14)
    unknown: ReasonCode | None = None
    if rule.index_ids is not None:
        if stock.index_member is None:
            missing.append(MISSING_INDEX_MEMBERSHIP)
            unknown = ReasonCode.INDEX_MEMBERSHIP_UNKNOWN
        elif not stock.index_member:
            fail = fail or ReasonCode.UNIVERSE_NOT_INDEX_MEMBER

    raw_close = record("raw_close", _last_close(stock.dollar), UNIT_PRICE)
    if raw_close is not None and raw_close < rule.min_raw_close:
        fail = fail or ReasonCode.UNIVERSE_PRICE_BELOW_MIN

    bars = window(stock.dollar, rule.dollar_volume_window)
    liquidity = record(
        f"median_dollar_volume_{rule.dollar_volume_window}",
        None if bars is None else median(dollar_volumes(bars)),
        UNIT_USD,
    )
    if liquidity is not None and liquidity < rule.min_median_dollar_volume:
        fail = fail or ReasonCode.UNIVERSE_DOLLAR_VOLUME_BELOW_MIN

    history = sum(
        1
        for slots in zip(stock.levels, stock.returns, stock.dollar, strict=True)
        if all(bar is not None for bar in slots)
    )
    record("history_sessions", Decimal(history), UNIT_SESSIONS)
    if history < rule.min_history_sessions:
        fail = fail or ReasonCode.UNIVERSE_HISTORY_SHORT

    thresholds = rule.thresholds()
    if unknown is None and missing:
        unknown = ReasonCode.BARS_MISSING
    evaluation = _evaluation(
        Stage.UNIVERSE, stock, _status(fail, unknown), values, thresholds, missing
    )
    return _StageOutcome(evaluation, liquidity)


# --- stage 1: sector ---------------------------------------------------------------------------


def _sector_values(
    sector: str,
    proxy: str | None,
    proxy_returns: AlignedSeries,
    benchmark_returns: AlignedSeries,
    members: Sequence[_Stock],
    context: _Context,
) -> SectorValues:
    rule = context.setup.sector
    proxy_return = None if proxy is None else _window_return(proxy_returns, rule.return_window)
    benchmark_return = _window_return(benchmark_returns, rule.return_window)
    relative_strength = None
    if proxy_return is not None and benchmark_return is not None:
        with numeric_localcontext():
            relative_strength = proxy_return - benchmark_return
    breadth: Decimal | None = None
    above: int | None = None
    if members:
        above = 0
        for stock in members:
            close = _last_close(stock.levels)
            average = _sma(stock.levels, rule.breadth_sma_window)
            if close is None or average is None:
                above = None
                break
            if quantize_contract_value(close) > quantize_contract_value(average):
                above += 1
        if above is not None:
            with numeric_localcontext():
                breadth = Decimal(above) / Decimal(len(members))
    return SectorValues(
        sector=sector,
        proxy_instrument_id=proxy,
        relative_strength=relative_strength,
        breadth=breadth,
        member_count=len(members),
        above_count=above,
        benchmark_missing=proxy is not None and benchmark_return is None,
    )


def evaluate_sectors(
    values: Iterable[SectorValues], setup: SetupDefinition
) -> tuple[SectorEvaluation, ...]:
    """Apply the stage-1 rule: positive RS20, breadth at least the share, at most `max_sectors`.

    A sector that passes by its own components has position `p` in the order relative
    strength descending, then sector id. An UNKNOWN sector (no known failing component) could
    still qualify and could outrank it when its RS20 is unknown, greater, or equal with a
    smaller sector id; with `u` such sectors the passing sector is selected when
    `p + u <= max_sectors`, UNKNOWN `SECTOR_CUT_UNKNOWN` when `p <= max_sectors < p + u`, and
    FAIL `SECTOR_BEYOND_CAP` when `p > max_sectors` (#19, ADR "Pre-feed decision round"): the
    three-way cut `_cut_status`, shared with `evaluate_leaders`, which counts its own `u` (#25).
    `selection_rank` is `p`, the position among the sectors passing at the cutoff; an UNKNOWN
    sector that could outrank a selected one does not lower it. An UNKNOWN sector keeps its
    own reason and is never selected.
    """
    rule = setup.sector
    thresholds = rule.thresholds()
    evaluations: list[SectorEvaluation] = []
    for item in sorted(values, key=lambda v: v.sector):
        strength = (
            None
            if item.relative_strength is None
            else quantize_contract_value(item.relative_strength)
        )
        breadth = None if item.breadth is None else quantize_contract_value(item.breadth)
        fail: ReasonCode | None = None
        if strength is not None and strength <= rule.min_relative_strength:
            fail = ReasonCode.SECTOR_RS_NOT_POSITIVE
        elif breadth is not None and breadth < rule.min_breadth_share:
            fail = ReasonCode.SECTOR_BREADTH_BELOW_MIN
        unknown: ReasonCode | None = None
        if strength is None:
            unknown = (
                ReasonCode.BENCHMARK_MISSING
                if item.benchmark_missing
                else ReasonCode.SECTOR_PROXY_MISSING
            )
        elif breadth is None:
            unknown = ReasonCode.SECTOR_BREADTH_UNKNOWN
        status, reason = _status(fail, unknown)
        evaluations.append(
            SectorEvaluation(
                sector=item.sector,
                proxy_instrument_id=item.proxy_instrument_id,
                status=status,
                reason_code=reason,
                selected=False,
                selection_rank=None,
                relative_strength=strength,
                breadth=breadth,
                member_count=item.member_count,
                above_count=item.above_count,
                thresholds=thresholds,
            )
        )
    qualified = sorted(
        (e for e in evaluations if e.status is StageStatus.PASS),
        key=lambda e: (-_known(e.relative_strength), e.sector),
    )
    undecided = [e for e in evaluations if e.status is StageStatus.UNKNOWN]
    decided: dict[str, SectorEvaluation] = {}
    for position, evaluation in enumerate(qualified, start=1):
        ahead = sum(1 for other in undecided if _could_outrank(other, evaluation))
        cut = _cut_status(position, ahead, rule.max_sectors)
        if cut is StageStatus.PASS:
            decided[evaluation.sector] = replace(evaluation, selected=True, selection_rank=position)
        elif cut is StageStatus.UNKNOWN:
            decided[evaluation.sector] = replace(
                evaluation, status=StageStatus.UNKNOWN, reason_code=ReasonCode.SECTOR_CUT_UNKNOWN
            )
        else:
            decided[evaluation.sector] = replace(
                evaluation, status=StageStatus.FAIL, reason_code=ReasonCode.SECTOR_BEYOND_CAP
            )
    return tuple(decided.get(evaluation.sector, evaluation) for evaluation in evaluations)


def _could_outrank(unknown: SectorEvaluation, passing: SectorEvaluation) -> bool:
    """Whether the UNKNOWN sector would sort before the passing one if its missing component
    turned out to pass: an unknown RS20 could take any value, a known one is compared exactly
    (Decimal comparisons do not round under the caller's context; negation does)."""
    if unknown.relative_strength is None:
        return True
    strength = _known(passing.relative_strength)
    return unknown.relative_strength > strength or (
        unknown.relative_strength == strength and unknown.sector < passing.sector
    )


def _evaluate_membership(
    stock: _Stock, sectors: Mapping[str, SectorEvaluation], context: _Context
) -> _StageOutcome:
    rule = context.setup.sector
    values, missing, record = _recorder(stock, context)
    strength_name = f"sector_relative_strength_{rule.return_window}"
    breadth_name = f"sector_breadth_{rule.breadth_sma_window}"
    sector = None if stock.sector is None else sectors.get(stock.sector)
    if sector is None:
        missing.extend((strength_name, breadth_name))
        return _StageOutcome(
            _evaluation(
                Stage.SECTOR,
                stock,
                _status(None, ReasonCode.SECTOR_MEMBERSHIP_UNKNOWN),
                values,
                (),
                missing,
            )
        )
    strength = record(strength_name, sector.relative_strength, UNIT_RATIO)
    record(breadth_name, sector.breadth, UNIT_RATIO)
    fail: ReasonCode | None = None
    unknown: ReasonCode | None = None
    if sector.status is StageStatus.FAIL:
        fail = ReasonCode.SECTOR_NOT_SELECTED
    elif sector.status is StageStatus.UNKNOWN:
        unknown = sector.reason_code
        if unknown is ReasonCode.SECTOR_CUT_UNKNOWN:
            # both sector values are known; what is missing is the sector's place at the cut
            missing.append(MISSING_SECTOR_SELECTION)
    return _StageOutcome(
        _evaluation(
            Stage.SECTOR, stock, _status(fail, unknown), values, sector.thresholds, missing
        ),
        strength,
    )


# --- stage 2: leader ---------------------------------------------------------------------------


def evaluate_leaders(
    values: Iterable[LeaderValues], setup: SetupDefinition, *, sector_return_missing: bool = False
) -> tuple[LeaderVerdict, ...]:
    """Apply the stage-2 rule to one sector's members; one verdict per member, in input order.

    A leader is in the top `share` by relative return, with close > SMA fast > SMA slow.
    `count = share × n` over all n members, rounded as the rule names (`ceil` in the shipped
    file); the members with a known relative return are ranked by it descending, then instrument
    id (position `p`). With `u` members whose relative return is unknown, `p` leads when
    `p + u <= count`, is UNKNOWN `LEADER_CUT_UNKNOWN` in the band when `p <= count < p + u`, and
    FAIL `LEADER_BELOW_CUT` when `p > count`: the three-way cut `evaluate_sectors` shares (ADR
    "Leader cut"). The trend comparisons are strict. A known failure wins over an unknown one,
    and the reason is the first failing check in the order cut, close vs SMA fast, SMA fast vs
    SMA slow, else the first unknown one: `SECTOR_PROXY_MISSING` when `sector_return_missing`
    (set first, as the producer finds it, so a member is never PASS then), `BARS_MISSING` for an
    unknown relative return, `LEADER_CUT_UNKNOWN`, `BARS_MISSING` for an unknown close or SMA
    (ADR "Status precedence"). The cut, the tie-break and the trend comparisons are exact on the
    eight-decimal contract values (decimal-v1); the ranking key negates the quantized relative
    return under the caller's context, as `evaluate_sectors` and `rank_candidates` do (#25
    decision 2, inherited unchanged).

    Under the count form (`LeaderCountRule`, #34; design 07 "Leaders and trend") `count` is the
    file's fixed count, cut by the same rule, and the one trend leg is close > EMA, strict, failing
    `TREND_CLOSE_NOT_ABOVE_EMA`; the order is the cut, the leg, then the unknowns, with
    `BARS_MISSING` for an unknown close or EMA. Members are ranked before the leg, so a leader
    failing it is not replaced by the next member.
    """
    rule = setup.leader
    members = tuple(values)
    relatives = {
        member.instrument_id: _optional_contract_value(member.relative_return) for member in members
    }
    known = sorted(
        (instrument_id for instrument_id, value in relatives.items() if value is not None),
        key=lambda instrument_id: (-_known(relatives[instrument_id]), instrument_id),
    )
    unknown_count = len(members) - len(known)
    count = (
        rule.count
        if isinstance(rule, LeaderCountRule)
        else _leader_count(rule.share, len(members), rule.count_rounding)
    )
    positions = {instrument_id: position for position, instrument_id in enumerate(known, start=1)}
    verdicts: list[LeaderVerdict] = []
    for member in members:
        fail: ReasonCode | None = None
        unknown = ReasonCode.SECTOR_PROXY_MISSING if sector_return_missing else None
        position: int | None = None
        in_band = False
        if relatives[member.instrument_id] is None:
            unknown = unknown or ReasonCode.BARS_MISSING
        else:
            position = positions[member.instrument_id]
            cut = _cut_status(position, unknown_count, count)
            if cut is StageStatus.FAIL:
                fail = ReasonCode.LEADER_BELOW_CUT
            elif cut is StageStatus.UNKNOWN:
                in_band = True
                unknown = unknown or ReasonCode.LEADER_CUT_UNKNOWN
        close = _optional_contract_value(member.close)
        if isinstance(rule, LeaderCountRule):
            ema = _optional_contract_value(member.ema)
            if close is not None and ema is not None and close <= ema:
                fail = fail or ReasonCode.TREND_CLOSE_NOT_ABOVE_EMA
            if close is None or ema is None:
                unknown = unknown or ReasonCode.BARS_MISSING
        else:
            sma_fast = _optional_contract_value(member.sma_fast)
            sma_slow = _optional_contract_value(member.sma_slow)
            if close is not None and sma_fast is not None and close <= sma_fast:
                fail = fail or ReasonCode.TREND_CLOSE_NOT_ABOVE_SMA50
            if sma_fast is not None and sma_slow is not None and sma_fast <= sma_slow:
                fail = fail or ReasonCode.TREND_SMA50_NOT_ABOVE_SMA200
            if close is None or sma_fast is None or sma_slow is None:
                unknown = unknown or ReasonCode.BARS_MISSING
        status, reason = _status(fail, unknown)
        verdicts.append(
            LeaderVerdict(
                status=status, reason_code=reason, position=position, count=count, in_band=in_band
            )
        )
    return tuple(verdicts)


def _evaluate_leaders(
    members: Sequence[_Stock], proxy_returns: Mapping[str, AlignedSeries], context: _Context
) -> dict[str, _StageOutcome]:
    rule = context.setup.leader
    return_name = f"return_{rule.return_window}"
    relative_name = f"relative_{return_name}"
    results: dict[str, _StageOutcome] = {}
    groups: dict[str, list[_Stock]] = {}
    for stock in members:
        if stock.sector is None:
            values, missing, record = _recorder(stock, context)
            record(relative_name, None, UNIT_RATIO)
            results[stock.instrument_id] = _StageOutcome(
                _evaluation(
                    Stage.LEADER,
                    stock,
                    _status(None, ReasonCode.SECTOR_MEMBERSHIP_UNKNOWN),
                    values,
                    (),
                    missing,
                )
            )
        else:
            groups.setdefault(stock.sector, []).append(stock)
    thresholds = rule.thresholds()
    for sector, group in groups.items():
        sector_return = _window_return(proxy_returns.get(sector, ()), rule.return_window)
        returns: list[Decimal | None] = []
        computed: list[LeaderValues] = []
        for stock in group:
            own = _window_return(stock.returns, rule.return_window)
            returns.append(own)
            relative_return = None
            if own is not None and sector_return is not None:
                with numeric_localcontext():
                    relative_return = own - sector_return
            if isinstance(rule, LeaderCountRule):
                item = LeaderValues(
                    instrument_id=stock.instrument_id,
                    relative_return=relative_return,
                    close=_last_close(stock.levels),
                    ema=_ema(stock.levels, rule.ema_window),
                )
            else:
                item = LeaderValues(
                    instrument_id=stock.instrument_id,
                    relative_return=relative_return,
                    close=_last_close(stock.levels),
                    sma_fast=_sma(stock.levels, rule.sma_fast),
                    sma_slow=_sma(stock.levels, rule.sma_slow),
                )
            computed.append(item)
        verdicts = evaluate_leaders(
            computed, context.setup, sector_return_missing=sector_return is None
        )
        for stock, own, item, verdict in zip(group, returns, computed, verdicts, strict=True):
            values, missing, record = _recorder(stock, context)
            record(return_name, own, UNIT_RATIO)
            record(f"sector_{return_name}", sector_return, UNIT_RATIO)
            relative = record(relative_name, item.relative_return, UNIT_RATIO)
            if verdict.position is not None:
                record("leader_rank", Decimal(verdict.position), UNIT_RANK)
            if verdict.in_band:
                missing.append(MISSING_LEADER_STATUS)
            record("leader_count", Decimal(verdict.count), UNIT_COUNT)
            record("close", item.close, UNIT_PRICE)
            if isinstance(rule, LeaderCountRule):
                record(f"ema_{rule.ema_window}", item.ema, UNIT_PRICE)
            else:
                record(f"sma_{rule.sma_fast}", item.sma_fast, UNIT_PRICE)
                record(f"sma_{rule.sma_slow}", item.sma_slow, UNIT_PRICE)
            results[stock.instrument_id] = _StageOutcome(
                _evaluation(
                    Stage.LEADER,
                    stock,
                    (verdict.status, verdict.reason_code),
                    values,
                    thresholds,
                    missing,
                ),
                relative,
            )
    return results


def _leader_count(share: Decimal, member_count: int, rounding: CountRounding) -> int:
    with numeric_localcontext():
        product = share * member_count
        mode = ROUND_CEILING if rounding is CountRounding.CEIL else ROUND_FLOOR
        return int(product.to_integral_value(rounding=mode))


# --- stage 3: consolidation ---------------------------------------------------------------------


def _evaluate_consolidation(stock: _Stock, context: _Context) -> _StageOutcome:
    rule = context.setup.consolidation
    values, missing, record = _recorder(stock, context)
    fail: ReasonCode | None = None
    base = window(stock.levels, rule.window)
    close = _last_close(stock.levels)
    width = record(
        f"base_width_{rule.window}",
        None if base is None or close is None else base_width(base, close),
        UNIT_RATIO,
    )
    if width is not None and width > rule.max_width:
        fail = fail or ReasonCode.BASE_TOO_WIDE
    atr_fast = _atr(stock.levels, rule.atr_fast)
    atr_slow = _atr(stock.levels, rule.atr_slow)
    record(f"atr_{rule.atr_fast}", atr_fast, UNIT_PRICE)
    record(f"atr_{rule.atr_slow}", atr_slow, UNIT_PRICE)
    atr_ratio = record(
        f"atr_ratio_{rule.atr_fast}_{rule.atr_slow}",
        None if atr_fast is None or atr_slow is None else ratio(atr_fast, atr_slow),
        UNIT_RATIO,
    )
    if atr_ratio is not None and atr_ratio > rule.max_atr_ratio:
        fail = fail or ReasonCode.ATR_RATIO_ABOVE_MAX
    fast_bars = window(stock.levels, rule.volume_fast)
    slow_bars = window(stock.levels, rule.volume_slow)
    volume_fast = (
        None if fast_bars is None else simple_moving_average([b.volume for b in fast_bars])
    )
    volume_slow = (
        None if slow_bars is None else simple_moving_average([b.volume for b in slow_bars])
    )
    volume_ratio = record(
        f"volume_ratio_{rule.volume_fast}_{rule.volume_slow}",
        None if volume_fast is None or volume_slow is None else ratio(volume_fast, volume_slow),
        UNIT_RATIO,
    )
    if volume_ratio is not None and volume_ratio > rule.max_volume_ratio:
        fail = fail or ReasonCode.VOLUME_RATIO_ABOVE_MAX
    thresholds = rule.thresholds()
    unknown = ReasonCode.BARS_MISSING if missing else None
    return _StageOutcome(
        _evaluation(
            Stage.CONSOLIDATION, stock, _status(fail, unknown), values, thresholds, missing
        ),
        width,
    )


# --- stage 4: accumulation proxy ----------------------------------------------------------------


def _evaluate_accumulation(stock: _Stock, context: _Context) -> FunnelEvaluation:
    rule = context.setup.accumulation
    values, missing, record = _recorder(stock, context)
    fail: ReasonCode | None = None
    unknown: ReasonCode | None = None
    direction = window(stock.levels, rule.window + 1)
    dollar = window(stock.dollar, rule.window)
    names = (
        f"up_dollar_volume_{rule.window}",
        f"down_dollar_volume_{rule.window}",
        f"accumulation_ratio_{rule.window}",
    )
    if direction is None or dollar is None:
        missing.extend(names)
        unknown = ReasonCode.BARS_MISSING
    else:
        outcome = accumulation_ratio([b.close for b in direction], dollar_volumes(dollar))
        if outcome is None:
            missing.append(names[2])
            unknown = ReasonCode.ACCUMULATION_NO_DIRECTIONAL_VOLUME
        else:
            up, down, share = outcome
            record(names[0], up, UNIT_USD)
            record(names[1], down, UNIT_USD)
            share_q = record(names[2], share, UNIT_RATIO)
            if share_q is not None and share_q < rule.min_ratio:
                fail = ReasonCode.ACCUMULATION_BELOW_MIN
    thresholds = rule.thresholds()
    return _evaluation(
        Stage.ACCUMULATION, stock, _status(fail, unknown), values, thresholds, missing
    )


# --- stage 5: setup qualification and the frozen instance ---------------------------------------


def corporate_action_status(
    actions: Sequence[CorporateActionRevision] | None,
    *,
    instrument_id: str,
    as_of: datetime,
    sessions: Sequence[SessionWindow],
    cutoff_index: int,
    next_session_date: date | None,
    raw: Sequence[BarRevision | None],
    adjusted: Sequence[BarRevision | None],
) -> SplitCheck:
    """Whether every split known at `as_of` is reflected in the split-adjusted series.

    The split-adjusted series is expressed in the cutoff day's share unit, so a session
    before k later splits carries their combined factor. For each split effective inside
    the listed sessions, the session before it and the effective session must satisfy
    `|raw × old − adjusted × new| ≤ quantum(adjusted) × new`, where `new`/`old` are the
    products over the splits effective after that session and the quantum is the adjusted
    close's own decimal place (a provider's rounding of the adjusted close is tolerated, a
    missing adjustment is not); otherwise the split is `SPLIT_UNRESOLVED`. A split effective
    on or before the first listed session needs no bar (the whole list is already in its
    unit) and is counted in `before_window`. A split effective after the cutoff but on or
    before the next session would move the frozen pivot's share unit and is
    `SPLIT_PENDING`. Without any corporate-action source the status is UNKNOWN.
    """
    if actions is None:
        return SplitCheck(StageStatus.UNKNOWN, ReasonCode.CORPORATE_ACTIONS_UNKNOWN, 0, 0)
    cutoff = to_utc_instant(as_of)
    listed = sessions[: cutoff_index + 1]
    cutoff_date = listed[-1].session_date
    fail: ReasonCode | None = None
    unknown: ReasonCode | None = None
    before_window = 0
    in_window: list[tuple[int, int, int]] = []
    for split in sorted(
        (
            action
            for action in actions
            if action.instrument_id == instrument_id
            and action.action_type is CorporateActionType.SPLIT
            and action.known_at <= cutoff
        ),
        key=lambda action: (action.effective_date, action.known_at),
    ):
        if split.effective_date > cutoff_date:
            if next_session_date is not None and split.effective_date <= next_session_date:
                fail = fail or ReasonCode.SPLIT_PENDING
            continue
        if split.effective_date <= listed[0].session_date:
            before_window += 1
            continue
        if split.ratio_numerator is None or split.ratio_denominator is None:
            raise ContractError(f"split of {instrument_id} carries no share ratio")
        effective = next(
            position
            for position, session in enumerate(listed)
            if session.session_date >= split.effective_date
        )
        in_window.append((effective, split.ratio_numerator, split.ratio_denominator))

    def factors(position: int) -> tuple[int, int]:
        new, old = 1, 1
        for effective, numerator, denominator in in_window:
            if effective > position:
                new *= numerator
                old *= denominator
        return new, old

    for effective, _, _ in in_window:
        pairs = tuple(
            (position, raw[position], adjusted[position]) for position in (effective - 1, effective)
        )
        if any(raw_bar is None or adjusted_bar is None for _, raw_bar, adjusted_bar in pairs):
            unknown = unknown or ReasonCode.BARS_MISSING
            continue
        for position, raw_bar, adjusted_bar in pairs:
            if raw_bar is None or adjusted_bar is None:
                continue
            new, old = factors(position)
            with numeric_localcontext():
                difference = abs(raw_bar.close * old - adjusted_bar.close * new)
                if difference > _quantum_of(adjusted_bar.close) * new:
                    fail = fail or ReasonCode.SPLIT_UNRESOLVED
    status, reason = _status(fail, unknown)
    return SplitCheck(status, reason, len(in_window), before_window)


def market_legs(values: MarketValues, rule: MarketRule) -> MarketLegs:
    """Each leg of design 07's market gate with its own verdict (#55): the index leg passes when its
    close is above its EMA, the volatility leg when its close is below `max_volatility_close`, each
    fails otherwise and is UNKNOWN when one of its values is None; both comparisons are strict, on
    the eight-decimal contract values (decimal-v1)."""
    index_close = _optional_contract_value(values.index_close)
    index_ema = _optional_contract_value(values.index_ema)
    volatility_close = _optional_contract_value(values.volatility_close)
    index = StageStatus.UNKNOWN
    if index_close is not None and index_ema is not None:
        index = StageStatus.PASS if index_close > index_ema else StageStatus.FAIL
    volatility = StageStatus.UNKNOWN
    if volatility_close is not None:
        volatility = (
            StageStatus.PASS if volatility_close < rule.max_volatility_close else StageStatus.FAIL
        )
    return MarketLegs(index=index, volatility=volatility)


def market_verdict(values: MarketValues, rule: MarketRule) -> tuple[StageStatus, ReasonCode | None]:
    """Apply the market gate of design 07 to its values; the (status, reason) pair of the run.

    The pair reads the legs' own verdicts (`market_legs`) in design 07's table order, index first,
    and a known failure wins over an unknown value: `MARKET_INDEX_NOT_ABOVE_EMA`, else
    `MARKET_VOLATILITY_NOT_BELOW_MAX`, else `BARS_MISSING` when a value is None (#35 decision 3).
    """
    return _market_pair(market_legs(values, rule))


def _market_pair(legs: MarketLegs) -> tuple[StageStatus, ReasonCode | None]:
    fail: ReasonCode | None = None
    if legs.index is StageStatus.FAIL:
        fail = ReasonCode.MARKET_INDEX_NOT_ABOVE_EMA
    if legs.volatility is StageStatus.FAIL:
        fail = fail or ReasonCode.MARKET_VOLATILITY_NOT_BELOW_MAX
    unknown: ReasonCode | None = None
    if StageStatus.UNKNOWN in (legs.index, legs.volatility):
        unknown = ReasonCode.BARS_MISSING
    return _status(fail, unknown)


def _market_gate(market: _Market, inputs: DailyInputs, context: _Context) -> MarketGate:
    """The run's market gate as its snapshot carries it (#57): the legs and the pair, and the values
    compared in stage 5's order, each stamped with its index's id or named missing, beside the
    rule's maximum."""
    values: list[ComputedNumericResult] = []
    missing: list[str] = []
    for name, value, instrument_id in (
        (MARKET_INDEX_CLOSE, market.values.index_close, inputs.index_instrument_id),
        (
            f"{MARKET_INDEX_EMA_PREFIX}{market.rule.index_ema_window}",
            market.values.index_ema,
            inputs.index_instrument_id,
        ),
        (VOLATILITY_CLOSE, market.values.volatility_close, inputs.volatility_instrument_id),
    ):
        if value is None or instrument_id is None:
            missing.append(name)
        else:
            values.append(_computed_value(name, value, UNIT_PRICE, instrument_id, context))
    status, reason = market.verdict
    return MarketGate(
        legs=market.legs,
        status=status,
        reason_code=reason,
        values=tuple(values),
        thresholds=market.rule.thresholds(),
        missing=tuple(missing),
    )


def setup_verdict(
    prior: Sequence[StageStatus],
    distance: Decimal | None,
    *,
    feature_missing: bool,
    split: SplitCheck,
    next_session_known: bool,
    setup: SetupDefinition,
    market: tuple[StageStatus, ReasonCode | None] | None = None,
) -> tuple[StageStatus, ReasonCode | None]:
    """Apply the stage-5 rule to computed values; the (status, reason) pair of one stock.

    `prior` holds the statuses of stages 1-4, `distance` the pivot distance `(P - C) / P` or None,
    `feature_missing` whether the stage recorded one of its features missing, `split` the result
    of `corporate_action_status`, and `market` the run's `market_verdict` pair under a definition
    with the market section, None without one (no market check, #35). The checks run in the
    stage's fixed order, the one issue #26 states with the market gate where design 07 places it:
    a FAIL among the prior stages (`PRIOR_STAGE_FAILED`), else an UNKNOWN one
    (`PRIOR_STAGE_UNKNOWN`); the market's FAIL or UNKNOWN reason; a distance above
    `max_pivot_distance` (`CLOSE_TOO_FAR_BELOW_PIVOT`, design 03 "at most 3% below the top of the
    base"), compared at its eight-decimal contract value (decimal-v1); the split check's FAIL or
    UNKNOWN reason; no next session (`NEXT_SESSION_UNKNOWN`); last, a missing feature
    (`BARS_MISSING`, #26 decision 1). A known failure wins over every unknown, and the first of
    each kind is reported (ADR "Status precedence"). Under the definition's `gates`
    `leader_and_market` (#36, design 07 "Stage 5, ranking and stage 6") the prior stages read are
    stage 2 alone and the distance is never compared: stages 1, 3 and 4 and the distance are
    zero-weight context. Inputs `evaluate_daily` never produces (#26 decision 3, #35 decision 4
    and its review, #36 decision 1): a `prior` that is not four statuses, a split check or a
    market pair whose status and reason disagree raise `ContractError`, as does a market pair left
    out under a definition with the market section or passed under one without it; an unknown
    distance with no feature recorded missing still counts as a missing feature, so it is never
    PASS, under the gates too.
    """
    if len(prior) != 4:
        raise ContractError(f"prior must hold the four statuses of stages 1-4, not {len(prior)}")
    if (split.status is StageStatus.PASS) != (split.reason_code is None):
        raise ContractError(
            f"split check {split.status} with reason {split.reason_code}: "
            "a PASS carries no reason, a FAIL or UNKNOWN one"
        )
    if (market is None) != (setup.market is None):
        raise ContractError(
            f"market pair {market} under a definition "
            f"{'without' if setup.market is None else 'with'} the market section: "
            "the pair is passed exactly when the section exists"
        )
    market_status, market_reason = (StageStatus.PASS, None) if market is None else market
    if (market_status is StageStatus.PASS) != (market_reason is None):
        raise ContractError(
            f"market verdict {market_status} with reason {market_reason}: "
            "a PASS carries no reason, a FAIL or UNKNOWN one"
        )
    fail: ReasonCode | None = None
    unknown: ReasonCode | None = None
    gating = _gating_statuses(prior, setup)
    if any(status is StageStatus.FAIL for status in gating):
        fail = ReasonCode.PRIOR_STAGE_FAILED
    elif any(status is StageStatus.UNKNOWN for status in gating):
        unknown = ReasonCode.PRIOR_STAGE_UNKNOWN
    if market_status is StageStatus.FAIL:
        fail = fail or market_reason
    elif market_status is StageStatus.UNKNOWN:
        unknown = unknown or market_reason
    quantized = _optional_contract_value(distance)
    if setup.gates is None and quantized is not None and quantized > setup.setup.max_pivot_distance:
        fail = fail or ReasonCode.CLOSE_TOO_FAR_BELOW_PIVOT
    if split.status is StageStatus.UNKNOWN:
        unknown = unknown or split.reason_code
    elif split.status is StageStatus.FAIL:
        fail = fail or split.reason_code
    if not next_session_known:
        unknown = unknown or ReasonCode.NEXT_SESSION_UNKNOWN
    if feature_missing or quantized is None:
        unknown = unknown or ReasonCode.BARS_MISSING
    return _status(fail, unknown)


def _evaluate_setup(
    stock: _Stock,
    prior: Sequence[FunnelEvaluation],
    actions: Sequence[CorporateActionRevision] | None,
    sessions: Sequence[SessionWindow],
    index: int,
    next_session: SessionWindow | None,
    market: _Market | None,
    context: _Context,
) -> tuple[FunnelEvaluation, _SetupValues | None]:
    rule = context.setup.setup
    values, missing, record = _recorder(stock, context)
    statuses = tuple(e.status for e in prior)
    gating = _gating_statuses(statuses, context.setup)
    if StageStatus.UNKNOWN in gating and StageStatus.FAIL not in gating:
        missing.append(MISSING_PRIOR_STAGES)
    if market is not None:
        # the market's values first, as it is checked first; a missing one is named (#35)
        record(MARKET_INDEX_CLOSE, market.values.index_close, UNIT_PRICE)
        record(
            f"{MARKET_INDEX_EMA_PREFIX}{market.rule.index_ema_window}",
            market.values.index_ema,
            UNIT_PRICE,
        )
        record(VOLATILITY_CLOSE, market.values.volatility_close, UNIT_PRICE)

    missing_before_features = len(missing)
    base = window(stock.levels, rule.base_window)
    pivot = record("pivot", None if base is None else max(b.high for b in base), UNIT_PRICE)
    boundary = record(
        "invalidation_boundary", None if base is None else min(b.low for b in base), UNIT_PRICE
    )
    atr = _atr(stock.levels, rule.atr_window)
    record(f"atr_{rule.atr_window}", atr, UNIT_PRICE)
    epsilon_value = None
    if atr is not None:
        with numeric_localcontext():
            epsilon_value = rule.epsilon_atr_multiple * atr
    epsilon = record("epsilon", epsilon_value, UNIT_PRICE)
    close = record("close", _last_close(stock.levels), UNIT_PRICE)
    distance_value = None
    if pivot is not None and close is not None and pivot != 0:
        with numeric_localcontext():
            distance_value = (pivot - close) / pivot
    distance = record(PIVOT_DISTANCE, distance_value, UNIT_RATIO)
    feature_missing = len(missing) > missing_before_features

    check = corporate_action_status(
        actions,
        instrument_id=stock.instrument_id,
        as_of=context.as_of,
        sessions=sessions,
        cutoff_index=index,
        next_session_date=None if next_session is None else next_session.session_date,
        raw=stock.dollar,
        adjusted=stock.levels,
    )
    resolved = None
    if check.status is not StageStatus.UNKNOWN:
        resolved = Decimal(1 if check.status is StageStatus.PASS else 0)
    record("split_resolved", resolved, UNIT_FLAG)
    if actions is not None:
        record("splits_checked", Decimal(check.checked), UNIT_COUNT)
        record("splits_before_window", Decimal(check.before_window), UNIT_COUNT)
    if next_session is None:
        missing.append(MISSING_EXPIRES_AT)
    decided = setup_verdict(
        statuses,
        distance,
        feature_missing=feature_missing,
        split=check,
        next_session_known=next_session is not None,
        setup=context.setup,
        market=None if market is None else market.verdict,
    )
    thresholds = (
        rule.thresholds() if market is None else market.rule.thresholds() + rule.thresholds()
    )
    evaluation = _evaluation(Stage.SETUP, stock, decided, values, thresholds, missing)
    frozen = None
    if (
        evaluation.status is StageStatus.PASS
        and pivot is not None
        and boundary is not None
        and epsilon is not None
        and next_session is not None
    ):
        # `d`'s split-adjusted low beside each v2 event (#38): a PASS read `d`'s close, so `d`'s
        # bar exists
        low = None
        if context.setup.gates is not None:
            low = quantize_contract_value(_known(stock.levels[-1]).low)
        frozen = _SetupValues(
            pivot=pivot,
            boundary=boundary,
            epsilon=epsilon,
            expires_at=next_session.close_at,
            previous_session_low=low,
        )
    return evaluation, frozen


def _gating_statuses(prior: Sequence[StageStatus], setup: SetupDefinition) -> Sequence[StageStatus]:
    """The prior statuses stage 5 reads: stages 1-4, or stage 2's alone under the `gates`
    `leader_and_market` (#36)."""
    return prior if setup.gates is None else prior[1:2]


def _freeze(instrument_id: str, values: _SetupValues, context: _Context) -> SetupInstance:
    if values.expires_at <= context.as_of:
        raise ContractError("a setup cannot expire before its cutoff")
    return SetupInstance(
        setup_instance_id=f"{context.run.calculation_run_id}:{instrument_id}",
        setup_id=context.setup.setup_id,
        setup_version=context.setup.setup_version,
        instrument_id=instrument_id,
        calculation_run_id=context.run.calculation_run_id,
        pivot=values.pivot,
        invalidation_boundary=values.boundary,
        epsilon=values.epsilon,
        as_of=context.as_of,
        created_at=to_utc_instant(context.run.created_at),
        expires_at=values.expires_at,
        previous_session_low=values.previous_session_low,
    )


# --- ranking -----------------------------------------------------------------------------------


def rank_candidates(
    records: Iterable[RankingRecord], *, max_rows: int, gates: Gates | None = None
) -> tuple[tuple[RankingRecord, ...], tuple[RankingRecord, ...]]:
    """Sector strength, relative return and liquidity descending, base width ascending, id.

    That is design 01's order, in which an unknown key is refused. Under the definition's `gates`
    `leader_and_market` (#36, design 07 "Stage 5, ranking and stage 6") the order is relative
    return descending, then id: the other keys are context and never rank. Returns the displayed
    rows (at most `max_rows`) and the survivors beyond the limit.
    """
    if max_rows < 0:
        raise ContractError("max_rows must not be negative")
    if gates is None:
        ordered = sorted(
            records,
            key=lambda r: (
                -_known(r.sector_relative_strength),
                -r.relative_return,
                _known(r.base_width),
                -r.median_dollar_volume,
                r.instrument_id,
            ),
        )
    else:
        ordered = sorted(records, key=lambda r: (-r.relative_return, r.instrument_id))
    return tuple(ordered[:max_rows]), tuple(ordered[max_rows:])


# --- zero-weight context ------------------------------------------------------------------------


def _row_context(
    stock: _Stock,
    proxy_levels: AlignedSeries,
    proxy_dollar: AlignedSeries,
    index_returns: AlignedSeries,
    sessions: Sequence[SessionWindow],
    rule: ContextRule,
) -> tuple[ContextValue, ...]:
    """The zero-weight context values of one displayed row (#37, design 07 "Context (zero
    weight)"), each quantized once, or None when its window is short or has a gap or its
    denominator is zero; the names carry the section's windows. The stock's own values read its
    split-adjusted bars, the returns its total-return bars and the index's; the sector proxy's
    up-volume share is design 03's stage-4 formula on the proxy's bars."""
    # a ranked row has `d`'s split-adjusted close: stage 2's trend leg reads it
    close = _known(_last_close(stock.levels))
    values: list[ContextValue] = []

    def add(name: str, value: Decimal | None) -> None:
        values.append(ContextValue(name, _optional_contract_value(value), UNIT_RATIO))

    for length in (rule.ema_fast, rule.ema_slow):
        ema = _ema(stock.levels, length)
        # `C_d / EMA_n - 1`, the return arithmetic with its zero guard
        add(f"distance_to_ema_{length}", None if ema is None else n_session_return(ema, close))
    volume = rule.relative_volume_window
    add(f"relative_volume_{volume}", _relative_volume(stock.levels, volume))
    ranges = window(stock.levels, rule.adr_window)
    add(f"adr_pct_{rule.adr_window}", None if ranges is None else average_daily_range(ranges))
    atr = _atr(stock.levels, rule.atr_window)
    add(f"atr_pct_{rule.atr_window}", None if atr is None else ratio(atr, close))
    own = _window_return(stock.returns, rule.return_window)
    market = _window_return(index_returns, rule.return_window)
    relative = None
    if own is not None and market is not None:
        with numeric_localcontext():
            relative = own - market
    add(f"relative_return_vs_market_{rule.return_window}", relative)
    jump_name = f"largest_jump_{rule.jump_window}"
    closes = window(stock.returns, rule.jump_window + 1)
    found = None if closes is None else largest_return([bar.close for bar in closes])
    jump: Decimal | None = None
    jump_date: date | None = None
    jump_volume: Decimal | None = None
    if found is not None:
        offset, jump = found
        # the jump's slot in the session-aligned series, whose last slot is `d`
        position = len(stock.returns) - rule.jump_window - 1 + offset
        jump_date = sessions[position].session_date
        jump_volume = _relative_volume(stock.levels[: position + 1], volume)
    add(jump_name, jump)
    values.append(ContextValue(f"{jump_name}_date", jump_date, UNIT_DATE))
    add(f"{jump_name}_relative_volume_{volume}", jump_volume)
    direction = window(proxy_levels, rule.up_volume_window + 1)
    dollar = window(proxy_dollar, rule.up_volume_window)
    share: Decimal | None = None
    if direction is not None and dollar is not None:
        outcome = accumulation_ratio([bar.close for bar in direction], dollar_volumes(dollar))
        if outcome is not None:
            _, _, share = outcome
    add(f"{PROXY_SHARE_PREFIX}{rule.up_volume_window}", share)
    return tuple(values)


def _relative_volume(series: AlignedSeries, length: int) -> Decimal | None:
    """`RVOLn` at the series' last session: its volume over the mean volume of the `length`
    sessions before it, in the series' shares (design 07 "Notation"); a short or gapped window or
    a zero mean is None."""
    bars = window(series, length + 1)
    if bars is None:
        return None
    mean = simple_moving_average([bar.volume for bar in bars[:-1]])
    return None if mean is None else ratio(bars[-1].volume, mean)


# --- canonical document ------------------------------------------------------------------------


def candidate_snapshot_document(snapshot: CandidateSnapshot) -> dict[str, CanonicalValue]:
    """The semantic content of a snapshot: no run id, instance id or execution clock time, and no
    setup's `previous_session_low`, which only the reclaim event's document shows (#38)."""
    sectors: list[CanonicalValue] = [
        {
            "sector": s.sector,
            "proxy_instrument_id": s.proxy_instrument_id,
            "status": s.status.value,
            "reason_code": None if s.reason_code is None else s.reason_code.value,
            "selected": s.selected,
            "selection_rank": s.selection_rank,
            "relative_strength": _optional_text(s.relative_strength),
            "breadth": _optional_text(s.breadth),
            "member_count": s.member_count,
            "above_count": s.above_count,
            "thresholds": _thresholds_document(s.thresholds),
        }
        for s in sorted(snapshot.sectors, key=lambda s: s.sector)
    ]
    evaluations: list[CanonicalValue] = [
        {
            "stage": e.stage.value,
            "instrument_id": e.instrument_id,
            "status": e.status.value,
            "reason_code": None if e.reason_code is None else e.reason_code.value,
            "values": _values_document(e.values),
            "thresholds": _thresholds_document(e.thresholds),
            "missing": _text_list(e.missing),
        }
        for e in sorted(
            snapshot.evaluations, key=lambda e: (_STAGE_ORDER[e.stage], e.instrument_id)
        )
    ]
    counts: dict[str, CanonicalValue] = {
        c.stage.value: {"pass": c.passed, "fail": c.failed, "unknown": c.unknown}
        for c in snapshot.stage_counts
    }
    watchlist: list[CanonicalValue] = [
        {
            "rank": row.rank,
            "instrument_id": row.instrument_id,
            "sector": row.sector,
            "sector_relative_strength": _optional_text(row.sector_relative_strength),
            "relative_return": canonical_numeric_text(row.relative_return),
            "base_width": _optional_text(row.base_width),
            "median_dollar_volume": canonical_numeric_text(row.median_dollar_volume),
            "setup": {
                "setup_id": row.setup_instance.setup_id,
                "setup_version": row.setup_instance.setup_version,
                "pivot": canonical_numeric_text(row.setup_instance.pivot),
                "invalidation_boundary": canonical_numeric_text(
                    row.setup_instance.invalidation_boundary
                ),
                "epsilon": canonical_numeric_text(row.setup_instance.epsilon),
                "as_of": canonical_instant_text(row.setup_instance.as_of),
                "expires_at": canonical_instant_text(row.setup_instance.expires_at),
            },
            # only a row with context writes the key, so v1 and gates-only rows keep their bytes
            **({} if row.context is None else {"context": _context_document(row.context)}),
        }
        for row in snapshot.watchlist
    ]
    return {
        "as_of": canonical_instant_text(snapshot.as_of),
        "session_date": snapshot.session_date.isoformat(),
        "next_session_date": None
        if snapshot.next_session_date is None
        else snapshot.next_session_date.isoformat(),
        "dataset_manifest_hash": snapshot.dataset_manifest_hash,
        "setup_id": snapshot.setup_id,
        "setup_version": snapshot.setup_version,
        "setup_definition_hash": snapshot.setup_definition_hash,
        "numeric_policy_version": snapshot.numeric_policy_version,
        "time_policy_version": snapshot.time_policy_version,
        "sectors": sectors,
        "evaluations": evaluations,
        "stage_counts": counts,
        "watchlist": watchlist,
        "beyond_limit": list(snapshot.beyond_limit),
    }


def candidate_snapshot_hash(snapshot: CandidateSnapshot) -> str:
    return sha256_hex(canonical_json_bytes(candidate_snapshot_document(snapshot)))


# --- helpers -----------------------------------------------------------------------------------


_STAGE_ORDER: Final = {stage: position for position, stage in enumerate(Stage)}


def _memberships_by_instrument(
    memberships: Iterable[SectorMembership],
) -> dict[str, tuple[SectorMembership, ...]]:
    grouped: dict[str, list[SectorMembership]] = {}
    for membership in memberships:
        grouped.setdefault(membership.instrument_id, []).append(membership)
    return {instrument_id: tuple(rows) for instrument_id, rows in grouped.items()}


def _membership_at(memberships: Iterable[SectorMembership], as_of: datetime) -> str | None:
    """The single sector binding valid and known at `as_of`; none or several is unknown.

    A binding is valid on `[valid_from, valid_to)`: at the instant `valid_to` it has ended, and
    a successor starting there holds alone (ADR "Pre-feed decision round", 2026-09-30; #20).
    """
    sectors = {
        m.sector
        for m in memberships
        if m.known_at <= as_of
        and m.valid_from <= as_of
        and (m.valid_to is None or as_of < m.valid_to)
    }
    return next(iter(sectors)) if len(sectors) == 1 else None


type _Binding = tuple[str, str, datetime, str]
"""One index binding: instrument, index, `valid_from` and source (#40)."""


def _index_members_at(
    memberships: Iterable[IndexMembership], index_ids: tuple[str, ...], as_of: datetime
) -> frozenset[str]:
    """The instruments holding a binding to a named index at `as_of` (#40, design 07 "Universe").

    A binding is one (instrument, index, `valid_from`, source), valid on `[valid_from, valid_to)`
    as a sector binding is (#20). Of its rows known at `as_of` only the one learned last counts,
    so a later row closing it ends it from when it is learned (owner decision 3 of 2026-10-14);
    two of its rows learned at one instant with different ends are refused, as a revision tie is
    (#20), whether or not a later row supersedes them.
    """
    learned: dict[tuple[_Binding, datetime], IndexMembership] = {}
    for row in memberships:
        if row.index_id not in index_ids or row.known_at > as_of:
            continue
        binding = (row.instrument_id, row.index_id, row.valid_from, row.source)
        held = learned.setdefault((binding, row.known_at), row)
        if held.valid_to != row.valid_to:
            raise ContractError(
                f"the index membership of {row.instrument_id} in {row.index_id} from "
                f"{canonical_instant_text(row.valid_from)} ({row.source}) has two rows learned at "
                f"the same instant {canonical_instant_text(row.known_at)} with different valid_to"
            )
    latest: dict[_Binding, IndexMembership] = {}
    for (binding, _), row in learned.items():
        if binding not in latest or row.known_at > latest[binding].known_at:
            latest[binding] = row
    return frozenset(
        row.instrument_id
        for row in latest.values()
        if row.valid_from <= as_of and (row.valid_to is None or as_of < row.valid_to)
    )


def _last_close(series: AlignedSeries) -> Decimal | None:
    """The cutoff session's close, unquantized; None when that session has no bar."""
    if not series or series[-1] is None:
        return None
    return series[-1].close


def _window_return(series: AlignedSeries, length: int) -> Decimal | None:
    bars = window(series, length + 1)
    if bars is None:
        return None
    return n_session_return(bars[0].close, bars[-1].close)


def _sma(series: AlignedSeries, length: int) -> Decimal | None:
    bars = window(series, length)
    return None if bars is None else simple_moving_average([b.close for b in bars])


def _ema(series: AlignedSeries, length: int) -> Decimal | None:
    """Unquantized `EMA_length` over the last `5 × length` closes (design 07 "Notation"); a short
    or gapped window is None before the feature is reached, as for the SMA (#34)."""
    bars = window(series, EMA_WINDOW_FACTOR * length)
    return None if bars is None else exponential_moving_average([b.close for b in bars], length)


def _atr(series: AlignedSeries, length: int) -> Decimal | None:
    """Unquantized ATR over the last `length` true ranges (`length + 1` bars)."""
    bars = window(series, length + 1)
    return None if bars is None else average_true_range(bars)


def _quantum_of(value: Decimal) -> Decimal:
    """One unit of the value's last decimal place; a value without decimals has quantum 1."""
    exponent = value.as_tuple().exponent
    if not isinstance(exponent, int):
        raise ContractError(f"{value!s} is not a finite close")
    return Decimal(1).scaleb(min(exponent, 0))


def _status(
    fail: ReasonCode | None, unknown: ReasonCode | None
) -> tuple[StageStatus, ReasonCode | None]:
    if fail is not None:
        return StageStatus.FAIL, fail
    if unknown is not None:
        return StageStatus.UNKNOWN, unknown
    return StageStatus.PASS, None


def _cut_status(position: int, unknown_ahead: int, cap: int) -> StageStatus:
    """The three-way cut of stages 1 and 2 at a cap counted strictly: PASS when
    `position + unknown_ahead <= cap`, UNKNOWN when `position <= cap < position + unknown_ahead`,
    FAIL when `position > cap`. Each caller counts its own `unknown_ahead` and maps the outcome to
    its own reason codes (ADR "Leader cut"; "Stage-1 sector cut UNKNOWN")."""
    if position > cap:
        return StageStatus.FAIL
    if position + unknown_ahead > cap:
        return StageStatus.UNKNOWN
    return StageStatus.PASS


def _evaluation(
    stage: Stage,
    stock: _Stock,
    decided: tuple[StageStatus, ReasonCode | None],
    values: Sequence[ComputedNumericResult],
    thresholds: Sequence[ThresholdValue],
    missing: Sequence[str],
) -> FunnelEvaluation:
    """One stage's evaluation from the (status, reason) pair `_status` decided.

    Both missing-name invariants hold here, the code mirror of `funnel_evaluation_unknown` and
    `funnel_evaluation_pass` in migration 0005: an UNKNOWN names at least one missing feature, a
    PASS names none. The third, `funnel_evaluation_reason` (a PASS has no reason, every other
    status one), holds because `_status` decides the pair.
    """
    status, reason = decided
    if status is StageStatus.UNKNOWN and not missing:
        raise ContractError(
            f"{stage.value} of {stock.instrument_id} is UNKNOWN without a missing feature"
        )
    if status is StageStatus.PASS and missing:
        raise ContractError(
            f"{stage.value} of {stock.instrument_id} is PASS with a missing feature: "
            f"{', '.join(missing)}"
        )
    return FunnelEvaluation(
        stage=stage,
        instrument_id=stock.instrument_id,
        status=status,
        reason_code=reason,
        values=tuple(values),
        thresholds=tuple(thresholds),
        missing=tuple(missing),
    )


type _Recorder = Callable[[str, Decimal | None, str], Decimal | None]


def _recorder(
    stock: _Stock, context: _Context
) -> tuple[list[ComputedNumericResult], list[str], _Recorder]:
    """A stage's value and missing lists and the recorder bound to them, `stock` and `context`.

    `record(name, value, unit)` stamps a computed value with its run, dataset, setup and cutoff
    provenance and quantizes it once, or names it in `missing` when it is None; it returns the
    quantized value.
    """
    values: list[ComputedNumericResult] = []
    missing: list[str] = []

    def record(name: str, value: Decimal | None, unit: str) -> Decimal | None:
        if value is None:
            missing.append(name)
            return None
        result = _computed_value(name, value, unit, stock.instrument_id, context)
        values.append(result)
        return result.value

    return values, missing, record


def _computed_value(
    name: str, value: Decimal, unit: str, instrument_id: str, context: _Context
) -> ComputedNumericResult:
    """A value of `instrument_id`, quantized once and stamped with its run, dataset, setup and
    cutoff provenance."""
    return ComputedNumericResult(
        feature_name=name,
        value=quantize_contract_value(value),
        unit=unit,
        instrument_id=instrument_id,
        calculation_run_id=context.run.calculation_run_id,
        dataset_manifest_id=context.run.dataset_manifest_hash,
        setup_version=context.setup.setup_version,
        as_of=context.as_of,
    )


def _values_document(values: Sequence[ComputedNumericResult]) -> dict[str, CanonicalValue]:
    names = [v.feature_name for v in values]
    if len(set(names)) != len(names):
        raise ContractError(f"duplicate feature names in one evaluation: {sorted(names)}")
    return {
        v.feature_name: {"value": canonical_numeric_text(v.value), "unit": v.unit}
        for v in sorted(values, key=lambda v: v.feature_name)
    }


def _context_document(values: Sequence[ContextValue]) -> dict[str, CanonicalValue]:
    """A row's context block (#37): each value by name with its text or null, its unit and, when
    null, its own name as missing, never 0."""
    names = [v.name for v in values]
    if len(set(names)) != len(names):
        raise ContractError(f"duplicate context names in one row: {sorted(names)}")
    return {
        v.name: {
            "value": _context_text(v.value),
            "unit": v.unit,
            "missing": [] if v.value is not None else [v.name],
        }
        for v in values
    }


def _context_text(value: Decimal | date | None) -> str | None:
    """A context value's canonical text: eight decimals, or the ISO session date."""
    if value is None or isinstance(value, Decimal):
        return _optional_text(value)
    return value.isoformat()


def _thresholds_document(thresholds: Sequence[ThresholdValue]) -> dict[str, CanonicalValue]:
    return {
        t.name: {"value": canonical_numeric_text(t.value), "unit": t.unit}
        for t in sorted(thresholds, key=lambda t: t.name)
    }


def _text_list(values: Iterable[str]) -> list[CanonicalValue]:
    return [value for value in sorted(values)]


def _optional_text(value: Decimal | None) -> str | None:
    return None if value is None else canonical_numeric_text(value)


def _optional_contract_value(value: Decimal | None) -> Decimal | None:
    return None if value is None else quantize_contract_value(value)


def _known[T](value: T | None) -> T:
    if value is None:
        raise ContractError("a ranked value cannot be unknown")
    return value


# The steps of each `gates` value in order (#54, design 07 "Gates"), each with the stage it reads;
# the market's None is the run's verdict, which stage 5 applies once to every stock.
_FUNNEL_STEPS: Final[Mapping[Gates, tuple[tuple[FunnelStep, Stage | None], ...]]] = {
    Gates.LEADER_AND_MARKET: (
        (FunnelStep.UNIVERSE, Stage.UNIVERSE),
        (FunnelStep.LEADER, Stage.LEADER),
        (FunnelStep.MARKET, None),
        (FunnelStep.SETUP, Stage.SETUP),
    ),
}


def gate_funnel(
    evaluations: Iterable[FunnelEvaluation], market: StageStatus, *, gates: Gates
) -> GateFunnel:
    """The gate funnel of a run under the definition's `gates` (#54): per step in order, how many
    instruments reached it and how many of them passed, failed or were unknown there.

    Every instrument with a universe evaluation reaches the first step but one the universe fails
    on its type, an input of the scan such as a sector fund or the benchmark, which no step counts
    (#58: the Stocks table leaves it out). An instrument reaches a later step only when it passed
    every earlier one, so an UNKNOWN stops it as a FAIL does and is counted apart. The market step
    has no evaluation of its own: `market`, the run's verdict, passes, fails or leaves unknown
    every instrument reaching it. The stages no step reads (1, 3 and 4 under `leader_and_market`)
    are named as context. Unlike `stage_counts`, which counts each stage over the whole universe,
    the funnel is not part of the canonical output."""
    evaluation_of = {(e.stage, e.instrument_id): e for e in evaluations}
    reached = [
        instrument
        for (stage, instrument), evaluation in evaluation_of.items()
        if stage is Stage.UNIVERSE
        and evaluation.reason_code is not ReasonCode.UNIVERSE_INSTRUMENT_TYPE_EXCLUDED
    ]
    steps = []
    for step, stage in _FUNNEL_STEPS[gates]:
        statuses = [market if stage is None else evaluation_of[stage, i].status for i in reached]
        steps.append(
            FunnelCount(
                step=step,
                reached=len(statuses),
                passed=statuses.count(StageStatus.PASS),
                failed=statuses.count(StageStatus.FAIL),
                unknown=statuses.count(StageStatus.UNKNOWN),
            )
        )
        reached = [
            i for i, status in zip(reached, statuses, strict=True) if status is StageStatus.PASS
        ]
    read = {stage for _, stage in _FUNNEL_STEPS[gates]}
    return GateFunnel(steps=tuple(steps), context=tuple(s for s in Stage if s not in read))


def _counts(evaluations: Sequence[FunnelEvaluation]) -> tuple[StageCounts, ...]:
    counts = []
    for stage in Stage:
        of_stage = [e for e in evaluations if e.stage is stage]
        counts.append(
            StageCounts(
                stage=stage,
                passed=sum(1 for e in of_stage if e.status is StageStatus.PASS),
                failed=sum(1 for e in of_stage if e.status is StageStatus.FAIL),
                unknown=sum(1 for e in of_stage if e.status is StageStatus.UNKNOWN),
            )
        )
    return tuple(counts)
