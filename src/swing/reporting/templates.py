"""Fixed English sentences for the reason codes, and the fixed labels of `report-v3`.

Each code maps to one sentence without a number; the report shows the computed values and the
applied thresholds beside it, so a sentence never restates or recomputes a value. No sentence
says "money flow" or names institutions: stage 1 measures relative strength and breadth, stage 4
is a price/volume accumulation proxy.
"""

from collections.abc import Mapping
from typing import Final

from swing.calculation.reasons import ReasonCode

REASON_TEXT: Final[Mapping[ReasonCode, str]] = {
    ReasonCode.BARS_MISSING: "A closed, ready bar this stage needs is missing at the cutoff.",
    ReasonCode.UNIVERSE_INSTRUMENT_TYPE_EXCLUDED: (
        "The instrument type is outside the universe the setup file admits."
    ),
    ReasonCode.UNIVERSE_NOT_INDEX_MEMBER: (
        "The stock holds no membership of the setup's index that is valid and known at the cutoff."
    ),
    ReasonCode.INDEX_MEMBERSHIP_UNKNOWN: (
        "The run has no index-membership source, so the universe cannot be decided."
    ),
    ReasonCode.UNIVERSE_PRICE_BELOW_MIN: "The raw close is below the universe's minimum price.",
    ReasonCode.UNIVERSE_DOLLAR_VOLUME_BELOW_MIN: (
        "The median raw dollar volume is below the universe's minimum."
    ),
    ReasonCode.UNIVERSE_HISTORY_SHORT: "The history is shorter than the universe requires.",
    ReasonCode.SECTOR_RS_NOT_POSITIVE: (
        "The sector's return relative to the benchmark is not positive."
    ),
    ReasonCode.SECTOR_BREADTH_BELOW_MIN: (
        "Too few sector members close above their moving average for the breadth rule."
    ),
    ReasonCode.SECTOR_BREADTH_UNKNOWN: (
        "The sector's breadth cannot be determined from the data at the cutoff."
    ),
    ReasonCode.SECTOR_BEYOND_CAP: (
        "The sector qualifies but ranks beyond the number of sectors the setup selects."
    ),
    ReasonCode.SECTOR_CUT_UNKNOWN: (
        "The sector qualifies, but a sector with unknown data could rank ahead of it, so the "
        "sector cut is undecided."
    ),
    ReasonCode.SECTOR_NOT_SELECTED: "The stock's sector is not among the selected sectors.",
    ReasonCode.SECTOR_MEMBERSHIP_UNKNOWN: (
        "No single valid sector membership is known at the cutoff."
    ),
    ReasonCode.SECTOR_PROXY_MISSING: "The sector has no proxy instrument to measure it against.",
    ReasonCode.BENCHMARK_MISSING: "The benchmark's return is missing at the cutoff.",
    ReasonCode.LEADER_BELOW_CUT: (
        "The stock's return relative to its sector ranks below the leader cut."
    ),
    ReasonCode.LEADER_CUT_UNKNOWN: (
        "Unknown relative returns in the sector leave the leader cut undecided at this position."
    ),
    ReasonCode.TREND_CLOSE_NOT_ABOVE_SMA50: "The close is not above its 50-session average.",
    ReasonCode.TREND_SMA50_NOT_ABOVE_SMA200: (
        "The 50-session average is not above the 200-session average."
    ),
    ReasonCode.TREND_CLOSE_NOT_ABOVE_EMA: "The close is not above its exponential moving average.",
    ReasonCode.MOVE_BELOW_MIN: "The largest rise in the move window is below the setup's minimum.",
    ReasonCode.BASE_TOO_WIDE: "The base is wider than the setup allows.",
    ReasonCode.ATR_RATIO_ABOVE_MAX: (
        "Short-term true range is too large relative to the longer window."
    ),
    ReasonCode.VOLUME_RATIO_ABOVE_MAX: (
        "Recent volume is too large relative to the longer window for a quiet base."
    ),
    ReasonCode.LOWS_NOT_HIGHER: (
        "A part of the base has its lowest low not above the lowest low of the part before it."
    ),
    ReasonCode.CLOSE_NOT_ABOVE_AVERAGE: (
        "The close is not above one of the setup's simple moving averages."
    ),
    ReasonCode.AVERAGE_NOT_RISING: (
        "A simple moving average is not above its value the setup's lag earlier."
    ),
    ReasonCode.ACCUMULATION_BELOW_MIN: (
        "Up-day dollar volume is below the setup's share of all directional dollar volume "
        "(a price/volume proxy)."
    ),
    ReasonCode.ACCUMULATION_NO_DIRECTIONAL_VOLUME: (
        "The window has no up-day or down-day dollar volume, so the proxy is undefined."
    ),
    ReasonCode.PRIOR_STAGE_FAILED: "An earlier stage failed, so no setup is frozen.",
    ReasonCode.PRIOR_STAGE_UNKNOWN: "An earlier stage is unknown, so no setup is frozen.",
    ReasonCode.MARKET_INDEX_NOT_ABOVE_EMA: (
        "The market index does not close above its exponential moving average."
    ),
    ReasonCode.MARKET_VOLATILITY_NOT_BELOW_MAX: (
        "The volatility index does not close below the setup's maximum."
    ),
    ReasonCode.CLOSE_TOO_FAR_BELOW_PIVOT: (
        "The close is further below the pivot than the setup allows."
    ),
    ReasonCode.STOP_WIDTH_NOT_POSITIVE: (
        "The cutoff session's low is at the trigger, so the entry would carry no risk."
    ),
    ReasonCode.STOP_WIDER_THAN_ADR: (
        "The stop lies further below the trigger than the average daily range."
    ),
    ReasonCode.SPLIT_UNRESOLVED: (
        "A split affects the frozen levels and the adjusted series does not reconcile with it."
    ),
    ReasonCode.SPLIT_PENDING: (
        "A split takes effect before the setup expires, so the frozen share unit would move."
    ),
    ReasonCode.CORPORATE_ACTIONS_UNKNOWN: (
        "No corporate-action source was supplied, so a split cannot be ruled out."
    ),
    ReasonCode.NEXT_SESSION_UNKNOWN: (
        "The session after the cutoff is not in the session list, so no expiry can be set."
    ),
    ReasonCode.RANK_BEYOND_LIMIT: (
        "The stock cleared every stage but ranks beyond the displayed rows."
    ),
    ReasonCode.BASE_BROKEN: "A closed 30-minute bar closed below the invalidation boundary.",
    ReasonCode.INTERVAL_MISSING: (
        "A 30-minute interval is still missing after the session's close and its completion "
        "wait: a data gap."
    ),
    ReasonCode.INTERVAL_PENDING: (
        "A 30-minute interval is not available yet, so the outcome is undecided."
    ),
    ReasonCode.SESSION_ENDED: "The session ended without a reclaim.",
    ReasonCode.SESSION_UNKNOWN: (
        "No session in the list closes at the setup's expiry, or the instrument's minute bars "
        "fall outside that session."
    ),
}


# The fixed texts of a `report-v3`: like the sentences above, none restates or recomputes a value,
# says "money flow" or names an institution.
MARKET_NOT_RECORDED: Final = "The run recorded no market values."
# stages 1, 3 and 4, the pivot distance and the per-row block are context under the gates key
# (design 07, "Context (zero weight)"); their thresholds stay as base_reclaim_v1's references
CONTEXT_LABEL: Final = "Context, zero weight: not a filter and not a rank."
REFERENCE_LABEL: Final = "v1 reference values: compared for context, never a gate."
# design 07 shows the proxy's value only as an up-volume share (stage 4's formula on its bars)
PROXY_LABEL: Final = (
    "Up-volume share of the sector proxy: up-day dollar volume over all directional dollar volume."
)
# beside each v2 reclaim event (design 07, "Stop reference levels", "Notation"): shown only, since
# no entry, stop, exit or P&L is simulated
LEVELS_LABEL: Final = "Reference levels for the trader's stop; no trade is simulated."
VWAP_LABEL: Final = "Approximate session VWAP, not a traded VWAP."
EDGE_ABOVE: Final = "strictly above"
EDGE_BELOW: Final = "strictly below"


def reason_text(code: ReasonCode | None) -> str | None:
    """The sentence for a reason code; a passing stage carries none."""
    return None if code is None else REASON_TEXT[code]
