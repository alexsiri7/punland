"""How POST /dialogue/turn handles turns, limits and failures, beyond the spec scenarios."""

import asyncio
import datetime as dt
import json
import uuid
from pathlib import Path

import httpx
import pytest
from accounts import settings, signed_in
from fastapi.testclient import TestClient

from punland_api import dialogue
from punland_api.app import create_app
from punland_api.characters import load_characters
from punland_api.config import Settings
from punland_api.model import RequestyModel

PLAYER = signed_in("6f1c0e2a-4b7d-4c1e-9a53-2d8e7f0b1c94")


class ScriptedModel:
    def __init__(self, answer: object) -> None:
        self.answer = answer
        self.calls: list[list[dict[str, str]]] = []

    async def __call__(self, messages: list[dict[str, str]]) -> str:
        self.calls.append(messages)
        return self.answer if isinstance(self.answer, str) else json.dumps(self.answer)


def answer() -> dict:
    return {"line": "Hm.", "options": ["One.", "Two.", "Three."]}


def turn(client: TestClient, character: str, reply: str | None = None) -> dict:
    res = client.post(
        "/dialogue/turn",
        headers=PLAYER,
        json={"character": character, "reply": reply, "state": {"plan": {}}},
    )
    assert res.status_code == 200
    return res.json()


@pytest.mark.parametrize(
    "raw", ["not json", json.dumps({"line": "Hm.", "options": ["One.", "Two."]})]
)
def test_malformed_answer_gives_canned_line(raw: str) -> None:
    client = TestClient(create_app(settings(), model=ScriptedModel(raw)))
    result = turn(client, "cop")
    assert result["line"].strip() and result["line"] != "Hm."
    assert result["ended"] is True
    assert result["options"] == []


def test_unknown_character_is_404() -> None:
    client = TestClient(create_app(settings(), model=ScriptedModel(answer())))
    res = client.post("/dialogue/turn", headers=PLAYER, json={"character": "nobody"})
    assert res.status_code == 404


def test_without_a_key_the_character_gives_canned_line() -> None:
    client = TestClient(create_app(settings()))
    result = turn(client, "cop")
    assert result["ended"] is True
    assert result["options"] == []


def test_requesty_model_request() -> None:
    seen: list[httpx.Request] = []

    def ok(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json={"choices": [{"message": {"content": "{}"}}]})

    messages = [{"role": "user", "content": "Hi."}]
    model = RequestyModel(
        "k", "some/model", "https://router.example/v1", httpx.MockTransport(ok), effort="low"
    )
    assert asyncio.run(model(messages)) == "{}"
    assert seen[0].method == "POST"
    assert str(seen[0].url) == "https://router.example/v1/chat/completions"
    assert seen[0].headers["Authorization"] == "Bearer k"
    body = json.loads(seen[0].content)
    assert body["model"] == "some/model"
    assert body["messages"] == messages

    failing = RequestyModel(
        "k",
        "some/model",
        "https://router.example/v1",
        httpx.MockTransport(lambda _: httpx.Response(500)),
    )
    with pytest.raises(httpx.HTTPStatusError):
        asyncio.run(failing(messages))


def test_character_content_loads() -> None:
    characters = load_characters()
    assert {
        "bartender",
        "cop",
        "sheryl-caw",
        "second-crow",
        "third-crow",
        "mayor",
        "shop-owner",
    } <= characters.keys()
    cop_lines = [(m.line, m.unless_carrying) for m in characters["cop"].must_say]
    assert len(cop_lines) == 1
    assert cop_lines[0][0].strip() and cop_lines[0][1] == "map"
    # The cop names The Three Crows himself, the fact the cat obtains off the coach.
    assert ("crows-named", True) in [(k.id, k.own) for k in characters["cop"].knowledge]
    # The bartender tells what she knows as the cat chats: the music shop and the
    # Mayor are her knowledge (docs/CONVERSATIONS.md), the rest her triggers.
    assert [(k.id, k.own) for k in characters["bartender"].knowledge] == [
        ("shop-strings", True),
        ("meet-mayor", True),
        ("trial-job", True),
        ("job-hired", True),
        ("prime-slot-ideas", True),
        ("mayor-office", False),
        ("crows-named", False),
        ("lessons-lead", False),
        ("climb-lead", False),
        ("page-lead", False),
        ("haunts-lead", False),
        ("amp-manual-lead", False),
    ]
    assert [t.id for t in characters["bartender"].triggers] == [
        "offered-job",
        "hired",
        "prime-slot-plan",
        "booked-prime-slot",
        "serve-milk",
        "milk-for-omelette",
        "invited-to-rehearsals",
        "basement-rehearsals",
        "told-her-home",
        "asked-about-her",
        "thanked-bartender",
        "told-her-name",
        "said-goodnight",
        "song-listener",
    ]
    # The Mayor asks for a flat key and gives her approval for it, and the music shop's owner
    # strings the guitar with a hair of her mane and hands it back once paid, by their triggers.
    assert [t.id for t in characters["mayor"].triggers] == ["asked-for-key", "gave-mane"]
    assert [t.id for t in characters["shop-owner"].triggers] == [
        "took-guitar",
        "gave-guitar-back",
        "strung-guitar",
        "mended-guitar",
    ]


def test_must_say_items_are_frontend_items() -> None:
    # The frontend sends `carrying` as ids from its items.json; a renamed item would leave a
    # character's must_say line on for good.
    items_json = Path(__file__).parents[2] / "frontend/src/content/items.json"
    items = json.loads(items_json.read_text())["items"]
    for character in load_characters().values():
        for must in character.must_say:
            assert must.unless_carrying in (None, *items), (character.id, must.unless_carrying)


def test_answer_matches_the_frontend_wire_shape() -> None:
    # frontend/tests/e2e/play.ts declares the same answer as DialogueTurn; keep them in step.
    # `goal_reached` and `reaches_goal` stay false on the wire for one release after #533 so
    # already-loaded clients don't treat turns as offline.
    client = TestClient(create_app(settings(), model=ScriptedModel(answer())))
    result = turn(client, "cop")
    assert result.keys() == {"line", "options", "goal_reached", "ended"}
    assert result["goal_reached"] is False
    assert [o.keys() for o in result["options"]] == [{"text", "leave", "reaches_goal"}] * 3
    assert all(o["reaches_goal"] is False for o in result["options"])


def test_players_have_their_own_conversations() -> None:
    model = ScriptedModel(answer())
    client = TestClient(create_app(settings(), model=model))
    turn(client, "cop")
    turn(client, "cop", "I play the kazoo.")

    model.calls.clear()
    client.post(
        "/dialogue/turn",
        headers=signed_in("0b9d4a77-1e2f-4c3a-8b6d-5e4f3a2c1d0e"),
        json={"character": "cop", "state": {"plan": {}}},
    )
    assert not any("kazoo" in m["content"] for m in model.calls[0])


def test_turn_allowance_is_per_player_and_resets_each_day() -> None:
    day = dt.date(2026, 10, 26)
    allowance = dialogue.TurnAllowance(per_day=2, today=lambda: day)
    a, b = uuid.uuid4(), uuid.uuid4()
    assert [allowance.take(a) for _ in range(3)] == [True, True, False]
    assert allowance.take(b) is True

    day += dt.timedelta(days=1)
    assert allowance.take(a) is True


def test_limit_spans_characters() -> None:
    model = ScriptedModel(answer())
    allowance = dialogue.TurnAllowance(per_day=2)
    client = TestClient(create_app(settings(), model=model, allowance=allowance))
    turn(client, "cop")
    turn(client, "bartender")

    limited = turn(client, "bartender", "One.")
    bartender = load_characters()["bartender"]
    assert limited == {
        "line": bartender.canned,
        "options": [],
        "goal_reached": False,
        "ended": True,
        "reason": "turns",
    }
    assert len(model.calls) == 2


def test_past_the_limit_the_character_gives_its_canned_line() -> None:
    model = ScriptedModel(answer())
    allowance = dialogue.TurnAllowance(per_day=0)
    client = TestClient(create_app(settings(), model=model, allowance=allowance))
    cop = turn(client, "cop")
    assert cop["options"] == [] and cop["ended"] is True and cop["reason"] == "turns"
    assert model.calls == []


class SlowModel(ScriptedModel):
    async def __call__(self, messages: list[dict[str, str]]) -> str:
        await asyncio.sleep(0.05)
        return await super().__call__(messages)


def test_overlapping_turns_are_both_remembered() -> None:
    model = SlowModel(answer())
    app = create_app(settings(), model=model)

    async def overlap() -> dict:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:

            async def send(reply: str | None) -> dict:
                res = await client.post(
                    "/dialogue/turn",
                    headers=PLAYER,
                    json={"character": "cop", "reply": reply, "state": {"plan": {}}},
                )
                assert res.status_code == 200
                return res.json()

            await send(None)
            await asyncio.gather(send("I play the kazoo."), send("I play the tuba."))
            model.calls.clear()
            return await send("Hello?")

    asyncio.run(overlap())
    said = [m["content"] for m in model.calls[0]]
    assert "I play the kazoo." in said and "I play the tuba." in said


def test_talking_needs_a_signed_in_player() -> None:
    # The same signed-in account the game saves under (progress spec, Autosave).
    model = ScriptedModel(answer())
    client = TestClient(create_app(settings(), model=model))
    body = {"character": "cop"}
    assert client.post("/dialogue/turn", json=body).status_code == 401
    anonymous = {"X-Player-Id": "6f1c0e2a-4b7d-4c1e-9a53-2d8e7f0b1c94"}
    assert client.post("/dialogue/turn", headers=anonymous, json=body).status_code == 401
    assert model.calls == []


def test_hiccups_cure_matches_frontend_knowledge_without_guitar_chord() -> None:
    knowledge_json = Path(__file__).parents[2] / "frontend/src/content/knowledge.json"
    items = json.loads(knowledge_json.read_text())["knowledge"]
    hiccups = next(item for item in items if item["id"] == "hiccups-cure")
    assert "guitar chord" not in hiccups["fact"].lower()
    assert "guitar chord" not in hiccups["line"].lower()

    characters = load_characters()
    expected_holders = set(hiccups["spread"]["among"])
    actual_holders: set[str] = set()
    for character in characters.values():
        for entry in character.knowledge:
            if entry.id == "hiccups-cure":
                actual_holders.add(character.id)
                assert entry.fact == hiccups["fact"], character.id
                assert entry.line == hiccups["line"], character.id
                assert "guitar chord" not in entry.fact.lower(), character.id
                assert "guitar chord" not in entry.line.lower(), character.id
    assert actual_holders == expected_holders


def test_carrying_is_limited() -> None:
    client = TestClient(create_app(settings(), model=ScriptedModel(answer())))
    headers = signed_in("6f1c0e2a-4b7d-4c1e-9a53-2d8e7f0b1c94")
    # Late multi-act saves legitimately carry >20 items; carrying aligns with GameFacts.carrying.
    late_game = {
        "character": "cop",
        "carrying": [f"item-{i}" for i in range(25)],
        "state": {"carrying": [f"item-{i}" for i in range(25)]},
    }
    assert client.post("/dialogue/turn", headers=headers, json=late_game).status_code == 200
    too_many = {"character": "cop", "carrying": [f"item-{i}" for i in range(201)]}
    too_long = {"character": "cop", "carrying": ["x" * 65]}
    assert client.post("/dialogue/turn", headers=headers, json=too_many).status_code == 422
    assert client.post("/dialogue/turn", headers=headers, json=too_long).status_code == 422


def test_the_game_state_is_taken_and_limited() -> None:
    client = TestClient(create_app(settings(), model=ScriptedModel(answer())))
    headers = signed_in("6f1c0e2a-4b7d-4c1e-9a53-2d8e7f0b1c94")
    state = {"carrying": ["map"], "flags": {"arrived": True}, "act": "1", "goals": []}
    ok = {"character": "cop", "state": state}
    assert client.post("/dialogue/turn", headers=headers, json=ok).status_code == 200
    many_flags = {"character": "cop", "state": {"flags": {f"f{i}": True for i in range(201)}}}
    assert client.post("/dialogue/turn", headers=headers, json=many_flags).status_code == 422


@pytest.fixture
def database(tmp_path: Path) -> Settings:
    return settings(database_url=f"sqlite:///{tmp_path}/punland.db")


def test_characters_remember_across_a_restart(database: Settings) -> None:
    # Characters remember: the conversation is kept with the player's game, so a redeploy
    # (here: a new app on the same database) doesn't make the character forget.
    model = ScriptedModel(answer())
    with TestClient(create_app(database, model=model)) as first:
        turn(first, "cop")
        turn(first, "cop", "I play the kazoo.")

    model.calls.clear()
    with TestClient(create_app(database, model=model)) as again:
        turn(again, "cop", "Hello?")
    assert any("kazoo" in m["content"] for m in model.calls[0])


def test_new_game_forgets_conversations(database: Settings) -> None:
    # A new game clears the save (DELETE /saves); its conversations go with it.
    model = ScriptedModel(answer())
    with TestClient(create_app(database, model=model)) as client:
        turn(client, "cop")
        turn(client, "cop", "I play the kazoo.")

        assert client.delete("/saves", headers=PLAYER).status_code == 204
        model.calls.clear()
        turn(client, "cop")
    assert not any("kazoo" in m["content"] for m in model.calls[0])


def test_unusable_database_keeps_the_dialogue_going(tmp_path: Path) -> None:
    # A database that can't be used disables saves, never the dialogue.
    broken = settings(database_url=f"sqlite:///{tmp_path}/missing-dir/punland.db")
    model = ScriptedModel(answer())
    with TestClient(create_app(broken, model=model)) as client:
        turn(client, "cop")
        turn(client, "cop", "I play the kazoo.")
        model.calls.clear()
        turn(client, "cop")
    assert any("kazoo" in m["content"] for m in model.calls[0])
