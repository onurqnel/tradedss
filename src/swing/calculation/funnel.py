"""The daily funnel: initial universe, stages 1-5, deterministic ranking and the frozen setup.

`evaluate_daily` is the single entry point for the live scan and for replay (#4). It is pure:
it receives every bar revision it may consider, the ordered session list, point-in-time
sector memberships, the corporate actions known so far, the typed setup definition, the
information cutoff `as_of` and the run identity, and returns an immutable
`CandidateSnapshot`. It reads no clock, file, database or network.

Rules implemented (docs/design/03-funnel-and-reclaim.md; owner decisions of 2026-09-11 in
the ADR): windows are the last n sessions of the session list and a missing session bar
inside a window makes the feature UNKNOWN; price bases are raw for the universe price and
every dollar volume, split-adjusted for levels, averages, true range, the base and the
up/down direction, total-return for the 20- and 60-session returns; a stage is FAIL when a
known component fails, else UNKNOWN when a component is unknown, else PASS; comparisons,
ranking and the frozen pivot, boundary and epsilon use the eight-decimal contract values.
"""

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime
from decimal import ROUND_CEILING, ROUND_FLOOR, Decimal
from typing import Final, final

from swing.calculation.contracts import (
    CanonicalValue,
    ContractError,
    canonical_json_bytes,
    contract_value_text,
    sha256_hex,
)
from swing.calculation.features import (
    accumulation_ratio,
    average_true_range,
    base_width,
    dollar_volume,
    median,
    n_session_return,
    ratio,
    simple_moving_average,
)
from swing.calculation.numeric import (
    NUMERIC_POLICY_VERSION,
    numeric_localcontext,
    quantize_contract_value,
)
from swing.calculation.reasons import ReasonCode, Stage, StageStatus
from swing.calculation.series import (
    AlignedSeries,
    align,
    cutoff_index,
    select_daily_bars,
    validate_sessions,
    window,
)
from swing.calculation.setup import CountRounding, SetupDefinition
from swing.calculation.timebase import (
    TIME_POLICY_VERSION,
    canonical_instant_text,
    to_utc_instant,
)
from swing.calculation.types import (
    BarRevision,
    CandidateSnapshot,
    ComputedNumericResult,
    CorporateActionRevision,
    CorporateActionType,
    FunnelEvaluation,
    Instrument,
    PriceBasis,
    SectorEvaluation,
    SectorMembership,
    SessionWindow,
    SetupInstance,
    StageCounts,
    ThresholdValue,
    WatchlistRow,
)

COMMON_STOCK: Final = "common_stock"
"""`instrument.instrument_type` of an initial-universe candidate; ETFs are benchmarks only."""

UNIT_PRICE: Final = "price"
UNIT_RATIO: Final = "ratio"
UNIT_USD: Final = "usd"
UNIT_SESSIONS: Final = "sessions"
UNIT_COUNT: Final = "count"
UNIT_FLAG: Final = "flag"

_LEVELS: Final = PriceBasis.SPLIT_ADJUSTED
_RETURNS: Final = PriceBasis.TOTAL_RETURN
_DOLLAR: Final = PriceBasis.RAW
_ZERO: Final = Decimal(0)


@final
@dataclass(frozen=True, slots=True)
class RunIdentity:
    """Execution identity supplied by the caller; the engine reads no clock and mints no id."""

    calculation_run_id: str
    dataset_manifest_hash: str
    created_at: datetime


@final
@dataclass(frozen=True, slots=True)
class DailyInputs:
    """Everything the daily scan may look at; selection by `as_of` happens inside the engine.

    `corporate_actions=None` means no corporate-action source was supplied at all, which
    makes stage 5 UNKNOWN for every stock; an empty tuple means a source that lists none.
    """

    instruments: tuple[Instrument, ...]
    sector_memberships: tuple[SectorMembership, ...]
    sector_proxies: Mapping[str, str]
    benchmark_instrument_id: str
    sessions: tuple[SessionWindow, ...]
    bars: tuple[BarRevision, ...]
    corporate_actions: tuple[CorporateActionRevision, ...] | None


@final
@dataclass(frozen=True, slots=True)
class SectorValues:
    """Computed stage-1 inputs of one sector before the selection rule is applied."""

    sector: str
    proxy_instrument_id: str
    relative_strength: Decimal | None
    breadth: Decimal | None
    member_count: int
    above_count: int | None
    benchmark_missing: bool = False


@final
@dataclass(frozen=True, slots=True)
class RankingRecord:
    """A stage-5 survivor with its four ranking keys (design 01), all contract values."""

    instrument_id: str
    sector: str
    sector_relative_strength: Decimal
    relative_return: Decimal
    base_width: Decimal
    median_dollar_volume: Decimal


@dataclass(frozen=True, slots=True)
class _Stock:
    instrument_id: str
    sector: str | None
    levels: AlignedSeries
    returns: AlignedSeries
    dollar: AlignedSeries


@dataclass(frozen=True, slots=True)
class _Context:
    setup: SetupDefinition
    run: RunIdentity
    as_of: datetime


# --- entry point -----------------------------------------------------------------------------


def evaluate_daily(
    inputs: DailyInputs, setup: SetupDefinition, *, as_of: datetime, run: RunIdentity
) -> CandidateSnapshot:
    cutoff = to_utc_instant(as_of)
    if cutoff < setup.valid_from or (setup.valid_to is not None and cutoff >= setup.valid_to):
        raise ContractError(
            f"as_of {canonical_instant_text(cutoff)} is outside the setup's valid range"
        )
    sessions = validate_sessions(inputs.sessions)
    index = cutoff_index(sessions, cutoff)
    if index is None:
        raise ContractError("no session has closed at as_of; nothing can be evaluated")
    closed_sessions = sessions[: index + 1]
    cutoff_session = sessions[index]
    next_session = sessions[index + 1] if index + 1 < len(sessions) else None
    context = _Context(setup=setup, run=run, as_of=cutoff)

    selected = select_daily_bars(inputs.bars, as_of=cutoff)

    def series(instrument_id: str, basis: PriceBasis) -> AlignedSeries:
        return align(selected.get((instrument_id, basis)), closed_sessions)

    stocks = tuple(
        _Stock(
            instrument_id=instrument.instrument_id,
            sector=_membership_at(inputs.sector_memberships, instrument.instrument_id, cutoff),
            levels=series(instrument.instrument_id, _LEVELS),
            returns=series(instrument.instrument_id, _RETURNS),
            dollar=series(instrument.instrument_id, _DOLLAR),
        )
        for instrument in sorted(inputs.instruments, key=lambda item: item.instrument_id)
        if instrument.instrument_type == COMMON_STOCK
    )

    evaluations: list[FunnelEvaluation] = []
    universe: list[tuple[_Stock, Decimal]] = []
    for stock in stocks:
        evaluation, liquidity = _evaluate_universe(stock, context)
        evaluations.append(evaluation)
        if evaluation.status is StageStatus.PASS and liquidity is not None:
            universe.append((stock, liquidity))
    members = [stock for stock, _ in universe]
    liquidity_of = {stock.instrument_id: value for stock, value in universe}

    benchmark_returns = series(inputs.benchmark_instrument_id, _RETURNS)
    sector_values = [
        _sector_values(
            sector,
            proxy,
            series(proxy, _RETURNS),
            benchmark_returns,
            [stock for stock in members if stock.sector == sector],
            context,
        )
        for sector, proxy in sorted(inputs.sector_proxies.items())
    ]
    sectors = evaluate_sectors(sector_values, setup)
    sector_by_name = {sector.sector: sector for sector in sectors}

    stage_one = {
        stock.instrument_id: _evaluate_membership(stock, sector_by_name, context)
        for stock in members
    }
    stage_two = _evaluate_leaders(
        members, {s: series(p, _RETURNS) for s, p in inputs.sector_proxies.items()}, context
    )
    stage_three = {
        stock.instrument_id: _evaluate_consolidation(stock, context) for stock in members
    }
    stage_four = {stock.instrument_id: _evaluate_accumulation(stock, context) for stock in members}
    stage_five: dict[str, tuple[FunnelEvaluation, _SetupValues | None]] = {}
    for stock in members:
        prior = (
            stage_one[stock.instrument_id],
            stage_two[stock.instrument_id][0],
            stage_three[stock.instrument_id][0],
            stage_four[stock.instrument_id],
        )
        stage_five[stock.instrument_id] = _evaluate_setup(
            stock, prior, inputs.corporate_actions, closed_sessions, index, next_session, context
        )
    for stock in members:
        evaluations.append(stage_one[stock.instrument_id])
        evaluations.append(stage_two[stock.instrument_id][0])
        evaluations.append(stage_three[stock.instrument_id][0])
        evaluations.append(stage_four[stock.instrument_id])
        evaluations.append(stage_five[stock.instrument_id][0])

    records = []
    setup_values: dict[str, _SetupValues] = {}
    for stock in members:
        evaluation, values = stage_five[stock.instrument_id]
        if evaluation.status is not StageStatus.PASS or values is None or stock.sector is None:
            continue
        sector = sector_by_name[stock.sector]
        relative = stage_two[stock.instrument_id][1]
        width = stage_three[stock.instrument_id][1]
        if sector.relative_strength is None or relative is None or width is None:
            continue
        setup_values[stock.instrument_id] = values
        records.append(
            RankingRecord(
                instrument_id=stock.instrument_id,
                sector=stock.sector,
                sector_relative_strength=quantize_contract_value(sector.relative_strength),
                relative_return=relative,
                base_width=width,
                median_dollar_volume=liquidity_of[stock.instrument_id],
            )
        )
    ranked, beyond = rank_candidates(records, max_rows=setup.ranking.max_rows)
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
    )


# --- initial universe --------------------------------------------------------------------------


def _evaluate_universe(stock: _Stock, context: _Context) -> tuple[FunnelEvaluation, Decimal | None]:
    rule = context.setup.universe
    values: list[ComputedNumericResult] = []
    missing: list[str] = []
    fail: ReasonCode | None = None

    close_bar = stock.dollar[-1] if stock.dollar else None
    raw_close = None if close_bar is None else quantize_contract_value(close_bar.close)
    if raw_close is None:
        missing.append("raw_close")
    else:
        values.append(_result("raw_close", raw_close, UNIT_PRICE, stock, context))
        if raw_close < rule.min_raw_close:
            fail = fail or ReasonCode.UNIVERSE_PRICE_BELOW_MIN

    name = f"median_dollar_volume_{rule.dollar_volume_window}"
    bars = window(stock.dollar, rule.dollar_volume_window)
    liquidity = None if bars is None else median([dollar_volume(bar) for bar in bars])
    if liquidity is None:
        missing.append(name)
    else:
        liquidity = quantize_contract_value(liquidity)
        values.append(_result(name, liquidity, UNIT_USD, stock, context))
        if liquidity < rule.min_median_dollar_volume:
            fail = fail or ReasonCode.UNIVERSE_DOLLAR_VOLUME_BELOW_MIN

    history = sum(
        1
        for slots in zip(stock.levels, stock.returns, stock.dollar, strict=True)
        if all(bar is not None for bar in slots)
    )
    history_value = quantize_contract_value(Decimal(history))
    values.append(_result("history_sessions", history_value, UNIT_SESSIONS, stock, context))
    if history < rule.min_history_sessions:
        fail = fail or ReasonCode.UNIVERSE_HISTORY_SHORT

    thresholds = (
        _threshold("min_raw_close", rule.min_raw_close, UNIT_PRICE),
        _threshold("min_median_dollar_volume", rule.min_median_dollar_volume, UNIT_USD),
        _threshold("min_history_sessions", Decimal(rule.min_history_sessions), UNIT_SESSIONS),
    )
    evaluation = _evaluation(
        Stage.UNIVERSE,
        stock,
        fail,
        ReasonCode.BARS_MISSING if missing else None,
        values,
        thresholds,
        missing,
    )
    return evaluation, liquidity


# --- stage 1: sector ---------------------------------------------------------------------------


def _sector_values(
    sector: str,
    proxy: str,
    proxy_returns: AlignedSeries,
    benchmark_returns: AlignedSeries,
    members: Sequence[_Stock],
    context: _Context,
) -> SectorValues:
    rule = context.setup.sector
    proxy_return = _window_return(proxy_returns, rule.return_window)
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
            close, average = _close_and_sma(stock.levels, rule.breadth_sma_window)
            if close is None or average is None:
                above = None
                break
            if close > average:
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
        benchmark_missing=benchmark_return is None,
    )


def evaluate_sectors(
    values: Iterable[SectorValues], setup: SetupDefinition
) -> tuple[SectorEvaluation, ...]:
    """Apply the stage-1 rule: positive RS20, breadth at least the share, at most `max_sectors`.

    Qualified sectors are ordered by relative strength descending, then sector id; those
    beyond the cap FAIL with `SECTOR_BEYOND_CAP`. An unknown component never qualifies and
    never consumes a slot.
    """
    rule = setup.sector
    thresholds = (
        _threshold("min_sector_relative_strength", _ZERO, UNIT_RATIO),
        _threshold("min_breadth_share", rule.min_breadth_share, UNIT_RATIO),
    )
    outcomes: dict[
        str, tuple[SectorValues, StageStatus, ReasonCode | None, Decimal | None, Decimal | None]
    ] = {}
    for item in sorted(values, key=lambda v: v.sector):
        strength = (
            None
            if item.relative_strength is None
            else quantize_contract_value(item.relative_strength)
        )
        breadth = None if item.breadth is None else quantize_contract_value(item.breadth)
        fail: ReasonCode | None = None
        if strength is not None and strength <= 0:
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
        outcomes[item.sector] = (item, status, reason, strength, breadth)
    qualified = sorted(
        (sector for sector, outcome in outcomes.items() if outcome[1] is StageStatus.PASS),
        key=lambda sector: (-_known(outcomes[sector][3]), sector),
    )
    selected = qualified[: rule.max_sectors]
    evaluations = []
    for sector, (item, status, reason, strength, breadth) in outcomes.items():
        if status is StageStatus.PASS and sector not in selected:
            status, reason = StageStatus.FAIL, ReasonCode.SECTOR_BEYOND_CAP
        evaluations.append(
            SectorEvaluation(
                sector=sector,
                proxy_instrument_id=item.proxy_instrument_id,
                status=status,
                reason_code=reason,
                selected=sector in selected,
                selection_rank=selected.index(sector) + 1 if sector in selected else None,
                relative_strength=strength,
                breadth=breadth,
                member_count=item.member_count,
                above_count=item.above_count,
                thresholds=thresholds,
            )
        )
    return tuple(evaluations)


def _evaluate_membership(
    stock: _Stock, sectors: Mapping[str, SectorEvaluation], context: _Context
) -> FunnelEvaluation:
    rule = context.setup.sector
    values: list[ComputedNumericResult] = []
    missing: list[str] = []
    strength_name = f"sector_relative_strength_{rule.return_window}"
    breadth_name = f"sector_breadth_{rule.breadth_sma_window}"
    sector = None if stock.sector is None else sectors.get(stock.sector)
    if sector is None:
        missing.extend((strength_name, breadth_name))
        return _evaluation(
            Stage.SECTOR, stock, None, ReasonCode.SECTOR_MEMBERSHIP_UNKNOWN, values, (), missing
        )
    if sector.relative_strength is None:
        missing.append(strength_name)
    else:
        values.append(_result(strength_name, sector.relative_strength, UNIT_RATIO, stock, context))
    if sector.breadth is None:
        missing.append(breadth_name)
    else:
        values.append(_result(breadth_name, sector.breadth, UNIT_RATIO, stock, context))
    fail: ReasonCode | None = None
    unknown: ReasonCode | None = None
    if sector.status is StageStatus.FAIL:
        fail = ReasonCode.SECTOR_NOT_SELECTED
    elif sector.status is StageStatus.UNKNOWN:
        unknown = sector.reason_code
    return _evaluation(Stage.SECTOR, stock, fail, unknown, values, sector.thresholds, missing)


# --- stage 2: leader ---------------------------------------------------------------------------


def _evaluate_leaders(
    members: Sequence[_Stock], proxy_returns: Mapping[str, AlignedSeries], context: _Context
) -> dict[str, tuple[FunnelEvaluation, Decimal | None]]:
    rule = context.setup.leader
    results: dict[str, tuple[FunnelEvaluation, Decimal | None]] = {}
    groups: dict[str, list[_Stock]] = {}
    for stock in members:
        if stock.sector is None:
            results[stock.instrument_id] = (
                _evaluation(
                    Stage.LEADER,
                    stock,
                    None,
                    ReasonCode.SECTOR_MEMBERSHIP_UNKNOWN,
                    [],
                    (),
                    [f"relative_return_{rule.return_window}"],
                ),
                None,
            )
        else:
            groups.setdefault(stock.sector, []).append(stock)
    thresholds = (_threshold("leader_share", rule.share, UNIT_RATIO),)
    for sector, group in groups.items():
        sector_return = _window_return(proxy_returns.get(sector, ()), rule.return_window)
        sector_return_q = None if sector_return is None else quantize_contract_value(sector_return)
        relatives: dict[str, Decimal | None] = {}
        returns: dict[str, Decimal | None] = {}
        for stock in group:
            own = _window_return(stock.returns, rule.return_window)
            returns[stock.instrument_id] = None if own is None else quantize_contract_value(own)
            if own is None or sector_return is None:
                relatives[stock.instrument_id] = None
            else:
                with numeric_localcontext():
                    relatives[stock.instrument_id] = quantize_contract_value(own - sector_return)
        known = sorted(
            (stock_id for stock_id, value in relatives.items() if value is not None),
            key=lambda stock_id: (-_known(relatives[stock_id]), stock_id),
        )
        unknown_count = len(group) - len(known)
        count = _leader_count(rule.share, len(group), rule.count_rounding)
        positions = {stock_id: position for position, stock_id in enumerate(known, start=1)}
        for stock in group:
            values: list[ComputedNumericResult] = []
            missing: list[str] = []
            fail: ReasonCode | None = None
            unknown: ReasonCode | None = None
            own_q = returns[stock.instrument_id]
            relative = relatives[stock.instrument_id]
            return_name = f"return_{rule.return_window}"
            if own_q is None:
                missing.append(return_name)
            else:
                values.append(_result(return_name, own_q, UNIT_RATIO, stock, context))
            if sector_return_q is None:
                missing.append(f"sector_{return_name}")
                unknown = ReasonCode.SECTOR_PROXY_MISSING
            else:
                values.append(
                    _result(f"sector_{return_name}", sector_return_q, UNIT_RATIO, stock, context)
                )
            if relative is None:
                missing.append(f"relative_{return_name}")
                unknown = unknown or ReasonCode.BARS_MISSING
            else:
                values.append(
                    _result(f"relative_{return_name}", relative, UNIT_RATIO, stock, context)
                )
                position = positions[stock.instrument_id]
                values.append(_result("leader_rank", Decimal(position), "rank", stock, context))
                if position > count:
                    fail = ReasonCode.LEADER_BELOW_CUT
                elif position > count - unknown_count:
                    unknown = unknown or ReasonCode.LEADER_CUT_UNKNOWN
            values.append(_result("leader_count", Decimal(count), UNIT_COUNT, stock, context))
            close, sma_fast = _close_and_sma(stock.levels, rule.sma_fast)
            _, sma_slow = _close_and_sma(stock.levels, rule.sma_slow)
            if close is None:
                missing.append("close")
            else:
                values.append(_result("close", close, UNIT_PRICE, stock, context))
            if sma_fast is None:
                missing.append(f"sma_{rule.sma_fast}")
            else:
                values.append(_result(f"sma_{rule.sma_fast}", sma_fast, UNIT_PRICE, stock, context))
            if sma_slow is None:
                missing.append(f"sma_{rule.sma_slow}")
            else:
                values.append(_result(f"sma_{rule.sma_slow}", sma_slow, UNIT_PRICE, stock, context))
            if close is not None and sma_fast is not None and close <= sma_fast:
                fail = fail or ReasonCode.TREND_CLOSE_NOT_ABOVE_SMA50
            if sma_fast is not None and sma_slow is not None and sma_fast <= sma_slow:
                fail = fail or ReasonCode.TREND_SMA50_NOT_ABOVE_SMA200
            if close is None or sma_fast is None or sma_slow is None:
                unknown = unknown or ReasonCode.BARS_MISSING
            results[stock.instrument_id] = (
                _evaluation(Stage.LEADER, stock, fail, unknown, values, thresholds, missing),
                relative,
            )
    return results


def _leader_count(share: Decimal, member_count: int, rounding: CountRounding) -> int:
    with numeric_localcontext():
        product = share * member_count
        mode = ROUND_CEILING if rounding is CountRounding.CEIL else ROUND_FLOOR
        return int(product.to_integral_value(rounding=mode))


# --- stage 3: consolidation ---------------------------------------------------------------------


def _evaluate_consolidation(
    stock: _Stock, context: _Context
) -> tuple[FunnelEvaluation, Decimal | None]:
    rule = context.setup.consolidation
    values: list[ComputedNumericResult] = []
    missing: list[str] = []
    fail: ReasonCode | None = None
    base = window(stock.levels, rule.window)
    close = None if not stock.levels or stock.levels[-1] is None else stock.levels[-1].close
    width_name = f"base_width_{rule.window}"
    width = None if base is None or close is None else base_width(base, close)
    width_q = None if width is None else quantize_contract_value(width)
    if width_q is None:
        missing.append(width_name)
    else:
        values.append(_result(width_name, width_q, UNIT_RATIO, stock, context))
        if width_q > rule.max_width:
            fail = fail or ReasonCode.BASE_TOO_WIDE
    atr_fast = _atr(stock.levels, rule.atr_fast)
    atr_slow = _atr(stock.levels, rule.atr_slow)
    _append(values, missing, f"atr_{rule.atr_fast}", atr_fast, UNIT_PRICE, stock, context)
    _append(values, missing, f"atr_{rule.atr_slow}", atr_slow, UNIT_PRICE, stock, context)
    atr_name = f"atr_ratio_{rule.atr_fast}_{rule.atr_slow}"
    atr_ratio = None if atr_fast is None or atr_slow is None else ratio(atr_fast, atr_slow)
    atr_ratio_q = _append(values, missing, atr_name, atr_ratio, UNIT_RATIO, stock, context)
    if atr_ratio_q is not None and atr_ratio_q > rule.max_atr_ratio:
        fail = fail or ReasonCode.ATR_RATIO_ABOVE_MAX
    fast_bars = window(stock.levels, rule.volume_fast)
    slow_bars = window(stock.levels, rule.volume_slow)
    volume_fast = (
        None if fast_bars is None else simple_moving_average([b.volume for b in fast_bars])
    )
    volume_slow = (
        None if slow_bars is None else simple_moving_average([b.volume for b in slow_bars])
    )
    volume_name = f"volume_ratio_{rule.volume_fast}_{rule.volume_slow}"
    volume_ratio = (
        None if volume_fast is None or volume_slow is None else ratio(volume_fast, volume_slow)
    )
    volume_ratio_q = _append(values, missing, volume_name, volume_ratio, UNIT_RATIO, stock, context)
    if volume_ratio_q is not None and volume_ratio_q > rule.max_volume_ratio:
        fail = fail or ReasonCode.VOLUME_RATIO_ABOVE_MAX
    thresholds = (
        _threshold("max_width", rule.max_width, UNIT_RATIO),
        _threshold("max_atr_ratio", rule.max_atr_ratio, UNIT_RATIO),
        _threshold("max_volume_ratio", rule.max_volume_ratio, UNIT_RATIO),
    )
    unknown = ReasonCode.BARS_MISSING if missing else None
    return (
        _evaluation(Stage.CONSOLIDATION, stock, fail, unknown, values, thresholds, missing),
        width_q,
    )


# --- stage 4: accumulation proxy ----------------------------------------------------------------


def _evaluate_accumulation(stock: _Stock, context: _Context) -> FunnelEvaluation:
    rule = context.setup.accumulation
    values: list[ComputedNumericResult] = []
    missing: list[str] = []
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
        outcome = accumulation_ratio(
            [b.close for b in direction], [dollar_volume(b) for b in dollar]
        )
        if outcome is None:
            missing.append(names[2])
            unknown = ReasonCode.ACCUMULATION_NO_DIRECTIONAL_VOLUME
        else:
            up, down, share = outcome
            values.append(_result(names[0], quantize_contract_value(up), UNIT_USD, stock, context))
            values.append(
                _result(names[1], quantize_contract_value(down), UNIT_USD, stock, context)
            )
            share_q = quantize_contract_value(share)
            values.append(_result(names[2], share_q, UNIT_RATIO, stock, context))
            if share_q < rule.min_ratio:
                fail = ReasonCode.ACCUMULATION_BELOW_MIN
    thresholds = (_threshold("min_accumulation_ratio", rule.min_ratio, UNIT_RATIO),)
    return _evaluation(Stage.ACCUMULATION, stock, fail, unknown, values, thresholds, missing)


# --- stage 5: setup qualification and the frozen instance ---------------------------------------


@dataclass(frozen=True, slots=True)
class _SetupValues:
    pivot: Decimal
    boundary: Decimal
    epsilon: Decimal
    expires_at: datetime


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
) -> tuple[StageStatus, ReasonCode | None]:
    """Whether every split known at `as_of` is reflected in the split-adjusted series.

    A split effective on or before the cutoff session is resolved when, at the session before
    it, `raw close × old shares == adjusted close × new shares` and, at the effective session,
    the raw and adjusted closes agree; otherwise it is `SPLIT_UNRESOLVED`. A split effective
    after the cutoff but on or before the next session would move the frozen pivot's share
    unit and is `SPLIT_PENDING`. Without any corporate-action source the status is UNKNOWN.
    """
    if actions is None:
        return StageStatus.UNKNOWN, ReasonCode.CORPORATE_ACTIONS_UNKNOWN
    cutoff = to_utc_instant(as_of)
    cutoff_date = sessions[cutoff_index].session_date
    fail: ReasonCode | None = None
    unknown: ReasonCode | None = None
    splits = sorted(
        (
            action
            for action in actions
            if action.instrument_id == instrument_id
            and action.action_type is CorporateActionType.SPLIT
            and action.known_at <= cutoff
        ),
        key=lambda action: (action.effective_date, action.known_at),
    )
    for split in splits:
        if split.effective_date > cutoff_date:
            if next_session_date is not None and split.effective_date <= next_session_date:
                fail = fail or ReasonCode.SPLIT_PENDING
            continue
        effective = next(
            (
                position
                for position, session in enumerate(sessions[: cutoff_index + 1])
                if session.session_date >= split.effective_date
            ),
            None,
        )
        if effective is None or effective == 0:
            unknown = unknown or ReasonCode.BARS_MISSING
            continue
        before_raw, before_adjusted = raw[effective - 1], adjusted[effective - 1]
        at_raw, at_adjusted = raw[effective], adjusted[effective]
        if None in (before_raw, before_adjusted, at_raw, at_adjusted):
            unknown = unknown or ReasonCode.BARS_MISSING
            continue
        assert before_raw is not None and before_adjusted is not None
        assert at_raw is not None and at_adjusted is not None
        assert split.ratio_numerator is not None and split.ratio_denominator is not None
        with numeric_localcontext():
            before_ok = (
                before_raw.close * split.ratio_denominator
                == before_adjusted.close * split.ratio_numerator
            )
            at_ok = at_raw.close == at_adjusted.close
        if not (before_ok and at_ok):
            fail = fail or ReasonCode.SPLIT_UNRESOLVED
    return _status(fail, unknown)


def _evaluate_setup(
    stock: _Stock,
    prior: Sequence[FunnelEvaluation],
    actions: Sequence[CorporateActionRevision] | None,
    sessions: Sequence[SessionWindow],
    index: int,
    next_session: SessionWindow | None,
    context: _Context,
) -> tuple[FunnelEvaluation, _SetupValues | None]:
    rule = context.setup.setup
    values: list[ComputedNumericResult] = []
    missing: list[str] = []
    fail: ReasonCode | None = None
    unknown: ReasonCode | None = None
    if any(e.status is StageStatus.FAIL for e in prior):
        fail = ReasonCode.PRIOR_STAGE_FAILED
    elif any(e.status is StageStatus.UNKNOWN for e in prior):
        unknown = ReasonCode.PRIOR_STAGE_UNKNOWN

    base = window(stock.levels, rule.base_window)
    close = None if not stock.levels or stock.levels[-1] is None else stock.levels[-1].close
    pivot = None if base is None else quantize_contract_value(max(b.high for b in base))
    boundary = None if base is None else quantize_contract_value(min(b.low for b in base))
    _append(values, missing, "pivot", pivot, UNIT_PRICE, stock, context)
    _append(values, missing, "invalidation_boundary", boundary, UNIT_PRICE, stock, context)
    atr = _atr(stock.levels, rule.atr_window)
    _append(values, missing, f"atr_{rule.atr_window}", atr, UNIT_PRICE, stock, context)
    epsilon = None
    if atr is not None:
        with numeric_localcontext():
            epsilon = quantize_contract_value(rule.epsilon_atr_multiple * atr)
    _append(values, missing, "epsilon", epsilon, UNIT_PRICE, stock, context)
    close_q = _append(values, missing, "close", close, UNIT_PRICE, stock, context)
    distance = None
    if pivot is not None and close_q is not None and pivot != 0:
        with numeric_localcontext():
            distance = (pivot - close_q) / pivot
    distance_q = _append(values, missing, "pivot_distance", distance, UNIT_RATIO, stock, context)
    if distance_q is not None and distance_q > rule.max_pivot_distance:
        fail = fail or ReasonCode.CLOSE_TOO_FAR_BELOW_PIVOT

    split_status, split_reason = corporate_action_status(
        actions,
        instrument_id=stock.instrument_id,
        as_of=context.as_of,
        sessions=sessions,
        cutoff_index=index,
        next_session_date=None if next_session is None else next_session.session_date,
        raw=stock.dollar,
        adjusted=stock.levels,
    )
    if split_status is StageStatus.UNKNOWN:
        missing.append("split_resolved")
        unknown = unknown or split_reason
    else:
        resolved = Decimal(1 if split_status is StageStatus.PASS else 0)
        values.append(_result("split_resolved", resolved, UNIT_FLAG, stock, context))
        if split_status is StageStatus.FAIL:
            fail = fail or split_reason
    if next_session is None:
        missing.append("expires_at")
        unknown = unknown or ReasonCode.NEXT_SESSION_UNKNOWN
    if missing and unknown is None:
        unknown = ReasonCode.BARS_MISSING
    thresholds = (
        _threshold("max_pivot_distance", rule.max_pivot_distance, UNIT_RATIO),
        _threshold("epsilon_atr_multiple", rule.epsilon_atr_multiple, UNIT_RATIO),
    )
    evaluation = _evaluation(Stage.SETUP, stock, fail, unknown, values, thresholds, missing)
    frozen = None
    if (
        evaluation.status is StageStatus.PASS
        and pivot is not None
        and boundary is not None
        and epsilon is not None
        and next_session is not None
    ):
        frozen = _SetupValues(
            pivot=pivot, boundary=boundary, epsilon=epsilon, expires_at=next_session.close_at
        )
    return evaluation, frozen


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
    )


# --- ranking -----------------------------------------------------------------------------------


def rank_candidates(
    records: Iterable[RankingRecord], *, max_rows: int
) -> tuple[tuple[RankingRecord, ...], tuple[RankingRecord, ...]]:
    """Sector strength, relative return and liquidity descending, base width ascending, id.

    Returns the displayed rows (at most `max_rows`) and the survivors beyond the limit.
    """
    if max_rows < 0:
        raise ContractError("max_rows must not be negative")
    ordered = sorted(
        records,
        key=lambda r: (
            -r.sector_relative_strength,
            -r.relative_return,
            r.base_width,
            -r.median_dollar_volume,
            r.instrument_id,
        ),
    )
    return tuple(ordered[:max_rows]), tuple(ordered[max_rows:])


# --- canonical document ------------------------------------------------------------------------


def candidate_snapshot_document(snapshot: CandidateSnapshot) -> dict[str, CanonicalValue]:
    """The semantic content of a snapshot: no run id, instance id or execution clock time."""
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
            "values": {
                v.feature_name: {"value": contract_value_text(v.value), "unit": v.unit}
                for v in sorted(e.values, key=lambda v: v.feature_name)
            },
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
            "sector_relative_strength": contract_value_text(row.sector_relative_strength),
            "relative_return": contract_value_text(row.relative_return),
            "base_width": contract_value_text(row.base_width),
            "median_dollar_volume": contract_value_text(row.median_dollar_volume),
            "setup": {
                "setup_id": row.setup_instance.setup_id,
                "setup_version": row.setup_instance.setup_version,
                "pivot": contract_value_text(row.setup_instance.pivot),
                "invalidation_boundary": contract_value_text(
                    row.setup_instance.invalidation_boundary
                ),
                "epsilon": contract_value_text(row.setup_instance.epsilon),
                "as_of": canonical_instant_text(row.setup_instance.as_of),
                "expires_at": canonical_instant_text(row.setup_instance.expires_at),
            },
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


def _membership_at(
    memberships: Iterable[SectorMembership], instrument_id: str, as_of: datetime
) -> str | None:
    """The single sector binding valid and known at `as_of`; none or several is unknown."""
    sectors = {
        m.sector
        for m in memberships
        if m.instrument_id == instrument_id
        and m.known_at <= as_of
        and m.valid_from <= as_of
        and (m.valid_to is None or as_of < m.valid_to)
    }
    return next(iter(sectors)) if len(sectors) == 1 else None


def _window_return(series: AlignedSeries, length: int) -> Decimal | None:
    bars = window(series, length + 1)
    if bars is None:
        return None
    return n_session_return(bars[0].close, bars[-1].close)


def _close_and_sma(series: AlignedSeries, length: int) -> tuple[Decimal | None, Decimal | None]:
    close = None if not series or series[-1] is None else quantize_contract_value(series[-1].close)
    bars = window(series, length)
    average = None if bars is None else simple_moving_average([b.close for b in bars])
    return close, None if average is None else quantize_contract_value(average)


def _atr(series: AlignedSeries, length: int) -> Decimal | None:
    bars = window(series, length + 1)
    if bars is None:
        return None
    value = average_true_range(bars)
    return None if value is None else quantize_contract_value(value)


def _status(
    fail: ReasonCode | None, unknown: ReasonCode | None
) -> tuple[StageStatus, ReasonCode | None]:
    if fail is not None:
        return StageStatus.FAIL, fail
    if unknown is not None:
        return StageStatus.UNKNOWN, unknown
    return StageStatus.PASS, None


def _evaluation(
    stage: Stage,
    stock: _Stock,
    fail: ReasonCode | None,
    unknown: ReasonCode | None,
    values: Sequence[ComputedNumericResult],
    thresholds: Sequence[ThresholdValue],
    missing: Sequence[str],
) -> FunnelEvaluation:
    status, reason = _status(fail, unknown)
    if status is StageStatus.UNKNOWN and not missing:
        raise ContractError(
            f"{stage.value} of {stock.instrument_id} is UNKNOWN without a missing feature"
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


def _result(
    name: str, value: Decimal, unit: str, stock: _Stock, context: _Context
) -> ComputedNumericResult:
    return ComputedNumericResult(
        feature_name=name,
        value=quantize_contract_value(value),
        unit=unit,
        instrument_id=stock.instrument_id,
        calculation_run_id=context.run.calculation_run_id,
        dataset_manifest_id=context.run.dataset_manifest_hash,
        setup_version=context.setup.setup_version,
        as_of=context.as_of,
    )


def _append(
    values: list[ComputedNumericResult],
    missing: list[str],
    name: str,
    value: Decimal | None,
    unit: str,
    stock: _Stock,
    context: _Context,
) -> Decimal | None:
    if value is None:
        missing.append(name)
        return None
    result = _result(name, value, unit, stock, context)
    values.append(result)
    return result.value


def _threshold(name: str, value: Decimal, unit: str) -> ThresholdValue:
    return ThresholdValue(name=name, value=quantize_contract_value(value), unit=unit)


def _thresholds_document(thresholds: Sequence[ThresholdValue]) -> dict[str, CanonicalValue]:
    return {
        t.name: {"value": contract_value_text(t.value), "unit": t.unit}
        for t in sorted(thresholds, key=lambda t: t.name)
    }


def _text_list(values: Iterable[str]) -> list[CanonicalValue]:
    return [value for value in sorted(values)]


def _optional_text(value: Decimal | None) -> str | None:
    return None if value is None else contract_value_text(value)


def _known(value: Decimal | None) -> Decimal:
    if value is None:
        raise ContractError("a ranked value cannot be unknown")
    return value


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
