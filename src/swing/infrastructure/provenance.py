"""Code and dependency identity of the running checkout, for the run manifest (issue #5).

The #1 manifest records `code_revision` (a full commit), `code_revision_dirty` and
`dependency_lock_hash`, and #1 left their producers to #5. The revision is read with git from
the checkout that holds the installed package, never from the working directory, and every
inherited `GIT_*` variable is removed from the child's environment, so an exported `GIT_DIR`
or `GIT_WORK_TREE` cannot name another repository. Nothing is made up: no git, no repository,
a repository without a commit, or an output that is not a full 40-hex commit is a
`ProvenanceError`. git's output is read as bytes, so a file name it prints raw (the
`core.quotePath=false` of a repository or of the user's configuration) cannot break the
dirty check. Run ids are minted here too, as `run-` plus a uuid4 hex, so a run id never
holds the ':' of the setup-instance join. This is the only module that spawns a process.
"""

import hashlib
import os
import re
import subprocess
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Final, final

import swing

_GIT_TIMEOUT_SECONDS: Final = 30
_FULL_COMMIT: Final = re.compile(r"^[0-9a-f]{40}$")


class ProvenanceError(Exception):
    """The code or dependency identity of the run cannot be determined; nothing is made up."""


@final
@dataclass(frozen=True, slots=True)
class CodeIdentity:
    """The commit of the checkout and whether its working tree differs from it."""

    revision: str
    dirty: bool


def default_repository() -> Path:
    """The checkout that holds the installed `swing` package (the editable install)."""
    return Path(swing.__file__).resolve().parents[2]


def current_code_identity(repo_dir: Path) -> CodeIdentity:
    """HEAD as a full commit, dirty when git reports any tracked change or untracked file.

    Ignored files do not count; the untracked-file and submodule modes are pinned so a
    repository's own `status.*` configuration cannot hide a change.
    """
    output = _git(repo_dir, "rev-parse", "--verify", "HEAD")
    try:
        revision = output.decode("ascii").strip()
    except UnicodeDecodeError:
        raise ProvenanceError(
            f"git names HEAD of {repo_dir} as {output!r}, which is not ASCII; a run records a "
            "full 40-hex commit revision and none is made up"
        ) from None
    if _FULL_COMMIT.fullmatch(revision) is None:
        raise ProvenanceError(
            f"git names HEAD of {repo_dir} as {revision!r}; a run records a full 40-hex commit "
            "revision and none is made up"
        )
    # the status is compared as bytes: a file name git prints raw need not be UTF-8
    status = _git(
        repo_dir, "status", "--porcelain", "--untracked-files=normal", "--ignore-submodules=none"
    )
    return CodeIdentity(revision=revision, dirty=status != b"")


def dependency_lock_hash(path: Path) -> str:
    """The sha256 of the lock file's bytes (`uv.lock`)."""
    try:
        data = path.read_bytes()
    except OSError as error:
        raise ProvenanceError(
            f"cannot read the dependency lock {path}: {error.strerror or error}"
        ) from None
    return hashlib.sha256(data).hexdigest()


def mint_run_id() -> str:
    """A fresh calculation run id: `run-` and 32 hex digits, never a ':'."""
    return f"run-{uuid.uuid4().hex}"


def _git(repo_dir: Path, *args: str) -> bytes:
    environment = {name: value for name, value in os.environ.items() if not name.startswith("GIT_")}
    command = ["git", "-C", str(repo_dir), "--no-optional-locks", *args]
    try:
        completed = subprocess.run(
            command,
            env=environment,
            capture_output=True,
            text=False,
            timeout=_GIT_TIMEOUT_SECONDS,
            check=False,
        )
    except FileNotFoundError:
        raise ProvenanceError(
            "git is not installed, so the code revision of the run cannot be determined"
        ) from None
    except subprocess.TimeoutExpired:
        raise ProvenanceError(
            f"git {args[0]} did not finish within {_GIT_TIMEOUT_SECONDS} s in {repo_dir}"
        ) from None
    except OSError as error:
        raise ProvenanceError(f"git {args[0]} could not run in {repo_dir}: {error}") from None
    if completed.returncode != 0:
        lines = completed.stderr.decode("utf-8", errors="replace").strip().splitlines()
        detail = lines[-1] if lines else f"exit status {completed.returncode}"
        raise ProvenanceError(
            f"git {args[0]} failed in {repo_dir} ({detail}); no code revision is made up"
        )
    return completed.stdout
