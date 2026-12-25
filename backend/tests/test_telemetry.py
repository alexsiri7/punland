"""Acceptance tests for openspec/specs/telemetry/spec.md, the backend's side.

The game sends batches of play events to POST /telemetry and a player's feedback to
POST /feedback, signed in. The tests run the real app and its migrations against a SQLite file.
"""

import datetime as dt
import time
import uuid
from collections.abc import Iterator
from pathlib import Path

import pytest
import sqlalchemy as sa
from accounts import settings, signed_in
from fastapi.testclient import TestClient

from punland_api import saves, telemetry
from punland_api.app import create_app
from punland_api.auth import PROD, Account
from punland_api.config import Settings

SUB = str(uuid.uuid4())
PLAYER = signed_in(SUB)
NOW = 1_800_000_000_000


def batch(*events: dict, sent: int = NOW) -> dict:
    return {"session": "s-1", "game": "punland", "sent": sent, "events": list(events)}


def rows(database: Settings, table: sa.Table) -> list[dict]:
    assert database.database_url
    engine = saves.connect(database.database_url)
    with engine.connect() as connection:
        found = [
            dict(r._mapping)
            for r in connection.execute(sa.select(table).order_by(*table.primary_key))
        ]
    engine.dispose()
    return found


def execute(database: Settings, *statements: sa.Executable) -> None:
    """Runs the statements on the migrated database."""
    assert database.database_url
    engine = saves.connect(database.database_url)
    saves.migrate(engine)
    with engine.begin() as connection:
        for statement in statements:
            connection.execute(statement)
    engine.dispose()


def refuse(action: str, table: str) -> sa.TextClause:
    """A trigger that makes the database fail every `action` on a row of the table."""
    return sa.text(
        f"CREATE TRIGGER no_{table} BEFORE {action} ON {table} "
        "BEGIN SELECT RAISE(ABORT, 'refused'); END"
    )


def send_event(
    client: TestClient, ago: dt.timedelta = dt.timedelta(), data: dict | None = None
) -> int:
    """One event, from an account of its own."""
    now = int(time.time() * 1000)
    then = now - int(ago.total_seconds() * 1000)
    body = batch({"kind": "tick", "t": then, "data": data or {}}, sent=now)
    headers = signed_in(str(uuid.uuid4()))
    return client.post("/telemetry", headers=headers, json=body).status_code


def send_feedback(
    client: TestClient, headers: dict[str, str] | None = None, context: dict | None = None
) -> int:
    """A report from the account, or from one of its own."""
    body = {"session": "s", "game": "g", "message": "hi", "context": context or {}}
    headers = headers or signed_in(str(uuid.uuid4()))
    return client.post("/feedback", headers=headers, json=body).status_code


@pytest.fixture
def database(tmp_path: Path) -> Settings:
    return settings(database_url=f"sqlite:///{tmp_path}/saves.db")


@pytest.fixture
def client(database: Settings) -> Iterator[TestClient]:
    with TestClient(create_app(database)) as client:
        yield client


def test_play_events_are_kept_under_the_account(client: TestClient, database: Settings) -> None:
    # Requirement: Play events. Each event the game sends is kept, under the account's id.
    res = client.post(
        "/telemetry",
        headers=PLAYER,
        json=batch(
            {"kind": "room", "t": NOW - 5000, "data": {"room": "pub-interior"}},
            {"kind": "goal", "t": NOW, "data": {"goal": "find-the-map"}},
        ),
    )
    assert res.status_code == 204
    kept = rows(database, saves.play_events)
    assert [r["kind"] for r in kept] == ["room", "goal"]
    assert kept[0]["data"] == {"room": "pub-interior"}
    assert kept[0]["account"] == Account(sub=SUB, site=PROD).id
    assert kept[0]["site"] == PROD
    assert kept[0]["session"] == "s-1"
    # Placed on the server's clock, five seconds apart as on the client's.
    assert kept[1]["at"] - kept[0]["at"] == dt.timedelta(seconds=5)


def test_play_events_need_sign_in(client: TestClient) -> None:
    # Requirement: Play events. Only a signed-in player's play is kept.
    res = client.post("/telemetry", json=batch({"kind": "room", "t": NOW}))
    assert res.status_code == 401


def test_an_odd_event_is_refused(client: TestClient) -> None:
    assert (
        client.post(
            "/telemetry", headers=PLAYER, json=batch({"kind": "no spaces", "t": NOW})
        ).status_code
        == 422
    )
    big = {"kind": "room", "t": NOW, "data": {"x": "y" * telemetry.MAX_EVENT_DATA}}
    assert client.post("/telemetry", headers=PLAYER, json=batch(big)).status_code == 422
    many = [{"kind": "room", "t": NOW}] * (telemetry.MAX_EVENTS + 1)
    assert client.post("/telemetry", headers=PLAYER, json=batch(*many)).status_code == 422


@pytest.mark.parametrize(
    ("sent", "t"), [(10**20, 0), (NOW, -(10**20)), (NOW, 10**20)], ids=["sent", "early", "late"]
)
def test_a_time_no_clock_shows_is_refused(
    client: TestClient, database: Settings, sent: int, t: int
) -> None:
    body = batch({"kind": "room", "t": t}, sent=sent)
    assert client.post("/telemetry", headers=PLAYER, json=body).status_code == 422
    assert rows(database, saves.play_events) == []
    assert rows(database, saves.model_calls) == []


@pytest.mark.parametrize("value", ["NaN", "Infinity", "1e999"])
@pytest.mark.parametrize("field", ["sent", "t"])
def test_a_time_that_is_no_number_is_refused(client: TestClient, field: str, value: str) -> None:
    times = {"sent": "1", "t": "1", field: value}
    body = (
        f'{{"session": "s", "game": "g", "sent": {times["sent"]}, '
        f'"events": [{{"kind": "room", "t": {times["t"]}}}]}}'
    )
    headers = {**PLAYER, "Content-Type": "application/json"}
    assert client.post("/telemetry", headers=headers, content=body).status_code == 422


def test_the_widest_times_apart_are_kept(client: TestClient, database: Settings) -> None:
    body = batch({"kind": "room", "t": 0}, sent=2**53 - 1)
    assert client.post("/telemetry", headers=PLAYER, json=body).status_code == 204
    assert len(rows(database, saves.play_events)) == 1


def test_events_past_the_day_are_dropped_quietly(
    client: TestClient, database: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(telemetry, "EVENTS_PER_DAY", 3)
    with TestClient(create_app(database)) as limited:
        events = [{"kind": "tick", "t": NOW}] * 5
        assert limited.post("/telemetry", headers=PLAYER, json=batch(*events)).status_code == 204
    assert len(rows(database, saves.play_events)) == 3


def test_old_events_are_pruned(database: Settings) -> None:
    assert database.database_url
    engine = saves.connect(database.database_url)
    saves.migrate(engine)
    now = dt.datetime.now(dt.UTC)
    base = {"account": uuid.uuid4(), "site": PROD, "session": "s", "game": "g", "data": {}}
    with engine.begin() as connection:
        connection.execute(
            sa.insert(saves.play_events),
            [
                {**base, "kind": "old", "at": now - dt.timedelta(days=telemetry.RETAIN_DAYS + 1)},
                {**base, "kind": "new", "at": now},
            ],
        )
    telemetry.prune(engine, now)
    engine.dispose()
    assert [r["kind"] for r in rows(database, saves.play_events)] == ["new"]


def test_old_feedback_is_pruned(database: Settings) -> None:
    # Requirement: Bounded play data. Feedback older than 365 days is pruned.
    assert database.database_url
    engine = saves.connect(database.database_url)
    saves.migrate(engine)
    now = dt.datetime.now(dt.UTC)
    base = {"account": uuid.uuid4(), "site": PROD, "session": "s", "game": "g", "context": {}}
    with engine.begin() as connection:
        connection.execute(
            sa.insert(saves.feedback),
            [
                {**base, "message": "old", "at": now - dt.timedelta(days=366)},
                {**base, "message": "new", "at": now - dt.timedelta(days=364)},
            ],
        )
    telemetry.prune(engine, now)
    engine.dispose()
    assert [r["message"] for r in rows(database, saves.feedback)] == ["new"]


def test_full_storage_takes_no_more_play_data_but_still_saves(
    database: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Requirement: Bounded play data. Scenarios: Play event storage is full; Feedback storage is
    # full. Whoever sends it, and after a restart too.
    monkeypatch.setattr(telemetry, "MAX_EVENTS_BYTES", 1100)
    monkeypatch.setattr(telemetry, "MAX_FEEDBACK_BYTES", 500)
    monkeypatch.setattr(telemetry, "FEEDBACK_PER_DAY_ALL", 2)
    with TestClient(create_app(database)) as client:
        assert send_event(client) == 204
        assert send_feedback(client) == 201
        while len(rows(database, saves.play_events)) < 3:
            assert send_event(client) == 204
        # A refused report doesn't use up the day's.
        assert [send_feedback(client) for _ in range(3)] == [507] * 3
    for _ in range(2):
        with TestClient(create_app(database)) as client:
            assert send_event(client) == 204
            assert send_feedback(client) == 507
            new_player = signed_in(str(uuid.uuid4()))
            assert client.put("/saves", headers=new_player, json={"room": "x"}).status_code == 204
    assert len(rows(database, saves.play_events)) == 3
    assert len(rows(database, saves.feedback)) == 1


def test_what_events_and_reports_carry_fills_the_storage(
    database: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Requirement: Bounded play data. The first of these fits, counted at 4 times its text; a
    # second doesn't, whether the first was counted as it was written or read after a restart.
    monkeypatch.setattr(telemetry, "MAX_EVENTS_BYTES", 5000)
    monkeypatch.setattr(telemetry, "MAX_FEEDBACK_BYTES", 5000)
    carried = {"x": "y" * 1000}
    with TestClient(create_app(database)) as client:
        assert [send_event(client, data=carried) for _ in range(2)] == [204] * 2
        assert [send_feedback(client, context=carried) for _ in range(2)] == [201, 507]
        assert len(rows(database, saves.play_events)) == 1
    with TestClient(create_app(database)) as client:
        assert send_event(client, data=carried) == 204
        assert send_feedback(client, context=carried) == 507
    assert len(rows(database, saves.play_events)) == 1


def test_pruned_events_make_room_for_new_ones(
    database: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The API that found the table full takes events again, without a restart.
    monkeypatch.setattr(telemetry, "MAX_EVENTS_BYTES", 500)
    monkeypatch.setattr(telemetry, "PRUNE_EVERY", 0)
    with TestClient(create_app(database)) as client:
        assert [send_event(client) for _ in range(2)] == [204] * 2
        assert len(rows(database, saves.play_events)) == 1
        expired = dt.datetime.now(dt.UTC) - dt.timedelta(days=telemetry.RETAIN_DAYS + 1)
        execute(database, sa.update(saves.play_events).values(at=expired, kind="old"))
        assert send_event(client) == 204
    assert [r["kind"] for r in rows(database, saves.play_events)] == ["tick"]


def test_a_failed_prune_costs_no_event_and_is_tried_again(database: Settings) -> None:
    expired = dt.datetime.now(dt.UTC) - dt.timedelta(days=telemetry.RETAIN_DAYS + 1)
    old = {"at": expired, "account": uuid.uuid4(), "site": PROD, "session": "s", "game": "g"}
    execute(
        database,
        sa.insert(saves.play_events).values(**old, kind="old", data={}),
        refuse("DELETE", "play_events"),
    )
    with TestClient(create_app(database)) as client:
        assert send_event(client) == 204
        assert [r["kind"] for r in rows(database, saves.play_events)] == ["old", "tick"]
        execute(database, sa.text("DROP TRIGGER no_play_events"))
        assert send_event(client) == 204
    assert [r["kind"] for r in rows(database, saves.play_events)] == ["tick", "tick"]


def test_what_could_not_be_stored_uses_up_no_limit(
    database: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Requirement: Play events. After a failed send the events wait and go later.
    for limit in ("EVENTS_PER_DAY", "EVENTS_PER_DAY_ALL", "FEEDBACK_PER_DAY"):
        monkeypatch.setattr(telemetry, limit, 1)
    monkeypatch.setattr(telemetry, "FEEDBACK_PER_DAY_ALL", 1)
    monkeypatch.setattr(telemetry, "MAX_EVENTS_BYTES", 500)
    monkeypatch.setattr(telemetry, "MAX_FEEDBACK_BYTES", 500)
    execute(database, refuse("INSERT", "play_events"), refuse("INSERT", "feedback"))
    with TestClient(create_app(database)) as client:
        assert [send_event(client) for _ in range(3)] == [503] * 3
        assert [send_feedback(client, PLAYER) for _ in range(3)] == [503] * 3
        execute(
            database,
            sa.text("DROP TRIGGER no_play_events"),
            sa.text("DROP TRIGGER no_feedback"),
        )
        assert send_event(client) == 204
        assert send_feedback(client, PLAYER) == 201
    assert len(rows(database, saves.play_events)) == 1


def test_daily_limits_hold_across_accounts_and_restarts(
    database: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(telemetry, "EVENTS_PER_DAY_ALL", 3)
    monkeypatch.setattr(telemetry, "FEEDBACK_PER_DAY", 1)
    monkeypatch.setattr(telemetry, "FEEDBACK_PER_DAY_ALL", 2)
    with TestClient(create_app(database)) as client:
        # Events that happened yesterday count on the day they are sent.
        assert [send_event(client, ago=dt.timedelta(days=1)) for _ in range(5)] == [204] * 5
        assert send_feedback(client, PLAYER) == 201
    with TestClient(create_app(database)) as client:
        assert send_event(client) == 204
        assert send_feedback(client, PLAYER) == 429
        assert send_feedback(client) == 201
        assert send_feedback(client) == 429
    assert len(rows(database, saves.play_events)) == 3
    assert len(rows(database, saves.feedback)) == 2


def test_a_new_day_starts_its_limits_afresh(database: Settings) -> None:
    assert database.database_url
    engine = saves.connect(database.database_url)
    saves.migrate(engine)
    table = telemetry.BoundedTable(saves.feedback, per_account=1, everyone=1, max_bytes=10_000)
    account = uuid.uuid4()
    today = dt.datetime.now(dt.UTC)
    row = {"account": account, "site": PROD, "session": "s", "game": "g", "message": "hi"}
    for now in (today - dt.timedelta(days=1), today):
        table.keep(engine, account, [{**row, "context": {}, "at": now}], now)
        with pytest.raises(telemetry.DayFull):
            table.keep(engine, account, [{**row, "context": {}, "at": now}], now)
    engine.dispose()


def test_no_database_is_503(tmp_path: Path) -> None:
    with TestClient(create_app(settings())) as client:
        res = client.post("/telemetry", headers=PLAYER, json=batch({"kind": "room", "t": NOW}))
    assert res.status_code == 503


def test_sending_feedback(client: TestClient, database: Settings) -> None:
    # Requirement: Feedback. A player's message is kept, with where they were in the game.
    context = {"room": "pub-interior", "act": "act1", "goals": ["find-the-map"]}
    res = client.post(
        "/feedback",
        headers=PLAYER,
        json={
            "session": "s-1",
            "game": "punland",
            "message": "  I can't find the map  ",
            "context": context,
        },
    )
    assert res.status_code == 201
    kept = rows(database, saves.feedback)
    assert len(kept) == 1
    assert kept[0]["message"] == "I can't find the map"
    assert kept[0]["context"] == context
    assert kept[0]["account"] == Account(sub=SUB, site=PROD).id


def test_empty_feedback_is_refused(client: TestClient) -> None:
    res = client.post(
        "/feedback", headers=PLAYER, json={"session": "s", "game": "g", "message": "   "}
    )
    assert res.status_code == 422


def test_feedback_needs_sign_in(client: TestClient) -> None:
    res = client.post("/feedback", json={"session": "s", "game": "g", "message": "hi"})
    assert res.status_code == 401


def test_feedback_has_a_daily_limit(database: Settings, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(telemetry, "FEEDBACK_PER_DAY", 1)
    with TestClient(create_app(database)) as client:
        body = {"session": "s", "game": "g", "message": "hi"}
        assert client.post("/feedback", headers=PLAYER, json=body).status_code == 201
        assert client.post("/feedback", headers=PLAYER, json=body).status_code == 429
