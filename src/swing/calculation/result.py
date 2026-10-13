"""The canonical result of one run: the daily snapshot plus stage 6.

`canonical_result_document` is the single semantic document #5's `swing verify` and #6
compare, and `canonical_result_hash` its sha256. Execution identity (run id, setup-instance
ids, clock times) never enters it; the two evaluation cutoffs, the data, setup and bar lineage
do. The daily part is `candidate_snapshot_document` of #3, unchanged. The contract name is the
one the snapshot carries: `canonical-output-v2` under the `gates` `leader_and_market` (#36), whose
additions `contracts.CANONICAL_OUTPUT_V2_CONTRACT_VERSION` lists, else `canonical-output-v1`.
"""

from swing.calculation.contracts import (
    CanonicalValue,
    ContractError,
    bar_logical_key_text,
    canonical_json_bytes,
    sha256_hex,
)
from swing.calculation.funnel import candidate_snapshot_document
from swing.calculation.numeric import canonical_numeric_text
from swing.calculation.reclaim import signal_event_key
from swing.calculation.timebase import canonical_instant_text
from swing.calculation.types import (
    EvaluationResult,
    ReclaimEvaluation,
    ReclaimSnapshot,
    ReferenceLevels,
    SignalEvent,
)

__all__ = [
    "EvaluationResult",
    "canonical_result_document",
    "canonical_result_hash",
    "reclaim_evaluation_document",
    "reclaim_snapshot_document",
    "signal_event_document",
]


def signal_event_document(event: SignalEvent) -> dict[str, CanonicalValue]:
    """The semantic event: identity, observation and lineage; no run or instance id. A v2 event
    also carries its `reference_levels` (#38)."""
    expected = signal_event_key(event)
    if event.idempotency_key != expected:
        raise ContractError(
            f"the event's idempotency_key {event.idempotency_key} is not the key its identity "
            f"fields produce ({expected})"
        )
    levels = event.reference_levels
    return {
        "event_kind": event.event_kind.value,
        "instrument_id": event.instrument_id,
        "setup_id": event.setup_id,
        "setup_version": event.setup_version,
        "setup_definition_hash": event.setup_definition_hash,
        "setup_as_of": canonical_instant_text(event.setup_as_of),
        "expires_at": canonical_instant_text(event.expires_at),
        "pivot": canonical_numeric_text(event.pivot),
        "epsilon": canonical_numeric_text(event.epsilon),
        "session_date": event.session_date.isoformat(),
        "interval_start": canonical_instant_text(event.interval_start),
        "interval_end": canonical_instant_text(event.interval_end),
        "event_time": canonical_instant_text(event.event_time),
        "ready_at": canonical_instant_text(event.ready_at),
        "close": canonical_numeric_text(event.close),
        "feed": event.feed,
        "price_basis": event.price_basis.value,
        "timeframe": event.timeframe.value,
        "bar_source_hash": event.bar_source_hash,
        "closing_revision": {
            "key": bar_logical_key_text(event.closing_revision_key),
            "content_hash": event.closing_revision_hash,
        },
        "idempotency_key": event.idempotency_key,
        # only a v2 event writes the key, so v1 events keep their bytes
        **({} if levels is None else {"reference_levels": _reference_levels_document(levels)}),
    }


def _reference_levels_document(levels: ReferenceLevels) -> dict[str, CanonicalValue]:
    """The values beside a v2 event (#38): eight-decimal text, a null VWAP named in `missing`,
    never 0."""
    vwap = levels.session_vwap_to_signal
    return {
        "session_low_to_signal": canonical_numeric_text(levels.session_low_to_signal),
        "previous_session_low": canonical_numeric_text(levels.previous_session_low),
        "session_vwap_to_signal": None if vwap is None else canonical_numeric_text(vwap),
        "missing": [] if vwap is not None else ["session_vwap_to_signal"],
    }


def reclaim_evaluation_document(evaluation: ReclaimEvaluation) -> dict[str, CanonicalValue]:
    bars: list[CanonicalValue] = [
        {
            "interval_start": canonical_instant_text(bar.interval_start),
            "interval_end": canonical_instant_text(bar.interval_end),
            "close": canonical_numeric_text(bar.close),
            "state": bar.state.value,
        }
        for bar in evaluation.bars
    ]
    events: list[CanonicalValue] = [signal_event_document(event) for event in evaluation.events]
    return {
        "instrument_id": evaluation.instrument_id,
        "rank": evaluation.rank,
        "state": evaluation.state.value,
        "status": evaluation.status.value,
        "reason_code": None if evaluation.reason_code is None else evaluation.reason_code.value,
        "missing": list(evaluation.missing),
        "intervals": {
            "expected": evaluation.intervals_expected,
            "available": evaluation.intervals_available,
        },
        "bars": bars,
        "events": events,
    }


def reclaim_snapshot_document(reclaim: ReclaimSnapshot) -> dict[str, CanonicalValue]:
    """The stage-6 part: cutoff, session, feed and basis, one evaluation per row in rank order."""
    evaluations: list[CanonicalValue] = [
        reclaim_evaluation_document(evaluation)
        for evaluation in sorted(reclaim.evaluations, key=lambda e: (e.rank, e.instrument_id))
    ]
    return {
        "as_of": canonical_instant_text(reclaim.as_of),
        "session_date": None if reclaim.session_date is None else reclaim.session_date.isoformat(),
        "feed": reclaim.feed,
        "price_basis": reclaim.price_basis.value,
        "timeframe": reclaim.timeframe.value,
        "evaluations": evaluations,
    }


def canonical_result_document(result: EvaluationResult) -> dict[str, CanonicalValue]:
    """The whole semantic result under its contract name; `reclaim` is null for a daily-only run."""
    return {
        "canonical_output_contract_version": result.snapshot.canonical_output_contract_version,
        "snapshot": candidate_snapshot_document(result.snapshot),
        "reclaim": None if result.reclaim is None else reclaim_snapshot_document(result.reclaim),
    }


def canonical_result_hash(result: EvaluationResult) -> str:
    return sha256_hex(canonical_json_bytes(canonical_result_document(result)))
