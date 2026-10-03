"""Independent references for the comparison edges of the daily funnel (worklog 2026-09-27).

Each test puts a hand-built value exactly on an edge whose direction the design fixes in
words, and names those words. The inputs are a hand universe of 200 daily bars per instrument
(identical on the three price bases, no fixture file) evaluated with the shipped
`setups/base_reclaim_v1.json`; sessions are 201 consecutive calendar days from 2026-01-05
(index 0..200, 14:30Z to 21:00Z), bars exist for index 0..199 and are ready one minute after
the close, the cutoff session is index 199 (2026-01-05 + 199 days = 2026-07-23) and the next
session index 200 (2026-07-24).

Every expected value is hand arithmetic shown beside its test and checked with plain
`Decimal` (28 digits, no `swing` import) before the engine ran; the edge quotients
11.70/97.50, 7.20/9.60, 750000/937500, 11/20 and 3/100 are exact. Nothing is derived from the
engine under test.

The tests of the last section (issue #22) put two or more failing or unknown checks of one
stage on one stock and pin which check the stage reports (ADR "Status precedence"); the
stage-5 test's next-session-only case, with the expiry as its one unknown, is the baseline its
other two cases add to. They pin current behaviour and were green from the start: their values
are hand arithmetic re-checked with plain `Decimal` (the engine was observed at HEAD only as a
control), and the quotients 12/97.5 and 6/103.5 are rounded half-even at the eighth decimal.
"""

import functools
from collections.abc import Mapping, Sequence
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from swing.calculation.contracts import (
    ContractError,
    make_bar_key,
    make_bar_revision,
    make_instrument,
    make_sector_membership,
)
from swing.calculation.funnel import (
    DailyInputs,
    RunIdentity,
    SectorValues,
    evaluate_daily,
    evaluate_sectors,
)
from swing.calculation.numeric import MarketDecimalText, canonical_numeric_text
from swing.calculation.reasons import ReasonCode, Stage, StageStatus
from swing.calculation.series import cutoff_index
from swing.calculation.setup import SetupDefinition
from swing.calculation.types import (
    BarRevision,
    CandidateSnapshot,
    CorporateActionRevision,
    FunnelEvaluation,
    PriceBasis,
    QualityStatus,
    SectorEvaluation,
    SectorMembership,
    SessionWindow,
    Timeframe,
)
from swing.infrastructure.setups import load_setup_file

ROOT = Path(__file__).resolve().parents[2]
FEED = "hand"
FIRST_OPEN = datetime(2026, 1, 5, 14, 30, tzinfo=UTC)
SESSION_LENGTH = timedelta(hours=6, minutes=30)
SESSIONS = tuple(
    SessionWindow(
        session_date=(FIRST_OPEN + timedelta(days=n)).date(),
        open_at=FIRST_OPEN + timedelta(days=n),
        close_at=FIRST_OPEN + timedelta(days=n) + SESSION_LENGTH,
    )
    for n in range(201)
)
CUTOFF_CLOSE = datetime(2026, 7, 23, 21, 0, tzinfo=UTC)  # close of session index 199
AS_OF = datetime(2026, 7, 23, 21, 5, tzinfo=UTC)
MICROSECOND = timedelta(microseconds=1)  # the quantum of a utc-v1 instant
EARLY = datetime(2025, 1, 1, tzinfo=UTC)
JANUARY_FIRST = datetime(2026, 1, 1, tzinfo=UTC)  # the membership start of issue #20's V1 and V2
FILE_VALID_FROM = datetime(2025, 8, 15, tzinfo=UTC)  # setups/base_reclaim_v1.json, validity
RUN = RunIdentity(
    calculation_run_id="run-edge-0001",
    dataset_manifest_hash="0" * 64,
    created_at=datetime(2026, 7, 23, 21, 6, tzinfo=UTC),
)
PRIOR_STAGES = (Stage.SECTOR, Stage.LEADER, Stage.CONSOLIDATION, Stage.ACCUMULATION)  # of stage 5

type Row = tuple[str, str, str, str]
"""Close, high, low and volume of one session as source text; the open equals the close."""


def _flat(close: str, volume: str, count: int) -> tuple[Row, ...]:
    return ((close, close, close, volume),) * count


def _line(start: str, step: str, count: int) -> tuple[Row, ...]:
    closes = [str(Decimal(start) + Decimal(step) * n) for n in range(count)]
    return tuple((close, close, close, "1000000") for close in closes)


def _stage_three(wide: Row, narrow: Row) -> tuple[Row, ...]:
    """Index 0..178 rising, 179 flat at 97.50, 180..194 the wide row, 195..199 the narrow."""
    return RISING + _flat("97.50", "1000000", 1) + (wide,) * 15 + (narrow,) * 5


RISING = _line("50", "0.25", 179)  # index 0..178: close 50 + 0.25 n, 50.00 up to 94.50

SERIES: dict[str, tuple[Row, ...]] = {
    # benchmark flat at 100: R20 = 0; the four proxies 100 + 0.1 n: R20 = 119.9/117.9 - 1
    "BM": _flat("100", "1000000", 200),
    "PX": _line("100", "0.1", 200),
    "PT": _line("100", "0.1", 200),
    "PV": _line("100", "0.1", 200),
    "PW": _line("100", "0.1", 200),
    "U-PRICE": _flat("5.00", "5000000", 200),
    "U-LIQ": _flat("10.00", "2000000", 200),
    "T-CLOSE": _flat("8.00", "3000000", 150) + _flat("10.00", "3000000", 50),
    "T-SMA": (("9", "9", "9", "2500000"), ("11", "11", "11", "2500000")) * 100,
    "S3-WIDTH": _stage_three(
        ("97.50", "103.35", "91.65", "1000000"), ("97.50", "100.50", "94.50", "500000")
    ),
    "S3-ATR": _stage_three(
        ("97.50", "102.70", "92.30", "1000000"), ("97.50", "101.10", "93.90", "500000")
    ),
    "S3-VOLUME": _stage_three(
        ("97.50", "102.70", "92.30", "1000000"), ("97.50", "100.50", "94.50", "750000")
    ),
    # index 179 at 96, 180 at 98, then odd 100 and even 98; every dollar volume 117,600,000
    "S4-ACC": RISING
    + (("96", "96", "96", "1225000"), ("98", "98", "98", "1200000"))
    + (("100", "100", "100", "1176000"), ("98", "98", "98", "1200000")) * 9
    + (("100", "100", "100", "1176000"),),
    # index 179 at 96, 180..194 even 98 (H 100, L 96) and odd 96 (H 98, L 94), then five
    # quiet sessions 97, 96, 97, 96, 97 with H = C + 1 and L = C - 1
    "S5-PIVOT": RISING
    + (("96", "96", "96", "1000000"),)
    + (("98", "100", "96", "1200000"), ("96", "98", "94", "800000")) * 7
    + (("98", "100", "96", "1200000"),)
    + (
        ("97", "98", "96", "500000"),
        ("96", "97", "95", "500000"),
        ("97", "98", "96", "500000"),
        ("96", "97", "95", "500000"),
        ("97", "98", "96", "500000"),
    ),
    # issue #22: two checks of one stage fail on one stock (the last section)
    "T-FLAT": _flat("10.00", "3000000", 200),
    "S3-ALL": _stage_three(
        ("97.50", "103.50", "91.50", "1000000"), ("97.50", "103.50", "91.50", "1000000")
    ),
}
# fails the universe on purpose, so it stays out of SERIES and STOCKS (issue #22)
EXCLUDED: dict[str, tuple[Row, ...]] = {"U-BOTH": _flat("4.00", "1000000", 200)}
ETFS = ("BM", "PX", "PT", "PV", "PW")
STOCKS = tuple(name for name in SERIES if name not in ETFS)
PROXIES = {"S": "PX", "T": "PT", "V": "PV", "W": "PW"}


@functools.cache
def _bars(instrument_id: str) -> tuple[BarRevision, ...]:
    rows = (SERIES | EXCLUDED)[instrument_id]
    assert len(rows) == 200, (instrument_id, len(rows))
    bars: list[BarRevision] = []
    for basis in PriceBasis:
        for session, (close, high, low, volume) in zip(SESSIONS, rows, strict=False):
            key = make_bar_key(
                instrument_id=instrument_id,
                feed=FEED,
                timeframe=Timeframe.DAY,
                interval_start=session.open_at,
                price_basis=basis,
            )
            bars.append(
                make_bar_revision(
                    key,
                    interval_end=session.close_at,
                    open_text=MarketDecimalText(close),
                    high_text=MarketDecimalText(high),
                    low_text=MarketDecimalText(low),
                    close_text=MarketDecimalText(close),
                    volume_text=MarketDecimalText(volume),
                    is_closed=True,
                    quality_status=QualityStatus.OK,
                    provider_available_at=None,
                    received_at=session.close_at + timedelta(minutes=1),
                    ready_at=session.close_at + timedelta(minutes=1),
                    raw_object_hash="0" * 64,
                )
            )
    return tuple(bars)


def _membership(
    instrument_id: str,
    sector: str,
    *,
    valid_from: datetime = EARLY,
    valid_to: datetime | None = None,
    known_at: datetime = EARLY,
) -> SectorMembership:
    return make_sector_membership(
        instrument_id=instrument_id,
        sector=sector,
        valid_from=valid_from,
        valid_to=valid_to,
        known_at=known_at,
        source="hand",
        mapping_version="v",
    )


def _inputs(
    instrument_ids: Sequence[str],
    memberships: Sequence[SectorMembership],
    proxies: Mapping[str, str],
) -> DailyInputs:
    return DailyInputs(
        instruments=tuple(
            make_instrument(
                instrument_id=name,
                instrument_type="etf" if name in ETFS else "common_stock",
                currency="USD",
                issuer_name=None,
            )
            for name in instrument_ids
        ),
        sector_memberships=tuple(memberships),
        sector_proxies=proxies,
        benchmark_instrument_id="BM",
        sessions=SESSIONS,
        bars=tuple(bar for name in instrument_ids for bar in _bars(name)),
        corporate_actions=(),
        feed=FEED,
    )


def _pivot_only(*memberships: SectorMembership) -> DailyInputs:
    """The benchmark, sector S's proxy and S5-PIVOT alone, under the given memberships."""
    return _inputs(("BM", "PX", "S5-PIVOT"), memberships, {"S": "PX"})


@pytest.fixture(scope="module")
def setup() -> SetupDefinition:
    return load_setup_file(ROOT / "setups" / "base_reclaim_v1.json", schema_dir=ROOT / "schemas")


@pytest.fixture(scope="module")
def snapshot(setup: SetupDefinition) -> CandidateSnapshot:
    memberships = (
        _membership("S5-PIVOT", "S"),
        _membership("T-CLOSE", "T"),
        _membership("T-SMA", "V"),
        _membership("T-FLAT", "W"),
    )
    inputs = _inputs((*SERIES, *EXCLUDED), memberships, PROXIES)
    return evaluate_daily(inputs, setup, as_of=AS_OF, run=RUN)


def _evaluation(snapshot: CandidateSnapshot, stage: Stage, instrument_id: str) -> FunnelEvaluation:
    matches = [
        e for e in snapshot.evaluations if e.stage is stage and e.instrument_id == instrument_id
    ]
    assert len(matches) == 1, (stage, instrument_id, len(matches))
    return matches[0]


def _value(evaluation: FunnelEvaluation, feature_name: str) -> str:
    matches = [v for v in evaluation.values if v.feature_name == feature_name]
    assert len(matches) == 1, (evaluation.stage, evaluation.instrument_id, feature_name)
    return canonical_numeric_text(matches[0].value)


def _threshold(evaluation: FunnelEvaluation, name: str) -> str:
    matches = [t for t in evaluation.thresholds if t.name == name]
    assert len(matches) == 1, (evaluation.stage, evaluation.instrument_id, name)
    return canonical_numeric_text(matches[0].value)


def _outcome(evaluation: FunnelEvaluation) -> tuple[StageStatus, ReasonCode | None]:
    return evaluation.status, evaluation.reason_code


def _sector(snapshot: CandidateSnapshot, name: str) -> SectorEvaluation:
    matches = [s for s in snapshot.sectors if s.sector == name]
    assert len(matches) == 1, (name, len(matches))
    return matches[0]


# --- initial universe ---------------------------------------------------------------------


def test_every_hand_stock_is_a_universe_member_with_exactly_200_sessions(
    snapshot: CandidateSnapshot,
) -> None:
    # Design 03 "Initial universe": "at least 200 sessions of the required history"; index
    # 0..199 is exactly 200 sessions with a bar on all three bases. The stages below are
    # evaluated for universe members only, so every edge stock must pass here.
    for name in STOCKS:
        universe = _evaluation(snapshot, Stage.UNIVERSE, name)
        assert _outcome(universe) == (StageStatus.PASS, None), name
        assert _value(universe, "history_sessions") == "200.00000000", name
        assert _threshold(universe, "min_history_sessions") == "200.00000000", name
    for name in ETFS:
        assert _outcome(_evaluation(snapshot, Stage.UNIVERSE, name)) == (
            StageStatus.FAIL,
            ReasonCode.UNIVERSE_INSTRUMENT_TYPE_EXCLUDED,
        )


@pytest.mark.parametrize(
    ("instrument_id", "feature", "threshold", "on_the_edge"),
    [
        # "raw close >= $5": U-PRICE closes at 5.00 on the raw basis; its dollar volume
        # 5.00 x 5,000,000 = 25,000,000 is clear of the other bound.
        pytest.param("U-PRICE", "raw_close", "min_raw_close", "5.00000000", id="raw-close-5"),
        # "20-session median dollar volume >= $20 million": U-LIQ trades 2,000,000 shares at
        # 10.00 every session, so all twenty dollar volumes and their median are 20,000,000.
        pytest.param(
            "U-LIQ",
            "median_dollar_volume_20",
            "min_median_dollar_volume",
            "20000000.00000000",
            id="median-dollar-volume-20-million",
        ),
    ],
)
def test_a_universe_value_equal_to_its_minimum_passes(
    snapshot: CandidateSnapshot, instrument_id: str, feature: str, threshold: str, on_the_edge: str
) -> None:
    # Design 03 "Initial universe": "raw close >= $5, 20-session median dollar volume >= $20
    # million"; the setup file names the bounds "5" and "20000000".
    universe = _evaluation(snapshot, Stage.UNIVERSE, instrument_id)
    assert _value(universe, feature) == on_the_edge
    assert _threshold(universe, threshold) == on_the_edge
    assert _outcome(universe) == (StageStatus.PASS, None)


# --- stage 1: sector ----------------------------------------------------------------------


def test_a_close_equal_to_sma50_is_not_above_it_for_breadth(snapshot: CandidateSnapshot) -> None:
    # Design 03 stage 1: "at least 55% of that sector's universe must close above SMA50".
    # T-CLOSE is sector T's only member: closes 150..199 are 10.00, SMA50 = 500/50 = 10.00 and
    # the close is 10.00, equal and therefore not above: 0 of 1, breadth 0 < 0.55.
    # RS20 = 119.9/117.9 - 1 - 0 = 0.0169635284... -> 0.01696353 is positive, so the breadth
    # is the failing check.
    sector = _sector(snapshot, "T")
    assert (sector.member_count, sector.above_count) == (1, 0)
    assert sector.breadth is not None
    assert canonical_numeric_text(sector.breadth) == "0.00000000"
    assert sector.relative_strength is not None
    assert canonical_numeric_text(sector.relative_strength) == "0.01696353"
    assert (sector.status, sector.reason_code) == (
        StageStatus.FAIL,
        ReasonCode.SECTOR_BREADTH_BELOW_MIN,
    )
    assert not sector.selected
    assert _outcome(_evaluation(snapshot, Stage.SECTOR, "T-CLOSE")) == (
        StageStatus.FAIL,
        ReasonCode.SECTOR_NOT_SELECTED,
    )
    # the other side: T-SMA closes at 11 above its SMA50 of 10, 1 of 1 in sector V
    other = _sector(snapshot, "V")
    assert (other.member_count, other.above_count, other.selected) == (1, 1, True)


@pytest.mark.parametrize(
    ("strength", "breadth", "status", "reason"),
    [
        # Design 03 stage 1 and ADR "Sector selection": "positive RS20"; setups/README.md:
        # "The 'positive RS20' rule is the threshold sector.min_relative_strength (strictly
        # above it)", and the file's threshold is "0": zero is not positive.
        pytest.param(
            "0", "0.60", StageStatus.FAIL, ReasonCode.SECTOR_RS_NOT_POSITIVE, id="rs20-zero"
        ),
        pytest.param("0.00000001", "0.60", StageStatus.PASS, None, id="rs20-one-quantum-above"),
        # Design 03 stage 1: "at least 55%"; ADR: "breadth at least 55%"; 11 of 20 = 0.55.
        pytest.param("0.01", "0.55", StageStatus.PASS, None, id="breadth-0.55"),
        pytest.param(
            "0.01",
            "0.54999999",
            StageStatus.FAIL,
            ReasonCode.SECTOR_BREADTH_BELOW_MIN,
            id="breadth-one-quantum-below",
        ),
    ],
)
def test_sector_rule_edges(
    setup: SetupDefinition,
    strength: str,
    breadth: str,
    status: StageStatus,
    reason: ReasonCode | None,
) -> None:
    values = SectorValues(
        sector="S",
        proxy_instrument_id="PX",
        relative_strength=Decimal(strength),
        breadth=Decimal(breadth),
        member_count=20,
        above_count=11,
    )
    (evaluation,) = evaluate_sectors([values], setup)
    assert (evaluation.status, evaluation.reason_code) == (status, reason)
    assert evaluation.selected is (status is StageStatus.PASS)
    assert evaluation.selection_rank == (1 if status is StageStatus.PASS else None)


# --- stage 2: trend -----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("instrument_id", "close", "sma_50", "sma_200", "reason"),
    [
        # T-CLOSE: 150 closes of 8.00 then 50 of 10.00. SMA50 = 10.00, SMA200 =
        # (150 x 8 + 50 x 10) / 200 = 1700/200 = 8.50, close 10.00: C = SMA50 > SMA200.
        pytest.param(
            "T-CLOSE",
            "10.00000000",
            "10.00000000",
            "8.50000000",
            ReasonCode.TREND_CLOSE_NOT_ABOVE_SMA50,
            id="close-equals-sma50",
        ),
        # T-SMA: even index 9, odd index 11, so the close (index 199) is 11 and both
        # averages hold as many 9s as 11s: SMA50 = SMA200 = 10. C > SMA50 = SMA200.
        pytest.param(
            "T-SMA",
            "11.00000000",
            "10.00000000",
            "10.00000000",
            ReasonCode.TREND_SMA50_NOT_ABOVE_SMA200,
            id="sma50-equals-sma200",
        ),
    ],
)
def test_an_equality_in_the_trend_chain_fails_the_leader_stage(
    snapshot: CandidateSnapshot,
    instrument_id: str,
    close: str,
    sma_50: str,
    sma_200: str,
    reason: ReasonCode,
) -> None:
    # Design 03 stage 2: "with C > SMA50 > SMA200", both strict. Each stock is the only
    # member of its sector (count = ceil(0.20 x 1) = 1, rank 1), so the leader cut cannot be
    # the failing check, and the equality is the only link of the chain that does not hold.
    leader = _evaluation(snapshot, Stage.LEADER, instrument_id)
    assert _value(leader, "leader_rank") == "1.00000000"
    assert _value(leader, "leader_count") == "1.00000000"
    assert _value(leader, "close") == close
    assert _value(leader, "sma_50") == sma_50
    assert _value(leader, "sma_200") == sma_200
    assert _outcome(leader) == (StageStatus.FAIL, reason)


# --- stage 3: consolidation ---------------------------------------------------------------

# The three stocks close at 97.50 from index 179 on, so a true range is H - L (the previous
# close lies inside the range): fifteen wide sessions (index 180..194) and five narrow ones.
#   S3-WIDTH   wide 103.35/91.65 (11.70), narrow 100.50/94.50 (6.00), volume 1,000,000/500,000
#     width 11.70/97.50 = 0.12; ATR5 6.00, ATR20 (15 x 11.70 + 5 x 6.00)/20 = 205.5/20 =
#     10.275, ratio 6/10.275 = 0.583941605... ; V5 500,000, V20 17,500,000/20 = 875,000,
#     ratio 500000/875000 = 4/7 = 0.571428571...
#   S3-ATR     wide 102.70/92.30 (10.40), narrow 101.10/93.90 (7.20), volume as above
#     width 10.40/97.50 = 0.106666...; ATR5 7.20, ATR20 (156 + 36)/20 = 9.60, ratio 0.75
#   S3-VOLUME  wide 102.70/92.30 (10.40), narrow 100.50/94.50 (6.00), volume 1,000,000/750,000
#     ATR5 6.00, ATR20 (156 + 30)/20 = 9.30, ratio 6/9.3 = 0.645161290...; V5 750,000,
#     V20 18,750,000/20 = 937,500, ratio 750000/937500 = 0.8


@pytest.mark.parametrize(
    ("instrument_id", "feature", "threshold", "on_the_edge", "width", "atr_ratio", "volume_ratio"),
    [
        pytest.param(
            "S3-WIDTH",
            "base_width_20",
            "max_width",
            "0.12000000",
            "0.12000000",
            "0.58394161",
            "0.57142857",
            id="width-0.12",
        ),
        pytest.param(
            "S3-ATR",
            "atr_ratio_5_20",
            "max_atr_ratio",
            "0.75000000",
            "0.10666667",
            "0.75000000",
            "0.57142857",
            id="atr-ratio-0.75",
        ),
        pytest.param(
            "S3-VOLUME",
            "volume_ratio_5_20",
            "max_volume_ratio",
            "0.80000000",
            "0.10666667",
            "0.64516129",
            "0.80000000",
            id="volume-ratio-0.8",
        ),
    ],
)
def test_a_consolidation_value_equal_to_its_maximum_passes(
    snapshot: CandidateSnapshot,
    instrument_id: str,
    feature: str,
    threshold: str,
    on_the_edge: str,
    width: str,
    atr_ratio: str,
    volume_ratio: str,
) -> None:
    # Design 03 stage 3: "(max H - min L)/C <= 12%, ATR5/ATR20 <= 0.75, mean V5/mean V20 <=
    # 0.8"; the setup file names the bounds "0.12", "0.75" and "0.8". The stocks have no
    # sector membership: every stage is evaluated for every universe member (ADR "Status
    # precedence").
    stage = _evaluation(snapshot, Stage.CONSOLIDATION, instrument_id)
    assert _value(stage, feature) == on_the_edge
    assert _threshold(stage, threshold) == on_the_edge
    assert _value(stage, "base_width_20") == width
    assert _value(stage, "atr_ratio_5_20") == atr_ratio
    assert _value(stage, "volume_ratio_5_20") == volume_ratio
    assert _outcome(stage) == (StageStatus.PASS, None)


# --- stage 4: accumulation proxy ----------------------------------------------------------


def test_an_accumulation_ratio_of_exactly_055_passes(snapshot: CandidateSnapshot) -> None:
    # Design 03 stage 4: "U/(U+D) >= 0.55"; the setup file names "0.55".
    # S4-ACC over index 180..199: 180 closes at 98 after 96 (up), every odd index at 100
    # after 98 (up, ten sessions), every even index 182..198 at 98 after 100 (down, nine).
    # Raw dollar volume is 98 x 1,200,000 = 100 x 1,176,000 = 117,600,000 every session:
    # U = 11 x 117,600,000 = 1,293,600,000, D = 9 x 117,600,000 = 1,058,400,000,
    # U/(U+D) = 11/20 = 0.55.
    stage = _evaluation(snapshot, Stage.ACCUMULATION, "S4-ACC")
    assert _value(stage, "up_dollar_volume_20") == "1293600000.00000000"
    assert _value(stage, "down_dollar_volume_20") == "1058400000.00000000"
    assert _value(stage, "accumulation_ratio_20") == "0.55000000"
    assert _threshold(stage, "min_accumulation_ratio") == "0.55000000"
    assert _outcome(stage) == (StageStatus.PASS, None)


# --- stage 5: pivot distance --------------------------------------------------------------


def test_a_close_exactly_three_percent_below_the_pivot_qualifies(
    snapshot: CandidateSnapshot,
) -> None:
    # Design 03 stage 5: "close at most 3% below the top of the base; pivot P = max(H20)";
    # the setup file names "0.03". S5-PIVOT over index 180..199: max H = 100, min L = 94,
    # close 97, distance (100 - 97)/100 = 0.03.
    # Stage 5 needs stages 1-4 PASS, by hand:
    #   stage 1  sector S: RS20 0.01696353 > 0; SMA50 = (2639 + 96 + 1456 + 483)/50 =
    #            4674/50 = 93.48 with closes 150..178 summing to 29 x 50 + 0.25 x 4756 = 2639,
    #            180..194 to 8 x 98 + 7 x 96 = 1456 and 195..199 to 483; 97 > 93.48, 1 of 1
    #   stage 2  only member, rank 1 of count 1; SMA200 = (12932.75 + 2035)/200 = 74.83875
    #            with closes 0..178 summing to 179 x 50 + 0.25 x 15931; 97 > 93.48 > 74.83875
    #   stage 3  width 6/97 = 0.0618...; true ranges 4 (fifteen) and 2 (five): ATR5 2, ATR20
    #            70/20 = 3.5, ratio 0.5714...; volume 500,000/885,000 = 0.5649...
    #   stage 4  U = 8 x 117,600,000 + 2 x 48,500,000 = 1,037,800,000, D = 7 x 76,800,000 +
    #            48,500,000 + 2 x 48,000,000 = 682,100,000, ratio 0.6034...
    for stage in (Stage.SECTOR, Stage.LEADER, Stage.CONSOLIDATION, Stage.ACCUMULATION):
        assert _outcome(_evaluation(snapshot, stage, "S5-PIVOT")) == (StageStatus.PASS, None), stage
    assert _value(_evaluation(snapshot, Stage.LEADER, "S5-PIVOT"), "sma_50") == "93.48000000"
    assert _value(_evaluation(snapshot, Stage.LEADER, "S5-PIVOT"), "sma_200") == "74.83875000"
    stage_five = _evaluation(snapshot, Stage.SETUP, "S5-PIVOT")
    assert _value(stage_five, "pivot") == "100.00000000"
    assert _value(stage_five, "close") == "97.00000000"
    assert _value(stage_five, "pivot_distance") == "0.03000000"
    assert _threshold(stage_five, "max_pivot_distance") == "0.03000000"
    assert _outcome(stage_five) == (StageStatus.PASS, None)
    # the frozen setup: boundary min L = 94, epsilon 0.1 x 3.5 = 0.35, expiry at the close of
    # the next session (index 200, 2026-07-24)
    (row,) = snapshot.watchlist
    assert row.instrument_id == "S5-PIVOT"
    assert canonical_numeric_text(row.setup_instance.pivot) == "100.00000000"
    assert canonical_numeric_text(row.setup_instance.invalidation_boundary) == "94.00000000"
    assert canonical_numeric_text(row.setup_instance.epsilon) == "0.35000000"
    assert row.setup_instance.expires_at == datetime(2026, 7, 24, 21, 0, tzinfo=UTC)


# --- the setup's validity bounds ----------------------------------------------------------


@pytest.mark.parametrize(
    ("valid_from", "valid_to", "inside"),
    [
        pytest.param(AS_OF, None, True, id="as_of-equals-valid_from"),
        pytest.param(AS_OF + MICROSECOND, None, False, id="as_of-just-before-valid_from"),
        pytest.param(FILE_VALID_FROM, AS_OF, False, id="as_of-equals-valid_to"),
        pytest.param(FILE_VALID_FROM, AS_OF + MICROSECOND, True, id="as_of-just-before-valid_to"),
    ],
)
def test_the_setup_validity_is_half_open(
    setup: SetupDefinition, valid_from: datetime, valid_to: datetime | None, inside: bool
) -> None:
    # setups/README.md "Validity bounds": "evaluate_daily rejects an as_of outside
    # [valid_from, valid_to)": valid_from itself is inside, valid_to itself is outside.
    bounded = replace(setup, valid_from=valid_from, valid_to=valid_to)
    inputs = _pivot_only(_membership("S5-PIVOT", "S"))
    if inside:
        assert evaluate_daily(inputs, bounded, as_of=AS_OF, run=RUN).as_of == AS_OF
    else:
        with pytest.raises(ContractError, match="outside the setup's valid range"):
            evaluate_daily(inputs, bounded, as_of=AS_OF, run=RUN)


# --- point-in-time sector membership ------------------------------------------------------


@pytest.mark.parametrize(
    ("known_at", "valid_from", "outcome"),
    [
        # Root CLAUDE.md "Data, time and numbers": "Never use data learned after the run's
        # as_of"; `_membership_at`: "The single sector binding valid and known at as_of". A
        # binding learned at the instant as_of is known at as_of and not learned after it.
        pytest.param(AS_OF, EARLY, (StageStatus.PASS, None), id="known-at-as_of"),
        pytest.param(
            AS_OF + MICROSECOND,
            EARLY,
            (StageStatus.UNKNOWN, ReasonCode.SECTOR_MEMBERSHIP_UNKNOWN),
            id="known-just-after-as_of",
        ),
        # ADR "Sector selection": "without a single valid membership at as_of it is UNKNOWN
        # sector_membership_unknown"; a binding valid from the instant as_of is valid at it.
        pytest.param(EARLY, AS_OF, (StageStatus.PASS, None), id="valid-from-as_of"),
        pytest.param(
            EARLY,
            AS_OF + MICROSECOND,
            (StageStatus.UNKNOWN, ReasonCode.SECTOR_MEMBERSHIP_UNKNOWN),
            id="valid-from-just-after-as_of",
        ),
    ],
)
def test_a_membership_known_or_valid_from_exactly_as_of_counts(
    setup: SetupDefinition,
    known_at: datetime,
    valid_from: datetime,
    outcome: tuple[StageStatus, ReasonCode | None],
) -> None:
    # S5-PIVOT's sector S passes stage 1 (RS20 0.01696353, breadth 1 of 1), so the stock's
    # stage 1 is PASS exactly when the binding counts at as_of. The edge at `valid_to` is
    # pinned by the two tests below (ADR "Pre-feed decision round", 2026-09-30; issue #20).
    membership = _membership("S5-PIVOT", "S", known_at=known_at, valid_from=valid_from)
    result = evaluate_daily(_pivot_only(membership), setup, as_of=AS_OF, run=RUN)
    assert _outcome(_evaluation(result, Stage.SECTOR, "S5-PIVOT")) == outcome


def test_a_membership_ending_at_as_of_has_ended(setup: SetupDefinition) -> None:
    # ADR "Pre-feed decision round" (2026-09-30): "A sector membership is valid on
    # `[valid_from, valid_to)`. At the instant `valid_to` the binding has ended". A membership
    # ending at as_of gives S5-PIVOT no sector at as_of: stage 1 is UNKNOWN naming the two
    # sector features it cannot read, sector S counts no member and nothing is frozen. One
    # microsecond earlier the binding holds and the stock passes stage 1 (issue #20, V1).
    membership = _membership("S5-PIVOT", "S", valid_from=JANUARY_FIRST, valid_to=AS_OF)
    inputs = _pivot_only(membership)
    ended = evaluate_daily(inputs, setup, as_of=AS_OF, run=RUN)
    stage_one = _evaluation(ended, Stage.SECTOR, "S5-PIVOT")
    assert _outcome(stage_one) == (StageStatus.UNKNOWN, ReasonCode.SECTOR_MEMBERSHIP_UNKNOWN)
    # the two sector features of the canonical document, the names the fixture pins of
    # `test_daily_funnel.py` use; no text fixes their order inside `missing`
    assert set(stage_one.missing) == {"sector_relative_strength_20", "sector_breadth_50"}
    assert _sector(ended, "S").member_count == 0
    assert ended.watchlist == ()
    holding = evaluate_daily(inputs, setup, as_of=AS_OF - MICROSECOND, run=RUN)
    assert _outcome(_evaluation(holding, Stage.SECTOR, "S5-PIVOT")) == (StageStatus.PASS, None)
    assert _sector(holding, "S").member_count == 1
    assert [(row.instrument_id, row.sector) for row in holding.watchlist] == [("S5-PIVOT", "S")]


def test_a_successor_membership_starting_at_as_of_holds_the_sector_at_as_of(
    setup: SetupDefinition,
) -> None:
    # The same bullet, measured: "a membership that ends at T and its successor that starts
    # at T give exactly one sector at T"; under a closed range both would be valid there and
    # the stock UNKNOWN sector_membership_unknown. Sector T's proxy PT is the same line as PX,
    # so T passes stage 1 as S does (RS20 0.01696353, breadth 1 of 1), and the watchlist row
    # names the sector that holds at each cutoff (issue #20, V2).
    old = _membership("S5-PIVOT", "S", valid_from=JANUARY_FIRST, valid_to=AS_OF)
    new = _membership("S5-PIVOT", "T", valid_from=AS_OF)
    inputs = _inputs(("BM", "PX", "PT", "S5-PIVOT"), (old, new), {"S": "PX", "T": "PT"})
    for as_of, holding, other in ((AS_OF, "T", "S"), (AS_OF - MICROSECOND, "S", "T")):
        result = evaluate_daily(inputs, setup, as_of=as_of, run=RUN)
        assert _outcome(_evaluation(result, Stage.SECTOR, "S5-PIVOT")) == (StageStatus.PASS, None)
        assert (_sector(result, holding).member_count, _sector(result, other).member_count) == (
            1,
            0,
        )
        assert [(row.instrument_id, row.sector) for row in result.watchlist] == [
            ("S5-PIVOT", holding)
        ]


# --- the cutoff session -------------------------------------------------------------------


@pytest.mark.parametrize(
    ("as_of", "index", "session_date", "next_session_date"),
    [
        pytest.param(CUTOFF_CLOSE, 199, date(2026, 7, 23), date(2026, 7, 24), id="as_of-at-close"),
        pytest.param(
            CUTOFF_CLOSE - MICROSECOND,
            198,
            date(2026, 7, 22),
            date(2026, 7, 23),
            id="as_of-just-before-close",
        ),
    ],
)
def test_a_session_whose_close_equals_as_of_is_the_cutoff_session(
    setup: SetupDefinition, as_of: datetime, index: int, session_date: date, next_session_date: date
) -> None:
    # ADR "Cutoff and expiry": "d is the last session whose close_at <= as_of"; session
    # index 199 closes at 2026-07-23T21:00Z. Its bars are ready a minute later, so at both
    # cutoffs the features are unknown; only the session the run stands on is asserted.
    assert cutoff_index(SESSIONS, as_of) == index
    result = evaluate_daily(_pivot_only(_membership("S5-PIVOT", "S")), setup, as_of=as_of, run=RUN)
    assert result.session_date == session_date
    assert result.next_session_date == next_session_date


# --- check order inside one stage (issue #22) ---------------------------------------------
# ADR "Status precedence": "the reason code is the first failing check in the stage's fixed
# order, else the first unknown one". Each test below is a pin of that bullet: it puts two or
# more failing or unknown checks of one stage on one stock and pins the reason reported (the
# stage-5 test's next-session-only case is the one-unknown baseline). A pin of current
# behaviour, green from the start; no red phase is claimed.


def test_a_price_below_the_minimum_is_reported_before_the_dollar_volume(
    snapshot: CandidateSnapshot,
) -> None:
    # A pin of "Status precedence", price before dollar volume. U-BOTH closes 4.00 on
    # 1,000,000 shares for 200 sessions: raw close 4.00 < 5 fails the price check; every
    # dollar volume, and so the 20-session median, is 4.00 x 1,000,000 = 4,000,000 <
    # 20,000,000 and fails too; 200 sessions pass. The price is checked first.
    universe = _evaluation(snapshot, Stage.UNIVERSE, "U-BOTH")
    assert _value(universe, "raw_close") == "4.00000000"
    assert _value(universe, "median_dollar_volume_20") == "4000000.00000000"
    assert _value(universe, "history_sessions") == "200.00000000"
    assert _outcome(universe) == (StageStatus.FAIL, ReasonCode.UNIVERSE_PRICE_BELOW_MIN)


def test_a_close_not_above_sma50_is_reported_before_the_sma_chain(
    snapshot: CandidateSnapshot,
) -> None:
    # A pin of "Status precedence", the close before the SMA chain. T-FLAT closes 10.00 on all
    # 200 sessions at 3,000,000 shares (10.00 x 3,000,000 = 30,000,000 passes the universe),
    # so close = SMA50 = SMA200 = 10.00 and both links of C > SMA50 > SMA200 fail; the close
    # is checked first. It is the only member of sector W: count ceil(0.20 x 1) = 1, rank 1,
    # so the leader cut passes.
    leader = _evaluation(snapshot, Stage.LEADER, "T-FLAT")
    assert _value(leader, "leader_rank") == "1.00000000"
    assert _value(leader, "leader_count") == "1.00000000"
    for name in ("close", "sma_50", "sma_200"):
        assert _value(leader, name) == "10.00000000", name
    assert _outcome(leader) == (StageStatus.FAIL, ReasonCode.TREND_CLOSE_NOT_ABOVE_SMA50)
    # Sector W, as T-CLOSE's sector T: proxy PW 100 + 0.1 n against the flat benchmark, RS20 =
    # 119.9/117.9 - 1 - 0 = 0.0169635284... > 0; breadth 0 of 1 (10.00 is not above SMA50
    # 10.00) = 0 < 0.55, so W fails and T-FLAT's stage 1 is not selected.
    sector = _sector(snapshot, "W")
    assert sector.relative_strength is not None
    assert canonical_numeric_text(sector.relative_strength) == "0.01696353"
    assert (sector.member_count, sector.above_count) == (1, 0)
    assert (sector.status, sector.reason_code) == (
        StageStatus.FAIL,
        ReasonCode.SECTOR_BREADTH_BELOW_MIN,
    )
    assert _outcome(_evaluation(snapshot, Stage.SECTOR, "T-FLAT")) == (
        StageStatus.FAIL,
        ReasonCode.SECTOR_NOT_SELECTED,
    )


# S3-ALL rises to index 178, is flat at 97.50 at index 179 and trades H 103.50 / L 91.50 /
# C 97.50 on 1,000,000 shares on all twenty base sessions (index 180..199); no membership.


def test_a_too_wide_base_is_reported_before_both_ratio_failures(
    snapshot: CandidateSnapshot,
) -> None:
    # A pin of "Status precedence", the width before both ratios. Width (103.50 - 91.50)/97.50
    # = 12/97.5 = 0.1230769230... > 0.12. Every true range is max(12.00, |103.50 - 97.50|,
    # |91.50 - 97.50|) = 12.00 (the previous close, 97.50 from index 179 on, lies inside the
    # range), so ATR5 = ATR20 = 12.00 and the ratio 1.00 > 0.75; V5 = V20 = 1,000,000, ratio
    # 1.00 > 0.8. All three fail; the width is checked first.
    stage = _evaluation(snapshot, Stage.CONSOLIDATION, "S3-ALL")
    assert _value(stage, "base_width_20") == "0.12307692"
    assert _value(stage, "atr_5") == "12.00000000"
    assert _value(stage, "atr_20") == "12.00000000"
    assert _value(stage, "atr_ratio_5_20") == "1.00000000"
    assert _value(stage, "volume_ratio_5_20") == "1.00000000"
    assert _outcome(stage) == (StageStatus.FAIL, ReasonCode.BASE_TOO_WIDE)


def test_a_failed_prior_stage_is_reported_before_the_pivot_distance(
    snapshot: CandidateSnapshot,
) -> None:
    # A pin of "Status precedence", a failed prior stage before the pivot distance. Stage 5
    # of S3-ALL: pivot max H over index 180..199 = 103.50, close 97.50, distance
    # (103.50 - 97.50)/103.50 = 6/103.5 = 0.0579710144... > 0.03, a failure on its own. The
    # prior stages: 1 and 2 UNKNOWN (no membership), 3 FAIL (above), 4 UNKNOWN (the 21
    # direction closes of index 179..199 are all 97.50: no up or down day, a zero
    # denominator). A FAIL among them is reported first, and no "prior_stages" is named.
    assert tuple(_outcome(_evaluation(snapshot, stage, "S3-ALL")) for stage in PRIOR_STAGES) == (
        (StageStatus.UNKNOWN, ReasonCode.SECTOR_MEMBERSHIP_UNKNOWN),
        (StageStatus.UNKNOWN, ReasonCode.SECTOR_MEMBERSHIP_UNKNOWN),
        (StageStatus.FAIL, ReasonCode.BASE_TOO_WIDE),
        (StageStatus.UNKNOWN, ReasonCode.ACCUMULATION_NO_DIRECTIONAL_VOLUME),
    )
    stage_five = _evaluation(snapshot, Stage.SETUP, "S3-ALL")
    assert _value(stage_five, "pivot") == "103.50000000"
    assert _value(stage_five, "close") == "97.50000000"
    assert _value(stage_five, "pivot_distance") == "0.05797101"
    assert _threshold(stage_five, "max_pivot_distance") == "0.03000000"
    assert _outcome(stage_five) == (StageStatus.FAIL, ReasonCode.PRIOR_STAGE_FAILED)
    assert stage_five.missing == ()


@pytest.mark.parametrize(
    ("memberships", "actions", "priors", "reason", "missing"),
    [
        # S5-PIVOT passes stages 1-4 as in the pivot-distance test, the empty corporate-action
        # tuple resolves, and only the expiry is missing
        pytest.param(
            (_membership("S5-PIVOT", "S"),),
            (),
            ((StageStatus.PASS, None),) * 4,
            ReasonCode.NEXT_SESSION_UNKNOWN,
            {"expires_at"},
            id="next-session-only",
        ),
        # no corporate-action source: the split status is unknown before the next session
        pytest.param(
            (_membership("S5-PIVOT", "S"),),
            None,
            ((StageStatus.PASS, None),) * 4,
            ReasonCode.CORPORATE_ACTIONS_UNKNOWN,
            {"split_resolved", "expires_at"},
            id="no-corporate-action-source",
        ),
        # no membership: stages 1 and 2 UNKNOWN sector_membership_unknown, none FAILs, so the
        # inherited unknown comes before the next session
        pytest.param(
            (),
            (),
            ((StageStatus.UNKNOWN, ReasonCode.SECTOR_MEMBERSHIP_UNKNOWN),) * 2
            + ((StageStatus.PASS, None),) * 2,
            ReasonCode.PRIOR_STAGE_UNKNOWN,
            {"prior_stages", "expires_at"},
            id="no-membership",
        ),
    ],
)
def test_stage_5_reports_prior_and_corporate_action_unknowns_before_the_next_session(
    setup: SetupDefinition,
    memberships: tuple[SectorMembership, ...],
    actions: tuple[CorporateActionRevision, ...] | None,
    priors: tuple[tuple[StageStatus, ReasonCode | None], ...],
    reason: ReasonCode,
    missing: set[str],
) -> None:
    # A pin of "Status precedence", the inherited and corporate-action unknowns before the missing
    # next session. The session list cut to 200 entries ends at the cutoff session (index 199), so
    # no next session exists and the expiry is unknown; the closed sessions and the bars are those
    # of the full list, and the stage 1-4 outcomes are asserted. Stage 5 names the expiry missing in
    # every case and reports the earlier unknown first. `missing` is asserted as a set under issue
    # #20's rule (V1 above), which issue #22 makes binding: no design or ADR text fixes its order.
    # A missing stage-5 feature (`bars_missing`) ranks after these unknowns: S6 of
    # `test_daily_funnel.py` pins that on values (issue #26, owner decision 1 of 2026-10-02).
    inputs = replace(_pivot_only(*memberships), sessions=SESSIONS[:200], corporate_actions=actions)
    result = evaluate_daily(inputs, setup, as_of=AS_OF, run=RUN)
    assert result.next_session_date is None
    outcomes = tuple(_outcome(_evaluation(result, stage, "S5-PIVOT")) for stage in PRIOR_STAGES)
    assert outcomes == priors
    stage_five = _evaluation(result, Stage.SETUP, "S5-PIVOT")
    assert _outcome(stage_five) == (StageStatus.UNKNOWN, reason)
    assert set(stage_five.missing) == missing
    assert result.watchlist == ()
