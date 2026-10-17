"""Independent references for the gate funnel of issue #54.

Six instruments under the shipped `setups/leader_reclaim_v1.json`, their evaluations written by
hand, never by the engine: A fails the universe and B is unknown there, so neither has a later
evaluation (stages 1-5 run for universe members only); C fails the leader stage, D is unknown
there, and E and F pass it. Every member's zero-weight context stages (1, 3 and 4) carry statuses
that would stop it if they gated. Each expected count is the issue's, counted by hand from these
statuses: an instrument reaches a step only when it passed every earlier one, the market step's
`reached` is the leader stage's `passed`, and the run's verdict decides all of them.
"""

from pathlib import Path

from swing.calculation.funnel import gate_funnel
from swing.calculation.reasons import ReasonCode, Stage, StageStatus
from swing.calculation.setup import Gates
from swing.calculation.types import FunnelEvaluation, GateFunnel
from swing.infrastructure.setups import load_setup_file

ROOT = Path(__file__).resolve().parents[2]
PASS, FAIL, UNKNOWN = StageStatus.PASS, StageStatus.FAIL, StageStatus.UNKNOWN
type Outcome = tuple[StageStatus, ReasonCode | None]
# the issue's counts down to the market step, the same under both verdicts: (step, reached,
# passed, failed, unknown)
UNIVERSE_STEP = ("universe", 6, 4, 1, 1)
LEADER_STEP = ("leader", 4, 2, 1, 1)
CONTEXT = ["sector", "consolidation", "accumulation"]


def _evaluation(stage: Stage, instrument_id: str, outcome: Outcome) -> FunnelEvaluation:
    """A hand evaluation; an UNKNOWN one names a missing value, as the engine's always do."""
    status, reason = outcome
    return FunnelEvaluation(
        stage=stage,
        instrument_id=instrument_id,
        status=status,
        reason_code=reason,
        values=(),
        thresholds=(),
        missing=("close",) if status is UNKNOWN else (),
    )


def _member(instrument_id: str, leader: Outcome, setup: Outcome) -> list[FunnelEvaluation]:
    """A universe member's six evaluations, listed instrument by instrument rather than in the
    engine's stage order; stages 1 and 4 FAIL and stage 3 UNKNOWN, as context."""
    return [
        _evaluation(Stage.UNIVERSE, instrument_id, (PASS, None)),
        _evaluation(Stage.SECTOR, instrument_id, (FAIL, ReasonCode.SECTOR_NOT_SELECTED)),
        _evaluation(Stage.LEADER, instrument_id, leader),
        _evaluation(Stage.CONSOLIDATION, instrument_id, (UNKNOWN, ReasonCode.BARS_MISSING)),
        _evaluation(Stage.ACCUMULATION, instrument_id, (FAIL, ReasonCode.ACCUMULATION_BELOW_MIN)),
        _evaluation(Stage.SETUP, instrument_id, setup),
    ]


def _evaluations(d: Outcome, e: Outcome, f: Outcome) -> list[FunnelEvaluation]:
    """A to F with D's, E's and F's stage 5 given; C's is FAIL `prior_stage_failed` under either
    verdict, as the engine's is."""
    return [
        _evaluation(Stage.UNIVERSE, "A", (FAIL, ReasonCode.UNIVERSE_PRICE_BELOW_MIN)),
        _evaluation(Stage.UNIVERSE, "B", (UNKNOWN, ReasonCode.BARS_MISSING)),
        *_member("C", (FAIL, ReasonCode.LEADER_BELOW_CUT), (FAIL, ReasonCode.PRIOR_STAGE_FAILED)),
        *_member("D", (UNKNOWN, ReasonCode.LEADER_CUT_UNKNOWN), d),
        *_member("E", (PASS, None), e),
        *_member("F", (PASS, None), f),
    ]


def _gates() -> Gates:
    setup = load_setup_file(ROOT / "setups" / "leader_reclaim_v1.json", schema_dir=ROOT / "schemas")
    assert setup.gates is not None
    return setup.gates


def _read(funnel: GateFunnel) -> tuple[list[tuple[str, int, int, int, int]], list[str]]:
    return (
        [(s.step.value, s.reached, s.passed, s.failed, s.unknown) for s in funnel.steps],
        [stage.value for stage in funnel.context],
    )


def test_a_closed_market_fails_both_leaders_and_no_instrument_reaches_the_setup() -> None:
    """Issue #54, the market at FAIL: D, E and F carry the market's reason in stage 5 (a known
    failure wins over D's prior unknown), but only E and F reach the market step, which fails
    both, so nothing reaches the setup step."""
    market = (FAIL, ReasonCode.MARKET_INDEX_NOT_ABOVE_EMA)
    funnel = gate_funnel(_evaluations(market, market, market), FAIL, gates=_gates())
    assert _read(funnel) == (
        [UNIVERSE_STEP, LEADER_STEP, ("market", 2, 0, 2, 0), ("setup", 0, 0, 0, 0)],
        CONTEXT,
    )


def test_an_open_market_passes_both_leaders_and_stage_5_decides_the_setup_step() -> None:
    """Issue #54, the market at PASS: E passes stage 5 and F is unknown there (`bars_missing`),
    so the market step passes both and the setup step counts F's unknown apart from a fail."""
    funnel = gate_funnel(
        _evaluations(
            (UNKNOWN, ReasonCode.PRIOR_STAGE_UNKNOWN),
            (PASS, None),
            (UNKNOWN, ReasonCode.BARS_MISSING),
        ),
        PASS,
        gates=_gates(),
    )
    assert _read(funnel) == (
        [UNIVERSE_STEP, LEADER_STEP, ("market", 2, 2, 0, 0), ("setup", 2, 1, 0, 1)],
        CONTEXT,
    )
