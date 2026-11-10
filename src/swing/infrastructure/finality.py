"""Stage-6 finality, derived in the persistence layer and never in the canonical document.

A stored reclaim evaluation is final when no later cutoff can change it. The table holds the
eleven (state, status, reason) triples `swing.calculation.reclaim` produces, the same as its
`STAGE6_TRIPLES` (a test pins both): RECLAIMED, INVALID `base_broken` / `split_pending` /
`split_unresolved` / `interval_missing` and EXPIRED `session_ended` are final; every UNKNOWN
state stays open. `interval_missing` exists only from the session's completeness instant on,
where stage 6 reads the data as of that instant. Any other triple is a `ContractError`, so a
new engine outcome is classified by a decision, never by a default. The module imports no
database driver: the replay's finality is derived from it too, and migration 0006 mirrors the
rule as a CHECK.
"""

from collections.abc import Mapping
from typing import Final

from swing.calculation.contracts import ContractError
from swing.calculation.reasons import ReasonCode, ReclaimState, StageStatus
from swing.calculation.types import ReclaimSnapshot

_FINALITY: Final[Mapping[tuple[ReclaimState, StageStatus, ReasonCode | None], bool]] = {
    (ReclaimState.RECLAIMED, StageStatus.PASS, None): True,
    (ReclaimState.INVALID, StageStatus.FAIL, ReasonCode.BASE_BROKEN): True,
    (ReclaimState.INVALID, StageStatus.FAIL, ReasonCode.SPLIT_PENDING): True,
    (ReclaimState.INVALID, StageStatus.FAIL, ReasonCode.SPLIT_UNRESOLVED): True,
    (ReclaimState.EXPIRED, StageStatus.FAIL, ReasonCode.SESSION_ENDED): True,
    (ReclaimState.INVALID, StageStatus.FAIL, ReasonCode.INTERVAL_MISSING): True,
    (ReclaimState.WAIT_ABOVE, StageStatus.UNKNOWN, ReasonCode.INTERVAL_PENDING): False,
    (ReclaimState.ABOVE, StageStatus.UNKNOWN, ReasonCode.INTERVAL_PENDING): False,
    (ReclaimState.LOST, StageStatus.UNKNOWN, ReasonCode.INTERVAL_PENDING): False,
    (ReclaimState.WAIT_ABOVE, StageStatus.UNKNOWN, ReasonCode.SESSION_UNKNOWN): False,
    (ReclaimState.WAIT_ABOVE, StageStatus.UNKNOWN, ReasonCode.CORPORATE_ACTIONS_UNKNOWN): False,
}


def stage6_finality(state: ReclaimState, status: StageStatus, reason: ReasonCode | None) -> bool:
    """Whether a reclaim evaluation with this outcome is final; unknown triples are refused."""
    finality = _FINALITY.get((state, status, reason))
    if finality is None:
        reason_text = None if reason is None else reason.value
        raise ContractError(
            f"stage 6 never produces ({state.value}, {status.value}, {reason_text}); its "
            "finality is an owner decision, not a default"
        )
    return finality


def derived_finality(reclaim: ReclaimSnapshot | None) -> Mapping[str, bool]:
    """Each evaluated instrument's stage-6 finality, keyed by instrument id; empty without a
    reclaim snapshot. An instrument the snapshot names twice is refused, never keyed by one row."""
    if reclaim is None:
        return {}
    finality: dict[str, bool] = {}
    for evaluation in reclaim.evaluations:
        if evaluation.instrument_id in finality:
            raise ContractError(
                f"the reclaim snapshot names {evaluation.instrument_id} more than once"
            )
        finality[evaluation.instrument_id] = stage6_finality(
            evaluation.state, evaluation.status, evaluation.reason_code
        )
    return finality
