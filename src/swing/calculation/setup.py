"""The versioned setup definition: typed thresholds and the pure builder from a document.

`setups/<setup_id>_<setup_version>.json` is read and schema-checked at the I/O boundary
(`swing.infrastructure.setups`); this module validates the document a second time in code,
reads every threshold through decimal-v1 (`to_policy_decimal` on decimal text, never a
float) and refuses one with more than eight decimals or too wide to render (the schema
`decimal` pattern's eight-decimal bound applied to a document built in code, and a width
the schema does not bound; #15), fixes the rounding and tie rules as enums, checks the
cross-field rules the schema cannot express (a fast window is shorter than its slow window,
approval fields are paired, validity is ordered) and recomputes `definition_hash` as the
sha256 of the canonical JSON of the `definition` object. Rules live in the file; this module
holds no threshold of its own.

It does name how each stage rule reports its thresholds (#23): `thresholds()` returns each
one's name in the canonical document, its value quantized at the contract boundary (decimal-v1)
and its unit, in report order. A reported name is output vocabulary, not a rule; it equals the
file key except for `sector.min_relative_strength` (reported as `min_sector_relative_strength`),
`leader.share` (`leader_share`) and `accumulation.min_ratio` (`min_accumulation_ratio`). Two
reported thresholds, `universe.min_history_sessions` and the count form's `leader.count`
(reported as `max_leaders`), are integers in the file, which the rule reports as Decimals.

Beside each rule it also names what the report reads back by name (#48): the market's values and
threshold (`MARKET_INDEX_CLOSE`, `MARKET_INDEX_EMA_PREFIX` plus the window, `VOLATILITY_CLOSE`,
`MAX_VOLATILITY_CLOSE`) and its two FAIL reasons (`MARKET_REASONS`), the setup's `PIVOT_DISTANCE`
and `MAX_PIVOT_DISTANCE`, and the context block's `PROXY_SHARE_PREFIX` plus the window. The funnel
and the rules' `thresholds()` write with the names; `swing.reporting.model` reads with them and
the reason set.

The leader section has two forms, exactly one per file (#34, design 07 "Leaders and trend"):
`share`, `count_rounding` and the SMA pair (`LeaderRule`, `base_reclaim_v1`), or a fixed `count`
and an `ema_window` (`LeaderCountRule`, the count cut by the same three-way rule and the one trend
leg `C > EMA_n`). The schema's `oneOf` and `_leader_keys` refuse a section naming keys of both.

The `market` section is optional (#35, design 07 "Market gate"): an integer `index_ema_window` and
a decimal-text `max_volatility_close` (`MarketRule`, reported as the threshold
`max_volatility_close`, unit `price`), read by name; a definition without it evaluates no market
and builds the same canonical bytes as before.

The `gates` key is optional too (#36, design 07 "Stage 5, ranking and stage 6"): its one value
`leader_and_market` (`Gates`) makes the leader stage and the market the gates of stage 5, so it is
refused in a definition without the market section; stages 1, 3 and 4 and the pivot distance are
then zero-weight context, and the watchlist is ranked by relative return. A definition without
it builds the same canonical bytes as before.

The `context` section is optional as well (#37, design 07 "Context (zero weight)"): the eight
integer windows of the zero-weight values each watchlist row shows (`ContextRule`), with
`ema_fast` shorter than `ema_slow` like the other fast and slow pairs. It reports no threshold,
since nothing is compared against it, and it is refused without the gates key, since only
canonical-output-v2 rows carry the values. `check_context` holds these rules, and
`evaluate_daily` applies them again to a definition built in code. A definition without it builds
the same canonical bytes as before.

The universe section's `index_ids` is optional too (#40, design 07 "Universe"): a non-empty list of
distinct index ids, kept in file order as `instrument_types` is, under which a universe member must
hold a binding to one of them. It reports no threshold, and a definition without it builds the same
canonical bytes as before.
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
    """How `share × member count` becomes a leader count (owner decision 2026-09-11: ceil)."""

    CEIL = "ceil"
    FLOOR = "floor"


class Gates(StrEnum):
    """What gates stage 5 under the optional `gates` key (#36, design 07 "Stage 5, ranking and
    stage 6"): the leader stage and the market section. Without the key stage 5 requires stages
    1-4 and the pivot distance, as `base_reclaim_v1` does."""

    LEADER_AND_MARKET = "leader_and_market"


@final
@dataclass(frozen=True, slots=True)
class UniverseRule:
    """`index_ids` (#40, design 07 "Universe") names the indexes a binding to any of which makes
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
    """The count form (#34): a fixed leader count, cut by the same three-way rule as a share,
    and the one trend leg `C > EMA_n` over design 07's `5n`-close EMA."""

    return_window: int
    count: int
    ema_window: int

    def thresholds(self) -> tuple[ThresholdValue, ...]:
        return (_threshold_value("max_leaders", Decimal(self.count), UNIT_COUNT),)


@final
@dataclass(frozen=True, slots=True)
class ConsolidationRule:
    window: int
    max_width: Decimal
    atr_fast: int
    atr_slow: int
    max_atr_ratio: Decimal
    volume_fast: int
    volume_slow: int
    max_volume_ratio: Decimal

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
    base_window: int
    atr_window: int
    epsilon_atr_multiple: Decimal
    max_pivot_distance: Decimal

    def thresholds(self) -> tuple[ThresholdValue, ...]:
        return (
            _threshold_value(MAX_PIVOT_DISTANCE, self.max_pivot_distance, UNIT_RATIO),
            _threshold_value("epsilon_atr_multiple", self.epsilon_atr_multiple, UNIT_RATIO),
        )


@final
@dataclass(frozen=True, slots=True)
class RankingRule:
    max_rows: int


# the names stage 5 records the market under (funnel `_evaluate_setup`, #35), the EMA's carrying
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
    """The optional market gate of stage 5 (#35, design 07 "Market gate"): the index closes above
    its `EMA_n` over design 07's `5n` closes and the volatility index closes below the maximum, both
    strict, once per run on the cutoff session."""

    index_ema_window: int
    max_volatility_close: Decimal

    def thresholds(self) -> tuple[ThresholdValue, ...]:
        return (_threshold_value(MAX_VOLATILITY_CLOSE, self.max_volatility_close, UNIT_PRICE),)


# the context block's name for the sector proxy's up-volume share (funnel `_row_context`, #37),
# its window appended
PROXY_SHARE_PREFIX: Final = "sector_proxy_up_volume_share_"


@final
@dataclass(frozen=True, slots=True)
class ContextRule:
    """The optional context section (#37, design 07 "Context (zero weight)"): the windows of the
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
    leader: LeaderRule | LeaderCountRule
    consolidation: ConsolidationRule
    accumulation: AccumulationRule
    setup: SetupRule
    ranking: RankingRule
    market: MarketRule | None = None
    gates: Gates | None = None
    context: ContextRule | None = None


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
# the keys each leader form has and the other has not (#34)
_LEADER_FORMS: Final = {
    "share": tuple(key for key in _SECTIONS["leader"] if key not in _LEADER_COUNT_KEYS),
    "count": tuple(key for key in _LEADER_COUNT_KEYS if key not in _SECTIONS["leader"]),
}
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
    # the market section (#35), the gates key (#36) and the context section (#37) are optional: a
    # definition without them builds the same canonical bytes as before
    _require_keys(
        "definition",
        definition,
        frozenset(_SECTIONS) | (frozenset({"market", "gates", "context"}) & set(definition)),
    )
    canonical: dict[str, CanonicalValue] = {}
    decimals: dict[tuple[str, str], Decimal] = {}
    windows: dict[tuple[str, str], int] = {}
    rounding: CountRounding | None = None
    instrument_types: tuple[str, ...] = ()
    index_ids: tuple[str, ...] | None = None
    leader_count_form = False
    for name, keys in _SECTIONS.items():
        if name == "leader" and isinstance(definition[name], Mapping):
            keys = _leader_keys(definition[name])
            leader_count_form = keys == _LEADER_COUNT_KEYS
        elif name == "universe" and isinstance(definition[name], Mapping):
            # the optional index key (#40): a definition without it keeps its canonical bytes
            if "index_ids" in definition[name]:
                keys = (*keys, "index_ids")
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
            elif name == "leader" and key in _LEADER_FORMS["count"]:
                # an integer by name, so a count written as text is refused as leader.count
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
        if section == "leader" and leader_count_form:
            continue  # the count form has no SMA pair
        if windows[section, fast] >= windows[section, slow]:
            raise ContractError(
                f"{section}.{slow} must be greater than {section}.{fast} "
                f"({windows[section, slow]} is not greater than {windows[section, fast]})"
            )
    leader: LeaderRule | LeaderCountRule
    if leader_count_form:
        leader = LeaderCountRule(
            return_window=windows["leader", "return_window"],
            count=windows["leader", "count"],
            ema_window=windows["leader", "ema_window"],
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
    gates: Gates | None = None
    if "gates" in definition:
        named = definition["gates"]
        if not isinstance(named, str) or named not in Gates:
            raise ContractError(f"gates must be 'leader_and_market', not {named!r}")
        gates = Gates(named)
        if market is None:
            raise ContractError(
                f"gates {gates.value!r} names the market as a gate of stage 5, but the definition "
                "has no market section"
            )
        canonical["gates"] = named
    check_context(context, gates)
    definition_hash = sha256_hex(canonical_json_bytes(canonical))
    recorded = document["definition_hash"]
    if recorded != definition_hash:
        raise ContractError(
            f"definition_hash {recorded!r} does not match the definition's canonical hash "
            f"{definition_hash}; a changed threshold is a new hash"
        )
    return SetupDefinition(
        setup_id=setup_id,
        setup_version=setup_version,
        title=title,
        status=status,
        approved_by=approved_by,
        approved_at=approved_at,
        valid_from=valid_from,
        valid_to=valid_to,
        definition_hash=definition_hash,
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
        ),
        ranking=RankingRule(max_rows=windows["ranking", "max_rows"]),
        market=market,
        gates=gates,
        context=context,
    )


def check_context(context: ContextRule | None, gates: Gates | None) -> None:
    """The context section's rules (#37), which the builder applies and `evaluate_daily` applies
    again to a definition built in code: the section requires the gates key, each window is an
    integer of at least 1, and `ema_fast` is shorter than `ema_slow`, so no two values share a
    name."""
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


def _leader_keys(section: Mapping[str, object]) -> tuple[str, ...]:
    """The key set of the one leader form the section names (#34): the share form unless a
    count-form key is present; a section naming keys of both forms is refused by name."""
    named = {form: sorted(set(keys) & set(section)) for form, keys in _LEADER_FORMS.items()}
    if named["share"] and named["count"]:
        raise ContractError(
            f"leader names keys of both forms ({', '.join(named['share'])} and "
            f"{', '.join(named['count'])}); a leader section names share, count_rounding, "
            "sma_fast and sma_slow, or count and ema_window"
        )
    return _LEADER_COUNT_KEYS if named["count"] else _SECTIONS["leader"]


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
    """A threshold under decimal-v1: at most eight decimals and renderable at 28 digits (#15),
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
