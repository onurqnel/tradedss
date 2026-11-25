"""Stage, status, reason-code and reclaim-state vocabulary of the funnel.

A reason code is machine data: it never says "money flow" or "institutional buying".
"""

from enum import StrEnum


class Stage(StrEnum):
    """The initial universe and the five daily stages, in evaluation order."""

    UNIVERSE = "universe"
    SECTOR = "sector"
    LEADER = "leader"
    CONSOLIDATION = "consolidation"
    ACCUMULATION = "accumulation"
    SETUP = "setup"


class FunnelStep(StrEnum):
    """A step of the gate funnel: a gating stage, or the market gate a run decides once
    between the leader stage and stage 5. The market is a step here, never a `Stage` member, which
    `_counts` would walk (design 07 "Market gate"). The move and the base are the leader stage and
    stage 3 under the `gates` `move_and_base` (design 08), named for what they gate there."""

    UNIVERSE = "universe"
    LEADER = "leader"
    MARKET = "market"
    MOVE = "move"
    BASE = "base"
    SETUP = "setup"


class StageStatus(StrEnum):
    PASS = "pass"
    FAIL = "fail"
    UNKNOWN = "unknown"


class ReasonCode(StrEnum):
    """Why a stage failed or is unknown; a passing stage carries no code."""

    # Data shortage: a required closed, ready bar or a window member is absent at the cutoff.
    BARS_MISSING = "bars_missing"
    # Initial universe.
    UNIVERSE_INSTRUMENT_TYPE_EXCLUDED = "universe_instrument_type_excluded"
    # The dated index membership under the setup's `universe.index_ids`, checked right after the
    # instrument type (design 07 "Universe"): no binding to a named index valid and known at
    # the cutoff, or no membership source at all.
    UNIVERSE_NOT_INDEX_MEMBER = "universe_not_index_member"
    INDEX_MEMBERSHIP_UNKNOWN = "index_membership_unknown"
    UNIVERSE_PRICE_BELOW_MIN = "universe_price_below_min"
    UNIVERSE_DOLLAR_VOLUME_BELOW_MIN = "universe_dollar_volume_below_min"
    UNIVERSE_HISTORY_SHORT = "universe_history_short"
    # Stage 1, sector relative strength and breadth.
    SECTOR_RS_NOT_POSITIVE = "sector_rs_not_positive"
    SECTOR_BREADTH_BELOW_MIN = "sector_breadth_below_min"
    SECTOR_BREADTH_UNKNOWN = "sector_breadth_unknown"
    SECTOR_BEYOND_CAP = "sector_beyond_cap"
    SECTOR_CUT_UNKNOWN = "sector_cut_unknown"
    SECTOR_NOT_SELECTED = "sector_not_selected"
    SECTOR_MEMBERSHIP_UNKNOWN = "sector_membership_unknown"
    SECTOR_PROXY_MISSING = "sector_proxy_missing"
    BENCHMARK_MISSING = "benchmark_missing"
    # Stage 2, leader strength and trend.
    LEADER_BELOW_CUT = "leader_below_cut"
    LEADER_CUT_UNKNOWN = "leader_cut_unknown"
    TREND_CLOSE_NOT_ABOVE_SMA50 = "trend_close_not_above_sma50"
    TREND_SMA50_NOT_ABOVE_SMA200 = "trend_sma50_not_above_sma200"
    # The count form's one trend leg, `C > EMA_n` (design 07 "Leaders and trend").
    TREND_CLOSE_NOT_ABOVE_EMA = "trend_close_not_above_ema"
    # The move form (design 08 R2): the largest rise in the window is below the setup's minimum.
    MOVE_BELOW_MIN = "move_below_min"
    # Stage 3, consolidation.
    BASE_TOO_WIDE = "base_too_wide"
    ATR_RATIO_ABOVE_MAX = "atr_ratio_above_max"
    VOLUME_RATIO_ABOVE_MAX = "volume_ratio_above_max"
    # Stage 3 under `move_and_base` (design 08 R11, R13): a part's lowest low not above the part's
    # before it, `d`'s close not above a simple average, an average not above its value `k`
    # sessions earlier.
    LOWS_NOT_HIGHER = "lows_not_higher"
    CLOSE_NOT_ABOVE_AVERAGE = "close_not_above_average"
    AVERAGE_NOT_RISING = "average_not_rising"
    # Stage 4, price/volume accumulation proxy.
    ACCUMULATION_BELOW_MIN = "accumulation_below_min"
    ACCUMULATION_NO_DIRECTIONAL_VOLUME = "accumulation_no_directional_volume"
    # Stage 5, setup qualification and the frozen instance.
    PRIOR_STAGE_FAILED = "prior_stage_failed"
    PRIOR_STAGE_UNKNOWN = "prior_stage_unknown"
    # The market gate, checked right after the prior stages (design 07 "Market gate"): the
    # index does not close above its EMA, the volatility index does not close below the maximum.
    MARKET_INDEX_NOT_ABOVE_EMA = "market_index_not_above_ema"
    MARKET_VOLATILITY_NOT_BELOW_MAX = "market_volatility_not_below_max"
    CLOSE_TOO_FAR_BELOW_PIVOT = "close_too_far_below_pivot"
    # Stage 5 under `move_and_base` (design 08 R24, R25): `d`'s low at the trigger, an entry with
    # no risk, or a stop width above the ADR.
    STOP_WIDTH_NOT_POSITIVE = "stop_width_not_positive"
    STOP_WIDER_THAN_ADR = "stop_wider_than_adr"
    SPLIT_UNRESOLVED = "split_unresolved"
    SPLIT_PENDING = "split_pending"
    CORPORATE_ACTIONS_UNKNOWN = "corporate_actions_unknown"
    NEXT_SESSION_UNKNOWN = "next_session_unknown"
    # Ranking.
    RANK_BEYOND_LIMIT = "rank_beyond_limit"
    # Stage 6, the 30-minute reclaim: invalidation, a data gap, data not yet available,
    # the session ending without an event, no session closing at the setup's expiry.
    BASE_BROKEN = "base_broken"
    INTERVAL_MISSING = "interval_missing"
    INTERVAL_PENDING = "interval_pending"
    SESSION_ENDED = "session_ended"
    SESSION_UNKNOWN = "session_unknown"


class ReclaimState(StrEnum):
    """The stage-6 state machine of design 03: three transitions and three terminal outcomes."""

    WAIT_ABOVE = "wait_above"
    ABOVE = "above"
    LOST = "lost"
    RECLAIMED = "reclaimed"
    INVALID = "invalid"
    EXPIRED = "expired"


class EventKind(StrEnum):
    """The signal event kinds stage 6 emits."""

    RECLAIM_OBSERVED = "reclaim_observed"
