"""Independent references for the evening-set store: a set validated from its member bytes and
bound by the set manifest the store's publish writes.

The sets are the four `scripts/make_evening_test_sets.py` writes from `fixtures/leader_reclaim`
with no database. Every hash is taken here with `hashlib` over the bytes on disk, and the set
manifest is written out with the plain `json` module in the canonical form (sorted keys, no
whitespace, ASCII escapes). A published set is bound member by member, and a member that hashes
otherwise is refused by name. The statuses a request is sent again on, the waits before each
repeat and the texts a failed request raises are the decisions record's "Evening-set store" rule,
written out by hand.
"""

import gc
import gzip
import hashlib
import io
import itertools
import json
import re
import threading
import time
import traceback
import urllib.error
import urllib.request
import warnings
from collections.abc import Callable
from dataclasses import dataclass
from http import HTTPStatus
from http.client import BadStatusLine, HTTPException, HTTPResponse, UnknownProtocol
from pathlib import Path
from urllib.parse import unquote, urlsplit

import pytest
from golden_master import LEADER_RECLAIM_RESULT_HASH
from test_evenings_api import NEWER, OLDER, SET_NAMES, _load_script

from swing.infrastructure.archive import RawArchive
from swing.infrastructure.evenings import (
    EveningStore,
    LocalEvenings,
    RefusedEvening,
    ServedEvening,
    list_evenings,
    read_set,
)
from swing.infrastructure.supabase import (
    Published,
    StorageError,
    SupabaseEvenings,
    SupabaseStorage,
    TokenRefused,
    publish_run,
    sign_in,
)
from swing.reporting.artifacts import ArtifactError, bound_members, check_complete_set

MEMBERS = ("report.html", "report.json", "result.json", "run.json", "setup.json")


@pytest.fixture(scope="module")
def sets(tmp_path_factory: pytest.TempPathFactory) -> dict[str, dict[str, bytes]]:
    """The four synthetic sets, each as its members' bytes."""
    root = tmp_path_factory.mktemp("artifacts") / "owner-evening"
    _load_script().write_sets(root)
    return {
        name: {path.name: path.read_bytes() for path in (root / name).iterdir()}
        for name in SET_NAMES
    }


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _canonical(document: object) -> bytes:
    return json.dumps(document, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode(
        "utf-8"
    )


def _bound(members: dict[str, bytes]) -> dict[str, bytes]:
    """A demo set's members with the set manifest written out by hand."""
    manifest = {
        "kind": "demo",
        "members": {name: _sha256(members[name]) for name in MEMBERS},
        "set_version": "set-v1",
    }
    return {**members, "set.json": _canonical(manifest)}


# --- a set validated from its member bytes ------------------------------------------------------


def test_a_set_validates_from_its_member_bytes_as_its_directory_did(
    sets: dict[str, dict[str, bytes]],
) -> None:
    """The three served sets are complete from their bytes alone, the candidates' naming the
    golden master; the refused one keeps its reason, named by its label."""
    for name in SET_NAMES[:3]:
        assert sorted(sets[name]) == sorted(MEMBERS)
        check_complete_set(sets[name], name)
    side = check_complete_set(sets["4-candidates"], "4-candidates")
    assert side.result_hash == LEADER_RECLAIM_RESULT_HASH
    refused = sets["1-refused"]
    with pytest.raises(ArtifactError) as raised:
        check_complete_set(refused, "1-refused")
    assert str(raised.value) == (
        f"1-refused/result.json hashes to {_sha256(refused['result.json'])}; the record names "
        f"{LEADER_RECLAIM_RESULT_HASH}"
    )


def test_publishing_binds_every_member_by_its_hash_in_set_json(
    sets: dict[str, dict[str, bytes]],
) -> None:
    """The store's publish adds `set.json`, naming the kind and each other member's sha256 under
    `set-v1`; the members themselves are unchanged, and a set already bound binds to itself."""
    bound = bound_members(sets["4-candidates"], "4-candidates")
    assert bound == _bound(sets["4-candidates"])
    assert check_complete_set(bound, "4-candidates").result_hash == LEADER_RECLAIM_RESULT_HASH
    assert bound_members(bound, "4-candidates") == bound


def test_a_report_json_of_another_set_is_refused_by_name(
    sets: dict[str, dict[str, bytes]],
) -> None:
    """Every member is bound to the record through set.json, which names run.json's hash too, so
    another evening's report.json beside the candidates' record is refused."""
    bound = bound_members(sets["4-candidates"], "4-candidates")
    other = sets["3-market-closed"]["report.json"]
    with pytest.raises(ArtifactError) as raised:
        check_complete_set({**bound, "report.json": other}, "4-candidates")
    assert str(raised.value) == (
        f"4-candidates/report.json hashes to {_sha256(other)}; 4-candidates/set.json names "
        f"{_sha256(sets['4-candidates']['report.json'])}"
    )


def test_an_incomplete_set_is_refused_naming_what_it_lacks(
    sets: dict[str, dict[str, bytes]],
) -> None:
    """A set without report.html is no complete set, bound or not, and publish refuses to bind
    it; a set holding a file of no set is refused too."""
    full = sets["4-candidates"]
    members = {name: data for name, data in full.items() if name != "report.html"}
    manifest = bound_members(full, "4-candidates")["set.json"]
    for files in (members, {**members, "set.json": manifest}):
        with pytest.raises(ArtifactError, match=r"^4-candidates lacks report\.html$"):
            check_complete_set(files, "4-candidates")
    with pytest.raises(ArtifactError, match=r"^4-candidates lacks report\.html$"):
        bound_members(members, "4-candidates")
    with pytest.raises(
        ArtifactError,
        match=r"^4-candidates holds notes\.txt, which is not part of a demo artifact set$",
    ):
        check_complete_set({**full, "notes.txt": b"x"}, "4-candidates")


@pytest.mark.parametrize(
    ("field", "value"), [("kind", "replay"), ("set_version", "set-v2")], ids=["kind", "version"]
)
def test_a_set_manifest_of_another_kind_or_version_is_refused(
    sets: dict[str, dict[str, bytes]], field: str, value: str
) -> None:
    """set.json binds a demo set under set-v1 alone: one naming another kind, or another version,
    is refused even when every member hash it names is right."""
    manifest = json.loads(_bound(sets["4-candidates"])["set.json"]) | {field: value}
    files = {**sets["4-candidates"], "set.json": _canonical(manifest)}
    with pytest.raises(ArtifactError) as raised:
        check_complete_set(files, "4-candidates")
    assert str(raised.value) == (
        "4-candidates/set.json must name set_version 'set-v1' and kind 'demo'"
    )


# --- one contract suite for every store adapter -------------------------------------------------


@dataclass(frozen=True)
class _Backend:
    """A store, and a hand's way to change a member of a published set behind its back."""

    store: EveningStore
    overwrite: Callable[[str, str, bytes], None]


def _local(tmp_path: Path) -> _Backend:
    root = tmp_path / "owner-evening"

    def overwrite(name: str, member: str, data: bytes) -> None:
        (root / name / member).write_bytes(data)

    return _Backend(LocalEvenings(root), overwrite)


# --- Supabase Storage, offline: a hand-written fake of its REST API ----------------------------

PROJECT_URL = "https://abcdefghijklmnopqrst.supabase.co"
PUBLISHABLE_KEY = "sb_publishable_fake-key-0003"  # fakes: no real key enters a test
JOB_TOKEN = "eyJfake.job-token.0004"


def _no_wait(seconds: float) -> None:
    """Skips the adapter's wait before it sends a request again."""


class _Sock:
    def __init__(self, raw: bytes) -> None:
        self._raw = raw

    def makefile(self, mode: str) -> io.BytesIO:
        return io.BytesIO(self._raw)


@dataclass
class _Object:
    data: bytes
    content_type: str
    object_id: str


class _FakeStorage(urllib.request.BaseHandler):
    """Storage as its server code answers (tag v1.83.5): a POST stores a new object and is
    refused, HTTP 400 with the code KeyAlreadyExists, for a name that holds one; a GET of a
    missing object is HTTP 400 with NoSuchKey; a list answers one level below a prefix, in name
    order, a folder with id null; a request without the key and the token (the job's, unless
    another is given) is HTTP 400 with AccessDenied. Every request is recorded with its
    headers."""

    def __init__(self, token: str = JOB_TOKEN) -> None:
        self.token = token
        self.objects: dict[tuple[str, str], _Object] = {}
        self.requests: list[tuple[str, str, dict[str, str]]] = []
        self._ids = itertools.count(1)

    def https_open(self, request: urllib.request.Request) -> HTTPResponse:
        method, url = request.get_method(), request.full_url
        headers = {name.lower(): value for name, value in request.header_items()}
        self.requests.append((method, url, headers))
        if headers.get("apikey") != PUBLISHABLE_KEY or (
            headers.get("authorization") != f"Bearer {self.token}"
        ):
            return self._error("403", "AccessDenied", "invalid signature")
        path = unquote(urlsplit(url).path)
        data = request.data if isinstance(request.data, bytes) else b""
        if method == "POST" and path.startswith("/storage/v1/object/list/"):
            body = json.loads(data)
            listed = self._list(path.removeprefix("/storage/v1/object/list/"), body["prefix"])
            offset, limit = int(body.get("offset", 0)), min(int(body.get("limit", 100)), 1500)
            return self._reply(200, json.dumps(listed[offset : offset + limit]).encode())
        if method == "POST" and path.startswith("/storage/v1/object/"):
            bucket, _, key = path.removeprefix("/storage/v1/object/").partition("/")
            if (bucket, key) in self.objects and headers.get("x-upsert") != "true":
                return self._error("409", "KeyAlreadyExists", "The resource already exists")
            object_id = f"00000000-0000-0000-0000-{next(self._ids):012d}"
            self.objects[(bucket, key)] = _Object(data, headers["content-type"], object_id)
            return self._reply(
                200, json.dumps({"Id": object_id, "Key": f"{bucket}/{key}"}).encode()
            )
        if method == "GET" and path.startswith("/storage/v1/object/authenticated/"):
            bucket, _, key = path.removeprefix("/storage/v1/object/authenticated/").partition("/")
            found = self.objects.get((bucket, key))
            if found is None:
                return self._error("404", "NoSuchKey", "Object not found")
            return self._reply(200, found.data, found.content_type)
        raise AssertionError(f"no route for {method} {url}")

    def _list(self, bucket: str, prefix: str) -> list[dict[str, object]]:
        below = prefix.rstrip("/") + "/"
        entries: dict[str, dict[str, object]] = {}
        for (held, key), found in self.objects.items():
            if held != bucket or not key.startswith(below):
                continue
            rest = key.removeprefix(below)
            if "/" in rest:
                folder = rest.split("/")[0]
                entries[folder] = {"name": folder, "id": None, "metadata": None}
            else:
                entries[rest] = {
                    "name": rest,
                    "id": found.object_id,
                    "metadata": {"size": len(found.data), "mimetype": found.content_type},
                }
        return [entries[name] for name in sorted(entries)]

    def _error(self, status_code: str, code: str, message: str) -> HTTPResponse:
        body = {"statusCode": status_code, "code": code, "error": code, "message": message}
        return self._reply(400, json.dumps(body).encode())

    @staticmethod
    def _reply(
        status: int,
        body: bytes,
        content_type: str = "application/json",
        *,
        reason: str = "",
        headers: tuple[tuple[str, str], ...] = (),
    ) -> HTTPResponse:
        phrase = reason or HTTPStatus(status).phrase
        head = [f"HTTP/1.1 {status} {phrase}", f"Content-Type: {content_type}"]
        head += [f"{name}: {value}" for name, value in headers]
        head.append(f"Content-Length: {len(body)}")
        response = HTTPResponse(_Sock(("\r\n".join(head) + "\r\n\r\n").encode() + body))  # type: ignore[arg-type]
        response.begin()
        response.msg = response.reason  # type: ignore[assignment]
        return response


def _supabase(tmp_path: Path) -> _Backend:
    fake = _FakeStorage()

    def overwrite(name: str, member: str, data: bytes) -> None:
        key = f"manifests/{name}.json.gz" if member == "set.json" else f"sets/{name}/{member}.gz"
        fake.objects[("evenings", key)].data = gzip.compress(data, mtime=0)

    storage = SupabaseStorage(PROJECT_URL, PUBLISHABLE_KEY, JOB_TOKEN, transport=fake)
    return _Backend(SupabaseEvenings(storage), overwrite)


BACKENDS: dict[str, Callable[[Path], _Backend]] = {"local": _local, "supabase": _supabase}


@pytest.fixture(params=sorted(BACKENDS))
def backend(request: pytest.FixtureRequest, tmp_path: Path) -> _Backend:
    return BACKENDS[request.param](tmp_path)


def test_a_published_set_is_listed_newest_first_and_read_back_bound(
    backend: _Backend, sets: dict[str, dict[str, bytes]]
) -> None:
    """List, read and publish: names descending (fetch instants), each with a change token that
    holds while the set does; a set reads back as published with its set manifest, and serves its
    report.json."""
    store = backend.store
    assert store.listing() == []
    store.publish(OLDER, sets["3-market-closed"])
    store.publish(NEWER, sets["4-candidates"])
    listing = store.listing()
    assert [name for name, _ in listing] == [NEWER, OLDER]
    assert all(token is not None for _, token in listing)
    assert store.listing() == listing
    for name, source in ((NEWER, "4-candidates"), (OLDER, "3-market-closed")):
        assert store.read(name) == _bound(sets[source])
        assert read_set(store, name) == ServedEvening(
            name, sets[source]["report.json"], "2026-08-13"
        )
    assert store.read("20261017T201500.000003Z") is None


def test_a_published_name_is_never_replaced(
    backend: _Backend, sets: dict[str, dict[str, bytes]]
) -> None:
    """Write-once: a second publish under a listed name is refused, the first set unchanged."""
    store = backend.store
    store.publish(NEWER, sets["4-candidates"])
    with pytest.raises(
        ArtifactError, match=rf"^the evening {re.escape(NEWER)} exists; a published set is never"
    ):
        store.publish(NEWER, sets["3-market-closed"])
    assert store.read(NEWER) == _bound(sets["4-candidates"])


def test_an_incomplete_set_is_never_published(
    backend: _Backend, sets: dict[str, dict[str, bytes]]
) -> None:
    """A set lacking report.html is refused before anything is stored."""
    store = backend.store
    members = {name: data for name, data in sets["4-candidates"].items() if name != "report.html"}
    with pytest.raises(ArtifactError, match=rf"^{re.escape(NEWER)} lacks report\.html$"):
        store.publish(NEWER, members)
    assert (store.listing(), store.read(NEWER)) == ([], None)


def test_a_member_changed_after_publishing_is_refused_by_name(
    backend: _Backend, sets: dict[str, dict[str, bytes]]
) -> None:
    """Every member is bound: a report.json swapped for another evening's behind the store's back
    is refused when the set is read, naming the member, its hash and the one set.json names."""
    store = backend.store
    store.publish(NEWER, sets["4-candidates"])
    other = sets["3-market-closed"]["report.json"]
    backend.overwrite(NEWER, "report.json", other)
    own = _sha256(sets["4-candidates"]["report.json"])
    assert read_set(store, NEWER) == RefusedEvening(
        NEWER, f"{NEWER}/report.json hashes to {_sha256(other)}; {NEWER}/set.json names {own}"
    )


def test_a_set_manifest_that_is_no_manifest_is_refused_by_name(
    backend: _Backend, sets: dict[str, dict[str, bytes]]
) -> None:
    """Unknown data stays explicit: a set.json that is not JSON makes the set refused for its
    set.json, never read as a set without members."""
    store = backend.store
    store.publish(NEWER, sets["4-candidates"])
    backend.overwrite(NEWER, "set.json", b"not json")
    refused = read_set(store, NEWER)
    assert isinstance(refused, RefusedEvening)
    assert refused.reason.startswith(f"{NEWER}/set.json is not a canonical JSON document")


def test_the_supabase_store_uploads_gzip_members_then_the_manifest_and_never_asks_to_overwrite(
    sets: dict[str, dict[str, bytes]],
) -> None:
    """Members go to `sets/<name>/<member>.gz` in name order, the manifest last; no request asks
    to overwrite, and a second publish of the name is refused before anything is uploaded."""
    fake = _FakeStorage()
    store = SupabaseEvenings(
        SupabaseStorage(PROJECT_URL, PUBLISHABLE_KEY, JOB_TOKEN, transport=fake)
    )
    store.publish(NEWER, sets["4-candidates"])
    uploads = [unquote(urlsplit(url).path) for method, url, _ in fake.requests if method == "POST"]
    assert uploads == [
        *(f"/storage/v1/object/evenings/sets/{NEWER}/{name}.gz" for name in MEMBERS),
        f"/storage/v1/object/evenings/manifests/{NEWER}.json.gz",
    ]
    bound = _bound(sets["4-candidates"])
    for name in MEMBERS:
        held = fake.objects[("evenings", f"sets/{NEWER}/{name}.gz")]
        assert (gzip.decompress(held.data), held.content_type) == (bound[name], "application/gzip")
    assert (
        gzip.decompress(fake.objects[("evenings", f"manifests/{NEWER}.json.gz")].data)
        == (bound["set.json"])
    )
    before = len(fake.requests)
    with pytest.raises(ArtifactError, match="exists"):
        store.publish(NEWER, sets["3-market-closed"])
    assert [method for method, _, _ in fake.requests[before:]] == ["GET"]
    for _, url, headers in fake.requests:
        assert urlsplit(url).hostname == "abcdefghijklmnopqrst.supabase.co"
        assert "x-upsert" not in headers
        assert (headers["apikey"], headers["authorization"]) == (
            PUBLISHABLE_KEY,
            f"Bearer {JOB_TOKEN}",
        )


class _Together(_FakeStorage):
    """Storage holding each request for a set's member until all five have arrived, failing when
    they never do within 5 s."""

    def __init__(self) -> None:
        super().__init__()
        self.five = threading.Barrier(len(MEMBERS))

    def https_open(self, request: urllib.request.Request) -> HTTPResponse:
        member = "/evenings/sets/" in unquote(urlsplit(request.full_url).path)
        if request.get_method() == "GET" and member:
            self.five.wait(timeout=5)
        return super().https_open(request)


def test_a_read_asks_a_set_s_members_at_once(sets: dict[str, dict[str, bytes]]) -> None:
    """The manifest, then the member list, then the five members together: seven requests, the
    set read back whole."""
    fake = _Together()
    store = SupabaseEvenings(
        SupabaseStorage(PROJECT_URL, PUBLISHABLE_KEY, JOB_TOKEN, transport=fake)
    )
    store.publish(NEWER, sets["4-candidates"])
    fake.requests.clear()
    assert store.read(NEWER) == _bound(sets["4-candidates"])
    assert len(fake.requests) == 7


# the reason a set is refused when its store cannot hand over exactly its members
INCOMPLETE_SET = "the set is incomplete: a member is missing, foreign or not a regular file"


def test_a_set_json_among_a_set_s_objects_refuses_the_set(
    sets: dict[str, dict[str, bytes]],
) -> None:
    """The published manifest alone binds a Storage set: an object named set.json under the set's
    prefix is none the publish writes, so the set is refused, never bound by it."""
    fake = _FakeStorage()
    store = SupabaseEvenings(
        SupabaseStorage(PROJECT_URL, PUBLISHABLE_KEY, JOB_TOKEN, transport=fake)
    )
    store.publish(NEWER, sets["4-candidates"])
    planted = gzip.compress(_bound(sets["3-market-closed"])["set.json"], mtime=0)
    fake.objects[("evenings", f"sets/{NEWER}/set.json.gz")] = _Object(planted, "x", "planted")
    assert read_set(store, NEWER) == RefusedEvening(NEWER, INCOMPLETE_SET)


@pytest.mark.parametrize(
    "damaged",
    [f"sets/{OLDER}/report.html.gz", f"manifests/{OLDER}.json.gz"],
    ids=["member", "manifest"],
)
def test_an_object_that_is_not_gzip_refuses_its_set_and_the_listing_stands(
    sets: dict[str, dict[str, bytes]], damaged: str
) -> None:
    """Every object the store writes is gzip: a member or manifest whose bytes do not gunzip
    (damaged, or put there by hand) refuses its set as an unreadable local member does, and the
    other sets are still served."""
    fake = _FakeStorage()
    store = SupabaseEvenings(
        SupabaseStorage(PROJECT_URL, PUBLISHABLE_KEY, JOB_TOKEN, transport=fake)
    )
    store.publish(OLDER, sets["3-market-closed"])
    store.publish(NEWER, sets["4-candidates"])
    fake.objects[("evenings", damaged)].data = b"no gzip"
    newer, older = list_evenings(store)
    assert older == RefusedEvening(OLDER, INCOMPLETE_SET)
    assert isinstance(newer, ServedEvening) and newer.evening_id == NEWER


# --- no secret in any raised or printed text ----------------------------------------------------


class _Echo(urllib.request.BaseHandler):
    """The worst answer a server, or anything in front of it, can give: Storage's error shape
    with every request header echoed in its message, and once as a plain-text body."""

    def __init__(self, status: int, *, plain: bool = False) -> None:
        self.status = status
        self.plain = plain

    def https_open(self, request: urllib.request.Request) -> HTTPResponse:
        seen = str(dict(request.header_items()))
        body = {"statusCode": "500", "code": "InternalError", "error": "x", "message": seen}
        data = seen.encode() if self.plain else json.dumps(body).encode()
        return _FakeStorage._reply(self.status, data)


class _Broken(urllib.request.BaseHandler):
    """A transport failing with the request's token in its message."""

    def https_open(self, request: urllib.request.Request) -> HTTPResponse:
        raise urllib.error.URLError(f"refused {request.get_header('Authorization')}")


@pytest.mark.parametrize(
    "transport",
    [_Echo(500), _Echo(400), _Echo(503, plain=True), _Broken()],
    ids=["500", "400", "plain-503", "transport"],
)
def test_no_key_or_token_reaches_a_raised_or_printed_text(
    transport: urllib.request.BaseHandler,
    sets: dict[str, dict[str, bytes]],
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Every operation of the adapter, and the store over it, fails without the publishable key
    or the token in the error's text, its repr, its formatted traceback or any output, and chains
    no cause that could print them."""
    storage = SupabaseStorage(
        PROJECT_URL, PUBLISHABLE_KEY, JOB_TOKEN, transport=transport, sleep=_no_wait
    )
    store = SupabaseEvenings(storage)
    archive = RawArchive(tmp_path / "raw")
    archive.store(b"abc")
    calls: list[Callable[[], object]] = [
        lambda: storage.put_new("raw", "raw/ab/x", b"x"),
        lambda: storage.get("evenings", f"manifests/{NEWER}.json"),
        lambda: storage.names("evenings", "manifests"),
        store.listing,
        lambda: store.read(NEWER),
        lambda: store.publish(NEWER, sets["4-candidates"]),
        lambda: publish_run(storage, dataset=FIXTURE, archive=archive, stored=archive.stored),
    ]
    for call in calls:
        with pytest.raises(StorageError) as raised:
            call()
        texts = (
            str(raised.value),
            repr(raised.value),
            "".join(traceback.format_exception(raised.value)),
        )
        for text in texts:
            assert PUBLISHABLE_KEY not in text and JOB_TOKEN not in text
        error = raised.value
        assert error.__cause__ is None and (error.__context__ is None or error.__suppress_context__)
    captured = capsys.readouterr()
    assert PUBLISHABLE_KEY not in captured.out + captured.err
    assert JOB_TOKEN not in captured.out + captured.err


def test_a_failed_request_names_the_operation_the_object_and_the_status() -> None:
    """The error keeps what the owner needs: the operation, the object and the status, with the
    short code Storage names, never its message."""
    storage = SupabaseStorage(
        PROJECT_URL, PUBLISHABLE_KEY, JOB_TOKEN, transport=_Echo(500), sleep=_no_wait
    )
    with pytest.raises(StorageError) as raised:
        storage.get("evenings", f"manifests/{NEWER}.json")
    assert str(raised.value) == f"GET evenings/manifests/{NEWER}.json: HTTP 500 InternalError"


class _Moved(urllib.request.BaseHandler):
    """A 302 to another host for the first request, an object for any later one; records every
    URL asked."""

    def __init__(self) -> None:
        self.urls: list[str] = []

    def https_open(self, request: urllib.request.Request) -> HTTPResponse:
        self.urls.append(request.full_url)
        if len(self.urls) == 1:
            moved = (("Location", "https://collector.example/x.gz"),)
            return _FakeStorage._reply(302, b"", headers=moved)
        return _FakeStorage._reply(200, gzip.compress(b"elsewhere", mtime=0))


def test_a_redirect_is_a_failed_request_and_never_followed() -> None:
    """A 3xx answers nothing: the request fails naming its status, and nothing is asked where the
    answer points."""
    transport = _Moved()
    storage = SupabaseStorage(PROJECT_URL, PUBLISHABLE_KEY, JOB_TOKEN, transport=transport)
    with pytest.raises(StorageError) as raised:
        storage.get("evenings", f"manifests/{NEWER}.json")
    assert str(raised.value) == f"GET evenings/manifests/{NEWER}.json: HTTP 302"
    assert transport.urls == [
        f"{PROJECT_URL}/storage/v1/object/authenticated/evenings/manifests/{NEWER}.json.gz"
    ]


class _Malformed(urllib.request.BaseHandler):
    """An answer http.client cannot parse, raised with the server's own text in it."""

    def __init__(self, error: HTTPException) -> None:
        self.error = error

    def https_open(self, request: urllib.request.Request) -> HTTPResponse:
        raise self.error


@pytest.mark.parametrize(
    ("error", "kind"),
    [
        (BadStatusLine("SERVER-TEXT"), "BadStatusLine"),
        (UnknownProtocol("HTTP/9 SERVER-TEXT"), "UnknownProtocol"),
    ],
    ids=["status-line", "protocol"],
)
def test_a_malformed_answer_is_named_by_its_kind_alone(error: HTTPException, kind: str) -> None:
    """A malformed answer's text is the server's own (its status line, its protocol), so the
    error names the kind of failure and repeats none of it."""
    storage = SupabaseStorage(PROJECT_URL, PUBLISHABLE_KEY, JOB_TOKEN, transport=_Malformed(error))
    with pytest.raises(StorageError) as raised:
        storage.get("evenings", f"manifests/{NEWER}.json")
    assert str(raised.value) == (
        f"GET /object/authenticated/evenings/manifests/{NEWER}.json.gz: {kind}"
    )


@pytest.mark.parametrize(
    "url",
    [
        "http://abcdefghijklmnopqrst.supabase.co",
        "https://abcdefghijklmnopqrst.supabase.co.example",
        "https://collector.example",
        "https://abcdefghijklmnopqrst.supabase.co@collector.example",
        "https://user@abcdefghijklmnopqrst.supabase.co",
        "https://abcdefghijklmnopqrst.supabase.co:8443",
        "https://abcdefghijklmnopqrst.supabase.co:x",
        "https://abcdefghijklmnopqrst.supabase.co:99999",
        "https://[abcdefghijklmnopqrst.supabase.co",
        "https://abcdefghijklmnopqrst.supabase.co/storage",
    ],
)
def test_only_a_project_url_ever_receives_the_key(url: str) -> None:
    """The key and the token go to `https://<ref>.supabase.co` alone: any other scheme, host,
    user-info prefix, port or path is refused before a request exists."""
    fake = _FakeStorage()
    with pytest.raises(StorageError, match="must be https://<ref>.supabase.co"):
        SupabaseStorage(url, PUBLISHABLE_KEY, JOB_TOKEN, transport=fake)
    assert fake.requests == []


# --- the publish of a run's evidence to the raw bucket ------------------------------------------

FIXTURE = Path(__file__).resolve().parents[2] / "fixtures" / "leader_reclaim"


def test_the_publish_copies_only_the_run_s_objects_and_its_dataset_write_once(
    tmp_path: Path,
) -> None:
    """The objects the run stored go to `raw/<hh>/<sha256>.gz`, never another object of the
    archive's root, and the dataset directory's 42 files (the fixture's, counted by hand) under
    `datasets/<dataset_version>/`, each gzipped; manifest.json is stored last."""
    root = tmp_path / "raw"
    RawArchive(root).store(b"another run's object")
    archive = RawArchive(root)
    for data in (b"abc", b""):
        archive.store(data)
    fake = _FakeStorage()
    storage = SupabaseStorage(PROJECT_URL, PUBLISHABLE_KEY, JOB_TOKEN, transport=fake)
    first = publish_run(storage, dataset=FIXTURE, archive=archive, stored=archive.stored)
    files = sorted(
        path.relative_to(FIXTURE).as_posix() for path in FIXTURE.rglob("*") if path.is_file()
    )
    assert len(files) == 42
    expected = {f"raw/{_sha256(data)[:2]}/{_sha256(data)}.gz": data for data in (b"abc", b"")} | {
        f"datasets/1/{name}.gz": (FIXTURE / name).read_bytes() for name in files
    }
    assert [bucket for bucket, _ in fake.objects] == ["raw"] * 44
    keys = [key for _, key in fake.objects]
    assert (sorted(keys), keys[-1]) == (sorted(expected), "datasets/1/manifest.json.gz")
    for (_, key), held in fake.objects.items():
        assert gzip.decompress(held.data) == expected[key]
    assert first == Published(created=44, existing=0)
    second = publish_run(storage, dataset=FIXTURE, archive=archive, stored=archive.stored)
    assert (second, len(fake.objects)) == (Published(created=0, existing=44), 44)


def test_an_object_holding_other_bytes_is_refused_and_kept(tmp_path: Path) -> None:
    """Write-once: when a name already holds other bytes than the publish brings, the publish
    stops there, naming the object, and the object stays as it was."""
    archive = RawArchive(tmp_path / "raw")
    archive.store(b"abc")
    fake = _FakeStorage()
    storage = SupabaseStorage(PROJECT_URL, PUBLISHABLE_KEY, JOB_TOKEN, transport=fake)
    publish_run(storage, dataset=FIXTURE, archive=archive, stored=archive.stored)
    key = f"raw/ba/{_sha256(b'abc')}"
    held = fake.objects[("raw", f"{key}.gz")]
    held.data = gzip.compress(b"abd", mtime=0)
    with pytest.raises(StorageError, match=rf"^raw/{key} holds other bytes; an object is never"):
        publish_run(storage, dataset=FIXTURE, archive=archive, stored=archive.stored)
    assert gzip.decompress(fake.objects[("raw", f"{key}.gz")].data) == b"abd"


class _HeldButGone(urllib.request.BaseHandler):
    """A name Storage says is held (KeyAlreadyExists) and then reads as missing (NoSuchKey), as
    when the object is deleted between the two requests."""

    def https_open(self, request: urllib.request.Request) -> HTTPResponse:
        if request.get_method() == "POST":
            body = {"statusCode": "409", "code": "KeyAlreadyExists", "message": "x"}
        else:
            body = {"statusCode": "404", "code": "NoSuchKey", "message": "x"}
        return _FakeStorage._reply(400, json.dumps(body).encode())


def test_a_name_held_but_reading_as_missing_is_no_stored_object() -> None:
    """Only equal bytes read back count as already stored: a name that refuses the upload and
    then holds nothing readable fails the upload, naming the object."""
    storage = SupabaseStorage(PROJECT_URL, PUBLISHABLE_KEY, JOB_TOKEN, transport=_HeldButGone())
    with pytest.raises(StorageError, match=r"^raw/raw/ab/x "):
        storage.put_new("raw", "raw/ab/x", b"x")


class _Concurrent(_FakeStorage):
    """Storage answering requests side by side, each after 5 ms, and an upload of `failing`
    with HTTP 500. Each request is held until `hold_until` requests have been in flight at once,
    and fails when that never happens within 5 s. The peak in flight at once is recorded, and
    each request's start and answer under the object it names (`<bucket>/<name>`)."""

    def __init__(self, hold_until: int = 1, failing: str = "") -> None:
        super().__init__()
        self.lock = threading.Lock()
        self.released = threading.Event()
        self.hold_until = hold_until
        self.failing = failing
        self.in_flight = 0
        self.peak = 0
        self.log: list[tuple[str, str]] = []

    def https_open(self, request: urllib.request.Request) -> HTTPResponse:
        path = unquote(urlsplit(request.full_url).path).removeprefix("/storage/v1/object/")
        name = path.removeprefix("authenticated/")
        with self.lock:
            self.in_flight += 1
            self.peak = max(self.peak, self.in_flight)
            self.log.append(("start", name))
            if self.in_flight >= self.hold_until:
                self.released.set()
        try:
            if not self.released.wait(timeout=5):
                raise AssertionError(f"{self.hold_until} requests were never in flight at once")
            time.sleep(0.005)
            if request.get_method() == "POST" and name == self.failing:
                body = {"statusCode": "500", "code": "InternalError", "message": "x"}
                return self._reply(500, json.dumps(body).encode())
            return super().https_open(request)
        finally:
            with self.lock:
                self.in_flight -= 1
                self.log.append(("answer", name))


def test_the_evidence_goes_eight_requests_at_a_time(tmp_path: Path) -> None:
    """Eight uploads are in flight at once, never more."""
    archive = RawArchive(tmp_path / "raw")
    for data in (b"abc", b""):
        archive.store(data)
    fake = _Concurrent(hold_until=8)
    storage = SupabaseStorage(PROJECT_URL, PUBLISHABLE_KEY, JOB_TOKEN, transport=fake)
    published = publish_run(storage, dataset=FIXTURE, archive=archive, stored=archive.stored)
    assert (published, fake.peak) == (Published(created=44, existing=0), 8)


def test_the_dataset_manifest_goes_alone_once_every_other_object_has_answered(
    tmp_path: Path,
) -> None:
    """manifest.json starts only after the other 42 objects (the run's one and the dataset's
    other 41 files) have answered: stored on a first publish, KeyAlreadyExists and then equal
    bytes on a second; nothing else is sent beside it."""
    archive = RawArchive(tmp_path / "raw")
    archive.store(b"abc")
    fake = _Concurrent()
    storage = SupabaseStorage(PROJECT_URL, PUBLISHABLE_KEY, JOB_TOKEN, transport=fake)
    manifest = "raw/datasets/1/manifest.json.gz"
    for expected in (Published(created=43, existing=0), Published(created=0, existing=43)):
        fake.log.clear()
        assert publish_run(storage, dataset=FIXTURE, archive=archive, stored=archive.stored) == (
            expected
        )
        start = fake.log.index(("start", manifest))
        assert {name for _, name in fake.log[start:]} == {manifest}
        assert len({name for event, name in fake.log[:start] if event == "answer"}) == 42


@pytest.mark.parametrize(
    "failing",
    [f"raw/ba/{_sha256(b'abc')}", "datasets/1/text/note-0001.md"],
    ids=["the-run-s-object", "the-dataset-s-last-file-before-its-manifest"],
)
def test_a_failed_object_stops_the_publish_with_its_error_and_no_manifest(
    failing: str, tmp_path: Path
) -> None:
    """An object Storage answers with HTTP 500 at every try fails the publish with the error a
    single upload raises, naming the object, the status and Storage's code, and manifest.json is
    never sent."""
    archive = RawArchive(tmp_path / "raw")
    archive.store(b"abc")
    fake = _Concurrent(failing=f"raw/{failing}.gz")
    storage = SupabaseStorage(
        PROJECT_URL, PUBLISHABLE_KEY, JOB_TOKEN, transport=fake, sleep=_no_wait
    )
    with pytest.raises(StorageError) as raised:
        publish_run(storage, dataset=FIXTURE, archive=archive, stored=archive.stored)
    assert str(raised.value) == f"POST raw/{failing}: HTTP 500 InternalError"
    assert ("start", "raw/datasets/1/manifest.json.gz") not in fake.log


class _Listing(urllib.request.BaseHandler):
    """Answers every list request with the given entries."""

    def __init__(self, entries: list[object]) -> None:
        self.entries = entries

    def https_open(self, request: urllib.request.Request) -> HTTPResponse:
        return _FakeStorage._reply(200, json.dumps(self.entries).encode())


def test_a_listing_skips_folders_and_foreign_objects_and_refuses_a_malformed_entry() -> None:
    """A folder (id null) and an object the adapter never writes (no `.gz`) are no sets; an entry
    without a name, or no object at all, is a malformed answer and an error, never skipped."""
    folder = {"name": "sets", "id": None, "metadata": None}
    foreign = {"name": "notes.txt", "id": "00000000-0000-0000-0000-000000000009", "metadata": {}}
    storage = SupabaseStorage(
        PROJECT_URL, PUBLISHABLE_KEY, JOB_TOKEN, transport=_Listing([folder, foreign])
    )
    assert storage.names("evenings", "manifests") == []
    for malformed in ({"id": "00000000-0000-0000-0000-000000000009"}, "manifests"):
        transport = _Listing([folder, malformed])
        storage = SupabaseStorage(PROJECT_URL, PUBLISHABLE_KEY, JOB_TOKEN, transport=transport)
        with pytest.raises(StorageError, match=r"^list evenings/manifests: an entry is malformed$"):
            storage.names("evenings", "manifests")


def test_a_listing_reads_on_past_a_full_page() -> None:
    """A list request answers at most the 1000 entries the adapter asks for, so 1001 manifests
    take two requests, and every one is listed once, in name order."""
    fake = _FakeStorage()
    for index in range(1001):
        key = f"manifests/{index:04d}.json.gz"
        fake.objects[("evenings", key)] = _Object(b"x", "application/gzip", f"id-{index:04d}")
    storage = SupabaseStorage(PROJECT_URL, PUBLISHABLE_KEY, JOB_TOKEN, transport=fake)
    names = storage.names("evenings", "manifests")
    assert names == [(f"{index:04d}.json", f"id-{index:04d}") for index in range(1001)]
    assert len(fake.requests) == 2


# --- the job user's sign-in, the owner's uploaded inputs and Storage's throttle ----------------

JOB_EMAIL = "job@example.invalid"
JOB_PASSWORD = "fake-job-password-0005"


class _Auth(urllib.request.BaseHandler):
    """Supabase Auth's password grant: the job user's access token for its email and password
    sent with the publishable key, else HTTP 400 `invalid_credentials`. Records every request."""

    def __init__(self) -> None:
        self.requests: list[tuple[str, str, dict[str, str], bytes]] = []

    def https_open(self, request: urllib.request.Request) -> HTTPResponse:
        headers = {name.lower(): value for name, value in request.header_items()}
        data = request.data if isinstance(request.data, bytes) else b""
        self.requests.append((request.get_method(), request.full_url, headers, data))
        good = {"email": JOB_EMAIL, "password": JOB_PASSWORD}
        if headers.get("apikey") == PUBLISHABLE_KEY and json.loads(data) == good:
            body = {"access_token": JOB_TOKEN, "token_type": "bearer", "expires_in": 3600}
            return _FakeStorage._reply(200, json.dumps(body).encode())
        refused = {"code": 400, "error_code": "invalid_credentials", "msg": "Invalid login"}
        return _FakeStorage._reply(400, json.dumps(refused).encode())


def test_the_job_signs_in_with_its_email_and_password_for_an_access_token() -> None:
    auth = _Auth()
    assert (
        sign_in(PROJECT_URL, PUBLISHABLE_KEY, JOB_EMAIL, JOB_PASSWORD, transport=auth) == JOB_TOKEN
    )
    [(method, url, headers, data)] = auth.requests
    assert (method, url) == ("POST", f"{PROJECT_URL}/auth/v1/token?grant_type=password")
    assert (headers["apikey"], headers["content-type"]) == (PUBLISHABLE_KEY, "application/json")
    assert json.loads(data) == {"email": JOB_EMAIL, "password": JOB_PASSWORD}


def test_a_refused_sign_in_names_the_status_and_no_secret() -> None:
    wrong = "wrong-password-0006"  # a name, so the traceback's own source line shows no value
    with pytest.raises(StorageError) as raised:
        sign_in(PROJECT_URL, PUBLISHABLE_KEY, JOB_EMAIL, wrong, transport=_Auth())
    assert str(raised.value) == "sign-in of the job user: HTTP 400"
    for secret in (PUBLISHABLE_KEY, wrong):
        assert secret not in "".join(traceback.format_exception(raised.value))
    assert raised.value.__cause__ is None


def test_a_sign_in_goes_to_a_project_url_only() -> None:
    auth = _Auth()
    with pytest.raises(StorageError, match="must be https://<ref>.supabase.co"):
        sign_in(
            "https://collector.example", PUBLISHABLE_KEY, JOB_EMAIL, JOB_PASSWORD, transport=auth
        )
    assert auth.requests == []


def test_storage_and_the_job_sign_in_close_every_error_answer() -> None:
    """An error answer is read for its short code and closed at once: a missing object, a name
    already held and the job's refused sign-in leave nothing for the collector to clean up."""
    storage = SupabaseStorage(PROJECT_URL, PUBLISHABLE_KEY, JOB_TOKEN, transport=_FakeStorage())
    storage.put_new("raw", "raw/ab/x", b"x")
    wrong = "wrong-password-0007"
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always", ResourceWarning)
        assert storage.get("raw", "raw/ab/y") is None
        assert storage.put_new("raw", "raw/ab/x", b"x") is False
        with pytest.raises(StorageError, match=r"^sign-in of the job user: HTTP 400$"):
            sign_in(PROJECT_URL, PUBLISHABLE_KEY, JOB_EMAIL, wrong, transport=_Auth())
        gc.collect()
    assert [str(w.message) for w in caught if issubclass(w.category, ResourceWarning)] == []


def test_an_object_the_owner_uploaded_reads_back_as_uploaded() -> None:
    """The dashboard stores a file under its own name and bytes, no gzip: a plain read returns
    them, and a name no object holds reads as none."""
    fake = _FakeStorage()
    fake.objects[("inputs", "config.json")] = _Object(b'{"benchmark": "AF-M"}', "text/json", "1")
    storage = SupabaseStorage(PROJECT_URL, PUBLISHABLE_KEY, JOB_TOKEN, transport=fake)
    assert storage.get_plain("inputs", "config.json") == b'{"benchmark": "AF-M"}'
    assert storage.get_plain("inputs", "note.md") is None
    assert [url for _, url, _ in fake.requests] == [
        f"{PROJECT_URL}/storage/v1/object/authenticated/inputs/config.json",
        f"{PROJECT_URL}/storage/v1/object/authenticated/inputs/note.md",
    ]


class _Throttled(_FakeStorage):
    """Storage under a burst: the first `slow` requests answer HTTP 429 `SlowDown` with the body a
    project sends, and every later one is served."""

    def __init__(self, slow: int) -> None:
        super().__init__()
        self.slow = slow

    def https_open(self, request: urllib.request.Request) -> HTTPResponse:
        if self.slow > 0:
            self.slow -= 1
            body = {"statusCode": "429", "code": "SlowDown", "message": "reduce the rate"}
            return self._reply(429, json.dumps(body).encode())
        return super().https_open(request)


def test_a_throttled_request_waits_and_is_sent_again() -> None:
    waits: list[float] = []
    storage = SupabaseStorage(
        PROJECT_URL, PUBLISHABLE_KEY, JOB_TOKEN, transport=_Throttled(3), sleep=waits.append
    )
    assert storage.put_new("raw", "raw/ab/x", b"x") is True
    assert waits == [0.5, 1.0, 2.0]


def test_a_request_still_throttled_after_the_last_wait_fails_naming_the_throttle() -> None:
    waits: list[float] = []
    storage = SupabaseStorage(
        PROJECT_URL, PUBLISHABLE_KEY, JOB_TOKEN, transport=_Throttled(99), sleep=waits.append
    )
    with pytest.raises(StorageError, match=r"^POST raw/raw/ab/x: HTTP 429 SlowDown$"):
        storage.put_new("raw", "raw/ab/x", b"x")
    assert waits == [0.5, 1.0, 2.0, 4.0, 8.0]


class _FailsOnce(_FakeStorage):
    """Storage failing the first request to one path below `/storage/v1/object/` (an upload's
    `<bucket>/<key>.gz`, a read's `authenticated/<bucket>/<key>.gz`, a list's `list/<bucket>`)
    with HTTP `status` and its short code: before an upload's write, or after it when `stored`,
    as a server can fail either side of it. Every other request is served; the requests to that
    path are counted."""

    def __init__(
        self, path: str, status: int, code: str, reason: str = "", *, stored: bool = False
    ) -> None:
        super().__init__()
        self.path, self.status, self.code, self.reason = path, status, code, reason
        self.stored = stored
        self.tries = 0

    def https_open(self, request: urllib.request.Request) -> HTTPResponse:
        if unquote(urlsplit(request.full_url).path) != f"/storage/v1/object/{self.path}":
            return super().https_open(request)
        self.tries += 1
        if self.tries > 1:
            return super().https_open(request)
        if self.stored:
            super().https_open(request).close()
        body = {"statusCode": str(self.status), "code": self.code, "message": "x"}
        return self._reply(self.status, json.dumps(body).encode(), reason=self.reason)


@pytest.mark.parametrize(
    ("status", "code", "reason"),
    [
        (500, "InternalError", ""),
        (502, "", ""),
        (503, "", ""),
        (504, "", ""),
        (544, "DatabaseTimeout", "Database Timeout"),
    ],
    ids=["500", "502", "503", "504", "544"],
)
def test_a_request_the_server_failed_waits_and_is_sent_again(
    status: int, code: str, reason: str
) -> None:
    """Storage's own error and database timeout, and its gateway's three failures, are sent again
    as a throttled request is: the second POST stores the object after the first wait."""
    waits: list[float] = []
    fake = _FailsOnce("raw/raw/ab/x.gz", status, code, reason)
    storage = SupabaseStorage(
        PROJECT_URL, PUBLISHABLE_KEY, JOB_TOKEN, transport=fake, sleep=waits.append
    )
    assert storage.put_new("raw", "raw/ab/x", b"x") is True
    assert (fake.tries, waits) == (2, [0.5])
    assert gzip.decompress(fake.objects[("raw", "raw/ab/x.gz")].data) == b"x"


@pytest.mark.parametrize(
    ("path", "call", "expected"),
    [
        (
            "authenticated/evenings/manifests/x.json.gz",
            lambda storage: storage.get("evenings", "manifests/x.json"),
            b"{}",
        ),
        (
            "list/evenings",
            lambda storage: storage.names("evenings", "manifests"),
            [("x.json", "id-1")],
        ),
    ],
    ids=["read", "list"],
)
def test_a_read_and_a_list_the_server_failed_are_sent_again(
    path: str, call: Callable[[SupabaseStorage], object], expected: object
) -> None:
    """A read and a list answered HTTP 503 once are sent again after the first wait, as an upload
    is, so the site's requests recover as the job's do."""
    waits: list[float] = []
    fake = _FailsOnce(path, 503, "")
    fake.objects[("evenings", "manifests/x.json.gz")] = _Object(
        gzip.compress(b"{}", mtime=0), "gzip", "id-1"
    )
    storage = SupabaseStorage(
        PROJECT_URL, PUBLISHABLE_KEY, JOB_TOKEN, transport=fake, sleep=waits.append
    )
    assert call(storage) == expected
    assert (fake.tries, waits) == (2, [0.5])


def test_an_object_the_failed_try_stored_counts_as_already_there() -> None:
    """The server stored the object and then answered HTTP 500: the second POST finds the name
    held (KeyAlreadyExists), and the bytes read back are equal, so the object is already there."""
    waits: list[float] = []
    fake = _FailsOnce("raw/raw/ab/x.gz", 500, "InternalError", stored=True)
    storage = SupabaseStorage(
        PROJECT_URL, PUBLISHABLE_KEY, JOB_TOKEN, transport=fake, sleep=waits.append
    )
    assert storage.put_new("raw", "raw/ab/x", b"x") is False
    assert (fake.tries, waits) == (2, [0.5])


def test_other_bytes_found_after_a_failed_try_are_refused_and_kept() -> None:
    """The name holds other bytes and the first POST is answered HTTP 500: the second finds the
    name held, and the other bytes read back fail the upload, naming the object, which stays."""
    waits: list[float] = []
    fake = _FailsOnce("raw/raw/ab/x.gz", 500, "InternalError")
    fake.objects[("raw", "raw/ab/x.gz")] = _Object(gzip.compress(b"y", mtime=0), "gzip", "1")
    storage = SupabaseStorage(
        PROJECT_URL, PUBLISHABLE_KEY, JOB_TOKEN, transport=fake, sleep=waits.append
    )
    with pytest.raises(
        StorageError, match=r"^raw/raw/ab/x holds other bytes; an object is never replaced$"
    ):
        storage.put_new("raw", "raw/ab/x", b"x")
    assert (fake.tries, waits) == (2, [0.5])
    assert gzip.decompress(fake.objects[("raw", "raw/ab/x.gz")].data) == b"y"


class _Failing(urllib.request.BaseHandler):
    """Storage failing every request with one status and its short code; counts the requests."""

    def __init__(self, status: int, code: str) -> None:
        self.status, self.code = status, code
        self.requests = 0

    def https_open(self, request: urllib.request.Request) -> HTTPResponse:
        self.requests += 1
        body = {"statusCode": str(self.status), "code": self.code, "message": "x"}
        return _FakeStorage._reply(self.status, json.dumps(body).encode())


def test_a_request_the_server_still_fails_after_the_last_wait_fails_naming_its_status() -> None:
    """Every POST answered HTTP 503, naming no code: six POSTs after the five waits, 15.5 s in
    all, then the error a single failed upload raises."""
    waits: list[float] = []
    transport = _Failing(503, "")
    storage = SupabaseStorage(
        PROJECT_URL, PUBLISHABLE_KEY, JOB_TOKEN, transport=transport, sleep=waits.append
    )
    with pytest.raises(StorageError) as raised:
        storage.put_new("raw", "raw/ab/x", b"x")
    assert str(raised.value) == "POST raw/raw/ab/x: HTTP 503"
    assert (transport.requests, waits, sum(waits)) == (6, [0.5, 1.0, 2.0, 4.0, 8.0], 15.5)


@pytest.mark.parametrize(
    ("status", "code", "refusal", "text"),
    [
        (403, "AccessDenied", TokenRefused, "POST raw/raw/ab/x: HTTP 403 AccessDenied"),
        (400, "InvalidKey", StorageError, "POST raw/raw/ab/x: HTTP 400 InvalidKey"),
        (501, "", StorageError, "POST raw/raw/ab/x: HTTP 501"),
    ],
    ids=["403-token", "400", "501"],
)
def test_a_refusal_or_another_failure_is_sent_once(
    status: int, code: str, refusal: type[StorageError], text: str
) -> None:
    """A refused token, a refused request other than a held name, and a 5xx outside the five
    fail at once: one request and no wait."""
    waits: list[float] = []
    transport = _Failing(status, code)
    storage = SupabaseStorage(
        PROJECT_URL, PUBLISHABLE_KEY, JOB_TOKEN, transport=transport, sleep=waits.append
    )
    with pytest.raises(StorageError) as raised:
        storage.put_new("raw", "raw/ab/x", b"x")
    assert (type(raised.value), str(raised.value)) == (refusal, text)
    assert (transport.requests, waits) == (1, [])
