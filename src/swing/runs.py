"""The `swing demo`, `replay`, `verify` and `measure` commands: orchestration only.

Every number comes from `swing.calculation`, a demo's and a replay's through the recorded-input
path both use. The clock, the run-id minter and the code identity are injected through a
`RunContext`, so tests fix them and the CLI passes the real ones. An untrusted text the commands
print (a run id, a directory name, a replay problem, a difference path) passes `printable_text`
first.
"""

import hashlib
import json
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Final, final

from swing.calculation.contracts import (
    CANONICAL_OUTPUT_V3_CONTRACT_VERSION,
    ContractError,
    canonical_json_bytes,
)
from swing.calculation.forward import (
    HORIZONS,
    PRIMARY_HORIZON,
    Measurement,
    WatchlistRun,
    measure,
    measurement_document,
    watchlist_run_from_document,
)
from swing.calculation.funnel import RunIdentity, output_contract_version
from swing.calculation.numeric import NumericPolicyError, canonical_numeric_text
from swing.calculation.result import canonical_result_document
from swing.calculation.series import select_daily_bars
from swing.calculation.session_calendar import session_windows
from swing.calculation.timebase import TimePolicyError, to_utc_instant
from swing.calculation.types import MarketGate
from swing.infrastructure.archive import RawArchive, RawArchiveError
from swing.infrastructure.calendars import load_calendar_file
from swing.infrastructure.database import connect
from swing.infrastructure.evenings import LocalEvenings, evening_ids
from swing.infrastructure.finality import derived_finality
from swing.infrastructure.results import persist_run
from swing.infrastructure.settings import DatabaseSettings
from swing.infrastructure.setups import load_setup_file
from swing.ingestion.dataset import (
    DataOnlyFile,
    LoadedManifest,
    ingest_dataset,
    load_manifest,
    read_bars,
)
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
    RunContext,
    record_original_run,
    replay_original_run,
)
from swing.replay.record import (
    ReclaimConfiguration,
    RunConfiguration,
    RunRecord,
    load_run_record,
    run_record_from_bytes,
)
from swing.reporting.artifacts import (
    RUN_RECORD,
    SETUP_COPY,
    ArtifactError,
    ArtifactKind,
    StagedOutput,
    check_complete_set,
    commit_demo_set,
    commit_measure_set,
    commit_replay_set,
    discard_output,
    prepare_output,
    read_side,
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

MAX_DIFFERENCES: Final = 50
_SHOWN_LENGTH: Final = 200


class CommandError(Exception):
    """A command cannot finish; `problems` names every cause and nothing was substituted."""

    def __init__(self, problems: Sequence[str]) -> None:
        super().__init__("; ".join(problems))
        self.problems = tuple(problems)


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
    # every raw object the run stored or found already stored: the publish copies these
    stored: frozenset[str]
    # the engine's `d` and its market gate as the snapshot carries them, None without a gate
    session_date: date
    market: MarketGate | None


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
    # a canonical-output-v3 setup has no stage 6 (its entry is the next session's daily trigger),
    # so its run is daily-only, at the daily cutoff
    has_stage_6 = output_contract_version(setup) != CANONICAL_OUTPUT_V3_CONTRACT_VERSION
    if not has_stage_6 and as_of is not None:
        raise CommandError(
            (
                f"setup {setup.setup_id} {setup.setup_version} has no stage 6, so a run takes no "
                "stage-6 cutoff (--as-of)",
            )
        )
    cutoff = daily_cutoff
    if has_stage_6:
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
        reclaim=ReclaimConfiguration() if has_stage_6 else None,
        index_instrument_id=defaults.index_instrument_id,
        volatility_instrument_id=defaults.volatility_instrument_id,
    )
    archive = RawArchive(raw_dir)
    for data in (calendar_bytes, actions_bytes):
        archive.store(data)
    with connect(settings) as connection:
        ingest_dataset(connection, archive, loaded, schema_dir=schema_dir)
        try:
            attached, inputs = record_original_run(
                configuration=configuration,
                dataset_manifest=dataset,
                as_of=cutoff,
                setup=setup,
                calendar_version=calendar.calendar_version,
                context=context,
                read_object=archive.read,
            )
        except EvidenceError as error:
            raise CommandError(error.problems) from None
        except (ContractError, NumericPolicyError, TimePolicyError) as error:
            raise CommandError((f"the evaluation failed: {error}",)) from None
        record, result = attached.record, attached.result
        run_id = record.execution.calculation_run_id
        result_hash = record.result_hash
        assert result_hash is not None  # attach_result finished the record with it
        stored = persist_run(connection, attached=attached)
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
        commit_demo_set(
            staged,
            record=record,
            result=canonical_json_bytes(canonical_result_document(result)),
            report=report,
            setup=setup_bytes,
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
        stored=archive.stored,
        session_date=result.snapshot.session_date,
        market=result.snapshot.market,
    )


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

    The bytes come back re-hashed from the archive and the claim is validated again against the
    note; its revision-id and run-id cross-checks are left to ingestion, which `swing demo` runs
    first.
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
    """Replay a recorded run from the raw archive, without a database; write its set in every
    status.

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
            current_code_revision=context.code_revision,
            current_code_revision_dirty=context.code_revision_dirty,
            current_dependency_lock_hash=context.dependency_lock_hash,
        )
        execution = ReplayExecution(
            calculation_run_id=replay_id,
            started_at=started_at,
            finished_at=to_utc_instant(context.clock()),
            code_revision=context.code_revision,
            code_revision_dirty=context.code_revision_dirty,
            dependency_lock_hash=context.dependency_lock_hash,
        )
        result = outcome.result
        provenance = Provenance(
            raw_inputs={} if outcome.inputs is None else _raw_inputs(record, outcome.inputs),
            finality={} if result is None else derived_finality(result.reclaim),
            finality_stored=False,
            events={},
        )
        report = build_replay_report(
            outcome=outcome, setup=setup, provenance=provenance, execution=execution
        )
        commit_replay_set(
            staged,
            outcome=outcome,
            execution=execution,
            result=(
                None if result is None else canonical_json_bytes(canonical_result_document(result))
            ),
            report=report,
            setup=setup_bytes,
        )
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
        # the version the equal documents name, a text of the sets like the paths below
        version = left_document.get("canonical_output_contract_version", MISSING)
        named = printable_text(version) if isinstance(version, str) else _shown(version)
        lines.append(f"equal: {named} {sides[0][1].result_hash}")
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


# --- measure -------------------------------------------------------------------------------


@final
@dataclass(frozen=True, slots=True)
class MeasureResult:
    output: Path
    lines: tuple[str, ...]


@final
@dataclass(frozen=True, slots=True)
class _MeasuredRun:
    label: str
    run: WatchlistRun
    setup_hash: str
    feed: str
    calendar_hash: str


def run_measure(
    *, runs: Path, manifest: Path, output: Path, schema_dir: Path, calendar_path: Path
) -> MeasureResult:
    """Each original run set under `runs` measured on the later dataset's total-return bars as
    ready at its daily cutoff, sessions from the calendar, which must be the one every run
    recorded; the output is checked first and written whole or not at all. No database."""
    staged = prepare_output(output, ArtifactKind.MEASURE)
    try:
        measured = _measured_runs(runs)
        loaded = load_manifest(manifest, schema_dir=schema_dir)
        foreign = [f"{m.label} ({m.feed})" for m in measured if m.feed != loaded.manifest.feed]
        if foreign:
            raise CommandError(
                [
                    f"runs of a feed other than the dataset's {loaded.manifest.feed}: "
                    f"{', '.join(foreign)}"
                ]
            )
        calendar_hash = hashlib.sha256(_read(calendar_path, "calendar file")).hexdigest()
        other_calendar = [m.label for m in measured if m.calendar_hash != calendar_hash]
        if other_calendar:
            raise CommandError(
                [
                    f"runs recorded under a calendar other than {calendar_path}: "
                    f"{', '.join(other_calendar)}"
                ]
            )
        calendar = load_calendar_file(calendar_path, schema_dir=schema_dir)
        ordered = [m.run for m in measured]
        as_of = loaded.run_defaults.snapshot_as_of
        measurement = measure(
            ordered,
            sessions=session_windows(calendar, ordered[0].session_date, calendar.coverage_end),
            bars=select_daily_bars(read_bars(loaded), as_of=as_of, feed=loaded.manifest.feed),
            last_session=loaded.cutoff_session,
        )
        document = measurement_document(
            measurement,
            runs=ordered,
            dataset_manifest_hash=loaded.manifest.manifest_hash,
            dataset_as_of=as_of,
            cutoff_session=loaded.cutoff_session,
            calendar_hash=calendar_hash,
        )
    except BaseException:
        discard_output(staged)
        raise
    commit_measure_set(staged, document)
    return MeasureResult(output=output, lines=_measure_lines(len(ordered), measurement))


def _measured_runs(root: Path) -> list[_MeasuredRun]:
    """Every set under `root` as an original run, in session order; a set that is incomplete,
    a replay, of another setup or of a session another set also holds is refused by name."""
    store = LocalEvenings(root)
    measured: list[_MeasuredRun] = []
    for name in sorted(evening_ids(root)):
        files = store.read(name)
        if files is None:
            raise ArtifactError(f"{name} is not a complete artifact set")
        side = check_complete_set(files, name)
        if side.kind is not ArtifactKind.DEMO or side.document is None:
            raise ArtifactError(f"{name} is a {side.kind.value} set; measure reads original runs")
        record = run_record_from_bytes(files[RUN_RECORD], f"{name}/{RUN_RECORD}")
        assert record.result_hash is not None  # side_from_files refuses a record without one
        run, setup_hash = watchlist_run_from_document(
            side.document,
            result_hash=record.result_hash,
            benchmark_instrument_id=record.configuration.benchmark_instrument_id,
        )
        configuration = record.configuration
        measured.append(
            _MeasuredRun(name, run, setup_hash, configuration.feed, configuration.calendar_hash)
        )
    if not measured:
        raise CommandError([f"{root} holds no run set"])
    setups: dict[str, list[str]] = {}
    sessions: dict[date, list[str]] = {}
    for m in measured:
        setups.setdefault(m.setup_hash, []).append(m.label)
        sessions.setdefault(m.run.session_date, []).append(m.label)
    if len(setups) > 1:
        raise CommandError(
            [
                f"runs of setup {setup_hash}: {', '.join(labels)}"
                for setup_hash, labels in sorted(setups.items())
            ]
            + ["measure reads the runs of one setup"]
        )
    repeated = [
        f"runs of session {day}: {', '.join(labels)}"
        for day, labels in sorted(sessions.items())
        if len(labels) > 1
    ]
    if repeated:
        raise CommandError([*repeated, "measure reads one run per session"])
    return sorted(measured, key=lambda m: m.run.session_date)


def _measure_lines(run_count: int, measurement: Measurement) -> tuple[str, ...]:
    lines = [f"runs {run_count}, watchlist rows {len(measurement.rows) // len(HORIZONS)}"]
    for s in measurement.statistics:
        mean = "-" if s.mean is None else canonical_numeric_text(s.mean)
        lines.append(
            f"h={s.horizon} vs {s.control.value}: known {s.known}, pending {s.pending}, "
            f"unknown {s.unknown}, sessions {s.sessions}, mean {mean}"
        )
    bound = "-" if measurement.bound is None else canonical_numeric_text(measurement.bound)
    lines.append(
        f"verdict {measurement.verdict.value} (h={PRIMARY_HORIZON} vs the universe, bound {bound})"
    )
    return tuple(lines)


def _shown(value: ComparedValue) -> str:
    # ensure_ascii writes every control character, DEL included, as \uXXXX (measured)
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
