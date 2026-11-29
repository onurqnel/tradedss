"""The versioned setup definition: typed thresholds and the pure builder from a document.

`setups/<setup_id>_<setup_version>.json` is read and schema-checked at the I/O boundary
(`swing.infrastructure.setups`); this module validates the document a second time in code,
reads every threshold through decimal-v1 (`to_policy_decimal` on decimal text, never a
float) and refuses one with more than eight decimals or too wide to render, fixes the rounding
and tie rules as enums, checks the cross-field rules the schema cannot express (a fast window is
shorter than its slow window, approval fields are paired, validity is ordered) and recomputes
`definition_hash` as the sha256 of the canonical JSON of the `definition` object. Rules live in
the file; this module holds no threshold of its own. The optional `market`, `gates` and
`context` sections and `universe.index_ids` enter the canonical JSON only when present, so a
definition without them builds the same canonical bytes.

Each rule's `thresholds()` returns each threshold's name in the canonical document, its value
quantized at the contract boundary and its unit, in report order. A reported name is output
vocabulary, not a rule; it equals the file key except for `sector.min_relative_strength`
(`min_sector_relative_strength`), `leader.share` (`leader_share`), `accumulation.min_ratio`
(`min_accumulation_ratio`) and the count form's `leader.count` (`max_leaders`). The module's
value names (`PIVOT_DISTANCE`, `MARKET_INDEX_CLOSE`, `PROXY_SHARE_PREFIX` and the like) are what
the funnel writes and `swing.reporting.model` reads back.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Final, final

from swing.calculation.contracts import (
    CanonicalValue,
    ContractError,
    canonical_json_bytes,
    optional_text,
    require_contract_decimals,
    require_text,
    sha256_hex,
)
from swing.calculation.numeric import (
    NUMERIC_POLICY_VERSION,
    MarketDecimalText,
    NumericPolicyError,
    quantize_contract_value,
    to_policy_decimal,
)
from swing.calculation.reasons import ReasonCode
from swing.calculation.timebase import TimePolicyError, parse_instant_text
from swing.calculation.types import (
    UNIT_COUNT,
    UNIT_PRICE,
    UNIT_RATIO,
    UNIT_SESSIONS,
    UNIT_USD,
    ThresholdValue,
)


class CountRounding(StrEnum):
    """How `share × member count` becomes a leader count."""

    CEIL = "ceil"
    FLOOR = "floor"


class Gates(StrEnum):
    """What gates stage 5 under the optional `gates` key. `leader_and_market` (design 07 "Stage 5,
    ranking and stage 6"): the leader stage and the market section, which the value needs.
    `move_and_base` (design 08): the move, the leader section's third form, then stage 3's base and
    trend, with no market section; its stage 5 compares the stop width with the ADR. Without the
    key stage 5 requires stages 1-4 and the pivot distance, as `base_reclaim_v1` does."""

    LEADER_AND_MARKET = "leader_and_market"
    MOVE_AND_BASE = "move_and_base"


@final
@dataclass(frozen=True, slots=True)
class UniverseRule:
    """`index_ids` (design 07 "Universe") names the indexes a binding to any of which makes
    a stock a universe member; None, the key absent, means no such gate. It is no threshold."""

    instrument_types: tuple[str, ...]
    min_raw_close: Decimal
    dollar_volume_window: int
    min_median_dollar_volume: Decimal
    min_history_sessions: int
    index_ids: tuple[str, ...] | None = None

    def thresholds(self) -> tuple[ThresholdValue, ...]:
        return (
            _threshold_value("min_raw_close", self.min_raw_close, UNIT_PRICE),
            _threshold_value("min_median_dollar_volume", self.min_median_dollar_volume, UNIT_USD),
            _threshold_value(
                "min_history_sessions", Decimal(self.min_history_sessions), UNIT_SESSIONS
            ),
        )


@final
@dataclass(frozen=True, slots=True)
class SectorRule:
    return_window: int
    max_sectors: int
    min_relative_strength: Decimal
    min_breadth_share: Decimal
    breadth_sma_window: int

    def thresholds(self) -> tuple[ThresholdValue, ...]:
        return (
            _threshold_value(
                "min_sector_relative_strength", self.min_relative_strength, UNIT_RATIO
            ),
            _threshold_value("min_breadth_share", self.min_breadth_share, UNIT_RATIO),
        )


@final
@dataclass(frozen=True, slots=True)
class LeaderRule:
    return_window: int
    share: Decimal
    count_rounding: CountRounding
    sma_fast: int
    sma_slow: int

    def thresholds(self) -> tuple[ThresholdValue, ...]:
        return (_threshold_value("leader_share", self.share, UNIT_RATIO),)


@final
@dataclass(frozen=True, slots=True)
class LeaderCountRule:
    """The count form (design 07 "Leaders and trend"): a fixed leader count, cut by the same
    three-way rule as a share, and the one trend leg `C > EMA_n` over design 07's `5n`-close EMA.
    A leader section names exactly one form."""

    return_window: int
    count: int
    ema_window: int

    def thresholds(self) -> tuple[ThresholdValue, ...]:
        return (_threshold_value("max_leaders", Decimal(self.count), UNIT_COUNT),)


@final
@dataclass(frozen=True, slots=True)
class MoveRule:
    """The move form (design 08 "Rules", R2), the leader section's form under the `gates`
    `move_and_base` alone: the largest rise over the `move_window` sessions ending at `d` is at
    least `min_move`."""

    move_window: int
    min_move: Decimal

    def thresholds(self) -> tuple[ThresholdValue, ...]:
        return (_threshold_value("min_move", self.min_move, UNIT_RATIO),)


@final
@dataclass(frozen=True, slots=True)
class ConsolidationRule:
    """The last three fields are the `gates` `move_and_base`'s (design 08), None under any other
    form: the base window cut into `higher_low_parts` parts, and the simple averages `d`'s close
    is above, each rising over `trend_lag` sessions."""

    window: int
    max_width: Decimal
    atr_fast: int
    atr_slow: int
    max_atr_ratio: Decimal
    volume_fast: int
    volume_slow: int
    max_volume_ratio: Decimal
    higher_low_parts: int | None = None
    trend_windows: tuple[int, ...] | None = None
    trend_lag: int | None = None

    def thresholds(self) -> tuple[ThresholdValue, ...]:
        return (
            _threshold_value("max_width", self.max_width, UNIT_RATIO),
            _threshold_value("max_atr_ratio", self.max_atr_ratio, UNIT_RATIO),
            _threshold_value("max_volume_ratio", self.max_volume_ratio, UNIT_RATIO),
        )


@final
@dataclass(frozen=True, slots=True)
class AccumulationRule:
    window: int
    min_ratio: Decimal

    def thresholds(self) -> tuple[ThresholdValue, ...]:
        return (_threshold_value("min_accumulation_ratio", self.min_ratio, UNIT_RATIO),)


# the name stage 5 records the pivot distance under and the name its maximum is reported under
PIVOT_DISTANCE: Final = "pivot_distance"
MAX_PIVOT_DISTANCE: Final = "max_pivot_distance"


@final
@dataclass(frozen=True, slots=True)
class SetupRule:
    """The last four fields are the `gates` `move_and_base`'s, None under any other form:
    `adr_window`, the window of the ADR the stop width is compared with, and a simulated trade's
    exits (design 08 R26 to R31): `sale_fraction` of the position sold at the close of session
    `sale_session`, the entry session the first, then the rest out after a close below the
    simple average of `trail_window` closes."""

    base_window: int
    atr_window: int
    epsilon_atr_multiple: Decimal
    max_pivot_distance: Decimal
    adr_window: int | None = None
    sale_session: int | None = None
    sale_fraction: Decimal | None = None
    trail_window: int | None = None

    def thresholds(self) -> tuple[ThresholdValue, ...]:
        return (
            _threshold_value(MAX_PIVOT_DISTANCE, self.max_pivot_distance, UNIT_RATIO),
            _threshold_value("epsilon_atr_multiple", self.epsilon_atr_multiple, UNIT_RATIO),
        )


@final
@dataclass(frozen=True, slots=True)
class RankingRule:
    """`return_window`, the total return that ranks, and `gain_rank_windows`, the windows of the
    gain ranks that gate nothing, are the `gates` `move_and_base`'s, None under any other form."""

    max_rows: int
    return_window: int | None = None
    gain_rank_windows: tuple[int, ...] | None = None


# the names stage 5 records the market under (funnel `_evaluate_setup`), the EMA's carrying
# the setup's window; the name the maximum is reported under; the two FAIL reasons only the market
# gate records
MARKET_INDEX_CLOSE: Final = "market_index_close"
MARKET_INDEX_EMA_PREFIX: Final = "market_index_ema_"
VOLATILITY_CLOSE: Final = "volatility_close"
MAX_VOLATILITY_CLOSE: Final = "max_volatility_close"
MARKET_REASONS: Final = frozenset(
    {ReasonCode.MARKET_INDEX_NOT_ABOVE_EMA, ReasonCode.MARKET_VOLATILITY_NOT_BELOW_MAX}
)


@final
@dataclass(frozen=True, slots=True)
class MarketRule:
    """The optional market gate of stage 5 (design 07 "Market gate"): the index closes above
    its `EMA_n` over design 07's `5n` closes and the volatility index closes below the maximum, both
    strict, once per run on the cutoff session."""

    index_ema_window: int
    max_volatility_close: Decimal

    def thresholds(self) -> tuple[ThresholdValue, ...]:
        return (_threshold_value(MAX_VOLATILITY_CLOSE, self.max_volatility_close, UNIT_PRICE),)


@final
@dataclass(frozen=True, slots=True)
class SizingRule:
    """The optional sizing section: a nominal account, the fraction of it a trade risks and the
    largest fraction of it in one position. No stage reads it; the definition hash stamps it on
    every run."""

    account_size: Decimal
    risk_per_trade: Decimal
    max_position: Decimal


# the context block's name for the sector proxy's up-volume share (funnel `_row_context`), its
# window appended
PROXY_SHARE_PREFIX: Final = "sector_proxy_up_volume_share_"


@final
@dataclass(frozen=True, slots=True)
class ContextRule:
    """The optional context section (design 07 "Context (zero weight)"): the windows of the
    zero-weight values shown on each watchlist row. Nothing is compared against them, so the rule
    reports no threshold."""

    ema_fast: int
    ema_slow: int
    relative_volume_window: int
    adr_window: int
    atr_window: int
    return_window: int
    jump_window: int
    up_volume_window: int


@final
@dataclass(frozen=True, slots=True)
class SetupDefinition:
    """One reviewed rule set; `definition_hash` identifies the thresholds, not the metadata."""

    setup_id: str
    setup_version: str
    title: str
    status: str
    approved_by: str | None
    approved_at: datetime | None
    valid_from: datetime
    valid_to: datetime | None
    definition_hash: str
    universe: UniverseRule
    sector: SectorRule
    leader: LeaderRule | LeaderCountRule | MoveRule
    consolidation: ConsolidationRule
    accumulation: AccumulationRule
    setup: SetupRule
    ranking: RankingRule
    market: MarketRule | None = None
    gates: Gates | None = None
    context: ContextRule | None = None
    sizing: SizingRule | None = None


_TOP_KEYS: Final = frozenset(
    {
        "setup_id",
        "setup_version",
        "title",
        "status",
        "description",
        "approval",
        "validity",
        "numeric_policy_version",
        "definition",
        "definition_hash",
    }
)
_SECTIONS: Final = {
    "universe": (
        "instrument_types",
        "min_raw_close",
        "dollar_volume_window",
        "min_median_dollar_volume",
        "min_history_sessions",
    ),
    "sector": (
        "return_window",
        "max_sectors",
        "min_relative_strength",
        "min_breadth_share",
        "breadth_sma_window",
        "tie_breaker",
    ),
    "leader": ("return_window", "share", "count_rounding", "sma_fast", "sma_slow", "tie_breaker"),
    "consolidation": (
        "window",
        "max_width",
        "atr_fast",
        "atr_slow",
        "max_atr_ratio",
        "volume_fast",
        "volume_slow",
        "max_volume_ratio",
    ),
    "accumulation": ("window", "min_ratio"),
    "setup": ("base_window", "atr_window", "epsilon_atr_multiple", "max_pivot_distance"),
    "ranking": ("max_rows", "tie_breaker"),
    "price_bases": ("levels", "returns", "dollar_volume"),
}
_MARKET_KEYS: Final = ("index_ema_window", "max_volatility_close")
_SIZING_KEYS: Final = ("account_size", "risk_per_trade", "max_position")
_CONTEXT_KEYS: Final = (
    "ema_fast",
    "ema_slow",
    "relative_volume_window",
    "adr_window",
    "atr_window",
    "return_window",
    "jump_window",
    "up_volume_window",
)
_LEADER_COUNT_KEYS: Final = ("return_window", "count", "ema_window", "tie_breaker")
_LEADER_MOVE_KEYS: Final = ("move_window", "min_move")
# the keys each leader form has and the others have not
_LEADER_FORMS: Final = {
    "share": tuple(key for key in _SECTIONS["leader"] if key not in _LEADER_COUNT_KEYS),
    "count": tuple(key for key in _LEADER_COUNT_KEYS if key not in _SECTIONS["leader"]),
    "move": _LEADER_MOVE_KEYS,
}
# the keys only the `gates` `move_and_base` names, each in the section of the stage reading it;
# the exits' in stage 5's, which freezes the signal they close
_MOVE_AND_BASE_KEYS: Final = {
    "consolidation": ("higher_low_parts", "trend_windows", "trend_lag"),
    "setup": ("adr_window", "sale_session", "sale_fraction", "trail_window"),
    "ranking": ("return_window", "gain_rank_windows"),
}
_WINDOW_LISTS: Final = frozenset(
    {("consolidation", "trend_windows"), ("ranking", "gain_rank_windows")}
)
# integers read by name, so one written as text is refused under its own name
_INTEGERS: Final = (
    frozenset(
        {("leader", "count"), ("leader", "ema_window"), ("leader", "move_window")}
        | {(section, key) for section, keys in _MOVE_AND_BASE_KEYS.items() for key in keys}
    )
    - _WINDOW_LISTS
    - {("setup", "sale_fraction")}
)
_FIXED_TEXT: Final = {
    ("sector", "tie_breaker"): "sector",
    ("leader", "tie_breaker"): "instrument_id",
    ("ranking", "tie_breaker"): "instrument_id",
    ("price_bases", "levels"): "split_adjusted",
    ("price_bases", "returns"): "total_return",
    ("price_bases", "dollar_volume"): "raw",
}
_STATUSES: Final = ("hypothesis", "approved", "retired")
_FAST_BEFORE_SLOW: Final = (
    ("leader", "sma_fast", "sma_slow"),
    ("consolidation", "atr_fast", "atr_slow"),
    ("consolidation", "volume_fast", "volume_slow"),
)


def setup_definition_from_document(document: Mapping[str, object]) -> SetupDefinition:
    """Build the typed definition; every rule violation is a `ContractError` naming the field."""
    _require_keys("the setup file", document, _TOP_KEYS)
    setup_id = require_text("setup_id", _field(document, "setup_id"))
    setup_version = require_text("setup_version", _field(document, "setup_version"))
    title = require_text("title", _field(document, "title"))
    status = require_text("status", _field(document, "status"))
    if status not in _STATUSES:
        raise ContractError(f"status must be one of {', '.join(_STATUSES)}, not {status!r}")
    require_text("description", _field(document, "description"))
    if document["numeric_policy_version"] != NUMERIC_POLICY_VERSION:
        raise ContractError(f"numeric_policy_version must be {NUMERIC_POLICY_VERSION!r}")
    approval = _section(document, "approval", ("approved_by", "approved_at", "note"))
    approved_by = optional_text("approved_by", _optional_field(approval, "approved_by"))
    approved_at = _optional_instant(approval, "approved_at")
    if (approved_by is None) != (approved_at is None):
        raise ContractError("approved_by and approved_at are set together or both null")
    require_text("note", _field(approval, "note"))
    validity = _section(document, "validity", ("valid_from", "valid_to"))
    valid_from = _instant(validity, "valid_from")
    valid_to = _optional_instant(validity, "valid_to")
    if valid_to is not None and valid_to <= valid_from:
        raise ContractError("valid_to must be after valid_from")

    definition = document["definition"]
    if not isinstance(definition, Mapping):
        raise ContractError("definition must be an object")
    # the market section, the gates key, the context section and the sizing section are optional
    _require_keys(
        "definition",
        definition,
        frozenset(_SECTIONS)
        | (frozenset({"market", "gates", "context", "sizing"}) & set(definition)),
    )
    canonical: dict[str, CanonicalValue] = {}
    decimals: dict[tuple[str, str], Decimal] = {}
    windows: dict[tuple[str, str], int] = {}
    window_lists: dict[tuple[str, str], tuple[int, ...]] = {}
    rounding: CountRounding | None = None
    instrument_types: tuple[str, ...] = ()
    index_ids: tuple[str, ...] | None = None
    leader_form = "share"
    # the form's own keys are required under it and unknown keys under any other
    move_form = definition.get("gates") == Gates.MOVE_AND_BASE.value
    for name, keys in _SECTIONS.items():
        if name == "leader" and isinstance(definition[name], Mapping):
            leader_form, keys = _leader_keys(definition[name])
        elif name == "universe" and isinstance(definition[name], Mapping):
            if "index_ids" in definition[name]:
                keys = (*keys, "index_ids")
        elif move_form and name in _MOVE_AND_BASE_KEYS:
            keys = (*keys, *_MOVE_AND_BASE_KEYS[name])
        raw_section = _section(definition, name, keys)
        canonical_section: dict[str, CanonicalValue] = {}
        for key in keys:
            raw_value = raw_section[key]
            if (name, key) in _FIXED_TEXT:
                expected = _FIXED_TEXT[name, key]
                if raw_value != expected:
                    raise ContractError(
                        f"{name}.{key} must be {expected!r} (the only value this engine "
                        f"implements), not {raw_value!r}"
                    )
                canonical_section[key] = expected
            elif (name, key) == ("universe", "instrument_types"):
                instrument_types = _text_tuple(f"{name}.{key}", raw_value)
                canonical_section[key] = list(instrument_types)
            elif (name, key) == ("universe", "index_ids"):
                index_ids = _text_tuple(f"{name}.{key}", raw_value)
                canonical_section[key] = list(index_ids)
            elif (name, key) == ("leader", "count_rounding"):
                if not isinstance(raw_value, str) or raw_value not in CountRounding:
                    raise ContractError(
                        f"leader.count_rounding must be 'ceil' or 'floor', not {raw_value!r}"
                    )
                rounding = CountRounding(raw_value)
                canonical_section[key] = raw_value
            elif (name, key) in _WINDOW_LISTS:
                window_lists[name, key] = _window_tuple(f"{name}.{key}", raw_value)
                canonical_section[key] = list(window_lists[name, key])
            elif (name, key) in _INTEGERS:
                windows[name, key] = _window(f"{name}.{key}", raw_value)
                canonical_section[key] = windows[name, key]
            elif isinstance(raw_value, str):
                decimals[name, key] = _decimal(f"{name}.{key}", raw_value)
                canonical_section[key] = raw_value
            else:
                windows[name, key] = _window(f"{name}.{key}", raw_value)
                canonical_section[key] = windows[name, key]
        canonical[name] = canonical_section
    context: ContextRule | None = None
    if "context" in definition:
        raw_context = _section(definition, "context", _CONTEXT_KEYS)
        for key in _CONTEXT_KEYS:
            windows["context", key] = _window(f"context.{key}", raw_context[key])
        context = ContextRule(
            ema_fast=windows["context", "ema_fast"],
            ema_slow=windows["context", "ema_slow"],
            relative_volume_window=windows["context", "relative_volume_window"],
            adr_window=windows["context", "adr_window"],
            atr_window=windows["context", "atr_window"],
            return_window=windows["context", "return_window"],
            jump_window=windows["context", "jump_window"],
            up_volume_window=windows["context", "up_volume_window"],
        )
        canonical["context"] = {key: windows["context", key] for key in _CONTEXT_KEYS}
    for section, fast, slow in _FAST_BEFORE_SLOW:
        if section == "leader" and leader_form != "share":
            continue  # only the share form has an SMA pair
        if windows[section, fast] >= windows[section, slow]:
            raise ContractError(
                f"{section}.{slow} must be greater than {section}.{fast} "
                f"({windows[section, slow]} is not greater than {windows[section, fast]})"
            )
    leader: LeaderRule | LeaderCountRule | MoveRule
    if leader_form == "count":
        leader = LeaderCountRule(
            return_window=windows["leader", "return_window"],
            count=windows["leader", "count"],
            ema_window=windows["leader", "ema_window"],
        )
    elif leader_form == "move":
        leader = MoveRule(
            move_window=windows["leader", "move_window"], min_move=decimals["leader", "min_move"]
        )
    else:
        if rounding is None:
            raise ContractError("leader.count_rounding is required")
        leader = LeaderRule(
            return_window=windows["leader", "return_window"],
            share=decimals["leader", "share"],
            count_rounding=rounding,
            sma_fast=windows["leader", "sma_fast"],
            sma_slow=windows["leader", "sma_slow"],
        )
    market: MarketRule | None = None
    if "market" in definition:
        raw_market = _section(definition, "market", _MARKET_KEYS)
        # read by name: a maximum written as a JSON number must not pass as a window
        index_ema_window = _window("market.index_ema_window", raw_market["index_ema_window"])
        maximum = raw_market["max_volatility_close"]
        if not isinstance(maximum, str):
            raise ContractError(
                f"market.max_volatility_close must be decimal text, never a JSON number; "
                f"got {maximum!r}"
            )
        market = MarketRule(
            index_ema_window=index_ema_window,
            max_volatility_close=_decimal("market.max_volatility_close", maximum),
        )
        canonical["market"] = {
            "index_ema_window": index_ema_window,
            "max_volatility_close": maximum,
        }
    sizing: SizingRule | None = None
    if "sizing" in definition:
        raw_sizing = _section(definition, "sizing", _SIZING_KEYS)
        amounts: dict[str, Decimal] = {}
        canonical_sizing: dict[str, CanonicalValue] = {}
        for key in _SIZING_KEYS:
            text = raw_sizing[key]
            if not isinstance(text, str):
                raise ContractError(
                    f"sizing.{key} must be decimal text, never a JSON number; got {text!r}"
                )
            amounts[key] = _decimal(f"sizing.{key}", text)
            canonical_sizing[key] = text
        sizing = SizingRule(**amounts)
        if not sizing.account_size > 0:
            raise ContractError(f"sizing.account_size must be above 0, not {sizing.account_size}")
        if not 0 < sizing.risk_per_trade < 1:
            raise ContractError(
                f"sizing.risk_per_trade must be above 0 and below 1, not {sizing.risk_per_trade}"
            )
        if not 0 < sizing.max_position <= 1:
            raise ContractError(
                f"sizing.max_position must be above 0 and at most 1, not {sizing.max_position}"
            )
        canonical["sizing"] = canonical_sizing
    gates: Gates | None = None
    if "gates" in definition:
        named = definition["gates"]
        if not isinstance(named, str) or named not in Gates:
            values = " or ".join(repr(value.value) for value in Gates)
            raise ContractError(f"gates must be {values}, not {named!r}")
        gates = Gates(named)
        canonical["gates"] = named
    built = SetupDefinition(
        setup_id=setup_id,
        setup_version=setup_version,
        title=title,
        status=status,
        approved_by=approved_by,
        approved_at=approved_at,
        valid_from=valid_from,
        valid_to=valid_to,
        definition_hash=sha256_hex(canonical_json_bytes(canonical)),
        universe=UniverseRule(
            instrument_types=instrument_types,
            min_raw_close=decimals["universe", "min_raw_close"],
            dollar_volume_window=windows["universe", "dollar_volume_window"],
            min_median_dollar_volume=decimals["universe", "min_median_dollar_volume"],
            min_history_sessions=windows["universe", "min_history_sessions"],
            index_ids=index_ids,
        ),
        sector=SectorRule(
            return_window=windows["sector", "return_window"],
            max_sectors=windows["sector", "max_sectors"],
            min_relative_strength=decimals["sector", "min_relative_strength"],
            min_breadth_share=decimals["sector", "min_breadth_share"],
            breadth_sma_window=windows["sector", "breadth_sma_window"],
        ),
        leader=leader,
        consolidation=ConsolidationRule(
            window=windows["consolidation", "window"],
            max_width=decimals["consolidation", "max_width"],
            atr_fast=windows["consolidation", "atr_fast"],
            atr_slow=windows["consolidation", "atr_slow"],
            max_atr_ratio=decimals["consolidation", "max_atr_ratio"],
            volume_fast=windows["consolidation", "volume_fast"],
            volume_slow=windows["consolidation", "volume_slow"],
            max_volume_ratio=decimals["consolidation", "max_volume_ratio"],
            higher_low_parts=windows.get(("consolidation", "higher_low_parts")),
            trend_windows=window_lists.get(("consolidation", "trend_windows")),
            trend_lag=windows.get(("consolidation", "trend_lag")),
        ),
        accumulation=AccumulationRule(
            window=windows["accumulation", "window"],
            min_ratio=decimals["accumulation", "min_ratio"],
        ),
        setup=SetupRule(
            base_window=windows["setup", "base_window"],
            atr_window=windows["setup", "atr_window"],
            epsilon_atr_multiple=decimals["setup", "epsilon_atr_multiple"],
            max_pivot_distance=decimals["setup", "max_pivot_distance"],
            adr_window=windows.get(("setup", "adr_window")),
            sale_session=windows.get(("setup", "sale_session")),
            sale_fraction=decimals.get(("setup", "sale_fraction")),
            trail_window=windows.get(("setup", "trail_window")),
        ),
        ranking=RankingRule(
            max_rows=windows["ranking", "max_rows"],
            return_window=windows.get(("ranking", "return_window")),
            gain_rank_windows=window_lists.get(("ranking", "gain_rank_windows")),
        ),
        market=market,
        gates=gates,
        context=context,
        sizing=sizing,
    )
    check_gates_and_context(built)
    recorded = document["definition_hash"]
    if recorded != built.definition_hash:
        raise ContractError(
            f"definition_hash {recorded!r} does not match the definition's canonical hash "
            f"{built.definition_hash}; a changed threshold is a new hash"
        )
    return built


def check_gates_and_context(setup: SetupDefinition) -> None:
    """The gates and context rules, which the builder applies and `evaluate_daily` and
    `trade_outcomes` apply again to a definition built in code. `leader_and_market` needs the
    market section, stage 5's gate. `move_and_base` reads no market or context section; it needs
    the leader section's move form and its own keys (the higher-lows parts, at least 2 and
    dividing the base window; distinct trend and gain-rank windows; the lag, the ADR, the
    ranking return, the sale's session and the trail windows; a sale fraction above 0 and below
    1), which no other form names. The context section requires `leader_and_market`, each window
    is an integer of at least 1, and `ema_fast` is shorter than `ema_slow`, so no two values
    share a name."""
    gates, market, context, leader = setup.gates, setup.market, setup.context, setup.leader
    if gates is Gates.LEADER_AND_MARKET and market is None:
        raise ContractError(
            f"gates {gates.value!r} names the market as a gate of stage 5, but the definition "
            "has no market section"
        )
    form_keys: dict[str, int | tuple[int, ...] | Decimal | None] = {
        "consolidation.higher_low_parts": setup.consolidation.higher_low_parts,
        "consolidation.trend_windows": setup.consolidation.trend_windows,
        "consolidation.trend_lag": setup.consolidation.trend_lag,
        "setup.adr_window": setup.setup.adr_window,
        "setup.sale_session": setup.setup.sale_session,
        "setup.sale_fraction": setup.setup.sale_fraction,
        "setup.trail_window": setup.setup.trail_window,
        "ranking.return_window": setup.ranking.return_window,
        "ranking.gain_rank_windows": setup.ranking.gain_rank_windows,
    }
    if gates is Gates.MOVE_AND_BASE:
        for section, present in (("market", market), ("context", context)):
            if present is not None:
                raise ContractError(
                    f"gates 'move_and_base' reads no {section} section, but the definition has one"
                )
        if not isinstance(leader, MoveRule):
            raise ContractError(
                "gates 'move_and_base' reads the leader section's move form (move_window and "
                "min_move), but the leader section names another form"
            )
        _window("leader.move_window", leader.move_window)
        for name, value in form_keys.items():
            if value is None:
                raise ContractError(f"gates 'move_and_base' needs {name}")
            if isinstance(value, tuple):
                _window_tuple(name, list(value))
            elif isinstance(value, Decimal):
                if not 0 < value < 1:
                    raise ContractError(f"{name} must be above 0 and below 1, not {value}")
            else:
                _window(name, value)
        parts, base = setup.consolidation.higher_low_parts, setup.consolidation.window
        if parts is not None and (parts < 2 or base % parts):
            raise ContractError(
                f"consolidation.higher_low_parts must be at least 2 and divide "
                f"consolidation.window ({parts} parts of a window of {base})"
            )
    else:
        named = [name for name, value in form_keys.items() if value is not None]
        if isinstance(leader, MoveRule):
            named.insert(0, "the leader section's move form")
        if named:
            raise ContractError(
                f"{', '.join(named)} belong to gates 'move_and_base' only, but the definition "
                f"names {'no gates key' if gates is None else f'gates {gates.value!r}'}"
            )
    if context is None:
        return
    if gates is None:
        raise ContractError(
            "context names the windows of values only canonical-output-v2 rows carry, but the "
            "definition has no gates key"
        )
    for key in _CONTEXT_KEYS:
        _window(f"context.{key}", getattr(context, key))
    if context.ema_fast >= context.ema_slow:
        raise ContractError(
            f"context.ema_slow must be greater than context.ema_fast "
            f"({context.ema_slow} is not greater than {context.ema_fast})"
        )


def _leader_keys(section: Mapping[str, object]) -> tuple[str, tuple[str, ...]]:
    """The one leader form the section names and its key set: the share form unless a key of
    the count or the move form is present; a section naming keys of two forms is refused by
    name."""
    named = {form: sorted(set(keys) & set(section)) for form, keys in _LEADER_FORMS.items()}
    if named["share"] and named["count"]:
        raise ContractError(
            f"leader names keys of both forms ({', '.join(named['share'])} and "
            f"{', '.join(named['count'])}); a leader section names share, count_rounding, "
            "sma_fast and sma_slow, or count and ema_window"
        )
    if named["move"] and (named["share"] or named["count"]):
        other = named["share"] or named["count"]
        raise ContractError(
            f"leader names keys of two forms ({', '.join(named['move'])} and "
            f"{', '.join(other)}); the move form names move_window and min_move alone"
        )
    if named["move"]:
        return "move", _LEADER_MOVE_KEYS
    if named["count"]:
        return "count", _LEADER_COUNT_KEYS
    return "share", _SECTIONS["leader"]


def _require_keys(what: str, mapping: Mapping[str, object], keys: frozenset[str]) -> None:
    present = frozenset(mapping)
    if present != keys:
        missing = sorted(keys - present)
        unknown = sorted(present - keys)
        parts = []
        if missing:
            parts.append(f"missing keys: {', '.join(missing)}")
        if unknown:
            parts.append(f"unknown keys: {', '.join(unknown)}")
        raise ContractError(f"{what} has {'; '.join(parts)}")


def _section(
    document: Mapping[str, object], name: str, keys: tuple[str, ...]
) -> Mapping[str, object]:
    section = document[name]
    if not isinstance(section, Mapping):
        raise ContractError(f"{name} must be an object")
    _require_keys(name, section, frozenset(keys))
    return section


def _field(mapping: Mapping[str, object], key: str) -> str:
    value = mapping[key]
    if not isinstance(value, str):
        raise ContractError(f"{key} must be a non-empty string")
    return value


def _optional_field(mapping: Mapping[str, object], key: str) -> str | None:
    value = mapping[key]
    if value is None:
        return None
    if not isinstance(value, str):
        raise ContractError(f"{key} must be a string or null")
    return value


def _instant(mapping: Mapping[str, object], key: str) -> datetime:
    value = mapping[key]
    if not isinstance(value, str):
        raise ContractError(f"{key} must be instant text")
    try:
        return parse_instant_text(value)
    except TimePolicyError as error:
        raise ContractError(f"{key}: {error}") from error


def _optional_instant(mapping: Mapping[str, object], key: str) -> datetime | None:
    return None if mapping[key] is None else _instant(mapping, key)


def _decimal(name: str, value: str) -> Decimal:
    """A threshold under decimal-v1: at most eight decimals and renderable at 28 digits,
    so the raw value the engine compares is the value the document shows."""
    try:
        parsed = require_contract_decimals(name, to_policy_decimal(MarketDecimalText(value)))
    except NumericPolicyError as error:
        raise ContractError(f"{name} must be decimal text under decimal-v1: {error}") from error
    if parsed < 0:
        raise ContractError(f"{name} must not be negative")
    return parsed


def _text_tuple(name: str, value: object) -> tuple[str, ...]:
    """A non-empty list of distinct non-empty strings, kept in file order."""
    if not isinstance(value, list) or not value:
        raise ContractError(f"{name} must be a non-empty list of strings")
    items = tuple(require_text(name, item) for item in value)
    if len(set(items)) != len(items):
        raise ContractError(f"{name} must not repeat a value")
    return items


def _window_tuple(name: str, value: object) -> tuple[int, ...]:
    """A non-empty list of distinct windows, kept in file order: two equal windows would give
    two values one name."""
    if not isinstance(value, list) or not value:
        raise ContractError(f"{name} must be a non-empty list of integer windows")
    items = tuple(_window(name, item) for item in value)
    if len(set(items)) != len(items):
        raise ContractError(f"{name} must not repeat a window")
    return items


def _window(name: str, value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ContractError(
            f"{name} must be an integer (thresholds are decimal text, never a JSON number); "
            f"got {value!r}"
        )
    if value < 1:
        raise ContractError(f"{name} must be at least 1, not {value}")
    return value


def _threshold_value(name: str, value: Decimal, unit: str) -> ThresholdValue:
    """A threshold as the canonical document reports it, quantized at the contract boundary."""
    return ThresholdValue(name=name, value=quantize_contract_value(value), unit=unit)
