"""Acceptance tests for openspec/specs/telemetry/spec.md, the backend's side.

The game sends batches of play events to POST /telemetry and a player's feedback to
POST /feedback, signed in. The tests run the real app and its migrations against a SQLite file.
"""

import datetime as dt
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
            dict(r._mapping) for r in connection.execute(sa.select(table).order_by(table.c.id))
        ]
    engine.dispose()
    return found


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
    telemetry.record(
        engine,
        [
            {**base, "kind": "old", "at": now - dt.timedelta(days=telemetry.RETAIN_DAYS + 1)},
            {**base, "kind": "new", "at": now},
        ],
    )
    telemetry.prune(engine, now)
    engine.dispose()
    assert [r["kind"] for r in rows(database, saves.play_events)] == ["new"]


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
