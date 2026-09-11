"""Manifest-driven, file-only ingestion into the raw archive and PostgreSQL (issue #2).

`ingest_dataset` reads every input named by a dataset manifest, checks its bytes against the
manifest's hash before anything is written, stores the bytes content-addressed, records the
raw object, loads the rows of that input in one transaction together with its
`ingestion_attempt`, and registers the dataset manifest last. Identical bytes on a second
run create no new object, row or revision; a file that fails its grammar keeps its raw
object and a `rejected` attempt and writes no row. No provider, model, network or subprocess
is involved: the inputs are local files and the manifest is data. When the caller already
holds a transaction, the per-input transactions become savepoints and the caller commits.
"""

import hashlib
import json
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any, Final, final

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
from swing.calculation.types import DatasetManifest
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
    insert_ingestion_attempt,
    insert_raw_object,
    insert_sector_membership,
)
from swing.infrastructure.schemas import load_schema_validator
from swing.ingestion.market_data import (
    BAR_FILE_GRAMMAR_VERSION,
    BarFileError,
    parse_bar_file,
    parse_calendar_date,
    parse_identifier_history_file,
    parse_instrument_file,
    parse_sector_membership_file,
)
from swing.ingestion.text import (
    CLAIM_SCHEMA_FILE_NAME,
    ClaimValidationError,
    load_claim_schema,
    validate_claim_payload,
)

MANIFEST_SCHEMA_FILE_NAME: Final = "dataset-manifest.schema.json"
NOTE_GRAMMAR_VERSION: Final = "markdown-note-v1"

MEDIA_TYPES: Final = {
    "instrument_file": "text/csv",
    "identifier_history_file": "text/csv",
    "sector_membership_file": "text/csv",
    "bar_file": "text/csv",
    "note": "text/markdown",
    "claim": "application/json",
}
# Rows reference earlier rows (bars need instruments, a claim needs its note), so inputs are
# loaded by kind in this order and reported back in manifest order.
LOAD_ORDER: Final = (
    "instrument_file",
    "identifier_history_file",
    "sector_membership_file",
    "bar_file",
    "note",
    "claim",
)
_ERROR_TEXT_LIMIT: Final = 2000
_ROW_ERRORS: Final = (
    BarFileError,
    ClaimValidationError,
    ContractError,
    NumericPolicyError,
    TimePolicyError,
    StoredRecordConflict,
    psycopg.Error,
)


class IngestionError(Exception):
    """The manifest, a file or a row cannot be loaded; the message names the input."""


@final
@dataclass(frozen=True, slots=True)
class InputReport:
    input_kind: str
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
class LoadedManifest:
    path: Path
    root: Path
    manifest: DatasetManifest
    document: dict[str, Any]


type Counts = tuple[int, int, int]
"""(rows read, rows inserted, rows already present)."""

type Loader = Callable[[Connection[tuple[Any, ...]], bytes, str], Counts]
"""Load one input's rows from its bytes and content hash inside the caller's transaction."""


def load_manifest(path: Path, *, schema_dir: Path) -> LoadedManifest:
    """Read and validate a manifest file: schema, then the #1 contract and its hash."""
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except OSError as error:
        raise IngestionError(f"cannot read manifest {path}: {error}") from error
    except ValueError as error:
        raise IngestionError(f"manifest {path} is not valid JSON: {error}") from error
    schema_path = schema_dir / MANIFEST_SCHEMA_FILE_NAME
    try:
        validator = load_schema_validator(schema_path)
    except OSError as error:
        raise IngestionError(f"cannot read manifest schema {schema_path}: {error}") from error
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
            instrument_ids=document["instrument_ids"],
            inputs=[make_dataset_manifest_input(**item) for item in document["inputs"]],
            numeric_policy_version=document["numeric_policy_version"],
            time_policy_version=document["time_policy_version"],
        )
    except (ContractError, ValueError) as error:
        raise IngestionError(f"manifest {path} violates the dataset contract: {error}") from error
    if manifest.manifest_hash != document["manifest_hash"]:
        raise IngestionError(
            f"manifest {path} declares manifest_hash {document['manifest_hash']} but its hashed "
            f"fields give {manifest.manifest_hash}"
        )
    refs = {item.input_ref for item in manifest.inputs}
    missing = sorted(refs - set(document["fixture"]["inputs"]))
    if missing:
        raise IngestionError(f"manifest {path} lacks fixture.inputs metadata for {missing}")
    text = document["fixture"]["text"]
    for name in (text["content_revision"]["input_ref"], text["extraction_run"]["claim_ref"]):
        if name not in refs:
            raise IngestionError(f"manifest {path} names {name} in fixture.text but not in inputs")
    return LoadedManifest(path=path, root=path.parent, manifest=manifest, document=document)


def ingest_dataset(
    connection: Connection[tuple[Any, ...]],
    archive: RawArchive,
    manifest_path: Path,
    *,
    schema_dir: Path,
    feed: str | None = None,
) -> IngestionReport:
    loaded = load_manifest(manifest_path, schema_dir=schema_dir)
    fixture: Mapping[str, Any] = loaded.document["fixture"]
    feed_name: str = fixture["feed"] if feed is None else feed
    _require_schema(connection)
    payloads = _read_and_check_inputs(loaded)
    validator = load_claim_schema(schema_dir / CLAIM_SCHEMA_FILE_NAME)
    note_ref: str = fixture["text"]["content_revision"]["input_ref"]
    try:
        note_text = payloads[note_ref].decode("utf-8")
    except UnicodeDecodeError as error:
        raise IngestionError(f"{note_ref}: the note is not UTF-8: {error}") from error
    reports: dict[str, InputReport] = {}
    for kind in LOAD_ORDER:
        for item in loaded.manifest.inputs:
            if item.input_kind != kind:
                continue
            meta = fixture["inputs"][item.input_ref]
            reports[item.input_ref] = _ingest_input(
                connection,
                archive,
                payloads[item.input_ref],
                input_kind=kind,
                input_ref=item.input_ref,
                uri=_uri(loaded.manifest, item.input_ref),
                provider=feed_name,
                feed=feed_name if kind == "bar_file" else None,
                grammar_version=_grammar_version(kind, validator),
                received_at=_instant(meta["received_at"], item.input_ref),
                ready_at=_instant(meta["ready_at"], item.input_ref),
                loader=_loader_for(
                    kind,
                    feed=feed_name,
                    fixture=fixture,
                    validator=validator,
                    note_text=note_text,
                    input_ref=item.input_ref,
                ),
            )
    with connection.transaction():
        registered = insert_dataset_manifest(connection, loaded.manifest)
    return IngestionReport(
        dataset_id=loaded.manifest.dataset_id,
        dataset_version=loaded.manifest.dataset_version,
        manifest_hash=loaded.manifest.manifest_hash,
        inputs=tuple(reports[item.input_ref] for item in loaded.manifest.inputs),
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
        input_kind="bar_file",
        input_ref=uri if input_ref is None else input_ref,
        uri=uri,
        provider=feed,
        feed=feed,
        grammar_version=BAR_FILE_GRAMMAR_VERSION,
        received_at=received_at,
        ready_at=ready_at,
        loader=_bar_loader(feed),
    )


def _ingest_input(
    connection: Connection[tuple[Any, ...]],
    archive: RawArchive,
    data: bytes,
    *,
    input_kind: str,
    input_ref: str,
    uri: str,
    provider: str,
    feed: str | None,
    grammar_version: str,
    received_at: datetime,
    ready_at: datetime,
    loader: Loader,
) -> InputReport:
    started_at = datetime.now(UTC)
    try:
        stored = archive.store(data)
    except (RawArchiveError, OSError) as error:
        raise IngestionError(f"{input_ref}: cannot archive the raw bytes: {error}") from error
    content_hash = stored.content_hash
    with connection.transaction():
        raw_created = insert_raw_object(
            connection,
            make_raw_object_ref(
                content_hash=content_hash,
                uri=uri,
                provider=provider,
                media_type=MEDIA_TYPES[input_kind],
                byte_length=len(data),
                received_at=received_at,
                ready_at=ready_at,
            ),
        )

    def record(status: str, counts: Counts, error: str | None) -> None:
        insert_ingestion_attempt(
            connection,
            make_ingestion_attempt(
                raw_object_hash=content_hash,
                input_kind=input_kind,
                feed=feed,
                grammar_version=grammar_version,
                started_at=started_at,
                finished_at=datetime.now(UTC),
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
    except (*_ROW_ERRORS, IngestionError) as error:
        message = f"{type(error).__name__}: {error}"[:_ERROR_TEXT_LIMIT]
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


def _loader_for(
    kind: str,
    *,
    feed: str,
    fixture: Mapping[str, Any],
    validator: Draft202012Validator,
    note_text: str,
    input_ref: str,
) -> Loader:
    match kind:
        case "instrument_file":
            return lambda connection, data, _hash: _counts(
                [ensure_instrument(connection, row) for row in parse_instrument_file(data)]
            )
        case "identifier_history_file":
            return lambda connection, data, _hash: _counts(
                [
                    insert_identifier_history(connection, row)
                    for row in parse_identifier_history_file(data)
                ]
            )
        case "sector_membership_file":
            return lambda connection, data, _hash: _counts(
                [
                    insert_sector_membership(connection, row)
                    for row in parse_sector_membership_file(data)
                ]
            )
        case "bar_file":
            return _bar_loader(feed)
        case "note":
            return _note_loader(fixture, input_ref)
        case "claim":
            return _claim_loader(fixture, validator, note_text, input_ref)
    raise IngestionError(f"unknown input kind {kind!r}")


def _bar_loader(feed: str) -> Loader:
    def load(connection: Connection[tuple[Any, ...]], data: bytes, content_hash: str) -> Counts:
        revisions = parse_bar_file(data, feed=feed, raw_object_hash=content_hash)
        inserted, existing = insert_bar_revisions(connection, revisions)
        return (len(revisions), inserted, existing)

    return load


def _note_loader(fixture: Mapping[str, Any], input_ref: str) -> Loader:
    def load(connection: Connection[tuple[Any, ...]], data: bytes, content_hash: str) -> Counts:
        data.decode("utf-8")  # a note is UTF-8 text; nothing in it is interpreted
        text = fixture["text"]
        source = text["source"]
        rights = source["rights"]
        revision = text["content_revision"]
        if revision["input_ref"] != input_ref:
            raise IngestionError(f"{input_ref} is not the note named by fixture.text")
        ensure_source(
            connection,
            make_source_record(
                source_id=source["source_id"],
                platform=source["platform"],
                platform_user_id=source["platform_user_id"],
                display_name=source["display_name"],
                rights_collection=rights["collection"],
                rights_model_transmission=rights["model_transmission"],
                rights_storage=rights["storage"],
                rights_display=rights["display"],
                rights_note=rights["note"],
                rights_decided_at=_instant(rights["decided_at"], input_ref),
            ),
        )
        created = ensure_content_revision(
            connection,
            make_content_revision(
                content_revision_id=revision["content_revision_id"],
                source_id=source["source_id"],
                platform_content_id=revision["platform_content_id"],
                language=revision["language"],
                published_at=_optional_instant(revision["published_at"], input_ref),
                edited_at=_optional_instant(revision["edited_at"], input_ref),
                received_at=_instant(revision["received_at"], input_ref),
                ready_at=_instant(revision["ready_at"], input_ref),
                raw_object_hash=content_hash,
                content_hash=content_hash,
                retention_until=_optional_instant(revision["retention_until"], input_ref),
            ),
        )
        return (1, int(created), int(not created))

    return load


def _claim_loader(
    fixture: Mapping[str, Any], validator: Draft202012Validator, note_text: str, input_ref: str
) -> Loader:
    def load(connection: Connection[tuple[Any, ...]], data: bytes, content_hash: str) -> Counts:
        text = fixture["text"]
        run = text["extraction_run"]
        revision = text["content_revision"]
        if run["claim_ref"] != input_ref:
            raise IngestionError(f"{input_ref} is not the claim named by fixture.text")
        try:
            payload = json.loads(data.decode("utf-8"))
        except ValueError as error:
            raise ClaimValidationError(f"the claim file is not valid JSON: {error}") from error
        validated = validate_claim_payload(payload, validator=validator, source_text=note_text)
        if validated.source_revision_id != revision["content_revision_id"]:
            raise ClaimValidationError(
                f"source_revision_id {validated.source_revision_id!r} is not the note's "
                f"revision {revision['content_revision_id']!r}"
            )
        if validated.extraction_run_id != run["extraction_run_id"]:
            raise ClaimValidationError(
                f"extraction_run_id {validated.extraction_run_id!r} is not the fixture run "
                f"{run['extraction_run_id']!r}"
            )
        ensure_extraction_run(
            connection,
            make_extraction_run(
                extraction_run_id=run["extraction_run_id"],
                extractor_type=run["extractor_type"],
                model_identity=run["model_identity"],
                prompt_version=run["prompt_version"],
                schema_version=run["schema_version"],
                input_hash=hashlib.sha256(note_text.encode("utf-8")).hexdigest(),
                output_hash=content_hash,
                started_at=_instant(run["started_at"], input_ref),
                finished_at=_instant(run["finished_at"], input_ref),
            ),
        )
        created = insert_claim(
            connection, validated, payload_hash=sha256_hex(canonical_json_bytes(payload))
        )
        return (1, int(created), int(not created))

    return load


def _read_and_check_inputs(loaded: LoadedManifest) -> dict[str, bytes]:
    """Read every input and compare its sha256 with the manifest before any write."""
    payloads: dict[str, bytes] = {}
    for item in loaded.manifest.inputs:
        path = loaded.root / item.input_ref
        try:
            data = path.read_bytes()
        except OSError as error:
            raise IngestionError(f"{item.input_ref}: cannot read {path}: {error}") from error
        actual = hashlib.sha256(data).hexdigest()
        if actual != item.content_hash:
            raise IngestionError(
                f"{item.input_ref}: the file hashes to {actual}, the manifest records "
                f"{item.content_hash}; nothing was written"
            )
        payloads[item.input_ref] = data
    return payloads


def _require_schema(connection: Connection[tuple[Any, ...]]) -> None:
    """Check inside its own transaction so an idle connection stays idle afterwards."""
    with connection.transaction():
        row = connection.execute("SELECT to_regclass('public.ingestion_attempt')").fetchone()
    if row is None or row[0] is None:
        raise IngestionError(
            "the ingestion tables are missing; run `swing db upgrade` before `swing ingest`"
        )


def _counts(created: list[bool]) -> Counts:
    return (len(created), sum(created), len(created) - sum(created))


def _grammar_version(kind: str, validator: Draft202012Validator) -> str:
    if kind == "claim":
        schema = validator.schema
        schema_id = schema.get("$id") if isinstance(schema, Mapping) else None
        return str(schema_id) if schema_id else CLAIM_SCHEMA_FILE_NAME
    if kind == "note":
        return NOTE_GRAMMAR_VERSION
    return BAR_FILE_GRAMMAR_VERSION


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
