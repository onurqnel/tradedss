"""Independent references for `setups/base_reclaim_v1.json`, its schema and its loader.

The definition hash below is `sha256sum` over hand-written canonical bytes (sorted keys, no
whitespace) recorded in the 2026-09-11 worklog; the threshold literals are the design's
starting hypotheses from docs/design/03-funnel-and-reclaim.md.
"""

import hashlib
import importlib.util
import json
import re
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from conftest import in_a_small_stack
from jsonschema import Draft202012Validator

from swing.calculation.contracts import ContractError, canonical_json_bytes, sha256_hex
from swing.calculation.numeric import NUMERIC_POLICY_VERSION
from swing.calculation.setup import (
    AccumulationRule,
    ConsolidationRule,
    ContextRule,
    CountRounding,
    Gates,
    LeaderCountRule,
    LeaderRule,
    MarketRule,
    MoveRule,
    RankingRule,
    SectorRule,
    SetupDefinition,
    SetupRule,
    SizingRule,
    UniverseRule,
    setup_definition_from_document,
)
from swing.infrastructure.schemas import SchemaFileError
from swing.infrastructure.setups import SetupFileError, load_setup_file

ROOT = Path(__file__).resolve().parents[2]
SETUP_FILE = ROOT / "setups" / "base_reclaim_v1.json"
SCHEMA_DIR = ROOT / "schemas"

# sha256sum of the hand-written canonical definition bytes (887 bytes, worklog 2026-09-11).
DEFINITION_HASH = "ffaaf7a90ca06aeadef5a5419fd35a0473fd1f38bf5a129aec0123925908ca61"


@pytest.fixture(scope="module")
def document() -> dict[str, Any]:
    loaded: dict[str, Any] = json.loads(SETUP_FILE.read_text(encoding="utf-8"))
    return loaded


@pytest.fixture(scope="module")
def setup() -> SetupDefinition:
    return load_setup_file(SETUP_FILE, schema_dir=SCHEMA_DIR)


def test_the_file_validates_against_its_schema(document: dict[str, Any]) -> None:
    schema = json.loads((SCHEMA_DIR / "setup.schema.json").read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    assert list(Draft202012Validator(schema).iter_errors(document)) == []


def test_identity_hash_and_approval(setup: SetupDefinition, document: dict[str, Any]) -> None:
    assert (setup.setup_id, setup.setup_version) == ("base_reclaim", "v1")
    assert setup.definition_hash == DEFINITION_HASH == document["definition_hash"]
    assert setup.status == "hypothesis"
    assert setup.approved_by is None
    assert setup.valid_from == datetime(2025, 8, 15, tzinfo=UTC)
    assert setup.valid_to is None
    assert document["numeric_policy_version"] == NUMERIC_POLICY_VERSION


def test_thresholds_are_the_design_hypotheses_as_decimals(setup: SetupDefinition) -> None:
    assert setup.universe.instrument_types == ("common_stock",)
    assert setup.universe.min_raw_close == Decimal("5")
    assert setup.universe.dollar_volume_window == 20
    assert setup.universe.min_median_dollar_volume == Decimal("20000000")
    assert setup.universe.min_history_sessions == 200
    assert setup.sector.return_window == 20
    assert setup.sector.max_sectors == 3
    assert setup.sector.min_relative_strength == Decimal("0")
    assert setup.sector.min_breadth_share == Decimal("0.55")
    assert setup.sector.breadth_sma_window == 50
    assert isinstance(setup.leader, LeaderRule)  # the share form, not the count form
    assert setup.leader.return_window == 60
    assert setup.leader.share == Decimal("0.20")
    assert str(setup.leader.share) == "0.20"  # decimal-v1 keeps the raw text; never padded
    assert setup.leader.count_rounding is CountRounding.CEIL
    assert (setup.leader.sma_fast, setup.leader.sma_slow) == (50, 200)
    assert setup.consolidation.window == 20
    assert setup.consolidation.max_width == Decimal("0.12")
    assert (setup.consolidation.atr_fast, setup.consolidation.atr_slow) == (5, 20)
    assert setup.consolidation.max_atr_ratio == Decimal("0.75")
    assert (setup.consolidation.volume_fast, setup.consolidation.volume_slow) == (5, 20)
    assert setup.consolidation.max_volume_ratio == Decimal("0.8")
    assert setup.accumulation.window == 20
    assert setup.accumulation.min_ratio == Decimal("0.55")
    assert setup.setup.base_window == 20
    assert setup.setup.atr_window == 20
    assert setup.setup.max_pivot_distance == Decimal("0.03")
    assert setup.setup.epsilon_atr_multiple == Decimal("0.1")
    assert setup.ranking.max_rows == 20
    for value in (
        setup.universe.min_raw_close,
        setup.sector.min_breadth_share,
        setup.leader.share,
        setup.consolidation.max_width,
        setup.accumulation.min_ratio,
        setup.setup.epsilon_atr_multiple,
    ):
        assert isinstance(value, Decimal)


def test_each_rule_reports_its_thresholds_by_canonical_name_text_and_unit(
    setup: SetupDefinition,
) -> None:
    """Each stage rule reports its thresholds in report order under the canonical name, quantized
    to eight decimals, with a unit; the raw text of the file's `definition` is in each comment.

    The text is `format(value, "f")` of the reported value itself, not `canonical_numeric_text`,
    which quantizes again: `Decimal("0.20") == Decimal("0.20000000")` and both hash alike, so
    neither `==`, `hash` nor `canonical_numeric_text` shows that the rule quantized.
    """
    reported = {
        section: [(t.name, format(t.value, "f"), t.unit) for t in thresholds()]
        for section, thresholds in (
            ("universe", setup.universe.thresholds),
            ("sector", setup.sector.thresholds),
            ("leader", setup.leader.thresholds),
            ("consolidation", setup.consolidation.thresholds),
            ("accumulation", setup.accumulation.thresholds),
            ("setup", setup.setup.thresholds),
        )
    }
    assert reported == {
        "universe": [
            ("min_raw_close", "5.00000000", "price"),  # "5"
            ("min_median_dollar_volume", "20000000.00000000", "usd"),  # "20000000"
            ("min_history_sessions", "200.00000000", "sessions"),  # the integer 200
        ],
        "sector": [
            ("min_sector_relative_strength", "0.00000000", "ratio"),  # min_relative_strength "0"
            ("min_breadth_share", "0.55000000", "ratio"),  # "0.55"
        ],
        "leader": [("leader_share", "0.20000000", "ratio")],  # share "0.20"
        "consolidation": [
            ("max_width", "0.12000000", "ratio"),  # "0.12"
            ("max_atr_ratio", "0.75000000", "ratio"),  # "0.75"
            ("max_volume_ratio", "0.80000000", "ratio"),  # "0.8"
        ],
        "accumulation": [("min_accumulation_ratio", "0.55000000", "ratio")],  # min_ratio "0.55"
        "setup": [
            ("max_pivot_distance", "0.03000000", "ratio"),  # "0.03"
            ("epsilon_atr_multiple", "0.10000000", "ratio"),  # "0.1"
        ],
    }
    assert not hasattr(setup.ranking, "thresholds")


def test_the_hash_is_over_the_definition_only(document: dict[str, Any]) -> None:
    changed = json.loads(json.dumps(document))
    changed["approval"]["note"] = "a different note"
    assert setup_definition_from_document(changed).definition_hash == DEFINITION_HASH


def test_a_changed_threshold_needs_a_new_hash(document: dict[str, Any]) -> None:
    changed = json.loads(json.dumps(document))
    changed["definition"]["accumulation"]["min_ratio"] = "0.50"
    with pytest.raises(ContractError, match="definition_hash"):
        setup_definition_from_document(changed)


# The eleven decimal texts of the shipped definition, in file order, read by hand from
# setups/base_reclaim_v1.json: none has more than two decimals or more than eight integer
# digits, well inside the bound the builder enforces (eight decimals, 20 integer digits).
SHIPPED_DECIMAL_TEXTS = (
    "5",
    "20000000",
    "0",
    "0.55",
    "0.20",
    "0.12",
    "0.75",
    "0.8",
    "0.55",
    "0.1",
    "0.03",
)


def test_every_shipped_threshold_is_within_the_render_bound(document: dict[str, Any]) -> None:
    texts = tuple(
        value
        for section in document["definition"].values()
        for value in section.values()
        if isinstance(value, str) and value.replace(".", "", 1).isdigit()
    )
    assert texts == SHIPPED_DECIMAL_TEXTS
    for text in texts:
        integer_part, _, fraction = text.partition(".")
        assert len(integer_part) <= 8
        assert len(fraction) <= 2


# 21 integer digits: 21 + 8 = 29 significant digits, above the 28-digit decimal-v1 precision, so
# the threshold could never be rendered; the schema's decimal pattern bounds decimals only.
TWENTY_ONE_DIGITS = "123456789012345678901"


def _with_universe_threshold(
    document: dict[str, Any], key: str, value: str | int
) -> dict[str, Any]:
    """A copy with one universe threshold or window replaced and the hash recomputed (structural,
    as the robustness tests do), so that only the bound on that value can refuse the document."""
    changed: dict[str, Any] = json.loads(json.dumps(document))
    changed["definition"]["universe"][key] = value
    changed["definition_hash"] = sha256_hex(canonical_json_bytes(changed["definition"]))
    return changed


@pytest.mark.parametrize(
    ("key", "value", "message"),
    [
        # nine decimals: the engine would compare 5.000000001 while the rule reports 5.00000000
        ("min_raw_close", "5.000000001", r"universe\.min_raw_close 5\.000000001 .*eight decimals"),
        (
            "min_median_dollar_volume",
            TWENTY_ONE_DIGITS,
            r"universe\.min_median_dollar_volume .*cannot quantize 123456789012345678901",
        ),
    ],
)
def test_a_threshold_the_document_cannot_render_is_refused(
    document: dict[str, Any], key: str, value: str, message: str
) -> None:
    """The bar values' render bound applies to every threshold, naming the field."""
    with pytest.raises(ContractError, match=message):
        setup_definition_from_document(_with_universe_threshold(document, key, value))


def test_the_loader_refuses_a_threshold_too_wide_to_render(
    document: dict[str, Any], tmp_path: Path
) -> None:
    # The schema's decimal pattern admits any number of integer digits, so only the builder's
    # bound refuses this file before an evaluation.
    wide = tmp_path / "base_reclaim_v1.json"
    changed = _with_universe_threshold(document, "min_median_dollar_volume", TWENTY_ONE_DIGITS)
    wide.write_text(json.dumps(changed), encoding="utf-8")
    with pytest.raises(SetupFileError) as raised:
        load_setup_file(wide, schema_dir=SCHEMA_DIR)
    assert str(raised.value).startswith(f"{wide}: universe.min_median_dollar_volume ")


@pytest.mark.parametrize(
    ("path", "value", "message"),
    [
        (("definition", "consolidation", "max_width"), 0.12, "max_width"),
        (("definition", "consolidation", "max_width"), "0.12.0", "max_width"),
        (("definition", "consolidation", "window"), 0, "window"),
        (("definition", "leader", "count_rounding"), "round", "count_rounding"),
        (("definition", "price_bases", "returns"), "raw", "returns"),
        (("definition", "extra"), 1, "extra"),
        (("definition", "universe", "instrument_types"), [], "instrument_types"),
        (("definition", "universe", "instrument_types"), ["etf", "etf"], "instrument_types"),
    ],
)
def test_rejections(
    document: dict[str, Any], path: tuple[str, ...], value: object, message: str
) -> None:
    changed = json.loads(json.dumps(document))
    target = changed
    for key in path[:-1]:
        target = target[key]
    target[path[-1]] = value
    with pytest.raises((ContractError, SetupFileError), match=message):
        setup_definition_from_document(changed)


def test_a_window_of_exactly_one_session_is_accepted(document: dict[str, Any]) -> None:
    """Edge `value < 1` of a window. Words: the error message "must be at least 1" and "windows
    are integers ≥ 1" (setups/README.md). One is at least one, so a one-session window loads as
    1; zero, the nearest integer below, is refused by name. `universe.dollar_volume_window`
    belongs to no fast-before-slow pair, so no cross rule speaks for or against the value."""
    one = setup_definition_from_document(
        _with_universe_threshold(document, "dollar_volume_window", 1)
    )
    assert one.universe.dollar_volume_window == 1
    with pytest.raises(
        ContractError, match=r"universe\.dollar_volume_window must be at least 1, not 0"
    ):
        setup_definition_from_document(
            _with_universe_threshold(document, "dollar_volume_window", 0)
        )


def test_a_validity_ending_at_its_start_is_refused(document: dict[str, Any]) -> None:
    """Edge `valid_to <= valid_from`. Words: the error message "valid_to must be after
    valid_from"; setups/README.md: "`valid_to` follows `valid_from`" and an `as_of` is valid
    inside `[valid_from, valid_to)`, which holds no instant when the two are equal. The shipped
    `valid_from` is 2025-08-15T00:00:00.000000Z; one microsecond later is a valid end. The
    validity block is outside the hashed definition, so the recorded hash still holds."""
    assert document["validity"]["valid_from"] == "2025-08-15T00:00:00.000000Z"
    changed = json.loads(json.dumps(document))
    changed["validity"]["valid_to"] = "2025-08-15T00:00:00.000000Z"
    with pytest.raises(ContractError, match="valid_to must be after valid_from"):
        setup_definition_from_document(changed)
    changed["validity"]["valid_to"] = "2025-08-15T00:00:00.000001Z"
    accepted = setup_definition_from_document(changed)
    assert accepted.valid_from == datetime(2025, 8, 15, tzinfo=UTC)
    assert accepted.valid_to == datetime(2025, 8, 15, 0, 0, 0, 1, tzinfo=UTC)


def _with_leader_section(document: dict[str, Any], section: dict[str, Any]) -> dict[str, Any]:
    """A copy with the leader section replaced and the hash recomputed (structural, as
    `_with_universe_threshold` does), so that only the leader section can refuse the document."""
    changed: dict[str, Any] = json.loads(json.dumps(document))
    changed["definition"]["leader"] = section
    changed["definition_hash"] = sha256_hex(canonical_json_bytes(changed["definition"]))
    return changed


def _schema_errors(document: dict[str, Any]) -> list[str]:
    schema = json.loads((SCHEMA_DIR / "setup.schema.json").read_text(encoding="utf-8"))
    return [error.message for error in Draft202012Validator(schema).iter_errors(document)]


# The shipped leader section, read by hand from setups/base_reclaim_v1.json (the share form),
# and the count form: a fixed count of 3 and the EMA50 leg of design 07.
SHARE_FORM: dict[str, Any] = {
    "return_window": 60,
    "share": "0.20",
    "count_rounding": "ceil",
    "sma_fast": 50,
    "sma_slow": 200,
    "tie_breaker": "instrument_id",
}
COUNT_FORM: dict[str, Any] = {
    "return_window": 60,
    "count": 3,
    "ema_window": 50,
    "tie_breaker": "instrument_id",
}


def test_the_count_form_of_the_leader_section_builds_and_reports_its_count(
    document: dict[str, Any],
) -> None:
    """A leader section may name a fixed `count` and an `ema_window` instead of `share`,
    `count_rounding` and the SMA pair; it reports its count as the threshold `max_leaders` (unit
    `count`), the integer as a Decimal, as `min_history_sessions` is reported."""
    assert document["definition"]["leader"] == SHARE_FORM
    changed = _with_leader_section(document, COUNT_FORM)
    assert _schema_errors(changed) == []
    built = setup_definition_from_document(changed)
    assert built.leader == LeaderCountRule(return_window=60, count=3, ema_window=50)
    assert [(t.name, format(t.value, "f"), t.unit) for t in built.leader.thresholds()] == [
        ("max_leaders", "3.00000000", "count")
    ]


@pytest.mark.parametrize(
    ("section", "message"),
    [
        pytest.param(
            {**SHARE_FORM, "ema_window": 50},
            r"both forms \(count_rounding, share, sma_fast, sma_slow and ema_window\)",
            id="sma-pair-and-ema-window",
        ),
        pytest.param(
            {**SHARE_FORM, "count": 3},
            r"both forms \(count_rounding, share, sma_fast, sma_slow and count\)",
            id="share-and-count",
        ),
        pytest.param(
            {**COUNT_FORM, "sma_fast": 50, "sma_slow": 200},
            r"both forms \(sma_fast, sma_slow and count, ema_window\)",
            id="count-beside-sma-pair",
        ),
        pytest.param(
            {**COUNT_FORM, "share": "0.20"},
            r"both forms \(share and count, ema_window\)",
            id="share-beside-ema-window",
        ),
        pytest.param(
            {"return_window": 60, "tie_breaker": "instrument_id"},
            r"leader has missing keys: count_rounding, share, sma_fast, sma_slow",
            id="neither",
        ),
        pytest.param(
            {**COUNT_FORM, "count": 0}, r"leader\.count must be at least 1, not 0", id="count-zero"
        ),
        pytest.param(
            {**COUNT_FORM, "count": "3"}, r"leader\.count must be an integer", id="count-as-text"
        ),
        pytest.param(
            {**COUNT_FORM, "ema_window": "50"},
            r"leader\.ema_window must be an integer",
            id="ema-window-as-text",
        ),
    ],
)
def test_a_leader_section_of_mixed_or_no_form_is_refused_by_name(
    document: dict[str, Any], section: dict[str, Any], message: str
) -> None:
    """Exactly one form per leader section: the schema (`oneOf` of the two shapes) refuses each
    document, and the builder refuses it again naming the field; the matches pin the fields the
    message names, not its fixed tail."""
    changed = _with_leader_section(document, section)
    assert _schema_errors(changed) != []
    with pytest.raises(ContractError, match=message):
        setup_definition_from_document(changed)


def test_the_count_form_skips_only_the_leader_sma_pair_check(document: dict[str, Any]) -> None:
    """The count form has no SMA pair, so the builder skips that one fast-before-slow check and
    keeps the others (setups/README.md "a fast window is shorter than its slow window"):
    `consolidation.atr_fast` 20 beside `atr_slow` 20 is refused by name in a count-form document
    as in the shipped one."""
    changed = _with_leader_section(document, COUNT_FORM)
    changed["definition"]["consolidation"]["atr_fast"] = 20
    changed["definition_hash"] = sha256_hex(canonical_json_bytes(changed["definition"]))
    with pytest.raises(
        ContractError,
        match=r"consolidation\.atr_slow must be greater than consolidation\.atr_fast \(20 is not",
    ):
        setup_definition_from_document(changed)


# The optional market section, with design 07's numbers read by hand from its Gates table: the
# index EMA50 and the volatility maximum 17.
MARKET: dict[str, Any] = {"index_ema_window": 50, "max_volatility_close": "17"}


def _with_market_section(document: dict[str, Any], section: object) -> dict[str, Any]:
    """A copy with `definition.market` set and the hash recomputed, so that only the market
    section can refuse the document."""
    return _with_definition_keys(document, {"market": section})


def test_the_market_section_builds_reports_its_maximum_and_enters_the_hash(
    document: dict[str, Any],
) -> None:
    """A definition may carry a `market` section with an integer `index_ema_window` and a
    decimal-text `max_volatility_close`, reported "17" as 17.00000000 in unit `price` (the unit of
    the closes it bounds); the section is part of the hashed definition. The shipped file has no
    section, so it builds with `market` None under its pinned hash."""
    changed = _with_market_section(document, MARKET)
    assert _schema_errors(changed) == []
    market = setup_definition_from_document(changed).market
    assert market == MarketRule(index_ema_window=50, max_volatility_close=Decimal("17"))
    assert market is not None
    assert [(t.name, format(t.value, "f"), t.unit) for t in market.thresholds()] == [
        ("max_volatility_close", "17.00000000", "price")
    ]
    stale = json.loads(json.dumps(changed))
    stale["definition_hash"] = DEFINITION_HASH
    with pytest.raises(ContractError, match="does not match the definition's canonical hash"):
        setup_definition_from_document(stale)
    shipped = setup_definition_from_document(document)
    assert (shipped.market, shipped.definition_hash) == (None, DEFINITION_HASH)


@pytest.mark.parametrize(
    ("section", "message"),
    [
        pytest.param(
            {"max_volatility_close": "17"},
            r"market has missing keys: index_ema_window$",
            id="no-index-ema-window",
        ),
        pytest.param(
            {"index_ema_window": 50},
            r"market has missing keys: max_volatility_close$",
            id="no-max-volatility-close",
        ),
        pytest.param(
            {**MARKET, "extra": "1"}, r"market has unknown keys: extra$", id="unknown-key"
        ),
        pytest.param(
            {**MARKET, "index_ema_window": 0},
            r"market\.index_ema_window must be at least 1, not 0",
            id="index-ema-window-zero",
        ),
        pytest.param(
            {**MARKET, "max_volatility_close": 17},
            r"market\.max_volatility_close must be decimal text",
            id="maximum-as-a-json-number",
        ),
    ],
)
def test_a_malformed_market_section_is_refused_by_name(
    document: dict[str, Any], section: dict[str, Any], message: str
) -> None:
    """The schema refuses each document and the builder refuses it again naming the field; a
    maximum of 17 must not be read as an integer window, as the other sections' generic reading
    would."""
    changed = _with_market_section(document, section)
    assert _schema_errors(changed) != []
    with pytest.raises(ContractError, match=message):
        setup_definition_from_document(changed)


# The setup switch: one optional `gates` key whose one value names what gates stage 5 under
# design 07 "Stage 5, ranking and stage 6", the leader stage and the market, so a definition
# naming it carries the market section.


def _with_definition_keys(document: dict[str, Any], keys: dict[str, Any]) -> dict[str, Any]:
    """A copy with the given definition keys set and the hash recomputed (structural, as
    `_with_leader_section` does), so that only these keys can refuse the document."""
    changed: dict[str, Any] = json.loads(json.dumps(document))
    changed["definition"].update(keys)
    changed["definition_hash"] = sha256_hex(canonical_json_bytes(changed["definition"]))
    return changed


def test_the_gates_key_builds_beside_the_market_section_and_enters_the_hash(
    document: dict[str, Any],
) -> None:
    """A definition with the market section may name `gates` "leader_and_market", which is part
    of the hashed definition. Without the key `gates` is None: the market-only document under its
    own recomputed hash (the builder re-derives the hash from its canonical bytes, so a key it
    added would refuse it) and the shipped file under its pinned hash."""
    switched = _with_definition_keys(document, {"market": MARKET, "gates": "leader_and_market"})
    assert _schema_errors(switched) == []
    assert setup_definition_from_document(switched).gates is Gates.LEADER_AND_MARKET
    market_only = _with_market_section(document, MARKET)
    stale = json.loads(json.dumps(switched))
    stale["definition_hash"] = market_only["definition_hash"]
    with pytest.raises(ContractError, match="does not match the definition's canonical hash"):
        setup_definition_from_document(stale)
    assert setup_definition_from_document(market_only).gates is None
    shipped = setup_definition_from_document(document)
    assert (shipped.gates, shipped.definition_hash) == (None, DEFINITION_HASH)


@pytest.mark.parametrize(
    ("keys", "schema_errors", "message"),
    [
        pytest.param(
            {"gates": "leader_and_market"},
            ["'market' is a required property"],
            r"^gates 'leader_and_market' names the market as a gate of stage 5, but the "
            r"definition has no market section$",
            id="without-the-market-section",
        ),
        pytest.param(
            {"market": MARKET, "gates": "all_stages"},
            ["'all_stages' is not one of ['leader_and_market', 'move_and_base']"],
            r"^gates must be 'leader_and_market' or 'move_and_base', not 'all_stages'$",
            id="another-value",
        ),
        pytest.param(
            {"market": MARKET, "gates": True},
            [
                "True is not of type 'string'",
                "True is not one of ['leader_and_market', 'move_and_base']",
            ],
            r"^gates must be 'leader_and_market' or 'move_and_base', not True$",
            id="not-text",
        ),
    ],
)
def test_a_gates_key_without_the_market_section_or_of_another_value_is_refused_by_name(
    document: dict[str, Any], keys: dict[str, Any], schema_errors: list[str], message: str
) -> None:
    """`leader_and_market` names the market as a gate, so a definition naming it without a market
    section is refused, by the schema's `if`/`then` rule and by the builder naming the field; so
    is any value but the two forms, both named. The schema messages are the ones measured under
    the locked jsonschema 4.26.0."""
    changed = _with_definition_keys(document, keys)
    assert _schema_errors(changed) == schema_errors
    with pytest.raises(ContractError, match=message):
        setup_definition_from_document(changed)


# The optional context section: the windows of design 07's zero-weight context values, read by
# hand from its "Context (zero weight)" section (EMA9 and EMA21, RVOL50, ADR%20 and ATR%20, R60
# against the index, the largest return in 60 sessions, the proxy's up-volume share over 20). Only
# canonical-output-v2 rows carry the values, so the section requires the `gates` key.
CONTEXT: dict[str, Any] = {
    "ema_fast": 9,
    "ema_slow": 21,
    "relative_volume_window": 50,
    "adr_window": 20,
    "atr_window": 20,
    "return_window": 60,
    "jump_window": 60,
    "up_volume_window": 20,
}
GATED: dict[str, Any] = {"market": MARKET, "gates": "leader_and_market"}


def test_the_context_section_builds_beside_the_gates_key_and_enters_the_hash(
    document: dict[str, Any],
) -> None:
    """A definition with the gates key may carry a `context` section of eight integer windows,
    which is part of the hashed definition. Without it `context` is None: the gates-only document
    under its own recomputed hash and the shipped file under its pinned hash."""
    with_context = _with_definition_keys(document, {**GATED, "context": CONTEXT})
    assert _schema_errors(with_context) == []
    assert setup_definition_from_document(with_context).context == ContextRule(
        ema_fast=9,
        ema_slow=21,
        relative_volume_window=50,
        adr_window=20,
        atr_window=20,
        return_window=60,
        jump_window=60,
        up_volume_window=20,
    )
    gates_only = _with_definition_keys(document, GATED)
    stale = json.loads(json.dumps(with_context))
    stale["definition_hash"] = gates_only["definition_hash"]
    with pytest.raises(ContractError, match="does not match the definition's canonical hash"):
        setup_definition_from_document(stale)
    assert setup_definition_from_document(gates_only).context is None
    shipped = setup_definition_from_document(document)
    assert (shipped.context, shipped.definition_hash) == (None, DEFINITION_HASH)


def test_each_context_window_builds_into_its_own_field(document: dict[str, Any]) -> None:
    """CONTEXT repeats 20 and 60, so a window read into another field would pass the case above;
    eight distinct windows each land in the field of their own name."""
    distinct = {
        "ema_fast": 9,
        "ema_slow": 21,
        "relative_volume_window": 50,
        "adr_window": 10,
        "atr_window": 14,
        "return_window": 60,
        "jump_window": 30,
        "up_volume_window": 15,
    }
    built = setup_definition_from_document(
        _with_definition_keys(document, {**GATED, "context": distinct})
    )
    assert built.context == ContextRule(
        ema_fast=9,
        ema_slow=21,
        relative_volume_window=50,
        adr_window=10,
        atr_window=14,
        return_window=60,
        jump_window=30,
        up_volume_window=15,
    )


@pytest.mark.parametrize(
    ("keys", "schema_errors", "message"),
    [
        pytest.param(
            {"market": MARKET, "context": CONTEXT},
            ["'gates' is a dependency of 'context'"],
            r"^context names the windows of values only canonical-output-v2 rows carry, but the "
            r"definition has no gates key$",
            id="without-the-gates-key",
        ),
        pytest.param(
            {**GATED, "context": {k: v for k, v in CONTEXT.items() if k != "jump_window"}},
            ["'jump_window' is a required property"],
            r"^context has missing keys: jump_window$",
            id="missing-key",
        ),
        pytest.param(
            {**GATED, "context": {**CONTEXT, "extra": 1}},
            ["Additional properties are not allowed ('extra' was unexpected)"],
            r"^context has unknown keys: extra$",
            id="unknown-key",
        ),
        pytest.param(
            {**GATED, "context": {**CONTEXT, "ema_fast": 0}},
            ["0 is less than the minimum of 1"],
            r"^context\.ema_fast must be at least 1, not 0$",
            id="window-zero",
        ),
        pytest.param(
            {**GATED, "context": {**CONTEXT, "ema_slow": "21"}},
            ["'21' is not of type 'integer'"],
            r"^context\.ema_slow must be an integer",
            id="window-as-text",
        ),
        pytest.param(
            {**GATED, "context": {**CONTEXT, "ema_slow": 9}},
            [],
            r"^context\.ema_slow must be greater than context\.ema_fast "
            r"\(9 is not greater than 9\)$",
            id="equal-ema-windows",
        ),
    ],
)
def test_a_context_section_without_the_gates_key_or_malformed_is_refused_by_name(
    document: dict[str, Any], keys: dict[str, Any], schema_errors: list[str], message: str
) -> None:
    """The section without the gates key (the schema's `dependentRequired`), a missing or unknown
    key, a window of 0 or written as text, each refused by the schema and again by the builder
    naming the field. Equal EMA windows pass the schema, which cannot compare two keys, and the
    builder refuses them as it refuses the other fast and slow pairs (setups/README.md "a fast
    window is shorter than its slow window"): the two distance names would be one. The schema
    messages are the ones measured under the locked jsonschema 4.26.0 (worklog 2026-10-13)."""
    changed = _with_definition_keys(document, keys)
    assert _schema_errors(changed) == schema_errors
    with pytest.raises(ContractError, match=message):
        setup_definition_from_document(changed)


# The universe key: an optional `universe.index_ids`, a non-empty list of distinct index ids a
# binding to any of which makes a stock a universe member (design 07 "Universe"); without it the
# gate does not exist.


def _with_universe_key(document: dict[str, Any], key: str, value: object) -> dict[str, Any]:
    """A copy with `definition.universe.<key>` set and the hash recomputed, through
    `_with_definition_keys`, so that only the key can refuse the document."""
    universe = {**document["definition"]["universe"], key: value}
    return _with_definition_keys(document, {"universe": universe})


def test_the_universe_key_names_the_indexes_and_enters_the_hash(document: dict[str, Any]) -> None:
    """`universe.index_ids` ["IDX-NDX"] builds into `UniverseRule.index_ids`, adds no threshold
    and is part of the hashed definition; the shipped file has no key and builds with `index_ids`
    None under its pinned hash."""
    changed = _with_universe_key(document, "index_ids", ["IDX-NDX"])
    assert _schema_errors(changed) == []
    built = setup_definition_from_document(changed)
    shipped = setup_definition_from_document(document)
    assert built.universe.index_ids == ("IDX-NDX",)
    assert built.universe.thresholds() == shipped.universe.thresholds()
    stale = json.loads(json.dumps(changed))
    stale["definition_hash"] = DEFINITION_HASH
    with pytest.raises(ContractError, match="does not match the definition's canonical hash"):
        setup_definition_from_document(stale)
    assert (shipped.universe.index_ids, shipped.definition_hash) == (None, DEFINITION_HASH)


@pytest.mark.parametrize(
    ("index_ids", "message"),
    [
        pytest.param([], r"^universe\.index_ids must be a non-empty list of strings$", id="empty"),
        pytest.param(
            "IDX-NDX", r"^universe\.index_ids must be a non-empty list of strings$", id="a-text"
        ),
        pytest.param(
            ["IDX-NDX", "IDX-NDX"], r"^universe\.index_ids must not repeat a value$", id="repeated"
        ),
        pytest.param([""], r"^universe\.index_ids must be a non-empty string$", id="empty-id"),
    ],
)
def test_a_malformed_universe_key_is_refused_by_name(
    document: dict[str, Any], index_ids: object, message: str
) -> None:
    """The schema refuses each document and the builder refuses it again naming the key, as it
    does `instrument_types`; a misspelled key is an unknown key of the section."""
    changed = _with_universe_key(document, "index_ids", index_ids)
    assert _schema_errors(changed) != []
    with pytest.raises(ContractError, match=message):
        setup_definition_from_document(changed)
    misspelled = _with_universe_key(document, "index_id", ["IDX-NDX"])
    assert _schema_errors(misspelled) != []
    with pytest.raises(ContractError, match=r"^universe has unknown keys: index_id$"):
        setup_definition_from_document(misspelled)


# The optional sizing section: a nominal account of 100,000, half a percent of it risked per trade
# and at most a fifth of it in one position, as decimal text. No stage reads it; the hash covers it.
SIZING: dict[str, Any] = {
    "account_size": "100000",
    "risk_per_trade": "0.005",
    "max_position": "0.2",
}


def test_the_sizing_section_builds_into_its_rule_and_enters_the_hash(
    document: dict[str, Any],
) -> None:
    """A definition may carry `sizing`, three decimal texts read into `SizingRule`, part of the
    hashed definition; the shipped file has none and builds with `sizing` None under its pinned
    hash."""
    changed = _with_definition_keys(document, {"sizing": SIZING})
    assert _schema_errors(changed) == []
    built = setup_definition_from_document(changed)
    assert built.sizing == SizingRule(
        account_size=Decimal("100000"), risk_per_trade=Decimal("0.005"), max_position=Decimal("0.2")
    )
    stale = json.loads(json.dumps(changed))
    stale["definition_hash"] = DEFINITION_HASH
    with pytest.raises(ContractError, match="does not match the definition's canonical hash"):
        setup_definition_from_document(stale)
    shipped = setup_definition_from_document(document)
    assert (shipped.sizing, shipped.definition_hash) == (None, DEFINITION_HASH)


@pytest.mark.parametrize(
    ("section", "schema_refuses", "message"),
    [
        pytest.param(
            {"account_size": "100000", "risk_per_trade": "0.005"},
            True,
            r"^sizing has missing keys: max_position$",
            id="no-max-position",
        ),
        pytest.param(
            {**SIZING, "extra": "1"}, True, r"^sizing has unknown keys: extra$", id="unknown-key"
        ),
        pytest.param(
            {**SIZING, "account_size": 100000},
            True,
            r"^sizing\.account_size must be decimal text, never a JSON number; got 100000$",
            id="a-json-number",
        ),
        pytest.param(
            {**SIZING, "account_size": "0"},
            False,
            r"^sizing\.account_size must be above 0, not 0$",
            id="no-account",
        ),
        pytest.param(
            {**SIZING, "risk_per_trade": "0"},
            False,
            r"^sizing\.risk_per_trade must be above 0 and below 1, not 0$",
            id="no-risk",
        ),
        pytest.param(
            {**SIZING, "risk_per_trade": "1"},
            False,
            r"^sizing\.risk_per_trade must be above 0 and below 1, not 1$",
            id="the-whole-account-at-risk",
        ),
        pytest.param(
            {**SIZING, "max_position": "1"}, False, None, id="the-whole-account-in-one-position"
        ),
        pytest.param(
            {**SIZING, "max_position": "1.5"},
            False,
            r"^sizing\.max_position must be above 0 and at most 1, not 1\.5$",
            id="more-than-the-account",
        ),
    ],
)
def test_a_malformed_sizing_section_is_refused_by_name(
    document: dict[str, Any], section: dict[str, Any], schema_refuses: bool, message: str | None
) -> None:
    """The schema refuses a missing or unknown key and a JSON number; the builder refuses those
    and each value out of range, naming the field: an account above 0, a risk above 0 and below
    the whole account, a position above 0 and at most the whole account (1 builds)."""
    changed = _with_definition_keys(document, {"sizing": section})
    assert (_schema_errors(changed) != []) is schema_refuses
    if message is None:
        assert setup_definition_from_document(changed).sizing is not None
        return
    with pytest.raises(ContractError, match=message):
        setup_definition_from_document(changed)


def test_loader_rejects_a_file_outside_the_schema(tmp_path: Path) -> None:
    broken = tmp_path / "broken.json"
    broken.write_text('{"setup_id": "x"}', encoding="utf-8")
    with pytest.raises(SetupFileError, match="setup_version"):
        load_setup_file(broken, schema_dir=SCHEMA_DIR)


def test_loader_names_a_deeply_nested_file_instead_of_a_recursion_error(tmp_path: Path) -> None:
    # 100 000 nested arrays overflow the JSON decoder with a RecursionError, which is not a
    # ValueError; the loader names the file. On a fixed 1 MiB thread stack they overflow under
    # every process stack limit (conftest.in_a_small_stack).
    deep = tmp_path / "deep.json"
    deep.write_text("[" * 100_000 + "]" * 100_000, encoding="ascii")
    raised = in_a_small_stack(lambda: load_setup_file(deep, schema_dir=SCHEMA_DIR))
    assert isinstance(raised, SetupFileError)
    assert str(raised) == f"{deep}: the setup file is nested too deeply to be a setup definition"


def test_a_setup_schema_that_does_not_load_is_a_setup_file_error_naming_it_once(
    tmp_path: Path,
) -> None:
    """The loader's error becomes a SetupFileError carrying its message unchanged and caused by
    it; the schema's name occurring twice would mean a second prefix."""
    with pytest.raises(SetupFileError, match="setup.schema.json"):
        load_setup_file(SETUP_FILE, schema_dir=tmp_path)
    schema = tmp_path / "setup.schema.json"
    schema.write_text('{"type": 12}', encoding="utf-8")
    with pytest.raises(SetupFileError, match="setup.schema.json") as raised:
        load_setup_file(SETUP_FILE, schema_dir=tmp_path)
    assert isinstance(raised.value.__cause__, SchemaFileError)
    assert str(raised.value).count("setup.schema.json") == 1
    assert str(raised.value) == (
        f"{schema}: cannot load the JSON schema: $.type: 12 is not valid under any of the given "
        "schemas"
    )


# --- setups/leader_reclaim_v1.json, the main setup's file ----------------------------------------

LEADER_RECLAIM_SETUP = ROOT / "setups" / "leader_reclaim_v1.json"
# sha256sum of the hand-written canonical definition bytes (1111 bytes, worklog 2026-10-15)
LEADER_RECLAIM_DEFINITION_HASH = "f49d231ffdac36dca26930c39675b9e6ffd308988447137bb1f76ac3b0b2e4cf"
# sha256sum of setups/base_reclaim_v1.json itself: the file stays byte-identical
V1_FILE_SHA256 = "1c08062f2aeea8695d351538a27a202621a8974030b15c9840ed1d0ecde59e81"
# Each value of the definition with its source as the approval note writes it, by hand from
# design 07's Gates, Context and "kept, changed, dropped" tables: F<n> is Fuat's clause
# (docs/meetings/2026-10-07-fuat-answer.md), E an engine hypothesis; every context window is E,
# as design 07 ("Its windows are E") labels them.
LEADER_RECLAIM_SOURCES = (
    ("universe.instrument_types", "common_stock", "E"),
    ("universe.min_raw_close", "5", "F2"),
    ("universe.dollar_volume_window", "20", "E"),
    ("universe.min_median_dollar_volume", "0", "E"),
    ("universe.min_history_sessions", "250", "E"),
    ("universe.index_ids", "nasdaq-100", "F1"),
    ("sector.return_window", "20", "E"),
    ("sector.max_sectors", "3", "E"),
    ("sector.min_relative_strength", "0", "E"),
    ("sector.min_breadth_share", "0.55", "E"),
    ("sector.breadth_sma_window", "50", "E"),
    ("leader.return_window", "60", "E"),
    ("leader.count", "3", "F9"),
    ("leader.ema_window", "50", "F5, F10, F11"),
    ("consolidation.window", "20", "E"),
    ("consolidation.max_width", "0.12", "E"),
    ("consolidation.atr_fast", "5", "E"),
    ("consolidation.atr_slow", "20", "E"),
    ("consolidation.max_atr_ratio", "0.75", "E"),
    ("consolidation.volume_fast", "5", "E"),
    ("consolidation.volume_slow", "20", "E"),
    ("consolidation.max_volume_ratio", "0.8", "E"),
    ("accumulation.window", "20", "E"),
    ("accumulation.min_ratio", "0.55", "E"),
    ("setup.base_window", "20", "E"),
    ("setup.atr_window", "20", "E"),
    ("setup.epsilon_atr_multiple", "0.1", "E"),
    ("setup.max_pivot_distance", "0.03", "E"),
    ("ranking.max_rows", "33", "E"),
    ("market.index_ema_window", "50", "F4, F8, F11"),
    ("market.max_volatility_close", "17", "F8, F11"),
    ("gates", "leader_and_market", "F8"),
    ("context.ema_fast", "9", "E"),
    ("context.ema_slow", "21", "E"),
    ("context.relative_volume_window", "50", "E"),
    ("context.adr_window", "20", "E"),
    ("context.atr_window", "20", "E"),
    ("context.return_window", "60", "E"),
    ("context.jump_window", "60", "E"),
    ("context.up_volume_window", "20", "E"),
)
DECIMAL_TEXT = re.compile(r"(0|[1-9][0-9]*)(\.[0-9]{1,8})?")


@pytest.fixture(scope="module")
def leader_reclaim_document() -> dict[str, Any]:
    loaded: dict[str, Any] = json.loads(LEADER_RECLAIM_SETUP.read_text(encoding="utf-8"))
    return loaded


def test_the_shipped_v1_file_stays_byte_identical() -> None:
    assert hashlib.sha256(SETUP_FILE.read_bytes()).hexdigest() == V1_FILE_SHA256


def test_leader_reclaim_v1_loads_as_an_unapproved_hypothesis_under_its_hand_hash(
    leader_reclaim_document: dict[str, Any],
) -> None:
    """The file carries the `sha256sum` of the hand-written canonical definition, which the
    loader recomputes; it is a `hypothesis` with no approval, valid from v1's start."""
    assert _schema_errors(leader_reclaim_document) == []
    setup = load_setup_file(LEADER_RECLAIM_SETUP, schema_dir=SCHEMA_DIR)
    assert (setup.setup_id, setup.setup_version) == ("leader_reclaim", "v1")
    assert setup.definition_hash == LEADER_RECLAIM_DEFINITION_HASH
    assert leader_reclaim_document["definition_hash"] == LEADER_RECLAIM_DEFINITION_HASH
    assert (setup.status, setup.approved_by, setup.approved_at) == ("hypothesis", None, None)
    assert leader_reclaim_document["approval"]["approved_by"] is None
    assert (setup.valid_from, setup.valid_to) == (datetime(2025, 8, 15, tzinfo=UTC), None)


def test_leader_reclaim_v1_holds_the_issue_values(leader_reclaim_document: dict[str, Any]) -> None:
    """The values read into each rule: v1's universe with the $20M floor at 0, 250 sessions and
    the `nasdaq-100` index; the count form (3 leaders, EMA50); the market section (EMA50, 17); the
    gates key; stages 1, 3 and 4 and the pivot distance at v1's values as context references; 33
    rows; design 07's context windows."""
    setup = setup_definition_from_document(leader_reclaim_document)
    assert setup.universe == UniverseRule(
        instrument_types=("common_stock",),
        min_raw_close=Decimal("5"),
        dollar_volume_window=20,
        min_median_dollar_volume=Decimal("0"),
        min_history_sessions=250,
        index_ids=("nasdaq-100",),
    )
    assert setup.sector == SectorRule(
        return_window=20,
        max_sectors=3,
        min_relative_strength=Decimal("0"),
        min_breadth_share=Decimal("0.55"),
        breadth_sma_window=50,
    )
    assert setup.leader == LeaderCountRule(return_window=60, count=3, ema_window=50)
    assert setup.consolidation == ConsolidationRule(
        window=20,
        max_width=Decimal("0.12"),
        atr_fast=5,
        atr_slow=20,
        max_atr_ratio=Decimal("0.75"),
        volume_fast=5,
        volume_slow=20,
        max_volume_ratio=Decimal("0.8"),
    )
    assert setup.accumulation == AccumulationRule(window=20, min_ratio=Decimal("0.55"))
    assert setup.setup == SetupRule(
        base_window=20,
        atr_window=20,
        epsilon_atr_multiple=Decimal("0.1"),
        max_pivot_distance=Decimal("0.03"),
    )
    assert setup.ranking == RankingRule(max_rows=33)
    assert setup.market == MarketRule(index_ema_window=50, max_volatility_close=Decimal("17"))
    assert setup.gates is Gates.LEADER_AND_MARKET
    assert setup.context == ContextRule(
        ema_fast=9,
        ema_slow=21,
        relative_volume_window=50,
        adr_window=20,
        atr_window=20,
        return_window=60,
        jump_window=60,
        up_volume_window=20,
    )
    assert leader_reclaim_document["definition"]["price_bases"] == {
        "levels": "split_adjusted",
        "returns": "total_return",
        "dollar_volume": "raw",
    }


def test_the_approval_note_names_a_source_for_every_number(
    leader_reclaim_document: dict[str, Any],
) -> None:
    """Every number of the definition (an integer window or a decimal text) is in the hand list
    with the file's value, and the approval note writes each entry of it as
    `<key> <value> (<source>)`."""
    definition = leader_reclaim_document["definition"]
    numbers = {
        (f"{section}.{key}", str(value))
        for section, body in definition.items()
        if isinstance(body, dict)
        for key, value in body.items()
        if isinstance(value, int) or (isinstance(value, str) and DECIMAL_TEXT.fullmatch(value))
    }
    # the file's value, not only its key, must be the hand list's; the note then names it
    assert numbers <= {(path, value) for path, value, _ in LEADER_RECLAIM_SOURCES}
    note = leader_reclaim_document["approval"]["note"]
    for path, value, source in LEADER_RECLAIM_SOURCES:
        assert f"{path} {value} ({source})" in note, path


# --- setups/momentum_breakout_v1.json, design 08's method -----------------------------------------

MOMENTUM_BREAKOUT_SETUP = ROOT / "setups" / "momentum_breakout_v1.json"
# sha256sum of the hand-written canonical definition bytes (1113 bytes)
MOMENTUM_BREAKOUT_DEFINITION_HASH = (
    "ab6e0db1db21526071795c204550489c6fe75f68bb910c6824d0703932d73e2f"
)
# sha256sum of setups/leader_reclaim_v1.json itself: the file stays byte-identical
LEADER_RECLAIM_FILE_SHA256 = "afe1089e029b3f00c4b7fd2b717d5d5da644cc3ae215677068051079b9b077e9"
# Every key of the definition with its value and its source as the approval note writes them, by
# hand from design 08's rows and the setup's chosen values: H his rule (R<n> design 08's row, S2
# or S3 his page), O ours, "O inside H" a value of ours inside a range he states. A list is
# written with its items joined by ", ".
MOMENTUM_BREAKOUT_SOURCES = (
    ("universe.instrument_types", "common_stock", "O"),
    ("universe.min_raw_close", "5", "O"),
    ("universe.dollar_volume_window", "20", "O"),
    ("universe.min_median_dollar_volume", "0", "O"),
    ("universe.min_history_sessions", "250", "O"),
    ("universe.index_ids", "nasdaq-100", "O"),
    ("sector.return_window", "20", "O"),
    ("sector.max_sectors", "3", "O"),
    ("sector.min_relative_strength", "0", "O"),
    ("sector.min_breadth_share", "0.55", "O"),
    ("sector.breadth_sma_window", "50", "O"),
    ("sector.tie_breaker", "sector", "O"),
    ("leader.move_window", "60", "O inside H R2, S2"),
    ("leader.min_move", "0.30", "H R2, S2"),
    ("consolidation.window", "20", "O inside H R12, S2"),
    ("consolidation.max_width", "0.12", "O"),
    ("consolidation.atr_fast", "5", "O"),
    ("consolidation.atr_slow", "20", "O"),
    ("consolidation.max_atr_ratio", "0.75", "O"),
    ("consolidation.volume_fast", "5", "O"),
    ("consolidation.volume_slow", "20", "O"),
    ("consolidation.max_volume_ratio", "0.8", "O"),
    ("consolidation.higher_low_parts", "4", "O"),
    ("consolidation.trend_windows", "10, 20", "H R13, S2"),
    ("consolidation.trend_lag", "1", "O"),
    ("accumulation.window", "20", "O"),
    ("accumulation.min_ratio", "0.55", "O"),
    ("setup.base_window", "20", "O inside H R12, S2"),
    ("setup.atr_window", "20", "O"),
    ("setup.epsilon_atr_multiple", "0.1", "O"),
    ("setup.max_pivot_distance", "0.03", "O"),
    ("setup.adr_window", "20", "H R8, S3; R25, S2"),
    ("setup.sale_session", "3", "O inside H R26, R29, S2"),
    ("setup.sale_fraction", "0.5", "O inside H R26, R29, S2"),
    ("setup.trail_window", "10", "H R30, R31, S2"),
    ("ranking.max_rows", "20", "O"),
    ("ranking.tie_breaker", "instrument_id", "O"),
    ("ranking.return_window", "60", "O"),
    ("ranking.gain_rank_windows", "20, 60, 120", "O inside H R1, S2"),
    ("price_bases.levels", "split_adjusted", "O"),
    ("price_bases.returns", "total_return", "O"),
    ("price_bases.dollar_volume", "raw", "O"),
    ("gates", "move_and_base", "O"),
    ("sizing.account_size", "100000", "O"),
    ("sizing.risk_per_trade", "0.005", "O inside H R38, S2; R39, S3"),
    ("sizing.max_position", "0.2", "O inside H R35, R36, S2"),
)


@pytest.fixture(scope="module")
def momentum_breakout_document() -> dict[str, Any]:
    loaded: dict[str, Any] = json.loads(MOMENTUM_BREAKOUT_SETUP.read_text(encoding="utf-8"))
    return loaded


def test_the_shipped_leader_reclaim_file_stays_byte_identical() -> None:
    assert hashlib.sha256(LEADER_RECLAIM_SETUP.read_bytes()).hexdigest() == (
        LEADER_RECLAIM_FILE_SHA256
    )


def test_momentum_breakout_v1_loads_as_an_unapproved_hypothesis_under_its_hand_hash(
    momentum_breakout_document: dict[str, Any],
) -> None:
    """The file carries the `sha256sum` of the hand-written canonical definition, which the
    loader recomputes; it is a `hypothesis` with no approval, valid from v1's start, titled and
    described with its source and its disclaimers."""
    assert _schema_errors(momentum_breakout_document) == []
    setup = load_setup_file(MOMENTUM_BREAKOUT_SETUP, schema_dir=SCHEMA_DIR)
    assert (setup.setup_id, setup.setup_version) == ("momentum_breakout", "v1")
    assert setup.title == "Momentum breakout (Qullamaggie-style)"
    assert setup.definition_hash == MOMENTUM_BREAKOUT_DEFINITION_HASH
    assert momentum_breakout_document["definition_hash"] == MOMENTUM_BREAKOUT_DEFINITION_HASH
    assert (setup.status, setup.approved_by, setup.approved_at) == ("hypothesis", None, None)
    assert (setup.valid_from, setup.valid_to) == (datetime(2025, 8, 15, tzinfo=UTC), None)
    description = momentum_breakout_document["description"]
    for words in ("qullamaggie.com", "unverified", "no guarantee of profit"):
        assert words in description, words


def test_momentum_breakout_v1_holds_its_numbers(
    momentum_breakout_document: dict[str, Any],
) -> None:
    """The values read into each rule: leader_reclaim_v1's universe, sector, accumulation and
    stage-5 context references; the move of 0.30 over 60 sessions; the base of 20 at most 0.12
    wide, ATR5 over ATR20 at most 0.75, in 4 parts, above the rising 10- and 20-session averages;
    the ADR over 20, half sold at the third session's close, the trail on 10; 20 rows by the
    60-session return, gain ranks over 20, 60 and 120; the sizing section."""
    setup = setup_definition_from_document(momentum_breakout_document)
    assert setup.universe == UniverseRule(
        instrument_types=("common_stock",),
        min_raw_close=Decimal("5"),
        dollar_volume_window=20,
        min_median_dollar_volume=Decimal("0"),
        min_history_sessions=250,
        index_ids=("nasdaq-100",),
    )
    assert setup.sector == SectorRule(
        return_window=20,
        max_sectors=3,
        min_relative_strength=Decimal("0"),
        min_breadth_share=Decimal("0.55"),
        breadth_sma_window=50,
    )
    assert setup.leader == MoveRule(move_window=60, min_move=Decimal("0.30"))
    assert setup.consolidation == ConsolidationRule(
        window=20,
        max_width=Decimal("0.12"),
        atr_fast=5,
        atr_slow=20,
        max_atr_ratio=Decimal("0.75"),
        volume_fast=5,
        volume_slow=20,
        max_volume_ratio=Decimal("0.8"),
        higher_low_parts=4,
        trend_windows=(10, 20),
        trend_lag=1,
    )
    assert setup.accumulation == AccumulationRule(window=20, min_ratio=Decimal("0.55"))
    assert setup.setup == SetupRule(
        base_window=20,
        atr_window=20,
        epsilon_atr_multiple=Decimal("0.1"),
        max_pivot_distance=Decimal("0.03"),
        adr_window=20,
        sale_session=3,
        sale_fraction=Decimal("0.5"),
        trail_window=10,
    )
    assert setup.ranking == RankingRule(
        max_rows=20, return_window=60, gain_rank_windows=(20, 60, 120)
    )
    assert (setup.market, setup.context, setup.gates) == (None, None, Gates.MOVE_AND_BASE)
    assert setup.sizing == SizingRule(
        account_size=Decimal("100000"), risk_per_trade=Decimal("0.005"), max_position=Decimal("0.2")
    )


def _leaves(definition: dict[str, Any]) -> set[tuple[str, str]]:
    """Every key of the definition as (path, value text), a list's items joined by ", "."""

    def text(value: object) -> str:
        return ", ".join(str(item) for item in value) if isinstance(value, list) else str(value)

    return {
        (f"{section}.{key}", text(value))
        for section, body in definition.items()
        if isinstance(body, dict)
        for key, value in body.items()
    } | {(section, body) for section, body in definition.items() if isinstance(body, str)}


def test_the_momentum_breakout_note_names_a_source_for_every_key(
    momentum_breakout_document: dict[str, Any],
) -> None:
    """Every key of the definition, with the file's value, is in the hand list, and the approval
    note writes each entry of it as `<key> <value> (<source>)`."""
    leaves = _leaves(momentum_breakout_document["definition"])
    assert leaves == {(path, value) for path, value, _ in MOMENTUM_BREAKOUT_SOURCES}
    note = momentum_breakout_document["approval"]["note"]
    for path, value, source in MOMENTUM_BREAKOUT_SOURCES:
        assert f"{path} {value} ({source})" in note, path


@pytest.mark.parametrize(
    ("change", "schema_error"),
    [
        pytest.param(
            lambda definition: definition["leader"].pop("min_move"),
            "'min_move' is a required property",
            id="a-required-key-removed",
        ),
        pytest.param(
            lambda definition: definition["sizing"].update(extra="1"),
            "Additional properties are not allowed ('extra' was unexpected)",
            id="an-unknown-key",
        ),
    ],
)
def test_the_schema_refuses_the_momentum_breakout_file_changed_in_shape(
    momentum_breakout_document: dict[str, Any], change: Any, schema_error: str
) -> None:
    changed = json.loads(json.dumps(momentum_breakout_document))
    change(changed["definition"])
    assert schema_error in _schema_errors(changed)


def test_one_changed_sizing_number_is_another_definition(
    momentum_breakout_document: dict[str, Any],
) -> None:
    """Risking 0.3% instead of 0.5% changes the canonical hash, so the file's recorded hash
    refuses it: the sizing numbers are stamped on every run through the definition hash."""
    changed = json.loads(json.dumps(momentum_breakout_document))
    changed["definition"]["sizing"]["risk_per_trade"] = "0.003"
    assert sha256_hex(canonical_json_bytes(changed["definition"])) != (
        MOMENTUM_BREAKOUT_DEFINITION_HASH
    )
    with pytest.raises(ContractError, match="does not match the definition's canonical hash"):
        setup_definition_from_document(changed)


def test_every_shipped_setup_and_fixture_dataset_is_a_scaffold_payload() -> None:
    """`make config-check` validates only the files `scripts/check_scaffold.py` names, so each
    setup file, each fixture manifest and each fixture claim is named there under its schema."""
    spec = importlib.util.spec_from_file_location(
        "check_scaffold", ROOT / "scripts" / "check_scaffold.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    named = set(module.PAYLOAD_PATHS)
    shipped = {
        *((f"setups/{path.name}", "setup.schema.json") for path in ROOT.glob("setups/*.json")),
        *(
            (str(path.relative_to(ROOT)), "dataset-manifest.schema.json")
            for path in ROOT.glob("fixtures/*/manifest.json")
        ),
        *(
            (str(path.relative_to(ROOT)), "extraction.schema.json")
            for path in ROOT.glob("fixtures/*/text/*.claim.json")
        ),
    }
    assert ("setups/momentum_breakout_v1.json", "setup.schema.json") in shipped
    assert ("fixtures/momentum_breakout/manifest.json", "dataset-manifest.schema.json") in shipped
    assert shipped <= named
