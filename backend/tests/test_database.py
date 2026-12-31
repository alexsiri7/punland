"""The database connection: a bounded pool, connections given back, and failures that degrade.

The shared Supabase project lets the punland role open 5 connections, and two containers are up
while Railway deploys; "too many connections for role" at a deploy must not stop saves for good
or make a character forget what was said.
"""

import asyncio
import datetime as dt
import time
import uuid
from pathlib import Path

import pytest
import sqlalchemy as sa
from accounts import settings, signed_in
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from punland_api import app as app_module
from punland_api import dialogue_store, saves
from punland_api.app import create_app
from punland_api.auth import DEV, PROD, Account
from punland_api.conversation import Conversation

PLAYER = signed_in()
SAVE = {"version": 1, "room": "pub-interior"}
SAID = Conversation(history=({"speaker": "player", "text": "Hello"},) * 3)


def too_many() -> sa.exc.OperationalError:
    return sa.exc.OperationalError("connect", {}, Exception("too many connections for role"))


@pytest.fixture
def engine(tmp_path: Path) -> sa.Engine:
    engine = saves.connect(f"sqlite:///{tmp_path}/saves.db")
    saves.migrate(engine)
    return engine


@pytest.fixture(autouse=True)
def no_retry_waits(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(saves, "READ_RETRY_DELAYS", (0.0, 0.0))
    monkeypatch.setattr(app_module, "MIGRATE_RETRY_DELAYS", (0.05,))


# --- The pool


def test_postgres_pool_is_small_and_bounded() -> None:
    engine = saves.connect("postgresql://punland:secret@pooler.example:6543/postgres")
    pool = engine.pool
    assert isinstance(pool, sa.pool.QueuePool)
    assert pool.size() == saves.POOL_SIZE == 2
    assert pool._max_overflow == saves.POOL_OVERFLOW == 0
    assert pool.timeout() == saves.POOL_TIMEOUT
    assert pool._recycle == saves.POOL_RECYCLE
    assert pool._pre_ping
    assert engine.dialect.driver == "psycopg"
    # Two containers at a deploy stay within the role's 5 connections.
    assert 2 * (saves.POOL_SIZE + saves.POOL_OVERFLOW) < 5


def test_postgres_connections_prepare_no_statements(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: dict[str, object] = {}
    real = sa.create_engine

    def spy(url: object, **kwargs: object) -> sa.Engine:
        seen.update(kwargs)
        return real(url, **kwargs)

    monkeypatch.setattr(sa, "create_engine", spy)
    saves.connect("postgresql://punland:secret@pooler.example:6543/postgres")
    assert seen["connect_args"] == {"connect_timeout": 5, "prepare_threshold": None}


def test_every_call_gives_its_connection_back(engine: sa.Engine) -> None:
    player = uuid.uuid4()
    saves.upsert(engine, saves.saves, {"player_id": player, "game": SAVE})
    assert saves.load(engine, player) == SAVE
    assert saves.exists(engine, saves.saves, saves.saves.c.player_id == player)
    saves.usage(engine)
    assert saves.overwrite(engine, saves.saves, {"player_id": player, "game": SAVE})
    saves.clear(engine, player)
    assert engine.pool.checkedout() == 0


def test_migration_0005_drops_only_unclaimed_games(tmp_path: Path) -> None:
    engine = saves.connect(f"sqlite:///{tmp_path}/saves.db")
    config = Config()
    config.set_main_option("script_location", "punland_api:migrations")
    with engine.begin() as connection:
        config.attributes["connection"] = connection
        command.upgrade(config, "0004")

    accounts = {
        Account(f"s{i}", site).player(slot)
        for i in range(4)
        for site in (PROD, DEV)
        for slot in (0, 1)
    }
    old_ids = {uuid.uuid4(), uuid.uuid4(), uuid.uuid1()}
    now = dt.datetime.now(dt.UTC)
    with engine.begin() as connection:
        for table, extra in (
            (saves.saves, {"game": SAVE}),
            (saves.conversations, {"character": "cop", "state": {"a": 1}}),
        ):
            connection.execute(
                sa.insert(table),
                [
                    {"player_id": player, "updated_at": now, **extra}
                    for player in accounts | old_ids
                ],
            )

    saves.migrate(engine)
    with engine.connect() as connection:
        for table in (saves.saves, saves.conversations):
            remaining = set(connection.execute(sa.select(table.c.player_id)).scalars())
            assert remaining == accounts
    engine.dispose()


def test_a_failing_query_gives_its_connection_back(engine: sa.Engine) -> None:
    broken = sa.Table("missing", sa.MetaData(), sa.Column("id", sa.Integer))
    with pytest.raises(sa.exc.OperationalError):
        saves.exists(engine, broken)
    assert engine.pool.checkedout() == 0


@pytest.mark.parametrize("url", ["sqlite://", "postgresql://punland:secret@db.example/postgres"])
def test_sqlalchemys_errors_leave_out_the_parameters(url: str) -> None:
    assert saves.connect(url).hide_parameters


# --- Reads retried


def test_a_read_is_retried_on_a_connection_error() -> None:
    calls = []

    def read(value: int) -> int:
        calls.append(value)
        if len(calls) < 3:
            raise too_many()
        return value

    assert saves.retrying_read(read, 7) == 7
    assert len(calls) == 3


def test_a_read_gives_up_after_its_tries() -> None:
    calls = []

    def read() -> None:
        calls.append(1)
        raise too_many()

    with pytest.raises(sa.exc.OperationalError):
        saves.retrying_read(read)
    assert len(calls) == 3


def test_other_errors_are_not_retried() -> None:
    calls = []

    def read() -> None:
        calls.append(1)
        raise sa.exc.IntegrityError("insert", {}, Exception("duplicate"))

    with pytest.raises(sa.exc.IntegrityError):
        saves.retrying_read(read)
    assert len(calls) == 1


def test_waits_between_tries_are_bounded() -> None:
    waits: list[float] = []

    def read() -> None:
        raise too_many()

    with pytest.raises(sa.exc.OperationalError):
        saves.retrying_read(read, delays=(0.2, 0.6), sleep=waits.append)
    assert len(waits) == 2 and sum(waits) < 1.5


# --- Startup


def test_saves_come_back_once_the_database_answers(tmp_path: Path) -> None:
    # Full up at startup (the last deploy still holds its connections): saves are 503 for a
    # moment, then on, without a restart.
    folder = tmp_path / "not-yet"
    with TestClient(create_app(settings(database_url=f"sqlite:///{folder}/saves.db"))) as client:
        assert client.put("/saves", headers=PLAYER, json=SAVE).status_code == 503
        assert client.get("/health").status_code == 200
        folder.mkdir()
        deadline = time.monotonic() + 5
        while client.app.state.saves_engine is None and time.monotonic() < deadline:
            time.sleep(0.02)
        assert client.put("/saves", headers=PLAYER, json=SAVE).status_code == 204
        assert client.get("/saves", headers=PLAYER).json() == SAVE


# --- What the log holds of a failed write


def test_a_failed_write_is_logged_without_the_players_words(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    def refuse(*_: object) -> None:
        # As Postgres refuses a NUL in JSON: its text quotes the row.
        quoted = 'CONTEXT:  JSON data, line 1: ..."text": "my secret is under the piano'
        raise sa.exc.DataError("insert", {}, Exception(quoted), hide_parameters=True)

    with TestClient(create_app(settings(database_url=f"sqlite:///{tmp_path}/s.db"))) as client:
        monkeypatch.setattr(saves, "upsert", refuse)
        assert client.put("/saves", headers=PLAYER, json=SAVE).status_code == 503
        turn = {"character": "cop", "reply": None}
        assert client.post("/dialogue/turn", headers=PLAYER, json=turn).status_code == 200
    assert "saves database error: DataError" in caplog.text
    assert "conversation not stored; keeping it in memory: DataError" in caplog.text
    assert "piano" not in caplog.text


# --- Conversations when the database fails


def run(coro):
    return asyncio.run(coro)


def test_a_failed_load_never_overwrites_what_a_character_remembers(
    engine: sa.Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = dialogue_store.DialogueStore(lambda: engine)
    me = uuid.uuid4()
    run(store.put(me, "cop", SAID))

    real_load = dialogue_store._load
    monkeypatch.setattr(dialogue_store, "_load", lambda *_: (_ for _ in ()).throw(too_many()))
    conv = run(store.get(me, "cop"))
    assert conv == Conversation()  # the game goes on
    run(store.put(me, "cop", Conversation(history=({"speaker": "player", "text": "Hi"},))))
    assert Conversation.from_state(real_load(engine, me, "cop")) == SAID  # not overwritten

    monkeypatch.setattr(dialogue_store, "_load", real_load)
    assert run(store.get(me, "cop")) == SAID  # remembered once the database answers
    run(store.put(me, "cop", SAID))
    assert not store._memory and not store._unread


def test_a_load_that_fails_once_is_retried(
    engine: sa.Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = dialogue_store.DialogueStore(lambda: engine)
    me = uuid.uuid4()
    run(store.put(me, "cop", SAID))
    real_load = dialogue_store._load
    failures = [too_many()]

    def flaky(*args: object) -> object:
        if failures:
            raise failures.pop()
        return real_load(*args)

    monkeypatch.setattr(dialogue_store, "_load", flaky)
    assert run(store.get(me, "cop")) == SAID


def test_a_conversation_not_stored_is_newer_than_the_database(
    engine: sa.Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = dialogue_store.DialogueStore(lambda: engine)
    me = uuid.uuid4()
    run(store.put(me, "cop", Conversation()))

    def full(*_: object) -> None:
        raise too_many()

    monkeypatch.setattr(saves, "upsert", full)
    run(store.put(me, "cop", SAID))
    assert run(store.get(me, "cop")) == SAID  # from memory, not the older stored one


def test_the_dialogue_answers_while_the_database_is_full(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def full(*_: object) -> None:
        raise too_many()

    with TestClient(create_app(settings(database_url=f"sqlite:///{tmp_path}/s.db"))) as client:
        monkeypatch.setattr(dialogue_store, "_load", full)
        monkeypatch.setattr(saves, "upsert", full)
        res = client.post(
            "/dialogue/turn", headers=PLAYER, json={"character": "cop", "reply": None}
        )
        assert res.status_code == 200
