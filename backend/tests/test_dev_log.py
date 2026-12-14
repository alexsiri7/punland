"""Acceptance tests for dev-site playtest logs and puzzle quality report endpoints."""

from collections.abc import Iterator
from pathlib import Path

import pytest
from accounts import settings, signed_in
from fastapi.testclient import TestClient

from punland_api.app import create_app
from punland_api.auth import DEV, PROD
from punland_api.config import Settings

DEV_PLAYER = signed_in("dev-tester", site=DEV)
PROD_PLAYER = signed_in("prod-player", site=PROD)
LOG_TOKEN = "dev-log-secret-token-12345"  # noqa: S105
NOW = 1_800_000_000_000


@pytest.fixture
def database(tmp_path: Path) -> Settings:
    return settings(
        database_url=f"sqlite:///{tmp_path}/saves.db",
        dev_log_token=LOG_TOKEN,
    )


@pytest.fixture
def client(database: Settings) -> Iterator[TestClient]:
    with TestClient(create_app(database)) as c:
        yield c


def _seed_dev_session(client: TestClient, session: str = "dev-s1") -> None:
    res = client.post(
        "/telemetry",
        headers=DEV_PLAYER,
        json={
            "session": session,
            "game": "tune-story",
            "sent": NOW,
            "events": [
                {
                    "kind": "start",
                    "t": NOW - 60_000,
                    "data": {"mode": "draft", "act": "1", "room": "pub-interior", "goals": []},
                },
                {
                    "kind": "goalAdded",
                    "t": NOW - 55_000,
                    "data": {"goal": "get-approval"},
                },
                {
                    "kind": "interact",
                    "t": NOW - 50_000,
                    "data": {"hotspot": "bar", "item": "broken-guitar", "came": ["said"]},
                },
                {
                    "kind": "eyeHint",
                    "t": NOW - 40_000,
                    "data": {
                        "room": "pub-interior",
                        "targetKind": "hotspot",
                        "targetId": "bartender",
                        "text": "Ask around at the pub.",
                        "goals": ["get-approval"],
                    },
                },
                {
                    "kind": "turn",
                    "t": NOW - 30_000,
                    "data": {
                        "character": "bartender",
                        "player": "Who counts as a long-standing Punlander?",
                        "line": "Try the Mayor — nobody's more Punlander than her.",
                        "options": ["Where can I find her?", "Thanks!"],
                        "questions": ["where-mayor"],
                        "offered": ["meet-mayor"],
                        "fired": ["answer:meet-mayor"],
                        "ended": False,
                    },
                },
                {
                    "kind": "goal",
                    "t": NOW - 5_000,
                    "data": {"goal": "get-approval"},
                },
            ],
        },
    )
    assert res.status_code == 204


def test_dev_log_auth_refuses_unauth_and_prod(client: TestClient) -> None:
    assert client.get("/dev/sessions").status_code == 401
    assert client.get("/dev/sessions", headers=PROD_PLAYER).status_code == 403
    assert (
        client.get("/dev/sessions", headers={"Authorization": "Bearer wrong-token"}).status_code
        == 401
    )
    assert client.get("/dev/report", headers=PROD_PLAYER).status_code == 403


def test_dev_sessions_and_markdown_transcript(client: TestClient) -> None:
    _seed_dev_session(client, "dev-s1")
    # Also send a prod event to confirm /dev/sessions never leaks prod sessions.
    res = client.post(
        "/telemetry",
        headers=PROD_PLAYER,
        json={
            "session": "prod-s1",
            "game": "tune-story",
            "sent": NOW,
            "events": [{"kind": "room", "t": NOW, "data": {"room": "high-street"}}],
        },
    )
    assert res.status_code == 204

    # Both dev-site collaborator session and PUNLAND_DEV_LOG_TOKEN are accepted.
    for headers in (DEV_PLAYER, {"Authorization": f"Bearer {LOG_TOKEN}"}):
        listed = client.get("/dev/sessions", headers=headers)
        assert listed.status_code == 200
        sessions = listed.json()["sessions"]
        assert [s["session"] for s in sessions] == ["dev-s1"]
        assert sessions[0]["eye_hints"] == 1
        assert sessions[0]["turns"] == 1
        assert sessions[0]["goals_reached"] == ["get-approval"]

    md = client.get(
        "/dev/sessions/latest?format=markdown",
        headers={"Authorization": f"Bearer {LOG_TOKEN}"},
    )
    assert md.status_code == 200
    assert "Punland Playtest Log (`dev-s1`)" in md.text
    assert "Eye hint" in md.text
    assert "Who counts as a long-standing Punlander?" in md.text
    assert "Try the Mayor" in md.text
    assert "❌ dead-end" in md.text

    as_json = client.get(
        "/dev/sessions/dev-s1?format=json",
        headers=DEV_PLAYER,
    )
    assert as_json.status_code == 200
    assert len(as_json.json()["events"]) == 6


def test_quality_report_scores_puzzle_friction(client: TestClient) -> None:
    _seed_dev_session(client, "dev-s1")
    res = client.get(
        "/dev/report?site=dev&days=7",
        headers={"Authorization": f"Bearer {LOG_TOKEN}"},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["sessions"] == 1
    goals = {g["goal"]: g for g in body["goals"]}
    assert "get-approval" in goals
    g = goals["get-approval"]
    assert g["sessions_seen"] == 1
    assert g["sessions_reached"] == 1
    assert g["completion_rate"] == 1.0
    assert g["dead_ends"] == 1
    assert g["eye_hints"] == 1
    assert g["friction_score"] > 0

    md = client.get(
        "/dev/report?site=dev&format=markdown",
        headers={"Authorization": f"Bearer {LOG_TOKEN}"},
    )
    assert md.status_code == 200
    assert "Puzzles Ranked by Friction" in md.text
    assert "`get-approval`" in md.text


def test_walk_start_and_progress_interactions_not_counted_as_dead_ends(client: TestClient) -> None:
    res = client.post(
        "/telemetry",
        headers=DEV_PLAYER,
        json={
            "session": "dev-s2",
            "game": "tune-story",
            "sent": NOW,
            "events": [
                {"kind": "goalAdded", "t": NOW - 30_000, "data": {"goal": "clean-bathroom"}},
                # Walk-start click (empty came) must not count as dead-end.
                {"kind": "interact", "t": NOW - 25_000, "data": {"hotspot": "door", "came": []}},
                # Picking up / hiding a prop must count as progress, not dead-end.
                {
                    "kind": "interact",
                    "t": NOW - 20_000,
                    "data": {"hotspot": "mess-cloth", "came": ["interacted", "hotspotHidden"]},
                },
                # Cooking / removing items must count as progress, not dead-end.
                {
                    "kind": "interact",
                    "t": NOW - 15_000,
                    "data": {"hotspot": "stove", "came": ["interacted", "itemRemoved", "said"]},
                },
                # Actual dead-end (flavor line only).
                {
                    "kind": "interact",
                    "t": NOW - 10_000,
                    "data": {"hotspot": "bin", "came": ["interacted", "said"]},
                },
                {"kind": "goal", "t": NOW - 5_000, "data": {"goal": "clean-bathroom"}},
            ],
        },
    )
    assert res.status_code == 204
    report = client.get(
        "/dev/report?site=dev&days=7",
        headers={"Authorization": f"Bearer {LOG_TOKEN}"},
    ).json()
    goals = {g["goal"]: g for g in report["goals"]}
    assert goals["clean-bathroom"]["dead_ends"] == 1
    assert report["top_dead_ends"] == [{"action": "(click) -> bin", "count": 1}]

    md = client.get(
        "/dev/sessions/dev-s2?format=markdown",
        headers={"Authorization": f"Bearer {LOG_TOKEN}"},
    ).text
    assert "Click `door`" not in md
    assert "Click `mess-cloth` → ✓" in md
    assert "Click `stove` → ✓" in md
    assert "Click `bin` → ❌ dead-end" in md
