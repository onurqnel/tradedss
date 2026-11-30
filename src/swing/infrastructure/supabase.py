"""Supabase Storage through its REST API: the evening-set store's second adapter, the publish of
a run's evidence to the `raw` bucket, and the job user's sign-in; and Auth for the site's
accounts: sign-in, refresh, sign-up and logout, a refusal named by its short code alone.

Standard library only; a redirect is an error and no proxy is used. The project URL is
`https://<ref>.supabase.co` and nothing else; the publishable key (`apikey`) and the bearer token
are added unredirected. The token is an Auth user's access token: the job user's, whose policies
allow INSERT and SELECT on the buckets `evenings` and `raw` and SELECT on `inputs`, or a site
account's, which may SELECT on `evenings` alone. Every object the adapter writes is gzip, level 9
with mtime 0, stored under its name plus `.gz` and gunzipped on read; every hash names the
uncompressed bytes. A file the owner uploaded in the dashboard is read as it is. No upload asks to
overwrite: the server refuses a second POST to a name, race-free (HTTP 400, code KeyAlreadyExists;
storage v1.83.5), and the adapter then compares the stored bytes, equal bytes being already there. A
request Storage throttles (HTTP 429) or fails on its side (HTTP 500, 502, 503, 504 or 544) is sent
again after each of `REPEAT_WAITS`, then fails; an upload sent again after a try that stored it
finds it there. Any other answer is final. No text a server sends is repeated but its short error
code, the key and the token are cut from every text the adapter raises, and no error chains its
cause.
"""

import gzip
import http.client
import json
import re
import threading
import time
import urllib.request
import zlib
from collections.abc import Callable, Hashable, Iterable, Mapping
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Final, final
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlsplit

from swing.infrastructure.archive import RawArchive
from swing.infrastructure.evenings import already_published, is_plain_name, publishable
from swing.reporting.artifacts import SET_MANIFEST

EVENINGS_BUCKET: Final = "evenings"
RAW_BUCKET: Final = "raw"
TIMEOUT_SECONDS: Final = 60
LIST_LIMIT: Final = 1000
# a request so answered can pass on a later try: Storage throttling a burst of uploads (429), its
# own error and database timeout (500, 544), its gateway's failures (502, 503, 504)
REPEAT_STATUSES: Final = frozenset({429, 500, 502, 503, 504, 544})
REPEAT_WAITS: Final = (0.5, 1.0, 2.0, 4.0, 8.0)
# a run's evidence is some 700 objects and an upload takes about 0.2 s; more at once would press
# Storage's database, and Storage answers HTTP 429 when the database has no connection to spare
IN_FLIGHT: Final = 8
_PROJECT_HOST: Final = re.compile(r"[a-z0-9]+\.supabase\.co")
_ERROR_CODE: Final = re.compile(r"[A-Za-z]{1,64}")
_AUTH_CODE: Final = re.compile(r"[a-z0-9_]{1,64}")
_NOT_A_PROJECT_URL: Final = "the project URL must be https://<ref>.supabase.co and nothing else"
# what Storage answers a bearer token it does not take: AccessDenied by its source, InvalidJWT by
# its documentation
_TOKEN_REFUSALS: Final = frozenset({"AccessDenied", "InvalidJWT"})


class StorageError(Exception):
    """A request to Supabase failed or an answer is not one it gives; the text holds no key,
    password or token."""


class TokenRefused(StorageError):
    """Storage refused the bearer token itself; `code` is its short code."""

    def __init__(self, text: str, code: str) -> None:
        super().__init__(text)
        self.code = code


class NotGzip(StorageError):
    """An object whose bytes do not gunzip: damaged, or put there by other means."""


class AuthRefused(Exception):
    """Auth refused a request with an HTTP 4xx: the status and the short code it names ("" for
    none), never its message."""

    def __init__(self, status: int, code: str) -> None:
        super().__init__(f"HTTP {status} {code}".rstrip())
        self.status = status
        self.code = code


def sign_in(
    url: str,
    apikey: str,
    email: str,
    password: str,
    *,
    transport: urllib.request.BaseHandler | None = None,
) -> str:
    """The job user's access token from Auth's password grant; an error names the status only."""
    request = urllib.request.Request(
        f"https://{_project_host(url)}/auth/v1/token?grant_type=password",
        data=json.dumps({"email": email, "password": password}).encode("utf-8"),
        method="POST",
    )
    request.add_unredirected_header("apikey", apikey)
    request.add_unredirected_header("Content-Type", "application/json")
    try:
        with https_opener(transport).open(request, timeout=TIMEOUT_SECONDS) as reply:
            document = json.loads(reply.read())
    except HTTPError as error:
        with error:
            raise StorageError(f"sign-in of the job user: HTTP {error.code}") from None
    except (URLError, OSError, http.client.HTTPException, ValueError) as error:
        raise StorageError(f"sign-in of the job user: {type(error).__name__}") from None
    token = document.get("access_token") if isinstance(document, dict) else None
    if not isinstance(token, str) or not token:
        raise StorageError("sign-in of the job user: the answer holds no access token")
    return token


@final
class SupabaseStorage:
    """One project's Storage, through one key and one bearer token. Threads may share it: a
    request keeps its state to itself, the opener's handlers keep none, and at most `IN_FLIGHT`
    requests of one instance are in flight, however its callers' pools nest."""

    def __init__(
        self,
        url: str,
        apikey: str,
        token: str,
        *,
        transport: urllib.request.BaseHandler | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        host = _project_host(url)
        if not apikey or not token:
            raise StorageError("Storage needs both the publishable key and a bearer token")
        self._base = f"https://{host}/storage/v1"
        self._secrets = (apikey, token)
        self._headers = (("apikey", apikey), ("Authorization", f"Bearer {token}"))
        self._opener = https_opener(transport)
        self._sleep = sleep
        self._in_flight = threading.BoundedSemaphore(IN_FLIGHT)

    def put_new(self, bucket: str, key: str, data: bytes) -> bool:
        """Store `data` under `key` unless the name holds an object: True when stored, False when
        the object there holds the same bytes; a StorageError when it holds others."""
        packed = gzip.compress(data, compresslevel=9, mtime=0)
        path = f"/object/{bucket}/{_object_name(key)}"
        status, code, _ = self._call("POST", path, packed, "gzip")
        if status == 200:
            return True
        if code == "KeyAlreadyExists":
            if self.get(bucket, key) == data:
                return False
            raise self._error(f"{bucket}/{key} holds other bytes; an object is never replaced")
        raise self._failed("POST", bucket, key, status, code)

    def get(self, bucket: str, key: str) -> bytes | None:
        """The bytes stored under `key`; None when the name holds no object."""
        path = f"/object/authenticated/{bucket}/{_object_name(key)}"
        status, code, body = self._call("GET", path)
        if status == 200:
            try:
                return gzip.decompress(body)
            except OSError, EOFError, zlib.error:
                raise NotGzip(str(self._error(f"{bucket}/{key} is not a gzip object"))) from None
        if code == "NoSuchKey":
            return None
        raise self._failed("GET", bucket, key, status, code)

    def get_plain(self, bucket: str, key: str) -> bytes | None:
        """The bytes of an object stored as they are under `key`, such as a file the owner
        uploaded in the dashboard; None when the name holds no object."""
        status, code, body = self._call("GET", f"/object/authenticated/{bucket}/{quote(key)}")
        if status == 200:
            return body
        if code == "NoSuchKey":
            return None
        raise self._failed("GET", bucket, key, status, code)

    def names(self, bucket: str, prefix: str) -> list[tuple[str, str]]:
        """Each object directly below `prefix/`, by its name without `.gz`, with its id; a folder
        (id null) and an object the adapter never writes (no `.gz`) are left out, and an entry
        that is no object with a name is an error, never skipped."""
        found: list[tuple[str, str]] = []
        offset = 0
        while True:
            query = {
                "prefix": prefix,
                "limit": LIST_LIMIT,
                "offset": offset,
                "sortBy": {"column": "name", "order": "asc"},
            }
            body = json.dumps(query).encode("utf-8")
            status, code, reply = self._call("POST", f"/object/list/{bucket}", body, "json")
            if status != 200:
                raise self._failed("list", bucket, prefix, status, code)
            try:
                page = json.loads(reply)
            except ValueError:
                raise self._error(f"list {bucket}/{prefix}: the answer is not JSON") from None
            if not isinstance(page, list):
                raise self._error(f"list {bucket}/{prefix}: the answer is not a list")
            for entry in page:
                if not isinstance(entry, dict) or not isinstance(entry.get("name"), str):
                    raise self._error(f"list {bucket}/{prefix}: an entry is malformed")
                name, object_id = entry["name"], entry.get("id")
                if isinstance(object_id, str) and name.endswith(".gz"):
                    found.append((name.removesuffix(".gz"), object_id))
            if len(page) < LIST_LIMIT:
                return found
            offset += LIST_LIMIT

    def _call(
        self, method: str, path: str, data: bytes | None = None, subtype: str | None = None
    ) -> tuple[int, str, bytes]:
        """The answer's HTTP status, the code an error names (else ""), and a success's body; a
        request answered with one of `REPEAT_STATUSES` is sent again after each wait, its last
        answer returned."""
        waits = iter(REPEAT_WAITS)
        while True:
            status, code, body = self._send(method, path, data, subtype)
            wait = next(waits, None) if status in REPEAT_STATUSES else None
            if wait is None:
                return status, code, body
            self._sleep(wait)

    def _send(
        self, method: str, path: str, data: bytes | None, subtype: str | None
    ) -> tuple[int, str, bytes]:
        request = urllib.request.Request(f"{self._base}{path}", data=data, method=method)
        for name, value in self._headers:
            request.add_unredirected_header(name, value)
        if subtype is not None:
            request.add_unredirected_header("Content-Type", f"application/{subtype}")
        try:
            with self._in_flight, self._opener.open(request, timeout=TIMEOUT_SECONDS) as reply:
                return reply.status, "", reply.read()
        except HTTPError as error:
            with error:
                return error.code, _error_code(error), b""
        except http.client.HTTPException as error:
            # its text is the server's own, such as a malformed status line
            raise self._error(f"{method} {path}: {type(error).__name__}") from None
        except (URLError, OSError) as error:
            raise self._error(f"{method} {path}: {type(error).__name__}: {error}") from None

    def _failed(
        self, operation: str, bucket: str, key: str, status: int, code: str
    ) -> StorageError:
        named = f" {code}" if code else ""
        error = self._error(f"{operation} {bucket}/{key}: HTTP {status}{named}")
        return TokenRefused(str(error), code) if code in _TOKEN_REFUSALS else error

    def _error(self, text: str) -> StorageError:
        for secret in self._secrets:
            text = text.replace(secret, "[redacted]")
        return StorageError(text)


@final
@dataclass(frozen=True, slots=True)
class AuthSession:
    """A signed-in user's tokens: the access token, its expiry in Unix seconds, and the refresh
    token that gets the next pair."""

    access_token: str = field(repr=False)
    refresh_token: str = field(repr=False)
    expires_at: int


@final
class SupabaseAuth:
    """One project's Auth for the site's accounts, through the publishable key."""

    def __init__(
        self, url: str, apikey: str, *, transport: urllib.request.BaseHandler | None = None
    ) -> None:
        host = _project_host(url)
        if not apikey:
            raise StorageError("Auth needs the publishable key")
        self._base = f"https://{host}/auth/v1"
        self._apikey = apikey
        self._opener = https_opener(transport)

    def sign_in(self, email: str, password: str) -> AuthSession:
        """The password grant."""
        body = {"email": email, "password": password}
        return _auth_session(self._post("/token?grant_type=password", body))

    def refresh(self, refresh_token: str) -> AuthSession:
        """The refresh grant: the next pair; the token given works once."""
        body = {"refresh_token": refresh_token}
        return _auth_session(self._post("/token?grant_type=refresh_token", body))

    def sign_up(self, email: str, password: str) -> None:
        """A new account; a session Auth answers with is dropped, so it starts none."""
        self._post("/signup", {"email": email, "password": password})

    def sign_out(self, access_token: str) -> None:
        """Ends the session of this access token alone (`scope=local`)."""
        self._post("/logout?scope=local", None, bearer=access_token)

    def _post(
        self, path: str, body: Mapping[str, str] | None, *, bearer: str | None = None
    ) -> object:
        """The answer's JSON, None for an empty one; an AuthRefused for an HTTP 4xx, a
        StorageError naming the path and the status, or the failure's type, for anything
        else."""
        data = None if body is None else json.dumps(body).encode("utf-8")
        request = urllib.request.Request(f"{self._base}{path}", data=data, method="POST")
        request.add_unredirected_header("apikey", self._apikey)
        if data is not None:
            request.add_unredirected_header("Content-Type", "application/json")
        if bearer is not None:
            request.add_unredirected_header("Authorization", f"Bearer {bearer}")
        try:
            with self._opener.open(request, timeout=TIMEOUT_SECONDS) as reply:
                answer = reply.read()
        except HTTPError as error:
            if 400 <= error.code < 500:
                raise AuthRefused(error.code, _auth_code(error)) from None
            raise StorageError(f"Auth {path}: HTTP {error.code}") from None
        except (URLError, OSError, http.client.HTTPException) as error:
            raise StorageError(f"Auth {path}: {type(error).__name__}") from None
        if not answer:
            return None
        try:
            return json.loads(answer)
        except ValueError:
            raise StorageError(f"Auth {path}: the answer is not JSON") from None


@final
@dataclass(frozen=True, slots=True)
class SupabaseEvenings:
    """The evening sets in the `evenings` bucket: a set's members under `sets/<name>/`, its
    manifest, uploaded last, as `manifests/<name>.json`; a set is listed once its manifest is
    there, its token the manifest's object id, which a set written once keeps. A read takes the
    manifest, the list of the set's prefix and every object under it, those at once, and the
    reader judges them; a set.json object under the prefix, or a manifest or member whose bytes
    do not gunzip, reads as no set."""

    storage: SupabaseStorage

    def listing(self) -> list[tuple[str, Hashable | None]]:
        found: list[tuple[str, Hashable | None]] = [
            (name.removesuffix(".json"), object_id)
            for name, object_id in self.storage.names(EVENINGS_BUCKET, "manifests")
            if name.endswith(".json") and is_plain_name(name.removesuffix(".json"))
        ]
        return sorted(found, key=lambda item: item[0], reverse=True)

    def read(self, name: str) -> Mapping[str, bytes] | None:
        if not is_plain_name(name):
            return None
        try:
            manifest = self.storage.get(EVENINGS_BUCKET, f"manifests/{name}.json")
            if manifest is None:
                return None
            members = [member for member, _ in self.storage.names(EVENINGS_BUCKET, f"sets/{name}")]
            if SET_MANIFEST in members:  # none the publish writes, so no member of the set
                return None
            with ThreadPoolExecutor(max_workers=IN_FLIGHT) as pool:
                stored = list(
                    pool.map(
                        lambda member: self.storage.get(EVENINGS_BUCKET, f"sets/{name}/{member}"),
                        members,
                    )
                )
        except NotGzip:  # a damaged object refuses its set, as an unreadable local member does
            return None
        files = {SET_MANIFEST: manifest}
        files.update(
            (member, data) for member, data in zip(members, stored, strict=True) if data is not None
        )
        return files

    def publish(self, name: str, members: Mapping[str, bytes]) -> None:
        files = publishable(name, members)
        manifest = f"manifests/{name}.json"
        if self.storage.get(EVENINGS_BUCKET, manifest) is not None:
            raise already_published(name)
        for member, data in sorted(files.items()):
            if member != SET_MANIFEST:
                self.storage.put_new(EVENINGS_BUCKET, f"sets/{name}/{member}", data)
        self.storage.put_new(EVENINGS_BUCKET, manifest, files[SET_MANIFEST])


@final
@dataclass(frozen=True, slots=True)
class Published:
    """What a publish stored and what it found already there."""

    created: int
    existing: int


def publish_run(
    storage: SupabaseStorage, *, dataset: Path, archive: RawArchive, stored: Iterable[str]
) -> Published:
    """A run's evidence in the `raw` bucket, write-once, `IN_FLIGHT` uploads at a time: each
    object the run stored, read back through the archive's re-hash, as `raw/<hh>/<sha256>` (no
    other object of the archive), and every file of the dataset directory under
    `datasets/<dataset_version>/`. The dataset's manifest.json goes alone once every other object
    has answered, so a dataset whose manifest is there is whole. An object already there with
    equal bytes is counted, never stored again; one holding other bytes, or any failed upload,
    stops the publish before the manifest."""
    document = json.loads((dataset / "manifest.json").read_bytes())
    prefix = f"datasets/{_segment(document, 'dataset_version')}"
    objects = [
        (f"raw/{content_hash[:2]}/{content_hash}", archive.read(content_hash))
        for content_hash in sorted(set(stored))
    ]
    files = []
    for path in sorted(dataset.rglob("*")):
        if path.is_symlink() or not (path.is_file() or path.is_dir()):
            raise StorageError(f"{path.relative_to(dataset)} is not a regular file of the dataset")
        if path.is_file():
            files.append(path.relative_to(dataset).as_posix())
    files.sort(key=lambda name: name == "manifest.json")  # stable: name order, the manifest last
    objects += [(f"{prefix}/{name}", (dataset / name).read_bytes()) for name in files]
    *others, manifest = objects
    with ThreadPoolExecutor(max_workers=IN_FLIGHT) as pool:
        created = sum(pool.map(lambda item: storage.put_new(RAW_BUCKET, *item), others))
    created += storage.put_new(RAW_BUCKET, *manifest)
    return Published(created=created, existing=len(objects) - created)


def _segment(document: object, field: str) -> str:
    """A manifest's text field as one key segment, refused when it could be more."""
    value = document.get(field) if isinstance(document, dict) else None
    if not isinstance(value, str) or not is_plain_name(value):
        raise StorageError(f"the dataset manifest's {field} cannot name a key segment")
    return value


def _project_host(url: str) -> str:
    """The host of a project URL, `<ref>.supabase.co`; any other URL is refused before a request
    exists, so the key never reaches another host."""
    try:
        parts = urlsplit(url)
        port = parts.port
    except ValueError:  # unreadable, such as a stray bracket or a port beyond 65535
        raise StorageError(_NOT_A_PROJECT_URL) from None
    if (
        parts.scheme != "https"
        or parts.hostname is None
        or _PROJECT_HOST.fullmatch(parts.hostname) is None
        or parts.username is not None
        or parts.password is not None
        or port is not None
        or parts.path not in ("", "/")
        or parts.query
        or parts.fragment
    ):
        raise StorageError(_NOT_A_PROJECT_URL)
    return parts.hostname


def https_opener(transport: urllib.request.BaseHandler | None) -> urllib.request.OpenerDirector:
    """Exactly three handlers, as the fetch's: HTTPS (or the tests' transport), the default error
    handler and the error processor; with no redirect handler a 3xx is an error."""
    opener = urllib.request.OpenerDirector()
    for handler in (
        urllib.request.HTTPSHandler() if transport is None else transport,
        urllib.request.HTTPDefaultErrorHandler(),
        urllib.request.HTTPErrorProcessor(),
    ):
        opener.add_handler(handler)
    return opener


def _object_name(key: str) -> str:
    """The stored object's name: the key plus `.gz`, quoted for the URL path."""
    return quote(f"{key}.gz", safe="/")


def _auth_session(document: object) -> AuthSession:
    """The tokens of a grant's answer; a StorageError when it holds none."""
    fields = document if isinstance(document, dict) else {}
    access, refresh, expires = (
        fields.get(name) for name in ("access_token", "refresh_token", "expires_at")
    )
    if not (isinstance(access, str) and access and isinstance(refresh, str) and refresh):
        raise StorageError("Auth's answer holds no session")
    if type(expires) is not int:
        raise StorageError("Auth's answer holds no expiry")
    return AuthSession(access, refresh, expires)


def _auth_code(error: HTTPError) -> str:
    """The short code an Auth refusal names, `error_code` in the shape it sends without an API
    version header, `code` in the newer one; "" for any other answer."""
    try:
        body = json.loads(error.read(4096))
    except OSError, ValueError, http.client.HTTPException:
        return ""
    code = body.get("error_code", body.get("code")) if isinstance(body, dict) else None
    return code if isinstance(code, str) and _AUTH_CODE.fullmatch(code) else ""


def _error_code(error: HTTPError) -> str:
    """The short code an error answer names (KeyAlreadyExists, NoSuchKey, ...); "" for any other
    answer, whose text is never repeated."""
    try:
        body = json.loads(error.read(4096))
    except OSError, ValueError, http.client.HTTPException:
        return ""
    code = body.get("code") if isinstance(body, dict) else None
    return code if isinstance(code, str) and _ERROR_CODE.fullmatch(code) else ""
