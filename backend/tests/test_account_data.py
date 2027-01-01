"""Acceptance tests for openspec/specs/accounts/spec.md, "Your data" and "Deleting your data",
the backend's side.

A signed-in player can download everything the backend keeps under their account and delete it.
The tests run the real app and its migrations against a SQLite file.
"""

import asyncio
import contextlib
import datetime as dt
import json
import uuid
from collections.abc import Iterator
from pathlib import Path

import httpx
import pytest
import sqlalchemy as sa
from accounts import settings, signed_in
from fastapi.testclient import TestClient

from punland_api import account_data, saves
from punland_api.app import create_app
from punland_api.auth import DEV, PROD, Account
from punland_api.conversation import Conversation
from punland_api.dialogue_store import DialogueStore

ME = Account("me", PROD)
OTHER = Account("other", PROD)
# A browser's anonymous id from before sign-in.
OLD = uuid.UUID("6f1c0e2a-4b7d-4c1e-9a53-2d8e7f0b1c94")
EVENTS = account_data.PAGE_ROWS + 50
TODAY = dt.datetime.now(dt.UTC).date()


@pytest.fixture
def client(tmp_path: Path) -> Iterator[TestClient]:
    app = create_app(settings(database_url=f"sqlite:///{tmp_path}/saves.db"), rules=[])
    with TestClient(app) as client:
        yield client


@pytest.fixture
def engine(client: TestClient) -> sa.Engine:
    return client.app.state.saves_engine


def talk(engine: sa.Engine, player: uuid.UUID, character: str) -> None:
    row = {"player_id": player, "character": character, "state": {"said": character}}
    saves.upsert(engine, saves.conversations, row)


def play(client: TestClient, engine: sa.Engine, account: Account, note: str) -> None:
    """Leaves something of the account's in every table, on both sites."""
    for site in (PROD, DEV):
        headers = signed_in(account.sub, site)
        assert client.put("/saves", headers=headers, json={"note": note}).status_code == 204
        talk(engine, Account(account.sub, site).player(), "cop")
        report = {"session": "s", "game": "g", "message": note}
        assert client.post("/feedback", headers=headers, json=report).status_code == 201
    event = {
        "at": dt.datetime.now(dt.UTC),
        "account": account.id,
        "site": PROD,
        "session": "s",
        "game": "g",
        "kind": "room",
        "data": {"note": note},
    }
    with engine.begin() as connection:
        connection.execute(sa.insert(saves.play_events), [event] * EVENTS)
        counted = {"day": TODAY, "key": f"account:{account.id}", "calls": 3}
        connection.execute(sa.insert(saves.model_calls), [counted])


def counts(client: TestClient, account: Account, **params: str) -> dict[str, int]:
    res = client.get("/account/data", headers=signed_in(account.sub), params=params)
    assert res.status_code == 200
    return {name: len(rows) for name, rows in res.json().items() if isinstance(rows, list)}


EVERYTHING = {
    "saves": 2,
    "conversations": 2,
    "play_events": EVENTS,
    "feedback": 2,
    # The model calls play() counts, and the reports the API counted.
    "model_calls": 2,
    "conversations_not_stored": 0,
}
ONLY_THE_COUNTS = {**dict.fromkeys(EVERYTHING, 0), "model_calls": 2}


def test_downloading_my_data(client: TestClient, engine: sa.Engine) -> None:
    # Requirement: Your data. The copy holds everything kept, from both sites, and nobody else's.
    play(client, engine, ME, "mine")
    play(client, engine, OTHER, "theirs")
    res = client.get("/account/data", headers=signed_in(ME.sub))
    assert res.headers["Cache-Control"] == "no-store"
    assert "theirs" not in res.text
    data = res.json()
    assert counts(client, ME) == EVERYTHING
    assert data["account"] == str(ME.id)
    assert {(s["site"], s["slot"], s["game"]["note"]) for s in data["saves"]} == {
        (PROD, 0, "mine"),
        (DEV, 0, "mine"),
    }
    assert data["feedback"][0]["message"] == "mine"
    assert data["model_calls"][0]["calls"] == 3


def test_deleting_my_data(client: TestClient, engine: sa.Engine) -> None:
    # Requirement: Deleting your data. Everything of the account goes, whichever site it is from;
    # another account's stays. The day's usage count stays too (Deleting doesn't reset the day's
    # limits).
    play(client, engine, ME, "mine")
    play(client, engine, OTHER, "theirs")
    assert client.delete("/account/data", headers=signed_in(ME.sub)).status_code == 204
    assert counts(client, ME) == ONLY_THE_COUNTS
    assert counts(client, OTHER) == EVERYTHING


def seed(engine: sa.Engine, player: uuid.UUID) -> None:
    saves.upsert(engine, saves.saves, {"player_id": player, "game": {"note": "not mine"}})
    talk(engine, player, "cop")


def owners(engine: sa.Engine) -> dict[str, set[uuid.UUID]]:
    """Whose rows each table holds."""
    with engine.connect() as connection:
        return {
            table.name: set(connection.execute(sa.select(table.c.player_id)).scalars())
            for table in (saves.saves, saves.conversations)
        }


@pytest.mark.parametrize("player", [OLD, OTHER.player()], ids=["old", "another account's"])
def test_naming_an_id_reaches_no_game(
    client: TestClient, engine: sa.Engine, player: uuid.UUID
) -> None:
    # Requirement: Bringing a game from before sign-in. Scenario: Naming an old id. Another
    # account's id is no better.
    seed(engine, player)
    assert set(counts(client, ME, player=str(player)).values()) == {0}
    me = signed_in(ME.sub)
    client.delete("/account/data", headers=me, params={"player": str(player)})
    assert owners(engine) == {"saves": {player}, "conversations": {player}}


@pytest.mark.parametrize("extra", [{}, {"game": {"note": "mine"}}], ids=["id", "id and game"])
def test_an_old_game_cannot_be_claimed(client: TestClient, engine: sa.Engine, extra: dict) -> None:
    # Requirement: Bringing a game from before sign-in. 410 and not 404: a page loaded before the
    # route was retired takes a 404 as done and drops the browser's save.
    seed(engine, OLD)
    body = {"player": str(OLD), **extra}
    res = client.post("/saves/import", headers=signed_in(ME.sub), json=body)
    assert res.status_code == 410
    assert owners(engine) == {"saves": {OLD}, "conversations": {OLD}}


def test_deleting_during_a_chat_turn(client: TestClient, engine: sa.Engine) -> None:
    # Requirement: Deleting your data. A turn still running can't put its conversation back.
    store = DialogueStore(lambda: engine)
    players = [ME.player()]

    async def race() -> None:
        async with asyncio.TaskGroup() as tasks, store.lock(ME.player(), "cop"):
            deleting = tasks.create_task(delete())
            await asyncio.sleep(0)
            await store.put(ME.player(), "cop", Conversation())
            assert not deleting.done()

    async def delete() -> None:
        async with store.erasing(players):
            account_data.erase(engine, ME, {ME.player(): {}})

    asyncio.run(race())
    assert counts(client, ME)["conversations"] == 0


def test_a_chat_started_while_deleting(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # Requirement: Deleting your data. A turn with another character, started while the deletion
    # waits for a running one, read the old conversation: it mustn't store it again.
    replies = ("slow one", "late one")
    arrived = {reply: asyncio.Event() for reply in replies}
    answer = {reply: asyncio.Event() for reply in replies}
    deleting = asyncio.Event()

    async def model(messages: list[dict[str, str]]) -> str:
        for reply in replies:
            if reply in messages[-1]["content"]:
                arrived[reply].set()
                await answer[reply].wait()
        return json.dumps({"line": "Hm.", "options": ["One.", "Two.", "Three."]})

    erasing = DialogueStore.erasing

    @contextlib.asynccontextmanager
    async def watched(store: DialogueStore, players: list[uuid.UUID]):
        deleting.set()
        async with erasing(store, players):
            yield

    monkeypatch.setattr(DialogueStore, "erasing", watched)
    database = f"sqlite:///{tmp_path}/saves.db"
    app = create_app(settings(database_url=database), model=model, rules=[])
    me = signed_in(ME.sub)

    async def race() -> None:
        transport = httpx.ASGITransport(app=app)
        async with (
            app.router.lifespan_context(app),
            httpx.AsyncClient(transport=transport, base_url="http://test") as api,
        ):

            def say(character: str, reply: str | None):
                body = {"character": character, "reply": reply}
                return api.post("/dialogue/turn", headers=me, json=body)

            async def kept() -> list:
                return (await api.get("/account/data", headers=me)).json()["conversations"]

            assert (await say("bartender", None)).status_code == 200
            assert len(await kept()) == 1
            async with asyncio.timeout(10), asyncio.TaskGroup() as tasks:
                slow = tasks.create_task(say("cop", "slow one"))
                await arrived["slow one"].wait()
                deletion = tasks.create_task(api.delete("/account/data", headers=me))
                await deleting.wait()
                late = tasks.create_task(say("bartender", "late one"))
                await arrived["late one"].wait()
                answer["slow one"].set()
                assert (await deletion).status_code == 204
                answer["late one"].set()
            assert slow.result().status_code == late.result().status_code == 200
            assert await kept() == []
            # A chat from after the deletion is kept as usual.
            assert (await say("bartender", None)).status_code == 200
            assert len(await kept()) == 1

    asyncio.run(race())


ANSWER = json.dumps({"line": "Hm.", "options": ["One.", "Two.", "Three."]})


@pytest.mark.parametrize(
    ("path", "body"),
    [
        ("/dialogue/evaluate", {"record": True, "raw_text": ANSWER}),
        ("/dialogue/restore", {"conversation": Conversation().to_state()}),
    ],
)
def test_a_chat_recorded_while_deleting(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, path: str, body: dict
) -> None:
    # Requirement: Deleting your data. A device model's turn, or a chat put back, that comes in
    # while the deletion runs mustn't be stored after it.
    deleting, arrived = asyncio.Event(), asyncio.Event()
    finish, erased = asyncio.Event(), asyncio.Event()
    erasing, watch, put = DialogueStore.erasing, DialogueStore.watch, DialogueStore.put

    @contextlib.asynccontextmanager
    async def held(store: DialogueStore, players: list[uuid.UUID]):
        async with erasing(store, players):
            deleting.set()
            await finish.wait()
            yield

    def watched(store: DialogueStore, player: uuid.UUID):
        arrived.set()
        return watch(store, player)

    async def late_put(store: DialogueStore, *args):
        # A write that lands before the erase is removed by it, whatever the guard does.
        await erased.wait()
        await put(store, *args)

    monkeypatch.setattr(DialogueStore, "erasing", held)
    monkeypatch.setattr(DialogueStore, "watch", watched)
    monkeypatch.setattr(DialogueStore, "put", late_put)
    app = create_app(settings(database_url=f"sqlite:///{tmp_path}/saves.db"), rules=[])
    me = signed_in(ME.sub, DEV)
    sent = {"character": "cop", **body}

    async def race() -> None:
        transport = httpx.ASGITransport(app=app)
        async with (
            app.router.lifespan_context(app),
            httpx.AsyncClient(transport=transport, base_url="http://test") as api,
        ):

            async def kept() -> int:
                return len((await api.get("/account/data", headers=me)).json()["conversations"])

            async with asyncio.timeout(10), asyncio.TaskGroup() as tasks:
                deletion = tasks.create_task(api.delete("/account/data", headers=me))
                await deleting.wait()
                late = tasks.create_task(api.post(path, headers=me, json=sent))
                await arrived.wait()
                finish.set()
                await deletion
                erased.set()
            assert deletion.result().status_code == 204
            assert late.result().is_success
            assert await kept() == 0
            # The same request after the deletion is kept as usual.
            assert (await api.post(path, headers=me, json=sent)).is_success
            assert await kept() == 1

    asyncio.run(race())


def test_downloading_a_conversation_the_database_had_no_room_for(tmp_path: Path) -> None:
    # Requirement: Your data. It is kept in memory only, and is the player's all the same.
    database = f"sqlite:///{tmp_path}/saves.db"
    app = create_app(settings(database_url=database, max_storage_bytes=0), rules=[])
    with TestClient(app) as client:
        body = {"character": "cop", "reply": "Evening.", "record": True, "raw_text": ANSWER}
        for account in (ME, OTHER):
            headers = signed_in(account.sub)
            assert client.post("/dialogue/evaluate", headers=headers, json=body).is_success
        data = client.get("/account/data", headers=signed_in(ME.sub)).json()
    assert data["conversations"] == []
    [kept] = data["conversations_not_stored"]
    assert (kept["site"], kept["slot"]) == (PROD, 0)
    assert "cop" in kept["character"]
    assert "Evening." in json.dumps(kept["state"])


def test_only_requests_clear_of_a_deletion_may_store() -> None:
    # Requirement: Deleting your data. Also a turn that was still loading when the deletion ran.
    store = DialogueStore(lambda: None)
    mine, theirs = ME.player(), OTHER.player()

    async def scenario() -> None:
        before, others = store.watch(mine), store.watch(theirs)
        async with store.erasing([mine]):
            during = store.watch(mine)
        assert not before()
        assert not during()
        assert others()
        assert store.watch(mine)()

    asyncio.run(scenario())


def test_conversations_only_in_memory_are_covered() -> None:
    # Requirement: Deleting your data. Conversations the database couldn't take are the player's
    # too; they go once the deletion worked, and stay when it failed.
    store = DialogueStore(lambda: None)
    mine, theirs = ME.player(), OTHER.player()

    async def scenario() -> None:
        await store.put(mine, "cop", Conversation())
        await store.put(theirs, "cop", Conversation())
        with pytest.raises(sa.exc.SQLAlchemyError):
            async with store.erasing([mine]):
                raise sa.exc.SQLAlchemyError
        assert [key for key, *_ in store.unstored([mine])] == [mine]
        async with store.erasing([mine]):
            pass
        assert [key for key, *_ in store.unstored([mine, theirs])] == [theirs]

    asyncio.run(scenario())


@pytest.mark.parametrize("method", ["GET", "DELETE"])
def test_needs_a_signed_in_player_and_a_database(client: TestClient, method: str) -> None:
    assert client.request(method, "/account/data").status_code == 401
    with TestClient(create_app(settings())) as without:
        res = without.request(method, "/account/data", headers=signed_in())
    assert res.status_code == 503


def test_a_failed_deletion_deletes_nothing(client: TestClient, engine: sa.Engine) -> None:
    # Conversations are deleted before play_events, which is gone here: they must come back.
    talk(engine, ME.player(), "cop")
    saves.play_events.drop(engine)
    assert client.delete("/account/data", headers=signed_in(ME.sub)).status_code == 503
    assert owners(engine)["conversations"] == {ME.player()}


def test_a_download_with_no_usable_database_is_503(client: TestClient, engine: sa.Engine) -> None:
    saves.conversations.drop(engine)
    assert client.get("/account/data", headers=signed_in(ME.sub)).status_code == 503


@pytest.mark.parametrize("table", saves.metadata.sorted_tables, ids=lambda t: t.name)
def test_every_table_says_whose_its_rows_are(table: sa.Table) -> None:
    # A table keyed otherwise would be left out of the deletion and break the download.
    assert table is saves.model_calls or {"player_id", "account"} & set(table.c.keys())
