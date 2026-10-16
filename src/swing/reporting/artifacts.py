"""Artifact sets of `swing demo` and `swing replay` (issue #5): names, atomic writes, reading.

A demo set is `run.json` (the `run-record-v3` document), `result.json` (the
`canonical-output-v1` document, `canonical-output-v2` under a setup's `gates` key, #36),
`report.json` (`report-v2`, `report-v3` for a run recorded as `canonical-output-v2`, #41),
`report.html` and `setup.json`
(the exact bytes of the setup file the run froze). A replay set is `replay.json` (`replay-v1`),
`result.json` only when the replay produced a result, `report.json`, `report.html` and
`setup.json`. An output directory holds one set of one kind and nothing else: a symlink, a
file, a directory holding another name or a member that is a symlink is refused before any
database work, so `--output .` can never write into the repository and a replay can never
overwrite the demo set it replays. A set is written into a temporary directory beside the
target and swapped into place, so a stale `result.json` never survives a later run; a refused
run removes that directory and every parent directory the preparation created.

The commands write a set only through `commit_demo_set` and `commit_replay_set` (#49): each
renders its record document and both report files from typed parts and, before anything is
written, refuses result bytes for a record naming no result, none for one naming a result, bytes
that do not hash to it, and a `replay.json` that breaks the `replay-v1` rule `read_side` enforces;
`required_names` states which members a complete set holds.

`read_side` reads one side for `swing verify`: the record the set holds decides how
(`run.json` through `load_run_record`, `replay.json` through its own layout), the result must be
canonical JSON whose sha256 is the recorded hash, and every decoding fault, a text that is not
valid Unicode included, is an `ArtifactError` naming the file, never a traceback. No clock,
network or database.
"""

import contextlib
import hashlib
import json
import os
import re
import shutil
import tempfile
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Final, final

from swing.calculation.contracts import CanonicalValue, canonical_json_bytes
from swing.calculation.timebase import canonical_instant_text
from swing.replay.original import ReplayOutcome, ReplayStatus
from swing.replay.record import RecordError, RunRecord, load_run_record, run_record_document
from swing.reporting.model import ReplayExecution, Report
from swing.reporting.render import report_html_bytes, report_json_bytes

RUN_RECORD: Final = "run.json"
REPLAY_RECORD: Final = "replay.json"
RESULT: Final = "result.json"
REPORT_JSON: Final = "report.json"
REPORT_HTML: Final = "report.html"
SETUP_COPY: Final = "setup.json"
DEMO_FILES: Final = (RUN_RECORD, RESULT, REPORT_JSON, REPORT_HTML, SETUP_COPY)
REPLAY_FILES: Final = (REPLAY_RECORD, RESULT, REPORT_JSON, REPORT_HTML, SETUP_COPY)
REPLAY_VERSION: Final = "replay-v1"
_REPLAY_KEYS: Final = frozenset(
    {
        "replay_version",
        "status",
        "problems",
        "recorded",
        "replay",
        "result_hash",
        "resolved_inputs",
        "code_revision_matches",
        "dependency_lock_matches",
    }
)
_SHA256_HEX: Final = re.compile(r"^[0-9a-f]{64}$")
# replay_original_run gives these statuses a result and non_reproducible and incompatible none;
# a reproduced result is the recorded one
_STATUSES_WITH_RESULT: Final = frozenset(
    {ReplayStatus.REPRODUCED.value, ReplayStatus.DIVERGED.value, ReplayStatus.UNVERIFIED.value}
)


class ArtifactError(Exception):
    """An artifact set cannot be written or read as its contract requires."""


class ArtifactKind(StrEnum):
    DEMO = "demo"
    REPLAY = "replay"


def artifact_names(kind: ArtifactKind) -> frozenset[str]:
    return frozenset(DEMO_FILES if kind is ArtifactKind.DEMO else REPLAY_FILES)


def required_names(kind: ArtifactKind) -> frozenset[str]:
    """The members a complete set of the kind holds: every demo member, and every replay member
    but `result.json`, which a replay set holds exactly when the replay produced a result."""
    names = artifact_names(kind)
    return names if kind is ArtifactKind.DEMO else names - {RESULT}


@final
@dataclass(frozen=True, slots=True)
class StagedOutput:
    """A checked output target, the empty temporary directory beside it and the parent
    directories created for it (deepest last)."""

    target: Path
    staging: Path
    kind: ArtifactKind
    created_parents: tuple[Path, ...]


def check_output(target: Path, kind: ArtifactKind) -> None:
    """Refuse an output that is not absent or a real directory holding only this kind's set."""
    if target.name in ("", ".", ".."):
        raise ArtifactError(f"the output {target} must name a directory of its own")
    if target.is_symlink():
        raise ArtifactError(
            f"the output {target} is a symlink; artifacts are written into a real directory only"
        )
    if not target.exists():
        return
    if not target.is_dir():
        raise ArtifactError(f"the output {target} is not a directory")
    allowed = artifact_names(kind)
    names = sorted(path.name for path in target.iterdir())
    foreign = [name for name in names if name not in allowed]
    if foreign:
        raise ArtifactError(
            f"the output {target} holds {', '.join(foreign)}, which is not part of a {kind.value} "
            "artifact set; name an absent or empty directory"
        )
    linked = [
        name for name in names if (target / name).is_symlink() or not (target / name).is_file()
    ]
    if linked:
        raise ArtifactError(
            f"the output {target} holds {', '.join(linked)} as a symlink or a non-file"
        )


def prepare_output(target: Path, kind: ArtifactKind) -> StagedOutput:
    """Check the target and create the temporary directory beside it and any missing parent;
    nothing else is written, and `discard_output` removes what this created."""
    check_output(target, kind)
    missing: list[Path] = []
    parent = target.parent
    while not parent.exists() and parent != parent.parent:
        missing.append(parent)
        parent = parent.parent
    created: list[Path] = []
    try:
        for directory in reversed(missing):
            try:
                directory.mkdir()
            except FileExistsError:
                continue  # made by someone else meanwhile: not ours to remove
            created.append(directory)
        staging = Path(
            tempfile.mkdtemp(prefix=f".{target.name}.", suffix=".tmp", dir=target.parent)
        )
    except OSError as error:
        _remove_empty(created)
        raise ArtifactError(f"cannot prepare the output {target}: {error}") from None
    return StagedOutput(target=target, staging=staging, kind=kind, created_parents=tuple(created))


def commit_output(staged: StagedOutput, files: Mapping[str, bytes]) -> None:
    """Write the set into the staging directory, then swap it into place as a whole.

    A previous set is moved aside and moved back when the swap fails; when moving it back fails
    too, the error names where it lies. Removing it after the swap never fails a written set.
    """
    target = staged.target
    try:
        foreign = sorted(set(files) - artifact_names(staged.kind))
        if foreign:
            raise ArtifactError(
                f"{', '.join(foreign)} is not a file of a {staged.kind.value} artifact set"
            )
        for name in sorted(files):
            with open(staged.staging / name, "xb") as handle:
                handle.write(files[name])
                handle.flush()
                os.fsync(handle.fileno())
        check_output(target, staged.kind)
        if not target.exists():
            os.rename(staged.staging, target)
            return
        aside = Path(tempfile.mkdtemp(prefix=f".{target.name}.", suffix=".old", dir=target.parent))
        try:
            os.rename(target, aside / "set")
        except OSError:
            with contextlib.suppress(OSError):
                os.rmdir(aside)
            raise
        try:
            os.rename(staged.staging, target)
        except OSError as error:
            try:
                os.rename(aside / "set", target)
            except OSError as restore_error:
                raise ArtifactError(
                    f"cannot write the artifacts to {target}: {error}; the previous set could "
                    f"not be moved back ({restore_error}) and lies in {aside / 'set'}"
                ) from None
            with contextlib.suppress(OSError):
                os.rmdir(aside)
            raise
        # the new set is in place: a previous set that cannot be removed stays aside
        shutil.rmtree(aside, ignore_errors=True)
    except OSError as error:
        discard_output(staged)
        raise ArtifactError(f"cannot write the artifacts to {target}: {error}") from None
    except BaseException:
        discard_output(staged)
        raise


def discard_output(staged: StagedOutput) -> None:
    """Remove the staging directory, then the parents `prepare_output` created while empty."""
    shutil.rmtree(staged.staging, ignore_errors=True)
    _remove_empty(staged.created_parents)


def _remove_empty(directories: Sequence[Path]) -> None:
    """Remove the directories deepest first (listed deepest last) while each is empty; the first
    one that holds anything is kept, and so is every ancestor of it."""
    for directory in reversed(directories):
        try:
            os.rmdir(directory)
        except OSError:
            return


def replay_record_document(
    outcome: ReplayOutcome, execution: ReplayExecution
) -> dict[str, CanonicalValue]:
    """The `replay-v1` document: the status, the problems and both execution identities."""
    record = outcome.record
    return {
        "replay_version": REPLAY_VERSION,
        "status": outcome.status.value,
        "problems": list(outcome.problems),
        "recorded": {
            "calculation_run_id": record.execution.calculation_run_id,
            "run_manifest_hash": record.manifest.manifest_hash,
            "result_hash": record.result_hash,
        },
        "replay": {
            "calculation_run_id": execution.calculation_run_id,
            "started_at": canonical_instant_text(execution.started_at),
            "finished_at": canonical_instant_text(execution.finished_at),
            "code_revision": execution.code_revision,
            "code_revision_dirty": execution.code_revision_dirty,
            "dependency_lock_hash": execution.dependency_lock_hash,
        },
        "result_hash": outcome.result_hash,
        "resolved_inputs": outcome.resolved_inputs,
        "code_revision_matches": outcome.code_revision_matches,
        "dependency_lock_matches": outcome.dependency_lock_matches,
    }


def commit_demo_set(
    staged: StagedOutput, *, record: RunRecord, result: bytes, report: Report, setup: bytes
) -> None:
    """Write a demo set from its parts (#49): `run.json` rendered from the finished record, the
    canonical result bytes, both report files rendered from the one report, the setup bytes."""
    try:
        if record.result_hash is None:
            raise ArtifactError(
                f"run {record.execution.calculation_run_id} records no result hash; an original "
                "run records one"
            )
        result_member = _result_member(result, record.result_hash)
        files = {
            RUN_RECORD: canonical_json_bytes(run_record_document(record)),
            REPORT_JSON: report_json_bytes(report),
            REPORT_HTML: report_html_bytes(report),
            SETUP_COPY: setup,
        } | result_member
    except BaseException:
        discard_output(staged)
        raise
    commit_output(staged, files)


def commit_replay_set(
    staged: StagedOutput,
    *,
    outcome: ReplayOutcome,
    execution: ReplayExecution,
    result: bytes | None,
    report: Report,
    setup: bytes,
) -> None:
    """Write a replay set from its parts (#49): `replay.json` rendered from the outcome and the
    replay's execution and checked against the `replay-v1` rule `read_side` enforces, `result.json`
    exactly when the outcome names a result, both report files rendered from the one report, the
    setup bytes."""
    try:
        result_member = _result_member(result, outcome.result_hash)
        document = replay_record_document(outcome, execution)
        _replay_fields(document, Path(REPLAY_RECORD))
        files = {
            REPLAY_RECORD: canonical_json_bytes(document),
            REPORT_JSON: report_json_bytes(report),
            REPORT_HTML: report_html_bytes(report),
            SETUP_COPY: setup,
        } | result_member
    except BaseException:
        discard_output(staged)
        raise
    commit_output(staged, files)


def _result_member(result: bytes | None, result_hash: str | None) -> dict[str, bytes]:
    """`result.json` exactly when the record names a result, holding bytes that hash to it."""
    if result_hash is None:
        if result is not None:
            raise ArtifactError(f"the record names no result, yet {RESULT} bytes were given")
        return {}
    if result is None:
        raise ArtifactError(
            f"the record names the result {result_hash}, yet no {RESULT} bytes were given"
        )
    actual = hashlib.sha256(result).hexdigest()
    if actual != result_hash:
        raise ArtifactError(f"{RESULT} hashes to {actual}; the record names {result_hash}")
    return {RESULT: result}


@final
@dataclass(frozen=True, slots=True)
class ResultSide:
    """One side of `swing verify`: what the set records and, when it has one, its result."""

    directory: Path
    kind: ArtifactKind
    label: str
    status: str
    problems: tuple[str, ...]
    result_hash: str | None
    document: dict[str, CanonicalValue] | None


def read_side(directory: Path) -> ResultSide:
    if not directory.is_dir():
        raise ArtifactError(f"{directory} is absent or not a directory; verify reads artifact sets")
    has_run = (directory / RUN_RECORD).is_file()
    has_replay = (directory / REPLAY_RECORD).is_file()
    if has_run and has_replay:
        raise ArtifactError(f"{directory} holds both {RUN_RECORD} and {REPLAY_RECORD}")
    if has_run:
        try:
            record = load_run_record(directory / RUN_RECORD)
        except RecordError as error:
            raise ArtifactError(str(error)) from None
        if record.result_hash is None:
            raise ArtifactError(
                f"{directory / RUN_RECORD} records no result hash; an original run records one"
            )
        document = _read_result(directory / RESULT, record.result_hash)
        return ResultSide(
            directory=directory,
            kind=ArtifactKind.DEMO,
            label=f"run {record.execution.calculation_run_id} ({directory})",
            status="recorded",
            problems=(),
            result_hash=record.result_hash,
            document=document,
        )
    if not has_replay:
        raise ArtifactError(f"{directory} holds neither {RUN_RECORD} nor {REPLAY_RECORD}")
    path = directory / REPLAY_RECORD
    replay = _read_canonical_object(path)
    status, problems, result_hash, label = _replay_fields(replay, path)
    replayed: dict[str, CanonicalValue] | None = None
    if result_hash is None:
        if (directory / RESULT).exists():
            raise ArtifactError(
                f"{directory / RESULT} exists although {path} records no result; the set is stale"
            )
    else:
        replayed = _read_result(directory / RESULT, result_hash)
    return ResultSide(
        directory=directory,
        kind=ArtifactKind.REPLAY,
        label=f"{label} ({directory})",
        status=status,
        problems=problems,
        result_hash=result_hash,
        document=replayed,
    )


def _replay_fields(
    document: Mapping[str, CanonicalValue], path: Path
) -> tuple[str, tuple[str, ...], str | None, str]:
    if set(document) != _REPLAY_KEYS:
        raise ArtifactError(f"{path} has the keys {sorted(document)}, not {sorted(_REPLAY_KEYS)}")
    if document["replay_version"] != REPLAY_VERSION:
        raise ArtifactError(f"{path}: replay_version must be {REPLAY_VERSION!r}")
    status = document["status"]
    if not isinstance(status, str) or status not in {item.value for item in ReplayStatus}:
        raise ArtifactError(f"{path}: status {status!r} is not a replay status")
    problems = document["problems"]
    if not isinstance(problems, list) or not all(isinstance(item, str) for item in problems):
        raise ArtifactError(f"{path}: problems must be a list of texts")
    result_hash = document["result_hash"]
    if result_hash is not None and (
        not isinstance(result_hash, str) or _SHA256_HEX.fullmatch(result_hash) is None
    ):
        raise ArtifactError(f"{path}: result_hash must be null or a sha256 hex digest")
    recorded = document["recorded"]
    replay = document["replay"]
    if not isinstance(recorded, dict) or not isinstance(replay, dict):
        raise ArtifactError(f"{path}: recorded and replay must be objects")
    if status in _STATUSES_WITH_RESULT and result_hash is None:
        raise ArtifactError(f"{path}: status {status} always has a result, yet result_hash is null")
    if status not in _STATUSES_WITH_RESULT and result_hash is not None:
        raise ArtifactError(
            f"{path}: status {status} never has a result, yet result_hash names {result_hash}"
        )
    recorded_hash = recorded.get("result_hash")
    if status == ReplayStatus.REPRODUCED.value and result_hash != recorded_hash:
        raise ArtifactError(
            f"{path}: a reproduced replay's result_hash {result_hash} is not the recorded "
            f"result_hash {recorded_hash!r}"
        )
    if status == ReplayStatus.DIVERGED.value and (
        recorded_hash is None or result_hash == recorded_hash
    ):
        raise ArtifactError(
            f"{path}: a diverged replay's result_hash {result_hash} must differ from a recorded "
            f"result_hash, and the record names {recorded_hash!r}"
        )
    if status == ReplayStatus.UNVERIFIED.value and recorded_hash is not None:
        raise ArtifactError(
            f"{path}: an unverified replay's record names the result_hash {recorded_hash!r}; "
            "a replay is unverified only when the record names none"
        )
    recorded_run = recorded.get("calculation_run_id")
    replay_run = replay.get("calculation_run_id")
    if not isinstance(recorded_run, str) or not isinstance(replay_run, str):
        raise ArtifactError(f"{path}: both execution identities must name their run")
    texts = tuple(item for item in problems if isinstance(item, str))
    return status, texts, result_hash, f"replay {replay_run} of run {recorded_run}"


def _read_result(path: Path, expected_hash: str) -> dict[str, CanonicalValue]:
    if not path.is_file():
        raise ArtifactError(f"{path} is missing; the record names the result {expected_hash}")
    document = _read_canonical_object(path)
    actual = hashlib.sha256(path.read_bytes()).hexdigest()
    if actual != expected_hash:
        raise ArtifactError(f"{path} hashes to {actual}; the record names {expected_hash}")
    return document


def _read_canonical_object(path: Path) -> dict[str, CanonicalValue]:
    """A JSON object in the #1 canonical byte form, with integers only; refused otherwise."""
    try:
        data = path.read_bytes()
    except OSError as error:
        raise ArtifactError(f"cannot read {path}: {error}") from None
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as error:
        raise ArtifactError(f"{path} is not UTF-8: {error}") from None
    try:
        value = json.loads(text, parse_float=_refuse_number, parse_constant=_refuse_number)
        document = _canonical_value(value)
    except RecursionError:
        raise ArtifactError(f"{path} is nested too deeply to be an artifact") from None
    except ValueError as error:
        raise ArtifactError(f"{path} is not a canonical JSON document: {error}") from None
    if not isinstance(document, dict):
        raise ArtifactError(f"{path} must hold a JSON object")
    if canonical_json_bytes(document) != data:
        raise ArtifactError(
            f"{path} is not in the canonical form (sorted keys, no whitespace, ASCII escapes)"
        )
    return document


def _refuse_number(text: str) -> object:
    raise ValueError(f"{text} is not an integer; a canonical document holds no other number")


def _canonical_value(value: object) -> CanonicalValue:
    if isinstance(value, str):
        return _unicode_text(value)
    if value is None or isinstance(value, bool | int):
        return value
    if isinstance(value, list):
        return [_canonical_value(item) for item in value]
    if isinstance(value, dict):
        converted: dict[str, CanonicalValue] = {}
        for key, item in value.items():
            if not isinstance(key, str):
                raise ValueError("an object key must be text")
            converted[_unicode_text(key)] = _canonical_value(item)
        return converted
    raise ValueError(f"{type(value).__name__} is not a canonical value")


def _unicode_text(text: str) -> str:
    # a lone surrogate escape such as \ud800 decodes as JSON and survives the canonical byte
    # form, but printing or encoding it later raises UnicodeEncodeError (measured 2026-09-14);
    # the message never quotes the text, so it prints
    try:
        text.encode("utf-8")
    except UnicodeEncodeError:
        raise ValueError(
            "it holds a text that is not valid Unicode (a lone surrogate escape)"
        ) from None
    return text
