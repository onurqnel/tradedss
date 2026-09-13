"""Independent references for the original-run replay and the canonical comparison (#4).

The retained inputs are the fixture files stored content-addressed in a temporary raw
archive, exactly as `swing ingest` stores them; the run record pins them by hash. The
configuration hash and the event key are `sha256sum` results over hand-written canonical
documents (worklog 2026-09-11); every other expectation is a relation the design fixes
(equality across execution ids, an explicit failure when evidence is missing), never a value
produced by the module under test.
"""

import ast
import copy
import hashlib
import json
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

import swing.calculation.aggregation
import swing.calculation.reclaim
import swing.calculation.result
import swing.calculation.sessions
import swing.replay.comparison
import swing.replay.original
import swing.replay.record
from swing.calculation.contracts import (
    CANONICAL_OUTPUT_CONTRACT_VERSION,
    canonical_json_bytes,
    make_calculation_run_manifest,
)
from swing.calculation.funnel import RunIdentity
from swing.calculation.result import (
    EvaluationResult,
    canonical_result_document,
    canonical_result_hash,
)
from swing.calculation.setup import SetupDefinition
from swing.calculation.types import DatasetManifest, PriceBasis, RunMode, Timeframe
from swing.infrastructure.archive import RawArchive
from swing.infrastructure.setups import load_setup_file
from swing.ingestion.dataset import load_manifest
from swing.replay.comparison import MISSING, Difference, compare_documents
from swing.replay.original import (
    ReplayStatus,
    evaluate_recorded_inputs,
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
)

ROOT = Path(__file__).resolve().parents[2]
FIXTURE_DIR = ROOT / "fixtures" / "demo"
SCHEMA_DIR = ROOT / "schemas"
DAILY_AS_OF = datetime(2026, 8, 27, 20, 5, tzinfo=UTC)
RECLAIM_AS_OF = datetime(2026, 8, 28, 20, 5, tzinfo=UTC)
# sha256sum of the demo manifest's hashed fields as sorted-keys JSON, computed in the shell
# with the plain json module (2026-09-13, issue #11: the feed entered the hashed document;
# the 2026-09-10 value was b0a59cd6…8461).
DATASET_HASH = "de0b542f00f2d0ea42ec6346fd326275ec3f3814c6606fc177d8731fa80650b8"
SESSION_LIST_HASH = "7b8b3a93b04777157fd6f046981337c63a770fc2b6563e0c7b0c06ce8f4e5df7"
CORPORATE_ACTIONS_HASH = "6a56ff806534818083cbb19a19fb125a3eefa5ee9f742f7deaf5aafa82410ff8"
# sha256sum of the hand-written 381-byte canonical configuration document below.
CONFIGURATION_HASH = "5e43f35ee2671c5eb6c72f9735bc7825e73d892229dc5affabd67c92e43c10cb"
CONFIGURATION_BYTES = (
    b'{"benchmark_instrument_id":"BENCH","corporate_actions_hash":"'
    + CORPORATE_ACTIONS_HASH.encode()
    + b'","feed":"fixture","reclaim":{"price_basis":"raw","timeframe":"30m"},'
    b'"sector_proxies":{"SYN-A":"SECT-A","SYN-B":"SECT-B"},"session_list_hash":"'
    + SESSION_LIST_HASH.encode()
    + b'","snapshot_as_of":"2026-08-27T20:05:00.000000Z"}'
)
EVENT_KEY = "1aa36508894c7ced2c9ff03f323cad58f9dbf0d0c30a8a01fed8a54d4ecd4a59"
CODE_REVISION = "0123456789abcdef0123456789abcdef01234567"
OTHER_REVISION = "fedcba9876543210fedcba9876543210fedcba98"
EMPTY_SHA256 = "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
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
    return load_setup_file(ROOT / "setups" / "base_reclaim_v1.json", schema_dir=SCHEMA_DIR)


@pytest.fixture(scope="module")
def dataset() -> DatasetManifest:
    manifest = load_manifest(FIXTURE_DIR / "manifest.json", schema_dir=SCHEMA_DIR).manifest
    assert manifest.manifest_hash == DATASET_HASH
    return manifest


def _fill(archive: RawArchive, dataset: DatasetManifest, *, skip: str | None = None) -> None:
    """Store what the demo retains: every manifest input plus the two data-only files."""
    for item in dataset.inputs:
        if item.input_ref != skip:
            archive.store((FIXTURE_DIR / item.input_ref).read_bytes())
    for name in ("sessions.csv", "corporate_actions.csv"):
        archive.store((FIXTURE_DIR / name).read_bytes())


@pytest.fixture(scope="module")
def archive(tmp_path_factory: pytest.TempPathFactory, dataset: DatasetManifest) -> RawArchive:
    archive = RawArchive(tmp_path_factory.mktemp("archive"))
    _fill(archive, dataset)
    return archive


def _configuration(
    *,
    snapshot_as_of: datetime = DAILY_AS_OF,
    corporate_actions_hash: str | None = CORPORATE_ACTIONS_HASH,
) -> RunConfiguration:
    return RunConfiguration(
        snapshot_as_of=snapshot_as_of,
        feed="fixture",
        benchmark_instrument_id="BENCH",
        sector_proxies={"SYN-A": "SECT-A", "SYN-B": "SECT-B"},
        session_list_hash=SESSION_LIST_HASH,
        corporate_actions_hash=corporate_actions_hash,
        reclaim=ReclaimConfiguration(timeframe=Timeframe.THIRTY_MINUTE, price_basis=PriceBasis.RAW),
    )


def _record(
    dataset: DatasetManifest,
    *,
    result_hash: str | None = None,
    as_of: datetime = RECLAIM_AS_OF,
    configuration: RunConfiguration | None = None,
    contract_version: str = CANONICAL_OUTPUT_CONTRACT_VERSION,
    setup_definition_hash: str = "ffaaf7a90ca06aeadef5a5419fd35a0473fd1f38bf5a129aec0123925908ca61",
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
        code_revision_dirty=False,
        dependency_lock_hash=EMPTY_SHA256,
        configuration_hash=run_configuration_hash(configuration),
        numeric_policy_version="decimal-v1",
        time_policy_version="utc-v1",
        calendar_version=None,
        tzdata_version=None,
        canonical_output_contract_version=contract_version,
    )
    return make_run_record(
        manifest=manifest,
        execution=RunExecution(
            calculation_run_id="run-original",
            started_at=datetime(2026, 8, 28, 20, 6, tzinfo=UTC),
            finished_at=None,
        ),
        configuration=configuration,
        dataset_manifest=dataset,
        result_hash=result_hash,
    )


def _run(calculation_run_id: str, created_at: datetime) -> RunIdentity:
    return RunIdentity(
        calculation_run_id=calculation_run_id,
        dataset_manifest_hash=DATASET_HASH,
        created_at=created_at,
    )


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
        run=_run("run-original", datetime(2026, 8, 28, 20, 6, tzinfo=UTC)),
    )


def _replay(
    record: RunRecord, archive: RawArchive, setup: SetupDefinition, **extra: str | None
) -> Any:
    return replay_original_run(
        record,
        read_object=archive.read,
        setup=setup,
        run=_run("run-replay", datetime(2026, 9, 1, 9, 0, tzinfo=UTC)),
        **extra,
    )


# --- the run record -----------------------------------------------------------------------


def test_the_configuration_hash_is_the_sha256_of_the_hand_written_document() -> None:
    configuration = _configuration()
    assert canonical_json_bytes(run_configuration_document(configuration)) == CONFIGURATION_BYTES
    assert len(CONFIGURATION_BYTES) == 381
    assert run_configuration_hash(configuration) == CONFIGURATION_HASH
    assert run_configuration_hash(_configuration(corporate_actions_hash=None)) != CONFIGURATION_HASH


def test_the_run_record_document_round_trips_and_rejects_tampering(
    dataset: DatasetManifest, tmp_path: Path
) -> None:
    record = _record(dataset, result_hash="a" * 64)
    document = run_record_document(record)
    assert document["record_version"] == RUN_RECORD_VERSION == "run-record-v1"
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


# --- original evaluation and replay -----------------------------------------------------


def test_the_original_evaluation_has_the_documented_watchlist_and_event(
    original: EvaluationResult,
) -> None:
    assert [row.instrument_id for row in original.snapshot.watchlist] == ["SYN-A1", "SYN-A2"]
    assert original.snapshot.as_of == DAILY_AS_OF
    assert original.reclaim is not None and original.reclaim.as_of == RECLAIM_AS_OF
    assert [e.idempotency_key for e in original.reclaim.events] == [EVENT_KEY]
    assert len(canonical_result_hash(original)) == 64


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
    assert stored.content_hash == "60b8389e37b65500e3725b14e6d7fd317cec1d49e60bfd40837f0a10595cc37f"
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
    damaged.path_for(SESSION_LIST_HASH).write_bytes(b"session_date,session_kind\n")
    outcome = _replay(_record(dataset), damaged, setup)
    assert outcome.status is ReplayStatus.NON_REPRODUCIBLE and outcome.result is None
    assert any(
        SESSION_LIST_HASH in problem and "session list" in problem for problem in outcome.problems
    )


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


# --- comparison ----------------------------------------------------------------------------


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


@pytest.mark.parametrize(
    "module",
    [
        swing.calculation.sessions,
        swing.calculation.aggregation,
        swing.calculation.reclaim,
        swing.calculation.result,
        swing.replay.record,
        swing.replay.original,
        swing.replay.comparison,
    ],
)
def test_the_stage_6_and_replay_modules_import_no_network_or_process_module(module: Any) -> None:
    assert _imported_modules(Path(module.__file__)).isdisjoint(FORBIDDEN_IMPORTS)


def test_the_fixture_data_only_files_hash_as_the_manifest_records() -> None:
    assert (
        hashlib.sha256((FIXTURE_DIR / "sessions.csv").read_bytes()).hexdigest() == SESSION_LIST_HASH
    )
    assert (
        hashlib.sha256((FIXTURE_DIR / "corporate_actions.csv").read_bytes()).hexdigest()
        == CORPORATE_ACTIONS_HASH
    )
