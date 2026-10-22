"""The owner's deploy to Vercel, from a shell that never starts Claude Code.

A dirty checkout is refused. HEAD is exported with `git archive` into a temporary directory, the
commit and the `uv.lock` hash are written there as `code-identity.json`, the export's
`pyproject.toml` loses `[tool.uv] required-version` (Vercel's builder runs another uv; the lock is
unchanged), and `vercel deploy --prod` runs in the export: never in the checkout, whose ignored
`.env` and `.local/` the CLI would upload. That deploys the evening job; with --web the export is
HEAD's `web/` tree, so the site's project reads `web/vercel.json`, beside the API's function
`api/index.py` and the Python project Vercel installs for it, its uv pin dropped too; it gets
none of the job's function, cron or files. --web is refused with any project but `tradedss`, and
`tradedss` without --web. The token is read by the CLI from VERCEL_TOKEN in this process's
environment, never passed as an argument.

Usage: VERCEL_TOKEN=… uv run --frozen --offline python scripts/deploy_vercel.py [--web] PROJECT
"""

import argparse
import io
import json
import os
import re
import subprocess
import sys
import tarfile
import tempfile
import tomllib
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Final

from swing.infrastructure.provenance import (
    BAKED_IDENTITY,
    LOCK_FILE,
    ProvenanceError,
    code_identity,
    dependency_lock_hash,
    git_environment,
)

ROOT: Final = Path(__file__).resolve().parents[1]
TOKEN_VARIABLE: Final = "VERCEL_TOKEN"
SITE_PROJECT: Final = "tradedss"
# the API's function and what Vercel's uv needs to install the package it imports
SITE_PYTHON: Final = ("api", "src", "pyproject.toml", LOCK_FILE, "README.md", ".python-version")
_UV_PIN: Final = re.compile(r'^\[tool\.uv\]\nrequired-version = "[^"\n]*"\n(?=\n|\Z)', re.MULTILINE)


class DeployError(Exception):
    """The checkout cannot be deployed as it is; nothing was exported or sent."""


def main(
    argv: Sequence[str] | None = None,
    *,
    environ: Mapping[str, str] = os.environ,
    repository: Path = ROOT,
) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("project", help="the project's name on Vercel")
    parser.add_argument("--web", action="store_true", help="deploy the public site in web/")
    arguments = parser.parse_args(argv)
    if arguments.web != (arguments.project == SITE_PROJECT):
        print(
            f"deploy_vercel: --web goes with {SITE_PROJECT} alone, and {SITE_PROJECT} with --web",
            file=sys.stderr,
        )
        return 2
    if not environ.get(TOKEN_VARIABLE):
        print(f"deploy_vercel: set {TOKEN_VARIABLE} for this command", file=sys.stderr)
        return 2
    try:
        return deploy(arguments.project, repository=repository, environ=environ, web=arguments.web)
    except (DeployError, ProvenanceError, OSError, subprocess.CalledProcessError) as error:
        print(f"deploy_vercel: {error}; nothing was deployed", file=sys.stderr)
        return 1


def deploy(project: str, *, repository: Path, environ: Mapping[str, str], web: bool = False) -> int:
    """Export HEAD (the job's, or `web/`'s tree), deploy the export; the CLI's exit status."""
    with tempfile.TemporaryDirectory(prefix="swing-deploy-") as work:
        bundle = Path(work) / "bundle"
        export(repository, bundle, web=web)
        command = ["vercel", "deploy", "--prod", "--non-interactive", "--project", project]
        return subprocess.run(command, cwd=bundle, env=dict(environ), check=False).returncode


def export(repository: Path, target: Path, *, web: bool = False) -> None:
    """HEAD of a clean checkout under `target`, its identity baked and the uv pin dropped; with
    `web`, HEAD's `web/` tree and `SITE_PYTHON` beside it, the uv pin dropped, no identity."""
    identity, _ = code_identity(repository)
    if identity.dirty:
        raise DeployError(f"{repository} is dirty: commit or stash first, a deploy is one commit")
    target.mkdir()
    if web:
        _extract(repository, target, "HEAD:web")
        _extract(repository, target, "HEAD", *SITE_PYTHON)
        drop_uv_pin(target / "pyproject.toml")
        return
    _extract(repository, target, "HEAD")
    drop_uv_pin(target / "pyproject.toml")
    baked = {
        "code_revision": identity.revision,
        "dependency_lock_hash": dependency_lock_hash(target / LOCK_FILE),
    }
    (target / BAKED_IDENTITY).write_text(json.dumps(baked, sort_keys=True) + "\n", encoding="utf-8")


def _extract(repository: Path, target: Path, tree: str, *paths: str) -> None:
    """`git archive` of `tree` (only `paths` of it, when given) unpacked under `target`."""
    archive = subprocess.run(
        ["git", "-C", str(repository), "archive", "--format=tar", tree, *paths],
        env=git_environment(),
        capture_output=True,
        check=True,
    ).stdout
    with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
        tar.extractall(target, filter="data")


def drop_uv_pin(path: Path) -> None:
    """Remove `[tool.uv]` from the file when `required-version` is all it holds, else refuse."""
    text = path.read_text(encoding="utf-8")
    kept = _UV_PIN.sub("", text, count=1)
    before, after = tomllib.loads(text), tomllib.loads(kept)
    before.get("tool", {}).pop("uv", None)
    if kept == text or before != after:
        raise DeployError(
            f"{path} must hold [tool.uv] with required-version alone, which the export drops"
        )
    path.write_text(kept, encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
