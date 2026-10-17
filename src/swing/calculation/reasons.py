"""Stage, status, reason-code and reclaim-state vocabulary of the funnel (issues #3 and #4).

Stages 1-5 come from #3; #4 adds the stage-6 states and the invalidation, gap, pending and
expiry codes; #5 renders the codes through templates. A reason code is machine data: it never
says "money flow" or "institutional buying" (design 01).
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
    """A step of the gate funnel (#54): a gating stage, or the market gate a run decides once
    between the leader stage and stage 5. The market is a step here, never a `Stage` member, which
    `_counts` would walk (design 07 "Market gate")."""

    UNIVERSE = "universe"
    LEADER = "leader"
    MARKET = "market"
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
    # instrument type (#40, design 07 "Universe"): no binding to a named index valid and known at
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
    # The count form's one trend leg, `C > EMA_n` (#34, design 07 "Leaders and trend").
    TREND_CLOSE_NOT_ABOVE_EMA = "trend_close_not_above_ema"
    # Stage 3, consolidation.
    BASE_TOO_WIDE = "base_too_wide"
    ATR_RATIO_ABOVE_MAX = "atr_ratio_above_max"
    VOLUME_RATIO_ABOVE_MAX = "volume_ratio_above_max"
    # Stage 4, price/volume accumulation proxy.
    ACCUMULATION_BELOW_MIN = "accumulation_below_min"
    ACCUMULATION_NO_DIRECTIONAL_VOLUME = "accumulation_no_directional_volume"
    # Stage 5, setup qualification and the frozen instance.
    PRIOR_STAGE_FAILED = "prior_stage_failed"
    PRIOR_STAGE_UNKNOWN = "prior_stage_unknown"
    # The market gate, checked right after the prior stages (#35, design 07 "Market gate"): the
    # index does not close above its EMA, the volatility index does not close below the maximum.
    MARKET_INDEX_NOT_ABOVE_EMA = "market_index_not_above_ema"
    MARKET_VOLATILITY_NOT_BELOW_MAX = "market_volatility_not_below_max"
    CLOSE_TOO_FAR_BELOW_PIVOT = "close_too_far_below_pivot"
    SPLIT_UNRESOLVED = "split_unresolved"
    SPLIT_PENDING = "split_pending"
    CORPORATE_ACTIONS_UNKNOWN = "corporate_actions_unknown"
    NEXT_SESSION_UNKNOWN = "next_session_unknown"
    # Ranking.
    RANK_BEYOND_LIMIT = "rank_beyond_limit"
    # Stage 6, the 30-minute reclaim (#4): invalidation, a data gap, data not yet available,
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
    """The signal event kinds stage 6 emits (issue #12: a vocabulary, not a bare text)."""

    RECLAIM_OBSERVED = "reclaim_observed"
