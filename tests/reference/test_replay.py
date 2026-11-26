"""Independent references for the original-run replay and the canonical comparison.

The retained inputs are the fixture files stored content-addressed in a temporary raw archive,
exactly as `swing ingest` stores them; the run record pins them by hash. The configuration hashes
and the event key are `sha256sum` results over hand-written canonical documents (worklog
2026-09-13); every other expectation is a relation the design fixes (equality across execution
ids, an explicit failure when evidence is missing), never a value produced by the module under
test. The one exception is the original evaluation's result hash, the regression pin of
`golden_master.py`.

`swing.runs.run_replay` runs here without git or a database: `fixed_run_context` supplies its
clock, run ids, code identity and lock hash as hand inputs, so its `replay.json` is compared byte
for byte with a `replay-v1` document written by hand from those inputs.
"""

import ast
import copy
import hashlib
import json
import shutil
from collections import Counter
from dataclasses import replace
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import pytest
from conftest import CODE_REVISION, EMPTY_SHA256, fixed_run_context
from golden_master import BASELINE_RESULT_HASH
from test_daily_funnel import _market_values, _shipped_with, _switch_definition

import swing.calculation.aggregation
import swing.calculation.reclaim
import swing.calculation.result
import swing.calculation.session_calendar
import swing.calculation.sessions
import swing.replay.comparison
import swing.replay.original
import swing.replay.record
from swing.calculation.contracts import (
    CANONICAL_OUTPUT_CONTRACT_VERSION,
    CanonicalValue,
    ContractError,
    canonical_json_bytes,
    make_calculation_run_manifest,
    make_dataset_manifest,
    make_dataset_manifest_input,
)
from swing.calculation.funnel import RunIdentity, output_contract_version
from swing.calculation.reasons import ReasonCode, Stage, StageStatus
from swing.calculation.result import (
    EvaluationResult,
    canonical_result_document,
    canonical_result_hash,
)
from swing.calculation.setup import SetupDefinition
from swing.calculation.types import (
    DatasetManifest,
    DatasetManifestInput,
    FunnelEvaluation,
    PriceBasis,
    RunMode,
    Timeframe,
)
from swing.infrastructure.archive import RawArchive
from swing.infrastructure.setups import load_setup_file
from swing.ingestion.dataset import load_manifest
from swing.ingestion.market_data import parse_session_file
from swing.replay.comparison import MISSING, Difference, compare_documents
from swing.replay.original import (
    AttachedRun,
    ReplayOutcome,
    ReplayStatus,
    RunContext,
    attach_result,
    evaluate_recorded_inputs,
    record_original_run,
    replay_original_run,
    resolve_recorded_inputs,
)
from swing.replay.record import (
    RUN_RECORD_VERSION,
    ReclaimConfiguration,
    RecordError,
    RunConfiguration,
    RunExecution,
    RunRecord,
    load_run_record,
    make_run_record,
    run_configuration_document,
    run_configuration_hash,
    run_record_document,
    run_record_from_document,
    start_run_record,
)
from swing.reporting.model import Provenance, build_original_report
from swing.reporting.render import report_json_bytes
from swing.runs import ReplayResult, run_replay, run_verify

ROOT = Path(__file__).resolve().parents[2]
FIXTURE_DIR = ROOT / "fixtures" / "demo"
SCHEMA_DIR = ROOT / "schemas"
DAILY_AS_OF = datetime(2026, 8, 27, 20, 5, tzinfo=UTC)
RECLAIM_AS_OF = datetime(2026, 8, 28, 20, 5, tzinfo=UTC)
# the instant `_record`'s draft starts at, and the instant `_attach` attaches a result at, one
# minute later
STARTED_AT = datetime(2026, 8, 28, 20, 6, tzinfo=UTC)
FINISHED_AT = datetime(2026, 8, 28, 20, 7, tzinfo=UTC)
# the definition hash of setups/base_reclaim_v1.json, pinned in test_setup_definition.py
SETUP_DEFINITION_HASH = "ffaaf7a90ca06aeadef5a5419fd35a0473fd1f38bf5a129aec0123925908ca61"
# sha256sum of the demo manifest's hashed fields as sorted-keys JSON, computed in the shell
# with the plain json module.
DATASET_HASH = "de0b542f00f2d0ea42ec6346fd326275ec3f3814c6606fc177d8731fa80650b8"
# sha256sum of calendars/nyse-v1.json
CALENDAR_HASH = "1e36af516db867cb52002ae65afded0e67b48d3798ea6befe4a974f149830a5e"
CORPORATE_ACTIONS_HASH = "6a56ff806534818083cbb19a19fb125a3eefa5ee9f742f7deaf5aafa82410ff8"
# sha256sum of the hand-written 406-byte canonical configuration document below
CONFIGURATION_HASH = "b8f4452e82b6f1e3fa7c678087b6e1cb35487bde8a1e821ff6637b1245eec156"
CONFIGURATION_BYTES = (
    b'{"benchmark_instrument_id":"BENCH","calendar_hash":"'
    + CALENDAR_HASH.encode()
    + b'","corporate_actions_hash":"'
    + CORPORATE_ACTIONS_HASH.encode()
    + b'","feed":"fixture","reclaim":{"completion_wait_seconds":60,"price_basis":"raw",'
    b'"timeframe":"30m"},'
    b'"sector_proxies":{"SYN-A":"SECT-A","SYN-B":"SECT-B"},'
    b'"snapshot_as_of":"2026-08-27T20:05:00.000000Z"}'
)
# sha256sum of the hand-written 470-byte document below: the document above with the market
# instruments MKT-IDX and MKT-VOL between the feed and the reclaim block
MARKET_CONFIGURATION_HASH = "c4aae56073a783b8790180c28bcc74fc782f381906e4d5fa12bdda8a383d48b2"
MARKET_CONFIGURATION_BYTES = (
    b'{"benchmark_instrument_id":"BENCH","calendar_hash":"'
    + CALENDAR_HASH.encode()
    + b'","corporate_actions_hash":"'
    + CORPORATE_ACTIONS_HASH.encode()
    + b'","feed":"fixture","market_instruments":{"index":"MKT-IDX","volatility":"MKT-VOL"},'
    b'"reclaim":{"completion_wait_seconds":60,"price_basis":"raw","timeframe":"30m"},'
    b'"sector_proxies":{"SYN-A":"SECT-A","SYN-B":"SECT-B"},'
    b'"snapshot_as_of":"2026-08-27T20:05:00.000000Z"}'
)
CALENDAR_FILE = ROOT / "calendars" / "nyse-v1.json"
SETUP_FILE = ROOT / "setups" / "base_reclaim_v1.json"
# `IANA_VERSION` of the locked tzdata 2026.3 wheel (measured)
TZDATA_RELEASE = "2026c"
EVENT_KEY = "1aa36508894c7ced2c9ff03f323cad58f9dbf0d0c30a8a01fed8a54d4ecd4a59"
# sha256sum of fixtures/demo/bars/daily/SYN-B1.raw.csv (260 rows) and of the correction file
# corrections/SYN-B1.2026-08-27.csv (3 rows, one per basis), listed in manifest.json.
SYN_B1_RAW_HASH = "e16b0b99a8369d84fdd31037d3a38395a48aeaf8265d61b6c14a23126b2527fc"
CORRECTION_HASH = "60b8389e37b65500e3725b14e6d7fd317cec1d49e60bfd40837f0a10595cc37f"
BAR_FILE_HEADER = (
    "instrument_id,timeframe,price_basis,interval_start,interval_end,open,high,low,close,volume,"
    "is_closed,provider_available_at,received_at,ready_at\n"
)
RECLAIM = ReclaimConfiguration(timeframe=Timeframe.THIRTY_MINUTE, price_basis=PriceBasis.RAW)
OTHER_REVISION = "fedcba9876543210fedcba9876543210fedcba98"
FORBIDDEN_IMPORTS = frozenset(
    {
        "socket",
        "subprocess",
        "urllib",
        "http",
        "asyncio",
        "requests",
        "httpx",
        "openai",
        "anthropic",
        "ssl",
        "smtplib",
        "ftplib",
        "xmlrpc",
    }
)


@pytest.fixture(scope="module")
def setup() -> SetupDefinition:
    return load_setup_file(SETUP_FILE, schema_dir=SCHEMA_DIR)


@pytest.fixture(scope="module")
def dataset() -> DatasetManifest:
    manifest = load_manifest(FIXTURE_DIR / "manifest.json", schema_dir=SCHEMA_DIR).manifest
    assert manifest.manifest_hash == DATASET_HASH
    return manifest


def _fill(
    archive: RawArchive,
    dataset: DatasetManifest,
    *,
    skip: str | None = None,
    calendar: bool = True,
) -> None:
    """Store what the demo retains: every manifest input, the calendar file and the corporate
    actions."""
    for item in dataset.inputs:
        if item.input_ref != skip:
            archive.store((FIXTURE_DIR / item.input_ref).read_bytes())
    if calendar:
        archive.store(CALENDAR_FILE.read_bytes())
    archive.store((FIXTURE_DIR / "corporate_actions.csv").read_bytes())


@pytest.fixture(scope="module")
def archive(tmp_path_factory: pytest.TempPathFactory, dataset: DatasetManifest) -> RawArchive:
    archive = RawArchive(tmp_path_factory.mktemp("archive"))
    _fill(archive, dataset)
    return archive


def _configuration(
    *,
    snapshot_as_of: datetime = DAILY_AS_OF,
    corporate_actions_hash: str | None = CORPORATE_ACTIONS_HASH,
    reclaim: ReclaimConfiguration | None = RECLAIM,
) -> RunConfiguration:
    return RunConfiguration(
        snapshot_as_of=snapshot_as_of,
        feed="fixture",
        benchmark_instrument_id="BENCH",
        sector_proxies={"SYN-A": "SECT-A", "SYN-B": "SECT-B"},
        calendar_hash=CALENDAR_HASH,
        corporate_actions_hash=corporate_actions_hash,
        reclaim=reclaim,
    )


def _market_configuration() -> RunConfiguration:
    """`_configuration()` naming the index MKT-IDX and the volatility MKT-VOL."""
    return replace(
        _configuration(), index_instrument_id="MKT-IDX", volatility_instrument_id="MKT-VOL"
    )


def _with_inputs(dataset: DatasetManifest, *extra: DatasetManifestInput) -> DatasetManifest:
    """The fixture manifest plus further inputs: another dataset identity, same files."""
    return make_dataset_manifest(
        dataset_id=dataset.dataset_id,
        dataset_version=dataset.dataset_version,
        coverage_start=dataset.coverage_start,
        coverage_end=dataset.coverage_end,
        feed=dataset.feed,
        instrument_ids=dataset.instrument_ids,
        inputs=(*dataset.inputs, *extra),
        numeric_policy_version=dataset.numeric_policy_version,
        time_policy_version=dataset.time_policy_version,
    )


def _record(
    dataset: DatasetManifest,
    *,
    result_hash: str | None = None,
    as_of: datetime = RECLAIM_AS_OF,
    configuration: RunConfiguration | None = None,
    contract_version: str = CANONICAL_OUTPUT_CONTRACT_VERSION,
    setup_definition_hash: str = SETUP_DEFINITION_HASH,
    code_revision_dirty: bool = False,
    calendar_version: str | None = "nyse-v1",
    tzdata_version: str | None = TZDATA_RELEASE,
    calculation_run_id: str = "run-original",
) -> RunRecord:
    configuration = _configuration() if configuration is None else configuration
    manifest = make_calculation_run_manifest(
        run_mode=RunMode.ORIGINAL,
        as_of=as_of,
        dataset_manifest_hash=dataset.manifest_hash,
        setup_id="base_reclaim",
        setup_version="v1",
        setup_definition_hash=setup_definition_hash,
        code_revision=CODE_REVISION,
        code_revision_dirty=code_revision_dirty,
        dependency_lock_hash=EMPTY_SHA256,
        configuration_hash=run_configuration_hash(configuration),
        numeric_policy_version="decimal-v1",
        time_policy_version="utc-v1",
        calendar_version=calendar_version,
        tzdata_version=tzdata_version,
        canonical_output_contract_version=contract_version,
    )
    return make_run_record(
        manifest=manifest,
        execution=RunExecution(
            calculation_run_id=calculation_run_id,
            started_at=STARTED_AT,
            finished_at=None,
        ),
        configuration=configuration,
        dataset_manifest=dataset,
        result_hash=result_hash,
    )


def _run(
    calculation_run_id: str, created_at: datetime, dataset_manifest_hash: str = DATASET_HASH
) -> RunIdentity:
    return RunIdentity(
        calculation_run_id=calculation_run_id,
        dataset_manifest_hash=dataset_manifest_hash,
        created_at=created_at,
    )


def _replay_run(dataset_manifest_hash: str = DATASET_HASH) -> RunIdentity:
    return _run("run-replay", datetime(2026, 9, 1, 9, 0, tzinfo=UTC), dataset_manifest_hash)


@pytest.fixture(scope="module")
def original(
    archive: RawArchive, dataset: DatasetManifest, setup: SetupDefinition
) -> EvaluationResult:
    record = _record(dataset)
    resolved = resolve_recorded_inputs(record, read_object=archive.read)
    return evaluate_recorded_inputs(
        resolved,
        record,
        setup=setup,
        run=_run("run-original", STARTED_AT),
    )


def _replay(
    record: RunRecord,
    archive: RawArchive,
    setup: SetupDefinition,
    *,
    run: RunIdentity | None = None,
    current_code_revision: str | None = None,
    current_code_revision_dirty: bool = False,
    current_dependency_lock_hash: str | None = None,
) -> ReplayOutcome:
    return replay_original_run(
        record,
        read_object=archive.read,
        setup=setup,
        run=_replay_run() if run is None else run,
        current_code_revision=current_code_revision,
        current_code_revision_dirty=current_code_revision_dirty,
        current_dependency_lock_hash=current_dependency_lock_hash,
    )


# --- the run record -----------------------------------------------------------------------


def test_the_configuration_hash_is_the_sha256_of_the_hand_written_document() -> None:
    configuration = _configuration()
    assert canonical_json_bytes(run_configuration_document(configuration)) == CONFIGURATION_BYTES
    assert len(CONFIGURATION_BYTES) == 406
    assert run_configuration_hash(configuration) == CONFIGURATION_HASH
    assert run_configuration_hash(_configuration(corporate_actions_hash=None)) != CONFIGURATION_HASH


def test_a_configuration_naming_the_market_ids_hashes_the_hand_written_document(
    dataset: DatasetManifest,
) -> None:
    """The market key sits between the feed and the reclaim block, 470 bytes, and the draft the
    record seam starts carries its hash; a configuration naming no market id has no market key."""
    configuration = _market_configuration()
    document = canonical_json_bytes(run_configuration_document(configuration))
    assert document == MARKET_CONFIGURATION_BYTES
    assert len(MARKET_CONFIGURATION_BYTES) == 470
    assert run_configuration_hash(configuration) == MARKET_CONFIGURATION_HASH
    draft = _start(dataset, configuration=configuration)
    assert draft.manifest.configuration_hash == MARKET_CONFIGURATION_HASH


def test_the_market_ids_round_trip_and_a_deleted_or_added_market_key_is_refused(
    dataset: DatasetManifest,
) -> None:
    """A record naming the index alone writes that id only; deleting or adding the market key
    breaks the recorded configuration hash, and an empty id is refused, naming it."""
    fixture = _record(dataset, result_hash="a" * 64)
    market = _record(dataset, result_hash="a" * 64, configuration=_market_configuration())
    index_only = _record(
        dataset,
        result_hash="a" * 64,
        configuration=replace(_configuration(), index_instrument_id="MKT-IDX"),
    )
    for record in (fixture, market, index_only):
        document = run_record_document(record)
        assert document["record_version"] == "run-record-v3"
        assert run_record_from_document(json.loads(canonical_json_bytes(document))) == record
    one: dict[str, Any] = copy.deepcopy(run_record_document(index_only))
    assert one["configuration"]["market_instruments"] == {"index": "MKT-IDX"}
    market_document: dict[str, Any] = copy.deepcopy(run_record_document(market))
    assert market_document["configuration"]["market_instruments"] == {
        "index": "MKT-IDX",
        "volatility": "MKT-VOL",
    }
    del market_document["configuration"]["market_instruments"]
    with pytest.raises(RecordError, match="configuration_hash"):
        run_record_from_document(market_document)
    fixture_document: dict[str, Any] = copy.deepcopy(run_record_document(fixture))
    assert "market_instruments" not in fixture_document["configuration"]
    fixture_document["configuration"]["market_instruments"] = {
        "index": "MKT-IDX",
        "volatility": "MKT-VOL",
    }
    with pytest.raises(RecordError, match="configuration_hash"):
        run_record_from_document(fixture_document)
    for empty, named in (
        (replace(_market_configuration(), index_instrument_id=""), "index_instrument_id"),
        (replace(_market_configuration(), volatility_instrument_id=""), "volatility_instrument_id"),
    ):
        with pytest.raises(RecordError, match=f"{named} must be a non-empty string"):
            _record(dataset, configuration=empty)


def test_the_run_record_document_round_trips_and_rejects_tampering(
    dataset: DatasetManifest, tmp_path: Path
) -> None:
    record = _record(dataset, result_hash="a" * 64)
    document = run_record_document(record)
    assert document["record_version"] == RUN_RECORD_VERSION == "run-record-v3"
    assert set(document) == {
        "record_version",
        "manifest",
        "execution",
        "configuration",
        "dataset_manifest",
        "result_hash",
    }
    manifest_document = document["manifest"]
    assert isinstance(manifest_document, dict)
    assert manifest_document["manifest_hash"] == record.manifest.manifest_hash
    assert manifest_document["configuration_hash"] == CONFIGURATION_HASH
    assert (manifest_document["calendar_version"], manifest_document["tzdata_version"]) == (
        "nyse-v1",
        TZDATA_RELEASE,
    )
    assert manifest_document["as_of"] == "2026-08-28T20:05:00.000000Z"
    assert document["execution"] == {
        "calculation_run_id": "run-original",
        "started_at": "2026-08-28T20:06:00.000000Z",
        "finished_at": None,
    }
    assert run_record_from_document(json.loads(canonical_json_bytes(document))) == record
    path = tmp_path / "run.json"
    path.write_bytes(canonical_json_bytes(document))
    assert load_run_record(path) == record

    tampered: dict[str, Any] = copy.deepcopy(document)
    tampered["configuration"]["feed"] = "other"  # the configuration hash no longer matches
    with pytest.raises(RecordError, match="configuration_hash"):
        run_record_from_document(tampered)
    tampered = copy.deepcopy(document)
    tampered["dataset_manifest"]["manifest_hash"] = "0" * 64
    with pytest.raises(RecordError, match="manifest_hash"):
        run_record_from_document(tampered)
    tampered = copy.deepcopy(document)
    tampered["manifest"]["as_of"] = "2026-08-27T20:04:00.000000Z"  # before snapshot_as_of
    with pytest.raises(RecordError):
        run_record_from_document(tampered)
    with pytest.raises(RecordError):
        _record(dataset, as_of=datetime(2026, 8, 27, 20, 4, tzinfo=UTC))
    with pytest.raises(RecordError):
        _record(dataset, result_hash="not-a-hash")
    # The feed is part of the dataset identity: the configuration cannot evaluate another.
    other_feed = replace(_configuration(), feed="other-feed")
    with pytest.raises(RecordError, match="feed"):
        _record(dataset, configuration=other_feed)


def test_a_run_that_finishes_at_its_start_instant_is_a_record(dataset: DatasetManifest) -> None:
    # "finished_at must not precede started_at": an instant equal to the start does not precede
    # it (the schema holds the same rule, `calculation_run_duration`: `finished_at >=
    # started_at`). One microsecond earlier it does. The start is 2026-08-28T20:06:00Z.
    record = _record(dataset)
    started_at = STARTED_AT
    assert record.execution.started_at == started_at

    def finishing_at(finished_at: datetime) -> RunRecord:
        return make_run_record(
            manifest=record.manifest,
            execution=replace(record.execution, finished_at=finished_at),
            configuration=record.configuration,
            dataset_manifest=record.dataset_manifest,
            result_hash=None,
        )

    execution = finishing_at(started_at).execution
    assert (execution.started_at, execution.finished_at) == (started_at, started_at)
    with pytest.raises(RecordError, match="finished_at must not precede started_at"):
        finishing_at(started_at - timedelta(microseconds=1))


# --- the draft record started from its inputs -------------------------------------------------


def test_a_reclaim_configuration_defaults_to_the_pinned_timeframe_and_price_basis() -> None:
    """The only stage-6 values `make_run_record` accepts, as `completion_wait` defaults to 60 s."""
    assert ReclaimConfiguration() == ReclaimConfiguration(
        timeframe=Timeframe.THIRTY_MINUTE, price_basis=PriceBasis.RAW
    )


def _start(
    dataset: DatasetManifest,
    *,
    configuration: RunConfiguration | None = None,
    as_of: datetime = RECLAIM_AS_OF,
    code_revision: str = CODE_REVISION,
    setup_definition_hash: str = SETUP_DEFINITION_HASH,
    contract_version: str = CANONICAL_OUTPUT_CONTRACT_VERSION,
) -> RunRecord:
    """A draft started through the record seam from `_record`'s hand values."""
    return start_run_record(
        configuration=_configuration() if configuration is None else configuration,
        dataset_manifest=dataset,
        as_of=as_of,
        setup_id="base_reclaim",
        setup_version="v1",
        setup_definition_hash=setup_definition_hash,
        canonical_output_contract_version=contract_version,
        code_revision=code_revision,
        code_revision_dirty=False,
        dependency_lock_hash=EMPTY_SHA256,
        calendar_version="nyse-v1",
        tzdata_version=TZDATA_RELEASE,
        calculation_run_id="run-original",
        started_at=STARTED_AT,
    )


def test_a_draft_started_from_its_inputs_is_the_hand_assembled_record(
    dataset: DatasetManifest,
) -> None:
    """The seam fills the configuration hash, the run mode and the numeric and time versions
    itself and names the output version its caller passes; the draft equals `_record`'s."""
    draft = _start(dataset)
    assert draft == _record(dataset)
    document = run_record_document(draft)
    assert document == run_record_document(_record(dataset))
    manifest = document["manifest"]
    assert isinstance(manifest, dict)
    assert manifest["configuration_hash"] == CONFIGURATION_HASH
    assert manifest["run_mode"] == 1
    assert (
        manifest["numeric_policy_version"],
        manifest["time_policy_version"],
        manifest["canonical_output_contract_version"],
    ) == ("decimal-v1", "utc-v1", "canonical-output-v1")
    assert document["execution"] == {
        "calculation_run_id": "run-original",
        "started_at": "2026-08-28T20:06:00.000000Z",
        "finished_at": None,
    }
    assert document["result_hash"] is None


def test_a_started_daily_only_draft_runs_at_its_snapshot_cutoff(dataset: DatasetManifest) -> None:
    """`make_run_record`'s daily-only rule, reached through the seam unchanged."""
    daily_only = _configuration(reclaim=None)
    with pytest.raises(RecordError, match="snapshot_as_of"):
        _start(dataset, configuration=daily_only)  # as_of is the stage-6 cutoff
    draft = _start(dataset, configuration=daily_only, as_of=DAILY_AS_OF)
    assert draft.manifest.as_of == DAILY_AS_OF and draft.configuration.reclaim is None


def test_a_draft_with_a_short_code_revision_raises_the_manifest_error_unwrapped(
    dataset: DatasetManifest,
) -> None:
    """The manifest maker's `ContractError` itself, never a `RecordError`."""
    with pytest.raises(ContractError, match="code_revision must be a full 40-character"):
        _start(dataset, code_revision="0123456")


def test_a_run_record_v3_document_without_the_reclaim_timeframe_is_refused(
    dataset: DatasetManifest,
) -> None:
    # missing data stays explicit: the loader never fills `reclaim.timeframe` from the class
    # default `RECLAIM_TIMEFRAME`
    document: dict[str, Any] = copy.deepcopy(run_record_document(_record(dataset)))
    del document["configuration"]["reclaim"]["timeframe"]
    with pytest.raises(RecordError, match="malformed.*'timeframe'"):
        run_record_from_document(document)


def test_a_run_record_v3_document_without_the_reclaim_price_basis_is_refused(
    dataset: DatasetManifest,
) -> None:
    # the same for `reclaim.price_basis` and `RECLAIM_PRICE_BASIS`
    document: dict[str, Any] = copy.deepcopy(run_record_document(_record(dataset)))
    del document["configuration"]["reclaim"]["price_basis"]
    with pytest.raises(RecordError, match="malformed.*'price_basis'"):
        run_record_from_document(document)


# --- original evaluation and replay -----------------------------------------------------


def test_the_original_evaluation_has_the_documented_watchlist_and_event(
    original: EvaluationResult,
) -> None:
    assert [row.instrument_id for row in original.snapshot.watchlist] == ["SYN-A1", "SYN-A2"]
    assert original.snapshot.as_of == DAILY_AS_OF
    assert original.reclaim is not None and original.reclaim.as_of == RECLAIM_AS_OF
    assert [e.idempotency_key for e in original.reclaim.events] == [EVENT_KEY]


def test_the_original_evaluation_hashes_to_the_golden_master(original: EvaluationResult) -> None:
    # The only absolute check of the result bytes without a database: a replay compared with
    # the in-process original moves with it when the canonical document changes.
    assert canonical_result_hash(original) == BASELINE_RESULT_HASH


def test_a_replay_under_another_run_id_reproduces_the_recorded_hash(
    original: EvaluationResult,
    archive: RawArchive,
    dataset: DatasetManifest,
    setup: SetupDefinition,
) -> None:
    recorded = canonical_result_hash(original)
    outcome = _replay(_record(dataset, result_hash=recorded), archive, setup)
    assert outcome.status is ReplayStatus.REPRODUCED
    assert outcome.result_hash == recorded and outcome.problems == ()
    assert outcome.resolved_inputs == len(dataset.inputs) + 2 == 60
    assert outcome.result is not None
    assert canonical_json_bytes(canonical_result_document(outcome.result)) == canonical_json_bytes(
        canonical_result_document(original)
    )
    assert outcome.result.snapshot.calculation_run_id == "run-replay"
    text = canonical_json_bytes(canonical_result_document(outcome.result)).decode("ascii")
    assert "run-original" not in text and "run-replay" not in text and "2026-09-01" not in text
    assert (outcome.code_revision_matches, outcome.dependency_lock_matches) == (None, None)


def test_a_later_correction_in_the_archive_changes_nothing(
    original: EvaluationResult,
    archive: RawArchive,
    dataset: DatasetManifest,
    setup: SetupDefinition,
) -> None:
    stored = archive.store((FIXTURE_DIR / "corrections/SYN-B1.2026-08-27.csv").read_bytes())
    assert stored.content_hash == CORRECTION_HASH
    outcome = _replay(_record(dataset, result_hash=canonical_result_hash(original)), archive, setup)
    assert outcome.status is ReplayStatus.REPRODUCED


def test_missing_evidence_is_an_explicit_non_reproducible_status(
    tmp_path: Path, dataset: DatasetManifest, setup: SetupDefinition
) -> None:
    partial = RawArchive(tmp_path / "partial")
    _fill(partial, dataset, skip="bars/daily/SYN-A1.raw.csv")
    outcome = _replay(_record(dataset, result_hash="a" * 64), partial, setup)
    assert outcome.status is ReplayStatus.NON_REPRODUCIBLE
    assert outcome.result is None and outcome.result_hash is None
    assert len(outcome.problems) == 1
    assert "bars/daily/SYN-A1.raw.csv" in outcome.problems[0]
    assert "c1c7b8fece3129aded5c41d17ba7401ea31d085d864c7e6df9627e8985c0a932" in outcome.problems[0]


def test_damaged_evidence_is_non_reproducible(
    tmp_path: Path, dataset: DatasetManifest, setup: SetupDefinition
) -> None:
    damaged = RawArchive(tmp_path / "damaged")
    _fill(damaged, dataset)
    # the archive's own sha256 check refuses the object before any calendar parse
    damaged.path_for(CALENDAR_HASH).write_bytes(b"x")
    outcome = _replay(_record(dataset), damaged, setup)
    assert outcome.status is ReplayStatus.NON_REPRODUCIBLE and outcome.result is None
    assert any(CALENDAR_HASH in problem and "calendar" in problem for problem in outcome.problems)


def test_the_recorded_market_ids_fill_the_market_roles_of_the_inputs(
    archive: RawArchive, dataset: DatasetManifest
) -> None:
    """`resolve_recorded_inputs`, which the original run and the replay share,
    takes the market roles from the record's configuration: MKT-IDX and MKT-VOL for the market
    record, none for the fixture record."""
    market = resolve_recorded_inputs(
        _record(dataset, configuration=_market_configuration()), read_object=archive.read
    ).daily
    assert (market.index_instrument_id, market.volatility_instrument_id) == ("MKT-IDX", "MKT-VOL")
    fixture = resolve_recorded_inputs(_record(dataset), read_object=archive.read).daily
    assert (fixture.index_instrument_id, fixture.volatility_instrument_id) == (None, None)


def test_the_replay_derives_the_fixture_sessions_from_the_recorded_calendar(
    archive: RawArchive, dataset: DatasetManifest
) -> None:
    # The recorded calendar and tzdata release reproduce the fixture's hand-listed sessions
    # over the dataset's coverage (2025-08-15 to 2026-08-28): the same UTC bounds, 261 rows.
    resolved = resolve_recorded_inputs(_record(dataset), read_object=archive.read)
    fixture = parse_session_file((FIXTURE_DIR / "sessions.csv").read_bytes())
    assert len(fixture) == 261
    assert resolved.daily.sessions == fixture


def test_a_missing_calendar_is_non_reproducible_never_another_session_source(
    tmp_path: Path, dataset: DatasetManifest, setup: SetupDefinition
) -> None:
    partial = RawArchive(tmp_path / "partial")
    _fill(partial, dataset, calendar=False)
    partial.store((FIXTURE_DIR / "sessions.csv").read_bytes())  # present, but not recorded
    outcome = _replay(_record(dataset, result_hash="a" * 64), partial, setup)
    assert outcome.status is ReplayStatus.NON_REPRODUCIBLE and outcome.result is None
    assert len(outcome.problems) == 1
    assert "calendar" in outcome.problems[0] and CALENDAR_HASH in outcome.problems[0]


@pytest.mark.parametrize(
    ("calendar_version", "tzdata_version", "named"),
    [
        ("nyse-v1", "2099z", ("2099z", TZDATA_RELEASE)),
        ("nyse-v9", TZDATA_RELEASE, ("nyse-v9", "nyse-v1")),
    ],
)
def test_a_record_whose_versions_are_unavailable_is_non_reproducible(
    archive: RawArchive,
    dataset: DatasetManifest,
    setup: SetupDefinition,
    calendar_version: str,
    tzdata_version: str,
    named: tuple[str, str],
) -> None:
    # Unavailable original evidence is an explicit reproducibility failure; the installed tzdata
    # release and the archived calendar are never substituted.
    record = _record(
        dataset,
        result_hash="a" * 64,
        calendar_version=calendar_version,
        tzdata_version=tzdata_version,
    )
    outcome = _replay(record, archive, setup)
    assert outcome.status is ReplayStatus.NON_REPRODUCIBLE and outcome.result is None
    assert len(outcome.problems) == 1
    assert all(value in outcome.problems[0] for value in named)


def test_a_record_whose_two_versions_are_unavailable_names_both(
    archive: RawArchive, dataset: DatasetManifest, setup: SetupDefinition
) -> None:
    record = _record(
        dataset, result_hash="a" * 64, calendar_version="nyse-v9", tzdata_version="2099z"
    )
    outcome = _replay(record, archive, setup)
    assert outcome.status is ReplayStatus.NON_REPRODUCIBLE and outcome.result is None
    assert len(outcome.problems) == 2
    assert any("nyse-v9" in problem and "nyse-v1" in problem for problem in outcome.problems)
    assert any("2099z" in problem and TZDATA_RELEASE in problem for problem in outcome.problems)


def test_a_retained_object_that_is_no_calendar_is_non_reproducible(
    archive: RawArchive, dataset: DatasetManifest, setup: SetupDefinition
) -> None:
    # Stored under its own hash, so the archive's check passes and the calendar parse refuses
    # it: the record pins the corporate-action file as its calendar.
    configuration = replace(_configuration(), calendar_hash=CORPORATE_ACTIONS_HASH)
    record = _record(dataset, result_hash="a" * 64, configuration=configuration)
    outcome = _replay(record, archive, setup)
    assert outcome.status is ReplayStatus.NON_REPRODUCIBLE and outcome.result is None
    assert len(outcome.problems) == 1
    assert f"calendar ({CORPORATE_ACTIONS_HASH})" in outcome.problems[0]


def test_a_recorded_calendar_that_does_not_cover_the_dataset_is_non_reproducible(
    tmp_path: Path, dataset: DatasetManifest, setup: SetupDefinition
) -> None:
    # nyse-v1 cut at 2026-06-30, before the dataset's coverage end 2026-08-28: the first day
    # after the cut, 2026-07-01, is unknown, and the replay derives no session list from it.
    document = json.loads(CALENDAR_FILE.read_text(encoding="utf-8"))
    definition = document["definition"]
    definition["coverage"]["end"] = "2026-06-30"
    for name in ("holidays", "early_closes"):
        definition[name] = [item for item in definition[name] if item["date"] <= "2026-06-30"]
    canonical = json.dumps(definition, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    document["definition_hash"] = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    short = RawArchive(tmp_path / "short")
    _fill(short, dataset, calendar=False)
    short_hash = short.store(json.dumps(document).encode("utf-8")).content_hash
    configuration = replace(_configuration(), calendar_hash=short_hash)
    outcome = _replay(
        _record(dataset, result_hash="a" * 64, configuration=configuration), short, setup
    )
    assert outcome.status is ReplayStatus.NON_REPRODUCIBLE and outcome.result is None
    assert len(outcome.problems) == 1
    assert short_hash in outcome.problems[0]
    assert "2026-07-01 lies outside the coverage" in outcome.problems[0]


def _repeated_holidays_key(text: str) -> bytes:
    """The calendar with a second "holidays" key without Thanksgiving 2025, hashed as a JSON
    parser that keeps the last key would read it."""
    document = json.loads(text)
    kept = [item for item in document["definition"]["holidays"] if item["date"] != "2025-11-27"]
    last_wins = dict(document["definition"], holidays=kept)
    canonical = json.dumps(last_wins, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    repeated = text.replace(
        '"early_closes": [', f'"holidays": {json.dumps(kept)},\n    "early_closes": ['
    )
    return repeated.replace(
        document["definition_hash"], hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    ).encode("utf-8")


def _byte_order_mark(text: str) -> bytes:
    return b"\xef\xbb\xbf" + text.encode("utf-8")


@pytest.mark.parametrize(
    ("build", "named"),
    [(_repeated_holidays_key, "repeated key 'holidays'"), (_byte_order_mark, "UTF-8 BOM")],
)
def test_a_retained_calendar_the_demo_loader_would_refuse_is_non_reproducible(
    tmp_path: Path,
    dataset: DatasetManifest,
    setup: SetupDefinition,
    build: Any,
    named: str,
) -> None:
    # The replay parses the archived bytes as the demo's loader does: strict UTF-8 and no
    # repeated key, so what a reviewer reads is what both evaluate.
    retained = RawArchive(tmp_path / "retained")
    _fill(retained, dataset, calendar=False)
    calendar_hash = retained.store(build(CALENDAR_FILE.read_text(encoding="utf-8"))).content_hash
    configuration = replace(_configuration(), calendar_hash=calendar_hash)
    outcome = _replay(
        _record(dataset, result_hash="a" * 64, configuration=configuration), retained, setup
    )
    assert outcome.status is ReplayStatus.NON_REPRODUCIBLE and outcome.result is None
    assert len(outcome.problems) == 1
    assert calendar_hash in outcome.problems[0] and named in outcome.problems[0]


def test_a_tzdata_without_a_usable_release_is_non_reproducible(
    archive: RawArchive,
    dataset: DatasetManifest,
    setup: SetupDefinition,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("tzdata.IANA_VERSION", "")
    outcome = _replay(_record(dataset, result_hash="a" * 64), archive, setup)
    assert outcome.status is ReplayStatus.NON_REPRODUCIBLE and outcome.result is None
    assert len(outcome.problems) == 1
    assert "tzdata" in outcome.problems[0] and "no IANA release" in outcome.problems[0]


def test_a_calendar_that_does_not_parse_still_names_an_unavailable_tzdata_release(
    tmp_path: Path,
    dataset: DatasetManifest,
    setup: SetupDefinition,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    listed = RawArchive(tmp_path / "listed")
    _fill(listed, dataset, calendar=False)
    not_a_calendar = listed.store(b"[1, 2]").content_hash
    monkeypatch.setattr("tzdata.IANA_VERSION", "2099z")
    configuration = replace(_configuration(), calendar_hash=not_a_calendar)
    outcome = _replay(
        _record(dataset, result_hash="a" * 64, configuration=configuration), listed, setup
    )
    assert outcome.status is ReplayStatus.NON_REPRODUCIBLE and outcome.result is None
    assert len(outcome.problems) == 2
    assert any(f"calendar ({not_a_calendar})" in problem for problem in outcome.problems)
    assert any("2099z" in problem and TZDATA_RELEASE in problem for problem in outcome.problems)


def test_a_record_names_the_calendar_and_tzdata_versions(dataset: DatasetManifest) -> None:
    with pytest.raises(RecordError, match="calendar_version"):
        _record(dataset, calendar_version=None)
    with pytest.raises(RecordError, match="tzdata_version"):
        _record(dataset, tzdata_version=None)


def test_a_run_record_v1_document_is_refused_by_name(dataset: DatasetManifest) -> None:
    document: dict[str, Any] = copy.deepcopy(run_record_document(_record(dataset)))
    document["record_version"] = "run-record-v1"
    with pytest.raises(RecordError, match="'run-record-v1' is not 'run-record-v3'"):
        run_record_from_document(document)


def test_an_incompatible_setup_or_contract_version_is_reported(
    archive: RawArchive, dataset: DatasetManifest, setup: SetupDefinition
) -> None:
    other_setup = replace(setup, definition_hash="0" * 64)
    outcome = _replay(_record(dataset), archive, other_setup)
    assert outcome.status is ReplayStatus.INCOMPATIBLE and outcome.result is None
    assert any("setup_definition_hash" in problem for problem in outcome.problems)
    outcome = _replay(_record(dataset, contract_version="canonical-output-v2"), archive, setup)
    assert outcome.status is ReplayStatus.INCOMPATIBLE
    assert any("canonical_output_contract_version" in problem for problem in outcome.problems)


def test_a_record_replays_only_under_a_setup_producing_its_output_version(
    archive: RawArchive, dataset: DatasetManifest, setup: SetupDefinition
) -> None:
    """Design 07 "Output and data contracts": v2 under the gates key, v1 otherwise; a manifest
    naming the other version is `incompatible` with one problem naming both."""
    switch = _switch_definition()
    for record, definition in (
        (_record(dataset, contract_version="canonical-output-v2"), setup),
        (_record(dataset, setup_definition_hash=switch.definition_hash), switch),
    ):
        outcome = _replay(record, archive, definition)
        assert outcome.status is ReplayStatus.INCOMPATIBLE and outcome.result is None
        [problem] = outcome.problems
        assert "'canonical-output-v1'" in problem and "'canonical-output-v2'" in problem


def test_a_wrong_recorded_hash_is_diverged_and_none_is_unverified(
    original: EvaluationResult,
    archive: RawArchive,
    dataset: DatasetManifest,
    setup: SetupDefinition,
) -> None:
    diverged = _replay(_record(dataset, result_hash="f" * 64), archive, setup)
    assert diverged.status is ReplayStatus.DIVERGED
    assert diverged.result is not None and diverged.result_hash == canonical_result_hash(original)
    unverified = _replay(_record(dataset), archive, setup)
    assert unverified.status is ReplayStatus.UNVERIFIED
    assert unverified.result_hash == canonical_result_hash(original)


def test_code_and_lock_identity_are_reported_beside_the_result(
    original: EvaluationResult,
    archive: RawArchive,
    dataset: DatasetManifest,
    setup: SetupDefinition,
) -> None:
    record = _record(dataset, result_hash=canonical_result_hash(original))
    outcome = _replay(
        record,
        archive,
        setup,
        current_code_revision=OTHER_REVISION,
        current_dependency_lock_hash=EMPTY_SHA256,
    )
    assert outcome.status is ReplayStatus.REPRODUCED
    assert (outcome.code_revision_matches, outcome.dependency_lock_matches) == (False, True)
    same = _replay(record, archive, setup, current_code_revision=CODE_REVISION)
    assert (same.code_revision_matches, same.dependency_lock_matches) == (True, None)


def test_a_contract_violation_during_evaluation_is_non_reproducible_not_a_crash(
    archive: RawArchive, dataset: DatasetManifest, setup: SetupDefinition
) -> None:
    # 2025-08-14 lies before the setup's validity: evaluate_daily raises a ContractError
    early = _configuration(snapshot_as_of=datetime(2025, 8, 14, 23, 0, tzinfo=UTC))
    record = _record(dataset, as_of=datetime(2025, 8, 15, 0, 0, tzinfo=UTC), configuration=early)
    outcome = _replay(record, archive, setup)
    assert outcome.status is ReplayStatus.NON_REPRODUCIBLE and outcome.result is None
    assert any("valid" in problem for problem in outcome.problems)


# --- the result attached to its record ------------------------------------------------------


def _attach(record: RunRecord, result: EvaluationResult, setup: SetupDefinition) -> AttachedRun:
    """Attach at FINISHED_AT, one minute after the draft's start."""
    return attach_result(record, result, setup, finished_at=FINISHED_AT)


def test_attaching_the_result_finishes_the_draft_record(
    original: EvaluationResult, dataset: DatasetManifest, setup: SetupDefinition
) -> None:
    """The draft gains the result hash and the finish instant, nothing else."""
    draft = _record(dataset)
    attached = _attach(draft, original, setup)
    record = attached.record
    assert record.result_hash == BASELINE_RESULT_HASH
    execution = record.execution
    assert (execution.calculation_run_id, execution.started_at, execution.finished_at) == (
        "run-original",
        STARTED_AT,
        datetime(2026, 8, 28, 20, 7, tzinfo=UTC),
    )
    assert (record.manifest, record.configuration) == (draft.manifest, draft.configuration)
    assert attached.result is original and attached.setup is setup
    expected: dict[str, Any] = run_record_document(draft)
    expected["execution"]["finished_at"] = "2026-08-28T20:07:00.000000Z"
    expected["result_hash"] = BASELINE_RESULT_HASH
    assert run_record_document(record) == expected


def test_an_attach_may_finish_at_the_start_but_not_before_it(
    original: EvaluationResult, dataset: DatasetManifest, setup: SetupDefinition
) -> None:
    """`make_run_record`'s rule through the attach; the draft starts at 2026-08-28T20:06Z."""
    draft = _record(dataset)
    started_at = STARTED_AT
    with pytest.raises(RecordError, match="finished_at must not precede started_at"):
        attach_result(draft, original, setup, finished_at=started_at - timedelta(microseconds=1))
    attached = attach_result(draft, original, setup, finished_at=started_at)
    assert attached.record.execution.finished_at == started_at
    # utc-v1: 22:07 at +02:00 enters as the same instant, 20:07Z, normalised to UTC
    local = datetime(2026, 8, 28, 22, 7, tzinfo=timezone(timedelta(hours=2)))
    execution = attach_result(draft, original, setup, finished_at=local).record.execution
    assert execution.finished_at == datetime(2026, 8, 28, 20, 7, tzinfo=UTC)
    assert execution.finished_at is not None and execution.finished_at.tzinfo is UTC


def test_attaching_a_result_of_another_run_is_refused(
    original: EvaluationResult, dataset: DatasetManifest, setup: SetupDefinition
) -> None:
    """The refusal names the other run's id."""
    other = _record(dataset, calculation_run_id="run-other")
    with pytest.raises(ContractError, match="run-other"):
        _attach(other, original, setup)


def test_attaching_under_another_setup_file_is_refused(
    original: EvaluationResult, dataset: DatasetManifest, setup: SetupDefinition
) -> None:
    """The refusal names the setup as id/version."""
    other = replace(setup, setup_version="v2")
    with pytest.raises(ContractError, match="base_reclaim/v2"):
        _attach(_record(dataset), original, other)


def test_attaching_a_result_of_another_dataset_is_refused(
    original: EvaluationResult, dataset: DatasetManifest, setup: SetupDefinition
) -> None:
    other = replace(original, snapshot=replace(original.snapshot, dataset_manifest_hash="0" * 64))
    with pytest.raises(ContractError, match="0" * 64):
        _attach(_record(dataset), other, setup)


@pytest.mark.parametrize(
    ("setup_id", "setup_version", "definition_hash", "named"),
    [
        ("other_setup", "v1", SETUP_DEFINITION_HASH, "other_setup"),
        ("base_reclaim", "v2", SETUP_DEFINITION_HASH, "v2"),
        ("base_reclaim", "v1", "0" * 64, "0" * 64),
    ],
    ids=["setup_id", "setup_version", "setup_definition_hash"],
)
def test_attaching_a_result_evaluated_under_another_setup_is_refused(
    original: EvaluationResult,
    dataset: DatasetManifest,
    setup: SetupDefinition,
    setup_id: str,
    setup_version: str,
    definition_hash: str,
    named: str,
) -> None:
    """The record and the setup name base_reclaim/v1/ffaaf7a9…, the result's snapshot another."""
    snapshot = replace(
        original.snapshot,
        setup_id=setup_id,
        setup_version=setup_version,
        setup_definition_hash=definition_hash,
    )
    with pytest.raises(ContractError, match=named):
        _attach(_record(dataset), replace(original, snapshot=snapshot), setup)


def test_attaching_a_result_frozen_at_another_daily_cutoff_is_refused(
    original: EvaluationResult, dataset: DatasetManifest, setup: SetupDefinition
) -> None:
    """The record's snapshot_as_of is 2026-08-27T20:05Z, the result claims the day before."""
    snapshot = replace(original.snapshot, as_of=datetime(2026, 8, 26, 20, 5, tzinfo=UTC))
    with pytest.raises(ContractError, match="2026-08-26T20:05"):
        _attach(_record(dataset), replace(original, snapshot=snapshot), setup)


def test_attaching_a_result_reclaimed_at_another_cutoff_is_refused(
    original: EvaluationResult, dataset: DatasetManifest, setup: SetupDefinition
) -> None:
    """The record's as_of is 2026-08-28T20:05Z, the result's stage 6 claims an hour earlier."""
    assert original.reclaim is not None
    reclaim = replace(original.reclaim, as_of=datetime(2026, 8, 28, 19, 5, tzinfo=UTC))
    with pytest.raises(ContractError, match="2026-08-28T19:05"):
        _attach(_record(dataset), replace(original, reclaim=reclaim), setup)


def test_attaching_needs_a_stage_6_part_exactly_when_the_record_names_one(
    original: EvaluationResult, dataset: DatasetManifest, setup: SetupDefinition
) -> None:
    """Either mismatch is refused before the stage-6 cutoffs (the 28th, the 27th) are compared."""
    stripped = replace(original, reclaim=None)
    with pytest.raises(
        ContractError, match="the record's configuration names a stage-6 run, the result has none"
    ):
        _attach(_record(dataset), stripped, setup)
    daily_record = _record(dataset, configuration=_configuration(reclaim=None), as_of=DAILY_AS_OF)
    with pytest.raises(
        ContractError, match="the record is daily-only, the result carries a stage-6 evaluation"
    ):
        _attach(daily_record, original, setup)


def test_attaching_to_a_record_naming_another_result_hash_is_refused(
    original: EvaluationResult, dataset: DatasetManifest, setup: SetupDefinition
) -> None:
    """A record that names a hash must name this result's."""
    with pytest.raises(ContractError, match="a" * 64):
        _attach(_record(dataset, result_hash="a" * 64), original, setup)
    draft = _record(dataset, result_hash=BASELINE_RESULT_HASH)
    attached = _attach(draft, original, setup)
    assert attached.record.result_hash == BASELINE_RESULT_HASH


def test_attaching_a_result_of_another_output_version_is_refused(
    original: EvaluationResult, dataset: DatasetManifest, setup: SetupDefinition
) -> None:
    """A record names the output version its result carries, in both directions."""
    with pytest.raises(
        ContractError,
        match="names the output contract canonical-output-v2, the result carries "
        "canonical-output-v1",
    ):
        _attach(_record(dataset, contract_version="canonical-output-v2"), original, setup)
    snapshot = replace(original.snapshot, canonical_output_contract_version="canonical-output-v2")
    with pytest.raises(
        ContractError,
        match="names the output contract canonical-output-v1, the result carries "
        "canonical-output-v2",
    ):
        _attach(_record(dataset), replace(original, snapshot=snapshot), setup)


# --- the original run in one call --------------------------------------------------------------


def _original_run_document(
    context: RunContext, archive: RawArchive, dataset: DatasetManifest, setup: SetupDefinition
) -> dict[str, Any]:
    """The run document of the fixture's original run recorded in one call under `context`,
    with `_record`'s configuration and cutoffs and the module archive."""
    attached, _ = record_original_run(
        configuration=_configuration(),
        dataset_manifest=dataset,
        as_of=RECLAIM_AS_OF,
        setup=setup,
        calendar_version="nyse-v1",
        context=context,
        read_object=archive.read,
    )
    return run_record_document(attached.record)


def test_the_original_run_in_one_call_records_the_context_and_the_golden_master(
    archive: RawArchive, dataset: DatasetManifest, setup: SetupDefinition
) -> None:
    """The fixed context mints `run-fixed-1` and reads 09:00:00Z, then one second later (its
    docstring); its hand code identity is recorded and the result hash is the golden master."""
    document = _original_run_document(fixed_run_context(), archive, dataset, setup)
    assert document["execution"] == {
        "calculation_run_id": "run-fixed-1",
        "started_at": "2026-09-01T09:00:00.000000Z",
        "finished_at": "2026-09-01T09:00:01.000000Z",
    }
    manifest = document["manifest"]
    assert isinstance(manifest, dict)
    assert (
        manifest["code_revision"],
        manifest["code_revision_dirty"],
        manifest["dependency_lock_hash"],
    ) == (CODE_REVISION, False, EMPTY_SHA256)
    assert document["result_hash"] == BASELINE_RESULT_HASH


def test_the_original_run_in_one_call_records_a_dirty_checkout_dirty(
    archive: RawArchive, dataset: DatasetManifest, setup: SetupDefinition
) -> None:
    """The same run under the fixed context made dirty records the flag it is given."""
    document = _original_run_document(fixed_run_context(dirty=True), archive, dataset, setup)
    manifest = document["manifest"]
    assert isinstance(manifest, dict)
    assert manifest["code_revision_dirty"] is True


# --- a leader_reclaim run replayed ------------------------------------------------------------

# The two market files, by hand in BAR_FILE_HEADER's grammar. MKT-IDX is the
# fixture's SECT-A split-adjusted daily file under another id: 260 closes from 50.00 up by 0.10
# to 75.90 on 2026-08-27, ready 20:01Z, so design 07's EMA50 over the last 250 lags the close by
# (50 - 1) / 2 steps, 75.90 - 2.45 = 73.45 (exact fractions), and the index passes.
# MKT-VOL is one row closing at 16.99, below 17, on 2026-08-27, ready 20:01Z.
MARKET_INDEX_REF = "bars/daily/MKT-IDX.split_adjusted.csv"
MARKET_VOLATILITY_REF = "bars/daily/MKT-VOL.split_adjusted.csv"


def _market_files() -> dict[str, bytes]:
    index = (FIXTURE_DIR / "bars/daily/SECT-A.split_adjusted.csv").read_text(encoding="utf-8")
    volatility = BAR_FILE_HEADER + (
        "MKT-VOL,1d,split_adjusted,2026-08-27T13:30:00Z,2026-08-27T20:00:00Z,16.99,16.99,16.99,"
        "16.99,0,true,,2026-08-27T20:00:05Z,2026-08-27T20:01:00Z\n"
    )
    return {
        MARKET_INDEX_REF: index.replace("SECT-A,", "MKT-IDX,").encode("utf-8"),
        MARKET_VOLATILITY_REF: volatility.encode("utf-8"),
    }


LEADERS = ("SYN-A1", "SYN-A2")
INDEX_VALUES = {"market_index_close": "75.90000000", "market_index_ema_50": "73.45000000"}


@pytest.mark.parametrize(
    ("volatility", "watchlist", "leader_stage_5", "leader_market"),
    [
        pytest.param(
            "MKT-VOL",
            LEADERS,
            (StageStatus.PASS, None, ()),
            {**INDEX_VALUES, "volatility_close": "16.99000000"},
            id="both-ids",
        ),
        pytest.param(
            "MKT-NONE",
            (),
            (StageStatus.UNKNOWN, ReasonCode.BARS_MISSING, ("volatility_close",)),
            INDEX_VALUES,
            id="volatility-without-bars",
        ),
    ],
)
def test_a_leader_reclaim_run_replays_reproduced_under_another_run_id(
    archive: RawArchive,
    dataset: DatasetManifest,
    volatility: str,
    watchlist: tuple[str, ...],
    leader_stage_5: tuple[StageStatus, ReasonCode | None, tuple[str, ...]],
    leader_market: dict[str, str],
) -> None:
    """The switch definition over the demo dataset plus the two market files replays `reproduced`;
    SYN-A's leaders are ceil(0.20 x 9) = 2. A volatility id with no bars is a result, not missing
    evidence: the leaders are stage-5 UNKNOWN (design 07: an unknown market leaves them unknown)."""
    switch = _switch_definition()
    files = _market_files()
    market_dataset = _with_inputs(
        dataset,
        *(
            make_dataset_manifest_input(
                input_kind="bar_file", input_ref=ref, content_hash=hashlib.sha256(data).hexdigest()
            )
            for ref, data in sorted(files.items())
        ),
    )
    for data in files.values():
        archive.store(data)  # content-addressed: the shared archive gains two objects
    draft = _start(
        market_dataset,
        configuration=replace(_market_configuration(), volatility_instrument_id=volatility),
        setup_definition_hash=switch.definition_hash,
        contract_version=output_contract_version(switch),
    )
    inputs = resolve_recorded_inputs(draft, read_object=archive.read)
    run = _run("run-original", STARTED_AT, market_dataset.manifest_hash)
    result = evaluate_recorded_inputs(inputs, draft, setup=switch, run=run)
    record = _attach(draft, result, switch).record
    assert record.manifest.canonical_output_contract_version == "canonical-output-v2"
    document = canonical_result_document(result)
    assert document["canonical_output_contract_version"] == "canonical-output-v2"
    outcome = _replay(record, archive, switch, run=_replay_run(market_dataset.manifest_hash))
    assert outcome.status is ReplayStatus.REPRODUCED and outcome.problems == ()
    assert outcome.result_hash == record.result_hash == canonical_result_hash(result)
    assert outcome.result is not None
    for snapshot in (result.snapshot, outcome.result.snapshot):
        assert tuple(row.instrument_id for row in snapshot.watchlist) == watchlist
        stage_5 = {e.instrument_id: e for e in snapshot.evaluations if e.stage is Stage.SETUP}
        assert len(stage_5) == 9
        for instrument_id, evaluation in stage_5.items():
            if instrument_id in LEADERS:
                status = (evaluation.status, evaluation.reason_code, evaluation.missing)
                assert status == leader_stage_5, instrument_id
                assert _market_values(evaluation) == leader_market, instrument_id
            else:
                status_pair = (evaluation.status, evaluation.reason_code)
                failed = (StageStatus.FAIL, ReasonCode.PRIOR_STAGE_FAILED)
                assert status_pair == failed, instrument_id


# --- a dated index-membership input replayed --------------------------------------------------

# The membership file, by hand in the kind's fixture-csv-v1 columns: the ten SYN-A
# stocks bound to IDX-NDX from 2025-01-01, open, known since then; SYN-B1 and SYN-B2 are listed
# in no binding.
INDEX_MEMBERSHIP_REF = "instruments/index_membership.csv"


def _index_membership_file(numbers: range = range(1, 11)) -> bytes:
    rows = "".join(
        f"SYN-A{n},IDX-NDX,2025-01-01T00:00:00Z,,2025-01-01T00:00:00Z,hand\n" for n in numbers
    )
    return ("instrument_id,index_id,valid_from,valid_to,known_at,source\n" + rows).encode()


def _indexed_definition() -> SetupDefinition:
    """The shipped document plus `universe.index_ids` ["IDX-NDX"], through
    `test_daily_funnel._shipped_with`."""
    universe = json.loads(SETUP_FILE.read_text(encoding="utf-8"))["definition"]["universe"]
    return _shipped_with({"universe": {**universe, "index_ids": ["IDX-NDX"]}})


def _universe(result: EvaluationResult) -> dict[str, FunnelEvaluation]:
    return {e.instrument_id: e for e in result.snapshot.evaluations if e.stage is Stage.UNIVERSE}


def test_an_index_membership_file_replays_and_a_dataset_without_one_has_no_source(
    archive: RawArchive, dataset: DatasetManifest
) -> None:
    """SYN-B2, in no binding, FAILs the universe on the membership; without the input there is no
    source (None, never an empty tuple), so SYN-A2 is UNKNOWN and no stock FAILs on it."""
    indexed = _indexed_definition()
    data = _index_membership_file()
    archive.store(data)  # content-addressed: the shared archive gains one object
    listed = _with_inputs(
        dataset,
        make_dataset_manifest_input(
            input_kind="index_membership_file",
            input_ref=INDEX_MEMBERSHIP_REF,
            content_hash=hashlib.sha256(data).hexdigest(),
        ),
    )
    draft = _start(listed, setup_definition_hash=indexed.definition_hash)
    inputs = resolve_recorded_inputs(draft, read_object=archive.read)
    assert inputs.resolved_inputs == len(listed.inputs) + 2 == 61
    assert inputs.daily.index_memberships is not None
    assert [m.instrument_id for m in inputs.daily.index_memberships] == [
        f"SYN-A{n}" for n in range(1, 11)
    ]
    run = _run("run-original", STARTED_AT, listed.manifest_hash)
    result = evaluate_recorded_inputs(inputs, draft, setup=indexed, run=run)
    universe = _universe(result)
    assert (universe["SYN-A2"].status, universe["SYN-A2"].reason_code) == (StageStatus.PASS, None)
    assert (universe["SYN-B2"].status, universe["SYN-B2"].reason_code) == (
        StageStatus.FAIL,
        ReasonCode.UNIVERSE_NOT_INDEX_MEMBER,
    )
    record = _attach(draft, result, indexed).record
    outcome = _replay(record, archive, indexed, run=_replay_run(listed.manifest_hash))
    assert outcome.status is ReplayStatus.REPRODUCED and outcome.problems == ()
    assert outcome.result_hash == record.result_hash == canonical_result_hash(result)

    bare = _start(dataset, setup_definition_hash=indexed.definition_hash)
    bare_inputs = resolve_recorded_inputs(bare, read_object=archive.read)
    assert bare_inputs.daily.index_memberships is None
    bare_result = evaluate_recorded_inputs(
        bare_inputs, bare, setup=indexed, run=_run("run-original", STARTED_AT)
    )
    syn_a2 = _universe(bare_result)["SYN-A2"]
    assert (syn_a2.status, syn_a2.reason_code, syn_a2.missing) == (
        StageStatus.UNKNOWN,
        ReasonCode.INDEX_MEMBERSHIP_UNKNOWN,
        ("index_membership",),
    )
    assert ReasonCode.UNIVERSE_NOT_INDEX_MEMBER not in {
        e.reason_code for e in bare_result.snapshot.evaluations
    }


def test_two_index_membership_files_of_one_record_are_both_resolved(
    archive: RawArchive, dataset: DatasetManifest
) -> None:
    """Bindings may come from several sources: SYN-A1 to SYN-A5 from one file and SYN-A6 to
    SYN-A10 from the other, never only the last file's."""
    indexed = _indexed_definition()
    files = {
        "instruments/index_membership_a.csv": _index_membership_file(range(1, 6)),
        "instruments/index_membership_b.csv": _index_membership_file(range(6, 11)),
    }
    extra = []
    for ref, data in files.items():
        archive.store(data)
        extra.append(
            make_dataset_manifest_input(
                input_kind="index_membership_file",
                input_ref=ref,
                content_hash=hashlib.sha256(data).hexdigest(),
            )
        )
    draft = _start(_with_inputs(dataset, *extra), setup_definition_hash=indexed.definition_hash)
    inputs = resolve_recorded_inputs(draft, read_object=archive.read)
    assert inputs.daily.index_memberships is not None
    assert sorted(m.instrument_id for m in inputs.daily.index_memberships) == sorted(
        f"SYN-A{n}" for n in range(1, 11)
    )


# --- the replay command through the fixed run context ----------------------------------------


@pytest.mark.parametrize(
    (
        "record_dirty",
        "context_revision",
        "context_dirty",
        "context_lock",
        "code_matches",
        "lock_matches",
    ),
    [
        (False, CODE_REVISION, False, EMPTY_SHA256, True, True),
        (False, CODE_REVISION, True, EMPTY_SHA256, False, True),
        (False, CODE_REVISION, False, "f" * 64, True, False),
        (True, CODE_REVISION, False, EMPTY_SHA256, False, True),
        (False, OTHER_REVISION, False, EMPTY_SHA256, False, True),
    ],
    ids=["P1-clean", "P2-dirty-context", "P3-other-lock", "P4-dirty-record", "P5-other-revision"],
)
def test_the_replay_command_writes_the_fixed_context_beside_the_result(
    archive: RawArchive,
    dataset: DatasetManifest,
    tmp_path: Path,
    record_dirty: bool,
    context_revision: str,
    context_dirty: bool,
    context_lock: str,
    code_matches: bool,
    lock_matches: bool,
) -> None:
    """The execution values are the fixed context's first two clock readings and first minted id;
    `result.json` hashes to the baseline in every case: the identity sits beside the result."""
    record = _record(dataset, result_hash=BASELINE_RESULT_HASH, code_revision_dirty=record_dirty)
    (tmp_path / "run.json").write_bytes(canonical_json_bytes(run_record_document(record)))
    shutil.copyfile(SETUP_FILE, tmp_path / "setup.json")
    output = tmp_path / "replay"
    replayed = run_replay(
        run_manifest=tmp_path / "run.json",
        output=output,
        raw_dir=archive.root,
        schema_dir=SCHEMA_DIR,
        setup_path=None,
        context=fixed_run_context(
            revision=context_revision, dirty=context_dirty, dependency_lock_hash=context_lock
        ),
    )
    assert replayed == ReplayResult(
        status=ReplayStatus.REPRODUCED, problems=(), replay_run_id="run-fixed-1", output=output
    )
    assert {path.name for path in output.iterdir()} == {
        "replay.json",
        "result.json",
        "report.json",
        "report.html",
        "setup.json",
    }
    execution = {
        "calculation_run_id": "run-fixed-1",
        "started_at": "2026-09-01T09:00:00.000000Z",
        "finished_at": "2026-09-01T09:00:01.000000Z",
        "code_revision": context_revision,
        "code_revision_dirty": context_dirty,
        "dependency_lock_hash": context_lock,
    }
    document = {
        "replay_version": "replay-v1",
        "status": "reproduced",
        "problems": [],
        "recorded": {
            "calculation_run_id": "run-original",
            "run_manifest_hash": record.manifest.manifest_hash,
            "result_hash": BASELINE_RESULT_HASH,
        },
        "replay": execution,
        "result_hash": BASELINE_RESULT_HASH,
        "resolved_inputs": 60,
        "code_revision_matches": code_matches,
        "dependency_lock_matches": lock_matches,
    }
    plain = json.dumps(document, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    assert (output / "replay.json").read_bytes() == plain.encode("utf-8")
    replay = json.loads((output / "report.json").read_text(encoding="utf-8"))["replay"]
    assert replay["execution"] == execution
    assert (replay["code_revision_matches"], replay["dependency_lock_matches"]) == (
        code_matches,
        lock_matches,
    )
    assert hashlib.sha256((output / "result.json").read_bytes()).hexdigest() == BASELINE_RESULT_HASH


def test_the_replay_command_writes_a_set_without_a_result_when_nothing_was_reproduced(
    archive: RawArchive, dataset: DatasetManifest, tmp_path: Path
) -> None:
    """A record pinning the corporate-action file as its calendar replays to no result; the set
    is still written, without result.json."""
    configuration = replace(_configuration(), calendar_hash=CORPORATE_ACTIONS_HASH)
    record = _record(dataset, result_hash=BASELINE_RESULT_HASH, configuration=configuration)
    (tmp_path / "run.json").write_bytes(canonical_json_bytes(run_record_document(record)))
    shutil.copyfile(SETUP_FILE, tmp_path / "setup.json")
    output = tmp_path / "replay"
    replayed = run_replay(
        run_manifest=tmp_path / "run.json",
        output=output,
        raw_dir=archive.root,
        schema_dir=SCHEMA_DIR,
        setup_path=None,
        context=fixed_run_context(),
    )
    assert replayed.status is ReplayStatus.NON_REPRODUCIBLE
    assert {path.name for path in output.iterdir()} == {
        "replay.json",
        "report.json",
        "report.html",
        "setup.json",
    }


# --- resolution and record edge cases -------------------------------------------------------


def test_two_objects_under_one_ref_are_both_parsed_under_their_own_hash(
    archive: RawArchive, dataset: DatasetManifest, setup: SetupDefinition
) -> None:
    doubled = _with_inputs(
        dataset,
        make_dataset_manifest_input(
            input_kind="bar_file",
            input_ref="bars/daily/SYN-B1.raw.csv",
            content_hash=CORRECTION_HASH,
        ),
    )
    assert len(doubled.inputs) == len(dataset.inputs) + 1 == 59
    # content-addressed: the shared archive gains one object no other record names
    archive.store((FIXTURE_DIR / "corrections/SYN-B1.2026-08-27.csv").read_bytes())
    resolved = resolve_recorded_inputs(_record(doubled), read_object=archive.read)
    assert resolved.resolved_inputs == 61
    by_object = Counter(bar.raw_object_hash for bar in resolved.daily.bars)
    assert (by_object[SYN_B1_RAW_HASH], by_object[CORRECTION_HASH]) == (260, 3)
    closes = sorted(
        str(bar.close)
        for bar in resolved.daily.bars
        if bar.key.instrument_id == "SYN-B1"
        and bar.key.price_basis is PriceBasis.RAW
        and bar.key.interval_start == datetime(2026, 8, 27, 13, 30, tzinfo=UTC)
    )
    assert closes == ["4.99", "5.02"]
    outcome = _replay(_record(doubled), archive, setup, run=_replay_run(doubled.manifest_hash))
    assert outcome.status is ReplayStatus.UNVERIFIED
    assert outcome.problems == () and outcome.resolved_inputs == 61


def test_a_run_identity_naming_another_dataset_is_incompatible(
    archive: RawArchive, dataset: DatasetManifest, setup: SetupDefinition
) -> None:
    record = _record(dataset)
    outcome = _replay(record, archive, setup, run=_replay_run("0" * 64))
    assert outcome.status is ReplayStatus.INCOMPATIBLE and outcome.result is None
    assert len(outcome.problems) == 1
    assert "0" * 64 in outcome.problems[0] and DATASET_HASH in outcome.problems[0]
    resolved = resolve_recorded_inputs(record, read_object=archive.read)
    with pytest.raises(ContractError, match="dataset"):
        evaluate_recorded_inputs(resolved, record, setup=setup, run=_replay_run("0" * 64))


def test_a_dirty_record_never_matches_a_code_revision(
    original: EvaluationResult,
    archive: RawArchive,
    dataset: DatasetManifest,
    setup: SetupDefinition,
) -> None:
    record = _record(dataset, result_hash=canonical_result_hash(original), code_revision_dirty=True)
    outcome = _replay(record, archive, setup, current_code_revision=CODE_REVISION)
    assert outcome.status is ReplayStatus.REPRODUCED
    assert outcome.code_revision_matches is False
    assert _replay(record, archive, setup).code_revision_matches is None
    # the rule is symmetric: a dirty current checkout matches no clean record either
    clean = _record(dataset, result_hash=canonical_result_hash(original))
    dirty_here = _replay(
        clean, archive, setup, current_code_revision=CODE_REVISION, current_code_revision_dirty=True
    )
    assert (dirty_here.status, dirty_here.code_revision_matches) == (ReplayStatus.REPRODUCED, False)


def test_an_unparsable_retained_object_is_non_reproducible(
    archive: RawArchive, dataset: DatasetManifest, setup: SetupDefinition
) -> None:
    # an unbalanced quote followed by 140 000 characters exceeds the csv field limit (131072)
    bad = (
        BAR_FILE_HEADER
        + "SYN-A1,1m,raw,2026-08-28T13:30:00Z,2026-08-28T13:31:00Z,99.60,99.63,99.60,99.63,2000,"
        + 'true,,2026-08-28T13:31:05Z,"'
        + "x" * 140_000
        + "\n"
    ).encode()
    manifest = _with_inputs(
        dataset,
        make_dataset_manifest_input(
            input_kind="bar_file",
            input_ref="bars/daily/BAD.raw.csv",
            content_hash=hashlib.sha256(bad).hexdigest(),
        ),
    )
    archive.store(bad)  # content-addressed and named by no other record
    outcome = _replay(_record(manifest), archive, setup, run=_replay_run(manifest.manifest_hash))
    assert outcome.status is ReplayStatus.NON_REPRODUCIBLE and outcome.result is None
    assert len(outcome.problems) == 1 and "bars/daily/BAD.raw.csv" in outcome.problems[0]


def test_a_record_with_an_unknown_input_kind_is_rejected_on_load(dataset: DatasetManifest) -> None:
    tampered: dict[str, Any] = copy.deepcopy(run_record_document(_record(dataset)))
    first_bar_file = next(
        item for item in tampered["dataset_manifest"]["inputs"] if item["input_kind"] == "bar_file"
    )
    first_bar_file["input_kind"] = "bar_files"
    with pytest.raises(RecordError, match="input_kind"):
        run_record_from_document(tampered)


def test_a_daily_only_record_runs_at_its_snapshot_cutoff(dataset: DatasetManifest) -> None:
    daily_only = _configuration(reclaim=None)
    with pytest.raises(RecordError, match="snapshot_as_of"):
        _record(dataset, configuration=daily_only)  # as_of is the stage-6 cutoff
    record = _record(dataset, configuration=daily_only, as_of=DAILY_AS_OF)
    assert record.configuration.reclaim is None and record.manifest.as_of == DAILY_AS_OF


def test_the_record_pins_the_raw_minute_basis(dataset: DatasetManifest) -> None:
    adjusted = _configuration(
        reclaim=ReclaimConfiguration(
            timeframe=Timeframe.THIRTY_MINUTE, price_basis=PriceBasis.SPLIT_ADJUSTED
        )
    )
    with pytest.raises(RecordError, match="price_basis"):
        _record(dataset, configuration=adjusted)


def test_the_record_pins_the_completion_wait(dataset: DatasetManifest) -> None:
    # The 60 s wait of design 03 fixes each session's completeness instant; it is a
    # contract constant, and the record carries it so a replay cannot run under another one
    slower = _configuration(
        reclaim=ReclaimConfiguration(
            timeframe=Timeframe.THIRTY_MINUTE,
            price_basis=PriceBasis.RAW,
            completion_wait=timedelta(seconds=90),
        )
    )
    with pytest.raises(RecordError, match="completion_wait"):
        _record(dataset, configuration=slower)
    for value in (True, "60", 60.0, None):
        document: dict[str, Any] = copy.deepcopy(run_record_document(_record(dataset)))
        document["configuration"]["reclaim"]["completion_wait_seconds"] = value
        with pytest.raises(RecordError, match="completion_wait_seconds"):
            run_record_from_document(document)


def test_an_out_of_range_completion_wait_is_refused_not_raised(dataset: DatasetManifest) -> None:
    # A timedelta holds at most 999 999 999 days, so 86 400 000 000 000 s (10**9 days) and
    # 10**20 s overflow; the loader refuses the record instead of raising past it
    for value in (86_400_000_000_000, 10**20):
        document: dict[str, Any] = copy.deepcopy(run_record_document(_record(dataset)))
        document["configuration"]["reclaim"]["completion_wait_seconds"] = value
        with pytest.raises(RecordError, match="malformed.*OverflowError"):
            run_record_from_document(document)


def test_a_run_record_v3_document_without_the_completion_wait_is_refused(
    dataset: DatasetManifest,
) -> None:
    # missing data stays explicit: the loader never supplies the 60 s constant itself
    document: dict[str, Any] = copy.deepcopy(run_record_document(_record(dataset)))
    del document["configuration"]["reclaim"]["completion_wait_seconds"]
    with pytest.raises(RecordError, match="completion_wait_seconds"):
        run_record_from_document(document)


def test_a_run_record_v2_document_is_refused_by_name(dataset: DatasetManifest) -> None:
    # a run-record-v2 document names no completion wait
    document: dict[str, Any] = copy.deepcopy(run_record_document(_record(dataset)))
    document["record_version"] = "run-record-v2"
    del document["configuration"]["reclaim"]["completion_wait_seconds"]
    with pytest.raises(RecordError, match="'run-record-v2' is not 'run-record-v3'"):
        run_record_from_document(document)


# --- comparison ----------------------------------------------------------------------------


def test_the_outcome_hands_back_the_resolved_inputs_for_the_report(
    archive: RawArchive, dataset: DatasetManifest, setup: SetupDefinition
) -> None:
    """The replay report maps each instrument to its raw inputs, so the outcome carries them
    whenever resolution succeeded (58 inputs, 2 data-only)."""
    record = _record(dataset)
    resolved = _replay(record, archive, setup)
    assert resolved.inputs is not None
    assert resolved.inputs.resolved_inputs == resolved.resolved_inputs == 60
    assert {bar.raw_object_hash for bar in resolved.inputs.daily.bars} <= {
        item.content_hash for item in dataset.inputs
    }
    incompatible = _replay(record, archive, replace(setup, definition_hash="0" * 64))
    assert incompatible.status is ReplayStatus.INCOMPATIBLE
    assert incompatible.inputs is None


def test_a_record_refuses_a_run_id_with_the_setup_instance_separator(
    dataset: DatasetManifest,
) -> None:
    """The recorded run id names the setup instances `<run id>:<instrument id>`."""
    record = _record(dataset)
    with pytest.raises(RecordError, match="':'"):
        make_run_record(
            manifest=record.manifest,
            execution=replace(record.execution, calculation_run_id="run-a:b"),
            configuration=record.configuration,
            dataset_manifest=record.dataset_manifest,
            result_hash=None,
        )


def test_compare_documents_reports_every_difference_by_path(original: EvaluationResult) -> None:
    left = canonical_result_document(original)
    assert compare_documents(left, copy.deepcopy(left)) == ()
    right: dict[str, Any] = copy.deepcopy(left)
    right["reclaim"]["evaluations"][0]["events"][0]["close"] = "100.51000000"
    assert compare_documents(left, right) == (
        Difference(
            path="reclaim.evaluations[0].events[0].close",
            left="100.50000000",
            right="100.51000000",
        ),
    )
    del right["snapshot"]["beyond_limit"]
    right["extra"] = True
    differences = compare_documents(left, right)
    assert Difference(path="snapshot.beyond_limit", left=[], right=MISSING) in differences
    assert Difference(path="extra", left=MISSING, right=True) in differences
    assert len(differences) == 3


def test_compare_documents_reports_each_index_one_list_lacks() -> None:
    # Module docstring of comparison: "A key or index present on one side only is reported
    # against `MISSING`", and `compare_documents` lists "every difference ..., in path order";
    # `Difference.path` "uses dotted keys and `[index]` lists". The longer list has the indexes
    # 2 and 3 alone, the first of them exactly at the shorter list's length; an empty list lacks
    # the index 0.
    shorter: dict[str, CanonicalValue] = {"rows": ["a", "b"], "none": []}
    longer: dict[str, CanonicalValue] = {"rows": ["a", "b", "c", "d"], "none": [None]}
    assert compare_documents(shorter, longer) == (
        Difference(path="none[0]", left=MISSING, right=None),
        Difference(path="rows[2]", left=MISSING, right="c"),
        Difference(path="rows[3]", left=MISSING, right="d"),
    )
    assert compare_documents(longer, shorter) == (
        Difference(path="none[0]", left=None, right=MISSING),
        Difference(path="rows[2]", left="c", right=MISSING),
        Difference(path="rows[3]", left="d", right=MISSING),
    )


# --- no network, process or model path ------------------------------------------------------


def _imported_modules(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module is not None:
            names.add(node.module.split(".")[0])
    return names


STAGE_6_AND_REPLAY_MODULES = (
    swing.calculation.sessions,
    swing.calculation.session_calendar,
    swing.calculation.aggregation,
    swing.calculation.reclaim,
    swing.calculation.result,
    swing.replay.record,
    swing.replay.original,
    swing.replay.comparison,
)


@pytest.mark.parametrize("module", STAGE_6_AND_REPLAY_MODULES)
def test_the_stage_6_and_replay_modules_import_no_network_or_process_module(module: Any) -> None:
    assert _imported_modules(Path(module.__file__)).isdisjoint(FORBIDDEN_IMPORTS)


def test_the_retained_calendar_and_corporate_actions_hash_as_recorded() -> None:
    assert hashlib.sha256(CALENDAR_FILE.read_bytes()).hexdigest() == CALENDAR_HASH
    assert (
        hashlib.sha256((FIXTURE_DIR / "corporate_actions.csv").read_bytes()).hexdigest()
        == CORPORATE_ACTIONS_HASH
    )


def test_a_deeply_nested_record_file_is_a_record_error(tmp_path: Path) -> None:
    # 100 000 nested arrays overflow the JSON decoder's recursion (measured); the loader names
    # the file instead of letting RecursionError escape
    path = tmp_path / "deep.json"
    path.write_text("[" * 100_000 + "]" * 100_000, encoding="ascii")
    with pytest.raises(RecordError, match="nested"):
        load_run_record(path)


def test_a_record_file_that_is_not_utf_8_is_named_as_such(tmp_path: Path) -> None:
    path = tmp_path / "latin1.json"
    path.write_bytes(b'{"record_version": "\xe9"}')
    with pytest.raises(RecordError, match="UTF-8"):
        load_run_record(path)


def test_a_record_file_with_a_text_that_is_not_valid_unicode_is_a_record_error(
    dataset: DatasetManifest, tmp_path: Path
) -> None:
    # A lone surrogate escape (\ud800) is valid JSON and is written back byte-identical in the
    # canonical form, but encoding it as UTF-8 raises UnicodeEncodeError (measured);
    # the execution block lies outside every hash, so only the text check can refuse it.
    document: dict[str, Any] = copy.deepcopy(run_record_document(_record(dataset)))
    document["execution"]["calculation_run_id"] = "run-\ud800"
    path = tmp_path / "run.json"
    path.write_bytes(canonical_json_bytes(document))
    assert b'"calculation_run_id":"run-\\ud800"' in path.read_bytes()
    with pytest.raises(RecordError, match="not valid Unicode") as caught:
        load_run_record(path)
    assert str(path) in str(caught.value)
    str(caught.value).encode("utf-8")


# --- a move_and_base run replayed ------------------------------------------------------------


def _move_and_base_definition() -> SetupDefinition:
    """`base_reclaim_v1` under the gates `move_and_base`, with windows the demo dataset fills:
    the move over 60 sessions at least 0, the base's 20 sessions in 2 parts, SMA10 and SMA20 each
    rising over one session, the ADR over 20, half sold at the third session and the rest trailed
    on 10 closes, ranked by R60, gain ranks over 20 and 60."""
    shipped = json.loads((SETUP_FILE).read_text(encoding="utf-8"))["definition"]
    return _shipped_with(
        {
            "gates": "move_and_base",
            "leader": {"move_window": 60, "min_move": "0"},
            "consolidation": {
                **shipped["consolidation"],
                "higher_low_parts": 2,
                "trend_windows": [10, 20],
                "trend_lag": 1,
            },
            "setup": {
                **shipped["setup"],
                "adr_window": 20,
                "sale_session": 3,
                "sale_fraction": "0.5",
                "trail_window": 10,
            },
            "ranking": {**shipped["ranking"], "return_window": 60, "gain_rank_windows": [20, 60]},
        }
    )


def test_a_move_and_base_run_replays_reproduced_and_verifies_equal(
    archive: RawArchive, dataset: DatasetManifest, tmp_path: Path
) -> None:
    """A daily-only `canonical-output-v3` run over the demo dataset replays `reproduced` under
    another run id, a row's stop and the gain ranks inside the compared bytes; its result and the
    replayed one verify `equal: canonical-output-v3 <hash>`; its report is `report-v6`, the gain
    ranks of both windows and no level of a row's setup. A stage-6 configuration is refused: the
    form has no stage 6."""
    definition = _move_and_base_definition()
    draft = _start(
        dataset,
        as_of=DAILY_AS_OF,
        configuration=_configuration(reclaim=None),
        setup_definition_hash=definition.definition_hash,
        contract_version=output_contract_version(definition),
    )
    inputs = resolve_recorded_inputs(draft, read_object=archive.read)
    result = evaluate_recorded_inputs(
        inputs, draft, setup=definition, run=_run("run-original", STARTED_AT)
    )
    record = _attach(draft, result, definition).record
    assert record.manifest.canonical_output_contract_version == "canonical-output-v3"
    outcome = _replay(record, archive, definition)
    assert outcome.status is ReplayStatus.REPRODUCED and outcome.problems == ()
    assert outcome.result is not None and outcome.result_hash == record.result_hash
    replayed: Any = canonical_result_document(outcome.result)
    assert replayed["canonical_output_contract_version"] == "canonical-output-v3"
    assert replayed["snapshot"]["watchlist"], "the demo dataset gives the form a row"
    assert all("stop" in row["setup"] for row in replayed["snapshot"]["watchlist"])
    assert set(replayed["snapshot"]["gain_ranks"]) == {"20", "60"}
    for name, evaluated in (("original", result), ("replayed", outcome.result)):
        directory = tmp_path / name
        directory.mkdir()
        (directory / "run.json").write_bytes(canonical_json_bytes(run_record_document(record)))
        (directory / "result.json").write_bytes(
            canonical_json_bytes(canonical_result_document(evaluated))
        )
    verified = run_verify(tmp_path / "original", tmp_path / "replayed")
    assert verified.equal is True
    assert verified.lines[-1] == f"equal: canonical-output-v3 {record.result_hash}"
    report: Any = json.loads(
        report_json_bytes(
            build_original_report(
                record=record,
                result=result,
                setup=definition,
                provenance=Provenance(raw_inputs={}, finality={}, finality_stored=False, events={}),
                note=None,
            )
        )
    )
    assert report["report_version"] == "report-v6"
    assert [window["window"] for window in report["gain_ranks"]] == [20, 60]
    assert report["candidates"], "the watchlist's rows"
    for row in report["candidates"]:
        assert set(row["setup"]) == {"setup_instance_id", "as_of", "expires_at"}
    staged = _start(
        dataset,
        setup_definition_hash=definition.definition_hash,
        contract_version=output_contract_version(definition),
    )
    with pytest.raises(ContractError, match="canonical-output-v3 snapshot has no stage 6"):
        evaluate_recorded_inputs(
            resolve_recorded_inputs(staged, read_object=archive.read),
            staged,
            setup=definition,
            run=_run("run-original", STARTED_AT),
        )
