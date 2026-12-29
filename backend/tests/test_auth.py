"""Sign-in with Google and the API's sessions (accounts spec), against a fake Google.

The fake Google is an RSA key of our own: GoogleKeys is handed its public half as the JWKS, and
the tests sign ID tokens with the private half, so every check the API makes on a real token
(signature, aud, iss, exp, nonce, email_verified) runs for real. Its code exchange hands back the
ID token the code stands for (here the code is the token itself, and the redirect URI is noted).
"""

import asyncio
import json
import time
import tomllib
import uuid
from pathlib import Path

import httpx
import jwt
import pytest
from accounts import CLIENT_ID, SECRET, settings, signed_in
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient

from punland_api import auth, saves
from punland_api.app import create_app
from punland_api.collaborators import CHECK_PATH, Collaborators
from punland_api.config import Settings

KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
KID = "test-key"
ANDROID_CLIENT = "test-android.apps.googleusercontent.com"
NONCE = "a-nonce-of-sixteen-or-more"
PROD = "https://punland.interstellarai.net"
APP = "https://localhost"
DEV = "https://punland-dev.pages.dev"
DEV_APP = "https://punland-dev-app.interstellarai.net"
SAVE = {"version": 1, "room": "pub-interior", "savedAt": "2026-12-03T12:00:00.000Z"}


def jwks() -> dict:
    public = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(KEY.public_key()))
    return {"keys": [{**public, "kid": KID, "alg": "RS256", "use": "sig"}]}


def google_token(**overrides: object) -> str:
    """An ID token as the Android app gets it.

    A real website sign-in's names the web client in `azp`. Tests that take one token to both routes
    keep the Android client, so it is the record of used sign-ins that refuses it, not `azp`.
    """
    now = int(time.time())
    claims = {
        "iss": "https://accounts.google.com",
        "aud": CLIENT_ID,
        "azp": ANDROID_CLIENT,
        "sub": "1234567890",
        "email": "cat@example.com",
        "email_verified": True,
        "name": "Paws",
        "iat": now,
        "exp": now + 3600,
        "nonce": NONCE,
        **overrides,
    }
    claims = {k: v for k, v in claims.items() if v is not None}
    kid = str(overrides.get("kid_header", KID))
    claims.pop("kid_header", None)
    return jwt.encode(claims, KEY, algorithm="RS256", headers={"kid": kid})


async def fake_google() -> dict:
    return jwks()


async def google_down() -> dict:
    raise httpx.ConnectError("down")


def annie(allowed: set[str], calls: list[str] | None = None) -> Collaborators:
    """A fake Annie that answers the collaborator check from `allowed` (Google subs)."""

    def handle(request: httpx.Request) -> httpx.Response:
        assert request.url.path == CHECK_PATH
        credential = json.loads(request.content)["credential"]
        sub = jwt.decode(credential, options={"verify_signature": False})["sub"]
        if calls is not None:
            calls.append(sub)
        return httpx.Response(200, json={"allowed": sub in allowed})

    return Collaborators(transport=httpx.MockTransport(handle))


REDIRECTS: list[str] = []


async def fake_exchange(code: str, redirect_uri: str) -> str:
    REDIRECTS.append(redirect_uri)
    if code == "used-code":
        raise auth.InvalidToken("invalid_grant")
    return code


def app_client(
    tmp_path: Path | None = None, collaborators: Collaborators | None = None, used=None, **kw
):
    database = {"database_url": f"sqlite:///{tmp_path}/saves.db"} if tmp_path else {}
    return TestClient(
        create_app(
            settings(**database, **kw),
            keys=auth.GoogleKeys(fetch=fake_google),
            collaborators=collaborators or annie(set()),
            used=used or auth.UsedSignIns(settle=0),
            exchange=fake_exchange,
        )
    )


def sign_in(client: TestClient, token: str, origin: str = PROD, nonce: str = NONCE):
    return client.post(
        "/auth/google", headers={"Origin": origin}, json={"code": token, "nonce": nonce}
    )


def sign_in_idtoken(client: TestClient, token: str, origin: str | None = APP, nonce: str = NONCE):
    headers = {"Origin": origin} if origin is not None else {}
    return client.post(
        "/auth/google/idtoken", headers=headers, json={"credential": token, "nonce": nonce}
    )


def fresh_idtoken(client: TestClient, origin: str | None = APP, **claims: object):
    """A sign-in as the app makes it: a new nonce every time."""
    nonce = uuid.uuid4().hex
    return sign_in_idtoken(client, google_token(nonce=nonce, **claims), origin, nonce)


def bearer(session: dict, origin: str = PROD) -> dict[str, str]:
    return {"Authorization": f"Bearer {session['token']}", "Origin": origin}


# Requirement: Sign-in to play.


def test_signing_in_with_google_gives_a_session_for_the_account(tmp_path: Path) -> None:
    with app_client(tmp_path) as client:
        res = sign_in(client, google_token())
        assert res.status_code == 200
        session = res.json()
        assert session["name"] == "Paws" and session["email"] == "cat@example.com"
        assert session["site"] == "prod"
        assert client.put("/saves", headers=bearer(session), json=SAVE).status_code == 204
        # The session holds the account's sub and the site, nothing else about the person.
        claims = jwt.decode(session["token"], options={"verify_signature": False})
        assert claims["sub"] == "1234567890" and "email" not in claims and "name" not in claims


def test_the_same_save_on_another_device(tmp_path: Path) -> None:
    # Requirement: Sign-in to play, "The same save on another device": keyed by sub, not email.
    with app_client(tmp_path) as client:
        first = sign_in(client, google_token()).json()
        client.put("/saves", headers=bearer(first), json=SAVE)
        other = sign_in(client, google_token(email="renamed@example.com")).json()
        assert client.get("/saves", headers=bearer(other)).json() == SAVE
        stranger = sign_in(client, google_token(sub="999")).json()
        assert client.get("/saves", headers=bearer(stranger)).status_code == 204


def test_the_database_holds_no_email(tmp_path: Path) -> None:
    with app_client(tmp_path) as client:
        session = sign_in(client, google_token()).json()
        client.put("/saves", headers=bearer(session), json=SAVE)
    dump = (tmp_path / "saves.db").read_bytes()
    assert b"cat@example.com" not in dump and b"1234567890" not in dump


@pytest.mark.parametrize(
    "token",
    [
        pytest.param(lambda: google_token(aud="someone-else.apps.googleusercontent.com"), id="aud"),
        pytest.param(lambda: google_token(exp=int(time.time()) - 600), id="expired"),
        pytest.param(lambda: google_token(iss="https://evil.example"), id="iss"),
        pytest.param(lambda: google_token(kid_header="unknown-key"), id="kid"),
        pytest.param(lambda: google_token(email_verified=False), id="unverified"),
        pytest.param(lambda: google_token(nonce="another-nonce-entirely"), id="nonce"),
        pytest.param(lambda: google_token(nonce=None), id="no-nonce"),
        pytest.param(lambda: "not.a.jwt", id="garbage"),
        pytest.param(lambda: "used-code", id="refused-code"),
    ],
)
def test_a_bad_google_token_is_refused(token) -> None:
    with app_client() as client:
        assert sign_in(client, token()).status_code == 401


def test_a_token_signed_by_another_key_is_refused() -> None:
    other = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    now = int(time.time())
    forged = jwt.encode(
        {
            "iss": "accounts.google.com",
            "aud": CLIENT_ID,
            "sub": "1",
            "email": "a@b.c",
            "email_verified": True,
            "iat": now,
            "exp": now + 60,
            "nonce": NONCE,
        },
        other,
        algorithm="RS256",
        headers={"kid": KID},
    )
    with app_client() as client:
        assert sign_in(client, forged).status_code == 401


def test_sign_in_not_set_up() -> None:
    # Scenario: Sign-in not set up. No client id: the browser is told, and nothing signs in.
    unset = {"google_client_id": None, "test_login": False}
    for missing in ("google_client_id", "google_client_secret", "session_secret"):
        with TestClient(create_app(settings(**{missing: None}))) as client:
            assert client.get("/auth/config").json() == unset
            assert sign_in(client, google_token()).status_code == 503
    with TestClient(create_app(settings(session_secret=None))) as client:
        assert client.get("/saves", headers=signed_in()).status_code == 401


def test_a_short_session_secret_stops_the_start(monkeypatch: pytest.MonkeyPatch) -> None:
    short = "x" * 31
    monkeypatch.setenv("PUNLAND_SESSION_SECRET", short)
    with pytest.raises(ValueError, match="PUNLAND_SESSION_SECRET") as refused:
        create_app()
    assert short not in str(refused.value)

    # Bytes count, not characters.
    for long_enough in ("x" * 32, "é" * 16):
        monkeypatch.setenv("PUNLAND_SESSION_SECRET", long_enough)
        assert Settings.from_env().session_secret == long_enough

    monkeypatch.setenv("PUNLAND_SESSION_SECRET", "")
    assert Settings.from_env().session_secret is None


def test_the_config_names_the_client_id() -> None:
    with app_client() as client:
        config = client.get("/auth/config").json()
    assert config == {"google_client_id": CLIENT_ID, "test_login": False}


def test_the_code_is_traded_for_the_site_it_came_back_to() -> None:
    REDIRECTS.clear()
    with app_client(collaborators=annie({"1234567890"})) as client:
        assert sign_in(client, google_token()).status_code == 200
        assert sign_in(client, google_token(), origin=DEV).status_code == 200
        # Google sends sign-ins back only to the sites' own /auth/callback.
        other = sign_in(client, google_token(), origin="https://evil.example")
        assert other.status_code == 403
        assert client.post("/auth/google", json={"code": "x", "nonce": NONCE}).status_code == 403
    assert REDIRECTS == [f"{PROD}/auth/callback", f"{DEV}/auth/callback"]


def test_google_code_exchange_talks_to_google() -> None:
    seen: list[httpx.Request] = []

    def google(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        if b"code=good" in request.content:
            return httpx.Response(200, json={"id_token": "the.id.token"})
        if b"code=down" in request.content:
            return httpx.Response(503)
        return httpx.Response(400, json={"error": "invalid_grant"})

    code = auth.GoogleCode("cid", "csecret", transport=httpx.MockTransport(google))

    assert asyncio.run(code("good", f"{PROD}/auth/callback")) == "the.id.token"
    body = dict(x.split("=", 1) for x in seen[0].content.decode().split("&"))
    assert body["client_secret"] == "csecret"  # noqa: S105
    assert body["grant_type"] == "authorization_code"
    with pytest.raises(auth.InvalidToken):
        asyncio.run(code("bad", f"{PROD}/auth/callback"))
    with pytest.raises(auth.Unavailable):
        asyncio.run(code("down", f"{PROD}/auth/callback"))


def test_test_login_only_where_it_is_turned_on(monkeypatch: pytest.MonkeyPatch) -> None:
    # Local development signs in without Google; never on Railway or in production.
    with app_client(test_login=True) as client:
        assert client.get("/auth/config").json()["test_login"] is True
        res = client.post("/auth/test", json={"sub": "dev-cat"})
        assert res.status_code == 200
        assert client.get("/saves", headers=bearer(res.json())).status_code == 503
    with app_client() as client:
        assert client.post("/auth/test", json={"sub": "dev-cat"}).status_code == 404
    monkeypatch.setenv("PUNLAND_TEST_LOGIN", "1")
    assert Settings.from_env().test_login is True
    monkeypatch.setenv("RAILWAY_ENVIRONMENT_ID", "x")
    assert Settings.from_env().test_login is False
    monkeypatch.delenv("RAILWAY_ENVIRONMENT_ID")
    monkeypatch.setenv("PUNLAND_ENV", "production")
    assert Settings.from_env().test_login is False


def test_google_unreachable_is_503() -> None:
    app = create_app(settings(), keys=auth.GoogleKeys(fetch=google_down), exchange=fake_exchange)
    with TestClient(app) as client:
        assert sign_in(client, google_token()).status_code == 503


def test_google_keys_are_cached() -> None:
    fetched: list[int] = []

    async def counting() -> dict:
        fetched.append(1)
        return jwks()

    app = create_app(settings(), keys=auth.GoogleKeys(fetch=counting), exchange=fake_exchange)
    with TestClient(app) as client:
        for _ in range(3):
            assert sign_in(client, google_token()).status_code == 200
    assert len(fetched) == 1


def test_sessions_that_are_not_ours_are_refused(tmp_path: Path) -> None:
    with app_client(tmp_path) as client:
        session = sign_in(client, google_token()).json()
        token = session["token"]
        tampered = token[:-4] + ("AAAA" if not token.endswith("AAAA") else "BBBB")
        forged, _ = auth.issue(
            "another-secret-0123456789abcdef-xyz", auth.Account("1234567890", "prod"), 1
        )
        expired, _ = auth.issue(
            SECRET, auth.Account("1234567890", "prod"), 1, now=time.time() - 7200
        )
        for bad in (tampered, forged, expired, google_token()):
            res = client.get("/saves", headers={"Authorization": f"Bearer {bad}"})
            assert res.status_code == 401
        # The old anonymous header is no longer a player.
        anonymous = {"X-Player-Id": str(uuid.uuid4())}
        assert client.put("/saves", headers=anonymous, json=SAVE).status_code == 401


# Requirement: Dev site for collaborators.


def test_a_collaborator_signs_in_on_the_dev_site(tmp_path: Path) -> None:
    calls: list[str] = []
    with app_client(tmp_path, collaborators=annie({"1234567890"}, calls)) as client:
        res = sign_in(client, google_token(), origin=DEV)
        assert res.status_code == 200 and res.json()["site"] == "dev"
        assert calls == ["1234567890"]
        dev = res.json()
        assert client.put("/saves", headers=bearer(dev, DEV), json=SAVE).status_code == 204
        # The dev site's saves are its own: production's are apart.
        prod = sign_in(client, google_token()).json()
        assert calls == ["1234567890"]  # production never asks Annie
        assert client.get("/saves", headers=bearer(prod)).status_code == 204
        # And each site's session works only from its own site.
        assert client.get("/saves", headers=bearer(dev, PROD)).status_code == 401
        assert client.get("/saves", headers=bearer(prod, DEV)).status_code == 401


def test_someone_not_on_the_dev_allowlist_is_refused() -> None:
    with app_client(collaborators=annie({"someone-else"})) as client:
        res = sign_in(client, google_token(), origin=DEV)
    assert res.status_code == 403
    assert res.json()["detail"] == auth.DEV_ONLY


def test_annie_unreachable_refuses_dev_sign_in() -> None:
    def down(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("down")

    refusing = [
        Collaborators(transport=httpx.MockTransport(down)),
        Collaborators(transport=httpx.MockTransport(lambda r: httpx.Response(500))),
        Collaborators(transport=httpx.MockTransport(lambda r: httpx.Response(200, text="yes"))),
    ]
    for collaborators in refusing:
        with app_client(collaborators=collaborators) as client:
            assert sign_in(client, google_token(), origin=DEV).status_code == 403


# Requirement: Bringing a game from before sign-in.


def test_importing_the_old_game_brings_its_conversations(tmp_path: Path) -> None:
    old = uuid.uuid4()
    with app_client(tmp_path) as client:
        engine = client.app.state.saves_engine
        saves.store(engine, old, {"version": 1, "room": "opening"})
        saves.upsert(
            engine, saves.conversations, {"player_id": old, "character": "cop", "state": {"a": 1}}
        )
        session = sign_in(client, google_token()).json()
        res = client.post(
            "/saves/import", headers=bearer(session), json={"player": str(old), "game": SAVE}
        )
        assert res.status_code == 204
        assert client.get("/saves", headers=bearer(session)).json() == SAVE
        account = auth.Account("1234567890", "prod").player()
        with engine.connect() as connection:
            moved = connection.execute(
                saves.conversations.select().where(saves.conversations.c.player_id == account)
            ).all()
            left = connection.execute(
                saves.saves.select().where(saves.saves.c.player_id == old)
            ).all()
        assert [row.character for row in moved] == ["cop"]
        assert left == []


def test_importing_takes_the_server_copy_when_the_browser_has_none(tmp_path: Path) -> None:
    old = uuid.uuid4()
    with app_client(tmp_path) as client:
        saves.store(client.app.state.saves_engine, old, SAVE)
        session = sign_in(client, google_token()).json()
        res = client.post("/saves/import", headers=bearer(session), json={"player": str(old)})
        assert res.status_code == 204
        assert client.get("/saves", headers=bearer(session)).json() == SAVE
        again = client.post("/saves/import", headers=bearer(session), json={"player": str(old)})
        assert again.status_code == 404


def test_only_an_old_anonymous_id_can_be_imported(tmp_path: Path) -> None:
    with app_client(tmp_path) as client:
        victim = auth.Account("victim-sub", "prod").player()
        saves.store(client.app.state.saves_engine, victim, SAVE)
        session = sign_in(client, google_token()).json()
        for player in (str(victim), "nope", None):
            res = client.post("/saves/import", headers=bearer(session), json={"player": player})
            assert res.status_code == 422
        assert saves.load(client.app.state.saves_engine, victim) == SAVE
        assert client.post("/saves/import", json={"player": str(uuid.uuid4())}).status_code == 401


# Requirement: Limits per account.


def test_save_writes_are_limited_per_account_across_addresses(tmp_path: Path) -> None:
    app = create_app(
        settings(
            database_url=f"sqlite:///{tmp_path}/saves.db",
            account_save_burst=3,
            account_saves_per_minute=3,
        )
    )
    me = signed_in("one-account")
    with TestClient(app, client=("198.51.100.1", 1)) as home:
        work = TestClient(app, client=("198.51.100.2", 1))
        codes = [home.put("/saves", headers=me, json=SAVE).status_code for _ in range(2)]
        codes += [work.put("/saves", headers=me, json=SAVE).status_code for _ in range(2)]
        assert codes == [204, 204, 204, 429]
        # Another account is not affected, and reading is not a write.
        assert work.put("/saves", headers=signed_in("another"), json=SAVE).status_code == 204
        assert home.get("/saves", headers=me).status_code == 200


def test_accounts_from_one_address_share_its_limit(tmp_path: Path) -> None:
    app = create_app(settings(database_url=f"sqlite:///{tmp_path}/saves.db"))
    with TestClient(app) as client:
        codes = [
            client.put("/saves", headers=signed_in(f"account-{i}"), json=SAVE).status_code
            for i in range(21)
        ]
    # 20 new players' saves per address per day (the per-address limit), whoever signs in.
    assert codes[:20] == [204] * 20 and codes[20] == 429


def test_save_size_and_slots_are_limited(tmp_path: Path) -> None:
    with app_client(tmp_path, max_save_bytes=1024, save_slots=2) as client:
        me = signed_in("sizes")
        assert client.put("/saves", headers=me, json={"x": "y" * 2000}).status_code == 413
        assert client.put("/saves?slot=1", headers=me, json=SAVE).status_code == 204
        assert client.get("/saves", headers=me).status_code == 204
        assert client.get("/saves?slot=1", headers=me).json() == SAVE
        assert client.put("/saves?slot=2", headers=me, json=SAVE).status_code == 422
        assert client.put("/saves?slot=-1", headers=me, json=SAVE).status_code == 422


def test_chat_turns_are_limited_per_account() -> None:
    calls: list[object] = []

    async def model(messages: object) -> str:
        calls.append(messages)
        return json.dumps({"line": "Hm.", "options": ["a", "b", "c"]})

    app = create_app(settings(account_turns_per_day=2), model=model, rules=[])
    me = signed_in("chatty")
    with TestClient(app) as client:
        turn = {"character": "cop", "state": {"plan": {}}}
        for _ in range(3):
            res = client.post("/dialogue/turn", headers=me, json=turn)
            assert res.status_code == 200
        assert len(calls) == 2
        client.post("/dialogue/turn", headers=signed_in("other"), json=turn)
        assert len(calls) == 3


# Requirement: Spending limits (scenario: Playtesting on the dev site).


def test_the_dev_site_has_its_own_ten_times_larger_allowance() -> None:
    calls: list[object] = []

    async def model(messages: object) -> str:
        calls.append(messages)
        return json.dumps({"line": "Hm.", "options": ["a", "b", "c"]})

    app = create_app(
        settings(account_turns_per_day=2, account_model_calls=2), model=model, rules=[]
    )
    with TestClient(app) as client:
        turn = {"character": "cop", "state": {"plan": {}}}
        live = signed_in("chatty")
        for _ in range(2):
            client.post("/dialogue/turn", headers=live, json=turn)
        assert len(calls) == 2
        # Live turns spent: the dev site's session, the same account, still has 20 of its own.
        dev = signed_in("chatty", site=auth.DEV)
        for _ in range(21):
            client.post("/dialogue/turn", headers=dev, json=turn)
        assert len(calls) == 22
        # And the dev site's turns spent none of the live site's.
        client.post("/dialogue/turn", headers=live, json=turn)
        assert len(calls) == 22


# Requirement: Sign-in in the Android app (POST /auth/google/idtoken).


def test_signing_in_with_id_token_gives_a_prod_session_and_shares_saves(tmp_path: Path) -> None:
    with app_client(tmp_path) as client:
        web = sign_in(client, google_token()).json()
        assert client.put("/saves", headers=bearer(web), json=SAVE).status_code == 204
        res = fresh_idtoken(client, origin=APP)
        assert res.status_code == 200
        app_session = res.json()
        assert app_session["site"] == "prod"
        assert app_session["name"] == "Paws" and app_session["email"] == "cat@example.com"
        assert app_session["account"] == web["account"]
        # App origin https://localhost is treated as prod (never dev) and resumes the same save.
        assert client.get("/saves", headers=bearer(app_session, APP)).json() == SAVE
        assert client.get("/saves", headers=bearer(app_session, DEV)).status_code == 401


@pytest.mark.parametrize(
    "token",
    [
        pytest.param(lambda: google_token(aud="someone-else.apps.googleusercontent.com"), id="aud"),
        pytest.param(lambda: google_token(nonce="another-nonce-entirely"), id="nonce"),
        pytest.param(lambda: google_token(nonce=None), id="no-nonce"),
        pytest.param(lambda: google_token(exp=int(time.time()) - 600), id="expired"),
        pytest.param(lambda: google_token(iss="https://evil.example"), id="iss"),
        pytest.param(lambda: google_token(kid_header="unknown-key"), id="kid"),
        pytest.param(lambda: google_token(email_verified=False), id="unverified"),
        pytest.param(lambda: "not.a.jwt", id="garbage"),
    ],
)
def test_id_token_sign_in_refuses_bad_tokens(token) -> None:
    with app_client() as client:
        assert sign_in_idtoken(client, token()).status_code == 401


def test_id_token_sign_in_issues_dev_session_for_collaborator_and_refuses_others(
    tmp_path: Path,
) -> None:
    # Requirement: Sign-in in the Android app (dev variant uses DEV_APP origin -> site=dev).
    calls: list[str] = []
    with app_client(tmp_path, collaborators=annie({"1234567890"}, calls)) as client:
        # Unknown origin is always refused.
        assert fresh_idtoken(client, origin="https://evil.example").status_code == 403
        # Collaborator signing in from the dev Android app (or dev site) gets a dev session.
        dev_res = fresh_idtoken(client, origin=DEV_APP)
        assert dev_res.status_code == 200
        dev_session = dev_res.json()
        assert dev_session["site"] == "dev"
        assert calls == ["1234567890"]
        # Dev app session works on dev-only routes and keeps dev saves apart from prod.
        assert (
            client.put("/saves", headers=bearer(dev_session, DEV_APP), json=SAVE).status_code == 204
        )
        assert (
            client.post(
                "/dialogue/prompt",
                headers=bearer(dev_session, DEV_APP),
                json={"character": "bartender", "reply": "Hi.", "state": {"plan": {}}},
            ).status_code
            == 200
        )
        # Non-collaborator is refused with DEV_ONLY on dev origins.
        stranger = fresh_idtoken(client, origin=DEV_APP, sub="not-a-collab")
        assert stranger.status_code == 403
        assert stranger.json()["detail"] == auth.DEV_ONLY
        stranger_web_dev = fresh_idtoken(client, origin=DEV, sub="not-a-collab")
        assert stranger_web_dev.status_code == 403
        assert stranger_web_dev.json()["detail"] == auth.DEV_ONLY
        # Prod app origin stays site=prod (no collaborator check) and has separate saves.
        prod_app = fresh_idtoken(client, origin=APP)
        assert prod_app.status_code == 200 and prod_app.json()["site"] == "prod"
        assert client.get("/saves", headers=bearer(prod_app.json(), APP)).status_code == 204
        assert (
            client.post(
                "/dialogue/prompt",
                headers=bearer(prod_app.json(), APP),
                json={"character": "bartender", "reply": "Hi."},
            ).status_code
            == 403
        )
        # Allowed with no Origin header as well (e.g. non-WebView native client), always site=prod.
        res = fresh_idtoken(client, origin=None)
        assert res.status_code == 200 and res.json()["site"] == "prod"


def test_a_used_google_sign_in_is_refused() -> None:
    # Scenario: Used Google sign-in refused.
    with app_client(collaborators=annie({"1234567890"})) as client:
        token = google_token()
        assert sign_in_idtoken(client, token).status_code == 200
        # Nor written another way (padded base64 is the same signature), nor from another origin.
        for again in (token, token + "=="):
            for origin in (APP, DEV_APP, None):
                assert sign_in_idtoken(client, again, origin=origin).status_code == 401
        # The player's next sign-in is a new one.
        assert fresh_idtoken(client).status_code == 200


@pytest.mark.parametrize("first", [sign_in, sign_in_idtoken])
def test_a_google_token_annie_was_sent_is_refused(first) -> None:
    # Scenario: Used Google sign-in refused. Spent before Annie is asked, so even a sign-in she
    # refuses leaves nothing to trade.
    with app_client(collaborators=annie(set())) as client:
        token = google_token()
        assert first(client, token, origin=DEV).status_code == 403
        assert sign_in_idtoken(client, token, origin=None).status_code == 401


def test_a_used_google_sign_in_is_refused_after_a_restart() -> None:
    # Scenario: Used Google sign-in refused (after the API restarts).
    now = time.time()
    token = google_token()
    with app_client(used=auth.UsedSignIns(settle=0, clock=lambda: now)) as client:
        assert sign_in_idtoken(client, token).status_code == 200
    with app_client(used=auth.UsedSignIns(clock=lambda: now)) as client:
        assert sign_in_idtoken(client, token).status_code == 401
        # The website's sign-in, whose token the API itself gets from Google, isn't held up.
        assert sign_in(client, google_token()).status_code == 200
    with app_client(used=auth.UsedSignIns(clock=lambda: now - auth.SETTLE - 1)) as client:
        assert fresh_idtoken(client).status_code == 200


@pytest.mark.parametrize("azp", [CLIENT_ID, None])
def test_a_token_the_app_did_not_ask_for_is_refused(azp) -> None:
    # Scenario: A token from a website sign-in refused.
    with app_client() as client:
        assert fresh_idtoken(client, azp=azp).status_code == 401
        assert sign_in(client, google_token(azp=azp)).status_code == 200


def test_a_token_used_on_the_website_is_refused() -> None:
    # Scenario: Used Google sign-in refused (on the production website).
    with app_client() as client:
        token = google_token()
        assert sign_in(client, token).status_code == 200
        assert sign_in_idtoken(client, token).status_code == 401


def test_a_used_google_sign_in_is_refused_until_its_token_expires() -> None:
    # Scenario: Used Google sign-in refused (for as long as its token would verify).
    now = int(time.time())
    clock = [float(now)]
    token = google_token(iat=now, exp=now + 3600)
    with app_client(used=auth.UsedSignIns(settle=0, clock=lambda: clock[0])) as client:
        assert sign_in_idtoken(client, token).status_code == 200
        clock[0] = now + 3600 + auth.LEEWAY - 1
        assert sign_in_idtoken(client, token).status_code == 401


def test_settle_covers_railways_healthcheck_timeout() -> None:
    # Scenario: Used Google sign-in refused (before the backend restarted).
    railway = tomllib.loads((Path(__file__).parents[1] / "railway.toml").read_text())
    assert railway["deploy"]["healthcheckTimeout"] <= auth.SETTLE


def test_id_token_sign_in_unavailable_when_unset_or_google_down() -> None:
    for missing in ("google_client_id", "google_client_secret", "session_secret"):
        with TestClient(create_app(settings(**{missing: None}))) as client:
            assert sign_in_idtoken(client, google_token()).status_code == 503
    app = create_app(settings(), keys=auth.GoogleKeys(fetch=google_down), exchange=fake_exchange)
    with TestClient(app) as client:
        assert sign_in_idtoken(client, google_token()).status_code == 503


def test_google_key_rotation_and_expiry() -> None:
    now = [0.0]
    fetched: list[int] = []
    served = {"kid": KID, "down": False}

    async def fetch() -> dict:
        fetched.append(1)
        if served["down"]:
            raise httpx.ConnectError("down")
        return {"keys": [{**jwks()["keys"][0], "kid": served["kid"]}]}

    keys = auth.GoogleKeys(fetch=fetch, clock=lambda: now[0])

    def key(kid: str):
        return asyncio.run(keys.key(kid))

    assert key(KID) is not None and len(fetched) == 1
    # Google rotates: an unknown kid refetches, but no sooner than a minute after the last read.
    served["kid"] = "new-key"
    now[0] = 59
    assert key("new-key") is None and len(fetched) == 1
    now[0] = 60
    assert key("new-key") is not None and len(fetched) == 2
    assert key(KID) is None
    now[0] = 60 + 3599
    assert key("new-key") is not None and len(fetched) == 2
    # Expired keys are not trusted when they can't be refetched.
    served["down"] = True
    now[0] = 60 + 3600
    with pytest.raises(auth.Unavailable):
        key("new-key")
    served["down"] = False
    assert key("new-key") is not None


@pytest.mark.parametrize(
    ("algorithm", "key"),
    [("none", None), ("HS256", "not-googles-key-0123456789abcdefgh")],
)
def test_an_id_token_not_signed_with_rs256_is_refused(algorithm: str, key: str | None) -> None:
    claims = jwt.decode(google_token(), options={"verify_signature": False})
    token = jwt.encode(claims, key, algorithm=algorithm, headers={"kid": KID})
    with app_client() as client:
        assert sign_in(client, token).status_code == 401


def test_sessions_with_wrong_claims_or_scheme_are_refused(tmp_path: Path) -> None:
    now = int(time.time())
    claims = {
        "iss": auth.SESSION_ISSUER,
        "aud": auth.SESSION_AUDIENCE,
        "sub": "1234567890",
        "site": "prod",
        "iat": now,
        "exp": now + 3600,
    }

    def signed(payload: dict) -> str:
        return jwt.encode(payload, SECRET, algorithm="HS256")

    def without(name: str) -> dict:
        return {k: v for k, v in claims.items() if k != name}

    valid = signed(claims)
    refused = {
        "wrong iss": f"Bearer {signed({**claims, 'iss': 'someone-else'})}",
        "wrong aud": f"Bearer {signed({**claims, 'aud': 'someone-else'})}",
        "other site": f"Bearer {signed({**claims, 'site': 'other'})}",
        "no site": f"Bearer {signed(without('site'))}",
        "no sub": f"Bearer {signed(without('sub'))}",
        "no exp": f"Bearer {signed(without('exp'))}",
        "basic scheme": f"Basic {valid}",
        "no scheme": valid,
        "no token": "Bearer ",
    }
    with app_client(tmp_path) as client:

        def get(authorization: str) -> int:
            headers = {"Authorization": authorization, "Origin": PROD}
            return client.get("/saves", headers=headers).status_code

        assert get(f"Bearer {valid}") == 204
        assert get(f"bearer {valid}") == 204
        for why, authorization in refused.items():
            assert get(authorization) == 401, why


def test_only_a_plain_yes_from_annie_admits_to_the_dev_site() -> None:
    def dev_sign_in(handler):
        collaborators = Collaborators(transport=httpx.MockTransport(handler))
        with app_client(collaborators=collaborators) as client:
            return sign_in(client, google_token(), origin=DEV)

    def answering(body: object):
        return lambda request: httpx.Response(200, json=body)

    assert dev_sign_in(answering({"allowed": True})).status_code == 200
    for body in ({"allowed": "true"}, {"allowed": 1}, [{"allowed": True}], {}):
        res = dev_sign_in(answering(body))
        assert res.status_code == 403, body
        assert res.json()["detail"] == auth.DEV_ONLY

    paths: list[str] = []

    def redirecting(request: httpx.Request) -> httpx.Response:
        paths.append(request.url.path)
        if request.url.path == CHECK_PATH:
            return httpx.Response(302, headers={"Location": "/yes"})
        return httpx.Response(200, json={"allowed": True})

    res = dev_sign_in(redirecting)
    assert res.status_code == 403 and res.json()["detail"] == auth.DEV_ONLY
    assert paths == [CHECK_PATH]


def unreachable(request: httpx.Request) -> httpx.Response:
    raise httpx.ConnectError("down")


@pytest.mark.parametrize(
    ("google", "error"),
    [
        pytest.param(unreachable, auth.Unavailable, id="unreachable"),
        pytest.param(
            lambda r: httpx.Response(200, html="<p>oops</p>"), auth.Unavailable, id="html"
        ),
        pytest.param(lambda r: httpx.Response(200, json=["x"]), auth.Unavailable, id="list"),
        pytest.param(lambda r: httpx.Response(200, json={}), auth.InvalidToken, id="empty"),
        pytest.param(
            lambda r: httpx.Response(200, json={"id_token": 1}), auth.InvalidToken, id="number"
        ),
    ],
)
def test_an_odd_answer_from_google_is_not_a_crash(google, error: type[Exception]) -> None:
    code = auth.GoogleCode("cid", "csecret", transport=httpx.MockTransport(google))
    with pytest.raises(error):
        asyncio.run(code("good", f"{PROD}/auth/callback"))


def conversation_states(engine, player: uuid.UUID) -> dict[str, dict]:
    with engine.connect() as connection:
        rows = connection.execute(
            saves.conversations.select().where(saves.conversations.c.player_id == player)
        ).all()
    return {row.character: row.state for row in rows}


def store_conversation(engine, player: uuid.UUID, character: str, state: dict) -> None:
    saves.upsert(
        engine, saves.conversations, {"player_id": player, "character": character, "state": state}
    )


def test_importing_keeps_the_accounts_own_conversations(tmp_path: Path) -> None:
    old = uuid.uuid4()
    account = auth.Account("1234567890", "prod").player()
    with app_client(tmp_path) as client:
        engine = client.app.state.saves_engine
        saves.store(engine, old, {"version": 1, "room": "opening"})
        store_conversation(engine, account, "cop", {"from": "account"})
        store_conversation(engine, old, "cop", {"from": "old"})
        store_conversation(engine, old, "bartender", {"from": "old"})
        session = sign_in(client, google_token()).json()
        res = client.post(
            "/saves/import", headers=bearer(session), json={"player": str(old), "game": SAVE}
        )
        assert res.status_code == 204
        assert conversation_states(engine, account) == {
            "cop": {"from": "account"},
            "bartender": {"from": "old"},
        }
        assert conversation_states(engine, old) == {}


@pytest.mark.parametrize(
    ("game", "status"),
    [
        pytest.param("text", 422, id="text"),
        pytest.param([1], 422, id="list"),
        pytest.param({"x": "y" * 2000}, 413, id="too-big"),
    ],
)
def test_a_refused_import_changes_nothing(tmp_path: Path, game: object, status: int) -> None:
    old = uuid.uuid4()
    account = auth.Account("1234567890", "prod").player()
    old_save = {"version": 1, "room": "opening"}
    with app_client(tmp_path, max_save_bytes=1024) as client:
        engine = client.app.state.saves_engine
        saves.store(engine, old, old_save)
        store_conversation(engine, old, "cop", {"from": "old"})
        saves.store(engine, account, SAVE)
        session = sign_in(client, google_token()).json()
        res = client.post(
            "/saves/import", headers=bearer(session), json={"player": str(old), "game": game}
        )
        assert res.status_code == status
        assert saves.load(engine, account) == SAVE
        assert saves.load(engine, old) == old_save
        assert conversation_states(engine, old) == {"cop": {"from": "old"}}
