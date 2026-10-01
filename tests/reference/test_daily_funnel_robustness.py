"""Independent references for the #10 review follow-up: the daily funnel under data the fixture
never exercises (missing benchmark, one missing historical bar, two splits, non-integer split
ratios, a second feed, equal windows, malformed session rows, a sector without proxy) and
the single-rounding rule for derived values.

Every expected value is hand arithmetic recorded in the 2026-09-11 worklog (#10). The fixture
is read through the ingestion parsers; nothing is derived from the engine under test.
"""

import json
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import pytest
from test_daily_funnel import (
    AS_OF,
    ROOT,
    RUN,
    SPLIT_SESSIONS,
    _counts,
    _evaluation,
    _inputs,
    _split,
    _split_bar,
    _value,
)

from swing.calculation.contracts import (
    ContractError,
    bar_content_hash,
    canonical_json_bytes,
    make_bar_key,
    make_bar_revision,
    sha256_hex,
)
from swing.calculation.funnel import (
    DailyInputs,
    SplitCheck,
    candidate_snapshot_document,
    candidate_snapshot_hash,
    corporate_action_status,
    evaluate_daily,
)
from swing.calculation.numeric import MarketDecimalText, canonical_numeric_text
from swing.calculation.reasons import ReasonCode, Stage, StageStatus
from swing.calculation.series import select_daily_bars
from swing.calculation.setup import SetupDefinition, setup_definition_from_document
from swing.calculation.types import (
    BarRevision,
    CorporateActionRevision,
    PriceBasis,
    QualityStatus,
    SessionWindow,
    Timeframe,
)
from swing.infrastructure.setups import load_setup_file
from swing.ingestion.market_data import BarFileError, parse_session_file

KNOWN = datetime(2026, 3, 10, 21, 0, tzinfo=UTC)
SPLIT_AS_OF = datetime(2026, 3, 21, 20, 5, tzinfo=UTC)


@pytest.fixture(scope="module")
def setup() -> SetupDefinition:
    return load_setup_file(ROOT / "setups" / "base_reclaim_v1.json", schema_dir=ROOT / "schemas")


@pytest.fixture(scope="module")
def inputs() -> DailyInputs:
    return _inputs()


# --- missing data never aborts the run ----------------------------------------------------


def test_a_missing_benchmark_makes_stage_1_and_5_unknown_for_every_member(
    inputs: DailyInputs, setup: SetupDefinition
) -> None:
    snapshot = evaluate_daily(
        replace(inputs, benchmark_instrument_id="NOPE"), setup, as_of=AS_OF, run=RUN
    )
    assert all(s.status is StageStatus.UNKNOWN for s in snapshot.sectors)
    assert {s.reason_code for s in snapshot.sectors} == {ReasonCode.BENCHMARK_MISSING}
    a1_sector = _evaluation(snapshot, Stage.SECTOR, "SYN-A1")
    assert a1_sector.status is StageStatus.UNKNOWN
    assert a1_sector.reason_code is ReasonCode.BENCHMARK_MISSING
    assert "sector_relative_strength_20" in a1_sector.missing
    a1_setup = _evaluation(snapshot, Stage.SETUP, "SYN-A1")
    assert a1_setup.status is StageStatus.UNKNOWN
    assert a1_setup.reason_code is ReasonCode.PRIOR_STAGE_UNKNOWN
    assert a1_setup.missing == ("prior_stages",)
    assert _value(a1_setup, "pivot") == "100.00000000"  # own values are still computed
    assert snapshot.watchlist == ()
    assert _counts(snapshot, Stage.SECTOR) == (0, 0, 9)
    assert _counts(snapshot, Stage.SETUP) == (0, 7, 2)  # A1 and A2 unknown, the rest failed


def test_one_missing_historical_bar_leaves_the_cut_band_unknown(
    inputs: DailyInputs, setup: SetupDefinition
) -> None:
    # Remove SYN-A2's total_return bar 30 sessions before the cutoff: its R60 window has a gap,
    # so its relative return is unknown; nine members, count 2, one unknown -> position 1 is a
    # leader, position 2 (SYN-A4) cannot be decided, positions 3.. are below the cut.
    target = inputs.sessions[259 - 30].open_at
    bars = tuple(
        b
        for b in inputs.bars
        if not (
            b.key.instrument_id == "SYN-A2"
            and b.key.price_basis is PriceBasis.TOTAL_RETURN
            and b.key.interval_start == target
        )
    )
    snapshot = evaluate_daily(replace(inputs, bars=bars), setup, as_of=AS_OF, run=RUN)
    a2 = _evaluation(snapshot, Stage.LEADER, "SYN-A2")
    assert a2.status is StageStatus.UNKNOWN and a2.reason_code is ReasonCode.BARS_MISSING
    assert "relative_return_60" in a2.missing
    a4 = _evaluation(snapshot, Stage.LEADER, "SYN-A4")
    assert a4.status is StageStatus.UNKNOWN and a4.reason_code is ReasonCode.LEADER_CUT_UNKNOWN
    assert a4.missing == ("leader_status",)
    assert _value(a4, "leader_rank") == "2.00000000"
    a1 = _evaluation(snapshot, Stage.LEADER, "SYN-A1")
    assert a1.status is StageStatus.PASS
    assert _evaluation(snapshot, Stage.LEADER, "SYN-A6").status is StageStatus.FAIL
    assert _counts(snapshot, Stage.LEADER) == (1, 6, 2)
    assert [r.instrument_id for r in snapshot.watchlist] == ["SYN-A1"]
    a2_setup = _evaluation(snapshot, Stage.SETUP, "SYN-A2")
    assert a2_setup.status is StageStatus.UNKNOWN
    assert a2_setup.reason_code is ReasonCode.PRIOR_STAGE_UNKNOWN


def test_a_sector_an_unknown_sector_could_outrank_leaves_its_members_unknown_at_the_cut(
    inputs: DailyInputs, setup: SetupDefinition
) -> None:
    """Case G of issue #19 (ADR "Pre-feed decision round", Sector cut). Three sectors whose
    proxies have no bars are UNKNOWN `sector_proxy_missing` with an unknown RS20, so each could
    outrank SYN-A at position 1: 1 + 3 = 4 > 3 leaves SYN-A's cut undecided, and with it stage
    1 of every SYN-A member, which names the selection as missing while its sector values are
    known; stage 5 inherits the unknown and no setup is frozen. With two such sectors
    1 + 2 = 3 keeps SYN-A selected at rank 1."""
    absent = {"SYN-C": "NONE-C", "SYN-D": "NONE-D", "SYN-E": "NONE-E"}
    snapshot = evaluate_daily(
        replace(inputs, sector_proxies={**inputs.sector_proxies, **absent}),
        setup,
        as_of=AS_OF,
        run=RUN,
    )
    by_sector = {s.sector: s for s in snapshot.sectors}
    a = by_sector["SYN-A"]
    assert (a.status, a.reason_code, a.selected, a.selection_rank) == (
        StageStatus.UNKNOWN,
        ReasonCode.SECTOR_CUT_UNKNOWN,
        False,
        None,
    )
    # RS20 = 2.00 / 73.90 - 4.00 / 447.80 and breadth 8 of 9, as on the unchanged fixture
    assert a.relative_strength is not None
    assert canonical_numeric_text(a.relative_strength) == "0.01813104"
    assert a.breadth is not None and canonical_numeric_text(a.breadth) == "0.88888889"
    for sector in absent:
        assert (by_sector[sector].status, by_sector[sector].reason_code) == (
            StageStatus.UNKNOWN,
            ReasonCode.SECTOR_PROXY_MISSING,
        ), sector
    assert by_sector["SYN-B"].reason_code is ReasonCode.SECTOR_RS_NOT_POSITIVE
    a1_sector = _evaluation(snapshot, Stage.SECTOR, "SYN-A1")
    assert (a1_sector.status, a1_sector.reason_code) == (
        StageStatus.UNKNOWN,
        ReasonCode.SECTOR_CUT_UNKNOWN,
    )
    assert a1_sector.missing == ("sector_selection",)
    assert _value(a1_sector, "sector_relative_strength_20") == "0.01813104"
    assert _value(a1_sector, "sector_breadth_50") == "0.88888889"
    assert _counts(snapshot, Stage.SECTOR) == (0, 0, 9)
    a1_setup = _evaluation(snapshot, Stage.SETUP, "SYN-A1")
    assert (a1_setup.status, a1_setup.reason_code) == (
        StageStatus.UNKNOWN,
        ReasonCode.PRIOR_STAGE_UNKNOWN,
    )
    assert a1_setup.missing == ("prior_stages",)
    assert _counts(snapshot, Stage.SETUP) == (0, 7, 2)  # A1 and A2 unknown, the rest failed
    assert snapshot.watchlist == ()
    two = evaluate_daily(
        replace(inputs, sector_proxies={**inputs.sector_proxies, **dict(list(absent.items())[:2])}),
        setup,
        as_of=AS_OF,
        run=RUN,
    )
    a_two = next(s for s in two.sectors if s.sector == "SYN-A")
    assert (a_two.status, a_two.selected, a_two.selection_rank) == (StageStatus.PASS, True, 1)
    assert _evaluation(two, Stage.SECTOR, "SYN-A1").status is StageStatus.PASS
    assert [r.instrument_id for r in two.watchlist] == ["SYN-A1", "SYN-A2"]


# --- check order in the universe (issue #22) ----------------------------------------------


def test_an_excluded_instrument_type_is_reported_before_the_price(
    inputs: DailyInputs, setup: SetupDefinition
) -> None:
    # A pin of ADR "Status precedence" ("the first failing check in the stage's fixed order";
    # issue #22): current behaviour, green from the start, no red phase claimed. SYN-B1 typed
    # as an ETF: its raw close 2.40 + 0.01 x 259 = 4.99 < 5 fails the price check on its own
    # (pinned in test_universe_values_and_reasons), while its median dollar volume 48,950,000
    # and its 260 sessions pass; the type is checked first. SYN-B1 already FAILs on the
    # fixture, so the universe counts stay (9, 5, 1).
    instruments = tuple(
        replace(i, instrument_type="etf") if i.instrument_id == "SYN-B1" else i
        for i in inputs.instruments
    )
    snapshot = evaluate_daily(replace(inputs, instruments=instruments), setup, as_of=AS_OF, run=RUN)
    b1 = _evaluation(snapshot, Stage.UNIVERSE, "SYN-B1")
    assert (b1.status, b1.reason_code) == (
        StageStatus.FAIL,
        ReasonCode.UNIVERSE_INSTRUMENT_TYPE_EXCLUDED,
    )
    assert _value(b1, "raw_close") == "4.99000000"
    assert _counts(snapshot, Stage.UNIVERSE) == (9, 5, 1)


# --- split resolution --------------------------------------------------------------------


def _split_check(
    actions: list[CorporateActionRevision] | None,
    raw: list[BarRevision | None],
    adjusted: list[BarRevision | None],
) -> SplitCheck:
    return corporate_action_status(
        actions,
        instrument_id="SPLIT",
        as_of=SPLIT_AS_OF,
        sessions=SPLIT_SESSIONS,
        cutoff_index=5,
        next_session_date=date(2026, 3, 23),
        raw=raw,
        adjusted=adjusted,
    )


def _check(
    actions: list[CorporateActionRevision] | None,
    raw: list[BarRevision | None],
    adjusted: list[BarRevision | None],
) -> tuple[StageStatus, ReasonCode | None]:
    result = _split_check(actions, raw, adjusted)
    return result.status, result.reason_code


def _bars(closes: tuple[str, ...], basis: PriceBasis) -> list[BarRevision | None]:
    return [_split_bar(i, c, basis) for i, c in enumerate(closes)]


def test_two_consistent_splits_are_resolved() -> None:
    # 2:1 on session index 2 and 2:1 on session index 4; the adjusted series carries both:
    # raw 40 = 10 x 4 before both, raw 22 = 11 x 2 between, raw 12 = 12 after both.
    adjusted = _bars(("10", "10", "11", "11", "12", "12"), PriceBasis.SPLIT_ADJUSTED)
    raw = _bars(("40", "40", "22", "22", "12", "12"), PriceBasis.RAW)
    splits = [_split(date(2026, 3, 18), KNOWN), _split(date(2026, 3, 20), KNOWN)]
    assert _check(splits, raw, adjusted) == (StageStatus.PASS, None)
    # the same raw series against an unadjusted series is still unresolved
    unadjusted = _bars(("40", "40", "22", "22", "12", "12"), PriceBasis.SPLIT_ADJUSTED)
    assert _check(splits, raw, unadjusted) == (StageStatus.FAIL, ReasonCode.SPLIT_UNRESOLVED)


def test_a_three_for_two_split_with_eight_decimal_adjusted_closes_is_resolved() -> None:
    # raw 100 before, adjusted 100 x 2 / 3 = 66.66666667 (eight decimals): 100 x 2 = 200 and
    # 66.66666667 x 3 = 200.00000001 differ by one adjusted quantum times the new-share count.
    adjusted = _bars(
        ("66.66666667", "66.66666667", "70", "70", "70", "70"), PriceBasis.SPLIT_ADJUSTED
    )
    raw = _bars(("100", "100", "70", "70", "70", "70"), PriceBasis.RAW)
    split = replace(_split(date(2026, 3, 18), KNOWN), ratio_numerator=3, ratio_denominator=2)
    assert _check([split], raw, adjusted) == (StageStatus.PASS, None)


def test_a_cents_rounded_adjusted_close_is_resolved_and_a_wrong_one_is_not() -> None:
    # 2:1 with raw 74.91: the provider's adjusted close is 37.46 (rounded to a cent);
    # 74.91 x 1 and 37.46 x 2 = 74.92 differ by one cent x 2 = within the tolerance.
    raw = _bars(("74.91", "74.91", "37.50", "37.50", "37.50", "37.50"), PriceBasis.RAW)
    adjusted = _bars(
        ("37.46", "37.46", "37.50", "37.50", "37.50", "37.50"), PriceBasis.SPLIT_ADJUSTED
    )
    assert _check([_split(date(2026, 3, 18), KNOWN)], raw, adjusted) == (StageStatus.PASS, None)
    wrong = _bars(("37.60", "37.60", "37.50", "37.50", "37.50", "37.50"), PriceBasis.SPLIT_ADJUSTED)
    assert _check([_split(date(2026, 3, 18), KNOWN)], raw, wrong) == (
        StageStatus.FAIL,
        ReasonCode.SPLIT_UNRESOLVED,
    )


def test_a_split_before_the_session_list_does_not_gate() -> None:
    adjusted = _bars(("10", "10", "11", "11", "12", "12"), PriceBasis.SPLIT_ADJUSTED)
    raw = _bars(("10", "10", "11", "11", "12", "12"), PriceBasis.RAW)
    result = corporate_action_status(
        [_split(date(2026, 3, 1), KNOWN)],
        instrument_id="SPLIT",
        as_of=SPLIT_AS_OF,
        sessions=SPLIT_SESSIONS,
        cutoff_index=5,
        next_session_date=date(2026, 3, 23),
        raw=raw,
        adjusted=adjusted,
    )
    assert (result.status, result.reason_code) == (StageStatus.PASS, None)
    assert (result.checked, result.before_window) == (0, 1)


# --- split edges: a value exactly on each comparison, and its nearest neighbour ---------------
# The six hand sessions are 2026-03-16 .. 2026-03-21 (index 0 .. 5, the cutoff session), the
# next session is 2026-03-23 and the cutoff is SPLIT_AS_OF. An integer close has quantum 1.

UNADJUSTED = ("10", "10", "11", "11", "12", "12")


def test_a_split_known_exactly_at_the_cutoff_is_seen() -> None:
    """Edge `known_at == as_of`. The `corporate_action_status` docstring checks "every split
    known at `as_of`", ADR "Split status" starts "A split known at `as_of`", and the root
    CLAUDE.md forbids only "data learned after the run's `as_of`"."""
    # 2:1 effective on session index 2 over a series nobody adjusted: at index 1
    # |10 x 1 - 10 x 2| = 10 > 1 x 2, so the split is unresolved whenever it is seen.
    raw = _bars(UNADJUSTED, PriceBasis.RAW)
    adjusted = _bars(UNADJUSTED, PriceBasis.SPLIT_ADJUSTED)
    at_the_cutoff = _split(date(2026, 3, 18), SPLIT_AS_OF)
    assert _split_check([at_the_cutoff], raw, adjusted) == SplitCheck(
        StageStatus.FAIL, ReasonCode.SPLIT_UNRESOLVED, 1, 0
    )
    # one microsecond later it is learned after the cutoff: not visible, nothing is checked
    after = _split(date(2026, 3, 18), SPLIT_AS_OF + timedelta(microseconds=1))
    assert _split_check([after], raw, adjusted) == SplitCheck(StageStatus.PASS, None, 0, 0)


def test_a_split_effective_on_the_cutoff_session_is_checked_and_not_pending() -> None:
    """Edge `effective_date == cutoff session date`. ADR "Split status": a split "with an
    effective date on or before the cutoff session is resolved when" the closes agree,
    "otherwise stage 5 is FAIL `split_unresolved`"; only one "effective after the cutoff but on
    or before the next session is FAIL `split_pending`"."""
    # 2:1 effective on 2026-03-21 (index 5): at index 4 raw 24 x 1 = adjusted 12 x 2, at index 5
    # no later split is left, 12 = 12.
    split = _split(date(2026, 3, 21), KNOWN)
    adjusted = _bars(("10", "10", "11", "11", "12", "12"), PriceBasis.SPLIT_ADJUSTED)
    raw = _bars(("20", "20", "22", "22", "24", "12"), PriceBasis.RAW)
    assert _split_check([split], raw, adjusted) == SplitCheck(StageStatus.PASS, None, 1, 0)
    # the same split over the unadjusted series: at index 4 |12 x 1 - 12 x 2| = 12 > 1 x 2
    unadjusted = _bars(UNADJUSTED, PriceBasis.RAW)
    assert _split_check([split], unadjusted, adjusted) == SplitCheck(
        StageStatus.FAIL, ReasonCode.SPLIT_UNRESOLVED, 1, 0
    )
    # 2026-03-22 is after the cutoff session and before the next one: pending, no bar checked
    day_after = _split(date(2026, 3, 22), KNOWN)
    assert _split_check([day_after], raw, adjusted) == SplitCheck(
        StageStatus.FAIL, ReasonCode.SPLIT_PENDING, 0, 0
    )


def test_a_split_effective_on_the_first_listed_session_needs_no_bar() -> None:
    """Edge `effective_date == first listed session date`. Docstring and ADR #10 "Split
    resolution": "A split effective on or before the first listed session needs no bar" ("the
    whole list is already in its unit") and is counted in `before_window`."""
    # 2:1 effective on 2026-03-16 (index 0): every listed close is already in the new unit, so
    # raw equals adjusted on all six sessions and no session before the split is listed.
    adjusted = _bars(UNADJUSTED, PriceBasis.SPLIT_ADJUSTED)
    raw = _bars(UNADJUSTED, PriceBasis.RAW)
    on_the_first = _split(date(2026, 3, 16), KNOWN)
    assert _split_check([on_the_first], raw, adjusted) == SplitCheck(StageStatus.PASS, None, 0, 1)
    # effective one session later (index 1) the first session is before it and is checked:
    # raw 20 x 1 = adjusted 10 x 2 resolves it, the unadjusted 10 does not (|10 - 20| = 10 > 2)
    on_the_second = _split(date(2026, 3, 17), KNOWN)
    raw_before = _bars(("20", "10", "11", "11", "12", "12"), PriceBasis.RAW)
    assert _split_check([on_the_second], raw_before, adjusted) == SplitCheck(
        StageStatus.PASS, None, 1, 0
    )
    assert _split_check([on_the_second], raw, adjusted) == SplitCheck(
        StageStatus.FAIL, ReasonCode.SPLIT_UNRESOLVED, 1, 0
    )


@pytest.mark.parametrize(
    ("raw_close", "expected"),
    [
        # |74.90 - 74.92| = 0.02 and |74.94 - 74.92| = 0.02: equal to the tolerance, resolved
        ("74.90", (StageStatus.PASS, None)),
        ("74.94", (StageStatus.PASS, None)),
        # |74.89 - 74.92| = 0.03 and |74.95 - 74.92| = 0.03: one cent beyond it, unresolved
        ("74.89", (StageStatus.FAIL, ReasonCode.SPLIT_UNRESOLVED)),
        ("74.95", (StageStatus.FAIL, ReasonCode.SPLIT_UNRESOLVED)),
    ],
    ids=["equal-below", "equal-above", "beyond-below", "beyond-above"],
)
def test_a_difference_equal_to_the_tolerance_is_resolved(
    raw_close: str, expected: tuple[StageStatus, ReasonCode | None]
) -> None:
    """Edge `difference == quantum(adjusted) x new`. Docstring and ADR #10 "Split resolution":
    `|raw × Π old − adjusted × Π new| ≤ quantum(adjusted) × Π new`."""
    # 2:1 effective on session index 2, adjusted close 37.46 before it: quantum 0.01, new 2,
    # old 1, so adjusted x new = 74.92 and the tolerance is 0.01 x 2 = 0.02. At the effective
    # session 37.50 = 37.50.
    adjusted = _bars(
        ("37.46", "37.46", "37.50", "37.50", "37.50", "37.50"), PriceBasis.SPLIT_ADJUSTED
    )
    raw = _bars((raw_close, raw_close, "37.50", "37.50", "37.50", "37.50"), PriceBasis.RAW)
    assert _check([_split(date(2026, 3, 18), KNOWN)], raw, adjusted) == expected


def test_the_fixture_split_stage_reports_the_split_counts(
    inputs: DailyInputs, setup: SetupDefinition
) -> None:
    snapshot = evaluate_daily(inputs, setup, as_of=AS_OF, run=RUN)
    a6 = _evaluation(snapshot, Stage.SETUP, "SYN-A6")
    assert _value(a6, "split_resolved") == "1.00000000"
    assert _value(a6, "splits_checked") == "1.00000000"
    assert _value(a6, "splits_before_window") == "0.00000000"


# --- one feed per run ---------------------------------------------------------------------


def _foreign_bar(base: BarRevision, close: str, feed: str) -> BarRevision:
    key = make_bar_key(
        instrument_id=base.key.instrument_id,
        feed=feed,
        timeframe=Timeframe.DAY,
        interval_start=base.key.interval_start,
        price_basis=base.key.price_basis,
    )
    return make_bar_revision(
        key,
        interval_end=base.interval_end,
        open_text=MarketDecimalText(close),
        high_text=MarketDecimalText(close),
        low_text=MarketDecimalText(close),
        close_text=MarketDecimalText(close),
        volume_text=MarketDecimalText("1"),
        is_closed=True,
        quality_status=QualityStatus.OK,
        provider_available_at=None,
        received_at=base.received_at,
        ready_at=base.ready_at + timedelta(minutes=1),
        raw_object_hash="0" * 64,
    )


def test_select_daily_bars_keeps_only_the_named_feed() -> None:
    base = _split_bar(0, "10", PriceBasis.RAW)
    other = _foreign_bar(base, "15", "other")
    selected = select_daily_bars(
        [base, other], as_of=other.ready_at + timedelta(hours=1), feed="hand"
    )
    assert [str(v.close) for v in selected[("SPLIT", PriceBasis.RAW)].values()] == ["10"]
    assert select_daily_bars([base, other], as_of=other.ready_at, feed="none") == {}


def test_a_second_feed_never_changes_the_evaluation(
    inputs: DailyInputs, setup: SetupDefinition
) -> None:
    assert inputs.feed == "fixture"
    baseline = evaluate_daily(inputs, setup, as_of=AS_OF, run=RUN)
    cutoff_bar = next(
        b
        for b in inputs.bars
        if b.key.instrument_id == "SYN-A1"
        and b.key.price_basis is PriceBasis.RAW
        and b.key.interval_start == inputs.sessions[259].open_at
    )
    foreign = _foreign_bar(cutoff_bar, "1.00", "provider")  # would fail the $5 rule
    mixed = evaluate_daily(
        replace(inputs, bars=inputs.bars + (foreign,)), setup, as_of=AS_OF, run=RUN
    )
    assert candidate_snapshot_document(mixed) == candidate_snapshot_document(baseline)
    assert candidate_snapshot_hash(mixed) == candidate_snapshot_hash(baseline)


# --- setup definition cross-checks ------------------------------------------------------------


@pytest.mark.parametrize(
    ("section", "fast", "slow", "message"),
    [
        ("leader", "sma_fast", "sma_slow", "sma_slow"),
        ("consolidation", "atr_fast", "atr_slow", "atr_slow"),
        ("consolidation", "volume_fast", "volume_slow", "volume_slow"),
    ],
)
def test_equal_or_inverted_windows_are_rejected(
    section: str, fast: str, slow: str, message: str
) -> None:
    document = json.loads((ROOT / "setups" / "base_reclaim_v1.json").read_text(encoding="utf-8"))
    for value in (document["definition"][section][fast], document["definition"][section][fast] - 1):
        changed = json.loads(json.dumps(document))
        changed["definition"][section][slow] = value
        changed["definition_hash"] = sha256_hex(canonical_json_bytes(changed["definition"]))
        with pytest.raises(ContractError, match=message):
            setup_definition_from_document(changed)


# --- session file rejections ----------------------------------------------------------------


HEADER = b"session_date,session_kind,open_at,close_at,utc_offset\n"


def test_a_holiday_row_with_bounds_is_rejected() -> None:
    data = HEADER + b"2026-01-01,holiday,2026-01-01T14:30:00Z,2026-01-01T21:00:00Z,-05:00\n"
    with pytest.raises(BarFileError, match="row 2.*holiday"):
        parse_session_file(data)


def test_a_holiday_row_without_bounds_is_skipped() -> None:
    data = (
        HEADER
        + b"2026-01-01,holiday,,,-05:00\n"
        + b"2026-01-02,regular,2026-01-02T14:30:00Z,2026-01-02T21:00:00Z,-05:00\n"
    )
    assert [w.session_date for w in parse_session_file(data)] == [date(2026, 1, 2)]


def test_a_session_whose_open_date_differs_from_its_date_is_rejected() -> None:
    data = HEADER + b"2026-01-02,regular,2026-01-05T14:30:00Z,2026-01-05T21:00:00Z,-05:00\n"
    with pytest.raises(BarFileError, match="row 2.*session_date"):
        parse_session_file(data)


# --- a sector without proxy ---------------------------------------------------------------------


def test_a_membership_without_proxy_is_reported_once_and_consistently(
    inputs: DailyInputs, setup: SetupDefinition
) -> None:
    memberships = tuple(
        replace(m, sector="SYN-C") if m.instrument_id == "SYN-A3" else m
        for m in inputs.sector_memberships
    )
    snapshot = evaluate_daily(
        replace(inputs, sector_memberships=memberships), setup, as_of=AS_OF, run=RUN
    )
    by_sector = {s.sector: s for s in snapshot.sectors}
    assert set(by_sector) == {"SYN-A", "SYN-B", "SYN-C"}
    c = by_sector["SYN-C"]
    assert c.proxy_instrument_id is None
    assert c.status is StageStatus.UNKNOWN and c.reason_code is ReasonCode.SECTOR_PROXY_MISSING
    assert (c.member_count, c.above_count) == (1, 1)
    stage_one = _evaluation(snapshot, Stage.SECTOR, "SYN-A3")
    stage_two = _evaluation(snapshot, Stage.LEADER, "SYN-A3")
    assert stage_one.reason_code is ReasonCode.SECTOR_PROXY_MISSING
    assert stage_two.reason_code is ReasonCode.SECTOR_PROXY_MISSING
    assert _counts(snapshot, Stage.SECTOR) == (8, 0, 1)


# --- derived values round once --------------------------------------------------------------


def _range_bar(index: int, low: str, high: str) -> BarRevision:
    start = datetime(2026, 1, 5, 14, 30, tzinfo=UTC) + timedelta(days=index)
    key = make_bar_key(
        instrument_id="ROUND",
        feed="hand",
        timeframe=Timeframe.DAY,
        interval_start=start,
        price_basis=PriceBasis.SPLIT_ADJUSTED,
    )
    bar = make_bar_revision(
        key,
        interval_end=start + timedelta(hours=6, minutes=30),
        open_text=MarketDecimalText("10"),
        high_text=MarketDecimalText("10.1"),
        low_text=MarketDecimalText("9.9"),
        close_text=MarketDecimalText("10"),
        volume_text=MarketDecimalText("1000"),
        is_closed=True,
        quality_status=QualityStatus.OK,
        provider_available_at=None,
        received_at=start + timedelta(hours=7),
        ready_at=start + timedelta(hours=7),
        raw_object_hash="0" * 64,
    )
    # The ten-decimal ranges are injected past the constructor: since issue #12 the boundary
    # refuses more than eight decimals, while the engine must still round once from an
    # unquantized intermediate. The hand values below depend on exactly these inputs.
    return replace(
        bar,
        high=Decimal(high),
        low=Decimal(low),
        content_hash=bar_content_hash(
            open_text=MarketDecimalText("10"),
            high_text=MarketDecimalText(high),
            low_text=MarketDecimalText(low),
            close_text=MarketDecimalText("10"),
            volume_text=MarketDecimalText("1000"),
            is_closed=True,
        ),
    )


def test_atr_ratio_and_epsilon_are_rounded_once_from_unquantized_atr() -> None:
    # 21 bars closing at 10: true range 0.2 for the first 15 ranges, then 0.123456785 for the
    # last five. ATR5 = 0.123456785 (-> 0.12345678), ATR20 = (3 + 0.617283925) / 20 =
    # 0.18086419625 (-> 0.18086420). Rounded once: ATR5/ATR20 = 0.68259383 and
    # 0.1 x ATR20 = 0.01808642; from the quantized values the ratio would be 0.68259379.
    from swing.calculation.features import average_true_range, ratio

    bars = [_range_bar(0, "9.9", "10.1")]
    bars += [_range_bar(i, "9.9", "10.1") for i in range(1, 16)]
    bars += [_range_bar(i, "9.9382716075", "10.0617283925") for i in range(16, 21)]
    assert len(bars) == 21
    atr5 = average_true_range(bars[-6:])
    atr20 = average_true_range(bars)
    assert atr5 is not None and atr20 is not None
    assert canonical_numeric_text(atr5) == "0.12345678"
    assert canonical_numeric_text(atr20) == "0.18086420"
    once = ratio(atr5, atr20)
    assert once is not None and canonical_numeric_text(once) == "0.68259383"
    assert canonical_numeric_text(Decimal("0.1") * atr20) == "0.01808642"


def test_the_engine_rounds_the_atr_ratio_and_epsilon_once(setup: SetupDefinition) -> None:
    # The same 21 bars through evaluate_daily, on every basis, with a variant definition whose
    # universe thresholds admit a 21-session, low-volume series (the hash is recomputed here
    # because it is structural, not an expected value); the derived values must equal the
    # once-rounded hand values above.
    from swing.calculation.contracts import make_instrument, make_sector_membership

    document = json.loads((ROOT / "setups" / "base_reclaim_v1.json").read_text(encoding="utf-8"))
    document["definition"]["universe"]["min_history_sessions"] = 21
    document["definition"]["universe"]["min_median_dollar_volume"] = "0"
    document["definition_hash"] = sha256_hex(canonical_json_bytes(document["definition"]))
    variant = setup_definition_from_document(document)
    bars: list[BarRevision] = []
    for basis in (PriceBasis.RAW, PriceBasis.SPLIT_ADJUSTED, PriceBasis.TOTAL_RETURN):
        for i in range(21):
            low, high = ("9.9", "10.1") if i < 16 else ("9.9382716075", "10.0617283925")
            bar = _range_bar(i, low, high)
            bars.append(replace(bar, key=replace(bar.key, price_basis=basis)))
    sessions = tuple(
        SessionWindow(
            session_date=(datetime(2026, 1, 5, tzinfo=UTC) + timedelta(days=i)).date(),
            open_at=datetime(2026, 1, 5, 14, 30, tzinfo=UTC) + timedelta(days=i),
            close_at=datetime(2026, 1, 5, 21, 0, tzinfo=UTC) + timedelta(days=i),
        )
        for i in range(22)
    )
    known = datetime(2025, 1, 1, tzinfo=UTC)
    inputs = DailyInputs(
        instruments=(
            make_instrument(
                instrument_id="ROUND",
                instrument_type="common_stock",
                currency="USD",
                issuer_name=None,
            ),
        ),
        sector_memberships=(
            make_sector_membership(
                instrument_id="ROUND",
                sector="S",
                valid_from=known,
                valid_to=None,
                known_at=known,
                source="hand",
                mapping_version="v",
            ),
        ),
        sector_proxies={"S": "P"},
        benchmark_instrument_id="B",
        sessions=sessions,
        bars=tuple(bars),
        corporate_actions=(),
        feed="hand",
    )
    as_of = sessions[20].close_at + timedelta(hours=1)
    snapshot = evaluate_daily(inputs, variant, as_of=as_of, run=RUN)
    consolidation = _evaluation(snapshot, Stage.CONSOLIDATION, "ROUND")
    assert _value(consolidation, "atr_5") == "0.12345678"
    assert _value(consolidation, "atr_20") == "0.18086420"
    assert _value(consolidation, "atr_ratio_5_20") == "0.68259383"
    stage_five = _evaluation(snapshot, Stage.SETUP, "ROUND")
    assert _value(stage_five, "epsilon") == "0.01808642"
