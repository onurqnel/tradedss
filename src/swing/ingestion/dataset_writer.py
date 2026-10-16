"""The dataset writer (#46): one `DatasetContent` in, one dataset directory out, or nothing.

`write_dataset` is the inverse of `load_manifest`. It renders every file in memory, writes
`manifest.json` into a hidden temporary sibling of the target and loads it there, so the manifest
schema refuses a bad reference before any file is written under it; then it writes the other files
and checks them with the reader's own functions: `check_dataset` (the file checks of `swing
ingest`, short of the database) and the parsers of the sessions, corporate-action and
later-revision files. Only then is the dataset placed: a missing target is renamed into place in
one step; an existing directory gets the written files replaced and keeps every other file, and is
refused before the first replace when its tree conflicts with the dataset's (a file where a
directory is needed, or the reverse).

The writer derives what the reader derives or checks: the content hashes, media types, input
order, `manifest_hash`, the policy and grammar constants, the four references of the fixture block,
a bar file's receipt (its latest row's `ready_at`) and the JSON form. The producer supplies the
rest. No network or process module is imported directly; `swing.ingestion.dataset` loads psycopg,
which brings them in, for every reader of a manifest alike.
"""

import json
import shutil
import tempfile
from collections.abc import Iterable, Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Final, final

from swing.calculation.contracts import (
    ContractError,
    dataset_manifest_document,
    make_dataset_manifest,
    make_dataset_manifest_input,
    sha256_hex,
)
from swing.calculation.numeric import NUMERIC_POLICY_VERSION
from swing.calculation.timebase import (
    TIME_POLICY_VERSION,
    TimePolicyError,
    canonical_instant_text,
)
from swing.calculation.types import DatasetManifestInput, InputKind, SourceRecord
from swing.ingestion.dataset import (
    MEDIA_TYPES,
    IngestionError,
    LoadedManifest,
    check_dataset,
    load_manifest,
)
from swing.ingestion.market_data import (
    BAR_FILE_GRAMMAR_VERSION,
    BarFileError,
    BarRow,
    bar_file_bytes,
    parse_bar_file,
    parse_corporate_actions_file,
    parse_session_file,
)

MANIFEST_FILE_NAME: Final = "manifest.json"
# The refusals of the renderer and of the reader; anything else is a bug and propagates as itself.
_REFUSED: Final = (BarFileError, ContractError, IngestionError, TimePolicyError)


class DatasetWriteError(Exception):
    """The dataset was refused and nothing reached the target; the message names the file and,
    for a row fault, the row."""


@final
@dataclass(frozen=True, slots=True)
class BarFileContent:
    """A bar file, an input or a later revision, as the rows the writer renders."""

    ref: str
    rows: tuple[BarRow, ...]
    description: str


@final
@dataclass(frozen=True, slots=True)
class InputContent:
    """Any input but a bar file, as the producer's bytes with their receipt."""

    kind: InputKind
    ref: str
    data: bytes
    received_at: datetime
    ready_at: datetime
    description: str


@final
@dataclass(frozen=True, slots=True)
class DataOnlyContent:
    """A file shipped beside the inputs and loaded into no table, pinned by its content hash."""

    ref: str
    data: bytes
    description: str


@final
@dataclass(frozen=True, slots=True)
class ReceiptRule:
    received_after_seconds: int
    ready_after_seconds: int
    description: str


@final
@dataclass(frozen=True, slots=True)
class Cutoff:
    session_date: date
    suggested_as_of: datetime
    next_session_date: date
    suggested_reclaim_as_of: datetime


@final
@dataclass(frozen=True, slots=True)
class InstrumentNote:
    symbol: str
    instrument_type: str
    sector: str | None
    role: str
    series: str


@final
@dataclass(frozen=True, slots=True)
class TextSlice:
    """The text slice of the fixture block; the writer binds it to the one note and one claim
    input and records the extraction run as `fixture`."""

    source: SourceRecord
    content_revision_id: str
    platform_content_id: str
    language: str
    published_at: datetime | None
    edited_at: datetime | None
    received_at: datetime
    ready_at: datetime
    retention_until: datetime | None
    extraction_run_id: str
    schema_version: str
    started_at: datetime
    finished_at: datetime


@final
@dataclass(frozen=True, slots=True)
class DatasetContent:
    """A whole dataset in one value: what varies from producer to producer."""

    dataset_id: str
    dataset_version: str
    feed: str
    coverage_start: date
    coverage_end: date
    instrument_ids: tuple[str, ...]
    inputs: tuple[BarFileContent | InputContent, ...]
    sessions: DataOnlyContent
    corporate_actions: DataOnlyContent
    other_data_only: tuple[DataOnlyContent, ...]
    later_revisions: tuple[BarFileContent, ...]
    generator_script: str
    generator_version: str
    receipt_rule: ReceiptRule
    cutoff: Cutoff
    sector_proxies: Mapping[str, str]
    benchmark: str
    index_instrument_id: str | None
    volatility_instrument_id: str | None
    instruments: Mapping[str, InstrumentNote]
    text: TextSlice


def write_dataset(directory: Path, content: DatasetContent, *, schema_dir: Path) -> LoadedManifest:
    """Write `content` as the dataset directory `directory` and return its manifest as loaded from
    there. On a `DatasetWriteError` nothing has reached `directory`."""
    if directory.exists(follow_symlinks=False) and not directory.is_dir():
        raise DatasetWriteError(f"{directory} exists and is not a directory")
    files = _render(content)
    if directory.exists():
        _refuse_target_conflicts(directory, files)
    directory.parent.mkdir(parents=True, exist_ok=True)
    temporary = Path(tempfile.mkdtemp(prefix=f".{directory.name}.", dir=directory.parent))
    try:
        _write(temporary / MANIFEST_FILE_NAME, files[MANIFEST_FILE_NAME])
        try:
            loaded = load_manifest(temporary / MANIFEST_FILE_NAME, schema_dir=schema_dir)
        except _REFUSED as error:
            # the reader names the path it read, which is gone by the time the caller reads this
            raise DatasetWriteError(str(error).replace(f"{temporary}/", "")) from error
        for name, data in files.items():
            _write(temporary / name, data)
        with _refusal():
            check_dataset(loaded, schema_dir=schema_dir)
        _check_other_files(temporary, content)
        if directory.exists():
            for name in files:
                target = directory / name
                target.parent.mkdir(parents=True, exist_ok=True)
                (temporary / name).replace(target)
        else:
            temporary.rename(directory)
    finally:
        shutil.rmtree(temporary, ignore_errors=True)
    return load_manifest(directory / MANIFEST_FILE_NAME, schema_dir=schema_dir)


def _render(content: DatasetContent) -> dict[str, bytes]:
    """Every file by its reference, `manifest.json` last."""
    data_only = (content.sessions, content.corporate_actions, *content.other_data_only)
    _refuse_clashing_refs(
        [item.ref for item in (*content.inputs, *content.later_revisions, *data_only)]
    )
    files: dict[str, bytes] = {}
    inputs: list[DatasetManifestInput] = []
    receipts: dict[str, dict[str, str]] = {}
    for item in content.inputs:
        with _refusal(item.ref):
            if isinstance(item, BarFileContent):
                data, kind = bar_file_bytes(item.rows), InputKind.BAR_FILE
                received_at = ready_at = _last_ready(item)
            elif item.kind == InputKind.BAR_FILE:
                raise BarFileError("a bar file is given as rows, so its receipt is its rows'")
            else:
                data, kind = item.data, item.kind
                received_at, ready_at = item.received_at, item.ready_at
            inputs.append(
                make_dataset_manifest_input(
                    input_kind=kind, input_ref=item.ref, content_hash=sha256_hex(data)
                )
            )
            receipts[item.ref] = {
                "media_type": MEDIA_TYPES[kind],
                "received_at": canonical_instant_text(received_at),
                "ready_at": canonical_instant_text(ready_at),
                "description": item.description,
            }
        files[item.ref] = data
    later: list[dict[str, str]] = []
    for revision in content.later_revisions:
        with _refusal(revision.ref):
            data = bar_file_bytes(revision.rows)
            ready = canonical_instant_text(_last_ready(revision))
        files[revision.ref] = data
        later.append(
            {
                "input_kind": InputKind.BAR_FILE,
                "input_ref": revision.ref,
                "content_hash": sha256_hex(data),
                "received_at": ready,
                "ready_at": ready,
                "description": revision.description,
            }
        )
    for data_only_file in data_only:
        files[data_only_file.ref] = data_only_file.data
    with _refusal(MANIFEST_FILE_NAME):
        manifest = make_dataset_manifest(
            dataset_id=content.dataset_id,
            dataset_version=content.dataset_version,
            coverage_start=content.coverage_start,
            coverage_end=content.coverage_end,
            feed=content.feed,
            instrument_ids=content.instrument_ids,
            inputs=inputs,
            numeric_policy_version=NUMERIC_POLICY_VERSION,
            time_policy_version=TIME_POLICY_VERSION,
        )
        fixture = _fixture_block(content, receipts, later, data_only)
    document: dict[str, object] = dict(dataset_manifest_document(manifest))
    document["manifest_hash"] = manifest.manifest_hash
    document["fixture"] = fixture
    files[MANIFEST_FILE_NAME] = (json.dumps(document, indent=2, sort_keys=True) + "\n").encode(
        "utf-8"
    )
    return files


def _fixture_block(
    content: DatasetContent,
    receipts: Mapping[str, Mapping[str, str]],
    later: list[dict[str, str]],
    data_only: tuple[DataOnlyContent, ...],
) -> dict[str, object]:
    cutoff, text, source = content.cutoff, content.text, content.text.source
    fixture: dict[str, object] = {
        "generator": {"script": content.generator_script, "version": content.generator_version},
        "bar_file_grammar": BAR_FILE_GRAMMAR_VERSION,
        "receipt_rule": {
            "received_after_interval_end_seconds": content.receipt_rule.received_after_seconds,
            "ready_after_interval_end_seconds": content.receipt_rule.ready_after_seconds,
            "description": content.receipt_rule.description,
        },
        "sessions_file": content.sessions.ref,
        "corporate_actions_file": content.corporate_actions.ref,
        "cutoff": {
            "session_date": cutoff.session_date.isoformat(),
            "suggested_as_of": canonical_instant_text(cutoff.suggested_as_of),
            "next_session_date": cutoff.next_session_date.isoformat(),
            "suggested_reclaim_as_of": canonical_instant_text(cutoff.suggested_reclaim_as_of),
        },
        "sectors": {sector: {"proxy": proxy} for sector, proxy in content.sector_proxies.items()},
        "benchmark": content.benchmark,
        "instruments": {
            instrument_id: {
                "symbol": note.symbol,
                "instrument_type": note.instrument_type,
                "sector": note.sector,
                "role": note.role,
                "series": note.series,
            }
            for instrument_id, note in content.instruments.items()
        },
        "inputs": receipts,
        "later_revisions": later,
        "data_only_files": [
            {
                "input_ref": data_only_file.ref,
                "content_hash": sha256_hex(data_only_file.data),
                "description": data_only_file.description,
            }
            for data_only_file in data_only
        ],
        "text": {
            "source": {
                "source_id": source.source_id,
                "platform": source.platform,
                "platform_user_id": source.platform_user_id,
                "display_name": source.display_name,
                "rights": {
                    "collection": source.rights_collection,
                    "model_transmission": source.rights_model_transmission,
                    "storage": source.rights_storage,
                    "display": source.rights_display,
                    "note": source.rights_note,
                    "decided_at": canonical_instant_text(source.rights_decided_at),
                },
            },
            "content_revision": {
                "content_revision_id": text.content_revision_id,
                "platform_content_id": text.platform_content_id,
                "language": text.language,
                "published_at": _optional_instant_text(text.published_at),
                "edited_at": _optional_instant_text(text.edited_at),
                "received_at": canonical_instant_text(text.received_at),
                "ready_at": canonical_instant_text(text.ready_at),
                "retention_until": _optional_instant_text(text.retention_until),
                "input_ref": _single_ref(content, InputKind.NOTE),
            },
            "extraction_run": {
                "extraction_run_id": text.extraction_run_id,
                "extractor_type": "fixture",
                "model_identity": None,
                "prompt_version": None,
                "schema_version": text.schema_version,
                "started_at": canonical_instant_text(text.started_at),
                "finished_at": canonical_instant_text(text.finished_at),
                "claim_ref": _single_ref(content, InputKind.CLAIM),
            },
        },
    }
    market = {
        key: value
        for key, value in (
            ("index", content.index_instrument_id),
            ("volatility", content.volatility_instrument_id),
        )
        if value is not None
    }
    if market:
        fixture["market_instruments"] = market
    return fixture


def _check_other_files(root: Path, content: DatasetContent) -> None:
    """The files `swing ingest` does not read, parsed as their readers parse them."""
    with _refusal(content.sessions.ref):
        parse_session_file((root / content.sessions.ref).read_bytes())
    with _refusal(content.corporate_actions.ref):
        parse_corporate_actions_file((root / content.corporate_actions.ref).read_bytes())
    for revision in content.later_revisions:
        with _refusal(revision.ref):
            data = (root / revision.ref).read_bytes()
            ready = _last_ready(revision)
            parse_bar_file(
                data,
                feed=content.feed,
                raw_object_hash=sha256_hex(data),
                received_at=ready,
                ready_at=ready,
            )


@contextmanager
def _refusal(name: str | None = None) -> Iterator[None]:
    """A refusal raised inside becomes a `DatasetWriteError` naming `name`; the reader's own
    messages name their input already."""
    try:
        yield
    except _REFUSED as error:
        raise DatasetWriteError(str(error) if name is None else f"{name}: {error}") from error


def _last_ready(item: BarFileContent) -> datetime:
    """A bar file is received and ready when its latest row is ready."""
    if not item.rows:
        raise BarFileError("a bar file has at least one row")
    return max(row.ready_at for row in item.rows)


def _refuse_target_conflicts(directory: Path, names: Iterable[str]) -> None:
    """An existing target gets its files replaced one by one, so before the first replace every
    path a written file takes must be free or a file, and every directory on its way a directory."""
    for name in names:
        path = directory
        for part in Path(name).parts[:-1]:
            path = path / part
            if path.exists(follow_symlinks=False) and not path.is_dir():
                raise DatasetWriteError(
                    f"{name}: {path.relative_to(directory)} is a file of the target, "
                    "not a directory"
                )
        if (directory / name).is_dir():
            raise DatasetWriteError(f"{name}: the target has a directory at this path")


def _refuse_clashing_refs(refs: list[str]) -> None:
    """Every file gets a path of its own: none is named twice or as the manifest, none under
    another file."""
    named = {MANIFEST_FILE_NAME}
    for ref in refs:
        if ref in named:
            raise DatasetWriteError(f"{ref}: the dataset names this file twice")
        named.add(ref)
    for ref in refs:
        parts = ref.split("/")
        for depth in range(1, len(parts)):
            parent = "/".join(parts[:depth])
            if parent in named:
                raise DatasetWriteError(
                    f"{ref}: {parent} is a file of the dataset, not a directory"
                )


def _single_ref(content: DatasetContent, kind: InputKind) -> str:
    refs = [
        item.ref for item in content.inputs if isinstance(item, InputContent) and item.kind == kind
    ]
    if len(refs) != 1:
        raise DatasetWriteError(
            f"{MANIFEST_FILE_NAME}: fixture.text binds exactly one {kind} input, not {len(refs)}"
        )
    return refs[0]


def _optional_instant_text(value: datetime | None) -> str | None:
    return None if value is None else canonical_instant_text(value)


def _write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


__all__ = [
    "BarFileContent",
    "Cutoff",
    "DataOnlyContent",
    "DatasetContent",
    "DatasetWriteError",
    "InputContent",
    "InstrumentNote",
    "ReceiptRule",
    "TextSlice",
    "write_dataset",
]
