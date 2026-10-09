"""Stage-6 finality, derived in the persistence layer and never in the canonical document (#5).

A stored reclaim evaluation is final when no later cutoff can change it. The table holds the
eleven (state, status, reason) triples `swing.calculation.reclaim` produces, as the owner fixed
them for issue #5 on the #12 follow-up and for issue #13: RECLAIMED, INVALID `base_broken` /
`split_pending` / `split_unresolved` / `interval_missing` and EXPIRED `session_ended` are final;
every UNKNOWN state stays open. `interval_missing` exists only from the session's completeness
instant on, where stage 6 reads the data as of that instant (issue #13). Any other triple is a
`ContractError`, so a new
engine outcome is classified by a decision, never by a default. The module imports no database
driver: the orchestration derives the replay's finality from it too, and migration 0006 mirrors
the rule as a CHECK (it replaced the one 0005 created).

The engine declares the same eleven triples as `swing.calculation.reclaim.STAGE6_TRIPLES`; the
database-free tests of `test_results_persistence.py` pin both equal to the owner's hand triples
(issue #27).
"""

from collections.abc import Mapping
from typing import Final

from swing.calculation.contracts import ContractError
from swing.calculation.reasons import ReasonCode, ReclaimState, StageStatus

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
