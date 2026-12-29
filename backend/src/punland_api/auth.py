"""Sign-in with Google, the API's own sessions, and who a request is from.

The browser signs in with Google's OpenID Connect authorization-code redirect (no Google script
runs on the page). Google sends it back to <site>/auth/callback with a code, and the API trades
the code, with the client secret, for the Google ID token (a JWT), which it checks against
Google's published keys (signature, `aud` = our client id, `iss`, `exp`, the nonce the browser
asked for, a verified email). It answers with its own session: a short-lived token signed with
PUNLAND_SESSION_SECRET, which the browser sends back as `Authorization: Bearer`. It is a bearer
token, not a cookie, because the dev site (punland-dev.pages.dev) is cross-site to the API,
where a cookie would be a third-party cookie; and since a browser never attaches it on its own,
a cross-site request can't ride on it (no CSRF).

The Android app hands over the ID token itself (/auth/google/idtoken). A token Google issued to the
web client (its `azp`), as every website sign-in's is, was not asked for by the app and is refused
there. Each Google sign-in gives a session there once: the used ones are remembered in memory, and
tokens from before the API started are refused (UsedSignIns).

A player is the Google account's `sub`, never its email: saves and conversations are keyed by a
UUID derived from it (player_id), so the database holds no address or name. The session token
carries only `sub` and the site; the email and name go back to the browser once, for display.

The dev site (dev_origins, told apart by the browser's Origin header, which a page can't set)
is for Annie's collaborators: signing in there asks Annie whether the Google account is on its
ALLOWED_EMAILS (collaborators.py), and its sessions are marked `site=dev`. A request from the
dev site needs a dev session, and one from anywhere else a production one; each site keeps its
own saves.
"""

import hmac
import logging
import time
import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Annotated, Any

import httpx
import jwt
from fastapi import APIRouter, Depends, Header, HTTPException, Request
from pydantic import BaseModel, Field

from .collaborators import Collaborators

log = logging.getLogger(__name__)

GOOGLE_CERTS = "https://www.googleapis.com/oauth2/v3/certs"
GOOGLE_ISSUERS = frozenset({"accounts.google.com", "https://accounts.google.com"})
SESSION_ISSUER = "punland-api"
SESSION_AUDIENCE = "punland"
# Player ids are UUIDv5s of the account in this namespace; the browsers' old anonymous ids were
# UUIDv4s, so the two could never collide and migration 0005 could delete the old ones safely.
PLAYERS = uuid.UUID("0d7f5f8e-5b1e-4f0a-9a6e-3c2b1a0f9e8d")
KEYS_TTL = 3600.0
# A Google ID token is about 1 KB; anything far bigger is not one.
CREDENTIAL_MAX = 4096
# Seconds a Google ID token's times may be off from our clock.
LEEWAY = 30
# How long after the API starts its predecessor may still have been taking sign-ins: Railway sends
# requests to a new deploy only once it is healthy, within healthcheckTimeout (railway.toml).
SETTLE = 60
DEV, PROD = "dev", "prod"
# The detail a refused dev sign-in answers with; the browser shows its collaborators-only page.
DEV_ONLY = "dev-collaborators-only"


class Unavailable(Exception):
    """Google's keys couldn't be read: sign-in answers 503, not 401."""


@dataclass(frozen=True)
class Identity:
    sub: str
    email: str
    name: str
    # The ID token's own nonce, `iat` and `exp`: which sign-in it was issued for, and when.
    nonce: str
    issued: int
    expires: int
    # `azp`: the Google client that asked for the token; None when it names none.
    presenter: str | None


@dataclass(frozen=True)
class Account:
    """A signed-in player: the Google account and the site the session is for."""

    sub: str
    site: str

    @property
    def id(self) -> uuid.UUID:
        """The account, whichever site and slot: what per-account limits count."""
        return uuid.uuid5(PLAYERS, f"google:{self.sub}")

    def player(self, slot: int = 0) -> uuid.UUID:
        """The player id this account's save in `slot` on this site is stored under."""
        return uuid.uuid5(PLAYERS, f"google:{self.sub}:{self.site}:{slot}")


Fetch = Callable[[], Awaitable[dict[str, Any]]]


async def _fetch_google_keys() -> dict[str, Any]:
    async with httpx.AsyncClient(timeout=5.0) as client:
        res = await client.get(GOOGLE_CERTS)
        res.raise_for_status()
        return res.json()


class GoogleKeys:
    """Google's signing keys (a JWKS), cached for an hour, refetched for an unknown key id."""

    def __init__(
        self,
        fetch: Fetch = _fetch_google_keys,
        ttl: float = KEYS_TTL,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._fetch = fetch
        self._ttl = ttl
        self._clock = clock
        self._keys: dict[str, jwt.PyJWK] = {}
        self._read_at: float | None = None

    async def _refresh(self) -> None:
        try:
            data = await self._fetch()
            keys = jwt.PyJWKSet.from_dict(data).keys
        except Exception as error:
            raise Unavailable("google keys unreadable") from error
        self._keys = {k.key_id: k for k in keys if k.key_id}
        self._read_at = self._clock()

    async def key(self, kid: str) -> jwt.PyJWK | None:
        age = None if self._read_at is None else self._clock() - self._read_at
        # An unknown kid refetches too (Google rotates its keys), at most once a minute.
        if age is None or age >= self._ttl or (kid not in self._keys and age >= 60):
            await self._refresh()
        return self._keys.get(kid)


class InvalidToken(Exception):
    pass


async def verify_google(credential: str, client_id: str, keys: GoogleKeys, nonce: str) -> Identity:
    """The account a Google ID token is for; InvalidToken unless it is genuine and current.

    The token must carry `nonce`: the browser made it up for this sign-in, so a token
    issued for another sign-in (or another site using the same client) is refused.
    """
    try:
        header = jwt.get_unverified_header(credential)
    except jwt.PyJWTError as error:
        raise InvalidToken("not a JWT") from error
    kid = header.get("kid")
    if header.get("alg") != "RS256" or not isinstance(kid, str):
        raise InvalidToken("not a Google ID token")
    key = await keys.key(kid)
    if key is None:
        raise InvalidToken("unknown key")
    try:
        claims = jwt.decode(
            credential,
            key=key,
            algorithms=["RS256"],
            audience=client_id,
            options={"require": ["exp", "iat", "iss", "sub", "aud"]},
            leeway=LEEWAY,
        )
    except jwt.PyJWTError as error:
        raise InvalidToken(type(error).__name__) from error
    if claims.get("iss") not in GOOGLE_ISSUERS:
        raise InvalidToken("wrong issuer")
    if not hmac.compare_digest(str(claims.get("nonce", "")), nonce):
        raise InvalidToken("wrong nonce")
    email = claims.get("email")
    if not isinstance(email, str) or claims.get("email_verified") is not True:
        raise InvalidToken("no verified email")
    sub = claims.get("sub")
    if not isinstance(sub, str) or not sub:
        raise InvalidToken("no subject")
    name, presenter = claims.get("name"), claims.get("azp")
    return Identity(
        sub=sub,
        email=email,
        name=name if isinstance(name, str) else email,
        nonce=nonce,
        issued=int(claims["iat"]),
        expires=int(claims["exp"]),
        presenter=presenter if isinstance(presenter, str) else None,
    )


class UsedSignIns:
    """The Google sign-ins already used, so an ID token gives a session once.

    A sign-in is the account and the nonce of its verified token, not the token's text: the same
    token can be written in more than one way (base64 padding). Each is kept until its token
    expires. Kept in memory (the API is one process), so a token issued before this process was
    the one taking sign-ins can't be told from a used one and is refused: the player signs in again.
    """

    def __init__(self, settle: int = SETTLE, clock: Callable[[], float] = time.time) -> None:
        self._clock = clock
        self._since = int(clock()) + settle
        self._used: dict[tuple[str, str], int] = {}

    def spend(self, identity: Identity) -> str | None:
        """Marks the sign-in used; why it is refused when it may have been already, else None.

        Synchronous on purpose: check and mark can't interleave on the event loop.
        """
        now = self._clock()
        self._used = {k: until for k, until in self._used.items() if until > now}
        key = (identity.sub, identity.nonce)
        refusal = None
        if key in self._used:
            refusal = "already used"
        elif identity.issued < self._since:
            refusal = "issued before this process was taking sign-ins"
        self._used[key] = max(self._used.get(key, 0), identity.expires + LEEWAY)
        return refusal


def issue(secret: str, account: Account, hours: int, now: float | None = None) -> tuple[str, int]:
    """A session token for `account` and when it expires (epoch seconds)."""
    issued = int(time.time() if now is None else now)
    expires = issued + hours * 3600
    claims = {
        "iss": SESSION_ISSUER,
        "aud": SESSION_AUDIENCE,
        "sub": account.sub,
        "site": account.site,
        "iat": issued,
        "exp": expires,
    }
    return jwt.encode(claims, secret, algorithm="HS256"), expires


def read(secret: str, token: str) -> Account | None:
    """The account a session token is for; None if it isn't ours, or is expired or altered."""
    try:
        claims = jwt.decode(
            token,
            secret,
            algorithms=["HS256"],
            audience=SESSION_AUDIENCE,
            issuer=SESSION_ISSUER,
            options={"require": ["exp", "iat", "sub", "aud", "iss"]},
        )
    except jwt.PyJWTError:
        return None
    sub, site = claims.get("sub"), claims.get("site")
    if not isinstance(sub, str) or site not in (DEV, PROD):
        return None
    return Account(sub=sub, site=site)


GOOGLE_TOKEN = "https://oauth2.googleapis.com/token"  # noqa: S105 (a URL, not a secret)
CALLBACK_PATH = "/auth/callback"

Exchange = Callable[[str, str], Awaitable[str]]


class GoogleCode:
    """Trades an authorization code at Google's token endpoint for the ID token it stands for."""

    def __init__(self, client_id: str, client_secret: str, transport=None) -> None:
        self._client_id = client_id
        self._client_secret = client_secret
        self._transport = transport

    async def __call__(self, code: str, redirect_uri: str) -> str:
        try:
            async with httpx.AsyncClient(transport=self._transport, timeout=10.0) as client:
                res = await client.post(
                    GOOGLE_TOKEN,
                    data={
                        "code": code,
                        "client_id": self._client_id,
                        "client_secret": self._client_secret,
                        "redirect_uri": redirect_uri,
                        "grant_type": "authorization_code",
                    },
                )
        except httpx.HTTPError as error:
            raise Unavailable("google token endpoint unreachable") from error
        if res.status_code >= 500:
            raise Unavailable(f"google token endpoint answered {res.status_code}")
        if res.status_code != 200:
            # invalid_grant and the like: a used, expired or forged code.
            raise InvalidToken(f"code refused ({res.status_code})")
        try:
            token = res.json().get("id_token")
        except (ValueError, AttributeError) as error:
            raise Unavailable("google token endpoint answered no JSON object") from error
        if not isinstance(token, str):
            raise InvalidToken("no id_token")
        return token


@dataclass
class Auth:
    """What the routes need to sign people in and to tell who a request is from."""

    client_id: str | None
    secret: str | None
    hours: int
    dev_origins: tuple[str, ...]
    keys: GoogleKeys
    collaborators: Collaborators
    used: UsedSignIns
    # Google's code exchange (needs the client secret); None while it isn't set.
    exchange: Exchange | None = None
    # The sites Google may send a sign-in back to, at <site>/auth/callback.
    sites: tuple[str, ...] = ()
    # Local development and e2e only (never on Railway, never with PUNLAND_ENV=production).
    test_login: bool = False

    @property
    def configured(self) -> bool:
        return bool(self.client_id and self.secret and self.exchange)

    def site(self, origin: str | None) -> str:
        return DEV if origin in self.dev_origins else PROD


def _auth(request: Request) -> Auth:
    return request.app.state.auth


def current_account(
    request: Request,
    authorization: Annotated[str | None, Header()] = None,
    origin: Annotated[str | None, Header()] = None,
) -> Account:
    """The signed-in account a request is from; 401 without a valid session for its site."""
    auth = _auth(request)
    scheme, _, token = (authorization or "").partition(" ")
    account = (
        read(auth.secret, token.strip())
        if auth.secret and scheme.lower() == "bearer" and token.strip()
        else None
    )
    if account is None:
        raise HTTPException(401, "sign in first", headers={"WWW-Authenticate": "Bearer"})
    if account.site != auth.site(origin):
        raise HTTPException(401, "this session is for another site")
    return account


SignedIn = Annotated[Account, Depends(current_account)]


class GoogleSignIn(BaseModel):
    code: str = Field(min_length=1, max_length=CREDENTIAL_MAX, repr=False)
    nonce: str = Field(min_length=16, max_length=128)


class GoogleIdTokenSignIn(BaseModel):
    credential: str = Field(min_length=1, max_length=CREDENTIAL_MAX, repr=False)
    nonce: str = Field(min_length=16, max_length=128)


class TestSignIn(BaseModel):
    sub: str = Field(min_length=1, max_length=100, pattern=r"^[A-Za-z0-9_.-]+$")
    name: str = Field(default="Test player", max_length=60)


class Session(BaseModel):
    token: str
    expires_at: int
    name: str
    email: str
    site: str
    # An opaque id of the account (not the sub), for keying what the browser keeps of it.
    account: str


router = APIRouter()


@router.get("/auth/config")
def config(request: Request) -> dict[str, str | bool | None]:
    """The Google client id the browser signs in with; null while sign-in isn't set up."""
    auth = _auth(request)
    return {
        "google_client_id": auth.client_id if auth.configured else None,
        "test_login": auth.test_login and bool(auth.secret),
    }


def _session(auth: Auth, account: Account, name: str, email: str) -> Session:
    assert auth.secret is not None  # noqa: S101 (checked by the callers)
    token, expires = issue(auth.secret, account, auth.hours)
    return Session(
        token=token,
        expires_at=expires,
        name=name,
        email=email,
        site=account.site,
        account=str(account.player()),
    )


@router.post("/auth/test")
def test_sign_in(
    body: TestSignIn,
    request: Request,
    origin: Annotated[str | None, Header()] = None,
) -> Session:
    """A session without Google, for local development only (PUNLAND_TEST_LOGIN; see config.py)."""
    auth = _auth(request)
    if not auth.test_login or not auth.secret:
        raise HTTPException(404, "Not Found")
    account = Account(sub=f"test:{body.sub}", site=auth.site(origin))
    return _session(auth, account, body.name, "")


@router.post("/auth/google")
async def sign_in(
    body: GoogleSignIn,
    request: Request,
    origin: Annotated[str | None, Header()] = None,
) -> Session:
    """Trades Google's authorization code for a session (dev site: Annie's collaborators only).

    Google sent the browser back to <site>/auth/callback with the code; the API trades it, with
    the client secret, for the ID token, and checks that token as verify_google says.
    """
    auth = _auth(request)
    if not auth.configured or auth.client_id is None or auth.exchange is None:
        raise HTTPException(503, "sign-in is not set up")
    if origin is None or origin not in auth.sites:
        raise HTTPException(403, "sign-in is not open to this site")
    try:
        credential = await auth.exchange(body.code, origin + CALLBACK_PATH)
        identity = await verify_google(credential, auth.client_id, auth.keys, body.nonce)
    except Unavailable as error:
        raise HTTPException(503, "sign-in is unavailable") from error
    except InvalidToken as error:
        raise HTTPException(401, "not a valid Google sign-in") from error
    # Google trades a code once, so this token is new; it is spent so that nobody it reaches (Annie,
    # below) can trade it at /auth/google/idtoken.
    auth.used.spend(identity)
    site = auth.site(origin)
    if site == DEV and not await auth.collaborators.allowed(credential):
        raise HTTPException(403, DEV_ONLY)
    return _session(auth, Account(sub=identity.sub, site=site), identity.name, identity.email)


@router.post("/auth/google/idtoken")
async def sign_in_idtoken(
    body: GoogleIdTokenSignIn,
    request: Request,
    origin: Annotated[str | None, Header()] = None,
) -> Session:
    """Trades a Google ID token (native Android Credential Manager) for a session.

    Checks the ID token with the same verification as `/auth/google` (signature, `aud` = the
    existing web client id, `iss`, `exp`, `nonce`, verified email), and that an Android app asked
    for it: Google names the app's own client in `azp`, and the web client, or none, in a token
    from a website. A sign-in works here once.

    For production origins (such as `https://localhost`) or no Origin, issues a production session
    (`site=prod`). For dev origins (such as the dev Android app
    `https://punland-dev-app.interstellarai.net`), checks Annie's collaborator allow-list and issues
    a dev session (`site=dev`).
    """
    auth = _auth(request)
    if not auth.configured or auth.client_id is None:
        raise HTTPException(503, "sign-in is not set up")
    if origin is not None and origin not in auth.sites:
        raise HTTPException(403, "sign-in is not open to this site")
    try:
        identity = await verify_google(body.credential, auth.client_id, auth.keys, body.nonce)
        if identity.presenter in (None, auth.client_id):
            raise InvalidToken("not issued to an Android app")
        # Before Annie sees the token, so it is already worthless there.
        if refusal := auth.used.spend(identity):
            raise InvalidToken(refusal)
    except Unavailable as error:
        raise HTTPException(503, "sign-in is unavailable") from error
    except InvalidToken as error:
        log.warning("id token sign-in refused: %s", error)
        raise HTTPException(401, "not a valid Google sign-in") from error
    site = auth.site(origin)
    if site == DEV and not await auth.collaborators.allowed(body.credential):
        raise HTTPException(403, DEV_ONLY)
    return _session(auth, Account(sub=identity.sub, site=site), identity.name, identity.email)
