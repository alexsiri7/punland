"""Acceptance tests for openspec/specs/progress/spec.md, the backend's side (#10).

The game keeps one save per signed-in Google account behind /saves, with the API's session
in Authorization. The tests run the real app and its migrations against a SQLite file.
"""

import uuid
from collections.abc import Iterator
from pathlib import Path

import pytest
import sqlalchemy as sa
from accounts import settings, signed_in
from fastapi.testclient import TestClient

from punland_api import saves
from punland_api.app import create_app
from punland_api.config import Settings
from punland_api.saves import MAX_SAVE_BYTES

PLAYER = signed_in()
SAVE = {"version": 1, "room": "pub-interior", "savedAt": "2026-10-25T12:00:00.000Z"}


@pytest.fixture
def database(tmp_path: Path) -> Settings:
    return settings(database_url=f"sqlite:///{tmp_path}/saves.db")


@pytest.fixture
def client(database: Settings) -> Iterator[TestClient]:
    with TestClient(create_app(database)) as client:
        yield client


def test_closing_and_coming_back(database: Settings) -> None:
    # Requirement: Autosave. Progress is saved automatically, without signing up, and is
    # there on the next visit (here: a restarted server on the same database).
    with TestClient(create_app(database)) as first:
        assert first.put("/saves", headers=PLAYER, json=SAVE).status_code == 204
    with TestClient(create_app(database)) as again:
        res = again.get("/saves", headers=PLAYER)
    assert res.status_code == 200
    assert res.json() == SAVE


def test_no_save_is_204(client: TestClient) -> None:
    res = client.get("/saves", headers=PLAYER)
    assert res.status_code == 204
    assert res.content == b""


def test_saves_are_per_player(client: TestClient) -> None:
    client.put("/saves", headers=PLAYER, json=SAVE)
    other = signed_in()
    assert client.get("/saves", headers=other).status_code == 204


def test_put_overwrites(client: TestClient) -> None:
    client.put("/saves", headers=PLAYER, json=SAVE)
    later = {**SAVE, "room": "opening", "inventory": {"items": ["flyer"], "pickedUp": ["flyer"]}}
    assert client.put("/saves", headers=PLAYER, json=later).status_code == 204
    assert client.get("/saves", headers=PLAYER).json() == later


def test_delete_clears(client: TestClient) -> None:
    client.put("/saves", headers=PLAYER, json=SAVE)
    assert client.delete("/saves", headers=PLAYER).status_code == 204
    assert client.get("/saves", headers=PLAYER).status_code == 204


def test_saves_need_a_signed_in_player(client: TestClient) -> None:
    # Requirement: Autosave. Saves are the signed-in account's; an anonymous id is refused.
    anonymous = {"X-Player-Id": str(uuid.uuid4())}
    assert client.get("/saves").status_code == 401
    assert client.get("/saves", headers=anonymous).status_code == 401
    assert client.put("/saves", headers=anonymous, json=SAVE).status_code == 401
    assert client.delete("/saves", headers=anonymous).status_code == 401


def test_save_must_be_a_json_object(client: TestClient) -> None:
    assert client.put("/saves", headers=PLAYER, json=[SAVE]).status_code == 422
    assert client.put("/saves", headers=PLAYER, content=b"{not json").status_code == 422
    assert client.get("/saves", headers=PLAYER).status_code == 204


def test_multi_act_save_succeeds(client: TestClient) -> None:
    # Multi-act saves with stamps, songs, and week results exceed the old 64 KiB cap (~150-300 KiB).
    realistic = {**SAVE, "padding": "x" * (200 * 1024)}
    assert client.put("/saves", headers=PLAYER, json=realistic).status_code == 204
    assert client.get("/saves", headers=PLAYER).json() == realistic


def test_oversized_save_is_413(client: TestClient) -> None:
    big = {**SAVE, "padding": "x" * MAX_SAVE_BYTES}
    assert client.put("/saves", headers=PLAYER, json=big).status_code == 413
    assert client.get("/saves", headers=PLAYER).status_code == 204


def test_without_database_saves_are_unavailable() -> None:
    with TestClient(create_app(settings())) as client:
        assert client.get("/saves", headers=PLAYER).status_code == 503
        assert client.put("/saves", headers=PLAYER, json=SAVE).status_code == 503
        assert client.get("/health").status_code == 200


def test_unreachable_database_degrades(tmp_path: Path) -> None:
    unreachable = settings(database_url=f"sqlite:///{tmp_path}/missing-dir/saves.db")
    with TestClient(create_app(unreachable)) as client:
        assert client.put("/saves", headers=PLAYER, json=SAVE).status_code == 503
        assert client.get("/health").status_code == 200


def test_malformed_database_url_degrades() -> None:
    with TestClient(create_app(settings(database_url="not-a-database-url"))) as client:
        assert client.get("/saves", headers=PLAYER).status_code == 503
        assert client.get("/health").status_code == 200


@pytest.mark.parametrize(
    "table",
    [saves.saves, saves.conversations, saves.model_calls, saves.play_events, saves.feedback],
    ids=lambda t: t.name,
)
def test_migrations_build_the_table_the_app_queries(database: Settings, table: sa.Table) -> None:
    # The migrations and saves.py declare the tables separately; a column changed in only
    # one of them would turn every call that uses the table into an error.
    assert database.database_url
    engine = saves.connect(database.database_url)
    saves.migrate(engine)
    ddl = engine.dialect.type_compiler_instance.process
    inspector = sa.inspect(engine)
    built = {c["name"]: (ddl(c["type"]), c["nullable"]) for c in inspector.get_columns(table.name)}
    primary_key = inspector.get_pk_constraint(table.name)["constrained_columns"]
    engine.dispose()
    assert built == {c.name: (ddl(c.type), c.nullable) for c in table.c}
    assert sorted(primary_key) == sorted(c.name for c in table.primary_key)
