"""Manifest-driven, file-only ingestion into the raw archive and PostgreSQL.

Every input's bytes are compared with the manifest's hash before anything is written; each
input's rows load in one transaction with their `ingestion_attempt`, and the dataset manifest is
registered last. Identical bytes on a second run create no new object, row or revision; a file
at fault keeps its raw object and a `rejected` attempt and writes no row; a fault of the
manifest, the configuration or the infrastructure is an `IngestionError` with no attempt row. No
provider, model, network or subprocess is involved: the inputs are local files and the manifest
is data. When the caller already holds a transaction, the per-input transactions become
savepoints and the caller commits.
"""

import json
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any, Final, assert_never, final

import psycopg
from jsonschema import Draft202012Validator
from psycopg import Connection

from swing.calculation.contracts import (
    ContractError,
    canonical_json_bytes,
    make_content_revision,
    make_dataset_manifest,
    make_dataset_manifest_input,
    make_extraction_run,
    make_ingestion_attempt,
    make_raw_object_ref,
    make_source_record,
    sha256_hex,
)
from swing.calculation.numeric import NumericPolicyError
from swing.calculation.timebase import TimePolicyError, parse_instant_text
from swing.calculation.types import (
    BarRevision,
    ContentRevision,
    DatasetManifest,
    ExtractionRun,
    InputKind,
    LLMExtractedRawData,
    SourceRecord,
)
from swing.infrastructure.archive import RawArchive, RawArchiveError
from swing.infrastructure.database import (
    StoredRecordConflict,
    ensure_content_revision,
    ensure_extraction_run,
    ensure_instrument,
    ensure_source,
    insert_bar_revisions,
    insert_claim,
    insert_dataset_manifest,
    insert_identifier_history,
    insert_index_membership,
    insert_ingestion_attempt,
    insert_raw_object,
    insert_sector_membership,
    registered_manifest_hash,
)
from swing.infrastructure.schemas import SchemaFileError, load_schema_validator
from swing.ingestion.market_data import (
    BAR_FILE_GRAMMAR_VERSION,
    BarFileError,
    parse_bar_file,
    parse_calendar_date,
    parse_identifier_history_file,
    parse_index_membership_file,
    parse_instrument_file,
    parse_sector_membership_file,
)
from swing.ingestion.text import (
    CLAIM_SCHEMA_FILE_NAME,
    ClaimValidationError,
    validate_claim_payload,
)

MANIFEST_SCHEMA_FILE_NAME: Final = "dataset-manifest.schema.json"
NOTE_GRAMMAR_VERSION: Final = "markdown-note-v1"


@final
@dataclass(frozen=True, slots=True)
class InputKindSpec:
    """The media type stored for a kind and its grammar version (None: the claim schema's id)."""

    media_type: str
    grammar_version: str | None


# One descriptor per input kind, in load order: rows reference earlier rows (bars need
# instruments, a claim needs its note). Reports go back in manifest order.
INPUT_KINDS: Final[Mapping[InputKind, InputKindSpec]] = {
    InputKind.INSTRUMENT_FILE: InputKindSpec("text/csv", BAR_FILE_GRAMMAR_VERSION),
    InputKind.IDENTIFIER_HISTORY_FILE: InputKindSpec("text/csv", BAR_FILE_GRAMMAR_VERSION),
    InputKind.SECTOR_MEMBERSHIP_FILE: InputKindSpec("text/csv", BAR_FILE_GRAMMAR_VERSION),
    InputKind.INDEX_MEMBERSHIP_FILE: InputKindSpec("text/csv", BAR_FILE_GRAMMAR_VERSION),
    InputKind.BAR_FILE: InputKindSpec("text/csv", BAR_FILE_GRAMMAR_VERSION),
    InputKind.NOTE: InputKindSpec("text/markdown", NOTE_GRAMMAR_VERSION),
    InputKind.CLAIM: InputKindSpec("application/json", None),
}
MEDIA_TYPES: Final[Mapping[InputKind, str]] = {
    kind: spec.media_type for kind, spec in INPUT_KINDS.items()
}
_ERROR_TEXT_LIMIT: Final = 2000
# The file's fault: recorded as its `rejected` attempt, then the run stops. Anything else
# (infrastructure errors, the runner's own bugs, a manifest fault) is an `IngestionError`
# with no attempt row.
_REJECTED_ERRORS: Final = (
    BarFileError,
    ClaimValidationError,
    ContractError,
    NumericPolicyError,
    TimePolicyError,
    StoredRecordConflict,
    UnicodeDecodeError,
    psycopg.IntegrityError,
    psycopg.DataError,
    psycopg.errors.ProgramLimitExceeded,  # class 54: a row the server cannot index or store
)


class IngestionError(Exception):
    """The manifest, a file or a row cannot be loaded; the message names the input."""


@final
@dataclass(frozen=True, slots=True)
class InputReport:
    input_kind: InputKind
    input_ref: str
    content_hash: str
    rows_read: int
    inserted: int
    existing: int
    raw_created: bool


@final
@dataclass(frozen=True, slots=True)
class IngestionReport:
    dataset_id: str
    dataset_version: str
    manifest_hash: str
    inputs: tuple[InputReport, ...]
    dataset_registered: bool


@final
@dataclass(frozen=True, slots=True)
class InputReceipt:
    """The unhashed receipt metadata of one input, validated when the manifest is loaded."""

    received_at: datetime
    ready_at: datetime


@final
@dataclass(frozen=True, slots=True)
class TextMetadata:
    """The text slice of the fixture block with every instant parsed and the rights gated."""

    source: SourceRecord
    content_revision_id: str
    platform_content_id: str
    language: str
    published_at: datetime | None
    edited_at: datetime | None
    received_at: datetime
    ready_at: datetime
    retention_until: datetime | None
    note_ref: str
    extraction_run_id: str
    extractor_type: str
    model_identity: str | None
    prompt_version: str | None
    schema_version: str
    started_at: datetime
    finished_at: datetime
    claim_ref: str


@final
@dataclass(frozen=True, slots=True)
class DataOnlyFile:
    """A file the fixture ships beside its inputs (the corporate actions): loaded into no table,
    pinned by content hash in the run configuration. The fixture's session list is one too, but
    no run reads it: a run's sessions come from the versioned calendar."""

    input_ref: str
    content_hash: str


@final
@dataclass(frozen=True, slots=True)
class FixtureRunDefaults:
    """The run parameters of the fixture block `swing demo` uses: the benchmark, the sector
    proxies, the daily and stage-6 cutoffs, the corporate-action file and the market instruments
    of the optional `market_instruments` block, None when not named. Outside the hash like the
    rest of the block, and validated when the manifest is loaded; no id is checked against
    `instrument_ids`."""

    benchmark_instrument_id: str
    sector_proxies: Mapping[str, str]
    snapshot_as_of: datetime
    reclaim_as_of: datetime
    corporate_actions: DataOnlyFile
    index_instrument_id: str | None = None
    volatility_instrument_id: str | None = None


@final
@dataclass(frozen=True, slots=True)
class LoadedManifest:
    """A validated manifest; `cutoff_session` is the fixture block's `cutoff.session_date`, the
    last session the dataset holds final bars for."""

    path: Path
    root: Path
    manifest: DatasetManifest
    receipts: Mapping[str, InputReceipt]
    text: TextMetadata
    run_defaults: FixtureRunDefaults
    cutoff_session: date


type Counts = tuple[int, int, int]
"""(rows read, rows inserted, rows already present)."""

type Loader = Callable[[Connection[tuple[Any, ...]], bytes, str], Counts]
"""Load one input's rows from its bytes and content hash inside the caller's transaction."""

type Parse = Callable[[bytes, str], object]
"""Read one input's bytes, given their content hash, as its loader reads them; no database."""


@final
@dataclass(frozen=True, slots=True)
class _InputStep:
    """One input's parse step, which `check_dataset` runs alone, and its loader, which runs the
    same parse step and then stores what it returned."""

    parse: Parse
    load: Loader


def load_manifest(path: Path, *, schema_dir: Path) -> LoadedManifest:
    """Read and validate a manifest file: schema, the dataset contract and its hash, the rights,
    then the receipt metadata and text references the hash does not cover; no input is read."""
    try:
        document = json.loads(path.read_bytes().decode("utf-8"))
    except OSError as error:
        raise IngestionError(f"cannot read manifest {path}: {error}") from error
    except UnicodeDecodeError as error:
        raise IngestionError(f"manifest {path} is not UTF-8: {error}") from error
    except ValueError as error:
        raise IngestionError(f"manifest {path} is not valid JSON: {error}") from error
    except RecursionError as error:
        raise IngestionError(f"manifest {path} is nested too deeply to be a manifest") from error
    validator = _load_validator(schema_dir / MANIFEST_SCHEMA_FILE_NAME)
    errors = sorted(validator.iter_errors(document), key=lambda e: e.json_path)
    if errors:
        raise IngestionError(
            f"manifest {path} is outside its schema: "
            + "; ".join(f"{error.json_path}: {error.message}" for error in errors)
        )
    if not isinstance(document, dict):
        raise IngestionError(f"manifest {path} must be a JSON object")
    try:
        manifest = make_dataset_manifest(
            dataset_id=document["dataset_id"],
            dataset_version=document["dataset_version"],
            coverage_start=_date(document["coverage_start"]),
            coverage_end=_date(document["coverage_end"]),
            feed=document["feed"],
            instrument_ids=document["instrument_ids"],
            inputs=[make_dataset_manifest_input(**item) for item in document["inputs"]],
            numeric_policy_version=document["numeric_policy_version"],
            time_policy_version=document["time_policy_version"],
        )
    except (ContractError, ValueError, TypeError) as error:
        raise IngestionError(f"manifest {path} violates the dataset contract: {error}") from error
    if manifest.manifest_hash != document["manifest_hash"]:
        raise IngestionError(
            f"manifest {path} declares manifest_hash {document['manifest_hash']} but its hashed "
            f"fields give {manifest.manifest_hash}"
        )
    fixture: Mapping[str, Any] = document["fixture"]
    text = _text_metadata(fixture["text"], path)
    refs = {item.input_ref: item.input_kind for item in manifest.inputs}
    receipts: dict[str, InputReceipt] = {}
    for item in manifest.inputs:
        meta = fixture["inputs"].get(item.input_ref)
        if meta is None:
            raise IngestionError(
                f"manifest {path} lacks fixture.inputs metadata for {item.input_ref}"
            )
        expected_media_type = INPUT_KINDS[item.input_kind].media_type
        if meta["media_type"] != expected_media_type:
            raise IngestionError(
                f"{item.input_ref}: media_type {meta['media_type']!r} is not the {item.input_kind} "
                f"media type {expected_media_type!r}"
            )
        received_at = _instant(meta["received_at"], item.input_ref)
        ready_at = _instant(meta["ready_at"], item.input_ref)
        if ready_at < received_at:
            raise IngestionError(
                f"{item.input_ref}: ready_at precedes received_at in the manifest metadata"
            )
        receipts[item.input_ref] = InputReceipt(received_at, ready_at)
    for name, kind in ((text.note_ref, InputKind.NOTE), (text.claim_ref, InputKind.CLAIM)):
        if refs.get(name) != kind:
            raise IngestionError(
                f"manifest {path} names {name} in fixture.text but not as a {kind} input"
            )
        others = sorted(ref for ref, ref_kind in refs.items() if ref_kind == kind and ref != name)
        if others:
            raise IngestionError(
                f"manifest {path} lists more than one {kind} input ({', '.join(others)}); "
                f"fixture.text binds exactly one to {name}"
            )
    note = receipts[text.note_ref]
    if text.received_at > note.received_at or text.ready_at > note.ready_at:
        raise IngestionError(
            f"{text.note_ref}: the content revision is received or ready after the raw object "
            "that carries it"
        )
    return LoadedManifest(
        path=path,
        root=path.parent,
        manifest=manifest,
        receipts=receipts,
        text=text,
        run_defaults=_run_defaults(fixture, path),
        cutoff_session=_date(fixture["cutoff"]["session_date"]),
    )


def _run_defaults(fixture: Mapping[str, Any], path: Path) -> FixtureRunDefaults:
    """The fixture block's run parameters; the corporate-action file is declared with a hash."""
    cutoff = fixture["cutoff"]
    snapshot_as_of = _instant(cutoff["suggested_as_of"], "fixture.cutoff.suggested_as_of")
    reclaim_as_of = _instant(
        cutoff["suggested_reclaim_as_of"], "fixture.cutoff.suggested_reclaim_as_of"
    )
    if reclaim_as_of < snapshot_as_of:
        raise IngestionError(
            f"manifest {path}: fixture.cutoff.suggested_reclaim_as_of precedes suggested_as_of; "
            "the stage-6 cutoff is never before the daily cutoff"
        )
    declared = {item["input_ref"]: item["content_hash"] for item in fixture["data_only_files"]}

    def data_only(field: str) -> DataOnlyFile:
        ref = fixture[field]
        if ref not in declared:
            raise IngestionError(
                f"manifest {path}: fixture.{field} names {ref}, which fixture.data_only_files "
                "does not declare with a content hash"
            )
        return DataOnlyFile(input_ref=ref, content_hash=declared[ref])

    proxies = {sector: spec["proxy"] for sector, spec in sorted(fixture["sectors"].items())}
    market = fixture.get("market_instruments", {})
    return FixtureRunDefaults(
        benchmark_instrument_id=fixture["benchmark"],
        sector_proxies=proxies,
        snapshot_as_of=snapshot_as_of,
        reclaim_as_of=reclaim_as_of,
        corporate_actions=data_only("corporate_actions_file"),
        index_instrument_id=market.get("index"),
        volatility_instrument_id=market.get("volatility"),
    )


def _text_metadata(text: Mapping[str, Any], path: Path) -> TextMetadata:
    source = text["source"]
    rights = source["rights"]
    revision = text["content_revision"]
    run = text["extraction_run"]
    note_ref = str(revision["input_ref"])
    claim_ref = str(run["claim_ref"])
    # Rights gate: collection and storage must be permitted before a byte is archived; display
    # gates the reports; model transmission is a recorded decision while no model is called.
    refused = [name for name in ("collection", "storage") if rights[name] is not True]
    if refused:
        raise IngestionError(
            f"manifest {path}: source {source['source_id']} refuses {' and '.join(refused)}; "
            "ingestion needs both rights and nothing was written"
        )
    try:
        record = make_source_record(
            source_id=source["source_id"],
            platform=source["platform"],
            platform_user_id=source["platform_user_id"],
            display_name=source["display_name"],
            rights_collection=rights["collection"],
            rights_model_transmission=rights["model_transmission"],
            rights_storage=rights["storage"],
            rights_display=rights["display"],
            rights_note=rights["note"],
            rights_decided_at=_instant(rights["decided_at"], note_ref),
        )
    except (ContractError, TimePolicyError) as error:
        raise IngestionError(f"manifest {path}: fixture.text.source: {error}") from error
    return TextMetadata(
        source=record,
        content_revision_id=revision["content_revision_id"],
        platform_content_id=revision["platform_content_id"],
        language=revision["language"],
        published_at=_optional_instant(revision["published_at"], note_ref),
        edited_at=_optional_instant(revision["edited_at"], note_ref),
        received_at=_instant(revision["received_at"], note_ref),
        ready_at=_instant(revision["ready_at"], note_ref),
        retention_until=_optional_instant(revision["retention_until"], note_ref),
        note_ref=note_ref,
        extraction_run_id=run["extraction_run_id"],
        extractor_type=run["extractor_type"],
        model_identity=run["model_identity"],
        prompt_version=run["prompt_version"],
        schema_version=run["schema_version"],
        started_at=_instant(run["started_at"], claim_ref),
        finished_at=_instant(run["finished_at"], claim_ref),
        claim_ref=claim_ref,
    )


def ingest_dataset(
    connection: Connection[tuple[Any, ...]],
    archive: RawArchive,
    loaded: LoadedManifest,
    *,
    schema_dir: Path,
) -> IngestionReport:
    """Ingest a manifest `load_manifest` returned; `schema_dir` locates the claim schema."""
    manifest = loaded.manifest
    _require_schema(connection)
    _require_free_or_same_identity(connection, manifest)
    validator = _load_validator(schema_dir / CLAIM_SCHEMA_FILE_NAME)
    payloads = _read_and_check_inputs(loaded)
    grammar = {
        kind: spec.grammar_version or _schema_id(validator) for kind, spec in INPUT_KINDS.items()
    }
    reports: dict[str, InputReport] = {}
    for kind in INPUT_KINDS:
        for item in _in_receipt_order(loaded, kind):
            receipt = loaded.receipts[item.input_ref]
            reports[item.input_ref] = _ingest_input(
                connection,
                archive,
                payloads[item.input_ref],
                input_kind=kind,
                input_ref=item.input_ref,
                uri=_uri(manifest, item.input_ref),
                provider=manifest.feed,
                feed=manifest.feed if kind is InputKind.BAR_FILE else None,
                grammar_version=grammar[kind],
                received_at=receipt.received_at,
                ready_at=receipt.ready_at,
                loader=_input_step(
                    kind,
                    loaded=loaded,
                    validator=validator,
                    payloads=payloads,
                    receipt=receipt,
                ).load,
            )
    with connection.transaction():
        registered = insert_dataset_manifest(connection, manifest)
    return IngestionReport(
        dataset_id=manifest.dataset_id,
        dataset_version=manifest.dataset_version,
        manifest_hash=manifest.manifest_hash,
        inputs=tuple(reports[item.input_ref] for item in manifest.inputs),
        dataset_registered=registered,
    )


def ingest_bar_file(
    connection: Connection[tuple[Any, ...]],
    archive: RawArchive,
    data: bytes,
    *,
    uri: str,
    feed: str,
    received_at: datetime,
    ready_at: datetime,
    input_ref: str | None = None,
) -> InputReport:
    """Load one bar file outside a manifest, for example a later correction revision."""
    _require_schema(connection)
    return _ingest_input(
        connection,
        archive,
        data,
        input_kind=InputKind.BAR_FILE,
        input_ref=uri if input_ref is None else input_ref,
        uri=uri,
        provider=feed,
        feed=feed,
        grammar_version=BAR_FILE_GRAMMAR_VERSION,
        received_at=received_at,
        ready_at=ready_at,
        loader=_bar_step(feed, received_at=received_at, ready_at=ready_at).load,
    )


def check_dataset(loaded: LoadedManifest, *, schema_dir: Path) -> None:
    """Every file check `ingest_dataset` makes, short of the database: each input's bytes against
    the manifest's hash, then each input through its loader's own parse step, which builds every
    record the loader stores, in the order ingestion loads them. A fault is an `IngestionError`
    naming the input; nothing is written."""
    validator = _load_validator(schema_dir / CLAIM_SCHEMA_FILE_NAME)
    payloads = _read_and_check_inputs(loaded)
    for kind in INPUT_KINDS:
        for item in _in_receipt_order(loaded, kind):
            step = _input_step(
                kind,
                loaded=loaded,
                validator=validator,
                payloads=payloads,
                receipt=loaded.receipts[item.input_ref],
            )
            try:
                step.parse(payloads[item.input_ref], item.content_hash)
            except _REJECTED_ERRORS as error:
                raise IngestionError(f"{item.input_ref}: {_error_text(error)}") from error


def _ingest_input(
    connection: Connection[tuple[Any, ...]],
    archive: RawArchive,
    data: bytes,
    *,
    input_kind: InputKind,
    input_ref: str,
    uri: str,
    provider: str,
    feed: str | None,
    grammar_version: str,
    received_at: datetime,
    ready_at: datetime,
    loader: Loader,
) -> InputReport:
    started_at = _now()
    try:
        stored = archive.store(data)
    except (RawArchiveError, OSError) as error:
        raise IngestionError(f"{input_ref}: cannot archive the raw bytes: {error}") from error
    content_hash = stored.content_hash
    try:
        ref = make_raw_object_ref(
            content_hash=content_hash,
            uri=uri,
            provider=provider,
            media_type=INPUT_KINDS[input_kind].media_type,
            byte_length=len(data),
            received_at=received_at,
            ready_at=ready_at,
        )
        with connection.transaction():
            raw_created = insert_raw_object(connection, ref)
    except (ContractError, TimePolicyError, StoredRecordConflict) as error:
        raise IngestionError(f"{input_ref}: the raw object cannot be recorded: {error}") from error

    def record(status: str, counts: Counts, error: str | None) -> None:
        started, finished = _run_window(started_at, input_ref)
        insert_ingestion_attempt(
            connection,
            make_ingestion_attempt(
                raw_object_hash=content_hash,
                input_kind=input_kind,
                feed=feed,
                grammar_version=grammar_version,
                started_at=started,
                finished_at=finished,
                status=status,
                rows_read=counts[0],
                revisions_inserted=counts[1],
                revisions_existing=counts[2],
                error=error,
            ),
        )

    try:
        with connection.transaction():
            counts = loader(connection, data, content_hash)
            record("succeeded", counts, None)
    except _REJECTED_ERRORS as error:
        message = _error_text(error)
        with connection.transaction():
            record("rejected", (0, 0, 0), message)
        raise IngestionError(f"{input_ref}: {message}") from error
    return InputReport(
        input_kind=input_kind,
        input_ref=input_ref,
        content_hash=content_hash,
        rows_read=counts[0],
        inserted=counts[1],
        existing=counts[2],
        raw_created=raw_created,
    )


def _now() -> datetime:
    return datetime.now(UTC)


def _run_window(started_at: datetime, input_ref: str) -> tuple[datetime, datetime]:
    """Both clock reads of an attempt; a backwards step is an error, never a rejected file."""
    finished_at = _now()
    if finished_at < started_at:
        raise IngestionError(
            f"{input_ref}: the clock stepped backwards during ingestion "
            f"({started_at.isoformat()} -> {finished_at.isoformat()}); no attempt was recorded"
        )
    return started_at, finished_at


def _error_text(error: BaseException) -> str:
    """The stored error text: the NUL byte is escaped so the record itself is storable."""
    return f"{type(error).__name__}: {error}".replace("\x00", "\\x00")[:_ERROR_TEXT_LIMIT]


def _input_step(
    kind: InputKind,
    *,
    loaded: LoadedManifest,
    validator: Draft202012Validator,
    payloads: Mapping[str, bytes],
    receipt: InputReceipt,
) -> _InputStep:
    match kind:
        case InputKind.INSTRUMENT_FILE:
            return _step(
                lambda data, _hash: parse_instrument_file(data),
                lambda connection, rows: _counts(
                    [ensure_instrument(connection, row) for row in rows]
                ),
            )
        case InputKind.IDENTIFIER_HISTORY_FILE:
            return _step(
                lambda data, _hash: parse_identifier_history_file(data),
                lambda connection, rows: _counts(
                    [insert_identifier_history(connection, row) for row in rows]
                ),
            )
        case InputKind.SECTOR_MEMBERSHIP_FILE:
            return _step(
                lambda data, _hash: parse_sector_membership_file(data),
                lambda connection, rows: _counts(
                    [insert_sector_membership(connection, row) for row in rows]
                ),
            )
        case InputKind.INDEX_MEMBERSHIP_FILE:
            return _step(
                lambda data, _hash: parse_index_membership_file(data),
                lambda connection, rows: _counts(
                    [insert_index_membership(connection, row) for row in rows]
                ),
            )
        case InputKind.BAR_FILE:
            return _bar_step(
                loaded.manifest.feed, received_at=receipt.received_at, ready_at=receipt.ready_at
            )
        case InputKind.NOTE:
            return _note_step(loaded.text)
        case InputKind.CLAIM:
            return _claim_step(loaded.text, validator, payloads[loaded.text.note_ref])
        case _:
            assert_never(kind)


def _step[T](
    parse: Callable[[bytes, str], T], store: Callable[[Connection[tuple[Any, ...]], T], Counts]
) -> _InputStep:
    def load(connection: Connection[tuple[Any, ...]], data: bytes, content_hash: str) -> Counts:
        return store(connection, parse(data, content_hash))

    return _InputStep(parse=parse, load=load)


def _bar_step(feed: str, *, received_at: datetime, ready_at: datetime) -> _InputStep:
    def parse(data: bytes, content_hash: str) -> tuple[BarRevision, ...]:
        return parse_bar_file(
            data,
            feed=feed,
            raw_object_hash=content_hash,
            received_at=received_at,
            ready_at=ready_at,
        )

    def store(
        connection: Connection[tuple[Any, ...]], revisions: tuple[BarRevision, ...]
    ) -> Counts:
        inserted, existing = insert_bar_revisions(connection, revisions)
        return (len(revisions), inserted, existing)

    return _step(parse, store)


def _note_step(text: TextMetadata) -> _InputStep:
    def parse(data: bytes, content_hash: str) -> ContentRevision:
        data.decode("utf-8")  # a note is UTF-8 text; nothing in it is interpreted
        return make_content_revision(
            content_revision_id=text.content_revision_id,
            source_id=text.source.source_id,
            platform_content_id=text.platform_content_id,
            language=text.language,
            published_at=text.published_at,
            edited_at=text.edited_at,
            received_at=text.received_at,
            ready_at=text.ready_at,
            raw_object_hash=content_hash,
            content_hash=content_hash,
            retention_until=text.retention_until,
        )

    def store(connection: Connection[tuple[Any, ...]], revision: ContentRevision) -> Counts:
        ensure_source(connection, text.source)
        created = ensure_content_revision(connection, revision)
        return (1, int(created), int(not created))

    return _step(parse, store)


def _claim_step(text: TextMetadata, validator: Draft202012Validator, note: bytes) -> _InputStep:
    def parse(data: bytes, content_hash: str) -> tuple[LLMExtractedRawData, str, ExtractionRun]:
        """The claim checked against its schema, its note and the fixture run, the hash of its
        payload and the run's record."""
        note_text = note.decode("utf-8")  # the note is parsed before the claim, so it decodes
        try:
            payload = json.loads(data.decode("utf-8"))
        except ValueError as error:
            raise ClaimValidationError(f"the claim file is not valid JSON: {error}") from error
        validated = validate_claim_payload(payload, validator=validator, source_text=note_text)
        if validated.source_revision_id != text.content_revision_id:
            raise ClaimValidationError(
                f"source_revision_id {validated.source_revision_id!r} is not the note's "
                f"revision {text.content_revision_id!r}"
            )
        if validated.extraction_run_id != text.extraction_run_id:
            raise ClaimValidationError(
                f"extraction_run_id {validated.extraction_run_id!r} is not the fixture run "
                f"{text.extraction_run_id!r}"
            )
        run = make_extraction_run(
            extraction_run_id=text.extraction_run_id,
            extractor_type=text.extractor_type,
            model_identity=text.model_identity,
            prompt_version=text.prompt_version,
            schema_version=text.schema_version,
            input_hash=sha256_hex(note),
            output_hash=content_hash,
            started_at=text.started_at,
            finished_at=text.finished_at,
        )
        return validated, sha256_hex(canonical_json_bytes(payload)), run

    def store(
        connection: Connection[tuple[Any, ...]],
        claim: tuple[LLMExtractedRawData, str, ExtractionRun],
    ) -> Counts:
        validated, payload_hash, run = claim
        ensure_extraction_run(connection, run)
        created = insert_claim(connection, validated, payload_hash=payload_hash)
        return (1, int(created), int(not created))

    return _step(parse, store)


def read_bars(loaded: LoadedManifest) -> tuple[BarRevision, ...]:
    """Every bar revision of the dataset's bar files, each file checked against the manifest's
    hash and its receipt first, as ingestion reads them; no database, nothing written."""
    revisions: list[BarRevision] = []
    for item in _in_receipt_order(loaded, InputKind.BAR_FILE):
        receipt = loaded.receipts[item.input_ref]
        try:
            revisions.extend(
                parse_bar_file(
                    _checked_input(loaded, item.input_ref, item.content_hash),
                    feed=loaded.manifest.feed,
                    raw_object_hash=item.content_hash,
                    received_at=receipt.received_at,
                    ready_at=receipt.ready_at,
                )
            )
        except _REJECTED_ERRORS as error:
            raise IngestionError(f"{item.input_ref}: {_error_text(error)}") from error
    return tuple(revisions)


def _read_and_check_inputs(loaded: LoadedManifest) -> dict[str, bytes]:
    """Read every input and compare its sha256 with the manifest before any write."""
    return {
        item.input_ref: _checked_input(loaded, item.input_ref, item.content_hash)
        for item in loaded.manifest.inputs
    }


def _checked_input(loaded: LoadedManifest, input_ref: str, content_hash: str) -> bytes:
    path = loaded.root / input_ref
    try:
        data = path.read_bytes()
    except OSError as error:
        raise IngestionError(f"{input_ref}: cannot read {path}: {error}") from error
    actual = sha256_hex(data)
    if actual != content_hash:
        raise IngestionError(
            f"{input_ref}: the file hashes to {actual}, the manifest records "
            f"{content_hash}; nothing was written"
        )
    return data


def _in_receipt_order(loaded: LoadedManifest, kind: InputKind) -> list[Any]:
    """The inputs of one kind ordered as they were received, then ready, then by manifest."""
    position = {item.input_ref: index for index, item in enumerate(loaded.manifest.inputs)}
    return sorted(
        (item for item in loaded.manifest.inputs if item.input_kind == kind),
        key=lambda item: (
            loaded.receipts[item.input_ref].received_at,
            loaded.receipts[item.input_ref].ready_at,
            position[item.input_ref],
        ),
    )


def _require_schema(connection: Connection[tuple[Any, ...]]) -> None:
    """Probe through the session's search path, inside its own transaction, so an idle
    connection stays idle afterwards and a role-named schema resolves like the runner's."""
    with connection.transaction():
        row = connection.execute("SELECT to_regclass('ingestion_attempt')").fetchone()
    if row is None or row[0] is None:
        raise IngestionError(
            "the ingestion tables are missing; run `swing db upgrade` before `swing ingest`"
        )


def _require_free_or_same_identity(
    connection: Connection[tuple[Any, ...]], manifest: DatasetManifest
) -> None:
    """One `(dataset_id, dataset_version)` names one manifest hash; refuse before any write."""
    with connection.transaction():
        registered = registered_manifest_hash(
            connection, manifest.dataset_id, manifest.dataset_version
        )
    if registered is not None and registered != manifest.manifest_hash:
        raise IngestionError(
            f"dataset {manifest.dataset_id} {manifest.dataset_version} is registered under "
            f"manifest_hash {registered}; this manifest hashes to {manifest.manifest_hash}; "
            "bump dataset_version; nothing was written"
        )


def _load_validator(path: Path) -> Draft202012Validator:
    try:
        return load_schema_validator(path)
    except SchemaFileError as error:
        raise IngestionError(str(error)) from error


def _schema_id(validator: Draft202012Validator) -> str:
    schema = validator.schema
    schema_id = schema.get("$id") if isinstance(schema, Mapping) else None
    return str(schema_id) if schema_id else CLAIM_SCHEMA_FILE_NAME


def _counts(created: list[bool]) -> Counts:
    return (len(created), sum(created), len(created) - sum(created))


def _uri(manifest: DatasetManifest, input_ref: str) -> str:
    return f"fixture://{manifest.dataset_id}/{manifest.dataset_version}/{input_ref}"


def _date(text: str) -> date:
    return parse_calendar_date(text, "date")


def _instant(text: object, input_ref: str) -> datetime:
    if not isinstance(text, str):
        raise IngestionError(f"{input_ref}: an instant is required in the manifest metadata")
    try:
        return parse_instant_text(text)
    except TimePolicyError as error:
        raise IngestionError(f"{input_ref}: {error}") from error


def _optional_instant(text: object, input_ref: str) -> datetime | None:
    return None if text is None else _instant(text, input_ref)


__all__ = [
    "INPUT_KINDS",
    "MEDIA_TYPES",
    "DataOnlyFile",
    "FixtureRunDefaults",
    "IngestionError",
    "IngestionReport",
    "InputReport",
    "LoadedManifest",
    "check_dataset",
    "ingest_bar_file",
    "ingest_dataset",
    "load_manifest",
]
