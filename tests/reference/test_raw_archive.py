"""Independent references for the content-addressed raw archive.

Expected hashes are `sha256sum` values of the literal bytes (worklog 2026-09-10, issue #2);
the archive under test never produced an expected value.
"""

from pathlib import Path

import pytest

from swing.infrastructure.archive import RawArchive, RawArchiveError, StoredObject

ABC_HASH = "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
EMPTY_HASH = "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
OTHER_HASH = "d9298a10d1b0735837dc4bd85dac641b0f3cef27a47e5d53a54f2f3f5b2fcffa"  # b"other"


def test_store_places_the_bytes_under_their_sha256(tmp_path: Path) -> None:
    archive = RawArchive(tmp_path / "raw")
    stored = archive.store(b"abc")
    assert stored == StoredObject(
        content_hash=ABC_HASH, path=tmp_path / "raw" / "ba" / ABC_HASH, created=True
    )
    assert stored.path.read_bytes() == b"abc"
    assert archive.path_for(ABC_HASH) == stored.path
    # The temporary file used for the atomic write is gone.
    assert sorted(entry.name for entry in stored.path.parent.iterdir()) == [ABC_HASH]


def test_identical_bytes_are_neither_rewritten_nor_duplicated(tmp_path: Path) -> None:
    archive = RawArchive(tmp_path)
    first = archive.store(b"abc")
    before = first.path.stat()
    second = archive.store(b"abc")
    assert second.created is False
    assert second.path == first.path
    assert second.content_hash == ABC_HASH
    after = first.path.stat()
    assert (after.st_ino, after.st_mtime_ns, after.st_size) == (
        before.st_ino,
        before.st_mtime_ns,
        before.st_size,
    )
    assert sorted(entry.name for entry in first.path.parent.iterdir()) == [ABC_HASH]


def test_a_tampered_object_is_reported_and_never_replaced(tmp_path: Path) -> None:
    archive = RawArchive(tmp_path)
    stored = archive.store(b"abc")
    stored.path.write_bytes(b"abd")
    with pytest.raises(RawArchiveError, match=ABC_HASH):
        archive.store(b"abc")
    with pytest.raises(RawArchiveError, match=ABC_HASH):
        archive.read(ABC_HASH)
    assert stored.path.read_bytes() == b"abd"


def test_read_returns_the_stored_bytes_and_rejects_unknown_hashes(tmp_path: Path) -> None:
    archive = RawArchive(tmp_path)
    assert archive.store(b"").content_hash == EMPTY_HASH
    assert archive.read(EMPTY_HASH) == b""
    with pytest.raises(RawArchiveError):
        archive.read("0" * 64)
    with pytest.raises(RawArchiveError):
        archive.read("not-a-hash")
    with pytest.raises(RawArchiveError):
        archive.path_for(ABC_HASH.upper())


def test_the_archive_reports_every_object_it_stored_and_no_other(tmp_path: Path) -> None:
    """Issue #59 (candidate 1): `stored` names each hash this archive stored, once, an object
    another run left in the root included when this run stores its bytes too, and not the other
    objects of the root, so a publish copies what the run needs without walking the root."""
    earlier = RawArchive(tmp_path)
    earlier.store(b"other")
    earlier.store(b"x")
    archive = RawArchive(tmp_path)
    assert archive.stored == frozenset()
    for data in (b"abc", b"abc", b"", b"other"):
        archive.store(data)
    assert archive.stored == {ABC_HASH, EMPTY_HASH, OTHER_HASH}


def test_the_root_is_created_by_the_first_store_not_by_construction(tmp_path: Path) -> None:
    root = tmp_path / "nested" / "raw"
    archive = RawArchive(root)
    assert not root.exists()
    archive.store(b"abc")
    assert (root / "ba" / ABC_HASH).is_file()
