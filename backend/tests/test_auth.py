"""Sign-in with Google and the API's sessions (accounts spec), against a fake Google.

The fake Google is an RSA key of our own: GoogleKeys is handed its public half as the JWKS, and
the tests sign ID tokens with the private half, so every check the API makes on a real token
(signature, aud, iss, exp, nonce, email_verified) runs for real. Its code exchange hands back the
ID token the code stands for (here the code is the token itself, and the redirect URI is noted).
"""

import asyncio
import json
import time
import uuid
from pathlib import Path

import httpx
import jwt
import pytest
import sqlalchemy as sa
from accounts import CLIENT_ID, SECRET, settings, signed_in
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient

from punland_api import auth, saves
from punland_api.app import create_app
from punland_api.collaborators import CHECK_PATH, Collaborators
from punland_api.config import Settings

KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
KID = "test-key"
NONCE = "a-nonce-of-sixteen-or-more"
PROD = "https://punland.interstellarai.net"
APP = "https://localhost"
DEV = "https://punland-dev.pages.dev"
DEV_APP = "https://dev.punland.app"
SAVE = {"version": 1, "room": "pub-interior", "savedAt": "2026-12-03T12:00:00.000Z"}


def jwks() -> dict:
    public = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(KEY.public_key()))
    return {"keys": [{**public, "kid": KID, "alg": "RS256", "use": "sig"}]}


def google_token(**overrides: object) -> str:
    now = int(time.time())
    claims = {
        "iss": "https://accounts.google.com",
        "aud": CLIENT_ID,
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


def app_client(tmp_path: Path | None = None, collaborators: Collaborators | None = None, **kw):
    database = {"database_url": f"sqlite:///{tmp_path}/saves.db"} if tmp_path else {}
    return TestClient(
        create_app(
            settings(**database, **kw),
            keys=auth.GoogleKeys(fetch=fake_google),
            collaborators=collaborators or annie(set()),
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


@pytest.mark.parametrize(
    "answer",
    [
        pytest.param(lambda: httpx.Response(200, json={"allowed": "true"}), id="string"),
        pytest.param(lambda: httpx.Response(200, json={"allowed": 1}), id="number"),
        pytest.param(lambda: httpx.Response(200, json={}), id="empty"),
        pytest.param(lambda: httpx.Response(200, json=[True]), id="list"),
        pytest.param(
            lambda: httpx.Response(302, headers={"Location": "https://evil.example/yes"}),
            id="redirect",
        ),
    ],
)
def test_only_a_literal_allowed_true_admits_a_collaborator(answer) -> None:
    calls: list[httpx.Request] = []

    def handle(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return answer()

    collaborators = Collaborators(transport=httpx.MockTransport(handle))

    assert asyncio.run(collaborators.allowed("token")) is False
    assert len(calls) == 1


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


def conversation_states(engine: sa.Engine, player: uuid.UUID) -> dict[str, object]:
    with engine.connect() as connection:
        rows = connection.execute(
            saves.conversations.select().where(saves.conversations.c.player_id == player)
        ).all()
    return {row.character: row.state for row in rows}


def talked(engine: sa.Engine, player: uuid.UUID, character: str, state: dict) -> None:
    row = {"player_id": player, "character": character, "state": state}
    saves.upsert(engine, saves.conversations, row)


def test_importing_keeps_the_accounts_own_conversation_on_a_clash(tmp_path: Path) -> None:
    old = uuid.uuid4()
    account = auth.Account("1234567890", "prod").player()
    with app_client(tmp_path) as client:
        engine = client.app.state.saves_engine
        saves.store(engine, account, {"version": 1, "room": "opening"})
        talked(engine, old, "cop", {"from": "old"})
        talked(engine, old, "bartender", {"from": "old"})
        talked(engine, account, "cop", {"from": "account"})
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
        assert client.get("/saves", headers=bearer(session)).json() == SAVE


def test_a_failed_conversation_move_can_be_retried(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    old = uuid.uuid4()
    account = auth.Account("1234567890", "prod").player()

    def down(*args: object) -> None:
        raise sa.exc.OperationalError("x", {}, Exception("down"))

    with app_client(tmp_path) as client:
        engine = client.app.state.saves_engine
        talked(engine, old, "cop", {"from": "old"})
        session = sign_in(client, google_token()).json()
        body = {"player": str(old), "game": SAVE}

        with monkeypatch.context() as patched:
            patched.setattr(saves, "move_conversations", down)
            failed = client.post("/saves/import", headers=bearer(session), json=body)

        assert failed.status_code == 503
        assert conversation_states(engine, old) == {"cop": {"from": "old"}}

        retried = client.post("/saves/import", headers=bearer(session), json=body)

        assert retried.status_code == 204
        assert conversation_states(engine, account) == {"cop": {"from": "old"}}
        assert conversation_states(engine, old) == {}


# Requirement: Sign-in to play (every route that is a player's needs their session).

PUBLIC = {
    ("GET", "/health"),
    ("GET", "/auth/config"),
    ("POST", "/auth/test"),
    ("POST", "/auth/google"),
    ("POST", "/auth/google/idtoken"),
}


def test_every_route_needs_a_session_unless_listed_as_public() -> None:
    app = create_app(settings(), rules=[])
    routes = [
        (method.upper(), path)
        for path, operations in app.openapi()["paths"].items()
        for method in operations
    ]
    checked = [route for route in routes if route not in PUBLIC]

    with TestClient(app) as client:
        for method, path in checked:
            res = client.request(method, path.replace("{session}", "x"))
            assert res.status_code == 401, f"{method} {path} answered {res.status_code}"

    assert ("PUT", "/saves") in checked and ("POST", "/dialogue/turn") in checked


@pytest.mark.parametrize(
    ("attempt", "allowed"),
    [
        pytest.param(lambda c: sign_in(c, "not.a.jwt"), 10, id="google"),
        pytest.param(lambda c: sign_in_idtoken(c, "not.a.jwt"), 10, id="idtoken"),
        pytest.param(lambda c: c.post("/saves/import"), 5, id="import"),
    ],
)
def test_sign_in_and_import_are_limited_per_address(attempt, allowed: int) -> None:
    with app_client() as client:
        codes = [attempt(client).status_code for _ in range(allowed + 1)]
    assert codes == [401] * allowed + [429]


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
        for _ in range(3):
            res = client.post("/dialogue/turn", headers=me, json={"character": "cop"})
            assert res.status_code == 200
        assert len(calls) == 2
        client.post("/dialogue/turn", headers=signed_in("other"), json={"character": "cop"})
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
        live = signed_in("chatty")
        for _ in range(2):
            client.post("/dialogue/turn", headers=live, json={"character": "cop"})
        assert len(calls) == 2
        # Live turns spent: the dev site's session, the same account, still has 20 of its own.
        dev = signed_in("chatty", site=auth.DEV)
        for _ in range(21):
            client.post("/dialogue/turn", headers=dev, json={"character": "cop"})
        assert len(calls) == 22
        # And the dev site's turns spent none of the live site's.
        client.post("/dialogue/turn", headers=live, json={"character": "cop"})
        assert len(calls) == 22


# Requirement: Sign-in in the Android app (POST /auth/google/idtoken).


def test_signing_in_with_id_token_gives_a_prod_session_and_shares_saves(tmp_path: Path) -> None:
    with app_client(tmp_path) as client:
        web = sign_in(client, google_token()).json()
        assert client.put("/saves", headers=bearer(web), json=SAVE).status_code == 204
        res = sign_in_idtoken(client, google_token(), origin=APP)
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
        assert (
            sign_in_idtoken(client, google_token(), origin="https://evil.example").status_code
            == 403
        )
        # Collaborator signing in from the dev Android app (or dev site) gets a dev session.
        dev_res = sign_in_idtoken(client, google_token(), origin=DEV_APP)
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
                json={"character": "bartender", "reply": "Hi."},
            ).status_code
            == 200
        )
        # Non-collaborator is refused with DEV_ONLY on dev origins.
        stranger = sign_in_idtoken(client, google_token(sub="not-a-collab"), origin=DEV_APP)
        assert stranger.status_code == 403
        assert stranger.json()["detail"] == auth.DEV_ONLY
        stranger_web_dev = sign_in_idtoken(client, google_token(sub="not-a-collab"), origin=DEV)
        assert stranger_web_dev.status_code == 403
        assert stranger_web_dev.json()["detail"] == auth.DEV_ONLY
        # Prod app origin stays site=prod (no collaborator check) and has separate saves.
        prod_app = sign_in_idtoken(client, google_token(), origin=APP)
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
        res = sign_in_idtoken(client, google_token(), origin=None)
        assert res.status_code == 200 and res.json()["site"] == "prod"


def test_id_token_sign_in_unavailable_when_unset_or_google_down() -> None:
    for missing in ("google_client_id", "google_client_secret", "session_secret"):
        with TestClient(create_app(settings(**{missing: None}))) as client:
            assert sign_in_idtoken(client, google_token()).status_code == 503
    app = create_app(settings(), keys=auth.GoogleKeys(fetch=google_down), exchange=fake_exchange)
    with TestClient(app) as client:
        assert sign_in_idtoken(client, google_token()).status_code == 503
