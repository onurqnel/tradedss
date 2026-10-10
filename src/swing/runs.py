"""The `swing demo`, `swing replay` and `swing verify` commands of issue #5: orchestration only.

Every number comes from `swing.calculation` through the recorded-input path the replay also
uses (`resolve_recorded_inputs` and `evaluate_recorded_inputs`, ADR issue #4); ingestion is
`ingest_dataset`, persistence `persist_run`, rendering `swing.reporting`, the comparison
`compare_documents`. The clock, the run-id minter and the code identity are injected through a
`RunContext`, so tests fix them and the CLI passes the real ones.

`run_demo` checks the output before any database work, loads the versioned session calendar,
verifies the corporate-action file against the hash the manifest declares and archives both
(issue #7: the calendar's bytes replace the fixture's session list; the manifest records the
calendar version and the packaged tzdata release), ingests the dataset, freezes the run record,
evaluates, stores the run in one transaction and only then swaps the artifact set into place; a
write failure after the commit names the stored run. `run_replay` reads no database: the run
record, the setup file (by default the `setup.json` the run froze beside its `run.json`) and the
raw archive are its evidence, and it writes its set in every status. `run_verify` compares the
canonical results of two sets, path by path. An untrusted text the commands print (a run id, a
directory name, a replay problem, a difference path) passes `printable_text` first, so it can
neither move the terminal nor fail to encode.
"""

import hashlib
import json
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Final, final

from swing.calculation.contracts import (
    CANONICAL_OUTPUT_CONTRACT_VERSION,
    ContractError,
    canonical_json_bytes,
    make_calculation_run_manifest,
)
from swing.calculation.funnel import RunIdentity
from swing.calculation.numeric import NUMERIC_POLICY_VERSION, NumericPolicyError
from swing.calculation.reclaim import RECLAIM_PRICE_BASIS, RECLAIM_TIMEFRAME
from swing.calculation.result import canonical_result_document, canonical_result_hash
from swing.calculation.setup import SetupDefinition
from swing.calculation.timebase import (
    TIME_POLICY_VERSION,
    TimePolicyError,
    to_utc_instant,
    tzdata_version,
)
from swing.calculation.types import EvaluationResult, RunMode
from swing.infrastructure.archive import RawArchive, RawArchiveError
from swing.infrastructure.calendars import load_calendar_file
from swing.infrastructure.database import connect
from swing.infrastructure.finality import stage6_finality
from swing.infrastructure.provenance import CodeIdentity
from swing.infrastructure.results import persist_run
from swing.infrastructure.settings import DatabaseSettings
from swing.infrastructure.setups import load_setup_file
from swing.ingestion.dataset import DataOnlyFile, LoadedManifest, ingest_dataset, load_manifest
from swing.ingestion.text import (
    CLAIM_SCHEMA_FILE_NAME,
    ClaimValidationError,
    load_claim_schema,
    validate_claim_payload,
)
from swing.replay.comparison import MISSING, ComparedValue, compare_documents
from swing.replay.original import (
    EvidenceError,
    RecordedInputs,
    ReplayStatus,
    evaluate_recorded_inputs,
    replay_original_run,
    resolve_recorded_inputs,
)
from swing.replay.record import (
    ReclaimConfiguration,
    RunConfiguration,
    RunExecution,
    RunRecord,
    load_run_record,
    make_run_record,
    run_configuration_hash,
    run_record_document,
)
from swing.reporting.artifacts import (
    REPLAY_RECORD,
    REPORT_HTML,
    REPORT_JSON,
    RESULT,
    RUN_RECORD,
    SETUP_COPY,
    ArtifactError,
    ArtifactKind,
    StagedOutput,
    commit_output,
    discard_output,
    prepare_output,
    read_side,
    replay_record_document,
)
from swing.reporting.model import (
    NoteInput,
    Provenance,
    RawInput,
    ReplayExecution,
    StoredEventView,
    build_original_report,
    build_replay_report,
)
from swing.reporting.render import report_html_bytes, report_json_bytes

MAX_DIFFERENCES: Final = 50
_SHOWN_LENGTH: Final = 200


class CommandError(Exception):
    """A command cannot finish; `problems` names every cause and nothing was substituted."""

    def __init__(self, problems: Sequence[str]) -> None:
        super().__init__("; ".join(problems))
        self.problems = tuple(problems)


@final
@dataclass(frozen=True, slots=True)
class RunContext:
    """Where a run's execution identity comes from: a clock, a run-id minter, the code."""

    clock: Callable[[], datetime]
    mint_run_id: Callable[[], str]
    code_identity: CodeIdentity
    dependency_lock_hash: str


@final
@dataclass(frozen=True, slots=True)
class DemoResult:
    calculation_run_id: str
    result_hash: str
    output: Path
    raw_dir: Path
    candidates: int
    events_recorded_here: int
    events_recorded_before: int


@final
@dataclass(frozen=True, slots=True)
class ReplayResult:
    status: ReplayStatus
    problems: tuple[str, ...]
    replay_run_id: str
    output: Path


@final
@dataclass(frozen=True, slots=True)
class VerifyOutcome:
    equal: bool
    lines: tuple[str, ...]


# --- demo ----------------------------------------------------------------------------------


def run_demo(
    *,
    manifest: Path,
    output: Path,
    raw_dir: Path,
    schema_dir: Path,
    setup_path: Path,
    calendar_path: Path,
    settings: DatabaseSettings,
    context: RunContext,
    snapshot_as_of: datetime | None = None,
    as_of: datetime | None = None,
) -> DemoResult:
    """Ingest, evaluate, store and report one original run; the output is checked first."""
    staged = prepare_output(output, ArtifactKind.DEMO)
    try:
        return _demo(
            staged,
            manifest=manifest,
            raw_dir=raw_dir,
            schema_dir=schema_dir,
            setup_path=setup_path,
            calendar_path=calendar_path,
            settings=settings,
            context=context,
            snapshot_as_of=snapshot_as_of,
            as_of=as_of,
        )
    except BaseException:
        discard_output(staged)
        raise


def _demo(
    staged: StagedOutput,
    *,
    manifest: Path,
    raw_dir: Path,
    schema_dir: Path,
    setup_path: Path,
    calendar_path: Path,
    settings: DatabaseSettings,
    context: RunContext,
    snapshot_as_of: datetime | None,
    as_of: datetime | None,
) -> DemoResult:
    loaded = load_manifest(manifest, schema_dir=schema_dir)
    defaults = loaded.run_defaults
    setup = load_setup_file(setup_path, schema_dir=schema_dir)
    setup_bytes = _read(setup_path, "setup file")
    calendar = load_calendar_file(calendar_path, schema_dir=schema_dir)
    calendar_bytes = _read(calendar_path, "calendar file")
    actions_bytes = _data_only(loaded, defaults.corporate_actions)
    daily_cutoff = (
        defaults.snapshot_as_of if snapshot_as_of is None else to_utc_instant(snapshot_as_of)
    )
    cutoff = defaults.reclaim_as_of if as_of is None else to_utc_instant(as_of)
    if cutoff < daily_cutoff:
        raise CommandError(
            (
                f"the stage-6 cutoff {cutoff.isoformat()} precedes the daily cutoff "
                f"{daily_cutoff.isoformat()}",
            )
        )
    dataset = loaded.manifest
    configuration = RunConfiguration(
        snapshot_as_of=daily_cutoff,
        feed=dataset.feed,
        benchmark_instrument_id=defaults.benchmark_instrument_id,
        sector_proxies=dict(defaults.sector_proxies),
        calendar_hash=hashlib.sha256(calendar_bytes).hexdigest(),
        corporate_actions_hash=defaults.corporate_actions.content_hash,
        reclaim=ReclaimConfiguration(timeframe=RECLAIM_TIMEFRAME, price_basis=RECLAIM_PRICE_BASIS),
    )
    run_manifest = make_calculation_run_manifest(
        run_mode=RunMode.ORIGINAL,
        as_of=cutoff,
        dataset_manifest_hash=dataset.manifest_hash,
        setup_id=setup.setup_id,
        setup_version=setup.setup_version,
        setup_definition_hash=setup.definition_hash,
        code_revision=context.code_identity.revision,
        code_revision_dirty=context.code_identity.dirty,
        dependency_lock_hash=context.dependency_lock_hash,
        configuration_hash=run_configuration_hash(configuration),
        numeric_policy_version=NUMERIC_POLICY_VERSION,
        time_policy_version=TIME_POLICY_VERSION,
        calendar_version=calendar.calendar_version,
        tzdata_version=tzdata_version(),
        canonical_output_contract_version=CANONICAL_OUTPUT_CONTRACT_VERSION,
    )
    archive = RawArchive(raw_dir)
    for data in (calendar_bytes, actions_bytes):
        archive.store(data)
    with connect(settings) as connection:
        ingest_dataset(connection, archive, loaded, schema_dir=schema_dir)
        run_id = context.mint_run_id()
        started_at = to_utc_instant(context.clock())
        draft = make_run_record(
            manifest=run_manifest,
            execution=RunExecution(
                calculation_run_id=run_id, started_at=started_at, finished_at=None
            ),
            configuration=configuration,
            dataset_manifest=dataset,
            result_hash=None,
        )
        inputs, result, result_hash = _evaluate(
            draft,
            archive,
            setup,
            RunIdentity(
                calculation_run_id=run_id,
                dataset_manifest_hash=dataset.manifest_hash,
                created_at=started_at,
            ),
        )
        record = make_run_record(
            manifest=run_manifest,
            execution=RunExecution(
                calculation_run_id=run_id,
                started_at=started_at,
                finished_at=to_utc_instant(context.clock()),
            ),
            configuration=configuration,
            dataset_manifest=dataset,
            result_hash=result_hash,
        )
        stored = persist_run(connection, record=record, result=result, setup=setup)
    # the run is committed from here on; a failure names it rather than hiding it
    try:
        provenance = Provenance(
            raw_inputs=_raw_inputs(record, inputs),
            finality=stored.finality,
            finality_stored=True,
            events={
                event.idempotency_key: StoredEventView(
                    signal_event_id=event.signal_event_id,
                    recorded_by_run=event.recorded_by_run,
                    recorded_here=event.recorded_here,
                    triggering_bar_revision_id=event.triggering_bar_revision_id,
                    event_time=event.event_time,
                    observed_bar_revision_id=event.observed_bar_revision_id,
                )
                for event in stored.events
            },
        )
        report = build_original_report(
            record=record,
            result=result,
            setup=setup,
            provenance=provenance,
            note=note_input(loaded, archive, schema_dir=schema_dir),
        )
        commit_output(
            staged,
            {
                RUN_RECORD: canonical_json_bytes(run_record_document(record)),
                RESULT: canonical_json_bytes(canonical_result_document(result)),
                REPORT_JSON: report_json_bytes(report),
                REPORT_HTML: report_html_bytes(report),
                SETUP_COPY: setup_bytes,
            },
        )
    except (ArtifactError, CommandError, ContractError, OSError) as error:
        raise ArtifactError(
            f"run {run_id} is stored, but its artifacts could not be written to "
            f"{staged.target}: {error}"
        ) from None
    return DemoResult(
        calculation_run_id=run_id,
        result_hash=result_hash,
        output=staged.target,
        raw_dir=raw_dir,
        candidates=len(result.snapshot.watchlist),
        events_recorded_here=sum(1 for event in stored.events if event.recorded_here),
        events_recorded_before=sum(1 for event in stored.events if not event.recorded_here),
    )


def _evaluate(
    record: RunRecord, archive: RawArchive, setup: SetupDefinition, run: RunIdentity
) -> tuple[RecordedInputs, EvaluationResult, str]:
    """The original run: the same calls a replay makes, so a replay repeats them (ADR #4)."""
    try:
        inputs = resolve_recorded_inputs(record, read_object=archive.read)
        result = evaluate_recorded_inputs(inputs, record, setup=setup, run=run)
        return inputs, result, canonical_result_hash(result)
    except EvidenceError as error:
        raise CommandError(error.problems) from None
    except (ContractError, NumericPolicyError, TimePolicyError) as error:
        raise CommandError((f"the evaluation failed: {error}",)) from None


def _read(path: Path, what: str) -> bytes:
    try:
        return path.read_bytes()
    except OSError as error:
        raise CommandError((f"cannot read the {what} {path}: {error.strerror or error}",)) from None


def _data_only(loaded: LoadedManifest, file: DataOnlyFile) -> bytes:
    """A data-only file's bytes, checked against the hash the manifest declares for it."""
    data = _read(loaded.root / file.input_ref, f"data-only file {file.input_ref}")
    actual = hashlib.sha256(data).hexdigest()
    if actual != file.content_hash:
        raise CommandError(
            (f"{file.input_ref} hashes to {actual}; the manifest declares {file.content_hash}",)
        )
    return data


def _raw_inputs(record: RunRecord, inputs: RecordedInputs) -> dict[str, tuple[RawInput, ...]]:
    """The dataset inputs whose bytes carry each instrument's bars, from the parsed revisions."""
    by_hash: dict[str, list[RawInput]] = {}
    for item in record.dataset_manifest.inputs:
        by_hash.setdefault(item.content_hash, []).append(
            RawInput(item.input_kind, item.input_ref, item.content_hash)
        )
    hashes: dict[str, set[str]] = {}
    for bar in inputs.daily.bars:
        hashes.setdefault(bar.key.instrument_id, set()).add(bar.raw_object_hash)
    return {
        instrument_id: tuple(
            sorted(
                (raw for content_hash in found for raw in by_hash.get(content_hash, ())),
                key=lambda raw: (raw.input_kind, raw.input_ref, raw.content_hash),
            )
        )
        for instrument_id, found in sorted(hashes.items())
    }


def note_input(loaded: LoadedManifest, archive: RawArchive, *, schema_dir: Path) -> NoteInput:
    """The retained note and claim with the facts the report's display gate reads.

    `load_manifest` binds exactly one note and one claim input to `fixture.text`, so both are
    looked up directly. Their bytes come back from the archive, which re-hashes them, and the
    claim is validated again against the note rather than taken over from ingestion. Its
    revision-id and run-id cross-checks are left to ingestion, which `swing demo` runs first.
    """
    text = loaded.text
    refs = {item.input_ref: item for item in loaded.manifest.inputs}
    try:
        note_text = archive.read(refs[text.note_ref].content_hash).decode("utf-8")
        payload = json.loads(archive.read(refs[text.claim_ref].content_hash).decode("utf-8"))
        claim = validate_claim_payload(
            payload,
            validator=load_claim_schema(schema_dir / CLAIM_SCHEMA_FILE_NAME),
            source_text=note_text,
        )
    except (RawArchiveError, UnicodeDecodeError, ClaimValidationError, ValueError) as error:
        raise CommandError((f"the source note cannot be rendered: {error}",)) from None
    return NoteInput(
        source_id=text.source.source_id,
        display_name=text.source.display_name,
        rights_display=text.source.rights_display,
        content_revision_id=text.content_revision_id,
        published_at=text.published_at,
        note_ready_at=text.ready_at,
        note_text=note_text,
        claim=claim,
        claim_ready_at=loaded.receipts[text.claim_ref].ready_at,
        extraction_finished_at=text.finished_at,
        extractor_type=text.extractor_type,
    )


# --- replay --------------------------------------------------------------------------------


def _setup_beside(run_manifest: Path) -> Path:
    """The `setup.json` a demo set froze beside its `run.json`: the setup the run evaluated."""
    path = run_manifest.parent / SETUP_COPY
    if not path.is_file():
        raise CommandError(
            (
                f"the run manifest {run_manifest} has no {SETUP_COPY} beside it; pass --setup "
                "to name the setup file",
            )
        )
    return path


def run_replay(
    *,
    run_manifest: Path,
    output: Path,
    raw_dir: Path,
    schema_dir: Path,
    setup_path: Path | None,
    context: RunContext,
) -> ReplayResult:
    """Replay a recorded run from the raw archive and write its set in every status.

    Without `setup_path` the replay reads the run's own `setup.json`, never the current file
    under `setups/`; the record's definition hash still decides whether the setup fits.
    """
    staged = prepare_output(output, ArtifactKind.REPLAY)
    try:
        record = load_run_record(run_manifest)
        path = _setup_beside(run_manifest) if setup_path is None else setup_path
        setup = load_setup_file(path, schema_dir=schema_dir)
        setup_bytes = _read(path, "setup file")
        replay_id = context.mint_run_id()
        started_at = to_utc_instant(context.clock())
        outcome = replay_original_run(
            record,
            read_object=RawArchive(raw_dir).read,
            setup=setup,
            run=RunIdentity(
                calculation_run_id=replay_id,
                dataset_manifest_hash=record.dataset_manifest.manifest_hash,
                created_at=started_at,
            ),
            current_code_revision=context.code_identity.revision,
            current_code_revision_dirty=context.code_identity.dirty,
            current_dependency_lock_hash=context.dependency_lock_hash,
        )
        execution = ReplayExecution(
            calculation_run_id=replay_id,
            started_at=started_at,
            finished_at=to_utc_instant(context.clock()),
            code_revision=context.code_identity.revision,
            code_revision_dirty=context.code_identity.dirty,
            dependency_lock_hash=context.dependency_lock_hash,
        )
        result = outcome.result
        finality: Mapping[str, bool] = (
            {}
            if result is None or result.reclaim is None
            else {
                evaluation.instrument_id: stage6_finality(
                    evaluation.state, evaluation.status, evaluation.reason_code
                )
                for evaluation in result.reclaim.evaluations
            }
        )
        provenance = Provenance(
            raw_inputs={} if outcome.inputs is None else _raw_inputs(record, outcome.inputs),
            finality=finality,
            finality_stored=False,
            events={},
        )
        report = build_replay_report(
            outcome=outcome, setup=setup, provenance=provenance, execution=execution
        )
        files = {
            REPLAY_RECORD: canonical_json_bytes(replay_record_document(outcome, execution)),
            REPORT_JSON: report_json_bytes(report),
            REPORT_HTML: report_html_bytes(report),
            SETUP_COPY: setup_bytes,
        }
        if result is not None:
            files[RESULT] = canonical_json_bytes(canonical_result_document(result))
        commit_output(staged, files)
    except BaseException:
        discard_output(staged)
        raise
    return ReplayResult(
        status=outcome.status, problems=outcome.problems, replay_run_id=replay_id, output=output
    )


# --- verify --------------------------------------------------------------------------------


def run_verify(left: Path, right: Path) -> VerifyOutcome:
    """Compare two sets' canonical results; a side with no result is missing evidence."""
    sides = (("left", read_side(left)), ("right", read_side(right)))
    # labels, problems and paths are the sets' own texts; the status is a checked enum value
    lines = [f"{name}: {printable_text(side.label)}" for name, side in sides]
    missing = [(name, side) for name, side in sides if side.document is None]
    if missing:
        for name, side in missing:
            lines.append(f"{name} has no result: {side.status}")
            lines.extend(f"  {printable_text(problem)}" for problem in side.problems)
        return VerifyOutcome(equal=False, lines=tuple(lines))
    left_document = sides[0][1].document
    right_document = sides[1][1].document
    assert left_document is not None and right_document is not None  # checked above
    differences = compare_documents(left_document, right_document)
    if not differences:
        lines.append(f"equal: {CANONICAL_OUTPUT_CONTRACT_VERSION} {sides[0][1].result_hash}")
        return VerifyOutcome(equal=True, lines=tuple(lines))
    lines.append(f"different: {len(differences)} difference(s)")
    for difference in differences[:MAX_DIFFERENCES]:
        lines.append(
            f"{printable_text(difference.path)}: left={_shown(difference.left)} "
            f"right={_shown(difference.right)}"
        )
    if len(differences) > MAX_DIFFERENCES:
        lines.append(f"… and {len(differences) - MAX_DIFFERENCES} more")
    return VerifyOutcome(equal=False, lines=tuple(lines))


def _shown(value: ComparedValue) -> str:
    # ensure_ascii writes every control character, DEL included, as \uXXXX (measured 2026-09-14)
    if value is MISSING:
        return "MISSING"
    text = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return text if len(text) <= _SHOWN_LENGTH else f"{text[: _SHOWN_LENGTH - 1]}…"


# --- printing ------------------------------------------------------------------------------


def printable_text(text: str) -> str:
    """The text with every character `str.isprintable` refuses written as a `\\xNN`, `\\uXXXX`
    or `\\UXXXXXXXX` escape: a control sequence, a line break or a lone surrogate (a file name
    that is not UTF-8) can then neither move the terminal nor fail to encode."""
    return "".join(
        character if character.isprintable() else _escaped(character) for character in text
    )


def _escaped(character: str) -> str:
    code = ord(character)
    if code <= 0xFF:
        return f"\\x{code:02x}"
    if code <= 0xFFFF:
        return f"\\u{code:04x}"
    return f"\\U{code:08x}"
