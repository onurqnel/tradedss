"""Original-run replay: resolve the recorded revisions and run the same engine (issue #4).

Run mode 1 of design 02. The record names every retained input by content hash; the bytes come
from the raw archive through the injected `read_object` (`RawArchive.read` verifies the hash),
so a later correction or a future input can never be substituted: it is simply not in the
record; the run parameters (the benchmark, the proxies, the feed and the market instruments,
#39) come from the record's configuration alone. Missing or damaged evidence, an incompatible
setup or contract version (the output contract must be the one the loaded setup produces,
#39) and a contract violation while evaluating are explicit outcomes, never a partial or
"latest data" result. The note and claim inputs are resolved like every other input and never used;
no model, provider, network or notification is involved. The sessions are re-derived from the
calendar file the record pins by hash, over the dataset's coverage, and only when the retained
calendar and the installed tzdata are the versions the manifest names (issue #7); otherwise the
recorded time data is unavailable and the replay is `non_reproducible`, never run on other data.
Every retained object is read and parsed once under its own content hash, keyed by (kind, ref,
hash), so two revisions listed under one ref both count (issue #12). The caller's run identity must
name the record's dataset manifest. The code and lock identity of the current checkout are compared
when the caller supplies them and reported beside the result, never inside it; a record made from a
dirty tree matches no revision. `attach_result` attaches the original run's result to its draft
record before `persist_run` stores the run (#30). The original run itself is one call beside its
replay, `record_original_run` (#47), through the same calls; its `RunContext` holds the code
identity as two plain values, so this module imports nothing that spawns a process.
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from datetime import datetime
from enum import StrEnum
from typing import Final, assert_never, final

from swing.calculation.contracts import ContractError
from swing.calculation.funnel import (
    DailyInputs,
    RunIdentity,
    evaluate_daily,
    output_contract_version,
)
from swing.calculation.numeric import NUMERIC_POLICY_VERSION, NumericPolicyError
from swing.calculation.reclaim import evaluate_reclaim
from swing.calculation.result import canonical_result_hash
from swing.calculation.session_calendar import (
    calendar_from_document,
    parse_calendar_json,
    session_windows,
)
from swing.calculation.setup import SetupDefinition
from swing.calculation.timebase import (
    TIME_POLICY_VERSION,
    TimePolicyError,
    canonical_instant_text,
    to_utc_instant,
    tzdata_version,
)
from swing.calculation.types import (
    BarRevision,
    CorporateActionRevision,
    DatasetManifest,
    EvaluationResult,
    IndexMembership,
    InputKind,
    Instrument,
    ReclaimInputs,
    RunMode,
    SectorMembership,
    SessionWindow,
)
from swing.infrastructure.archive import RawArchiveError
from swing.ingestion.market_data import (
    BarFileError,
    parse_bar_file,
    parse_corporate_actions_file,
    parse_index_membership_file,
    parse_instrument_file,
    parse_sector_membership_file,
)
from swing.replay.record import RunConfiguration, RunRecord, make_run_record, start_run_record

CALENDAR: Final = "calendar"
CORPORATE_ACTIONS: Final = "corporate actions"
_PARSE_ERRORS: Final = (BarFileError, ContractError, NumericPolicyError, TimePolicyError)
_READ_ERRORS: Final = (RawArchiveError, OSError, LookupError, ValueError)


class ReplayStatus(StrEnum):
    REPRODUCED = "reproduced"
    DIVERGED = "diverged"
    UNVERIFIED = "unverified"
    NON_REPRODUCIBLE = "non_reproducible"
    INCOMPATIBLE = "incompatible"


class EvidenceError(Exception):
    """Retained evidence is missing, damaged or unreadable; `problems` names every input."""

    def __init__(self, problems: Sequence[str]) -> None:
        super().__init__("; ".join(problems))
        self.problems = tuple(problems)


@final
@dataclass(frozen=True, slots=True)
class RecordedInputs:
    """The engine inputs rebuilt from the retained bytes, and how many objects were resolved."""

    daily: DailyInputs
    resolved_inputs: int


@final
@dataclass(frozen=True, slots=True)
class ReplayOutcome:
    status: ReplayStatus
    record: RunRecord
    result: EvaluationResult | None
    result_hash: str | None
    problems: tuple[str, ...]
    resolved_inputs: int
    code_revision_matches: bool | None
    dependency_lock_matches: bool | None
    # the resolved inputs whenever resolution succeeded, for the report's per-instrument raw
    # inputs (issue #5, owner decision 9); never part of the compared result
    inputs: RecordedInputs | None


def _dataset_identity_problem(record: RunRecord, run: RunIdentity) -> str | None:
    """The run identity must name the record's dataset manifest: the hash enters the snapshot."""
    if run.dataset_manifest_hash == record.dataset_manifest.manifest_hash:
        return None
    return (
        f"the run identity names the dataset manifest {run.dataset_manifest_hash}, the record "
        f"{record.dataset_manifest.manifest_hash}"
    )


def compatibility_problems(
    record: RunRecord, setup: SetupDefinition, *, run: RunIdentity
) -> tuple[str, ...]:
    """Why this checkout cannot replay the record as an original run, if it cannot."""
    manifest = record.manifest
    problems: list[str] = []
    dataset_problem = _dataset_identity_problem(record, run)
    if dataset_problem is not None:
        problems.append(dataset_problem)
    if manifest.run_mode is not RunMode.ORIGINAL:
        problems.append(f"run_mode {int(manifest.run_mode)} is not the original run mode 1")
    if manifest.numeric_policy_version != NUMERIC_POLICY_VERSION:
        problems.append(
            f"numeric_policy_version {manifest.numeric_policy_version!r} is not "
            f"{NUMERIC_POLICY_VERSION!r}"
        )
    if manifest.time_policy_version != TIME_POLICY_VERSION:
        problems.append(
            f"time_policy_version {manifest.time_policy_version!r} is not {TIME_POLICY_VERSION!r}"
        )
    produced = output_contract_version(setup)
    if manifest.canonical_output_contract_version != produced:
        problems.append(
            f"canonical_output_contract_version "
            f"{manifest.canonical_output_contract_version!r} is not {produced!r}, the version "
            "the loaded setup produces"
        )
    if (setup.setup_id, setup.setup_version) != (manifest.setup_id, manifest.setup_version):
        problems.append(
            f"the loaded setup is {setup.setup_id}/{setup.setup_version}, the record names "
            f"{manifest.setup_id}/{manifest.setup_version}"
        )
    if setup.definition_hash != manifest.setup_definition_hash:
        problems.append(
            f"setup_definition_hash {manifest.setup_definition_hash} is not the loaded setup's "
            f"{setup.definition_hash}"
        )
    return tuple(problems)


def resolve_recorded_inputs(
    record: RunRecord, *, read_object: Callable[[str], bytes]
) -> RecordedInputs:
    """Read every retained object by content hash and parse it; raises `EvidenceError`."""
    configuration = record.configuration
    calendar_key = (CALENDAR, CALENDAR, configuration.calendar_hash)
    wanted: list[tuple[str, str, str]] = [
        (item.input_kind, item.input_ref, item.content_hash)
        for item in record.dataset_manifest.inputs
    ]
    wanted.append(calendar_key)
    actions_key: tuple[str, str, str] | None = None
    if configuration.corporate_actions_hash is not None:
        actions_key = (CORPORATE_ACTIONS, CORPORATE_ACTIONS, configuration.corporate_actions_hash)
        wanted.append(actions_key)
    # one object per (kind, ref, hash): two revisions under one ref are two objects
    payloads: dict[tuple[str, str, str], bytes] = {}
    problems: list[str] = []
    for key in wanted:
        kind, ref, content_hash = key
        try:
            payloads[key] = read_object(content_hash)
        except _READ_ERRORS as error:
            problems.append(f"{kind} {ref} ({content_hash}): {error}")
    if problems:
        raise EvidenceError(problems)

    instruments: list[Instrument] = []
    memberships: list[SectorMembership] = []
    # None until the record lists the kind: no index-membership source, never an empty one (#40)
    index_memberships: list[IndexMembership] | None = None
    bars: list[BarRevision] = []
    for item in record.dataset_manifest.inputs:
        data = payloads[(item.input_kind, item.input_ref, item.content_hash)]
        try:
            match item.input_kind:
                case InputKind.INSTRUMENT_FILE:
                    instruments.extend(parse_instrument_file(data))
                case InputKind.SECTOR_MEMBERSHIP_FILE:
                    memberships.extend(parse_sector_membership_file(data))
                case InputKind.INDEX_MEMBERSHIP_FILE:
                    if index_memberships is None:
                        index_memberships = []
                    index_memberships.extend(parse_index_membership_file(data))
                case InputKind.BAR_FILE:
                    bars.extend(
                        parse_bar_file(
                            data, feed=configuration.feed, raw_object_hash=item.content_hash
                        )
                    )
                case InputKind.IDENTIFIER_HISTORY_FILE | InputKind.NOTE | InputKind.CLAIM:
                    # retained and resolved for the evidence to be complete, never engine inputs
                    pass
                case _:
                    assert_never(item.input_kind)
        except _PARSE_ERRORS as error:
            problems.append(f"{item.input_kind} {item.input_ref}: {error}")
    sessions: tuple[SessionWindow, ...] = ()
    calendar_what = f"{CALENDAR} ({configuration.calendar_hash})"
    # the release is checked apart from the calendar, so a calendar that does not parse cannot
    # hide it; the sessions are derived only when both recorded versions are available
    unavailable = _unavailable_tzdata(record)
    try:
        calendar = calendar_from_document(parse_calendar_json(payloads[calendar_key]))
    except (*_PARSE_ERRORS, ValueError, RecursionError) as error:
        unavailable.append(f"{calendar_what}: {error}")
    else:
        if calendar.calendar_version != record.manifest.calendar_version:
            unavailable.append(
                f"{CALENDAR}: the retained calendar is {calendar.calendar_version!r}, the record "
                f"names {record.manifest.calendar_version!r}"
            )
        if not unavailable:
            dataset = record.dataset_manifest
            try:
                sessions = session_windows(calendar, dataset.coverage_start, dataset.coverage_end)
            except _PARSE_ERRORS as error:
                unavailable.append(f"{calendar_what}: {error}")
    problems.extend(unavailable)
    actions: tuple[CorporateActionRevision, ...] | None = None
    if actions_key is not None:
        try:
            actions = parse_corporate_actions_file(payloads[actions_key])
        except _PARSE_ERRORS as error:
            problems.append(f"{CORPORATE_ACTIONS}: {error}")
    if problems:
        raise EvidenceError(problems)
    daily = DailyInputs(
        instruments=tuple(instruments),
        sector_memberships=tuple(memberships),
        sector_proxies=dict(configuration.sector_proxies),
        benchmark_instrument_id=configuration.benchmark_instrument_id,
        sessions=sessions,
        bars=tuple(bars),
        corporate_actions=actions,
        feed=configuration.feed,
        index_instrument_id=configuration.index_instrument_id,
        volatility_instrument_id=configuration.volatility_instrument_id,
        index_memberships=None if index_memberships is None else tuple(index_memberships),
    )
    return RecordedInputs(daily=daily, resolved_inputs=len(payloads))


def _unavailable_tzdata(record: RunRecord) -> list[str]:
    """The recorded tzdata release when this checkout cannot supply it, naming both values."""
    recorded = record.manifest.tzdata_version
    try:
        installed = tzdata_version()
    except TimePolicyError as error:
        return [f"tzdata: the record names release {recorded!r}; {error}"]
    if installed != recorded:
        return [
            f"tzdata: the record names release {recorded!r}, this checkout ships {installed!r}; "
            "the recorded time-zone data is unavailable"
        ]
    return []


def evaluate_recorded_inputs(
    inputs: RecordedInputs, record: RunRecord, *, setup: SetupDefinition, run: RunIdentity
) -> EvaluationResult:
    """Run the engine the original run used at the recorded cutoffs; the original run itself
    uses this function too, so a replay repeats the same calls."""
    dataset_problem = _dataset_identity_problem(record, run)
    if dataset_problem is not None:
        raise ContractError(dataset_problem)
    configuration = record.configuration
    snapshot = evaluate_daily(inputs.daily, setup, as_of=configuration.snapshot_as_of, run=run)
    reclaim = None
    if configuration.reclaim is not None:
        reclaim = evaluate_reclaim(
            ReclaimInputs(
                snapshot=snapshot,
                sessions=inputs.daily.sessions,
                bars=inputs.daily.bars,
                corporate_actions=inputs.daily.corporate_actions,
                feed=configuration.feed,
                price_basis=configuration.reclaim.price_basis,
            ),
            as_of=record.manifest.as_of,
            run=run,
        )
    return EvaluationResult(snapshot=snapshot, reclaim=reclaim)


@final
@dataclass(frozen=True, slots=True)
class AttachedRun:
    """A finished record with the result and the setup it was checked against: what
    `attach_result` returns and `persist_run` stores; never serialised. The result hash is the
    record's."""

    record: RunRecord
    result: EvaluationResult
    setup: SetupDefinition


def attach_result(
    record: RunRecord, result: EvaluationResult, setup: SetupDefinition, *, finished_at: datetime
) -> AttachedRun:
    """Attach a result to the draft record it was evaluated under and finish the record.

    The record, the result and the setup must describe one run, refused before any storage
    (review finding A1-1 of #5): one run id, the record's setup and dataset, the output
    contract its result carries (#39), its daily cutoff, a stage-6 part exactly when the record
    names one (#30) at its stage-6 cutoff, and this result's hash when the record already names
    one. Each mismatch is a `ContractError`. The record is then finished through
    `make_run_record` with the result hash and `finished_at` in UTC, so a finish before the
    start is a `RecordError`; a naive `finished_at` is a `TimePolicyError` (utc-v1), raised
    before the record is built.
    """
    run_id = record.execution.calculation_run_id
    ids = {result.snapshot.calculation_run_id}
    if result.reclaim is not None:
        ids.add(result.reclaim.calculation_run_id)
    if ids != {run_id}:
        raise ContractError(
            f"the record names run {run_id}, the result was evaluated as {sorted(ids)}"
        )
    manifest = record.manifest
    if (setup.setup_id, setup.setup_version, setup.definition_hash) != (
        manifest.setup_id,
        manifest.setup_version,
        manifest.setup_definition_hash,
    ):
        raise ContractError(
            f"the setup {setup.setup_id}/{setup.setup_version} ({setup.definition_hash}) is not "
            f"the record's {manifest.setup_id}/{manifest.setup_version} "
            f"({manifest.setup_definition_hash})"
        )
    if result.snapshot.dataset_manifest_hash != manifest.dataset_manifest_hash:
        raise ContractError(
            f"the result was evaluated on the dataset {result.snapshot.dataset_manifest_hash}, "
            f"the record names {manifest.dataset_manifest_hash}"
        )
    snapshot = result.snapshot
    if (snapshot.setup_id, snapshot.setup_version, snapshot.setup_definition_hash) != (
        manifest.setup_id,
        manifest.setup_version,
        manifest.setup_definition_hash,
    ):
        raise ContractError(
            f"the result was evaluated under the setup {snapshot.setup_id}/"
            f"{snapshot.setup_version} ({snapshot.setup_definition_hash}), the record names "
            f"{manifest.setup_id}/{manifest.setup_version} ({manifest.setup_definition_hash})"
        )
    if manifest.canonical_output_contract_version != snapshot.canonical_output_contract_version:
        raise ContractError(
            f"the record names the output contract {manifest.canonical_output_contract_version}, "
            f"the result carries {snapshot.canonical_output_contract_version}"
        )
    daily_cutoff = to_utc_instant(snapshot.as_of)
    snapshot_as_of = to_utc_instant(record.configuration.snapshot_as_of)
    if daily_cutoff != snapshot_as_of:
        raise ContractError(
            f"the result's daily cutoff {canonical_instant_text(daily_cutoff)} is not the "
            f"record's snapshot_as_of {canonical_instant_text(snapshot_as_of)}"
        )
    if record.configuration.reclaim is not None and result.reclaim is None:
        raise ContractError("the record's configuration names a stage-6 run, the result has none")
    if record.configuration.reclaim is None and result.reclaim is not None:
        raise ContractError("the record is daily-only, the result carries a stage-6 evaluation")
    if result.reclaim is not None:
        reclaim_cutoff = to_utc_instant(result.reclaim.as_of)
        if reclaim_cutoff != to_utc_instant(manifest.as_of):
            raise ContractError(
                f"the result's stage-6 cutoff {canonical_instant_text(reclaim_cutoff)} is not "
                f"the record's as_of {canonical_instant_text(manifest.as_of)}"
            )
    result_hash = canonical_result_hash(result)
    if record.result_hash is not None and record.result_hash != result_hash:
        raise ContractError(
            f"the record's result_hash {record.result_hash} is not the result's canonical hash "
            f"{result_hash}"
        )
    finished = make_run_record(
        manifest=manifest,
        execution=replace(record.execution, finished_at=to_utc_instant(finished_at)),
        configuration=record.configuration,
        dataset_manifest=record.dataset_manifest,
        result_hash=result_hash,
    )
    return AttachedRun(record=finished, result=result, setup=setup)


@final
@dataclass(frozen=True, slots=True)
class RunContext:
    """Where a run's execution identity comes from: a clock, a run-id minter, the code.

    The code identity is two plain values, which the CLI reads with git (#47)."""

    clock: Callable[[], datetime]
    mint_run_id: Callable[[], str]
    code_revision: str
    code_revision_dirty: bool
    dependency_lock_hash: str


def record_original_run(
    *,
    configuration: RunConfiguration,
    dataset_manifest: DatasetManifest,
    as_of: datetime,
    setup: SetupDefinition,
    calendar_version: str,
    context: RunContext,
    read_object: Callable[[str], bytes],
) -> tuple[AttachedRun, RecordedInputs]:
    """Record the original run in one call, through the replay's own calls (#47).

    It mints the run id, reads the clock for the start, starts the draft record at `as_of` (the
    stage-6 cutoff when stage 6 runs) with the setup's identity, the output contract the setup
    produces and the installed tzdata release, resolves and evaluates the recorded inputs under
    the run's id, dataset and start, then reads the clock for the finish and attaches the result,
    which `persist_run` stores. It raises what its parts raise: `EvidenceError`, `ContractError`,
    `NumericPolicyError`, `TimePolicyError` and `RecordError`.
    """
    run_id = context.mint_run_id()
    started_at = to_utc_instant(context.clock())
    draft = start_run_record(
        configuration=configuration,
        dataset_manifest=dataset_manifest,
        as_of=as_of,
        setup_id=setup.setup_id,
        setup_version=setup.setup_version,
        setup_definition_hash=setup.definition_hash,
        canonical_output_contract_version=output_contract_version(setup),
        code_revision=context.code_revision,
        code_revision_dirty=context.code_revision_dirty,
        dependency_lock_hash=context.dependency_lock_hash,
        calendar_version=calendar_version,
        tzdata_version=tzdata_version(),
        calculation_run_id=run_id,
        started_at=started_at,
    )
    inputs = resolve_recorded_inputs(draft, read_object=read_object)
    run = RunIdentity(
        calculation_run_id=run_id,
        dataset_manifest_hash=dataset_manifest.manifest_hash,
        created_at=started_at,
    )
    result = evaluate_recorded_inputs(inputs, draft, setup=setup, run=run)
    return attach_result(draft, result, setup, finished_at=context.clock()), inputs


def replay_original_run(
    record: RunRecord,
    *,
    read_object: Callable[[str], bytes],
    setup: SetupDefinition,
    run: RunIdentity,
    current_code_revision: str | None = None,
    current_code_revision_dirty: bool = False,
    current_dependency_lock_hash: str | None = None,
) -> ReplayOutcome:
    """Replay the recorded original run and compare its canonical hash with the recorded one.

    `current_code_revision_dirty` says whether the current checkout has uncommitted changes; a
    dirty tree on either side is never presented as the clean commit, so it matches nothing.
    """
    code_matches = (
        None
        if current_code_revision is None
        else (
            not record.manifest.code_revision_dirty
            and not current_code_revision_dirty
            and current_code_revision == record.manifest.code_revision
        )
    )
    lock_matches = (
        None
        if current_dependency_lock_hash is None
        else current_dependency_lock_hash == record.manifest.dependency_lock_hash
    )

    def outcome(
        status: ReplayStatus,
        *,
        result: EvaluationResult | None = None,
        result_hash: str | None = None,
        problems: Sequence[str] = (),
        inputs: RecordedInputs | None = None,
    ) -> ReplayOutcome:
        return ReplayOutcome(
            status=status,
            record=record,
            result=result,
            result_hash=result_hash,
            problems=tuple(problems),
            resolved_inputs=0 if inputs is None else inputs.resolved_inputs,
            code_revision_matches=code_matches,
            dependency_lock_matches=lock_matches,
            inputs=inputs,
        )

    problems = compatibility_problems(record, setup, run=run)
    if problems:
        return outcome(ReplayStatus.INCOMPATIBLE, problems=problems)
    try:
        inputs = resolve_recorded_inputs(record, read_object=read_object)
    except EvidenceError as error:
        return outcome(ReplayStatus.NON_REPRODUCIBLE, problems=error.problems)
    try:
        result = evaluate_recorded_inputs(inputs, record, setup=setup, run=run)
        # rendering the canonical document applies the same contracts as evaluating
        result_hash = canonical_result_hash(result)
    except (ContractError, NumericPolicyError, TimePolicyError) as error:
        return outcome(
            ReplayStatus.NON_REPRODUCIBLE,
            problems=(f"the evaluation failed: {error}",),
            inputs=inputs,
        )
    if record.result_hash is None:
        status = ReplayStatus.UNVERIFIED
    elif result_hash == record.result_hash:
        status = ReplayStatus.REPRODUCED
    else:
        status = ReplayStatus.DIVERGED
    return outcome(status, result=result, result_hash=result_hash, inputs=inputs)
