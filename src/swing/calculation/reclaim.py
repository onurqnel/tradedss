"""Stage 6: the 30-minute pivot reclaim state machine on the frozen setups (issue #4).

`evaluate_reclaim` is pure. It takes the daily `CandidateSnapshot`, the ordered session list,
the minute bar revisions, the corporate actions known so far and an explicit stage-6 cutoff,
and evaluates every watchlist row against the closed 30-minute bars of the session that ends
at the frozen setup's expiry. Rules (design 03 and the owner decisions of 2026-09-11 in the
ADR): only bars derived from complete, ready minute data count; WAIT_ABOVE -> ABOVE on a close
above P + epsilon, ABOVE -> LOST on a close below P - epsilon, LOST -> RECLAIMED on a close
above P + epsilon with exactly one event; a close inside [P - epsilon, P + epsilon] changes
nothing; a close below the invalidation boundary, a data gap or a split that moves the frozen
share unit make the setup INVALID; every interval consumed without an event is EXPIRED; data
that is not yet available leaves the outcome UNKNOWN and names the pending intervals. A
session's data is complete at its completeness instant, its close plus
`RECLAIM_COMPLETION_WAIT` (design 03's completion wait; issue #13). Before it an unavailable
interval reached before a terminal state is pending, because it may still be delayed data; from
it on that interval is a gap, INVALID `interval_missing`, whether or not the session's last
interval ever arrives. At a cutoff at or after the instant a row reads every input as of the
instant, so data learned later (a late minute, a correction, a split, a print outside the
session) never changes its outcome and every later cutoff agrees. A minute that starts between
the session and its listed neighbours means the listed bounds and the bars disagree (a shifted
row, a wrong zone), so the row stays UNKNOWN `session_unknown` rather than walk another stretch
of the day (issue #6). Nothing is fabricated for a missing input. Beside the event of an instance
that froze `d`'s low (the `gates` key, #38) the walk records the reference levels from the minutes
its bars were built from: the lowest raw minute low and the session VWAP from the open through the
triggering interval, each quantized once, outside the event's key; nothing reads them back.
"""

from collections.abc import Callable, Mapping, Sequence
from dataclasses import replace
from datetime import date, datetime, timedelta
from decimal import Decimal
from functools import cache
from typing import Final

from swing.calculation.aggregation import MINUTE, interval_bars_from_minutes
from swing.calculation.contracts import (
    CanonicalValue,
    ContractError,
    canonical_json_bytes,
    sha256_hex,
)
from swing.calculation.features import ratio
from swing.calculation.funnel import RunIdentity
from swing.calculation.numeric import (
    canonical_numeric_text,
    numeric_localcontext,
    quantize_contract_value,
)
from swing.calculation.reasons import EventKind, ReasonCode, ReclaimState, StageStatus
from swing.calculation.series import SelectedBars, select_bars, validate_sessions
from swing.calculation.sessions import (
    Interval,
    closed_intervals,
    session_closing_at,
    starts_between_sessions,
)
from swing.calculation.timebase import canonical_instant_text, to_utc_instant
from swing.calculation.types import (
    BarObservation,
    BarRevision,
    CorporateActionRevision,
    CorporateActionType,
    DerivedBar,
    PriceBasis,
    ReclaimEvaluation,
    ReclaimInputs,
    ReclaimSnapshot,
    ReferenceLevels,
    SessionWindow,
    SetupInstance,
    SignalEvent,
    Timeframe,
    WatchlistRow,
)

MISSING_SESSION: Final = "session"
MISSING_CORPORATE_ACTIONS: Final = "corporate_actions"
RECLAIM_TIMEFRAME: Final = Timeframe.THIRTY_MINUTE
"""The only stage-6 bar timeframe this engine implements (design 03); a run record pins it."""
RECLAIM_PRICE_BASIS: Final = PriceBasis.RAW
"""The minute price basis stage 6 reads (ADR, issue #4); a run record pins it."""
RECLAIM_COMPLETION_WAIT: Final = timedelta(seconds=60)
"""Design 03's completion wait, an unmeasured starting value: a session's data is complete at
its close plus this (issue #13); a run record pins it."""
STAGE6_TRIPLES: Final[frozenset[tuple[ReclaimState, StageStatus, ReasonCode | None]]] = frozenset(
    {
        (ReclaimState.RECLAIMED, StageStatus.PASS, None),
        (ReclaimState.INVALID, StageStatus.FAIL, ReasonCode.BASE_BROKEN),
        (ReclaimState.INVALID, StageStatus.FAIL, ReasonCode.SPLIT_PENDING),
        (ReclaimState.INVALID, StageStatus.FAIL, ReasonCode.SPLIT_UNRESOLVED),
        (ReclaimState.EXPIRED, StageStatus.FAIL, ReasonCode.SESSION_ENDED),
        (ReclaimState.INVALID, StageStatus.FAIL, ReasonCode.INTERVAL_MISSING),
        (ReclaimState.WAIT_ABOVE, StageStatus.UNKNOWN, ReasonCode.INTERVAL_PENDING),
        (ReclaimState.ABOVE, StageStatus.UNKNOWN, ReasonCode.INTERVAL_PENDING),
        (ReclaimState.LOST, StageStatus.UNKNOWN, ReasonCode.INTERVAL_PENDING),
        (ReclaimState.WAIT_ABOVE, StageStatus.UNKNOWN, ReasonCode.SESSION_UNKNOWN),
        (ReclaimState.WAIT_ABOVE, StageStatus.UNKNOWN, ReasonCode.CORPORATE_ACTIONS_UNKNOWN),
    }
)
"""Every (state, status, reason) outcome stage 6 produces, as enum members; `_outcome` refuses
any other (issue #27). Which of them are final is `swing.infrastructure.finality`'s decision."""
_TERMINAL: Final = frozenset({ReclaimState.RECLAIMED, ReclaimState.INVALID})


def evaluate_reclaim(
    inputs: ReclaimInputs, *, as_of: datetime, run: RunIdentity
) -> ReclaimSnapshot:
    cutoff = to_utc_instant(as_of)
    snapshot = inputs.snapshot
    if cutoff < snapshot.as_of:
        raise ContractError(
            f"the stage-6 cutoff {canonical_instant_text(cutoff)} precedes the snapshot's as_of "
            f"{canonical_instant_text(snapshot.as_of)}"
        )
    for row in snapshot.watchlist:
        # a row reads its data as of its session's completeness instant, which must not precede
        # the daily cutoff its setup was frozen at; the funnel never freezes such a row (#13)
        if row.setup_instance.expires_at <= snapshot.as_of:
            raise ContractError(
                f"the setup of {row.instrument_id} expires at "
                f"{canonical_instant_text(row.setup_instance.expires_at)}, not after the "
                f"snapshot's as_of {canonical_instant_text(snapshot.as_of)}"
            )
    if inputs.price_basis is not RECLAIM_PRICE_BASIS:
        raise ContractError(
            f"stage 6 reads minute bars on the {RECLAIM_PRICE_BASIS.value!r} price_basis, not "
            f"{inputs.price_basis.value!r}"
        )
    sessions = validate_sessions(inputs.sessions)

    # one point-in-time selection per information cutoff, each row reading its own instrument;
    # every row of a snapshot expires with the same session, so a run selects once
    @cache
    def minutes_at(known_at: datetime) -> SelectedBars:
        return select_bars(
            inputs.bars, as_of=known_at, feed=inputs.feed, timeframe=Timeframe.MINUTE
        )

    rows = sorted(snapshot.watchlist, key=lambda row: row.rank)
    evaluations = tuple(
        _evaluate_row(row, inputs, sessions, minutes_at, cutoff, run) for row in rows
    )
    return ReclaimSnapshot(
        as_of=cutoff,
        session_date=snapshot.next_session_date,
        calculation_run_id=run.calculation_run_id,
        created_at=to_utc_instant(run.created_at),
        feed=inputs.feed,
        price_basis=inputs.price_basis,
        timeframe=RECLAIM_TIMEFRAME,
        evaluations=evaluations,
        events=tuple(event for evaluation in evaluations for event in evaluation.events),
    )


def idempotency_key(
    *,
    event_kind: EventKind,
    instrument_id: str,
    setup_id: str,
    setup_version: str,
    setup_definition_hash: str,
    setup_as_of: datetime,
    expires_at: datetime,
    pivot: Decimal,
    epsilon: Decimal,
) -> str:
    """The stable identity of a setup instance's event: no run id, dataset, feed or revision.

    Reprocessing the same frozen setup, even after a corrected revision moved the triggering
    interval, yields the same key, so an event is never duplicated (design 02, 03).
    """
    document: dict[str, CanonicalValue] = {
        "event_kind": event_kind.value,
        "instrument_id": instrument_id,
        "setup_id": setup_id,
        "setup_version": setup_version,
        "setup_definition_hash": setup_definition_hash,
        "setup_as_of": canonical_instant_text(setup_as_of),
        "expires_at": canonical_instant_text(expires_at),
        "pivot": canonical_numeric_text(pivot),
        "epsilon": canonical_numeric_text(epsilon),
    }
    return sha256_hex(canonical_json_bytes(document))


def signal_event_key(event: SignalEvent) -> str:
    """The key an event's own identity fields produce; a stored key must equal it (#12)."""
    return idempotency_key(
        event_kind=event.event_kind,
        instrument_id=event.instrument_id,
        setup_id=event.setup_id,
        setup_version=event.setup_version,
        setup_definition_hash=event.setup_definition_hash,
        setup_as_of=event.setup_as_of,
        expires_at=event.expires_at,
        pivot=event.pivot,
        epsilon=event.epsilon,
    )


def _evaluate_row(
    row: WatchlistRow,
    inputs: ReclaimInputs,
    sessions: Sequence[SessionWindow],
    minutes_at: Callable[[datetime], SelectedBars],
    cutoff: datetime,
    run: RunIdentity,
) -> ReclaimEvaluation:
    instance = row.setup_instance
    session = session_closing_at(sessions, instance.expires_at)
    if session is None:
        return _outcome(
            row,
            ReclaimState.WAIT_ABOVE,
            StageStatus.UNKNOWN,
            ReasonCode.SESSION_UNKNOWN,
            missing=(MISSING_SESSION,),
            expected=0,
            available=0,
        )
    intervals = closed_intervals(session)
    # from the session's completeness instant on, the row reads what was known at it, so no
    # later cutoff can change the outcome (issue #13)
    complete_at = session.close_at + RECLAIM_COMPLETION_WAIT
    known_at = min(cutoff, complete_at)
    # availability is a fact about the data at that cutoff, reported whatever stops the row
    own: Mapping[datetime, BarRevision] = minutes_at(known_at).get(
        (row.instrument_id, inputs.price_basis), {}
    )
    bars = interval_bars_from_minutes(own, intervals, as_of=known_at)
    available = sum(1 for bar in bars if bar is not None)
    # bars beside the listed bounds mean a shifted row or a wrong zone: the walk would read
    # another stretch of the day and could skip a bar that breaks the base (issue #6)
    if starts_between_sessions(sessions, session, tuple(own)):
        return _outcome(
            row,
            ReclaimState.WAIT_ABOVE,
            StageStatus.UNKNOWN,
            ReasonCode.SESSION_UNKNOWN,
            missing=(MISSING_SESSION,),
            expected=len(intervals),
            available=available,
        )
    if inputs.corporate_actions is None:
        return _outcome(
            row,
            ReclaimState.WAIT_ABOVE,
            StageStatus.UNKNOWN,
            ReasonCode.CORPORATE_ACTIONS_UNKNOWN,
            missing=(MISSING_CORPORATE_ACTIONS,),
            expected=len(intervals),
            available=available,
        )
    split = _split_reason(
        inputs.corporate_actions,
        instrument_id=row.instrument_id,
        snapshot_as_of=inputs.snapshot.as_of,
        setup_session_date=inputs.snapshot.session_date,
        reclaim_session_date=session.session_date,
        cutoff=known_at,
    )
    if split is not None:
        return _outcome(
            row,
            ReclaimState.INVALID,
            StageStatus.FAIL,
            split,
            missing=(),
            expected=len(intervals),
            available=available,
        )
    return _walk(
        row,
        inputs,
        session.session_date,
        intervals,
        bars,
        own,
        available,
        run,
        complete=cutoff >= complete_at,
    )


def _walk(
    row: WatchlistRow,
    inputs: ReclaimInputs,
    session_date: date,
    intervals: tuple[Interval, ...],
    bars: tuple[DerivedBar | None, ...],
    minutes: Mapping[datetime, BarRevision],
    available: int,
    run: RunIdentity,
    *,
    complete: bool,
) -> ReclaimEvaluation:
    instance = row.setup_instance
    expected = len(intervals)
    with numeric_localcontext():
        upper = instance.pivot + instance.epsilon
        lower = instance.pivot - instance.epsilon
    state = ReclaimState.WAIT_ABOVE
    observations: list[BarObservation] = []
    events: list[SignalEvent] = []
    for position, bar in enumerate(bars):
        if bar is None:
            # every bar before this one is present, so the unavailable set is the whole tail
            unavailable = tuple(
                canonical_instant_text(interval.start)
                for interval, candidate in zip(intervals, bars, strict=True)
                if candidate is None
            )
            # from the session's completeness instant on an unavailable interval is a gap;
            # before it, it is data that may still arrive (issue #13)
            if complete:
                return _outcome(
                    row,
                    ReclaimState.INVALID,
                    StageStatus.FAIL,
                    ReasonCode.INTERVAL_MISSING,
                    missing=unavailable,
                    expected=expected,
                    available=available,
                    bars=observations,
                )
            return _outcome(
                row,
                state,
                StageStatus.UNKNOWN,
                ReasonCode.INTERVAL_PENDING,
                missing=unavailable,
                expected=expected,
                available=available,
                bars=observations,
            )
        state = _transition(
            state, bar.close, upper=upper, lower=lower, boundary=instance.invalidation_boundary
        )
        observations.append(
            BarObservation(
                interval_start=bar.interval_start,
                interval_end=bar.interval_end,
                close=bar.close,
                state=state,
            )
        )
        if state is ReclaimState.RECLAIMED:
            levels = _reference_levels(instance, minutes, intervals[: position + 1])
            events.append(_event(row, inputs, bar, session_date, run, levels))
        if state in _TERMINAL:
            break
    if state is ReclaimState.INVALID:
        return _outcome(
            row,
            state,
            StageStatus.FAIL,
            ReasonCode.BASE_BROKEN,
            missing=(),
            expected=expected,
            available=available,
            bars=observations,
        )
    if state is ReclaimState.RECLAIMED:
        return _outcome(
            row,
            state,
            StageStatus.PASS,
            None,
            missing=(),
            expected=expected,
            available=available,
            bars=observations,
            events=events,
        )
    return _outcome(
        row,
        ReclaimState.EXPIRED,
        StageStatus.FAIL,
        ReasonCode.SESSION_ENDED,
        missing=(),
        expected=expected,
        available=available,
        bars=observations,
    )


def _transition(
    state: ReclaimState, close: Decimal, *, upper: Decimal, lower: Decimal, boundary: Decimal
) -> ReclaimState:
    """Strict inequalities only: the band edges and the boundary itself change nothing."""
    if close < boundary:
        return ReclaimState.INVALID
    if state is ReclaimState.WAIT_ABOVE and close > upper:
        return ReclaimState.ABOVE
    if state is ReclaimState.ABOVE and close < lower:
        return ReclaimState.LOST
    if state is ReclaimState.LOST and close > upper:
        return ReclaimState.RECLAIMED
    return state


def _split_reason(
    actions: Sequence[CorporateActionRevision],
    *,
    instrument_id: str,
    snapshot_as_of: datetime,
    setup_session_date: date,
    reclaim_session_date: date,
    cutoff: datetime,
) -> ReasonCode | None:
    """A split known at the cutoff that moves the frozen levels' share unit.

    Effective after the setup's session and on or before the reclaim session it is pending;
    effective on or before the setup's session but learned only after the daily cutoff, the
    frozen levels were computed without it and are unresolved. Splits stage 5 already saw are
    its responsibility; dividends never gate.
    """
    pending = False
    unresolved = False
    for action in actions:
        if action.instrument_id != instrument_id:
            continue
        if action.action_type is not CorporateActionType.SPLIT or action.known_at > cutoff:
            continue
        if setup_session_date < action.effective_date <= reclaim_session_date:
            pending = True
        elif action.effective_date <= setup_session_date and action.known_at > snapshot_as_of:
            unresolved = True
    if unresolved:
        return ReasonCode.SPLIT_UNRESOLVED
    if pending:
        return ReasonCode.SPLIT_PENDING
    return None


def _reference_levels(
    instance: SetupInstance, minutes: Mapping[datetime, BarRevision], walked: Sequence[Interval]
) -> ReferenceLevels | None:
    """The values beside a v2 event (#38, design 07 "Stop reference levels" and "Notation"): the
    lowest raw minute low and the session VWAP `sum((H + L + C) / 3 * V) / sum(V)` over the minutes
    from the open through the triggering interval, each quantized once, beside the low of `d` that
    stage 5 froze. They are the minutes the walk's bars were built from, all present because those
    bars are; a VWAP without a traded share is None. An instance without a frozen low gets none."""
    if instance.previous_session_low is None:
        return None
    to_signal = [
        minutes[interval.start + step * MINUTE]
        for interval in walked
        for step in range((interval.end - interval.start) // MINUTE)
    ]
    with numeric_localcontext():
        low = min(minute.low for minute in to_signal)
        volume = sum((minute.volume for minute in to_signal), Decimal(0))
        price_volume = sum(
            ((minute.high + minute.low + minute.close) / 3 * minute.volume for minute in to_signal),
            Decimal(0),
        )
    vwap = ratio(price_volume, volume)
    return ReferenceLevels(
        session_low_to_signal=quantize_contract_value(low),
        previous_session_low=instance.previous_session_low,
        session_vwap_to_signal=None if vwap is None else quantize_contract_value(vwap),
    )


def _event(
    row: WatchlistRow,
    inputs: ReclaimInputs,
    bar: DerivedBar,
    session_date: date,
    run: RunIdentity,
    levels: ReferenceLevels | None,
) -> SignalEvent:
    instance = row.setup_instance
    definition_hash = inputs.snapshot.setup_definition_hash
    # the key is computed from the event's own identity fields, the one way it is ever computed
    draft = SignalEvent(
        event_kind=EventKind.RECLAIM_OBSERVED,
        instrument_id=row.instrument_id,
        setup_id=instance.setup_id,
        setup_version=instance.setup_version,
        setup_definition_hash=definition_hash,
        setup_as_of=instance.as_of,
        expires_at=instance.expires_at,
        pivot=instance.pivot,
        epsilon=instance.epsilon,
        session_date=session_date,
        interval_start=bar.interval_start,
        interval_end=bar.interval_end,
        event_time=bar.interval_end,
        ready_at=bar.ready_at,
        close=bar.close,
        feed=bar.feed,
        price_basis=bar.price_basis,
        timeframe=bar.timeframe,
        bar_source_hash=bar.source_hash,
        closing_revision_key=bar.closing_revision_key,
        closing_revision_hash=bar.closing_revision_hash,
        idempotency_key="",
        calculation_run_id=run.calculation_run_id,
        setup_instance_id=instance.setup_instance_id,
        reference_levels=levels,
    )
    return replace(draft, idempotency_key=signal_event_key(draft))


def _outcome(
    row: WatchlistRow,
    state: ReclaimState,
    status: StageStatus,
    reason: ReasonCode | None,
    *,
    missing: Sequence[str],
    expected: int,
    available: int,
    bars: Sequence[BarObservation] = (),
    events: Sequence[SignalEvent] = (),
) -> ReclaimEvaluation:
    if (state, status, reason) not in STAGE6_TRIPLES:
        reason_text = None if reason is None else reason.value
        raise ContractError(
            f"stage 6 of {row.instrument_id} produced the undeclared outcome "
            f"({state.value}, {status.value}, {reason_text})"
        )
    if status is StageStatus.UNKNOWN and not missing:
        raise ContractError(f"stage 6 of {row.instrument_id} is UNKNOWN without a missing input")
    return ReclaimEvaluation(
        instrument_id=row.instrument_id,
        rank=row.rank,
        state=state,
        status=status,
        reason_code=reason,
        missing=tuple(missing),
        intervals_expected=expected,
        intervals_available=available,
        bars=tuple(bars),
        events=tuple(events),
    )
