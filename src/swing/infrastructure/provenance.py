"""Code and dependency identity of the running code, for the run manifest.

In a git checkout the revision is read with git from the checkout that holds the installed
package, never from the working directory; git gets PATH and HOME alone as its environment, so
neither an exported `GIT_DIR` nor a secret of the running job reaches it. A deployed bundle has
no git: there the identity is the commit and lock hash its deploy baked into `code-identity.json`.
Nothing is made up: no git, no repository, a repository without a commit, an output that is not a
full 40-hex commit or a bundle without a well-formed baked file is a `ProvenanceError`. Run ids
are minted here too; a run id never holds the ':' of the setup-instance join. This is the only
module that spawns a process.
"""

import hashlib
import json
import os
import re
import subprocess
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Final, final

import swing
from swing.replay.original import RunContext

BAKED_IDENTITY: Final = "code-identity.json"
LOCK_FILE: Final = "uv.lock"
_GIT_TIMEOUT_SECONDS: Final = 30
_FULL_COMMIT: Final = re.compile(r"^[0-9a-f]{40}$")
_SHA256_HEX: Final = re.compile(r"^[0-9a-f]{64}$")


class ProvenanceError(Exception):
    """The code or dependency identity of the run cannot be determined; nothing is made up."""


@final
@dataclass(frozen=True, slots=True)
class CodeIdentity:
    """The commit of the checkout and whether its working tree differs from it."""

    revision: str
    dirty: bool


def default_repository() -> Path:
    """The checkout that holds the installed `swing` package (the editable install), or the root
    of a deployed bundle, whose builder installs the package under `<root>/_vendor/swing`."""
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
    # the status is compared as bytes: a file name git prints raw (`core.quotePath=false`) need
    # not be UTF-8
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


def code_identity(repository: Path) -> tuple[CodeIdentity, str]:
    """The identity and lock hash of the code under `repository`: git's HEAD, dirty flag and the
    `uv.lock` hash in a git checkout, so a baked file left there changes nothing; else the commit
    and lock hash the deploy baked into `code-identity.json`, a clean export; else none."""
    if (repository / ".git").exists():
        return current_code_identity(repository), dependency_lock_hash(repository / LOCK_FILE)
    path = repository / BAKED_IDENTITY
    try:
        document = json.loads(path.read_bytes())
    except (OSError, ValueError) as error:
        raise ProvenanceError(
            f"{repository} is no git checkout and {path} cannot be read ({error}); no code "
            "revision is made up"
        ) from None
    if (
        not isinstance(document, dict)
        or set(document) != {"code_revision", "dependency_lock_hash"}
        or not isinstance(document["code_revision"], str)
        or _FULL_COMMIT.fullmatch(document["code_revision"]) is None
        or not isinstance(document["dependency_lock_hash"], str)
        or _SHA256_HEX.fullmatch(document["dependency_lock_hash"]) is None
    ):
        raise ProvenanceError(
            f"{path} must hold exactly a full 40-hex code_revision and a 64-hex "
            "dependency_lock_hash"
        )
    return CodeIdentity(document["code_revision"], dirty=False), document["dependency_lock_hash"]


def run_context() -> RunContext:
    """The real clock and run-id minter with the identity of the running code: the context of
    `swing demo`, `swing replay` and the evening job."""
    identity, lock_hash = code_identity(default_repository())
    return RunContext(
        clock=lambda: datetime.now(UTC),
        mint_run_id=mint_run_id,
        code_revision=identity.revision,
        code_revision_dirty=identity.dirty,
        dependency_lock_hash=lock_hash,
    )


def git_environment() -> dict[str, str]:
    """git's whole environment: PATH, and HOME for the developer's own ignore rules, so the dirty
    state is the one `git status` shows them."""
    environment = {"PATH": os.environ.get("PATH", os.defpath)}
    if os.environ.get("HOME"):
        environment["HOME"] = os.environ["HOME"]
    return environment


def _git(repo_dir: Path, *args: str) -> bytes:
    command = ["git", "-C", str(repo_dir), "--no-optional-locks", *args]
    try:
        completed = subprocess.run(
            command,
            env=git_environment(),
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
