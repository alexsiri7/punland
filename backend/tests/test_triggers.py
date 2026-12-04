"""Dialogue spec, "Objectives and triggers": a character's triggers in POST /dialogue/turn.

The model is offered the character's triggers whose conditions hold and that have not fired, as
the fire_trigger tool; the turn answers with the one it set off. The model here is a stand-in that
records each call and answers as scripted.
"""

import asyncio
import json
from typing import Any

import httpx
import pytest
from accounts import settings, signed_in
from fastapi.testclient import TestClient

from punland_api import app as app_module
from punland_api import config
from punland_api.app import create_app
from punland_api.characters import character_from
from punland_api.conversation import Conversation, prepare
from punland_api.facts import GameFacts
from punland_api.model import Reply, RequestyModel, ToolCall

PLAYER = signed_in("6f1c0e2a-4b7d-4c1e-9a53-2d8e7f0b1c94")

SHERYL = character_from(
    {
        "name": "Sheryl Caw",
        "sheet": "You are Sheryl Caw, a crow who decides who plays.",
        "canned": "Come back with a working guitar, honey.",
        "player_objective": "get a slot to play on your stage",
        "brief": [
            {"line": "You have not seen the cat's guitar yet.", "when": [{"has": "broken-guitar"}]},
            {"line": "The cat's guitar works now.", "when": [{"has": "guitar"}]},
        ],
        "triggers": [
            {
                "id": "saw-broken-guitar",
                "condition": "the cat asked to play and has shown you the guitar, and it is broken",
                "when": [{"has": "broken-guitar"}, {"not": {"shown": "fix-guitar"}}],
                "line": "This guitar is broken! Come back when you have a properly fixed one.",
            },
            {
                "id": "saw-working-guitar",
                "condition": "the cat has shown you a guitar that plays",
                "when": [{"has": "guitar"}],
            },
        ],
    },
    "sheryl-caw",
    "test",
)

LINE = {
    "line": "Show it to me, honey.",
    "options": ["Here.", "Look.", "See?"],
    "goal_reached": False,
}
FIRING = {
    "line": "This guitar is broken! Come back with a fixed one.",
    "options": ["Okay.", "Fine.", "Bye."],
    "goal_reached": False,
}


class ToolModel:
    """Answers each call with the next scripted reply; records the calls."""

    def __init__(self, *replies: Reply | str | dict) -> None:
        self.replies = list(replies)
        self.calls: list[dict[str, Any]] = []

    async def __call__(self, messages: list[dict[str, Any]], **kwargs: Any) -> Reply | str:
        self.calls.append({"messages": messages, **kwargs})
        reply = self.replies.pop(0)
        if isinstance(reply, dict):
            reply = json.dumps(reply)
        if "tools" not in kwargs and isinstance(reply, Reply):
            return reply.text or ""
        return reply


def fire(trigger: str) -> Reply:
    return Reply(
        text=None,
        tool_calls=(ToolCall("call-1", "fire_trigger", json.dumps({"trigger": trigger})),),
    )


def facts(**more: Any) -> dict:
    return {"carrying": ["broken-guitar"], "shown": ["convince-sheryl"], **more}


@pytest.fixture
def client_for(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(app_module, "load_characters", lambda: {"sheryl-caw": SHERYL})

    def make(model: ToolModel) -> TestClient:
        return TestClient(create_app(settings(), model=model))

    return make


def say(client: TestClient, reply: str | None, state: dict | None = None) -> dict:
    res = client.post(
        "/dialogue/turn",
        headers=PLAYER,
        json={"character": "sheryl-caw", "reply": reply, **({"state": state} if state else {})},
    )
    assert res.status_code == 200
    return res.json()


def test_a_fired_trigger_comes_back_with_the_line_said_as_it_fires(client_for) -> None:
    # The model calls the tool alone; a second call, told the trigger fired, gets her line.
    model = ToolModel(LINE, fire("saw-broken-guitar"), json.dumps(FIRING))
    client = client_for(model)
    say(client, None, facts())
    result = say(client, "Here's my guitar!", facts())
    assert result["fired"] == "saw-broken-guitar"
    assert result["line"] == FIRING["line"]
    assert not result["ended"]
    first, second = model.calls[1], model.calls[2]
    tool = first["tools"][0]["function"]
    assert tool["name"] == "fire_trigger"
    # Only the trigger whose conditions hold is offered.
    assert tool["parameters"]["properties"]["trigger"]["enum"] == ["saw-broken-guitar"]
    assert second["tool_choice"] == "none"
    assert second["messages"][-1]["role"] == "tool"
    assert "properly fixed one" in second["messages"][-1]["content"]


def test_the_opening_turn_offers_no_trigger(client_for) -> None:
    model = ToolModel(json.dumps(LINE))
    say(client_for(model), None, facts())
    assert "tools" not in model.calls[0]


def test_a_turn_without_a_firing_has_no_fired(client_for) -> None:
    model = ToolModel(LINE, Reply(text=json.dumps(LINE)))
    client = client_for(model)
    say(client, None, facts())
    assert "fired" not in say(client, "Can I play?", facts())


def test_no_trigger_is_offered_once_fired_or_when_its_conditions_fail(client_for) -> None:
    for state in (facts(fired=["sheryl-caw/saw-broken-guitar"]), facts(shown=["fix-guitar"])):
        model = ToolModel(LINE, json.dumps(LINE))
        client = client_for(model)
        say(client, None, state)
        say(client, "Here's my guitar!", state)
        assert "tools" not in model.calls[1]


def test_a_trigger_that_was_not_offered_is_not_fired(client_for) -> None:
    model = ToolModel(
        LINE, Reply(text=json.dumps(LINE), tool_calls=fire("saw-working-guitar").tool_calls)
    )
    client = client_for(model)
    say(client, None, facts())
    result = say(client, "Here's my guitar!", facts())
    assert "fired" not in result
    assert result["line"] == LINE["line"]


def test_a_firing_survives_a_failed_second_call(client_for) -> None:
    model = ToolModel(LINE, fire("saw-broken-guitar"), "not json")
    client = client_for(model)
    say(client, None, facts())
    result = say(client, "Here's my guitar!", facts())
    assert result["fired"] == "saw-broken-guitar"
    assert result["line"] == "This guitar is broken! Come back when you have a properly fixed one."


def test_the_prompt_gives_the_objective_and_the_game_in_words() -> None:
    state = GameFacts(
        carrying=["broken-guitar"],
        flags={"crows-explained": True},
        shown=["convince-sheryl"],
        fired=["sheryl-caw/saw-working-guitar"],
        story={
            "active": ["Convince Sheryl Caw"],
            "reached": ["Talk to the Three Crows"],
            "carrying": ["Broken guitar"],
        },
    )
    system = prepare(SHERYL, Conversation(), "Hi", facts=state).messages[0]["content"]
    assert "What the cat is trying to do: get a slot to play on your stage." in system
    assert "- The cat is working on: Convince Sheryl Caw." in system
    assert "- The cat has already done: Talk to the Three Crows." in system
    assert "- The cat carries: Broken guitar." in system
    assert "crows-explained = true" in system
    assert (
        "Already happened between you and the cat:\n  - the cat has shown you a guitar that plays"
        in system
    )
    # The brief that holds for the state, not the other.
    assert "Right now: You have not seen the cat's guitar yet." in system
    assert "guitar works now" not in system
    assert "- saw-broken-guitar: the cat asked to play and has shown you the guitar" in system


def test_requesty_sends_the_tools_and_reads_a_tool_call() -> None:
    sent: list[dict] = []

    def answer(request: httpx.Request) -> httpx.Response:
        sent.append(json.loads(request.content))
        call = {
            "id": "t1",
            "type": "function",
            "function": {"name": "fire_trigger", "arguments": '{"trigger":"x"}'},
        }
        message = {"role": "assistant", "content": None, "tool_calls": [call]}
        return httpx.Response(200, json={"choices": [{"message": message}]})

    model = RequestyModel(
        "k", "some/model", "https://router.example/v1", httpx.MockTransport(answer)
    )
    reply = asyncio.run(model([{"role": "user", "content": "hi"}], tools=[{"type": "function"}]))
    assert reply == Reply(
        text=None, tool_calls=(ToolCall("t1", "fire_trigger", '{"trigger":"x"}'),)
    )
    assert sent[0]["tools"] == [{"type": "function"}]
    assert sent[0]["tool_choice"] == "auto"
    # Room for Haiku's thinking when triggers are offered; the plain turn keeps the usual cap.
    assert sent[0]["max_tokens"] == config.TRIGGER_MAX_TOKENS


def test_a_call_without_its_argument_is_the_one_trigger_offered(client_for) -> None:
    # Haiku sometimes calls fire_trigger with {}: unambiguous while one trigger is offered.
    empty = Reply(text=None, tool_calls=(ToolCall("call-1", "fire_trigger", "{}"),))
    model = ToolModel(LINE, empty, FIRING)
    client = client_for(model)
    say(client, None, facts())
    assert say(client, "Here's my guitar!", facts())["fired"] == "saw-broken-guitar"


@pytest.mark.parametrize(
    ("carrying", "flags", "offered"),
    [
        # The guitar not left yet: he may take it in.
        (["broken-guitar", "map"], {}, ["took-guitar"]),
        # Left with him: he may hand it back; nothing to string it with yet.
        (["map", "repair-ticket"], {"guitar-at-shop": True}, ["gave-guitar-back"]),
        # Left with him, and the Mayor's hair brought: he strings it.
        (["map", "repair-ticket", "mane-string"], {"guitar-at-shop": True}, ["mended-guitar"]),
        # Brought together: he mends it there and then, without keeping the guitar first.
        (["broken-guitar", "map", "mane-string"], {}, ["mended-guitar"]),
        # Had back unstrung, then brought with the hair.
        (["broken-guitar", "map", "mane-string"], {"guitar-at-shop": "back"}, ["mended-guitar"]),
        # Mended: nothing left to do.
        (["guitar", "map"], {"guitar-at-shop": False}, []),
    ],
)
def test_the_shop_owner_is_offered_his_triggers_in_either_order(
    carrying: list[str], flags: dict, offered: list[str]
) -> None:
    # Dialogue spec, "Objectives and triggers": the music shop's owner mends the guitar with the
    # Mayor's hair, the guitar left with him first or brought with the hair.
    from punland_api.characters import load_characters
    from punland_api.conversation import offered_triggers

    owner = load_characters()["shop-owner"]
    facts = GameFacts(carrying=carrying, flags=flags, act="1")
    assert [t.id for t in offered_triggers(owner, facts)] == offered


def test_the_mayor_is_offered_her_trigger_until_she_has_given_a_hair() -> None:
    # Dialogue spec, "Objectives and triggers": the Mayor gives a hair from her mane once the cat
    # convinces her he is staying in Punland, once.
    from punland_api.characters import load_characters
    from punland_api.conversation import offered_triggers

    mayor = load_characters()["mayor"]
    carrying = GameFacts(carrying=["broken-guitar", "map"], act="1")
    assert [t.id for t in offered_triggers(mayor, carrying)] == ["gave-mane"]
    # The guitar left at the music shop: the one offered is the one its repair ticket sets off.
    at_shop = GameFacts(carrying=["map", "repair-ticket"], flags={"guitar-at-shop": True}, act="1")
    assert [t.id for t in offered_triggers(mayor, at_shop)] == ["gave-mane-ticket"]
    given = GameFacts(carrying=["map", "mane-string"], flags={"mane-given": True}, act="1")
    assert offered_triggers(mayor, given) == ()
