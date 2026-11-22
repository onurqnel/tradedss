"""Independent references for the API as tradedss.com serves it: the session routes, the one
cookie that keeps Supabase's tokens, the gate before every other route, and the evening routes
over the signed-in user's Storage.

The app runs in process over the evening-set store's fake Storage (`_FakeStorage`, told which token
it accepts) and a fake of Supabase Auth written from its server source (supabase/auth
`internal/api`: token.go, token_refresh.go, signup.go, logout.go, apierrors): a password or refresh
grant answers 200 with `access_token`, `token_type`, `expires_in`, `expires_at` (Unix seconds),
`refresh_token` and `user`; sign-up, Confirm email off, answers 200 with a session; logout
(`scope=local`, the access token as the bearer) answers 204 with no body; a request without
`X-Supabase-Api-Version` is refused in the legacy shape `{"code": <status>, "error_code": ...,
"msg": ...}`. Every expected value is written here by hand: the cookie from the fake's tokens,
Max-Age 400 days (34,560,000 s, Chrome's limit), and the Storage requests a listing makes, one list
of the manifests and then seven per set (its manifest, the list of its members and each of its five
members).
"""

import asyncio
import gzip
import json
import runpy
import threading
import time
import urllib.request
from collections.abc import Callable, MutableMapping
from datetime import UTC, datetime
from functools import partial
from http.client import HTTPResponse
from http.cookies import Morsel, SimpleCookie
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, unquote, urlsplit

import pytest
from fastapi import FastAPI
from test_evening_store import (
    PROJECT_URL,
    PUBLISHABLE_KEY,
    _bound,
    _Broken,
    _Echo,
    _FakeStorage,
    _no_wait,
    _Object,
)
from test_evenings_api import NEWER, OLDER, SET_NAMES, _load_script, _route_methods

from swing.api.production import create_production_app
from swing.api.routes import _cached_entry
from swing.infrastructure.settings import ConfigurationError
from swing.infrastructure.supabase import StorageError, SupabaseStorage

# fakes: no real account, password or token enters a test
USER_EMAIL = "owner@example.invalid"
USER_PASSWORD = "fake-user-password-0010"
USER_TOKEN = "eyJfake.user-token.0011"
REFRESH_TOKEN = "fake-refresh-0012"
NEXT_REFRESH_TOKEN = "fake-refresh-0013"
EXPIRED_TOKEN = "eyJfake.expired-token.0014"
NEW_EMAIL = "new@example.invalid"
NEW_PASSWORD = "fake-new-password-0015"
EXPIRES_AT = 4_102_444_800  # 2100-01-01T00:00:00Z
EXPIRED_AT = 1_000_000_000  # 2001-09-09T01:46:40Z
ENVIRON = {"SUPABASE_URL": PROJECT_URL, "SUPABASE_PUBLISHABLE_KEY": PUBLISHABLE_KEY}
SESSION = f"{USER_TOKEN}~{REFRESH_TOKEN}~{EXPIRES_AT}"


class _Accounts(urllib.request.BaseHandler):
    """Supabase Auth for the site's accounts, as its server source answers: the password grant
    for the one account, the refresh grant for its refresh token, sign-up of any email but those
    `refused` names (Confirm email off, so a session), and logout of the account's access token;
    with `limited` every request is 429 `over_request_rate_limit`. Records every request."""

    def __init__(
        self, *, refused: dict[str, tuple[int, str]] | None = None, limited: bool = False
    ) -> None:
        self.refused = refused or {}
        self.limited = limited
        self.requests: list[tuple[str, str, dict[str, str], bytes]] = []

    def https_open(self, request: urllib.request.Request) -> HTTPResponse:
        headers = {name.lower(): value for name, value in request.header_items()}
        data = request.data if isinstance(request.data, bytes) else b""
        self.requests.append((request.get_method(), request.full_url, headers, data))
        parts = urlsplit(request.full_url)
        route = (parts.path, parse_qs(parts.query))
        body = json.loads(data) if data else None
        if headers.get("apikey") != PUBLISHABLE_KEY:
            return _refusal(401, "no_api_key", "No API key found in request")
        if self.limited:
            return _refusal(429, "over_request_rate_limit", "Request rate limit reached")
        if route == ("/auth/v1/token", {"grant_type": ["password"]}):
            if body == {"email": USER_EMAIL, "password": USER_PASSWORD}:
                return _session(USER_TOKEN, REFRESH_TOKEN)
            return _refusal(400, "invalid_credentials", "Invalid login credentials")
        if route == ("/auth/v1/token", {"grant_type": ["refresh_token"]}):
            if body == {"refresh_token": REFRESH_TOKEN}:
                return _session(USER_TOKEN, NEXT_REFRESH_TOKEN)
            return _refusal(400, "refresh_token_not_found", "Invalid Refresh Token")
        if route == ("/auth/v1/signup", {}):
            if isinstance(body, dict) and body.get("email") in self.refused:
                return _refusal(*self.refused[body["email"]], "refused")
            return _session("eyJfake.new-token.0016", "fake-refresh-0017")
        if route == ("/auth/v1/logout", {"scope": ["local"]}):
            if headers.get("authorization") == f"Bearer {USER_TOKEN}":
                return _FakeStorage._reply(204, b"")
            return _refusal(403, "bad_jwt", "invalid JWT")
        raise AssertionError(f"no route for {request.get_method()} {request.full_url}")


def _session(access_token: str, refresh_token: str) -> HTTPResponse:
    body = {
        "access_token": access_token,
        "token_type": "bearer",
        "expires_in": 3600,
        "expires_at": EXPIRES_AT,
        "refresh_token": refresh_token,
        "user": {"id": "00000000-0000-0000-0000-000000000018", "aud": "authenticated"},
    }
    return _FakeStorage._reply(200, json.dumps(body).encode())


def _refusal(status: int, code: str, message: str) -> HTTPResponse:
    body = {"code": status, "error_code": code, "msg": message}
    return _FakeStorage._reply(status, json.dumps(body).encode())


class _Supabase(urllib.request.BaseHandler):
    """One project: `/auth/v1/...` to the Auth fake, everything else to the Storage fake."""

    def __init__(self, accounts: _Accounts, storage: _FakeStorage | _Echo) -> None:
        self.accounts = accounts
        self.storage = storage

    def https_open(self, request: urllib.request.Request) -> HTTPResponse:
        if urlsplit(request.full_url).path.startswith("/auth/v1/"):
            return self.accounts.https_open(request)
        return self.storage.https_open(request)


def _project(
    *,
    clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    storage: _FakeStorage | None = None,
    refused: dict[str, tuple[int, str]] | None = None,
    limited: bool = False,
) -> tuple[FastAPI, _Accounts, _FakeStorage]:
    auth = _Accounts(refused=refused, limited=limited)
    storage = storage or _FakeStorage(USER_TOKEN)
    app = create_production_app(ENVIRON, transport=_Supabase(auth, storage), clock=clock)
    return app, auth, storage


def _call(
    app: FastAPI,
    method: str,
    path: str,
    *,
    cookie: str | None = None,
    body: object = None,
    content_type: str = "application/json",
) -> tuple[int, list[tuple[str, str]], bytes]:
    """One request through the app's ASGI callable, as uvicorn hands it over: the status, every
    header (a name may repeat) and the body; `cookie` is the session cookie's value, `body` is
    sent as JSON unless it is bytes already."""
    path, _, query = path.partition("?")
    if body is None or isinstance(body, bytes):
        data = body or b""
    else:
        data = json.dumps(body).encode("utf-8")
    headers = [(b"host", b"127.0.0.1")]
    if body is not None:
        headers.append((b"content-type", content_type.encode("latin-1")))
    if cookie is not None:
        headers.append((b"cookie", f"session={cookie}".encode("latin-1")))
    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": method,
        "scheme": "https",
        "path": path,
        "raw_path": path.encode("ascii"),
        "query_string": query.encode("ascii"),
        "root_path": "",
        "headers": headers,
        "client": ("127.0.0.1", 50000),
        "server": ("127.0.0.1", 443),
    }
    sent: list[MutableMapping[str, Any]] = []

    async def receive() -> dict[str, Any]:
        return {"type": "http.request", "body": data, "more_body": False}

    async def send(message: MutableMapping[str, Any]) -> None:
        sent.append(message)

    asyncio.run(app(scope, receive, send))
    start = next(message for message in sent if message["type"] == "http.response.start")
    pairs = [(name.decode("latin-1"), value.decode("latin-1")) for name, value in start["headers"]]
    content = b"".join(
        message.get("body", b"") for message in sent if message["type"] == "http.response.body"
    )
    return start["status"], pairs, content


def _cookies(headers: list[tuple[str, str]]) -> list[Morsel[str]]:
    """Each Set-Cookie header, parsed."""
    found: list[Morsel[str]] = []
    for name, value in headers:
        if name == "set-cookie":
            jar: SimpleCookie = SimpleCookie()
            jar.load(value)
            found.extend(jar.values())
    return found


def _store(storage: _FakeStorage, name: str, members: dict[str, bytes]) -> None:
    """A set as the store's publish leaves it, written into the fake directly, so a set the
    reader refuses can be stored too and no request is recorded."""
    for member, data in _bound(members).items():
        key = f"manifests/{name}.json.gz" if member == "set.json" else f"sets/{name}/{member}.gz"
        object_id = f"00000000-0000-0000-{len(storage.objects):04d}-000000000000"
        storage.objects[("evenings", key)] = _Object(
            gzip.compress(data, mtime=0), "application/gzip", object_id
        )


@pytest.fixture(scope="module")
def sets(tmp_path_factory: pytest.TempPathFactory) -> dict[str, dict[str, bytes]]:
    root = tmp_path_factory.mktemp("artifacts") / "owner-evening"
    _load_script().write_sets(root)
    return {
        name: {path.name: path.read_bytes() for path in (root / name).iterdir()}
        for name in SET_NAMES
    }


# --- the production app's start -----------------------------------------------------------------


@pytest.mark.parametrize(
    ("environ", "missing"),
    [
        ({}, "SUPABASE_URL, SUPABASE_PUBLISHABLE_KEY"),
        ({"SUPABASE_URL": PROJECT_URL, "SUPABASE_PUBLISHABLE_KEY": ""}, "SUPABASE_PUBLISHABLE_KEY"),
        ({"SUPABASE_PUBLISHABLE_KEY": PUBLISHABLE_KEY}, "SUPABASE_URL"),
    ],
)
def test_the_production_app_refuses_to_start_without_either_variable(
    environ: dict[str, str], missing: str
) -> None:
    """An empty value is unset; the error names the variables, never a value."""
    with pytest.raises(ConfigurationError) as raised:
        create_production_app(environ)
    assert str(raised.value) == f"{missing} not set in the process environment"


def test_the_production_app_refuses_to_start_with_a_url_that_is_no_project_s() -> None:
    environ = {**ENVIRON, "SUPABASE_URL": "https://collector.example"}
    with pytest.raises(StorageError, match="must be https://<ref>.supabase.co"):
        create_production_app(environ)


def test_the_web_project_s_function_is_the_production_app_from_the_process_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """`api/index.py`, the file Vercel serves at /api, holds a top-level `app`: the production
    app built from the two variables, refusing to start without them."""
    entry = str(Path(__file__).resolve().parents[2] / "api" / "index.py")
    for name, value in ENVIRON.items():
        monkeypatch.setenv(name, value)
    app = runpy.run_path(entry)["app"]
    assert isinstance(app, FastAPI) and "/login" in _route_methods(app.routes)
    monkeypatch.delenv("SUPABASE_URL")
    with pytest.raises(ConfigurationError, match="^SUPABASE_URL not set"):
        runpy.run_path(entry)


def test_the_production_app_serves_the_evening_and_session_routes_and_no_documentation() -> None:
    """The local app's three routes and the four session routes, each under /api; FastAPI's
    documentation pages answer 404 even to a signed-in browser."""
    app, _, _ = _project()
    assert _route_methods(app.routes) == {
        "/health": {"GET"},
        "/evenings": {"GET"},
        "/evenings/newest": {"GET"},
        "/evenings/{evening_id}": {"GET"},
        "/session": {"GET"},
        "/login": {"POST"},
        "/signup": {"POST"},
        "/logout": {"POST"},
    }
    for path in ("/api/docs", "/api/openapi.json", "/api/redoc", "/docs", "/openapi.json"):
        assert _call(app, "GET", path, cookie=SESSION)[0] == 404


# --- the gate: no session, no Supabase request ---------------------------------------------------

GATED = [
    "/api/health",
    "/api/session",
    "/api/evenings",
    "/api/evenings/newest",
    f"/api/evenings/{NEWER}",
    "/api/evenings/1-refused",
    "/api/evenings/5-unknown",
    "/api/docs",
    "/api/anything",
]


@pytest.mark.parametrize(
    "cookie",
    [
        None,
        "",
        "junk",
        f"{USER_TOKEN}~{REFRESH_TOKEN}",
        f"{USER_TOKEN}~~{EXPIRES_AT}",
        f"{USER_TOKEN}~{REFRESH_TOKEN}~soon",
        f"{USER_TOKEN}~{REFRESH_TOKEN}~{EXPIRES_AT}~x",
    ],
    ids=["none", "empty", "junk", "two-parts", "no-refresh-token", "no-expiry", "four-parts"],
)
def test_without_a_session_every_route_but_the_session_three_answers_401_asking_supabase_nothing(
    cookie: str | None, sets: dict[str, dict[str, bytes]]
) -> None:
    """Every route but login, signup and logout, a held, a refused and a missing set's included:
    401 before any request to Auth or Storage. A cookie that holds no session is cleared."""
    app, auth, storage = _project()
    _store(storage, NEWER, sets["4-candidates"])
    _store(storage, "1-refused", sets["1-refused"])
    routes = {f"/api{path}" for path in _route_methods(app.routes)}
    routes -= {"/api/login", "/api/signup", "/api/logout"}
    assert {path.replace("{evening_id}", "1-refused") for path in routes} <= set(GATED)
    for path in GATED:
        status, headers, body = _call(app, "GET", path, cookie=cookie)
        assert (status, json.loads(body)) == (401, {"detail": "not signed in"})
        cleared = [(morsel.value, morsel["max-age"]) for morsel in _cookies(headers)]
        assert cleared == ([] if cookie is None else [("", "0")])
    assert (auth.requests, storage.requests) == ([], [])


# --- sign-in ------------------------------------------------------------------------------------


def test_a_sign_in_keeps_the_tokens_in_one_cookie_for_400_days_and_answers_no_token() -> None:
    """Auth's password grant with the publishable key and nothing else; one cookie, `HttpOnly`,
    `Secure`, `SameSite=Strict`, on /api, Max-Age 34,560,000 s, holding the access token, the
    refresh token and the access token's expiry; an empty body; no Storage request."""
    app, auth, storage = _project()
    credentials = {"email": USER_EMAIL, "password": USER_PASSWORD}
    status, headers, body = _call(app, "POST", "/api/login", body=credentials)
    assert (status, body) == (204, b"")
    [cookie] = _cookies(headers)
    assert (cookie.key, cookie.value) == ("session", SESSION)
    attributes = ("httponly", "secure", "samesite", "path", "max-age", "expires")
    assert [cookie[name] for name in attributes] == [True, True, "strict", "/api", "34560000", ""]
    [(method, url, sent, data)] = auth.requests
    assert (method, url) == ("POST", f"{PROJECT_URL}/auth/v1/token?grant_type=password")
    assert (sent["apikey"], sent["content-type"]) == (PUBLISHABLE_KEY, "application/json")
    assert "authorization" not in sent
    assert json.loads(data) == credentials
    assert storage.requests == []


@pytest.mark.parametrize(
    ("limited", "password", "status", "code"),
    [
        (False, "wrong-password-0019", 400, "invalid_credentials"),
        (True, USER_PASSWORD, 429, "over_request_rate_limit"),
    ],
    ids=["wrong-password", "rate-limited"],
)
def test_a_refused_sign_in_reaches_the_page_as_supabase_s_status_and_short_code_alone(
    limited: bool, password: str, status: int, code: str
) -> None:
    """Never Supabase's message (`msg`), and no cookie."""
    app, _, _ = _project(limited=limited)
    credentials = {"email": USER_EMAIL, "password": password}
    answered, headers, body = _call(app, "POST", "/api/login", body=credentials)
    assert (answered, json.loads(body), _cookies(headers)) == (status, {"detail": code}, [])


@pytest.mark.parametrize(
    ("body", "content_type"),
    [
        (b"email=owner%40example.invalid&password=x", "application/x-www-form-urlencoded"),
        (b'{"email":"owner@example.invalid","password":"x"}', "text/plain;charset=UTF-8"),
        ({"email": USER_EMAIL, "password": USER_PASSWORD, "name": "Owner"}, "application/json"),
        ({"email": USER_EMAIL}, "application/json"),
    ],
    ids=["form", "text", "a-third-field", "no-password"],
)
def test_a_sign_in_takes_a_json_object_of_the_email_and_the_password_alone(
    body: object, content_type: str
) -> None:
    """A form, a text body, a third field or a missing one: 422 before any request to Auth."""
    app, auth, _ = _project()
    status, _, _ = _call(app, "POST", "/api/login", body=body, content_type=content_type)
    assert (status, auth.requests) == (422, [])


# --- the evening routes over the user's Storage ---------------------------------------------------


def test_the_user_s_token_reaches_every_storage_request_of_a_listing_and_a_read_unchanged(
    sets: dict[str, dict[str, bytes]], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The cookie's access token is the bearer of each Storage request, beside the publishable
    key: the listing's (one list of the manifests, then seven per set) and a read's (the
    listing's list, then the set's seven). A local evening root, here one holding another set,
    is never read."""
    local = tmp_path / "owner-evening" / "9-local"
    local.mkdir(parents=True)
    for member, data in sets["4-candidates"].items():
        (local / member).write_bytes(data)
    monkeypatch.setenv("SWING_ARTIFACT_DIR", str(tmp_path))
    app, auth, storage = _project()
    _store(storage, NEWER, sets["4-candidates"])
    _store(storage, OLDER, sets["3-market-closed"])
    status, _, body = _call(app, "GET", "/api/evenings", cookie=SESSION)
    assert status == 200
    listed = [(entry["id"], entry["status"]) for entry in json.loads(body)["evenings"]]
    assert (listed, len(storage.requests)) == ([(NEWER, "accepted"), (OLDER, "accepted")], 15)
    status, headers, body = _call(app, "GET", f"/api/evenings/{NEWER}", cookie=SESSION)
    assert (status, body, len(storage.requests)) == (200, sets["4-candidates"]["report.json"], 23)
    assert dict(headers)["x-session-date"] == "2026-08-13"
    status, _, body = _call(app, "GET", "/api/evenings/newest", cookie=SESSION)
    assert (status, json.loads(body), len(storage.requests)) == (200, {"id": NEWER}, 24)
    for _, _, sent in storage.requests:
        assert (sent["apikey"], sent["authorization"]) == (PUBLISHABLE_KEY, f"Bearer {USER_TOKEN}")
    assert auth.requests == []


# --- an expired access token ----------------------------------------------------------------------


def test_an_expired_access_token_is_refreshed_once_and_the_new_pair_kept_400_days(
    sets: dict[str, dict[str, bytes]],
) -> None:
    """Auth's refresh grant, once, with the cookie's refresh token and the publishable key; the
    new pair and its expiry go to the cookie again for 34,560,000 s, and the request goes on
    with the new access token."""
    app, auth, storage = _project()
    _store(storage, NEWER, sets["4-candidates"])
    expired = f"{EXPIRED_TOKEN}~{REFRESH_TOKEN}~{EXPIRED_AT}"
    status, headers, _ = _call(app, "GET", "/api/evenings", cookie=expired)
    assert status == 200
    [(method, url, sent, data)] = auth.requests
    assert (method, url) == ("POST", f"{PROJECT_URL}/auth/v1/token?grant_type=refresh_token")
    assert (sent["apikey"], json.loads(data)) == (PUBLISHABLE_KEY, {"refresh_token": REFRESH_TOKEN})
    [cookie] = _cookies(headers)
    renewed = f"{USER_TOKEN}~{NEXT_REFRESH_TOKEN}~{EXPIRES_AT}"
    assert (cookie.value, cookie["max-age"], cookie["path"]) == (renewed, "34560000", "/api")
    assert {sent["authorization"] for _, _, sent in storage.requests} == {f"Bearer {USER_TOKEN}"}


def test_a_refused_refresh_clears_the_cookie_and_answers_401_reading_no_storage() -> None:
    app, auth, storage = _project()
    stale = f"{EXPIRED_TOKEN}~fake-refresh-0020~{EXPIRED_AT}"
    status, headers, body = _call(app, "GET", "/api/evenings", cookie=stale)
    assert (status, json.loads(body)) == (401, {"detail": "not signed in"})
    assert [(cookie.value, cookie["max-age"]) for cookie in _cookies(headers)] == [("", "0")]
    assert (len(auth.requests), storage.requests) == (1, [])


def test_a_rate_limited_refresh_keeps_the_cookie_and_reaches_the_page_as_its_code() -> None:
    """Auth's rate limit holds every request from the function's one address for minutes; the
    session lives on, so the cookie stays and the page gets the status and the code alone."""
    app, _, storage = _project(limited=True)
    expired = f"{EXPIRED_TOKEN}~{REFRESH_TOKEN}~{EXPIRED_AT}"
    status, headers, body = _call(app, "GET", "/api/evenings", cookie=expired)
    assert (status, json.loads(body)) == (429, {"detail": "over_request_rate_limit"})
    assert (_cookies(headers), storage.requests) == ([], [])


def test_a_renewed_pair_reaches_the_browser_even_when_the_request_then_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A refresh token works once: when Storage fails after a refresh, the 500 still carries
    the new pair, or the browser's next request would spend the old token again and Auth would
    end the session."""
    monkeypatch.setattr(
        "swing.api.production.SupabaseStorage", partial(SupabaseStorage, sleep=_no_wait)
    )
    auth = _Accounts()
    app = create_production_app(ENVIRON, transport=_Supabase(auth, _Echo(500)))
    expired = f"{EXPIRED_TOKEN}~{REFRESH_TOKEN}~{EXPIRED_AT}"
    status, headers, _ = _call(app, "GET", "/api/evenings", cookie=expired)
    [cookie] = _cookies(headers)
    renewed = f"{USER_TOKEN}~{NEXT_REFRESH_TOKEN}~{EXPIRES_AT}"
    assert (status, cookie.value, cookie["max-age"], len(auth.requests)) == (
        500,
        renewed,
        "34560000",
        1,
    )


def test_a_token_storage_refuses_signs_the_browser_out_with_storage_s_code(
    sets: dict[str, dict[str, bytes]],
) -> None:
    """Supabase, not the API, decides whether a token is good: an access token Storage refuses
    (HTTP 400, code AccessDenied, as for a forged one) answers 401 with that code alone, and the
    cookie is cleared."""
    app, auth, storage = _project()
    _store(storage, NEWER, sets["4-candidates"])
    forged = f"eyJfake.forged-token.0021~{REFRESH_TOKEN}~{EXPIRES_AT}"
    for path in ("/api/evenings", f"/api/evenings/{NEWER}"):
        status, headers, body = _call(app, "GET", path, cookie=forged)
        assert (status, json.loads(body)) == (401, {"detail": "AccessDenied"})
        assert [(morsel.value, morsel["max-age"]) for morsel in _cookies(headers)] == [("", "0")]
    assert auth.requests == []


@pytest.mark.parametrize(("left", "refreshes"), [(59, 1), (60, 0)])
def test_a_token_with_under_a_minute_left_counts_as_expired(left: int, refreshes: int) -> None:
    """A request reads Storage for a few seconds after the check, so a token that could lapse
    meanwhile is refreshed first: 59 s left is refreshed, 60 s is not."""
    now = 1_800_000_000  # 2027-01-15T08:00:00Z
    app, auth, _ = _project(clock=lambda: datetime.fromtimestamp(now, UTC))
    cookie = f"{USER_TOKEN}~{REFRESH_TOKEN}~{now + left}"
    status, headers, _ = _call(app, "GET", "/api/health", cookie=cookie)
    assert (status, len(auth.requests), len(_cookies(headers))) == (200, refreshes, refreshes)


# --- sign-up --------------------------------------------------------------------------------------


def test_a_sign_up_sends_only_the_email_and_the_password_and_starts_no_session() -> None:
    """Auth's sign-up with the publishable key and the two fields alone. With Confirm email off
    Auth answers a session; the API keeps none of it: no cookie and an empty body."""
    app, auth, storage = _project()
    credentials = {"email": NEW_EMAIL, "password": NEW_PASSWORD}
    status, headers, body = _call(app, "POST", "/api/signup", body=credentials)
    assert (status, body, _cookies(headers)) == (204, b"", [])
    [(method, url, sent, data)] = auth.requests
    assert (method, url) == ("POST", f"{PROJECT_URL}/auth/v1/signup")
    assert (sent["apikey"], json.loads(data)) == (PUBLISHABLE_KEY, credentials)
    assert "authorization" not in sent
    assert storage.requests == []


@pytest.mark.parametrize("code", ["signup_disabled", "user_already_exists", "weak_password"])
def test_a_refused_sign_up_reaches_the_page_as_its_status_and_code(code: str) -> None:
    app, _, _ = _project(refused={NEW_EMAIL: (422, code)})
    credentials = {"email": NEW_EMAIL, "password": NEW_PASSWORD}
    status, headers, body = _call(app, "POST", "/api/signup", body=credentials)
    assert (status, json.loads(body), _cookies(headers)) == (422, {"detail": code}, [])


# --- log out and the session check -------------------------------------------------------------


def test_a_log_out_ends_the_session_at_supabase_and_clears_the_cookie() -> None:
    """Auth's logout of this browser's session alone (`scope=local`), the access token as the
    bearer beside the publishable key and no body; the cookie is cleared on /api."""
    app, auth, storage = _project()
    status, headers, body = _call(app, "POST", "/api/logout", cookie=SESSION)
    assert (status, body) == (204, b"")
    [(method, url, sent, data)] = auth.requests
    assert (method, url, data) == ("POST", f"{PROJECT_URL}/auth/v1/logout?scope=local", b"")
    assert (sent["apikey"], sent["authorization"]) == (PUBLISHABLE_KEY, f"Bearer {USER_TOKEN}")
    [cookie] = _cookies(headers)
    assert (cookie.value, cookie["max-age"], cookie["path"]) == ("", "0", "/api")
    assert storage.requests == []


def test_a_log_out_refreshes_an_expired_token_first_since_auth_refuses_one() -> None:
    """Auth's logout refuses an expired access token (HTTP 403 `bad_jwt`), which would leave
    the session alive: the refresh grant comes first, then the logout with the new token."""
    app, auth, _ = _project()
    expired = f"{EXPIRED_TOKEN}~{REFRESH_TOKEN}~{EXPIRED_AT}"
    status, headers, _ = _call(app, "POST", "/api/logout", cookie=expired)
    assert status == 204
    assert [(url, sent.get("authorization")) for _, url, sent, _ in auth.requests] == [
        (f"{PROJECT_URL}/auth/v1/token?grant_type=refresh_token", None),
        (f"{PROJECT_URL}/auth/v1/logout?scope=local", f"Bearer {USER_TOKEN}"),
    ]
    assert [(cookie.value, cookie["max-age"]) for cookie in _cookies(headers)] == [("", "0")]


@pytest.mark.parametrize(
    ("cookie", "status", "asked"),
    [
        (None, 204, 0),
        (f"{EXPIRED_TOKEN}~fake-refresh-0020~{EXPIRED_AT}", 204, 1),
        (f"{EXPIRED_TOKEN}~{REFRESH_TOKEN}~{EXPIRES_AT}", 204, 1),
    ],
    ids=["no-session", "refused-refresh", "refused-logout"],
)
def test_a_log_out_clears_the_cookie_whatever_auth_answers(
    cookie: str | None, status: int, asked: int
) -> None:
    """No session asks Auth nothing; a refused refresh or logout means the session is gone
    already."""
    app, auth, _ = _project()
    answered, headers, _ = _call(app, "POST", "/api/logout", cookie=cookie)
    assert (answered, len(auth.requests)) == (status, asked)
    assert [(morsel.value, morsel["max-age"]) for morsel in _cookies(headers)] == [("", "0")]


def test_a_log_out_auth_does_not_answer_still_clears_the_cookie_and_says_so() -> None:
    """HTTP 502: the session may live on at Supabase, but this browser holds it no longer."""
    app = create_production_app(ENVIRON, transport=_Broken())
    status, headers, _ = _call(app, "POST", "/api/logout", cookie=SESSION)
    assert status == 502
    assert [(morsel.value, morsel["max-age"]) for morsel in _cookies(headers)] == [("", "0")]


def test_the_session_check_answers_204_to_a_signed_in_browser_and_asks_supabase_nothing() -> None:
    app, auth, storage = _project()
    status, headers, body = _call(app, "GET", "/api/session", cookie=SESSION)
    assert (status, body, _cookies(headers)) == (204, b"", [])
    assert (auth.requests, storage.requests) == ([], [])


# --- the Supabase listing -------------------------------------------------------------------------


def test_the_supabase_listing_keeps_nothing_between_requests(
    sets: dict[str, dict[str, bytes]],
) -> None:
    """A store made for each request around the user's token would never hit the evening
    root's cache, and would grow it: every listing reads every set again, 1 + 7 x 2 requests
    each time, and the cache holds no more entries than before."""
    app, _, storage = _project()
    _store(storage, NEWER, sets["4-candidates"])
    _store(storage, OLDER, sets["3-market-closed"])
    held = _cached_entry.cache_info().currsize
    first = _call(app, "GET", "/api/evenings", cookie=SESSION)
    second = _call(app, "GET", "/api/evenings", cookie=SESSION)
    assert (first, len(storage.requests)) == (second, 30)
    assert _cached_entry.cache_info().currsize == held


def test_the_newest_route_answers_null_before_the_first_set_and_is_not_kept() -> None:
    app, _, storage = _project()
    status, headers, body = _call(app, "GET", "/api/evenings/newest", cookie=SESSION)
    assert (status, json.loads(body), len(storage.requests)) == (200, {"id": None}, 1)
    assert dict(headers)["cache-control"] == "no-store"


def test_the_listing_reads_one_page_of_twenty_sets_whatever_the_number_of_sets(
    sets: dict[str, dict[str, bytes]],
) -> None:
    """Twenty-one sets, the oldest refused. The first page: the newest twenty, 1 + 7 x 20 = 141
    requests, and `more`. A full last page, below the newest: twenty again, 141 more, no `more`.
    The page below the twentieth: the refused set with its reason, 1 + 7 = 8 more, no `more`."""
    app, _, storage = _project()
    names = [f"202610{day:02d}T201500.000001Z" for day in range(1, 22)]
    _store(storage, names[0], sets["1-refused"])
    for name in names[1:]:
        _store(storage, name, sets["4-candidates"])

    def page(query: str = "") -> tuple[list[tuple[str, str]], bool]:
        status, _, body = _call(app, "GET", f"/api/evenings{query}", cookie=SESSION)
        assert status == 200
        listing = json.loads(body)
        return [(entry["id"], entry["status"]) for entry in listing["evenings"]], listing["more"]

    newest = [(name, "accepted") for name in reversed(names[1:])]
    assert page() == (newest, True)
    assert len(storage.requests) == 141
    below_newest = page(f"?before={names[20]}")
    assert below_newest == ([*newest[1:], (names[0], "refused")], False)
    assert len(storage.requests) == 141 + 141
    assert page(f"?before={names[1]}") == ([(names[0], "refused")], False)
    assert len(storage.requests) == 141 + 141 + 8


@pytest.mark.parametrize(
    "before", ["..%2F..%2Fsecret", "zzz%2F..%2Fsecret", "%00secret", ""], ids=str
)
def test_a_listing_s_before_is_compared_and_reaches_no_request(
    before: str, sets: dict[str, dict[str, bytes]]
) -> None:
    """Whatever it holds, `before` only selects among the listing's names: no Storage request
    names it, and no text of it comes back."""
    app, _, storage = _project()
    _store(storage, NEWER, sets["4-candidates"])
    status, _, body = _call(app, "GET", f"/api/evenings?before={before}", cookie=SESSION)
    assert status == 200
    assert b"secret" not in body
    for _, url, _ in storage.requests:
        assert "secret" not in unquote(url)


class _Parallel(_FakeStorage):
    """Storage answering each request after 2 ms that holds each set's first read, its
    manifest, until eight of them have started, failing when that never happens within 5 s;
    records the peak of requests in flight at once."""

    def __init__(self) -> None:
        super().__init__(USER_TOKEN)
        self.lock = threading.Lock()
        self.eight = threading.Event()
        self.manifests = 0
        self.in_flight = 0
        self.peak = 0

    def https_open(self, request: urllib.request.Request) -> HTTPResponse:
        path = unquote(urlsplit(request.full_url).path)
        manifest = request.get_method() == "GET" and "/evenings/manifests/" in path
        with self.lock:
            self.in_flight += 1
            self.peak = max(self.peak, self.in_flight)
            self.manifests += manifest
            if self.manifests >= 8:
                self.eight.set()
        try:
            if manifest and not self.eight.wait(timeout=5):
                raise AssertionError("eight sets were never read at once")
            time.sleep(0.002)
            return super().https_open(request)
        finally:
            with self.lock:
                self.in_flight -= 1


def test_the_supabase_listing_reads_eight_sets_at_a_time_never_more(
    sets: dict[str, dict[str, bytes]],
) -> None:
    """Nine sets: eight are read at once and the ninth waits for one of them, so no more than
    eight Storage requests are ever in flight."""
    storage = _Parallel()
    app, _, _ = _project(storage=storage)
    names = [f"2026101{day}T201500.000001Z" for day in range(1, 10)]
    for name in names:
        _store(storage, name, sets["4-candidates"])
    status, _, body = _call(app, "GET", "/api/evenings", cookie=SESSION)
    assert status == 200
    assert [entry["id"] for entry in json.loads(body)["evenings"]] == names[::-1]
    assert (storage.peak, len(storage.requests)) == (8, 1 + 7 * 9)
