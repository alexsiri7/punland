"""Acceptance tests for openspec/specs/dialogue/spec.md, the backend's side (#6, #7).

The game talks to POST /dialogue/turn as the signed-in account (Authorization) and
{"character": <id>, "reply": <text, or null to start>, "carrying": [<item id>, ...]}; the
answer is
{"line", "options": [{"text", "reaches_goal"}], "goal_reached", "ended"}.

The model is replaced by a fake that records the chat messages it is sent and answers in
the JSON the dialogue prompt asks for, {"line", "options": [three strings], "goal_reached"};
the app is given it as create_app(settings, model=<async callable: messages -> str>).
"""

import json

import pytest
from accounts import settings, signed_in
from fastapi.testclient import TestClient

from punland_api.app import create_app
from punland_api.characters import Says, load_characters, says_from
from punland_api.conversation import Conversation, build_messages, prepare
from punland_api.facts import GameFacts, Story

PLAYER = signed_in("6f1c0e2a-4b7d-4c1e-9a53-2d8e7f0b1c94")
NEVER_REACHES = ["I like your hat.", "Nice night for it.", "Is that a new door?"]


class FakeModel:
    def __init__(self) -> None:
        self.calls: list[list[dict[str, str]]] = []

    async def __call__(self, messages: list[dict[str, str]]) -> str:
        self.calls.append(messages)
        return json.dumps({"line": "Hm.", "options": NEVER_REACHES})


class UnreachableModel:
    async def __call__(self, messages: list[dict[str, str]]) -> str:
        raise ConnectionError("model unreachable")


def dialogue_client(model: object) -> TestClient:
    # No per-address request limits here: test_limits.py has those.
    return TestClient(create_app(settings(), model=model, rules=[]))


def turn(
    client: TestClient, character: str, reply: str | None = None, carrying: list[str] | None = None
) -> dict:
    body = {"character": character, "reply": reply}
    if carrying is not None:
        body["carrying"] = carrying
    res = client.post("/dialogue/turn", headers=PLAYER, json=body)
    assert res.status_code == 200
    return res.json()


def test_escalating_options() -> None:
    # Requirement: Conversation goals. Suggested replies lean further towards the goal the
    # more the player tries: none at first, later at least one.
    client = dialogue_client(FakeModel())
    first = turn(client, "bouncer")
    assert len(first["options"]) == 3
    assert not any(option["reaches_goal"] for option in first["options"])

    latest = first
    for attempt in range(10):
        latest = turn(client, "bouncer", NEVER_REACHES[attempt % 3])
        if any(option["reaches_goal"] for option in latest["options"]):
            break
    assert any(option["reaches_goal"] for option in latest["options"])


class MoodyModel:
    def __init__(self, mood: object) -> None:
        self.mood = mood

    async def __call__(self, messages: list[dict[str, str]]) -> str:
        return json.dumps(
            {"line": "Hm.", "options": NEVER_REACHES, "mood": self.mood, "gesture": "nod"}
        )


def test_a_turn_says_how_the_character_feels() -> None:
    # Requirement: NPCs show how they feel. A turn passes on the model's mood and gesture when
    # the game plays them; a mood it doesn't ("angry") is dropped.
    client = dialogue_client(MoodyModel("smug"))
    turn(client, "cop")
    smug = turn(client, "cop", "Evening.")
    assert (smug["mood"], smug["gesture"]) == ("smug", "nod")
    angry = turn(dialogue_client(MoodyModel("angry")), "cop", "Evening.")
    assert "mood" not in angry and angry["gesture"] == "nod"


def test_coming_back() -> None:
    # Requirement: Characters remember. A character remembers earlier conversations in the
    # same game.
    model = FakeModel()
    client = dialogue_client(model)
    turn(client, "cop")
    turn(client, "cop", "I play the kazoo, by the way.")

    model.calls.clear()
    turn(client, "cop")
    assert any("kazoo" in message["content"] for message in model.calls[0])


def test_showing_an_item_opens_the_conversation_on_it() -> None:
    # Requirement: Showing a character an item. An item used on a character that nothing else
    # takes opens its conversation, and the character is told what the cat shows it.
    model = FakeModel()
    client = dialogue_client(model)
    res = client.post(
        "/dialogue/turn",
        headers=PLAYER,
        json={"character": "cop", "reply": None, "showing": "Glass of milk"},
    )
    assert res.status_code == 200
    assert model.calls[0][-1] == {
        "role": "user",
        "content": "(The cat walks up to you and shows you: Glass of milk.)",
    }
    assert res.json()["line"] == "Hm."


def test_showing_an_item_on_a_non_first_turn() -> None:
    # Requirement: Showing a character an item. Mid-chat showing works on any turn: with no
    # trigger matching, the character hears the cat holds up the item (this really happened) and
    # reacts in character; with a trigger already fired deterministically, the model voices it.
    model = FakeModel()
    client = dialogue_client(model)
    turn(client, "sheryl-caw")
    turn(client, "sheryl-caw", "I fixed my guitar.")
    model.calls.clear()

    unrelated = client.post(
        "/dialogue/turn",
        headers=PLAYER,
        json={"character": "sheryl-caw", "reply": None, "showing": "Map"},
    )
    assert unrelated.status_code == 200
    assert unrelated.json()["line"] == "Hm."
    assert model.calls[0][-1] == {
        "role": "user",
        "content": "(The cat holds up Map (this really happened).)",
    }
    assert 'make "line" empty' not in model.calls[0][0]["content"]

    model.calls.clear()
    fired_res = client.post(
        "/dialogue/turn",
        headers=PLAYER,
        json={
            "character": "sheryl-caw",
            "reply": None,
            "showing": "Guitar",
            "fired": "saw-working-guitar",
            "state": {
                "act": "1",
                "carrying": ["guitar", "map"],
                "goals": ["working-guitar"],
                "fired": ["sheryl-caw/saw-working-guitar"],
                "spent": ["sheryl-caw/saw-working-guitar"],
                "pending": [],
            },
        },
    )
    assert fired_res.status_code == 200
    assert fired_res.json()["line"] == "Hm."
    assert model.calls[0][-1] == {
        "role": "user",
        "content": "(The cat holds up Guitar (this really happened).)",
    }
    system = model.calls[0][0]["content"]
    assert "Just now, this happened:" in system
    assert "A guitar that works. Caw! I agree: you can play." in system
    assert "Already happened between you and the cat" not in system

    # Offline with a fired trigger: returns the trigger's own line instead of canned.
    offline_client = dialogue_client(UnreachableModel())
    offline_res = offline_client.post(
        "/dialogue/turn",
        headers=PLAYER,
        json={
            "character": "sheryl-caw",
            "reply": None,
            "showing": "Guitar",
            "fired": "saw-working-guitar",
        },
    )
    assert offline_res.status_code == 200
    assert offline_res.json()["line"] == "A guitar that works. Caw! I agree: you can play."
    assert offline_res.json()["reason"] == "unavailable"


def test_ai_unavailable() -> None:
    # Requirement: Leaving and failure. If the AI is unavailable the character says so in
    # character and the conversation ends, without an error the game would have to handle.
    client = dialogue_client(UnreachableModel())
    answer = turn(client, "cop")
    assert answer["line"].strip()
    assert answer["ended"] is True
    assert answer["options"] == []


def test_limit_reached() -> None:
    # Requirement: Spending limits. A player's AI dialogue turns are limited per period;
    # at the limit the character ends the conversation with a canned line.
    model = FakeModel()
    client = dialogue_client(model)
    answer = turn(client, "cop")
    for _ in range(1000):
        if answer["ended"]:
            break
        answer = turn(client, "cop", "Tell me more.")
    assert answer["ended"] is True
    assert answer["line"].strip() and answer["line"] != "Hm."

    calls = len(model.calls)
    again = turn(client, "cop")
    assert again["ended"] is True
    assert len(model.calls) == calls


def system_prompt(model: FakeModel) -> str:
    return model.calls[-1][0]["content"]


def test_talking_to_the_beetroot_cop() -> None:
    # Requirement: Act 1 conversations. The beetroot cop says the music lot go to The Three
    # Crows, and only while the cat has no map, to grab one. The lines are the story's
    # (authored in Annie), read from his sheet.
    cop = load_characters()["cop"]
    always = [m.line for m in cop.must_say if m.unless_carrying is None]
    without_map = [m.line for m in cop.must_say if m.unless_carrying == "map"]
    assert any("Three Crows" in line for line in always) and without_map
    model = FakeModel()
    client = dialogue_client(model)
    turn(client, "cop", carrying=["broken-guitar"])
    assert "beetroot" in system_prompt(model)
    for line in always + without_map:
        assert line in system_prompt(model)
    turn(client, "cop", "Thanks.", carrying=["broken-guitar", "map"])
    for line in always:
        assert line in system_prompt(model)
    for line in without_map:
        assert line not in system_prompt(model)


def test_the_beetroot_cop_with_the_ai_unavailable() -> None:
    # Requirement: Leaving and failure. With the AI unavailable the cop points up the road.
    canned = load_characters()["cop"].canned
    assert "Three Crows" in canned
    assert turn(dialogue_client(UnreachableModel()), "cop")["line"] == canned


def test_the_bartender_with_the_ai_unavailable() -> None:
    # Requirement: Leaving and failure. With the AI unavailable the bartender is too busy.
    assert turn(dialogue_client(UnreachableModel()), "bartender")["line"] == (
        "The bartender flicks her tail: busy night, kid. "
        "Show me what you've got, or come back later."
    )


def test_talking_to_a_crow() -> None:
    # Requirement: Act 1 conversations. Each crow states its condition; one is Sheryl Caw.
    conditions = {
        "sheryl-caw": "a working guitar",
        "second-crow": "a good song of the cat's own",
        "third-crow": "someone who lives in Punland",
    }
    for crow, condition in conditions.items():
        model = FakeModel()
        first = turn(dialogue_client(model), crow)
        assert condition in system_prompt(model)
        assert not any(option["reaches_goal"] for option in first["options"])
    model = FakeModel()
    turn(dialogue_client(model), "sheryl-caw")
    assert "Sheryl Caw" in system_prompt(model)
    refusal = turn(dialogue_client(UnreachableModel()), "third-crow")["line"]
    assert "I won't vouch for you" in refusal


def test_the_bartender_tells_as_you_chat() -> None:
    # Requirement: Act 1 conversations. The bartender has no conversation goal: what she knows
    # comes out as the cat chats, as answers to his open questions (the music shop once Sheryl
    # Caw has sent him for a string, the Mayor once Russell Caw won't vouch for him; the game
    # opens the questions), never on the opening turn.
    bartender = load_characters()["bartender"]
    assert bartender.goal is None

    def offered(
        flags: dict, carrying: list[str], questions: tuple[str, ...] = ()
    ) -> tuple[list[str], str]:
        facts = GameFacts(
            act="1",
            flags={**flags, "milk-served": True},
            carrying=carrying,
            questions=list(questions),
        )
        prompt = prepare(bartender, Conversation(), "Evening!", facts=facts)
        # Milk is on offer all along (dialogue spec, "Milk at the bar"); the tips are what change.
        ids = [t.id for t in prompt.offered if t.id != "serve-milk"]
        return ids, prompt.messages[0]["content"]

    ids, system = offered({}, ["broken-guitar"])
    assert ids == []
    assert "High Street" not in system
    ids, system = offered({"talked-sheryl-caw": True}, ["broken-guitar"], ("where-string",))
    assert ids == ["answer-shop-strings"] and "music shop on the High Street" in system
    ids, system = offered({"talked-third-crow": True}, ["broken-guitar"], ("prove-local",))
    assert ids == ["answer-meet-mayor"] and "her office is off the High Street" in system
    facts = GameFacts(
        act="1",
        flags={"talked-sheryl-caw": True},
        carrying=["broken-guitar"],
        questions=["where-string"],
    )
    assert prepare(bartender, Conversation(), None, facts=facts).offered == ()


def test_the_dev_site_sees_a_characters_internal_state() -> None:
    # Requirement: Dev mode. On the dev site a turn also says what the character was told and
    # holds: its brief, its goal, the triggers it could set off and those spent; nowhere else.
    from accounts import signed_in as dev_player

    from punland_api import auth

    client = dialogue_client(FakeModel())
    dev = dev_player(site=auth.DEV)
    res = client.post("/dialogue/turn", headers=dev, json={"character": "bouncer", "reply": None})
    assert res.status_code == 200
    debug = res.json()["debug"]
    assert "Hm." not in debug["brief"] and len(debug["brief"]) > 40
    assert debug["goal_open"] is True
    assert debug["by_model"] is True
    assert debug["attempts"] == 0
    assert isinstance(debug["offered"], list)
    assert "debug" not in turn(client, "bouncer")


def test_built_prompt_never_contains_flag_names_or_values() -> None:
    # Requirement: The game in words (#530, schema 1.44). Scenario: Flags stay out of the prompt.
    # Raw flag names and values must never appear in a built prompt (even when flags exist and
    # gate a condition).
    bartender = load_characters()["bartender"]
    secret_flags = {
        "act3-secret-saboteur": "manager-clue",
        "hidden-deal-signed": True,
        "mystery-stage-count": 7,
    }
    facts = GameFacts(
        carrying=["broken-guitar"],
        flags=secret_flags,
        stats={"score": 450},
        story=Story(active=["Play the pub"], reached=["Arrive"], carrying=["Broken guitar"]),
    )
    says = (
        Says(
            text="A rumour is going round about a strange contract.",
            when=({"flag": "hidden-deal-signed"},),
        ),
    )
    messages = build_messages(
        bartender,
        Conversation(),
        reply="Evening!",
        goal_open=False,
        n=0,
        conceding=False,
        facts=facts,
        says=says,
    )
    prompt = "\n".join(str(m.get("content", "")) for m in messages)
    # Snapshot-level check of the game-state section: goals, items and the matching `says` line
    # appear, while no flag name, flag value, stat name or stat number leaks.
    assert "The game right now (this is the truth; never guess beyond it):" in prompt
    assert "- The cat is working on: Play the pub." in prompt
    assert "- The cat has already done: Arrive." in prompt
    assert "- The cat carries: Broken guitar." in prompt
    assert "- A rumour is going round about a strange contract." in prompt
    for forbidden in (
        "Story flags",
        "act3-secret-saboteur",
        "manager-clue",
        "hidden-deal-signed",
        "mystery-stage-count",
        "450",
    ):
        assert forbidden not in prompt


def test_game_wide_says_line_in_and_out_by_stat() -> None:
    # Requirement: The game in words (#530, schema 1.44). Scenario: Game-wide `says` lines.
    # A `says` line appears in every character's prompt exactly when its `when` holds, without
    # sending the underlying stat number.
    humming = "Folk on the High Street have started humming the cat's songs."
    says = says_from(
        {"says": [{"when": [{"stat": "score", "atLeast": 600}], "text": humming}]},
        "content/says.json",
    )
    model = FakeModel()
    client = TestClient(create_app(settings(), model=model, rules=[], says=says))

    below = {"stats": {"score": 599}, "flags": {"act3-secret": True}}
    at_threshold = {"stats": {"score": 600}, "flags": {"act3-secret": True}}

    for character in ("cop", "bartender"):
        res = client.post(
            "/dialogue/turn",
            headers=PLAYER,
            json={"character": character, "reply": None, "state": below},
        )
        assert res.status_code == 200
        prompt = system_prompt(model)
        assert humming not in prompt
        assert "599" not in prompt
        assert "act3-secret" not in prompt

        res = client.post(
            "/dialogue/turn",
            headers=PLAYER,
            json={"character": character, "reply": None, "state": at_threshold},
        )
        assert res.status_code == 200
        prompt = system_prompt(model)
        assert f"- {humming}" in prompt
        assert "600" not in prompt
        assert "act3-secret" not in prompt


def test_says_from_refuses_malformed_data_and_unknown_conditions() -> None:
    with pytest.raises(ValueError, match="JSON object"):
        says_from([], "says.json")
    with pytest.raises(ValueError, match="'says' must be a list"):
        says_from({}, "says.json")
    with pytest.raises(ValueError, match="'text' must be a non-empty string"):
        says_from({"says": [{"when": [], "text": "  "}]}, "says.json")
    with pytest.raises(ValueError, match="unknown condition"):
        says_from({"says": [{"when": [{"bogus": True}], "text": "Hi."}]}, "says.json")
