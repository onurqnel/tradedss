"""The run record: what a recorded run pins so an original replay can resolve it (issue #4).

A record is the #1 `CalculationRunManifest` (its `as_of` is the run's whole information
boundary, so the stage-6 cutoff when stage 6 ran), the execution metadata kept apart (run id,
clock times), the run configuration whose canonical sha256 is the manifest's
`configuration_hash` (the daily cutoff `snapshot_as_of`, the feed, the benchmark, the sector
proxies, the content hashes of the session calendar file and the corporate-action file, the
stage-6 timeframe, price basis and completion wait, and, only when named, the market gate's
index and volatility instruments, #39), the dataset manifest's hashed fields inline, and the
original run's canonical result hash. The manifest names the calendar and tzdata versions the
sessions were derived with (issue #7) and the output contract its result carries, the one the
run's setup produces (#39). `run-record-v3` is the document form #5
writes as `run.json` (#7 replaced the session-list hash with the calendar hash and #13 added the
completion wait, so `run-record-v1` and `run-record-v2` documents are refused by name); every
hash in a loaded document is recomputed and a mismatch is a `RecordError`, never trusted.
"""

import json
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Final, final

from swing.calculation.contracts import (
    CanonicalValue,
    ContractError,
    calculation_run_manifest_document,
    canonical_json_bytes,
    dataset_manifest_document,
    make_calculation_run_manifest,
    make_dataset_manifest,
    make_dataset_manifest_input,
    optional_text,
    require_run_id,
    require_sha256,
    require_text,
    sha256_hex,
)
from swing.calculation.numeric import NUMERIC_POLICY_VERSION, NumericPolicyError
from swing.calculation.reclaim import (
    RECLAIM_COMPLETION_WAIT,
    RECLAIM_PRICE_BASIS,
    RECLAIM_TIMEFRAME,
)
from swing.calculation.timebase import (
    TIME_POLICY_VERSION,
    TimePolicyError,
    canonical_instant_text,
    parse_instant_text,
    to_optional_utc_instant,
    to_utc_instant,
)
from swing.calculation.types import (
    CalculationRunManifest,
    DatasetManifest,
    PriceBasis,
    RunMode,
    Timeframe,
)
from swing.ingestion.market_data import BarFileError, parse_calendar_date

RUN_RECORD_VERSION: Final = "run-record-v3"

_RECORD_KEYS: Final = frozenset(
    {"record_version", "manifest", "execution", "configuration", "dataset_manifest", "result_hash"}
)


class RecordError(ValueError):
    """The record violates its contract or a recorded hash does not match its content."""


@final
@dataclass(frozen=True, slots=True)
class ReclaimConfiguration:
    """How stage 6 ran: the bar timeframe, the price basis of the minute bars and the completion
    wait that fixes each session's completeness instant (issue #13). Each defaults to the one
    value this engine implements, and `make_run_record` refuses any other (issue #31)."""

    timeframe: Timeframe = RECLAIM_TIMEFRAME
    price_basis: PriceBasis = RECLAIM_PRICE_BASIS
    completion_wait: timedelta = RECLAIM_COMPLETION_WAIT


@final
@dataclass(frozen=True, slots=True)
class RunConfiguration:
    """The engine inputs beyond the dataset: hashed as the manifest's `configuration_hash`.

    `snapshot_as_of` is the daily cutoff at which the setups were frozen; it never lies after
    the manifest's `as_of`. `reclaim=None` records a daily-only run. The market gate's index and
    volatility instruments (#39) are recorded as given and enter the document only when set,
    under `market_instruments`, so a configuration naming neither keeps its earlier bytes.
    """

    snapshot_as_of: datetime
    feed: str
    benchmark_instrument_id: str
    sector_proxies: Mapping[str, str]
    calendar_hash: str
    corporate_actions_hash: str | None
    reclaim: ReclaimConfiguration | None
    index_instrument_id: str | None = None
    volatility_instrument_id: str | None = None


@final
@dataclass(frozen=True, slots=True)
class RunExecution:
    """Execution metadata: outside every hash and outside the semantic comparison."""

    calculation_run_id: str
    started_at: datetime
    finished_at: datetime | None


@final
@dataclass(frozen=True, slots=True)
class RunRecord:
    manifest: CalculationRunManifest
    execution: RunExecution
    configuration: RunConfiguration
    dataset_manifest: DatasetManifest
    result_hash: str | None


def run_configuration_document(configuration: RunConfiguration) -> dict[str, CanonicalValue]:
    reclaim: CanonicalValue = (
        None
        if configuration.reclaim is None
        else {
            "timeframe": configuration.reclaim.timeframe.value,
            "price_basis": configuration.reclaim.price_basis.value,
            "completion_wait_seconds": configuration.reclaim.completion_wait
            // timedelta(seconds=1),
        }
    )
    proxies: dict[str, CanonicalValue] = {
        sector: proxy for sector, proxy in sorted(configuration.sector_proxies.items())
    }
    document: dict[str, CanonicalValue] = {
        "snapshot_as_of": canonical_instant_text(configuration.snapshot_as_of),
        "feed": configuration.feed,
        "benchmark_instrument_id": configuration.benchmark_instrument_id,
        "sector_proxies": proxies,
        "calendar_hash": configuration.calendar_hash,
        "corporate_actions_hash": configuration.corporate_actions_hash,
        "reclaim": reclaim,
    }
    market: dict[str, CanonicalValue] = {
        role: instrument_id
        for role, instrument_id in (
            ("index", configuration.index_instrument_id),
            ("volatility", configuration.volatility_instrument_id),
        )
        if instrument_id is not None
    }
    if market:
        document["market_instruments"] = market
    return document


def run_configuration_hash(configuration: RunConfiguration) -> str:
    """The value the manifest carries as `configuration_hash` (ADR, issue #4)."""
    return sha256_hex(canonical_json_bytes(run_configuration_document(configuration)))


def make_run_record(
    *,
    manifest: CalculationRunManifest,
    execution: RunExecution,
    configuration: RunConfiguration,
    dataset_manifest: DatasetManifest,
    result_hash: str | None,
) -> RunRecord:
    """Check the cross-field rules a record must satisfy; every violation is a `RecordError`."""
    try:
        require_text("feed", configuration.feed)
        require_text("benchmark_instrument_id", configuration.benchmark_instrument_id)
        optional_text("index_instrument_id", configuration.index_instrument_id)
        optional_text("volatility_instrument_id", configuration.volatility_instrument_id)
        for sector, proxy in configuration.sector_proxies.items():
            require_text("sector", sector)
            require_text("sector proxy", proxy)
        require_run_id("calculation_run_id", execution.calculation_run_id)
        require_sha256("calendar_hash", configuration.calendar_hash)
        if configuration.corporate_actions_hash is not None:
            require_sha256("corporate_actions_hash", configuration.corporate_actions_hash)
        if result_hash is not None:
            require_sha256("result_hash", result_hash)
        snapshot_as_of = to_utc_instant(configuration.snapshot_as_of)
        started_at = to_utc_instant(execution.started_at)
        finished_at = to_optional_utc_instant(execution.finished_at)
    except (ContractError, TimePolicyError) as error:
        raise RecordError(str(error)) from error
    unnamed = [
        name
        for name, value in (
            ("calendar_version", manifest.calendar_version),
            ("tzdata_version", manifest.tzdata_version),
        )
        if value is None
    ]
    if unnamed:
        raise RecordError(
            f"a record names the {' and '.join(unnamed)} its sessions were derived with"
        )
    reclaim = configuration.reclaim
    if reclaim is None:
        if snapshot_as_of != manifest.as_of:
            raise RecordError(
                f"a daily-only record runs at its snapshot cutoff: snapshot_as_of "
                f"{canonical_instant_text(snapshot_as_of)} is not the run's as_of "
                f"{canonical_instant_text(manifest.as_of)}"
            )
    elif reclaim.timeframe is not RECLAIM_TIMEFRAME:
        raise RecordError(
            f"reclaim.timeframe must be {RECLAIM_TIMEFRAME.value!r} (the only value this "
            f"engine implements), not {reclaim.timeframe.value!r}"
        )
    elif reclaim.price_basis is not RECLAIM_PRICE_BASIS:
        raise RecordError(
            f"reclaim.price_basis must be {RECLAIM_PRICE_BASIS.value!r} (the minute basis "
            f"stage 6 reads), not {reclaim.price_basis.value!r}"
        )
    elif reclaim.completion_wait != RECLAIM_COMPLETION_WAIT:
        raise RecordError(
            f"reclaim.completion_wait must be {RECLAIM_COMPLETION_WAIT} (the contract constant "
            f"of issue #13), not {reclaim.completion_wait}"
        )
    if manifest.dataset_manifest_hash != dataset_manifest.manifest_hash:
        raise RecordError(
            f"the manifest's dataset_manifest_hash {manifest.dataset_manifest_hash} is not the "
            f"dataset manifest's hash {dataset_manifest.manifest_hash}"
        )
    expected = run_configuration_hash(configuration)
    if manifest.configuration_hash != expected:
        raise RecordError(
            f"the manifest's configuration_hash {manifest.configuration_hash} is not the "
            f"configuration's canonical hash {expected}"
        )
    if configuration.feed != dataset_manifest.feed:
        raise RecordError(
            f"the configuration's feed {configuration.feed!r} is not the dataset manifest's "
            f"feed {dataset_manifest.feed!r}; the feed is part of the dataset identity"
        )
    if snapshot_as_of > manifest.as_of:
        raise RecordError(
            f"snapshot_as_of {canonical_instant_text(snapshot_as_of)} lies after the run's as_of "
            f"{canonical_instant_text(manifest.as_of)}"
        )
    if finished_at is not None and finished_at < started_at:
        raise RecordError("finished_at must not precede started_at")
    return RunRecord(
        manifest=manifest,
        execution=execution,
        configuration=configuration,
        dataset_manifest=dataset_manifest,
        result_hash=result_hash,
    )


def start_run_record(
    *,
    configuration: RunConfiguration,
    dataset_manifest: DatasetManifest,
    as_of: datetime,
    setup_id: str,
    setup_version: str,
    setup_definition_hash: str,
    canonical_output_contract_version: str,
    code_revision: str,
    code_revision_dirty: bool,
    dependency_lock_hash: str,
    calendar_version: str,
    tzdata_version: str,
    calculation_run_id: str,
    started_at: datetime,
) -> RunRecord:
    """The draft record of an original run, started from its inputs (issue #31): not finished,
    no result hash, until `swing.replay.original.attach_result` finishes it.

    The configuration hash, the run mode and the numeric and time contract versions are filled
    here, never taken from the caller. The output contract version is the one the run's setup
    produces (`swing.calculation.funnel.output_contract_version`), named by the caller like the
    setup triple, so this module reads no setup definition; `attach_result` refuses a result
    that carries another (#39). No rule is added and no error wrapped: a refusal is the
    configuration hash's (a naive `snapshot_as_of`) or one of the two makers'. `started_at` is
    recorded as given: a naive start is `make_run_record`'s `RecordError`, and a start with
    another offset keeps it on the record object while its document text is UTC.
    """
    manifest = make_calculation_run_manifest(
        run_mode=RunMode.ORIGINAL,
        as_of=as_of,
        dataset_manifest_hash=dataset_manifest.manifest_hash,
        setup_id=setup_id,
        setup_version=setup_version,
        setup_definition_hash=setup_definition_hash,
        code_revision=code_revision,
        code_revision_dirty=code_revision_dirty,
        dependency_lock_hash=dependency_lock_hash,
        configuration_hash=run_configuration_hash(configuration),
        numeric_policy_version=NUMERIC_POLICY_VERSION,
        time_policy_version=TIME_POLICY_VERSION,
        calendar_version=calendar_version,
        tzdata_version=tzdata_version,
        canonical_output_contract_version=canonical_output_contract_version,
    )
    return make_run_record(
        manifest=manifest,
        execution=RunExecution(
            calculation_run_id=calculation_run_id, started_at=started_at, finished_at=None
        ),
        configuration=configuration,
        dataset_manifest=dataset_manifest,
        result_hash=None,
    )


def run_record_document(record: RunRecord) -> dict[str, CanonicalValue]:
    """The `run-record-v3` document; the recorded hashes are included beside their fields."""
    manifest = calculation_run_manifest_document(record.manifest)
    manifest["manifest_hash"] = record.manifest.manifest_hash
    dataset = dataset_manifest_document(record.dataset_manifest)
    dataset["manifest_hash"] = record.dataset_manifest.manifest_hash
    execution: dict[str, CanonicalValue] = {
        "calculation_run_id": record.execution.calculation_run_id,
        "started_at": canonical_instant_text(record.execution.started_at),
        "finished_at": None
        if record.execution.finished_at is None
        else canonical_instant_text(record.execution.finished_at),
    }
    return {
        "record_version": RUN_RECORD_VERSION,
        "manifest": manifest,
        "execution": execution,
        "configuration": run_configuration_document(record.configuration),
        "dataset_manifest": dataset,
        "result_hash": record.result_hash,
    }


def run_record_from_document(document: Mapping[str, object]) -> RunRecord:
    """Rebuild a record from its document, recomputing every hash it records."""
    try:
        return _from_document(document)
    except (
        ContractError,
        TimePolicyError,
        NumericPolicyError,
        BarFileError,
        KeyError,
        TypeError,
        ValueError,
        OverflowError,  # an integer no timedelta holds (issue #13's completion_wait_seconds)
    ) as error:
        if isinstance(error, RecordError):
            raise
        raise RecordError(f"the run record is malformed: {error!r}") from error


def load_run_record(path: Path) -> RunRecord:
    try:
        data = path.read_bytes()
    except OSError as error:
        raise RecordError(f"cannot read the run record {path}: {error}") from error
    return run_record_from_bytes(data, str(path))


def run_record_from_bytes(data: bytes, where: str) -> RunRecord:
    """The record a run.json's bytes hold; `where` names them in every refusal (#59: a set is
    validated from its members' bytes)."""
    try:
        document = json.loads(data.decode("utf-8"))
    except UnicodeDecodeError as error:
        raise RecordError(f"the run record {where} is not UTF-8: {error}") from error
    except ValueError as error:
        raise RecordError(f"the run record {where} is not valid JSON: {error}") from error
    except RecursionError as error:
        raise RecordError(f"the run record {where} is nested too deeply to be a record") from error
    if not isinstance(document, dict):
        raise RecordError(f"the run record {where} must hold a JSON object")
    if not _encodes_as_utf_8(document):
        raise RecordError(
            f"the run record {where} holds a text that is not valid Unicode "
            "(a lone surrogate escape)"
        )
    try:
        return run_record_from_document(document)
    except RecordError as error:
        # name the file: `swing verify` and the preview read several sets
        raise RecordError(f"the run record {where}: {error}") from error


def _encodes_as_utf_8(document: object) -> bool:
    # A lone surrogate escape such as \ud800 decodes as JSON, but a key or string holding one can
    # never be printed or written as UTF-8 later (measured 2026-09-14). The walk keeps its own
    # stack, so no nesting the decoder accepted can overflow it.
    pending: list[object] = [document]
    while pending:
        value = pending.pop()
        if isinstance(value, str):
            try:
                value.encode("utf-8")
            except UnicodeEncodeError:
                return False
        elif isinstance(value, list):
            pending.extend(value)
        elif isinstance(value, dict):
            pending.extend(value)
            pending.extend(value.values())
    return True


def _from_document(document: Mapping[str, object]) -> RunRecord:
    present = frozenset(document)
    if present != _RECORD_KEYS:
        raise RecordError(
            f"the run record has the keys {sorted(present)}, not {sorted(_RECORD_KEYS)}"
        )
    if document["record_version"] != RUN_RECORD_VERSION:
        raise RecordError(
            f"record_version {document['record_version']!r} is not {RUN_RECORD_VERSION!r}, the "
            "only form this checkout reads"
        )
    manifest_block = _mapping(document["manifest"], "manifest")
    manifest = make_calculation_run_manifest(
        run_mode=RunMode(_int(manifest_block["run_mode"], "run_mode")),
        as_of=_instant(manifest_block["as_of"], "as_of"),
        dataset_manifest_hash=_text(
            manifest_block["dataset_manifest_hash"], "dataset_manifest_hash"
        ),
        setup_id=_text(manifest_block["setup_id"], "setup_id"),
        setup_version=_text(manifest_block["setup_version"], "setup_version"),
        setup_definition_hash=_text(
            manifest_block["setup_definition_hash"], "setup_definition_hash"
        ),
        code_revision=_text(manifest_block["code_revision"], "code_revision"),
        code_revision_dirty=_bool(manifest_block["code_revision_dirty"], "code_revision_dirty"),
        dependency_lock_hash=_text(manifest_block["dependency_lock_hash"], "dependency_lock_hash"),
        configuration_hash=_text(manifest_block["configuration_hash"], "configuration_hash"),
        numeric_policy_version=_text(
            manifest_block["numeric_policy_version"], "numeric_policy_version"
        ),
        time_policy_version=_text(manifest_block["time_policy_version"], "time_policy_version"),
        calendar_version=_optional_text(manifest_block["calendar_version"], "calendar_version"),
        tzdata_version=_optional_text(manifest_block["tzdata_version"], "tzdata_version"),
        canonical_output_contract_version=_text(
            manifest_block["canonical_output_contract_version"],
            "canonical_output_contract_version",
        ),
    )
    recorded_manifest_hash = _text(manifest_block["manifest_hash"], "manifest_hash")
    if recorded_manifest_hash != manifest.manifest_hash:
        raise RecordError(
            f"the recorded manifest_hash {recorded_manifest_hash} is not the manifest's canonical "
            f"hash {manifest.manifest_hash}"
        )
    execution_block = _mapping(document["execution"], "execution")
    execution = RunExecution(
        calculation_run_id=_text(execution_block["calculation_run_id"], "calculation_run_id"),
        started_at=_instant(execution_block["started_at"], "started_at"),
        finished_at=_optional_instant(execution_block["finished_at"], "finished_at"),
    )
    configuration_block = _mapping(document["configuration"], "configuration")
    reclaim_value = configuration_block["reclaim"]
    reclaim = None
    if reclaim_value is not None:
        reclaim_block = _mapping(reclaim_value, "reclaim")
        reclaim = ReclaimConfiguration(
            timeframe=Timeframe(_text(reclaim_block["timeframe"], "reclaim.timeframe")),
            price_basis=PriceBasis(_text(reclaim_block["price_basis"], "reclaim.price_basis")),
            completion_wait=timedelta(
                seconds=_int(
                    reclaim_block["completion_wait_seconds"], "reclaim.completion_wait_seconds"
                )
            ),
        )
    proxies_block = _mapping(configuration_block["sector_proxies"], "sector_proxies")
    # present only when the run named a market instrument; absent, both roles read back as None
    market_value = configuration_block.get("market_instruments")
    market_block: Mapping[str, object] = (
        {} if market_value is None else _mapping(market_value, "market_instruments")
    )
    configuration = RunConfiguration(
        snapshot_as_of=_instant(configuration_block["snapshot_as_of"], "snapshot_as_of"),
        feed=_text(configuration_block["feed"], "feed"),
        benchmark_instrument_id=_text(
            configuration_block["benchmark_instrument_id"], "benchmark_instrument_id"
        ),
        sector_proxies={
            _text(sector, "sector"): _text(proxy, "sector proxy")
            for sector, proxy in proxies_block.items()
        },
        calendar_hash=_text(configuration_block["calendar_hash"], "calendar_hash"),
        corporate_actions_hash=_optional_text(
            configuration_block["corporate_actions_hash"], "corporate_actions_hash"
        ),
        reclaim=reclaim,
        index_instrument_id=_optional_text(market_block.get("index"), "market_instruments.index"),
        volatility_instrument_id=_optional_text(
            market_block.get("volatility"), "market_instruments.volatility"
        ),
    )
    dataset_block = _mapping(document["dataset_manifest"], "dataset_manifest")
    inputs_value = dataset_block["inputs"]
    if not isinstance(inputs_value, list):
        raise RecordError("dataset_manifest.inputs must be a list")
    ids_value = dataset_block["instrument_ids"]
    if not isinstance(ids_value, list):
        raise RecordError("dataset_manifest.instrument_ids must be a list")
    dataset = make_dataset_manifest(
        dataset_id=_text(dataset_block["dataset_id"], "dataset_id"),
        dataset_version=_text(dataset_block["dataset_version"], "dataset_version"),
        coverage_start=parse_calendar_date(
            _text(dataset_block["coverage_start"], "coverage_start"), "coverage_start"
        ),
        coverage_end=parse_calendar_date(
            _text(dataset_block["coverage_end"], "coverage_end"), "coverage_end"
        ),
        feed=_text(dataset_block["feed"], "feed"),
        instrument_ids=[_text(item, "instrument_id") for item in ids_value],
        inputs=[
            make_dataset_manifest_input(
                input_kind=_text(_mapping(item, "input")["input_kind"], "input_kind"),
                input_ref=_text(_mapping(item, "input")["input_ref"], "input_ref"),
                content_hash=_text(_mapping(item, "input")["content_hash"], "content_hash"),
            )
            for item in inputs_value
        ],
        numeric_policy_version=_text(
            dataset_block["numeric_policy_version"], "numeric_policy_version"
        ),
        time_policy_version=_text(dataset_block["time_policy_version"], "time_policy_version"),
    )
    recorded_dataset_hash = _text(dataset_block["manifest_hash"], "dataset manifest_hash")
    if recorded_dataset_hash != dataset.manifest_hash:
        raise RecordError(
            f"the recorded dataset manifest_hash {recorded_dataset_hash} is not the dataset "
            f"manifest's canonical hash {dataset.manifest_hash}"
        )
    return make_run_record(
        manifest=manifest,
        execution=execution,
        configuration=configuration,
        dataset_manifest=dataset,
        result_hash=_optional_text(document["result_hash"], "result_hash"),
    )


def _mapping(value: object, name: str) -> Mapping[str, object]:
    if not isinstance(value, Mapping):
        raise RecordError(f"{name} must be an object")
    return value


def _text(value: object, name: str) -> str:
    if not isinstance(value, str) or value == "":
        raise RecordError(f"{name} must be a non-empty string")
    return value


def _optional_text(value: object, name: str) -> str | None:
    return None if value is None else _text(value, name)


def _bool(value: object, name: str) -> bool:
    if not isinstance(value, bool):
        raise RecordError(f"{name} must be a boolean")
    return value


def _int(value: object, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise RecordError(f"{name} must be an integer")
    return value


def _instant(value: object, name: str) -> datetime:
    return parse_instant_text(_text(value, name))


def _optional_instant(value: object, name: str) -> datetime | None:
    return None if value is None else _instant(value, name)
