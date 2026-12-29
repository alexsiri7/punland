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
from plans import plan_for

from punland_api import app as app_module
from punland_api import config
from punland_api.app import create_app
from punland_api.characters import character_from
from punland_api.conversation import Conversation, prepare
from punland_api.facts import GameFacts, PromptPlan, TriggerPlan, condition_id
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
}
FIRING = {
    "line": "This guitar is broken! Come back with a fixed one.",
    "options": ["Okay.", "Fine.", "Bye."],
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
    base: dict[str, Any] = {
        "carrying": ["broken-guitar"],
        "shown": ["convince-sheryl"],
        "plan": {"triggers": [{"id": "saw-broken-guitar", "state": "open"}]},
    }
    return {**base, **more}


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
    assert result["fired"] == ["saw-broken-guitar"]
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


def test_a_trigger_set_off_in_the_json_answer_fires_with_its_line(client_for) -> None:
    # Haiku sometimes says a trigger's line without calling the tool (play-test 2026-12-10).
    model = ToolModel(LINE, Reply(text=json.dumps({**FIRING, "trigger": "saw-broken-guitar"})))
    client = client_for(model)
    say(client, None, facts())
    result = say(client, "Here's my guitar!", facts())
    assert result["fired"] == ["saw-broken-guitar"]
    assert result["line"] == FIRING["line"]
    assert len(model.calls) == 2
    assert '"trigger": "<id>"' in model.calls[1]["messages"][0]["content"]


def test_a_json_trigger_that_was_not_offered_is_not_fired(client_for) -> None:
    model = ToolModel(LINE, Reply(text=json.dumps({**FIRING, "trigger": "saw-working-guitar"})))
    client = client_for(model)
    say(client, None, facts())
    assert "fired" not in say(client, "Here's my guitar!", facts())


def test_no_trigger_is_offered_once_fired_or_when_its_conditions_fail(client_for) -> None:
    for state in (
        facts(fired=["sheryl-caw/saw-broken-guitar"]),
        facts(shown=["fix-guitar"], plan={"triggers": []}),
    ):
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
    assert result["fired"] == ["saw-broken-guitar"]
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
        plan=plan_for(
            SHERYL,
            holding=[{"has": "broken-guitar"}],
            triggers=[("saw-broken-guitar", "open")],
        ),
    )
    system = prepare(SHERYL, Conversation(), "Hi", facts=state).messages[0]["content"]
    assert "What the cat is trying to do: get a slot to play on your stage." in system
    assert "- The cat is working on: Convince Sheryl Caw." in system
    assert "- The cat has already done: Talk to the Three Crows." in system
    assert "- The cat carries: Broken guitar." in system
    assert "crows-explained" not in system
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
        "k", "some/model", "https://router.example/v1", httpx.MockTransport(answer), effort="low"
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
    assert say(client, "Here's my guitar!", facts())["fired"] == ["saw-broken-guitar"]


def _elvis(extra_trigger: bool = False):
    triggers: list[dict[str, Any]] = [
        {
            "id": "join-band",
            "condition": "you to join his band",
            "when": [{"stat": "score", "atLeast": 400}],
            "notYet": [
                {
                    "when": [{"not": {"talked": "bartender"}}],
                    "text": "You haven't heard anyone at the pub vouch for him yet",
                },
                {
                    "text": (
                        "He hasn't built enough buzz around town yet for you to put your name "
                        "on his bill."
                    ),
                },
            ],
            "line": "You've got the whole town talking, kid. Count me in.",
        }
    ]
    if extra_trigger:
        triggers.append(
            {
                "id": "share-gossip",
                "condition": "gossip about the local scene",
                "when": [],
                "line": "Word on the street is everyone's tuning up.",
            }
        )
    return character_from(
        {
            "name": "Elvis Parsley",
            "sheet": "You are Elvis Parsley, a cool herbivore crooner.",
            "canned": "Come back when the town's humming your name, kid.",
            "triggers": triggers,
        },
        "elvis-parsley",
        "elvis-parsley.json",
    )


def test_not_yet_prompt_when_gate_fails_and_when_gate_holds(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Dialogue spec, "Objectives and triggers" (#531, schema 1.46):
    # Scenario: A trigger whose conditions do not hold yet.
    # With score below 400, Elvis's prompt carries the first holding `notYet` text and no
    # `fire_trigger` enum entry for joining; at 400+, joining is offered and `notYet` is gone.
    elvis = _elvis(extra_trigger=True)
    monkeypatch.setattr(app_module, "load_characters", lambda: {"elvis-parsley": elvis})
    model = ToolModel(LINE, LINE, LINE, LINE)
    client = TestClient(create_app(settings(), model=model))

    def ask_elvis(reply: str | None, state: dict[str, Any]) -> dict[str, Any]:
        res = client.post(
            "/dialogue/turn",
            headers=PLAYER,
            json={"character": "elvis-parsley", "reply": reply, "state": state},
        )
        assert res.status_code == 200
        return res.json()

    not_yet_first = condition_id([{"not": {"talked": "bartender"}}])
    not_yet_second = condition_id([])

    # Opening turn below gate, hasn't talked to bartender -> first notYet entry holds.
    ask_elvis(
        None,
        {
            "stats": {"score": 200},
            "talked": [],
            "plan": {
                "triggers": [
                    {"id": "join-band", "state": "notYet", "not_yet": not_yet_first},
                    {"id": "share-gossip", "state": "open"},
                ]
            },
        },
    )
    opening_system = model.calls[0]["messages"][0]["content"]
    assert (
        'If the cat asks for this, it can\'t happen yet: "you to join his band". '
        "Your reason: You haven't heard anyone at the pub vouch for him yet. "
        "Refuse kindly, in your own words; never promise it, and "
        "don't bring it up yourself."
    ) in opening_system
    assert "buzz around town" not in opening_system
    assert "tools" not in model.calls[0]

    # Reply turn below gate, still hasn't talked to bartender -> first notYet, no join-band enum.
    ask_elvis(
        "Will you join my band?",
        {
            "stats": {"score": 200},
            "talked": [],
            "plan": {
                "triggers": [
                    {"id": "join-band", "state": "notYet", "not_yet": not_yet_first},
                    {"id": "share-gossip", "state": "open"},
                ]
            },
        },
    )
    below_first = model.calls[1]
    assert (
        'If the cat asks for this, it can\'t happen yet: "you to join his band". '
        "Your reason: You haven't heard anyone at the pub vouch for him yet. "
        "Refuse kindly, in your own words; never promise it, and "
        "don't bring it up yourself."
    ) in below_first["messages"][0]["content"]
    assert "buzz around town" not in below_first["messages"][0]["content"]
    enum = below_first["tools"][0]["function"]["parameters"]["properties"]["trigger"]["enum"]
    assert enum == ["share-gossip"]
    assert "join-band" not in enum

    # Reply turn below gate, talked to bartender -> falls through to second notYet entry,
    # and trailing period in text does not produce a double period.
    ask_elvis(
        "How about now?",
        {
            "stats": {"score": 399},
            "talked": ["bartender"],
            "plan": {
                "triggers": [
                    {"id": "join-band", "state": "notYet", "not_yet": not_yet_second},
                    {"id": "share-gossip", "state": "open"},
                ]
            },
        },
    )
    below_second = model.calls[2]
    prompt_second = below_second["messages"][0]["content"]
    assert (
        'If the cat asks for this, it can\'t happen yet: "you to join his band". '
        "Your reason: He hasn't built enough buzz around town yet "
        "for you to put your name on his bill. "
        "Refuse kindly, in your own words; never promise it, and "
        "don't bring it up yourself."
    ) in prompt_second
    assert ".." not in prompt_second
    assert "vouch for him" not in prompt_second
    assert "399" not in prompt_second and "400" not in prompt_second
    enum2 = below_second["tools"][0]["function"]["parameters"]["properties"]["trigger"]["enum"]
    assert enum2 == ["share-gossip"]

    # Reply turn at score 400 -> gate holds, join-band is offered, notYet is omitted.
    ask_elvis(
        "Join my band!",
        {
            "stats": {"score": 400},
            "talked": ["bartender"],
            "plan": {
                "triggers": [
                    {"id": "join-band", "state": "open"},
                    {"id": "share-gossip", "state": "open"},
                ]
            },
        },
    )
    at_gate = model.calls[3]
    prompt_gate = at_gate["messages"][0]["content"]
    assert "can't happen yet" not in prompt_gate
    assert "Refuse kindly" not in prompt_gate
    assert "buzz around town" not in prompt_gate
    enum3 = at_gate["tools"][0]["function"]["parameters"]["properties"]["trigger"]["enum"]
    assert enum3 == ["join-band", "share-gossip"]


def test_not_yet_with_only_gated_trigger_sends_no_tools(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    elvis = _elvis(extra_trigger=False)
    monkeypatch.setattr(app_module, "load_characters", lambda: {"elvis-parsley": elvis})
    model = ToolModel(LINE, LINE)
    client = TestClient(create_app(settings(), model=model))

    for reply in (None, "Join my band?"):
        res = client.post(
            "/dialogue/turn",
            headers=PLAYER,
            json={
                "character": "elvis-parsley",
                "reply": reply,
                "state": {
                    "stats": {"score": 150},
                    "talked": ["bartender"],
                    "plan": {
                        "triggers": [
                            {
                                "id": "join-band",
                                "state": "notYet",
                                "not_yet": condition_id([]),
                            }
                        ]
                    },
                },
            },
        )
        assert res.status_code == 200
    assert "tools" not in model.calls[1]
    assert "buzz around town" in model.calls[1]["messages"][0]["content"]


def test_every_planned_not_yet_trigger_appears_in_the_prompt(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    character = character_from(
        {
            "name": "Elvis Parsley",
            "sheet": "You are Elvis Parsley, a cool herbivore crooner.",
            "canned": "Come back later, kid.",
            "triggers": [
                {
                    "id": "join-band",
                    "condition": "you to join his band",
                    "when": [{"stat": "score", "atLeast": 400}],
                    "notYet": [
                        {
                            "when": [{"not": {"talked": "bartender"}}],
                            "text": "You haven't heard anyone at the pub vouch for him yet",
                        },
                        {"text": "He needs more buzz around town first."},
                    ],
                },
                {
                    "id": "lend-amp",
                    "condition": "to borrow your spare amp",
                    "when": [{"flag": "soundcheck-done"}],
                    "notYet": [{"text": "You only lend gear to acts who have done a soundcheck."}],
                },
            ],
        },
        "elvis-parsley",
        "elvis-parsley.json",
    )
    monkeypatch.setattr(app_module, "load_characters", lambda: {"elvis-parsley": character})
    model = ToolModel(LINE, LINE)
    client = TestClient(create_app(settings(), model=model))

    # A game sending no `state` gets the canned line with reason="unavailable" and no model call.
    no_state = client.post(
        "/dialogue/turn",
        headers=PLAYER,
        json={"character": "elvis-parsley", "reply": "Join my band?"},
    )
    assert no_state.status_code == 200
    assert no_state.json()["reason"] == "unavailable"
    assert no_state.json()["line"] == "Come back later, kid."
    assert model.calls == []

    # With a plan naming both notYet triggers, both reasons are rendered with no tools.
    plan = {
        "triggers": [
            {
                "id": "join-band",
                "state": "notYet",
                "not_yet": condition_id([{"not": {"talked": "bartender"}}]),
            },
            {"id": "lend-amp", "state": "notYet", "not_yet": condition_id([])},
        ]
    }
    for reply in (None, "Join my band and lend me your amp?"):
        res = client.post(
            "/dialogue/turn",
            headers=PLAYER,
            json={"character": "elvis-parsley", "reply": reply, "state": {"plan": plan}},
        )
        assert res.status_code == 200

    for call in model.calls:
        assert "tools" not in call
        system = call["messages"][0]["content"]
        assert (
            'If the cat asks for this, it can\'t happen yet: "you to join his band". '
            "Your reason: You haven't heard anyone at the pub vouch for him yet. "
            "Refuse kindly, in your own words; never promise it, and "
            "don't bring it up yourself."
        ) in system
        assert (
            'If the cat asks for this, it can\'t happen yet: "to borrow your spare amp". '
            "Your reason: You only lend gear to acts who have done a soundcheck. "
            "Refuse kindly, in your own words; never promise it, and "
            "don't bring it up yourself."
        ) in system


def test_not_yet_is_omitted_when_spent_or_no_entry_holds_and_keeps_objective_open() -> None:
    from punland_api.conversation import OBJECTIVE_DONE
    from punland_api.eligibility import objective_done

    elvis = _elvis(extra_trigger=False)
    below = GameFacts(
        stats={"score": 100},
        talked=["bartender"],
        spent=[],
        pending=[],
        plan=PromptPlan(
            triggers=(TriggerPlan(id="join-band", state="notYet", not_yet=condition_id([])),)
        ),
    )
    # While notYet holds, Elvis is not done: his prompt must not claim everything is settled.
    assert not objective_done(elvis, below)
    below_prompt = prepare(elvis, Conversation(), "Join?", facts=below)
    assert OBJECTIVE_DONE not in below_prompt.messages[0]["content"]
    assert "buzz around town" in below_prompt.messages[0]["content"]
    assert below_prompt.offered == ()

    # Once spent (even if score drops below 400), notYet is omitted and objective is done.
    spent = GameFacts(
        stats={"score": 100},
        talked=["bartender"],
        fired=["elvis-parsley/join-band"],
        spent=["elvis-parsley/join-band"],
        pending=[],
        plan=PromptPlan(),
    )
    assert objective_done(elvis, spent)
    spent_prompt = prepare(elvis, Conversation(), "Hi!", facts=spent)
    assert "can't happen yet" not in spent_prompt.messages[0]["content"]
    assert "buzz around town" not in spent_prompt.messages[0]["content"]

    # When no notYet entry's `when` holds (plan has state="later"), nothing is emitted.
    picky = character_from(
        {
            "name": "Picky",
            "sheet": "Picky.",
            "canned": "No.",
            "triggers": [
                {
                    "id": "deal",
                    "condition": "a deal",
                    "when": [{"stat": "score", "atLeast": 400}],
                    "notYet": [{"when": [{"flag": "met-once"}], "text": "Not ready yet"}],
                }
            ],
        },
        "picky",
        "picky.json",
    )
    prompt = prepare(
        picky,
        Conversation(),
        "Deal?",
        facts=GameFacts(
            stats={"score": 100},
            plan=PromptPlan(triggers=(TriggerPlan(id="deal", state="later"),)),
        ),
    )
    assert "can't happen yet" not in prompt.messages[0]["content"]


def test_character_from_refuses_malformed_not_yet() -> None:
    base = {
        "name": "Elvis",
        "sheet": "Cool.",
        "canned": "Not now.",
        "triggers": [{"id": "join", "condition": "joining", "when": []}],
    }
    for bad in (
        "not-a-list",
        ["not-an-object"],
        [{"text": "  "}],
        [{"text": "Wait.", "when": [{"bogus": True}]}],
    ):
        data = json.loads(json.dumps(base))
        data["triggers"][0]["notYet"] = bad
        with pytest.raises(ValueError):
            character_from(data, "elvis", "elvis.json")


def test_triggers_brief_never_asks_model_to_judge_a_show() -> None:
    # Requirement: Showing a character an item. Showing is an engine fact; trigger guidance tells
    # the model not to judge shows from typed words, and sheets omit "has actually shown you".
    from punland_api.characters import load_characters
    from punland_api.conversation import triggers_brief

    for character in load_characters().values():
        for trigger in character.triggers:
            assert "has actually shown you" not in trigger.condition.lower()
    brief = triggers_brief(SHERYL.triggers)
    assert "has actually shown you" not in brief.lower()
    assert "holds an item up" in brief


def test_not_yet_and_showing_work_together(monkeypatch: pytest.MonkeyPatch) -> None:
    # A gated trigger with `notYet` stays active (and keeps objective_done False, with no tools
    # offered) when the cat shows an item mid-chat; if another trigger fires from Show, the gated
    # trigger's `notYet` still appears, while a trigger that just fired never appears as `notYet`.
    from punland_api.conversation import OBJECTIVE_DONE

    elvis = character_from(
        {
            "name": "Elvis Parsley",
            "sheet": "You are Elvis Parsley, a cool herbivore crooner.",
            "canned": "Come back later, kid.",
            "triggers": [
                {
                    "id": "join-band",
                    "condition": "you to join his band",
                    "when": [{"stat": "score", "atLeast": 400}, {"has": "guitar"}],
                    "notYet": [
                        {
                            "when": [{"not": {"talked": "bartender"}}],
                            "text": "You haven't heard anyone at the pub vouch for him yet.",
                        },
                        {"text": "He needs more buzz around town first."},
                    ],
                    "line": "Count me in, kid.",
                },
                {
                    "id": "admire-map",
                    "condition": "the cat showed you his map",
                    "when": [{"has": "map"}],
                    "line": "Nice map, kid.",
                },
            ],
        },
        "elvis-parsley",
        "elvis-parsley.json",
    )
    monkeypatch.setattr(app_module, "load_characters", lambda: {"elvis-parsley": elvis})
    model = ToolModel(LINE, LINE, LINE)
    client = TestClient(create_app(settings(), model=model))

    not_yet_first = condition_id([{"not": {"talked": "bartender"}}])
    not_yet_second = condition_id([])

    # Open the chat and say a line so showing happens mid-chat.
    res = client.post(
        "/dialogue/turn",
        headers=PLAYER,
        json={
            "character": "elvis-parsley",
            "reply": "Will you join my band?",
            "state": {
                "carrying": ["guitar", "map"],
                "stats": {"score": 200},
                "talked": [],
                "fired": [],
                "spent": [],
                "pending": [],
                "plan": {
                    "triggers": [
                        {"id": "join-band", "state": "notYet", "not_yet": not_yet_first},
                        {"id": "admire-map", "state": "open"},
                    ]
                },
            },
        },
    )
    assert res.status_code == 200

    # Show the guitar while the score gate fails: no trigger fires, no tools offered,
    # `notYet` stays in the system prompt, objective is not done, and the show is an engine fact.
    res = client.post(
        "/dialogue/turn",
        headers=PLAYER,
        json={
            "character": "elvis-parsley",
            "reply": None,
            "showing": "Guitar",
            "state": {
                "carrying": ["guitar", "map"],
                "stats": {"score": 200},
                "talked": [],
                "fired": [],
                "spent": [],
                "pending": [],
                "plan": {
                    "triggers": [
                        {"id": "join-band", "state": "notYet", "not_yet": not_yet_first},
                        {"id": "admire-map", "state": "open"},
                    ]
                },
            },
        },
    )
    assert res.status_code == 200
    call = model.calls[1]
    assert "tools" not in call
    system = call["messages"][0]["content"]
    assert "You haven't heard anyone at the pub vouch for him yet." in system
    assert "Refuse kindly, in your own words; never promise it," in system
    assert OBJECTIVE_DONE not in system
    assert call["messages"][-1] == {
        "role": "user",
        "content": "(The cat holds up Guitar (this really happened).)",
    }

    # Show the map, firing `admire-map`, while `join-band` is still gated (talked to bartender ->
    # second notYet entry holds): both `Just now, this happened` for `admire-map` AND `notYet` for
    # `join-band` appear in the prompt.
    res = client.post(
        "/dialogue/turn",
        headers=PLAYER,
        json={
            "character": "elvis-parsley",
            "reply": None,
            "showing": "Map",
            "fired": "admire-map",
            "state": {
                "carrying": ["guitar", "map"],
                "stats": {"score": 200},
                "talked": ["bartender"],
                "fired": ["elvis-parsley/admire-map"],
                "spent": ["elvis-parsley/admire-map"],
                "pending": [],
                "plan": {
                    "triggers": [
                        {"id": "join-band", "state": "notYet", "not_yet": not_yet_second},
                    ]
                },
            },
        },
    )
    assert res.status_code == 200
    call2 = model.calls[2]
    assert "tools" not in call2
    system2 = call2["messages"][0]["content"]
    assert "Just now, this happened: the cat showed you his map." in system2
    assert "He needs more buzz around town first." in system2
    assert "Already happened between you and the cat" not in system2
    assert OBJECTIVE_DONE not in system2

    # If the gated trigger itself just fired (even when `facts` has no `fired`), `notYet` is
    # omitted for it so the prompt never contradicts `Just now, this happened`.
    fired_prompt = prepare(
        elvis,
        Conversation(),
        None,
        facts=GameFacts(
            carrying=["guitar"],
            stats={"score": 200},
            talked=["bartender"],
            plan=PromptPlan(
                triggers=(TriggerPlan(id="join-band", state="notYet", not_yet=not_yet_second),)
            ),
        ),
        showing="Guitar",
        fired="join-band",
    )
    assert fired_prompt.just_fired is not None
    assert "Just now, this happened: you to join his band." in fired_prompt.messages[0]["content"]
    assert "can't happen yet" not in fired_prompt.messages[0]["content"]
