"""Independent references for the run persistence (migration 0005, `results.py`).

The finality table is the owner's decision, written here by hand as eleven (state, status,
reason) triples; the engine's `STAGE6_TRIPLES`, this list and the schema agree pairwise. The
schema rules are the migration DDL read as a specification and exercised with hand-written rows;
the vocabularies are also read from the migration text, without a database. The end-to-end run
is the fixture at the documented cutoffs: its event key is the `sha256sum` literal of
`test_reclaim.py`, the triggering revision is found by an independent SQL lookup of the `SYN-A1`
15:59Z raw minute, the stored document is re-hashed with the plain `json` module, and the result
hash is the golden master (worklog 2026-09-13).
"""

import contextlib
import hashlib
import itertools
import json
import re
from collections.abc import Iterator
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from enum import StrEnum
from pathlib import Path
from typing import Any

import pytest
from conftest import MIGRATIONS_DIR, fixed_run_context
from golden_master import BASELINE_RESULT_HASH
from psycopg import Connection, errors
from test_daily_funnel import _inputs, _missing_benchmark, _switch_definition
from test_momentum_breakout import AS_OF, SESSIONS, STOCKS, mb_inputs, move_and_base
from test_reclaim import _minute_bars
from test_setup_definition import CONTEXT, GATED, _with_definition_keys

from swing.calculation.contracts import (
    ContractError,
    make_calculation_run_manifest,
    make_dataset_manifest,
    make_dataset_manifest_input,
    make_extraction_run,
    make_ingestion_attempt,
    make_setup_version,
)
from swing.calculation.funnel import RunIdentity, evaluate_daily, output_contract_version
from swing.calculation.reasons import ReasonCode, ReclaimState, Stage, StageStatus
from swing.calculation.reclaim import STAGE6_TRIPLES, evaluate_reclaim
from swing.calculation.setup import SetupDefinition, setup_definition_from_document
from swing.calculation.types import (
    DatasetManifest,
    EvaluationResult,
    InputKind,
    PriceBasis,
    QualityStatus,
    ReclaimEvaluation,
    ReclaimInputs,
    ReclaimSnapshot,
    RunMode,
    SessionKind,
    Timeframe,
)
from swing.infrastructure.archive import RawArchive
from swing.infrastructure.database import (
    StoredRecordConflict,
    connect,
    ensure_instrument,
    ensure_setup_version,
    insert_dataset_manifest,
)
from swing.infrastructure.finality import derived_finality, stage6_finality
from swing.infrastructure.migrations import (
    MigrationApplyError,
    apply_migrations,
    discover_migrations,
)
from swing.infrastructure.results import persist_run, stored_run_for
from swing.infrastructure.settings import DatabaseSettings
from swing.infrastructure.setups import load_setup_file
from swing.ingestion.dataset import ingest_dataset, load_manifest
from swing.replay.original import (
    AttachedRun,
    attach_result,
    evaluate_recorded_inputs,
    resolve_recorded_inputs,
)
from swing.replay.record import (
    ReclaimConfiguration,
    RunConfiguration,
    RunExecution,
    RunRecord,
    make_run_record,
    run_configuration_hash,
    start_run_record,
)
from swing.runs import run_demo

ROOT = Path(__file__).resolve().parents[2]
FIXTURE_DIR = ROOT / "fixtures" / "demo"
MANIFEST = FIXTURE_DIR / "manifest.json"
SCHEMA_DIR = ROOT / "schemas"
CALENDAR_FILE = ROOT / "calendars" / "nyse-v1.json"
DAILY_AS_OF = datetime(2026, 8, 27, 20, 5, tzinfo=UTC)
RECLAIM_AS_OF = datetime(2026, 8, 28, 20, 5, tzinfo=UTC)
# the hand instant every fixture run is attached at, two seconds after `_record`'s start
FINISHED_AT = datetime(2026, 9, 13, 12, 0, 2, tzinfo=UTC)
# the fixture event of SYN-A1, `sha256sum` over its 329 canonical bytes (test_reclaim.py)
EVENT_KEY = "1aa36508894c7ced2c9ff03f323cad58f9dbf0d0c30a8a01fed8a54d4ecd4a59"
# the definition hash of setups/base_reclaim_v1.json, pinned in test_setup_definition.py
SETUP_DEFINITION_HASH = "ffaaf7a90ca06aeadef5a5419fd35a0473fd1f38bf5a129aec0123925908ca61"
CODE_REVISION = "0123456789abcdef0123456789abcdef01234567"
LOCK_HASH = "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
HEX = "ab" * 32

FINAL = {
    ("reclaimed", "pass", None),
    ("invalid", "fail", "base_broken"),
    ("invalid", "fail", "split_pending"),
    ("invalid", "fail", "split_unresolved"),
    ("expired", "fail", "session_ended"),
    # a gap exists only from the session's completeness instant on
    ("invalid", "fail", "interval_missing"),
}
OPEN = {
    ("wait_above", "unknown", "interval_pending"),
    ("above", "unknown", "interval_pending"),
    ("lost", "unknown", "interval_pending"),
    ("wait_above", "unknown", "session_unknown"),
    ("wait_above", "unknown", "corporate_actions_unknown"),
}
TRIPLES = sorted(FINAL | OPEN, key=str)


class _Rollback(Exception):
    """Raised inside a savepoint to undo an accepted row."""


# --- the finality table (pure) -------------------------------------------------------------


@pytest.mark.parametrize("triple", TRIPLES)
def test_the_finality_of_every_stage_6_triple_is_the_owner_decision(
    triple: tuple[str, str, str | None],
) -> None:
    state, status, reason = triple
    finality = stage6_finality(
        ReclaimState(state), StageStatus(status), None if reason is None else ReasonCode(reason)
    )
    assert finality is (triple in FINAL)


def test_a_triple_the_engine_never_produces_is_refused_not_guessed() -> None:
    with pytest.raises(ContractError):
        stage6_finality(ReclaimState.RECLAIMED, StageStatus.FAIL, None)
    with pytest.raises(ContractError):
        stage6_finality(ReclaimState.EXPIRED, StageStatus.UNKNOWN, ReasonCode.INTERVAL_PENDING)
    with pytest.raises(ContractError):
        stage6_finality(ReclaimState.INVALID, StageStatus.FAIL, ReasonCode.BARS_MISSING)


def _hand_evaluation(
    instrument_id: str, state: ReclaimState, status: StageStatus, reason: ReasonCode | None
) -> ReclaimEvaluation:
    """A row whose id and (state, status, reason) are all the finality reads; the rest is filler."""
    return ReclaimEvaluation(
        instrument_id=instrument_id,
        rank=1,
        state=state,
        status=status,
        reason_code=reason,
        missing=(),
        intervals_expected=13,
        intervals_available=0,
        bars=(),
        events=(),
    )


def test_a_snapshot_finality_is_keyed_by_instrument_and_empty_without_one() -> None:
    at = datetime(2026, 9, 9, 20, 0, tzinfo=UTC)
    snapshot = ReclaimSnapshot(
        as_of=at,
        session_date=date(2026, 9, 9),
        calculation_run_id="run-hand",
        created_at=at,
        feed="fixture",
        price_basis=PriceBasis.RAW,
        timeframe=Timeframe.THIRTY_MINUTE,
        evaluations=(
            _hand_evaluation("A", ReclaimState.RECLAIMED, StageStatus.PASS, None),
            _hand_evaluation(
                "B", ReclaimState.WAIT_ABOVE, StageStatus.UNKNOWN, ReasonCode.INTERVAL_PENDING
            ),
        ),
        events=(),
    )
    assert derived_finality(snapshot) == {"A": True, "B": False}
    assert derived_finality(None) == {}


def _hand_snapshot(*evaluations: ReclaimEvaluation) -> ReclaimSnapshot:
    at = datetime(2026, 9, 9, 20, 0, tzinfo=UTC)
    return ReclaimSnapshot(
        as_of=at,
        session_date=date(2026, 9, 9),
        calculation_run_id="run-hand",
        created_at=at,
        feed="fixture",
        price_basis=PriceBasis.RAW,
        timeframe=Timeframe.THIRTY_MINUTE,
        evaluations=evaluations,
        events=(),
    )


def test_a_snapshot_row_the_engine_never_produces_is_refused_not_dropped() -> None:
    snapshot = _hand_snapshot(
        _hand_evaluation("A", ReclaimState.RECLAIMED, StageStatus.PASS, None),
        _hand_evaluation("C", ReclaimState.INVALID, StageStatus.FAIL, ReasonCode.BARS_MISSING),
    )
    with pytest.raises(
        ContractError, match=r"^stage 6 never produces \(invalid, fail, bars_missing\)"
    ):
        derived_finality(snapshot)


def test_a_snapshot_naming_an_instrument_twice_is_refused_not_keyed_by_its_last_row() -> None:
    reclaimed = _hand_evaluation("A", ReclaimState.RECLAIMED, StageStatus.PASS, None)
    pending = _hand_evaluation(
        "A", ReclaimState.WAIT_ABOVE, StageStatus.UNKNOWN, ReasonCode.INTERVAL_PENDING
    )
    for twice in ((reclaimed, pending), (reclaimed, reclaimed)):
        with pytest.raises(ContractError, match=r"^the reclaim snapshot names A more than once$"):
            derived_finality(_hand_snapshot(*twice))


# --- the 0005 schema rules, on hand-written rows ---------------------------------------------


def _migrated(connection: Connection[tuple[Any, ...]]) -> None:
    apply_migrations(connection, discover_migrations(MIGRATIONS_DIR))


@pytest.mark.postgres
def test_the_run_for_a_session_is_found_by_its_snapshot_s_session(
    isolated_database: DatabaseSettings, tmp_path: Path
) -> None:
    """The leader_reclaim fixture's run is stored for its `d`, 2026-08-13 (its README), as the
    first run `fixed_run_context` mints; neither the next session nor another setup has one."""
    with connect(isolated_database) as connection:
        _migrated(connection)
    run_demo(
        manifest=ROOT / "fixtures" / "leader_reclaim" / "manifest.json",
        output=tmp_path / "demo",
        raw_dir=tmp_path / "raw",
        schema_dir=SCHEMA_DIR,
        setup_path=ROOT / "setups" / "leader_reclaim_v1.json",
        calendar_path=CALENDAR_FILE,
        settings=isolated_database,
        context=fixed_run_context(),
    )
    with connect(isolated_database) as connection:
        found = stored_run_for(
            connection, setup_id="leader_reclaim", session_date=date(2026, 8, 13)
        )
        assert found == "run-fixed-1"
        assert (
            stored_run_for(connection, setup_id="leader_reclaim", session_date=date(2026, 8, 14))
            is None
        )
        assert (
            stored_run_for(connection, setup_id="base_reclaim_v1", session_date=date(2026, 8, 13))
            is None
        )


def _hand_run(connection: Connection[tuple[Any, ...]], run_id: str = "run-hand") -> None:
    """A minimal run with one setup instance, written by SQL as test_core_storage does."""
    with connection.transaction():
        connection.execute(
            "INSERT INTO instrument (instrument_id, instrument_type, currency) "
            "VALUES ('AAPL-SYN', 'common_stock', 'USD') ON CONFLICT DO NOTHING"
        )
        connection.execute(
            "INSERT INTO dataset_manifest (manifest_hash, dataset_id, dataset_version, "
            "coverage_start, coverage_end, numeric_policy_version, time_policy_version, "
            "canonical_document) VALUES (%s, 'hand', '1', '2026-09-08', '2026-09-08', "
            "'decimal-v1', 'utc-v1', '{}') ON CONFLICT DO NOTHING",
            (HEX,),
        )
        connection.execute(
            "INSERT INTO setup_version (setup_id, setup_version, definition_hash, approved_by, "
            "effective_from) VALUES ('base_reclaim', 'v1', %s, NULL, '2025-08-15T00:00:00Z') "
            "ON CONFLICT DO NOTHING",
            (HEX,),
        )
        connection.execute(
            "INSERT INTO calculation_run (calculation_run_id, manifest_hash, run_mode, as_of, "
            "dataset_manifest_hash, setup_id, setup_version, setup_definition_hash, "
            "code_revision, code_revision_dirty, dependency_lock_hash, configuration_hash, "
            "numeric_policy_version, time_policy_version, calendar_version, tzdata_version, "
            "canonical_output_contract_version, started_at, canonical_document) "
            "VALUES (%s, %s, 1, '2026-09-08T20:05:00Z', %s, 'base_reclaim', 'v1', %s, %s, "
            "false, %s, %s, 'decimal-v1', 'utc-v1', NULL, NULL, 'canonical-output-v1', "
            "'2026-09-08T20:06:00Z', '{}')",
            (run_id, HEX, HEX, HEX, CODE_REVISION, HEX, HEX),
        )
        connection.execute(
            "INSERT INTO setup_instance (setup_instance_id, setup_id, setup_version, "
            "instrument_id, calculation_run_id, pivot, invalidation_boundary, epsilon, as_of, "
            "created_at, expires_at) VALUES (%s, 'base_reclaim', 'v1', 'AAPL-SYN', %s, 100, 97, "
            "0.17, '2026-09-08T20:05:00Z', '2026-09-08T20:06:00Z', '2026-09-09T20:00:00Z')",
            (f"{run_id}:AAPL-SYN", run_id),
        )


_RECLAIM_INSERT = (
    "INSERT INTO reclaim_evaluation (calculation_run_id, instrument_id, setup_instance_id, rank, "
    "as_of, state, status, reason_code, missing, intervals_expected, intervals_available, "
    "is_final) VALUES ('run-hand', 'AAPL-SYN', 'run-hand:AAPL-SYN', 1, '2026-09-09T20:05:00Z', "
    "%s, %s, %s, %s, 13, 13, %s)"
)


def _missing(status: str, reason: str | None) -> list[str]:
    return (
        ["2026-09-09T19:30:00.000000Z"]
        if status == "unknown" or reason == "interval_missing"
        else []
    )


@pytest.mark.postgres
def test_every_stage_6_triple_is_stored_with_its_own_finality_and_refused_with_the_other(
    db_connection: Connection[tuple[Any, ...]],
) -> None:
    _migrated(db_connection)
    _hand_run(db_connection)
    for triple in TRIPLES:
        state, status, reason = triple
        final = triple in FINAL
        with pytest.raises(_Rollback), db_connection.transaction():
            db_connection.execute(
                _RECLAIM_INSERT, (state, status, reason, _missing(status, reason), final)
            )
            raise _Rollback
        with pytest.raises(errors.CheckViolation), db_connection.transaction():
            db_connection.execute(
                _RECLAIM_INSERT, (state, status, reason, _missing(status, reason), not final)
            )


@pytest.mark.postgres
@pytest.mark.parametrize(
    ("row", "violation"),
    [
        (("invalid", "fail", None, [], False), errors.CheckViolation),
        (("invalid", "fail", "made_up", [], False), errors.CheckViolation),
        (("reclaimed", "fail", "base_broken", [], True), errors.CheckViolation),
        (("wait_above", "unknown", "interval_pending", [], False), errors.CheckViolation),
        (("expired", "fail", "session_ended", [], None), errors.NotNullViolation),
        ((None, "fail", "session_ended", [], True), errors.NotNullViolation),
        (("expired", "fail", "session_ended", None, True), errors.NotNullViolation),
    ],
)
def test_the_schema_refuses_a_stage_6_row_the_engine_cannot_produce(
    db_connection: Connection[tuple[Any, ...]],
    row: tuple[Any, ...],
    violation: type[Exception],
) -> None:
    _migrated(db_connection)
    _hand_run(db_connection)
    with pytest.raises(violation), db_connection.transaction():
        db_connection.execute(_RECLAIM_INSERT, row)


@pytest.mark.postgres
def test_the_schema_refuses_a_stage_6_pass_that_names_a_missing_interval(
    db_connection: Connection[tuple[Any, ...]],
) -> None:
    """A pass misses nothing, on stage 6 as on the funnel."""
    _migrated(db_connection)
    _hand_run(db_connection)
    row = ("reclaimed", "pass", None, ["2026-09-09T19:30:00.000000Z"], True)
    with pytest.raises(errors.CheckViolation, match="reclaim_evaluation_complete"):
        with db_connection.transaction():
            db_connection.execute(_RECLAIM_INSERT, row)


_FUNNEL_INSERT = (
    "INSERT INTO funnel_evaluation (calculation_run_id, instrument_id, stage, status, "
    "reason_code, missing) VALUES ('run-hand', 'AAPL-SYN', %s, %s, %s, %s)"
)


@pytest.mark.postgres
def test_the_schema_holds_the_funnel_status_rules(
    db_connection: Connection[tuple[Any, ...]],
) -> None:
    _migrated(db_connection)
    _hand_run(db_connection)
    accepted = [
        ("universe", "pass", None, []),
        ("sector", "fail", "sector_not_selected", []),
        ("leader", "fail", "leader_below_cut", ["relative_return_60"]),
        ("consolidation", "unknown", "bars_missing", ["atr_20"]),
    ]
    for row in accepted:
        with db_connection.transaction():
            db_connection.execute(_FUNNEL_INSERT, row)
    refused = [
        ("accumulation", "pass", "accumulation_below_min", []),  # a pass carries no reason
        ("accumulation", "pass", None, ["up_volume"]),  # a pass misses nothing
        ("accumulation", "unknown", "bars_missing", []),  # an unknown names what is missing
        ("accumulation", "fail", None, []),  # a fail names its reason
        ("accumulation", "fail", "interval_pending", []),  # a stage-6 code is not a stage code
        ("reclaim", "fail", "bars_missing", []),  # not a funnel stage
    ]
    for row in refused:
        with pytest.raises(errors.CheckViolation), db_connection.transaction():
            db_connection.execute(_FUNNEL_INSERT, row)


STAGE_6_ONLY = {
    "base_broken",
    "interval_missing",
    "interval_pending",
    "session_ended",
    "session_unknown",
}
STAGE_6_CODES = {reason for _, _, reason in FINAL | OPEN if reason is not None}
FINAL_INVALID = {"base_broken", "split_pending", "split_unresolved", "interval_missing"}


@pytest.mark.postgres
def test_the_stored_reason_vocabularies_follow_the_engine_reason_codes(
    db_connection: Connection[tuple[Any, ...]],
) -> None:
    """A stage-6-only code is refused on a funnel row; only the eight stage-6 codes of the
    finality table are accepted on a stage-6 row (tried as an INVALID failure)."""
    _migrated(db_connection)
    _hand_run(db_connection)
    assert len(STAGE_6_CODES) == 8
    for code in ReasonCode:
        funnel_row: tuple[object, ...] = ("setup", "fail", code.value, [])
        stage_6_row: tuple[object, ...] = (
            "invalid",
            "fail",
            code.value,
            [],
            code.value in FINAL_INVALID,
        )
        for insert, row, accepted in (
            (_FUNNEL_INSERT, funnel_row, code.value not in STAGE_6_ONLY),
            (_RECLAIM_INSERT, stage_6_row, code.value in STAGE_6_CODES),
        ):
            if accepted:
                with pytest.raises(_Rollback), db_connection.transaction():
                    db_connection.execute(insert, row)
                    raise _Rollback
            else:
                with pytest.raises(errors.CheckViolation), db_connection.transaction():
                    db_connection.execute(insert, row)


# --- the same vocabularies read from the migration text, without a database -------------------

# 0002 lists two vocabularies the code holds only inside a contract constructor; they are
# written here by hand from its error texts ("status must be 'succeeded' or 'rejected'",
# "extractor_type must be 'fixture' or 'llm'"). `claim.review_status` has no code vocabulary
# and no constructor: `insert_claim` takes any text and the CHECK alone decides, so its list
# is named here and its values are not pinned.
ATTEMPT_STATUSES = ["succeeded", "rejected"]
EXTRACTOR_TYPES = ["fixture", "llm"]
UNMIRRORED = "claim.review_status"
# 0005 created the finality CHECK with `interval_missing` still open; 0006 replaced it
SUPERSEDED_FINAL_INVALID = FINAL_INVALID - {"interval_missing"}
# 0007, 0008, 0009, 0011 and 0012 each replaced the funnel-reason CHECK with these codes added
# (the stage-1 cut, the stage-2 EMA trend, the two stage-5 market legs, the two universe index
# reasons, the six of the gates `move_and_base`), so each earlier immutable list is superseded
ADDED_BY_0007 = {"sector_cut_unknown"}
ADDED_BY_0008 = {"trend_close_not_above_ema"}
ADDED_BY_0009 = {"market_index_not_above_ema", "market_volatility_not_below_max"}
ADDED_BY_0011 = {"universe_not_index_member", "index_membership_unknown"}
ADDED_BY_0012 = {
    "move_below_min",
    "lows_not_higher",
    "close_not_above_average",
    "average_not_rising",
    "stop_width_not_positive",
    "stop_wider_than_adr",
}

_TABLE_STATEMENT = re.compile(r"\s*(?:CREATE|ALTER) TABLE (\w+)")
_IN_LIST = re.compile(r"\b(\w+) IN \(([^()]*)\)")
_FINAL_BRANCH = re.compile(
    r"state = '(\w+)'(?:\s+AND reason_code IS NOT NULL\s+AND reason_code"
    r" (?:= '(\w+)'|IN \(([^()]*)\)))?"
)
_VALUE = re.compile(r"[^\s,']+")

type Vocabularies = list[tuple[str, list[str] | None]]


def _statements(sql: str) -> list[str]:
    """The statements of a migration text without its `--` comments; no quoted literal of
    0001-0012 holds `;`, `--`, a space or a comma (measured)."""
    return re.sub(r"--[^\n]*", "", sql).split(";")


def _sql_vocabularies(sql: str) -> Vocabularies:
    """Every `column IN (...)` list as ("table.column", sorted values), in file order; the
    table is the one its CREATE or ALTER TABLE statement names, "?" outside such a statement."""
    read: Vocabularies = []
    for statement in _statements(sql):
        table = _TABLE_STATEMENT.match(statement)
        for column, body in _IN_LIST.findall(statement):
            name = f"{'?' if table is None else table.group(1)}.{column}"
            read.append((name, None if name == UNMIRRORED else sorted(_VALUE.findall(body))))
    return read


def _sql_final_outcomes(sql: str) -> set[tuple[str, str | None]]:
    """The (state, reason) pairs the finality CHECK of a migration text calls final. Its
    `reclaimed` branch names no reason: `reclaim_evaluation_pass` and
    `reclaim_evaluation_reason` leave a reclaimed row only the NULL reason."""
    [check] = [s.split("is_final = (")[1] for s in _statements(sql) if "is_final = (" in s]
    outcomes: set[tuple[str, str | None]] = set()
    for state, reason, reasons in _FINAL_BRANCH.findall(check):
        named: list[str | None] = [reason] if reason else [*_VALUE.findall(reasons)]
        outcomes.update((state, one) for one in named or [None])
    return outcomes


def _sorted_values(vocabulary: type[StrEnum]) -> list[str]:
    return sorted(member.value for member in vocabulary)


def _code_vocabularies() -> dict[str, Vocabularies]:
    """What each migration must list: the code vocabulary each column mirrors. The funnel list is
    every `ReasonCode` that is not stage-6-only (0012; each earlier list lacks the `ADDED_BY_*`
    codes of the later ones), the stage-6 list the eight codes of the hand-written triples."""
    statuses = _sorted_values(StageStatus)
    reasons = {code.value for code in ReasonCode}
    return {
        "0001_core.sql": [
            ("market_session.session_kind", _sorted_values(SessionKind)),
            ("bar_revision.timeframe", _sorted_values(Timeframe)),
            ("bar_revision.price_basis", _sorted_values(PriceBasis)),
            ("bar_revision.quality_status", _sorted_values(QualityStatus)),
            ("calculation_run.run_mode", sorted(str(int(mode)) for mode in RunMode)),
            ("feature_value.status", statuses),
        ],
        "0002_ingestion_text.sql": [
            ("ingestion_attempt.status", sorted(ATTEMPT_STATUSES)),
            ("extraction_run.extractor_type", sorted(EXTRACTOR_TYPES)),
            (UNMIRRORED, None),
        ],
        "0005_run_results.sql": [
            ("funnel_evaluation.stage", _sorted_values(Stage)),
            ("funnel_evaluation.status", statuses),
            (
                "funnel_evaluation.reason_code",
                sorted(
                    reasons
                    - STAGE_6_ONLY
                    - ADDED_BY_0007
                    - ADDED_BY_0008
                    - ADDED_BY_0009
                    - ADDED_BY_0011
                    - ADDED_BY_0012
                ),
            ),
            ("reclaim_evaluation.state", _sorted_values(ReclaimState)),
            ("reclaim_evaluation.status", statuses),
            ("reclaim_evaluation.reason_code", sorted(STAGE_6_CODES)),
            ("reclaim_evaluation.reason_code", sorted(SUPERSEDED_FINAL_INVALID)),
        ],
        "0006_stage6_completeness.sql": [
            ("reclaim_evaluation.reason_code", sorted(FINAL_INVALID)),
        ],
        "0007_sector_cut_unknown.sql": [
            (
                "funnel_evaluation.reason_code",
                sorted(
                    reasons
                    - STAGE_6_ONLY
                    - ADDED_BY_0008
                    - ADDED_BY_0009
                    - ADDED_BY_0011
                    - ADDED_BY_0012
                ),
            ),
        ],
        "0008_trend_close_not_above_ema.sql": [
            (
                "funnel_evaluation.reason_code",
                sorted(reasons - STAGE_6_ONLY - ADDED_BY_0009 - ADDED_BY_0011 - ADDED_BY_0012),
            ),
        ],
        "0009_market_gate.sql": [
            (
                "funnel_evaluation.reason_code",
                sorted(reasons - STAGE_6_ONLY - ADDED_BY_0011 - ADDED_BY_0012),
            ),
        ],
        "0011_index_membership.sql": [
            ("funnel_evaluation.reason_code", sorted(reasons - STAGE_6_ONLY - ADDED_BY_0012)),
        ],
        "0012_move_and_base.sql": [
            ("funnel_evaluation.reason_code", sorted(reasons - STAGE_6_ONLY)),
        ],
    }


def _classified() -> dict[tuple[str, str, str | None], bool]:
    """Every triple the public `stage6_finality` classifies, tried over the whole vocabulary."""
    classified: dict[tuple[str, str, str | None], bool] = {}
    for state, status, reason in itertools.product(ReclaimState, StageStatus, (None, *ReasonCode)):
        with contextlib.suppress(ContractError):
            triple = (state.value, status.value, None if reason is None else reason.value)
            classified[triple] = stage6_finality(state, status, reason)
    return classified


def test_every_migration_vocabulary_is_the_code_vocabulary_it_mirrors() -> None:
    """A code member without an SQL value and an SQL value without a code member both fail
    here, and so does an `IN` list of a later migration that this table does not name."""
    expected = _code_vocabularies()
    names = [path.name for path in sorted(MIGRATIONS_DIR.glob("0*.sql"))]
    assert set(expected) <= set(names)
    # 6 + 3 + 7 + 1 + 1 + 1 + 1 + 1 + 1 lists, counted by hand in the nine files
    assert sum(len(lists) for lists in expected.values()) == 22
    for name in names:
        read = _sql_vocabularies((MIGRATIONS_DIR / name).read_text(encoding="utf-8"))
        assert read == expected.get(name, []), name


def test_the_code_classifies_the_eleven_hand_triples_and_no_other() -> None:
    assert _classified() == {triple: triple in FINAL for triple in FINAL | OPEN}


def test_the_engine_declares_the_eleven_hand_triples_and_no_other() -> None:
    """The stage-6 outcomes `reclaim.py` declares are the hand triples: with the test above, the
    engine, this list and the finality table agree pairwise. Each member is checked
    against its own enum first, so a member of the wrong type fails by name."""
    for state, status, reason in STAGE6_TRIPLES:
        assert isinstance(state, ReclaimState)
        assert isinstance(status, StageStatus)
        assert reason is None or isinstance(reason, ReasonCode)
    declared = {
        (state.value, status.value, None if reason is None else reason.value)
        for state, status, reason in STAGE6_TRIPLES
    }
    assert declared == FINAL | OPEN


def test_the_finality_check_calls_final_what_the_code_calls_final() -> None:
    """0006 against the six final rows; 0005 held the same rule without `interval_missing`."""
    final = {(state, reason) for state, _, reason in FINAL}
    assert final == {(s, r) for (s, _, r), is_final in _classified().items() if is_final}
    current = _sql_final_outcomes(
        (MIGRATIONS_DIR / "0006_stage6_completeness.sql").read_text(encoding="utf-8")
    )
    assert current == final
    assert not current & {(state, reason) for state, _, reason in OPEN}
    superseded = _sql_final_outcomes(
        (MIGRATIONS_DIR / "0005_run_results.sql").read_text(encoding="utf-8")
    )
    assert superseded == final - {("invalid", "interval_missing")}


def test_the_hand_listed_0002_vocabularies_are_what_the_constructors_accept() -> None:
    instant = datetime(2026, 9, 8, 20, 0, tzinfo=UTC)

    def attempt(status: str) -> str:
        return make_ingestion_attempt(
            raw_object_hash=HEX,
            input_kind=InputKind.BAR_FILE,
            feed="fixture",
            grammar_version="fixture-csv-v1",
            started_at=instant,
            finished_at=instant,
            status=status,
            rows_read=0,
            revisions_inserted=0,
            revisions_existing=0,
            error="refused" if status == "rejected" else None,
        ).status

    def extraction(extractor_type: str) -> str:
        named = None if extractor_type == "fixture" else "named"
        return make_extraction_run(
            extraction_run_id="run-hand",
            extractor_type=extractor_type,
            model_identity=named,
            prompt_version=named,
            schema_version="v1",
            input_hash=HEX,
            output_hash=HEX,
            started_at=instant,
            finished_at=instant,
        ).extractor_type

    assert [attempt(status) for status in ATTEMPT_STATUSES] == ATTEMPT_STATUSES
    assert [extraction(kind) for kind in EXTRACTOR_TYPES] == EXTRACTOR_TYPES
    with pytest.raises(ContractError, match="status must be 'succeeded' or 'rejected'"):
        attempt("pending")
    with pytest.raises(ContractError, match="extractor_type must be 'fixture' or 'llm'"):
        extraction("human")


@pytest.mark.postgres
def test_0006_refuses_a_stored_open_interval_missing_row(
    db_connection: Connection[tuple[Any, ...]],
) -> None:
    """0006 validates the rows already stored, so a row kept open under the 0005
    rule stops it, naming the constraint and PostgreSQL's row validation (a 0006 failing on
    its DROP or its ADD would name the constraint too), and nothing of it is applied."""
    migrations = discover_migrations(MIGRATIONS_DIR)
    apply_migrations(db_connection, [m for m in migrations if m.version <= 5])
    _hand_run(db_connection)
    open_gap = ("invalid", "fail", "interval_missing", ["2026-09-09T19:30:00.000000Z"], False)
    with db_connection.transaction():
        db_connection.execute(_RECLAIM_INSERT, open_gap)
    with pytest.raises(
        MigrationApplyError,
        match="0006_stage6_completeness.*reclaim_evaluation_finality.*violated by some row",
    ):
        apply_migrations(db_connection, migrations)
    with db_connection.transaction():
        versions = db_connection.execute("SELECT max(version) FROM schema_migration").fetchone()
    assert versions == (5,)


@pytest.mark.postgres
def test_0007_stores_the_stage_1_cut_unknown_row_the_0005_vocabulary_refuses(
    db_connection: Connection[tuple[Any, ...]],
) -> None:
    """The 0005 vocabulary CHECK (PostgreSQL names it `funnel_evaluation_reason_code_check`)
    refuses the row; the second apply stops at 0007, so a later migration leaves the slice exact."""
    migrations = discover_migrations(MIGRATIONS_DIR)
    apply_migrations(db_connection, [m for m in migrations if m.version <= 6])
    _hand_run(db_connection)
    row = ("sector", "unknown", "sector_cut_unknown", ["sector_selection"])
    with pytest.raises(errors.CheckViolation, match="funnel_evaluation_reason_code_check"):
        with db_connection.transaction():
            db_connection.execute(_FUNNEL_INSERT, row)
    outcomes = apply_migrations(db_connection, [m for m in migrations if m.version <= 7])
    assert [(o.version, o.name, o.status) for o in outcomes[5:]] == [
        (6, "stage6_completeness", "skipped"),
        (7, "sector_cut_unknown", "applied"),
    ]
    with db_connection.transaction():
        db_connection.execute(_FUNNEL_INSERT, row)
    with db_connection.transaction():
        stored = db_connection.execute(
            "SELECT status, reason_code, missing FROM funnel_evaluation WHERE stage = 'sector'"
        ).fetchall()
    assert stored == [("unknown", "sector_cut_unknown", ["sector_selection"])]


@pytest.mark.postgres
def test_0008_stores_the_stage_2_ema_row_the_0007_vocabulary_refuses(
    db_connection: Connection[tuple[Any, ...]],
) -> None:
    """The 0007 vocabulary CHECK refuses a stage-2 FAIL `trend_close_not_above_ema`; 0008 replaces
    it, and the second apply stops at 0008, as in the 0007 test."""
    migrations = discover_migrations(MIGRATIONS_DIR)
    apply_migrations(db_connection, [m for m in migrations if m.version <= 7])
    _hand_run(db_connection)
    row: tuple[str, str, str, list[str]] = ("leader", "fail", "trend_close_not_above_ema", [])
    with pytest.raises(errors.CheckViolation, match="funnel_evaluation_reason_code_check"):
        with db_connection.transaction():
            db_connection.execute(_FUNNEL_INSERT, row)
    outcomes = apply_migrations(db_connection, [m for m in migrations if m.version <= 8])
    assert [(o.version, o.name, o.status) for o in outcomes[6:]] == [
        (7, "sector_cut_unknown", "skipped"),
        (8, "trend_close_not_above_ema", "applied"),
    ]
    with db_connection.transaction():
        db_connection.execute(_FUNNEL_INSERT, row)
    with db_connection.transaction():
        stored = db_connection.execute(
            "SELECT status, reason_code, missing FROM funnel_evaluation WHERE stage = 'leader'"
        ).fetchall()
    assert stored == [("fail", "trend_close_not_above_ema", [])]


@pytest.mark.postgres
def test_0009_stores_the_stage_5_market_rows_the_0008_vocabulary_refuses(
    db_connection: Connection[tuple[Any, ...]],
) -> None:
    """The 0008 vocabulary CHECK refuses both stage-5 market reasons; 0009 replaces it. The two
    rows share the funnel key, so each is stored, read back and rolled back on its own."""
    migrations = discover_migrations(MIGRATIONS_DIR)
    apply_migrations(db_connection, [m for m in migrations if m.version <= 8])
    _hand_run(db_connection)
    rows: list[tuple[str, str, str, list[str]]] = [
        ("setup", "fail", code, []) for code in sorted(ADDED_BY_0009)
    ]
    for row in rows:
        with pytest.raises(errors.CheckViolation, match="funnel_evaluation_reason_code_check"):
            with db_connection.transaction():
                db_connection.execute(_FUNNEL_INSERT, row)
    outcomes = apply_migrations(db_connection, [m for m in migrations if m.version <= 9])
    assert [(o.version, o.name, o.status) for o in outcomes[7:]] == [
        (8, "trend_close_not_above_ema", "skipped"),
        (9, "market_gate", "applied"),
    ]
    for row in rows:
        with pytest.raises(_Rollback), db_connection.transaction():
            db_connection.execute(_FUNNEL_INSERT, row)
            stored = db_connection.execute(
                "SELECT status, reason_code, missing FROM funnel_evaluation WHERE stage = 'setup'"
            ).fetchall()
            assert stored == [row[1:]]
            raise _Rollback


@pytest.mark.postgres
def test_0011_stores_the_universe_index_rows_the_0009_vocabulary_refuses(
    db_connection: Connection[tuple[Any, ...]],
) -> None:
    """The 0009 vocabulary CHECK, still in force at 0010, refuses both universe index reasons;
    0011 replaces it; each row is stored, read back and rolled back alone, as in the 0009 test."""
    migrations = discover_migrations(MIGRATIONS_DIR)
    apply_migrations(db_connection, [m for m in migrations if m.version <= 10])
    _hand_run(db_connection)
    rows: list[tuple[str, str, str, list[str]]] = [
        ("universe", "fail", "universe_not_index_member", []),
        ("universe", "unknown", "index_membership_unknown", ["index_membership"]),
    ]
    assert {row[2] for row in rows} == ADDED_BY_0011
    for row in rows:
        with pytest.raises(errors.CheckViolation, match="funnel_evaluation_reason_code_check"):
            with db_connection.transaction():
                db_connection.execute(_FUNNEL_INSERT, row)
    outcomes = apply_migrations(db_connection, [m for m in migrations if m.version <= 11])
    assert [(o.version, o.name, o.status) for o in outcomes[9:]] == [
        (10, "nullable_watchlist_values", "skipped"),
        (11, "index_membership", "applied"),
    ]
    for row in rows:
        with pytest.raises(_Rollback), db_connection.transaction():
            db_connection.execute(_FUNNEL_INSERT, row)
            stored = db_connection.execute(
                "SELECT status, reason_code, missing FROM funnel_evaluation "
                "WHERE stage = 'universe'"
            ).fetchall()
            assert stored == [row[1:]]
            raise _Rollback


def _seven_stock_run() -> AttachedRun:
    """test_momentum_breakout's seven stocks under its definition at its cutoff, attached to a
    daily-only record built here over a hand dataset manifest naming them."""
    setup = move_and_base()
    dataset = make_dataset_manifest(
        dataset_id="momentum-breakout-hand",
        dataset_version="1",
        coverage_start=SESSIONS[0].session_date,
        coverage_end=SESSIONS[5].session_date,
        feed="hand",
        instrument_ids=sorted(STOCKS),
        inputs=[
            make_dataset_manifest_input(
                input_kind="bar_file", input_ref="bars/hand.csv", content_hash=HEX
            )
        ],
        numeric_policy_version="decimal-v1",
        time_policy_version="utc-v1",
    )
    configuration = RunConfiguration(
        snapshot_as_of=AS_OF,
        feed="hand",
        benchmark_instrument_id="BM",
        sector_proxies={},
        calendar_hash=HEX,
        corporate_actions_hash=HEX,
        reclaim=None,
    )
    started = AS_OF + timedelta(minutes=1)
    record = make_run_record(
        manifest=make_calculation_run_manifest(
            run_mode=RunMode.ORIGINAL,
            as_of=AS_OF,
            dataset_manifest_hash=dataset.manifest_hash,
            setup_id=setup.setup_id,
            setup_version=setup.setup_version,
            setup_definition_hash=setup.definition_hash,
            code_revision=CODE_REVISION,
            code_revision_dirty=False,
            dependency_lock_hash=LOCK_HASH,
            configuration_hash=run_configuration_hash(configuration),
            numeric_policy_version="decimal-v1",
            time_policy_version="utc-v1",
            calendar_version="nyse-v1",
            tzdata_version="2026c",
            canonical_output_contract_version=output_contract_version(setup),
        ),
        execution=RunExecution(
            calculation_run_id="run-seven", started_at=started, finished_at=None
        ),
        configuration=configuration,
        dataset_manifest=dataset,
        result_hash=None,
    )
    run = RunIdentity(
        calculation_run_id="run-seven",
        dataset_manifest_hash=dataset.manifest_hash,
        created_at=started,
    )
    snapshot = evaluate_daily(mb_inputs(), setup, as_of=AS_OF, run=run)
    return attach_result(
        record,
        EvaluationResult(snapshot=snapshot, reclaim=None),
        setup,
        finished_at=started + timedelta(minutes=1),
    )


@pytest.mark.postgres
def test_0012_stores_a_move_and_base_run_and_the_form_s_reasons(
    db_connection: Connection[tuple[Any, ...]],
) -> None:
    """At 0011 the seven-stock `canonical-output-v3` run's one transaction stores nothing: its
    rows have no sector and no relative return, which 0005 holds NOT NULL. 0012 makes both
    nullable and adds the form's six reasons, each refused at 0011 and stored at 0012 on a hand
    row, read back and rolled back alone; the run then stores whole under its own hash, its rows
    MB-1 and MB-2 (test_momentum_breakout's cases 1 and 2), its 42 evaluations the seven
    stocks' universe and stages 1 to 5."""
    migrations = discover_migrations(MIGRATIONS_DIR)
    apply_migrations(db_connection, [m for m in migrations if m.version <= 11])
    attached = _seven_stock_run()
    with db_connection.transaction():
        for instrument in mb_inputs().instruments:
            ensure_instrument(db_connection, instrument)
        insert_dataset_manifest(db_connection, attached.record.dataset_manifest)
    with pytest.raises(errors.NotNullViolation, match='column "sector"'):
        persist_run(db_connection, attached=attached)
    by_run = "WHERE calculation_run_id = 'run-seven'"
    with db_connection.transaction():
        assert _count(db_connection, f"SELECT count(*) FROM calculation_run {by_run}") == 0
    _hand_run(db_connection)
    rows: list[tuple[str, str, str, list[str]]] = [
        ("leader", "fail", "move_below_min", []),
        ("consolidation", "fail", "lows_not_higher", []),
        ("consolidation", "fail", "close_not_above_average", []),
        ("consolidation", "fail", "average_not_rising", []),
        ("setup", "fail", "stop_width_not_positive", []),
        ("setup", "fail", "stop_wider_than_adr", []),
    ]
    assert {row[2] for row in rows} == ADDED_BY_0012
    for row in rows:
        with pytest.raises(errors.CheckViolation, match="funnel_evaluation_reason_code_check"):
            with db_connection.transaction():
                db_connection.execute(_FUNNEL_INSERT, row)
    outcomes = apply_migrations(db_connection, [m for m in migrations if m.version <= 12])
    assert [(o.version, o.name, o.status) for o in outcomes[10:]] == [
        (11, "index_membership", "skipped"),
        (12, "move_and_base", "applied"),
    ]
    for row in rows:
        with pytest.raises(_Rollback), db_connection.transaction():
            db_connection.execute(_FUNNEL_INSERT, row)
            stored = db_connection.execute(
                "SELECT stage, status, reason_code, missing FROM funnel_evaluation "
                "WHERE calculation_run_id = 'run-hand'"
            ).fetchall()
            assert stored == [row]
            raise _Rollback
    persist_run(db_connection, attached=attached)
    with db_connection.transaction():
        nullable = db_connection.execute(
            "SELECT column_name, is_nullable FROM information_schema.columns WHERE table_name = "
            "'watchlist_row' AND column_name IN ('sector', 'relative_return') "
            "ORDER BY column_name"
        ).fetchall()
        watchlist = db_connection.execute(
            f"SELECT rank, instrument_id, sector, relative_return FROM watchlist_row {by_run} "
            "ORDER BY rank"
        ).fetchall()
        reasons = db_connection.execute(
            f"SELECT DISTINCT reason_code FROM funnel_evaluation {by_run} "
            "AND reason_code = ANY(%s)",
            (sorted(ADDED_BY_0012),),
        ).fetchall()
        evaluations = _count(db_connection, f"SELECT count(*) FROM funnel_evaluation {by_run}")
        document = db_connection.execute(
            f"SELECT result_document FROM calculation_result {by_run}"
        ).fetchone()
        run = db_connection.execute(
            "SELECT canonical_output_contract_version, canonical_result_hash FROM calculation_run "
            f"{by_run}"
        ).fetchone()
    assert nullable == [("relative_return", "YES"), ("sector", "YES")]
    assert watchlist == [(1, "MB-1", None, None), (2, "MB-2", None, None)]
    # MB-3 at the move, MB-4 and MB-5 at the base and trend, MB-6 at stage 5
    assert {reason for (reason,) in reasons} == {
        "move_below_min",
        "lows_not_higher",
        "close_not_above_average",
        "stop_wider_than_adr",
    }
    assert evaluations == 42
    assert document is not None
    assert _plain_hash(document[0]) == attached.record.result_hash
    assert run == ("canonical-output-v3", attached.record.result_hash)


def _gated_run(
    dataset: DatasetManifest,
    run_id: str,
    setup: SetupDefinition | None = None,
    *,
    stage_6: bool = False,
) -> AttachedRun:
    """A daily-only original run at the documented cutoff: the switch definition (or `setup`, a
    definition with the gates key) evaluated on the fixture inputs with the benchmark id NOPE and
    the passing market bars (both from test_daily_funnel), attached to a record built here that
    names the inputs, the definition and `canonical-output-v2`. With `stage_6` the record keeps
    the v1 record's stage-6 configuration at the stage-6 cutoff, and stage 6 runs on the
    fixture's minutes there."""
    setup = _switch_definition() if setup is None else setup
    # the v1 record's configuration with the benchmark NOPE and, unless `stage_6`, no stage 6;
    # the manifest below is hand-built
    v1 = _record(run_id).configuration
    configuration = replace(
        v1, benchmark_instrument_id="NOPE", reclaim=v1.reclaim if stage_6 else None
    )
    started = datetime(2026, 9, 13, 12, 0, tzinfo=UTC)
    record = make_run_record(
        manifest=make_calculation_run_manifest(
            run_mode=RunMode.ORIGINAL,
            as_of=RECLAIM_AS_OF if stage_6 else DAILY_AS_OF,
            dataset_manifest_hash=dataset.manifest_hash,
            setup_id=setup.setup_id,
            setup_version=setup.setup_version,
            setup_definition_hash=setup.definition_hash,
            code_revision=CODE_REVISION,
            code_revision_dirty=False,
            dependency_lock_hash=LOCK_HASH,
            configuration_hash=run_configuration_hash(configuration),
            numeric_policy_version="decimal-v1",
            time_policy_version="utc-v1",
            calendar_version="nyse-v1",
            tzdata_version="2026c",
            canonical_output_contract_version="canonical-output-v2",
        ),
        execution=RunExecution(calculation_run_id=run_id, started_at=started, finished_at=None),
        configuration=configuration,
        dataset_manifest=dataset,
        result_hash=None,
    )
    inputs = _missing_benchmark(_inputs(_minute_bars() if stage_6 else ()))
    run = RunIdentity(
        calculation_run_id=run_id,
        dataset_manifest_hash=dataset.manifest_hash,
        created_at=started,
    )
    snapshot = evaluate_daily(inputs, setup, as_of=DAILY_AS_OF, run=run)
    reclaim = None
    if stage_6:
        reclaim = evaluate_reclaim(
            ReclaimInputs(
                snapshot=snapshot,
                sessions=inputs.sessions,
                bars=inputs.bars,
                corporate_actions=inputs.corporate_actions,
                feed=inputs.feed,
                price_basis=PriceBasis.RAW,
            ),
            as_of=RECLAIM_AS_OF,
            run=run,
        )
    result = EvaluationResult(snapshot=snapshot, reclaim=reclaim)
    return attach_result(record, result, setup, finished_at=FINISHED_AT)


@pytest.mark.postgres
def test_0010_stores_a_gated_run_whose_rows_have_no_sector_relative_strength(
    db_connection: Connection[tuple[Any, ...]], tmp_path: Path
) -> None:
    """At 0009 the rows' unknown sector relative strength meets 0005's NOT NULL and the run's one
    transaction stores nothing; 0010 makes it and `base_width` nullable, and the run stores whole:
    60 funnel evaluations (every instrument's universe and the nine members' stages 1-5)."""
    migrations = discover_migrations(MIGRATIONS_DIR)
    apply_migrations(db_connection, [m for m in migrations if m.version <= 9])
    loaded = load_manifest(MANIFEST, schema_dir=SCHEMA_DIR)
    ingest_dataset(db_connection, RawArchive(tmp_path / "raw"), loaded, schema_dir=SCHEMA_DIR)
    attached = _gated_run(loaded.manifest, "run-gated")
    with pytest.raises(errors.NotNullViolation, match='column "sector_relative_strength"'):
        persist_run(db_connection, attached=attached)
    by_run = "WHERE calculation_run_id = 'run-gated'"
    with db_connection.transaction():
        assert _count(db_connection, f"SELECT count(*) FROM calculation_run {by_run}") == 0
    outcomes = apply_migrations(db_connection, [m for m in migrations if m.version <= 10])
    assert [(o.version, o.name, o.status) for o in outcomes[8:]] == [
        (9, "market_gate", "skipped"),
        (10, "nullable_watchlist_values", "applied"),
    ]
    persist_run(db_connection, attached=attached)
    with db_connection.transaction():
        evaluations = _count(db_connection, f"SELECT count(*) FROM funnel_evaluation {by_run}")
        nullable = db_connection.execute(
            "SELECT column_name, is_nullable FROM information_schema.columns WHERE table_name = "
            "'watchlist_row' AND data_type = 'numeric' ORDER BY column_name"
        ).fetchall()
        rows = db_connection.execute(
            "SELECT rank, instrument_id, sector_relative_strength, base_width FROM watchlist_row "
            f"{by_run} ORDER BY rank"
        ).fetchall()
        document = db_connection.execute(
            f"SELECT result_document FROM calculation_result {by_run}"
        ).fetchone()
        run = db_connection.execute(
            "SELECT canonical_output_contract_version, canonical_result_hash FROM calculation_run "
            f"{by_run}"
        ).fetchone()
    assert evaluations == 60
    assert nullable == [
        ("base_width", "YES"),
        ("median_dollar_volume", "NO"),
        ("relative_return", "NO"),
        ("sector_relative_strength", "YES"),
    ]
    assert rows == [
        (1, "SYN-A1", None, Decimal("0.03012048")),
        (2, "SYN-A2", None, Decimal("0.03571429")),
    ]
    assert document is not None
    assert _plain_hash(document[0]) == attached.record.result_hash
    assert run == ("canonical-output-v2", attached.record.result_hash)


@pytest.mark.postgres
def test_a_gated_run_whose_rows_carry_a_context_block_is_stored_whole(
    db_connection: Connection[tuple[Any, ...]], tmp_path: Path
) -> None:
    """`_gated_run` under the switch definition plus the context section stores whole with no
    migration beyond 0010, as the block lives in the stored canonical document."""
    apply_migrations(db_connection, discover_migrations(MIGRATIONS_DIR))
    loaded = load_manifest(MANIFEST, schema_dir=SCHEMA_DIR)
    ingest_dataset(db_connection, RawArchive(tmp_path / "raw"), loaded, schema_dir=SCHEMA_DIR)
    shipped = json.loads((ROOT / "setups" / "base_reclaim_v1.json").read_text(encoding="utf-8"))
    setup = setup_definition_from_document(
        _with_definition_keys(shipped, {**GATED, "context": CONTEXT})
    )
    attached = _gated_run(loaded.manifest, "run-context", setup)
    persist_run(db_connection, attached=attached)
    by_run = "WHERE calculation_run_id = 'run-context'"
    with db_connection.transaction():
        evaluations = _count(db_connection, f"SELECT count(*) FROM funnel_evaluation {by_run}")
        rows = db_connection.execute(
            "SELECT rank, instrument_id, sector_relative_strength, base_width FROM watchlist_row "
            f"{by_run} ORDER BY rank"
        ).fetchall()
        document = db_connection.execute(
            f"SELECT result_document FROM calculation_result {by_run}"
        ).fetchone()
        run = db_connection.execute(
            "SELECT canonical_output_contract_version, canonical_result_hash, "
            f"setup_definition_hash FROM calculation_run {by_run}"
        ).fetchone()
    assert evaluations == 60
    assert rows == [
        (1, "SYN-A1", None, Decimal("0.03012048")),
        (2, "SYN-A2", None, Decimal("0.03571429")),
    ]
    assert document is not None
    names = [
        "adr_pct_20",
        "atr_pct_20",
        "distance_to_ema_21",
        "distance_to_ema_9",
        "largest_jump_60",
        "largest_jump_60_date",
        "largest_jump_60_relative_volume_50",
        "relative_return_vs_market_60",
        "relative_volume_50",
        "sector_proxy_up_volume_share_20",
    ]
    assert [sorted(row["context"]) for row in document[0]["snapshot"]["watchlist"]] == [names] * 2
    assert _plain_hash(document[0]) == attached.record.result_hash
    assert run == ("canonical-output-v2", attached.record.result_hash, setup.definition_hash)


# sha256sum of SYN-A1's 329-byte canonical key document under the switch definition, EVENT_KEY's
# document with the setup_definition_hash 3e96eebe...58b5 of `_switch_definition()` (worklog
# 2026-10-12)
GATED_EVENT_KEY = "d77569416d6c81d8449eccfe9c7b2dca0a16e4b0385663dca049c071de6f0df8"


@pytest.mark.postgres
def test_a_gated_run_whose_event_carries_the_reference_levels_is_stored_whole(
    db_connection: Connection[tuple[Any, ...]], tmp_path: Path
) -> None:
    """`_gated_run` with stage 6 stores whole with no migration beyond 0010, as the levels live in
    the stored document: SYN-A1's event carries the session low 99.50000000, `d`'s low 99.20000000
    and the VWAP 100.03088889 (by hand from the fixture's CSVs in test_reclaim.py); the rows read
    back as a v1 run's do, the triggering minute an independent lookup of the 15:59Z raw minute."""
    apply_migrations(db_connection, discover_migrations(MIGRATIONS_DIR))
    loaded = load_manifest(MANIFEST, schema_dir=SCHEMA_DIR)
    ingest_dataset(db_connection, RawArchive(tmp_path / "raw"), loaded, schema_dir=SCHEMA_DIR)
    attached = _gated_run(loaded.manifest, "run-levels", stage_6=True)
    persist_run(db_connection, attached=attached)
    by_run = "WHERE calculation_run_id = 'run-levels'"
    with db_connection.transaction():
        outcomes = db_connection.execute(
            "SELECT instrument_id, state, status, reason_code, is_final FROM reclaim_evaluation "
            f"{by_run} ORDER BY rank"
        ).fetchall()
        closing_minute = db_connection.execute(
            "SELECT bar_revision_id FROM bar_revision WHERE instrument_id = 'SYN-A1' "
            "AND feed = 'fixture' AND timeframe = '1m' AND price_basis = 'raw' "
            "AND interval_start = '2026-08-28T15:59:00Z'"
        ).fetchall()
        events = db_connection.execute(
            "SELECT idempotency_key, calculation_run_id, setup_instance_id, "
            "triggering_bar_revision_id, event_kind, event_time, created_at FROM signal_event"
        ).fetchall()
        instances = db_connection.execute(
            "SELECT setup_instance_id, setup_id, setup_version, pivot, invalidation_boundary, "
            f"epsilon, as_of, expires_at FROM setup_instance {by_run} ORDER BY setup_instance_id"
        ).fetchall()
        document = db_connection.execute(
            f"SELECT result_document FROM calculation_result {by_run}"
        ).fetchone()
    assert outcomes == [
        ("SYN-A1", "reclaimed", "pass", None, True),
        ("SYN-A2", "expired", "fail", "session_ended", True),
    ]
    assert len(closing_minute) == 1
    assert events == [
        (
            GATED_EVENT_KEY,
            "run-levels",
            "run-levels:SYN-A1",
            closing_minute[0][0],
            "reclaim_observed",
            datetime(2026, 8, 28, 16, 0, tzinfo=UTC),
            datetime(2026, 9, 13, 12, 0, tzinfo=UTC),
        )
    ]
    expiry = datetime(2026, 8, 28, 20, 0, tzinfo=UTC)
    assert instances == [
        (
            "run-levels:SYN-A1",
            "base_reclaim",
            "v1",
            Decimal("100.00000000"),
            Decimal("97.00000000"),
            Decimal("0.17000000"),
            DAILY_AS_OF,
            expiry,
        ),
        (
            "run-levels:SYN-A2",
            "base_reclaim",
            "v1",
            Decimal("109.70000000"),
            Decimal("105.80000000"),
            Decimal("0.20500000"),
            DAILY_AS_OF,
            expiry,
        ),
    ]
    assert document is not None
    [a1, a2] = document[0]["reclaim"]["evaluations"]
    [event] = a1["events"]
    assert event["reference_levels"] == {
        "missing": [],
        "previous_session_low": "99.20000000",
        "session_low_to_signal": "99.50000000",
        "session_vwap_to_signal": "100.03088889",
    }
    assert a2["events"] == []
    assert _plain_hash(document[0]) == attached.record.result_hash


@pytest.mark.postgres
def test_a_run_id_with_a_colon_and_a_broken_instance_join_are_refused(
    db_connection: Connection[tuple[Any, ...]],
) -> None:
    _migrated(db_connection)
    _hand_run(db_connection)
    with pytest.raises(errors.CheckViolation, match="calculation_run_id_plain"):
        _hand_run(db_connection, run_id="run-a:b")
    with pytest.raises(errors.CheckViolation, match="setup_instance_join"):
        db_connection.execute(
            "INSERT INTO setup_instance (setup_instance_id, setup_id, setup_version, "
            "instrument_id, calculation_run_id, pivot, invalidation_boundary, epsilon, as_of, "
            "created_at, expires_at) VALUES ('run-hand:OTHER', 'base_reclaim', 'v1', "
            "'AAPL-SYN', 'run-hand', 100, 97, 0.17, '2026-09-08T20:05:00Z', "
            "'2026-09-08T20:06:00Z', '2026-09-09T20:00:00Z')"
        )


# --- the fixture run, persisted end to end ---------------------------------------------------


@dataclass(frozen=True)
class _Fixture:
    settings: DatabaseSettings
    archive: RawArchive
    setup: SetupDefinition


@pytest.fixture(scope="module")
def fixture_database(
    module_database: DatabaseSettings, tmp_path_factory: pytest.TempPathFactory
) -> Iterator[_Fixture]:
    archive = RawArchive(tmp_path_factory.mktemp("raw"))
    loaded = load_manifest(MANIFEST, schema_dir=SCHEMA_DIR)
    with connect(module_database) as connection:
        _migrated(connection)
        ingest_dataset(connection, archive, loaded, schema_dir=SCHEMA_DIR)
    archive.store(CALENDAR_FILE.read_bytes())
    archive.store((FIXTURE_DIR / "corporate_actions.csv").read_bytes())
    setup = load_setup_file(ROOT / "setups" / "base_reclaim_v1.json", schema_dir=SCHEMA_DIR)
    yield _Fixture(settings=module_database, archive=archive, setup=setup)


def _record(run_id: str) -> RunRecord:
    """The draft record of `run_id`: started at a hand instant, not finished, no result hash."""
    dataset = load_manifest(MANIFEST, schema_dir=SCHEMA_DIR).manifest
    configuration = RunConfiguration(
        snapshot_as_of=DAILY_AS_OF,
        feed=dataset.feed,
        benchmark_instrument_id="BENCH",
        sector_proxies={"SYN-A": "SECT-A", "SYN-B": "SECT-B"},
        calendar_hash=hashlib.sha256(CALENDAR_FILE.read_bytes()).hexdigest(),
        corporate_actions_hash=hashlib.sha256(
            (FIXTURE_DIR / "corporate_actions.csv").read_bytes()
        ).hexdigest(),
        reclaim=ReclaimConfiguration(timeframe=Timeframe.THIRTY_MINUTE, price_basis=PriceBasis.RAW),
    )
    return start_run_record(
        configuration=configuration,
        dataset_manifest=dataset,
        as_of=RECLAIM_AS_OF,
        setup_id="base_reclaim",
        setup_version="v1",
        setup_definition_hash=SETUP_DEFINITION_HASH,
        canonical_output_contract_version="canonical-output-v1",
        code_revision=CODE_REVISION,
        code_revision_dirty=False,
        dependency_lock_hash=LOCK_HASH,
        calendar_version="nyse-v1",
        tzdata_version="2026c",
        calculation_run_id=run_id,
        started_at=datetime(2026, 9, 13, 12, 0, tzinfo=UTC),
    )


def _evaluate(fixture: _Fixture, run_id: str) -> tuple[RunRecord, EvaluationResult]:
    """The draft record of `run_id` and the result evaluated under it."""
    draft = _record(run_id)
    inputs = resolve_recorded_inputs(draft, read_object=fixture.archive.read)
    result = evaluate_recorded_inputs(
        inputs,
        draft,
        setup=fixture.setup,
        run=RunIdentity(
            calculation_run_id=run_id,
            dataset_manifest_hash=draft.dataset_manifest.manifest_hash,
            created_at=draft.execution.started_at,
        ),
    )
    return draft, result


def _count(connection: Connection[tuple[Any, ...]], sql: str, *params: object) -> int:
    row = connection.execute(sql, params).fetchone()
    assert row is not None
    return int(row[0])


def _plain_hash(document: object) -> str:
    body = json.dumps(document, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(body.encode("utf-8")).hexdigest()


@pytest.fixture(scope="module")
def first_run(fixture_database: _Fixture) -> str:
    record, result = _evaluate(fixture_database, "run-first")
    attached = attach_result(record, result, fixture_database.setup, finished_at=FINISHED_AT)
    with connect(fixture_database.settings) as connection:
        persist_run(connection, attached=attached)
    return "run-first"


@pytest.mark.postgres
def test_the_fixture_run_is_stored_whole_and_its_document_re_hashes(
    fixture_database: _Fixture, first_run: str
) -> None:
    with connect(fixture_database.settings) as connection:
        stored_hash = connection.execute(
            "SELECT canonical_result_hash FROM calculation_run WHERE calculation_run_id = %s",
            (first_run,),
        ).fetchone()
        assert stored_hash == (BASELINE_RESULT_HASH,)
        document = connection.execute(
            "SELECT result_document FROM calculation_result WHERE calculation_run_id = %s",
            (first_run,),
        ).fetchone()
        assert document is not None and _plain_hash(document[0]) == BASELINE_RESULT_HASH
        # the execution clocks are the hand instants of _record() and the attach, never the
        # database's now()
        assert connection.execute(
            "SELECT started_at, finished_at FROM calculation_run WHERE calculation_run_id = %s",
            (first_run,),
        ).fetchone() == (
            datetime(2026, 9, 13, 12, 0, tzinfo=UTC),
            datetime(2026, 9, 13, 12, 0, 2, tzinfo=UTC),
        )
        by_run = "WHERE calculation_run_id = %s"
        assert (
            _count(connection, f"SELECT count(*) FROM funnel_evaluation {by_run}", first_run) == 60
        )
        assert connection.execute(
            f"SELECT rank, instrument_id, setup_instance_id FROM watchlist_row {by_run} "
            "ORDER BY rank",
            (first_run,),
        ).fetchall() == [(1, "SYN-A1", "run-first:SYN-A1"), (2, "SYN-A2", "run-first:SYN-A2")]
        assert connection.execute(
            "SELECT instrument_id, state, status, reason_code, is_final FROM reclaim_evaluation "
            f"{by_run} ORDER BY rank",
            (first_run,),
        ).fetchall() == [
            ("SYN-A1", "reclaimed", "pass", None, True),
            ("SYN-A2", "expired", "fail", "session_ended", True),
        ]
        closing_minute = connection.execute(
            "SELECT bar_revision_id FROM bar_revision WHERE instrument_id = 'SYN-A1' "
            "AND feed = 'fixture' AND timeframe = '1m' AND price_basis = 'raw' "
            "AND interval_start = '2026-08-28T15:59:00Z'"
        ).fetchall()
        assert len(closing_minute) == 1
        assert connection.execute(
            "SELECT idempotency_key, calculation_run_id, setup_instance_id, "
            "triggering_bar_revision_id, event_kind, event_time, created_at FROM signal_event"
        ).fetchall() == [
            (
                EVENT_KEY,
                first_run,
                "run-first:SYN-A1",
                closing_minute[0][0],
                "reclaim_observed",
                datetime(2026, 8, 28, 16, 0, tzinfo=UTC),
                # the run's started_at, handed to the engine as RunIdentity.created_at
                datetime(2026, 9, 13, 12, 0, tzinfo=UTC),
            )
        ]


@pytest.mark.postgres
def test_a_second_run_under_another_id_keeps_the_one_event_its_first_run_recorded(
    fixture_database: _Fixture, first_run: str
) -> None:
    record, result = _evaluate(fixture_database, "run-second")
    attached = attach_result(record, result, fixture_database.setup, finished_at=FINISHED_AT)
    with connect(fixture_database.settings) as connection:
        stored = persist_run(connection, attached=attached)
        assert _count(connection, "SELECT count(*) FROM signal_event") == 1
    assert stored.calculation_run_id == "run-second"
    [event] = stored.events
    assert event.idempotency_key == EVENT_KEY
    assert event.recorded_here is False
    assert event.recorded_by_run == first_run
    assert event.triggering_bar_revision_id == event.observed_bar_revision_id
    assert dict(stored.finality) == {"SYN-A1": True, "SYN-A2": True}


@pytest.mark.postgres
def test_a_later_observation_with_another_trigger_reports_both_revisions(
    fixture_database: _Fixture, first_run: str
) -> None:
    record, result = _evaluate(fixture_database, "run-moved")
    assert result.reclaim is not None
    [event] = result.reclaim.events
    with connect(fixture_database.settings) as connection:
        earlier = connection.execute(
            "SELECT bar_revision_id, content_hash FROM bar_revision WHERE instrument_id = "
            "'SYN-A1' AND feed = 'fixture' AND timeframe = '1m' AND price_basis = 'raw' "
            "AND interval_start = '2026-08-28T15:58:00Z'"
        ).fetchone()
        assert earlier is not None
        moved_key = replace(
            event.closing_revision_key, interval_start=datetime(2026, 8, 28, 15, 58, tzinfo=UTC)
        )
        moved = replace(event, closing_revision_key=moved_key, closing_revision_hash=earlier[1])
        reclaim = replace(
            result.reclaim,
            events=(moved,),
            evaluations=tuple(
                replace(e, events=(moved,)) if e.events else e for e in result.reclaim.evaluations
            ),
        )
        moved_result = replace(result, reclaim=reclaim)
        attached = attach_result(
            record, moved_result, fixture_database.setup, finished_at=FINISHED_AT
        )
        stored = persist_run(connection, attached=attached)
    [stored_event] = stored.events
    assert stored_event.recorded_by_run == first_run
    assert stored_event.observed_bar_revision_id == earlier[0]
    assert stored_event.triggering_bar_revision_id != earlier[0]


@pytest.mark.postgres
def test_a_failure_mid_way_leaves_no_row_of_the_run(
    fixture_database: _Fixture, first_run: str
) -> None:
    record, result = _evaluate(fixture_database, "run-broken")
    assert result.reclaim is not None
    [event] = result.reclaim.events
    unknown = replace(event, closing_revision_hash="f" * 64)
    reclaim = replace(
        result.reclaim,
        events=(unknown,),
        evaluations=tuple(
            replace(e, events=(unknown,)) if e.events else e for e in result.reclaim.evaluations
        ),
    )
    broken = replace(result, reclaim=reclaim)
    attached = attach_result(record, broken, fixture_database.setup, finished_at=FINISHED_AT)
    with connect(fixture_database.settings) as connection:
        with pytest.raises(StoredRecordConflict, match="SYN-A1"):
            persist_run(connection, attached=attached)
        for table in (
            "calculation_run",
            "setup_instance",
            "funnel_evaluation",
            "calculation_result",
        ):
            count = _count(
                connection, f"SELECT count(*) FROM {table} WHERE calculation_run_id = 'run-broken'"
            )
            assert (table, count) == (table, 0)


@pytest.mark.postgres
def test_an_approval_set_in_place_is_accepted_and_a_changed_definition_is_a_conflict(
    fixture_database: _Fixture, first_run: str
) -> None:
    record, result = _evaluate(fixture_database, "run-approved")
    approved = replace(
        fixture_database.setup,
        approved_by="owner",
        approved_at=datetime(2026, 9, 13, 12, 0, tzinfo=UTC),
    )
    attached = attach_result(record, result, approved, finished_at=FINISHED_AT)
    with connect(fixture_database.settings) as connection:
        persist_run(connection, attached=attached)
        stored = connection.execute(
            "SELECT definition_hash, approved_by FROM setup_version WHERE setup_id = "
            "'base_reclaim' AND setup_version = 'v1'"
        ).fetchall()
    # the first observation stays; the report reads the approval from the run's own setup
    assert stored == [(fixture_database.setup.definition_hash, None)]
    changed = make_setup_version(
        setup_id="base_reclaim",
        setup_version="v1",
        definition_hash="0" * 64,
        approved_by=None,
        effective_from=fixture_database.setup.valid_from,
    )
    with connect(fixture_database.settings) as connection:
        with pytest.raises(StoredRecordConflict, match="definition_hash"):
            with connection.transaction():
                ensure_setup_version(connection, changed)
