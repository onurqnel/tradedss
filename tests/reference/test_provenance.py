"""Independent references for the code and dependency identity a run records (issue #5).

The expected revision is what git itself prints for a throwaway repository under `tmp_path`,
built with an explicit environment so the developer's global configuration, hooks and commit
signing never apply. The lock hashes are the well-known sha256 digests of the empty string and
of `abc` (FIPS 180-2 test vector). Only git is spawned; no test runs a child pytest.
"""

import os
import re
import subprocess
from pathlib import Path

import pytest

from swing.infrastructure.provenance import (
    CodeIdentity,
    ProvenanceError,
    current_code_identity,
    default_repository,
    dependency_lock_hash,
    mint_run_id,
)

ROOT = Path(__file__).resolve().parents[2]
EMPTY_SHA256 = "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
ABC_SHA256 = "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
GIT_ENV = {
    "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
    "HOME": "/nonexistent",
    "GIT_CONFIG_GLOBAL": "/dev/null",
    "GIT_CONFIG_NOSYSTEM": "1",
    "GIT_AUTHOR_NAME": "reference",
    "GIT_AUTHOR_EMAIL": "reference@example.invalid",
    "GIT_COMMITTER_NAME": "reference",
    "GIT_COMMITTER_EMAIL": "reference@example.invalid",
}


def _git(repo: Path, *args: str) -> str:
    completed = subprocess.run(
        ["git", "-C", str(repo), *args],
        env=GIT_ENV,
        capture_output=True,
        text=True,
        timeout=60,
        check=True,
    )
    return completed.stdout


def _repository(root: Path) -> str:
    root.mkdir()
    _git(root, "init", "-q")
    (root / ".gitignore").write_text("ignored.txt\n", encoding="utf-8")
    (root / "tracked.txt").write_text("a\n", encoding="utf-8")
    _git(root, "add", ".")
    _git(root, "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null", "commit", "-qm", "c")
    return _git(root, "rev-parse", "HEAD").strip()


def test_a_clean_checkout_records_its_head_and_an_ignored_file_keeps_it_clean(
    tmp_path: Path,
) -> None:
    head = _repository(tmp_path / "repo")
    assert re.fullmatch(r"[0-9a-f]{40}", head)
    assert current_code_identity(tmp_path / "repo") == CodeIdentity(revision=head, dirty=False)
    (tmp_path / "repo" / "ignored.txt").write_text("x\n", encoding="utf-8")
    assert current_code_identity(tmp_path / "repo") == CodeIdentity(revision=head, dirty=False)


def test_a_modified_or_untracked_file_is_dirty_whatever_the_status_config(tmp_path: Path) -> None:
    root = tmp_path / "repo"
    head = _repository(root)
    _git(root, "config", "status.showUntrackedFiles", "no")
    (root / "untracked.txt").write_text("x\n", encoding="utf-8")
    assert current_code_identity(root) == CodeIdentity(revision=head, dirty=True)
    (root / "untracked.txt").unlink()
    (root / "tracked.txt").write_text("b\n", encoding="utf-8")
    assert current_code_identity(root) == CodeIdentity(revision=head, dirty=True)


def test_a_file_name_git_prints_raw_and_not_utf_8_is_still_dirty(tmp_path: Path) -> None:
    root = tmp_path / "repo"
    head = _repository(root)
    # quotePath=false makes git print the name's bytes as they are: b"caf\xe9.txt" is Latin-1
    _git(root, "config", "core.quotePath", "false")
    descriptor = os.open(os.fsencode(root) + b"/caf\xe9.txt", os.O_WRONLY | os.O_CREAT, 0o644)
    os.close(descriptor)
    assert current_code_identity(root) == CodeIdentity(revision=head, dirty=True)


def test_an_inherited_git_dir_never_redirects_the_identity(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    head = _repository(tmp_path / "repo")
    # identical content, author and second give an identical commit, so the other one differs
    _repository(tmp_path / "other")
    (tmp_path / "other" / "tracked.txt").write_text("other\n", encoding="utf-8")
    _git(tmp_path / "other", "-c", "commit.gpgsign=false", "commit", "-qam", "other")
    other = _git(tmp_path / "other", "rev-parse", "HEAD").strip()
    assert other != head
    monkeypatch.setenv("GIT_DIR", str(tmp_path / "other" / ".git"))
    monkeypatch.setenv("GIT_WORK_TREE", str(tmp_path / "other"))
    assert current_code_identity(tmp_path / "repo").revision == head


def test_no_revision_is_made_up_for_an_empty_repository_or_a_plain_directory(
    tmp_path: Path,
) -> None:
    empty = tmp_path / "empty"
    empty.mkdir()
    _git(empty, "init", "-q")
    with pytest.raises(ProvenanceError, match="revision"):
        current_code_identity(empty)
    plain = tmp_path / "plain"
    plain.mkdir()
    with pytest.raises(ProvenanceError):
        current_code_identity(plain)


def test_the_lock_hash_is_the_sha256_of_the_file_bytes(tmp_path: Path) -> None:
    (tmp_path / "empty.lock").write_bytes(b"")
    (tmp_path / "abc.lock").write_bytes(b"abc")
    assert dependency_lock_hash(tmp_path / "empty.lock") == EMPTY_SHA256
    assert dependency_lock_hash(tmp_path / "abc.lock") == ABC_SHA256
    with pytest.raises(ProvenanceError, match="absent.lock"):
        dependency_lock_hash(tmp_path / "absent.lock")


def test_a_minted_run_id_has_no_colon_and_is_fresh_each_time() -> None:
    first, second = mint_run_id(), mint_run_id()
    assert re.fullmatch(r"run-[0-9a-f]{32}", first)
    assert re.fullmatch(r"run-[0-9a-f]{32}", second)
    assert first != second


def test_the_code_identity_is_read_from_the_package_checkout_not_the_working_directory() -> None:
    assert default_repository() == ROOT
    assert (default_repository() / "uv.lock").is_file()
