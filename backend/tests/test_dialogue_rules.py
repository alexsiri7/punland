"""How POST /dialogue/turn decides goals and failures, beyond the spec scenarios."""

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
from punland_api.conversation import SCRIPTED_REPLY
from punland_api.model import RequestyModel

PLAYER = signed_in("6f1c0e2a-4b7d-4c1e-9a53-2d8e7f0b1c94")
GOAL = "let the cat downstairs to play at the open mic"


class ScriptedModel:
    def __init__(self, answer: object) -> None:
        self.answer = answer
        self.calls: list[list[dict[str, str]]] = []

    async def __call__(self, messages: list[dict[str, str]]) -> str:
        self.calls.append(messages)
        return self.answer if isinstance(self.answer, str) else json.dumps(self.answer)


def answer(goal_reached: bool = False) -> dict:
    return {"line": "Hm.", "options": ["One.", "Two.", "Three."], "goal_reached": goal_reached}


def turn(client: TestClient, character: str, reply: str | None = None) -> dict:
    res = client.post(
        "/dialogue/turn", headers=PLAYER, json={"character": character, "reply": reply}
    )
    assert res.status_code == 200
    return res.json()


def reaching(result: dict) -> list[str]:
    return [o["text"] for o in result["options"] if o["reaches_goal"]]


def test_picking_a_goal_option_reaches_the_goal() -> None:
    model = ScriptedModel(answer())
    client = TestClient(create_app(settings(), model=model))
    latest = turn(client, "bouncer")
    while not reaching(latest):
        latest = turn(client, "bouncer", "Hello?")
    assert reaching(latest) == ["Three."]

    won = turn(client, "bouncer", "Three.")
    assert won == {"line": "Hm.", "options": [], "goal_reached": True, "ended": True}

    model.calls.clear()
    again = turn(client, "bouncer")
    assert reaching(again) == []
    assert GOAL not in model.calls[0][0]["content"]


def test_all_three_reach_the_goal_eventually() -> None:
    client = TestClient(create_app(settings(), model=ScriptedModel(answer())))
    turn(client, "bouncer")
    counts = [len(reaching(turn(client, "bouncer", "Hello?"))) for _ in range(6)]
    assert counts == [0, 0, 1, 1, 1, 3]


def test_typed_reply_judged_by_model() -> None:
    client = TestClient(create_app(settings(), model=ScriptedModel(answer(goal_reached=True))))
    turn(client, "bouncer")
    picked = turn(client, "bouncer", "One.")
    assert picked["goal_reached"] is False
    typed = turn(client, "bouncer", "I'm the band.")
    assert typed["goal_reached"] is True
    assert typed["ended"] is True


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
    model = RequestyModel("k", "some/model", "https://router.example/v1", httpx.MockTransport(ok))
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
        "bouncer",
        "cop",
        "sheryl-caw",
        "second-crow",
        "third-crow",
        "mayor",
        "shop-owner",
    } <= characters.keys()
    assert characters["cop"].goal is None
    cop_lines = [(m.line, m.unless_carrying) for m in characters["cop"].must_say]
    assert any("Three Crows" in line for line, _ in cop_lines)
    assert ("Grab a map from the stand, or you'll get lost.", "map") in cop_lines
    assert characters["bouncer"].goal == GOAL
    # The bartender tells what she knows as the cat chats, with no goal: the music shop and the
    # Mayor are her knowledge (docs/CONVERSATIONS.md), the rest her triggers.
    assert characters["bartender"].goal is None
    # Her own knowledge, and the common knowledge she can give too.
    assert [(k.id, k.own) for k in characters["bartender"].knowledge] == [
        ("shop-strings", True),
        ("meet-mayor", True),
        ("crows-pub", False),
    ]
    assert [t.id for t in characters["bartender"].triggers] == [
        "saw-mayors-hair",
        "full-set",
        "festival-word",
        "serve-milk",
    ]
    # The Mayor gives a hair of her mane, and the music shop's owner mends the guitar with it,
    # by their triggers as the cat chats.
    assert [t.id for t in characters["mayor"].triggers] == ["gave-mane", "gave-mane-ticket"]
    assert [t.id for t in characters["shop-owner"].triggers] == [
        "took-guitar",
        "gave-guitar-back",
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
    client = TestClient(create_app(settings(), model=ScriptedModel(answer())))
    result = turn(client, "bouncer")
    assert result.keys() == {"line", "options", "goal_reached", "ended"}
    assert [o.keys() for o in result["options"]] == [{"text", "reaches_goal"}] * 3


def test_players_have_their_own_conversations() -> None:
    model = ScriptedModel(answer())
    client = TestClient(create_app(settings(), model=model))
    turn(client, "bouncer")
    for _ in range(3):
        turn(client, "bouncer", "I play the kazoo.")

    model.calls.clear()
    other = client.post(
        "/dialogue/turn",
        headers=signed_in("0b9d4a77-1e2f-4c3a-8b6d-5e4f3a2c1d0e"),
        json={"character": "bouncer"},
    ).json()
    assert reaching(other) == []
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
    turn(client, "bouncer")

    limited = turn(client, "bouncer", "One.")
    bouncer = load_characters()["bouncer"]
    # The bouncer's goal is open, so the scripted reply that reaches it is offered.
    assert limited == {
        "line": bouncer.canned,
        "options": [{"text": SCRIPTED_REPLY, "reaches_goal": True}],
        "goal_reached": False,
        "ended": False,
        "reason": "turns",
    }
    assert len(model.calls) == 2


def test_past_the_limit_the_scripted_reply_reaches_the_goal() -> None:
    # Dialogue spec, Never stuck without the AI.
    model = ScriptedModel(answer())
    allowance = dialogue.TurnAllowance(per_day=0)
    client = TestClient(create_app(settings(), model=model, allowance=allowance))
    opening = turn(client, "bouncer")
    assert opening["options"] == [{"text": SCRIPTED_REPLY, "reaches_goal": True}]
    reached = turn(client, "bouncer", SCRIPTED_REPLY)
    assert reached["goal_reached"] is True and reached["ended"] is True
    assert model.calls == []
    # A character with no goal still just ends the conversation.
    cop = turn(client, "cop")
    assert cop["options"] == [] and cop["ended"] is True


def test_a_failing_model_falls_back_to_the_scripted_reply() -> None:
    client = TestClient(create_app(settings(), model=ScriptedModel("not json")))
    assert turn(client, "bouncer")["options"] == [{"text": SCRIPTED_REPLY, "reaches_goal": True}]
    assert turn(client, "bouncer", SCRIPTED_REPLY)["goal_reached"] is True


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
                    "/dialogue/turn", headers=PLAYER, json={"character": "bouncer", "reply": reply}
                )
                assert res.status_code == 200
                return res.json()

            await send(None)
            await asyncio.gather(send("I play the kazoo."), send("I play the tuba."))
            model.calls.clear()
            return await send("Hello?")

    third = asyncio.run(overlap())
    assert len(reaching(third)) == 1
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


def test_carrying_is_limited() -> None:
    client = TestClient(create_app(settings(), model=ScriptedModel(answer())))
    headers = signed_in("6f1c0e2a-4b7d-4c1e-9a53-2d8e7f0b1c94")
    too_many = {"character": "cop", "carrying": [f"item-{i}" for i in range(21)]}
    too_long = {"character": "cop", "carrying": ["x" * 41]}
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
    # (here: a new app on the same database) doesn't make the bouncer forget.
    model = ScriptedModel(answer())
    with TestClient(create_app(database, model=model)) as first:
        turn(first, "bouncer")
        for _ in range(3):
            latest = turn(first, "bouncer", "I play the kazoo.")
        assert len(reaching(latest)) == 1

    model.calls.clear()
    with TestClient(create_app(database, model=model)) as again:
        back = turn(again, "bouncer", "Hello?")
    assert len(reaching(back)) == 1
    assert any("kazoo" in m["content"] for m in model.calls[0])


def test_new_game_forgets_conversations(database: Settings) -> None:
    # A new game clears the save (DELETE /saves); its conversations go with it, so the
    # bouncer's goal can be reached again.
    model = ScriptedModel(answer())
    with TestClient(create_app(database, model=model)) as client:
        latest = turn(client, "bouncer")
        while not reaching(latest):
            latest = turn(client, "bouncer", "I play the kazoo.")
        assert turn(client, "bouncer", reaching(latest)[0])["goal_reached"] is True

        assert client.delete("/saves", headers=PLAYER).status_code == 204
        model.calls.clear()
        fresh = turn(client, "bouncer")
    assert reaching(fresh) == []
    assert GOAL in model.calls[0][0]["content"]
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
