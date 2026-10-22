"""The API as the web project's function serves it at tradedss.com/api: the local app's routes
over the signed-in user's Supabase Storage. It needs `SUPABASE_URL` and
`SUPABASE_PUBLISHABLE_KEY` from the process environment, reads no local evening root and serves
no documentation.

A session lives in one cookie, `session` on `/api`, `HttpOnly`, `Secure` and `SameSite=Strict`,
holding `<access token>~<refresh token>~<expiry>`; page code never sees a token. Every route but
login, signup and logout answers 401 without one, before any request to Supabase.
"""

import logging
import os
import re
import urllib.request
from collections.abc import Awaitable, Callable, Mapping
from datetime import UTC, datetime, timedelta
from typing import Final

from fastapi import APIRouter, FastAPI, HTTPException, Request, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse, PlainTextResponse
from pydantic import BaseModel, ConfigDict, Field

from swing.api.routes import router
from swing.infrastructure.evenings import EveningStore, evening_store
from swing.infrastructure.settings import ConfigurationError
from swing.infrastructure.supabase import (
    AuthRefused,
    AuthSession,
    StorageError,
    SupabaseAuth,
    SupabaseEvenings,
    SupabaseStorage,
    TokenRefused,
)

URL_VARIABLE: Final = "SUPABASE_URL"
KEY_VARIABLE: Final = "SUPABASE_PUBLISHABLE_KEY"
COOKIE: Final = "session"
COOKIE_PATH: Final = "/api"
# Chrome keeps a cookie 400 days at most; it is set again at every refresh
COOKIE_SECONDS: Final = 400 * 24 * 60 * 60
# a request reads Storage for a few seconds after the check: a token that could lapse meanwhile
# is refreshed first
REFRESH_MARGIN: Final = timedelta(seconds=60)
OPEN: Final = frozenset({"/api/login", "/api/signup", "/api/logout"})
# RFC 6265's cookie-octet without `~`, the separator of the cookie's three parts
_COOKIE_PART: Final = re.compile(r"[\x21\x23-\x2b\x2d-\x3a\x3c-\x5b\x5d-\x7d]+")
_log: Final = logging.getLogger(__name__)


def create_production_app(
    environ: Mapping[str, str] = os.environ,
    *,
    transport: urllib.request.BaseHandler | None = None,
    clock: Callable[[], datetime] = lambda: datetime.now(UTC),
) -> FastAPI:
    """The production app; a ConfigurationError without either variable (an empty one is unset),
    a StorageError for a URL that is no project's."""
    values = {name: environ.get(name, "") for name in (URL_VARIABLE, KEY_VARIABLE)}
    missing = [name for name, value in values.items() if value == ""]
    if missing:
        raise ConfigurationError(f"{', '.join(missing)} not set in the process environment")
    url, apikey = values[URL_VARIABLE], values[KEY_VARIABLE]
    auth = SupabaseAuth(url, apikey, transport=transport)
    app = FastAPI(
        title="TradeDSS API", version="0.1.0", docs_url=None, redoc_url=None, openapi_url=None
    )
    app.include_router(router, prefix="/api")

    def user_store(request: Request) -> EveningStore:
        """The `evenings` bucket as the signed-in user's token may read it."""
        token = request.state.access_token
        return SupabaseEvenings(SupabaseStorage(url, apikey, token, transport=transport))

    app.dependency_overrides[evening_store] = user_store

    def due(session: AuthSession) -> bool:
        return datetime.fromtimestamp(session.expires_at, UTC) - clock() < REFRESH_MARGIN

    sessions = APIRouter()

    @sessions.post("/login", status_code=204)
    def login(credentials: Credentials) -> Response:
        """Auth's password grant; the tokens go to the cookie, never to the page."""
        try:
            session = auth.sign_in(credentials.email, credentials.password)
        except AuthRefused as refused:
            raise HTTPException(refused.status, detail=refused.code) from None
        response = _no_content()
        _keep(response, session)
        return response

    @sessions.post("/logout", status_code=204)
    def logout(request: Request) -> Response:
        """Auth's logout of this browser's session, an expired token refreshed first (Auth
        refuses one); the cookie is cleared whatever Auth answers, 502 when it gave none."""
        response = _no_content()
        session = _held(request.cookies.get(COOKIE))
        try:
            if session is not None:
                if due(session):
                    session = auth.refresh(session.refresh_token)
                auth.sign_out(session.access_token)
        except AuthRefused:
            pass  # the session has ended already
        except StorageError:
            response.status_code = 502
        _forget(response)
        return response

    @sessions.get("/session", status_code=204)
    def signed_in() -> Response:
        """The gate let the request through: this browser holds a session, renewed when due."""
        return _no_content()

    @sessions.post("/signup", status_code=204)
    def signup(credentials: Credentials) -> Response:
        """A new account through Auth's sign-up, the email and the password alone; no session."""
        try:
            auth.sign_up(credentials.email, credentials.password)
        except AuthRefused as refused:
            raise HTTPException(refused.status, detail=refused.code) from None
        return _no_content()

    app.include_router(sessions, prefix="/api")

    @app.middleware("http")
    async def gate(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        if request.url.path in OPEN:
            return await call_next(request)
        held = request.cookies.get(COOKIE)
        session = _held(held)
        if session is None:
            return _signed_out(cleared=held is not None)
        renewed = due(session)
        if renewed:
            try:
                session = await run_in_threadpool(auth.refresh, session.refresh_token)
            except AuthRefused as refused:
                # Auth's rate limit holds every request from the function's one address for a
                # while; the session itself lives on
                if refused.status == 429:
                    return _refused(refused.status, refused.code)
                return _signed_out(cleared=True)
        request.state.access_token = session.access_token
        try:
            response = await call_next(request)
        except TokenRefused as refused:
            return _signed_out(cleared=True, detail=refused.code)
        except Exception:
            if not renewed:
                raise
            # the old refresh token is spent: the new pair must reach the browser even now, or
            # its next request would spend the old one again and Auth would end the session
            _log.exception("the request failed after its session was renewed")
            response = PlainTextResponse("Internal Server Error", status_code=500)
        if renewed:
            _keep(response, session)
        return response

    return app


class Credentials(BaseModel):
    """The JSON object the session routes take: an email and a password, nothing else."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    email: str
    password: str = Field(repr=False)


def _keep(response: Response, session: AuthSession) -> None:
    """The session's cookie on the response, kept the longest a browser keeps one."""
    text = f"{session.access_token}~{session.refresh_token}~{session.expires_at}"
    if _held(text) != session:
        raise StorageError("Auth's tokens cannot be kept in a cookie")
    response.set_cookie(
        COOKIE,
        text,
        max_age=COOKIE_SECONDS,
        path=COOKIE_PATH,
        secure=True,
        httponly=True,
        samesite="strict",
    )


def _held(text: str | None) -> AuthSession | None:
    """The session a cookie holds; None for no cookie or any other text."""
    parts = (text or "").split("~")
    if len(parts) != 3 or not all(_COOKIE_PART.fullmatch(part) for part in parts):
        return None
    access_token, refresh_token, expiry = parts
    if not (expiry.isascii() and expiry.isdecimal()):
        return None
    return AuthSession(access_token, refresh_token, int(expiry))


def _no_content() -> Response:
    return Response(status_code=204, headers={"Cache-Control": "no-store"})


def _refused(status: int, detail: str) -> Response:
    return JSONResponse(
        {"detail": detail}, status_code=status, headers={"Cache-Control": "no-store"}
    )


def _signed_out(*, cleared: bool, detail: str = "not signed in") -> Response:
    response = _refused(401, detail)
    if cleared:
        _forget(response)
    return response


def _forget(response: Response) -> None:
    response.delete_cookie(COOKIE, path=COOKIE_PATH, secure=True, httponly=True, samesite="strict")
