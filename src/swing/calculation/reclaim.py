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
that is not yet available leaves the outcome UNKNOWN and names the pending intervals. Nothing
is fabricated for a missing input.
"""

from collections.abc import Sequence
from datetime import date, datetime
from decimal import Decimal
from typing import Final

from swing.calculation.aggregation import derive_interval_bars
from swing.calculation.contracts import (
    CanonicalValue,
    ContractError,
    canonical_json_bytes,
    sha256_hex,
)
from swing.calculation.funnel import RunIdentity
from swing.calculation.numeric import canonical_numeric_text, numeric_localcontext
from swing.calculation.reasons import ReasonCode, ReclaimState, StageStatus
from swing.calculation.sessions import Interval, closed_intervals, session_closing_at
from swing.calculation.timebase import canonical_instant_text, to_utc_instant
from swing.calculation.types import (
    BarObservation,
    CorporateActionRevision,
    CorporateActionType,
    DerivedBar,
    ReclaimEvaluation,
    ReclaimInputs,
    ReclaimSnapshot,
    SignalEvent,
    Timeframe,
    WatchlistRow,
)

EVENT_KIND_RECLAIM: Final = "reclaim_observed"
"""The one event kind of stage 6: the reclaim condition was observed on a closed bar."""
MISSING_SESSION: Final = "session"
MISSING_CORPORATE_ACTIONS: Final = "corporate_actions"
TIMEFRAME: Final = Timeframe.THIRTY_MINUTE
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
    rows = sorted(snapshot.watchlist, key=lambda row: row.rank)
    evaluations = tuple(_evaluate_row(row, inputs, cutoff, run) for row in rows)
    return ReclaimSnapshot(
        as_of=cutoff,
        session_date=snapshot.next_session_date,
        calculation_run_id=run.calculation_run_id,
        created_at=to_utc_instant(run.created_at),
        feed=inputs.feed,
        price_basis=inputs.price_basis,
        timeframe=TIMEFRAME,
        evaluations=evaluations,
        events=tuple(event for evaluation in evaluations for event in evaluation.events),
    )


def idempotency_key(
    *,
    event_kind: str,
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
        "event_kind": event_kind,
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


def _evaluate_row(
    row: WatchlistRow, inputs: ReclaimInputs, cutoff: datetime, run: RunIdentity
) -> ReclaimEvaluation:
    instance = row.setup_instance
    session = session_closing_at(inputs.sessions, instance.expires_at)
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
    if inputs.corporate_actions is None:
        return _outcome(
            row,
            ReclaimState.WAIT_ABOVE,
            StageStatus.UNKNOWN,
            ReasonCode.CORPORATE_ACTIONS_UNKNOWN,
            missing=(MISSING_CORPORATE_ACTIONS,),
            expected=len(intervals),
            available=0,
        )
    split = _split_reason(
        inputs.corporate_actions,
        instrument_id=row.instrument_id,
        snapshot_as_of=inputs.snapshot.as_of,
        setup_session_date=inputs.snapshot.session_date,
        reclaim_session_date=session.session_date,
        cutoff=cutoff,
    )
    if split is not None:
        return _outcome(
            row,
            ReclaimState.INVALID,
            StageStatus.FAIL,
            split,
            missing=(),
            expected=len(intervals),
            available=0,
        )
    bars = derive_interval_bars(
        inputs.bars,
        session,
        instrument_id=row.instrument_id,
        feed=inputs.feed,
        price_basis=inputs.price_basis,
        as_of=cutoff,
    )
    return _walk(row, inputs, session.session_date, intervals, bars, run)


def _walk(
    row: WatchlistRow,
    inputs: ReclaimInputs,
    session_date: date,
    intervals: tuple[Interval, ...],
    bars: tuple[DerivedBar | None, ...],
    run: RunIdentity,
) -> ReclaimEvaluation:
    instance = row.setup_instance
    expected = len(intervals)
    available = sum(1 for bar in bars if bar is not None)
    with numeric_localcontext():
        upper = instance.pivot + instance.epsilon
        lower = instance.pivot - instance.epsilon
    state = ReclaimState.WAIT_ABOVE
    observations: list[BarObservation] = []
    events: list[SignalEvent] = []
    for position, (interval, bar) in enumerate(zip(intervals, bars, strict=True)):
        if bar is None:
            if any(later is not None for later in bars[position + 1 :]):
                return _outcome(
                    row,
                    ReclaimState.INVALID,
                    StageStatus.FAIL,
                    ReasonCode.INTERVAL_MISSING,
                    missing=(canonical_instant_text(interval.start),),
                    expected=expected,
                    available=available,
                    bars=observations,
                )
            return _outcome(
                row,
                state,
                StageStatus.UNKNOWN,
                ReasonCode.INTERVAL_PENDING,
                missing=tuple(canonical_instant_text(i.start) for i in intervals[position:]),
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
            events.append(_event(row, inputs, bar, session_date, run))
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


def _event(
    row: WatchlistRow,
    inputs: ReclaimInputs,
    bar: DerivedBar,
    session_date: date,
    run: RunIdentity,
) -> SignalEvent:
    instance = row.setup_instance
    definition_hash = inputs.snapshot.setup_definition_hash
    return SignalEvent(
        event_kind=EVENT_KIND_RECLAIM,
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
        idempotency_key=idempotency_key(
            event_kind=EVENT_KIND_RECLAIM,
            instrument_id=row.instrument_id,
            setup_id=instance.setup_id,
            setup_version=instance.setup_version,
            setup_definition_hash=definition_hash,
            setup_as_of=instance.as_of,
            expires_at=instance.expires_at,
            pivot=instance.pivot,
            epsilon=instance.epsilon,
        ),
        calculation_run_id=run.calculation_run_id,
        setup_instance_id=instance.setup_instance_id,
    )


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
