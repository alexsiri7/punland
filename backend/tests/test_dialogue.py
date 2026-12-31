"""Acceptance tests for openspec/specs/dialogue/spec.md, the backend's side (#6, #7).

The game talks to POST /dialogue/turn as the signed-in account (Authorization) and
{"character": <id>, "reply": <text, or null to start>, "carrying": [<item id>, ...]}; the
answer is
{"line", "options": [{"text", "reaches_goal"}], "goal_reached", "ended"} (with `goal_reached`
and `reaches_goal` always false for one-release client compatibility).

The model is replaced by a fake that records the chat messages it is sent and answers in
the JSON the dialogue prompt asks for, {"line", "options": [three strings]};
the app is given it as create_app(settings, model=<async callable: messages -> str>).
"""

import json

import pytest
from accounts import settings, signed_in
from fastapi.testclient import TestClient

from punland_api.app import create_app
from punland_api.characters import Says, load_characters, says_from
from punland_api.conversation import OWN_PLANS, Conversation, build_messages, prepare
from punland_api.facts import GameFacts, PromptPlan, Story, condition_id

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
    client: TestClient,
    character: str,
    reply: str | None = None,
    carrying: list[str] | None = None,
    act: str | None = None,
) -> dict:
    state: dict = {"plan": {}}
    body: dict = {"character": character, "reply": reply, "state": state}
    if carrying is not None:
        body["carrying"] = carrying
        state["carrying"] = carrying
    if act is not None:
        state["act"] = act
    res = client.post("/dialogue/turn", headers=PLAYER, json=body)
    assert res.status_code == 200
    return res.json()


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
        json={"character": "cop", "reply": None, "showing": "Glass of milk", "state": {"plan": {}}},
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
        json={"character": "sheryl-caw", "reply": None, "showing": "Map", "state": {"plan": {}}},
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
                "plan": {},
            },
        },
    )
    assert fired_res.status_code == 200
    assert fired_res.json()["line"] == "Hm."
    assert model.calls[0][-1] == {
        "role": "user",
        "content": "(The cat holds up Guitar (this really happened).)",
    }
    sheryl = load_characters()["sheryl-caw"]
    working_line = next(t.line for t in sheryl.triggers if t.id == "saw-working-guitar")
    assert working_line
    system = model.calls[0][0]["content"]
    assert "Just now, this happened:" in system
    assert working_line in system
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
            "state": {"plan": {}},
        },
    )
    assert offline_res.status_code == 200
    assert offline_res.json()["line"] == working_line
    assert offline_res.json()["reason"] == "unavailable"


def test_show_history_uses_engine_fact_wording_on_later_turns() -> None:
    # Review item 2: history stores a show as an engine fact with the same "holds up ... (this
    # really happened)" wording as the live show, never "(Shows: X)" typed by the cat.
    from punland_api.conversation import Answer, conclude, scripted

    sheryl = load_characters()["sheryl-caw"]
    prompt = prepare(sheryl, Conversation(), None, showing="Map")
    after, _ = conclude(
        Conversation(),
        prompt,
        Answer(line="Not my kind of map.", options=("Okay.", "Sorry.", "Bye.")),
    )
    assert after.history[0] == {
        "speaker": "engine",
        "text": "(The cat holds up Map (this really happened).)",
    }
    assert "(Shows:" not in after.history[0]["text"]
    # Round-tripping through saved conversation state preserves the engine marker.
    restored = Conversation.from_state(after.to_state())
    assert restored.history == after.history

    # On the next turn, the model receives the engine wording rather than "(Shows: Map)".
    next_prompt = prepare(sheryl, restored, "Still here.")
    assert {
        "role": "user",
        "content": "(The cat holds up Map (this really happened).)",
    } in next_prompt.messages
    assert all("(Shows:" not in str(m.get("content", "")) for m in next_prompt.messages)

    # Scripted turns after a fired show also store the engine fact wording.
    fired_prompt = prepare(
        sheryl,
        Conversation(),
        None,
        showing="Guitar",
        fired="saw-working-guitar",
    )
    scripted_after, _ = scripted(sheryl, Conversation(), fired_prompt)
    assert scripted_after.history[0] == {
        "speaker": "engine",
        "text": "(The cat holds up Guitar (this really happened).)",
    }


def test_turn_request_fired_requires_facts_fired_or_matching_showing() -> None:
    # Review item 3: the backend ignores `TurnRequest.fired` unless it is confirmed by
    # `facts.fired` or matches the item being shown on this turn.
    model = FakeModel()
    client = dialogue_client(model)

    # Forged `fired` on an ordinary reply turn (no showing, not in facts.fired): ignored.
    res = client.post(
        "/dialogue/turn",
        headers=PLAYER,
        json={
            "character": "sheryl-caw",
            "reply": "Trust me, my guitar works.",
            "fired": "saw-working-guitar",
            "state": {
                "act": "1",
                "carrying": ["map"],
                "flags": {"crows-explained": True},
                "fired": [],
                "plan": {},
            },
        },
    )
    assert res.status_code == 200
    assert "Just now, this happened:" not in system_prompt(model)

    # Mismatched `showing` ("Map") with `fired` ("saw-working-guitar") not in facts.fired: ignored.
    res = client.post(
        "/dialogue/turn",
        headers=PLAYER,
        json={
            "character": "sheryl-caw",
            "reply": None,
            "showing": "Map",
            "fired": "saw-working-guitar",
            "state": {
                "act": "1",
                "carrying": ["map"],
                "flags": {"crows-explained": True},
                "fired": [],
                "plan": {},
            },
        },
    )
    assert res.status_code == 200
    assert "Just now, this happened:" not in system_prompt(model)

    # Offline with forged `fired` (no showing, no facts.fired): falls back to canned.
    offline = dialogue_client(UnreachableModel())
    forged_offline = offline.post(
        "/dialogue/turn",
        headers=PLAYER,
        json={
            "character": "sheryl-caw",
            "reply": "Agree!",
            "fired": "saw-working-guitar",
            "state": {"plan": {}},
        },
    )
    assert forged_offline.status_code == 200
    assert forged_offline.json()["line"] == load_characters()["sheryl-caw"].canned

    # Non-item trigger (`serve-milk`) with unrelated showing and not in facts.fired: ignored.
    milk_forged = offline.post(
        "/dialogue/turn",
        headers=PLAYER,
        json={
            "character": "bartender",
            "reply": None,
            "showing": "Map",
            "fired": "serve-milk",
            "state": {"plan": {}},
        },
    )
    assert milk_forged.status_code == 200
    assert milk_forged.json()["line"] == load_characters()["bartender"].canned

    # Accepted when confirmed in `facts.fired` (even if item display name differs from item id).
    accepted = client.post(
        "/dialogue/turn",
        headers=PLAYER,
        json={
            "character": "shop-owner",
            "reply": None,
            "showing": "Mayor Mane",
            "fired": "mended-guitar",
            "state": {
                "act": "1",
                "carrying": ["guitar"],
                "fired": ["shop-owner/mended-guitar"],
                "plan": {},
            },
        },
    )
    assert accepted.status_code == 200
    assert "Just now, this happened:" in system_prompt(model)


def test_scripted_fired_show_keeps_chat_open_while_triggers_remain() -> None:
    # Offline Show firing a trigger keeps the chat open while the character still has unspent
    # triggers, and ends it once none remains.
    from punland_api.conversation import scripted

    # 1. Unspent triggers remain (Sheryl after saw-broken-guitar still has saw-working-guitar
    # pending): chat stays open.
    sheryl = load_characters()["sheryl-caw"]
    broken_prompt = prepare(
        sheryl,
        Conversation(),
        None,
        showing="Broken guitar",
        fired="saw-broken-guitar",
        facts=GameFacts(
            act="1",
            carrying=["broken-guitar"],
            shown=["fix-guitar"],
            fired=["sheryl-caw/saw-broken-guitar"],
            spent=["sheryl-caw/saw-broken-guitar"],
            pending=["sheryl-caw/saw-working-guitar"],
        ),
    )
    broken_line = next(t.line for t in sheryl.triggers if t.id == "saw-broken-guitar")
    working_line = next(t.line for t in sheryl.triggers if t.id == "saw-working-guitar")
    assert broken_line and working_line
    _, broken_outcome = scripted(sheryl, Conversation(), broken_prompt)
    assert broken_outcome.line == broken_line
    assert broken_outcome.ended is False
    assert broken_outcome.options == ()

    # 2. No unspent triggers left (Sheryl after saw-working-guitar): chat ends.
    working_prompt = prepare(
        sheryl,
        Conversation(),
        None,
        showing="Guitar",
        fired="saw-working-guitar",
        facts=GameFacts(
            act="1",
            carrying=["guitar"],
            flags={"crows-explained": True},
            goals=["working-guitar"],
            fired=["sheryl-caw/saw-working-guitar"],
            spent=["sheryl-caw/saw-working-guitar"],
            pending=[],
        ),
    )
    _, working_outcome = scripted(sheryl, Conversation(), working_prompt)
    assert working_outcome.line == working_line
    assert working_outcome.ended is True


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


def cop_turn(
    client: TestClient,
    reply: str | None,
    carrying: list[str],
    known: list[str],
    plan: dict | None = None,
) -> None:
    state = {"act": "star", "carrying": carrying, "known": known, "plan": plan or {}}
    body = {"character": "cop", "reply": reply, "carrying": carrying, "state": state}
    assert client.post("/dialogue/turn", headers=PLAYER, json=body).status_code == 200


def test_talking_to_the_beetroot_cop() -> None:
    # Requirement: Act 1 conversations. Fresh off the coach, asked where musicians play, the
    # beetroot cop names The Three Crows (the fact the cat obtains, "crows-named") and leaves
    # maps out of it; once the cat knows the name and has no map, he tells him to grab one so
    # he can mark it. The lines are the story's (authored in Annie), read from his sheet.
    cop = load_characters()["cop"]
    without_map = [m for m in cop.must_say if m.unless_carrying == "map"]
    assert without_map
    fresh_brief = next(b for b in cop.brief if b.when)
    must_say_ids = [condition_id(m.when) for m in without_map if m.when]
    model = FakeModel()
    client = dialogue_client(model)
    cop_turn(client, None, ["broken-guitar"], [], plan={"brief": [condition_id(fresh_brief.when)]})
    prompt = system_prompt(model)
    assert cop.sheet in prompt
    assert fresh_brief.line in prompt
    for m in without_map:
        assert m.line not in prompt
    cop_turn(
        client,
        "And how do I get there?",
        ["broken-guitar"],
        ["crows-named"],
        plan={"must_say": must_say_ids},
    )
    for m in without_map:
        assert m.line in system_prompt(model)
    cop_turn(
        client,
        "Got one.",
        ["broken-guitar", "map"],
        ["crows-named"],
        plan={"must_say": must_say_ids},
    )
    for m in without_map:
        assert m.line not in system_prompt(model)


def test_the_beetroot_cop_with_the_ai_unavailable() -> None:
    # Requirement: Leaving and failure. With the AI unavailable the cop gives his canned line,
    # in character (it no longer gives the way away: that is the map's job).
    canned = load_characters()["cop"].canned
    assert canned.strip()
    assert turn(dialogue_client(UnreachableModel()), "cop")["line"] == canned


def test_the_bartender_with_the_ai_unavailable() -> None:
    # Requirement: Leaving and failure. With the AI unavailable the bartender is too busy.
    canned = load_characters()["bartender"].canned
    assert canned.strip()
    assert turn(dialogue_client(UnreachableModel()), "bartender")["line"] == canned


def test_talking_to_a_crow() -> None:
    # Requirement: Act 1 conversations. Each crow states its condition; one is Sheryl Caw.
    characters = load_characters()
    for crow in ("sheryl-caw", "second-crow", "third-crow"):
        model = FakeModel()
        first = turn(dialogue_client(model), crow, act="1")
        assert characters[crow].sheet in system_prompt(model)
        assert len(first["options"]) == 3
        assert first["goal_reached"] is False
        assert all(o["reaches_goal"] is False for o in first["options"])
    model = FakeModel()
    turn(dialogue_client(model), "sheryl-caw")
    assert characters["sheryl-caw"].name in system_prompt(model)
    refusal = turn(dialogue_client(UnreachableModel()), "third-crow")["line"]
    assert refusal == characters["third-crow"].canned


def test_the_bartender_tells_as_you_chat() -> None:
    # Requirement: Act 1 conversations. What the bartender knows comes out as the cat chats,
    # as answers to his open questions (the music shop once Sheryl Caw has sent him for a string,
    # how long she has stood once Russell Caw won't vouch for him; the game opens the questions),
    # never on the opening turn.
    bartender = load_characters()["bartender"]
    knowledge = {k.id: k for k in bartender.knowledge}

    def offered(
        flags: dict,
        carrying: list[str],
        questions: tuple[str, ...] = (),
        answer_ids: tuple[str, ...] = (),
    ) -> tuple[list[str], str]:
        facts = GameFacts(
            act="1",
            flags={**flags, "milk-served": True, "job-offered": True},
            carrying=carrying,
            questions=list(questions),
            plan=PromptPlan(answers=list(answer_ids)),
        )
        prompt = prepare(bartender, Conversation(), "Evening!", facts=facts)
        # Milk is on offer all along (dialogue spec, "Milk at the bar"); the tips are what change.
        ids = [t.id for t in prompt.offered if t.id != "serve-milk"]
        return ids, prompt.messages[0]["content"]

    ids, system = offered({}, ["broken-guitar"])
    assert ids == []
    assert knowledge["shop-strings"].fact not in system
    ids, system = offered(
        {"talked-sheryl-caw": True}, ["broken-guitar"], ("where-string",), ("shop-strings",)
    )
    assert ids == ["answer-shop-strings"] and knowledge["shop-strings"].fact in system
    ids, system = offered(
        {"talked-third-crow": True}, ["broken-guitar"], ("prove-local",), ("meet-mayor",)
    )
    assert ids == ["answer-meet-mayor"] and knowledge["meet-mayor"].fact in system
    facts = GameFacts(
        act="1",
        flags={"talked-sheryl-caw": True, "milk-served": True, "job-offered": True},
        carrying=["broken-guitar"],
        questions=["where-string"],
        plan=PromptPlan(answers=["shop-strings"]),
    )
    assert prepare(bartender, Conversation(), None, facts=facts).offered == ()


def test_the_dev_site_sees_a_characters_internal_state() -> None:
    # Requirement: Dev mode. On the dev site a turn also says what the character was told and
    # holds: its brief, the triggers it could set off and those spent; nowhere else.
    from accounts import signed_in as dev_player

    from punland_api import auth

    client = dialogue_client(FakeModel())
    dev = dev_player(site=auth.DEV)
    res = client.post(
        "/dialogue/turn",
        headers=dev,
        json={"character": "cop", "reply": None, "state": {"plan": {}}},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["goal_reached"] is False
    debug = body["debug"]
    assert "Hm." not in debug["brief"] and len(debug["brief"]) > 40
    assert debug["by_model"] is True
    assert isinstance(debug["offered"], list)
    assert "goal_open" not in debug and "attempts" not in debug
    assert "debug" not in turn(client, "cop")


def test_an_undone_chat_is_forgotten_on_the_dev_site() -> None:
    # Requirement: Undoing a chat on the dev site. Scenario: The character forgets it.
    from accounts import signed_in as dev_player

    from punland_api import auth

    model = FakeModel()
    client = dialogue_client(model)
    dev = dev_player(site=auth.DEV)

    def say(reply: str | None) -> dict:
        body = {"character": "cop", "reply": reply, "state": {"plan": {}}}
        res = client.post("/dialogue/turn", headers=dev, json=body)
        assert res.status_code == 200
        return res.json()

    say(None)
    first = say("I play the harmonica.")
    second = say("I lost my left shoe.")
    before = second["debug"]["before"]
    assert "harmonica" in json.dumps(before) and "shoe" not in json.dumps(before)
    assert "harmonica" not in json.dumps(first["debug"]["before"])

    body = {"character": "cop", "conversation": before}
    assert client.post("/dialogue/restore", json=body).status_code == 401
    assert client.post("/dialogue/restore", headers=PLAYER, json=body).status_code == 403
    assert client.post("/dialogue/restore", headers=dev, json=body).status_code == 204
    assert say("What now?")["debug"]["before"] == before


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
    says = (
        Says(
            text="A rumour is going round about a strange contract.",
            when=({"flag": "hidden-deal-signed"},),
        ),
    )
    facts = GameFacts(
        carrying=["broken-guitar"],
        flags=secret_flags,
        stats={"score": 450},
        story=Story(active=["Play the pub"], reached=["Arrive"], carrying=["Broken guitar"]),
        plan=PromptPlan(says=[condition_id(says[0].when)]),
    )
    messages = build_messages(
        bartender,
        Conversation(),
        reply="Evening!",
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


def test_the_cats_goals_are_his_own_not_news() -> None:
    # Requirement: The game in words (#530). The cat's goals are told so a character never asks
    # for what is done, never as news it heard (play-test 2026-12-10: at the end of Act 3 the
    # basement crowd talked about the cop's keys and the backstage pass, from the goal list).
    bartender = load_characters()["bartender"]
    facts = GameFacts(
        story=Story(active=["Play the prime slot"], reached=["Get the cop's keys"], carrying=[]),
    )
    messages = build_messages(bartender, Conversation(), reply="Hi!", facts=facts)
    system = messages[0]["content"]
    done = system.index("- The cat has already done: Get the cop's keys.")
    assert system.index(OWN_PLANS) > done
    # Without a story there are no lists, and nothing to qualify.
    bare = build_messages(bartender, Conversation(), reply="Hi!", facts=GameFacts())
    assert OWN_PLANS not in bare[0]["content"]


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

    below = {"stats": {"score": 599}, "flags": {"act3-secret": True}, "plan": {"says": []}}
    at_threshold = {
        "stats": {"score": 600},
        "flags": {"act3-secret": True},
        "plan": {"says": [condition_id(says[0].when)]},
    }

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


def test_says_from_refuses_a_file_that_is_not_a_list_of_lines() -> None:
    with pytest.raises(ValueError, match="JSON object"):
        says_from([], "says.json")
    with pytest.raises(ValueError, match="'says' must be a list"):
        says_from({}, "says.json")


def test_a_malformed_says_line_is_left_out_alone(caplog: pytest.LogCaptureFixture) -> None:
    # Requirement: Room for the game-wide lines. Scenario: A malformed `says` line.
    data = {
        "says": [
            {"text": "Prices are in Punds."},
            {"text": "  "},
            {"when": [{"bogus": True}], "text": "Never told."},
            "not a line",
            {"when": [{"flag": "lit"}], "text": "The beacon is lit."},
        ]
    }
    assert says_from(data, "says.json") == (
        Says(text="Prices are in Punds.", when=()),
        Says(text="The beacon is lit.", when=({"flag": "lit"},)),
    )
    for left_out in ("says[1]", "says[2]", "says[3]"):
        assert left_out in caplog.text


class MarkedModel:
    """Answers with options that end in the marks the game plays: (show: <item>) and (leave)."""

    async def __call__(self, messages: list[dict[str, str]]) -> str:
        return json.dumps(
            {
                "line": "Hm.",
                "options": [
                    "Here's my broken guitar (show: broken-guitar)",
                    "Here's my map (show: map)",
                    "OK, I'm going to go write my own song (leave).",
                ],
            }
        )


def test_options_that_leave_or_show() -> None:
    # Requirement: Options that leave or show. An option may say goodbye and end the chat, or
    # hold up an item the cat carries as it is said; a mark for an item it doesn't carry is dropped.
    model = FakeModel()
    turn(dialogue_client(model), "sheryl-caw")
    assert "(leave)" in system_prompt(model)
    assert "(show: <item>)" in system_prompt(model)
    answer = turn(dialogue_client(MarkedModel()), "sheryl-caw", "Hi.", ["broken-guitar"])
    assert answer["options"] == [
        {
            "text": "Here's my broken guitar",
            "leave": False,
            "show": "broken-guitar",
            "reaches_goal": False,
        },
        {"text": "Here's my map", "leave": False, "reaches_goal": False},
        {
            "text": "OK, I'm going to go write my own song",
            "leave": True,
            "reaches_goal": False,
        },
    ]


class UnmarkedGoodbyeModel:
    async def __call__(self, messages: list[dict[str, str]]) -> str:
        return json.dumps(
            {
                "line": "Hm.",
                "options": ["I'll be back.", "See you around!", "Will I see you later?"],
            }
        )


def test_an_unmarked_goodbye_still_leaves() -> None:
    # Requirement: Which goodbyes leave. A goodbye the model didn't mark "(leave)" (play-test
    # 2026-12-10: "I'll be back") leaves all the same; a question about later doesn't.
    answer = turn(dialogue_client(UnmarkedGoodbyeModel()), "sheryl-caw", "Hi.")
    assert [o["leave"] for o in answer["options"]] == [True, True, False]


class QuestionMarkedLeaveModel:
    async def __call__(self, messages: list[dict[str, str]]) -> str:
        return json.dumps(
            {
                "line": "Hm.",
                "options": [
                    "Hello, I'm hoping to get a slot to play here.",
                    "Are you the one who decides who plays? (leave)",
                    "See you later? (leave)",
                ],
            }
        )


def test_a_question_marked_leave_does_not_end_the_chat() -> None:
    # Requirement: Options that leave or show. Play-test 2026-12-12: "Are you the one who decides
    # who plays?" came marked "(leave)". A question waits for an answer, so the mark is dropped,
    # unless the question is itself a goodbye.
    answer = turn(dialogue_client(QuestionMarkedLeaveModel()), "sheryl-caw", "Hi.")
    assert [(o["text"], o["leave"]) for o in answer["options"]] == [
        ("Hello, I'm hoping to get a slot to play here.", False),
        ("Are you the one who decides who plays?", False),
        ("See you later?", True),
    ]


class GladToSeeYouModel:
    async def __call__(self, messages: list[dict[str, str]]) -> str:
        options = ["Hi. Good to see you again.", "I see you have big hair.", "See you around."]
        return json.dumps({"line": "Hm.", "options": options})


def test_glad_to_see_you_does_not_end_the_chat() -> None:
    # Requirement: Options that leave or show. Play-test 2026-12-27: "Good to see you again" and
    # "I see you have big hair" were taken for goodbyes.
    answer = turn(dialogue_client(GladToSeeYouModel()), "sheryl-caw", "Hi.")
    assert [o["leave"] for o in answer["options"]] == [False, False, True]


class GoodbyeModel:
    def __init__(self) -> None:
        self.calls: list[list[dict[str, str]]] = []

    async def __call__(self, messages: list[dict[str, str]]) -> str:
        self.calls.append(messages)
        return json.dumps(
            {"line": "Coo!", "options": ["Where it began?", "Hard work.", "Bye for now. (leave)"]}
        )


def test_a_conversation_the_character_ends() -> None:
    # Requirement: A conversation the character ends (a `converse` with `stay`, e.g. an
    # interview): the character is told it decides when it is over, and no option leaves.
    model = GoodbyeModel()
    client = dialogue_client(model)
    res = client.post(
        "/dialogue/turn",
        headers=PLAYER,
        json={"character": "cop", "reply": "Hello", "stay": True, "state": {"plan": {}}},
    )
    assert res.status_code == 200
    assert not any(o["leave"] for o in res.json()["options"])
    assert "You decide when this conversation is over" in model.calls[0][0]["content"]
    model.calls.clear()
    res = client.post(
        "/dialogue/turn",
        headers=PLAYER,
        json={"character": "cop", "reply": "Hi", "state": {"plan": {}}},
    )
    assert any(o["leave"] for o in res.json()["options"])
    assert "You decide when this conversation is over" not in model.calls[0][0]["content"]


def test_a_character_who_opens_the_talk_with_a_line() -> None:
    # Requirement: The player speaks first, unless the character has just said a line leading in
    # (a cutscene's line before a conversation, an interviewer's first question): the opening
    # turn's ways to begin answer that line, and the character remembers saying it.
    model = FakeModel()
    client = dialogue_client(model)
    asked = "Pidge Hilton, Punland Tonight! So, darling, where did it all begin?"
    res = client.post(
        "/dialogue/turn",
        headers=PLAYER,
        json={"character": "cop", "reply": None, "said": asked, "state": {"plan": {}}},
    )
    assert res.status_code == 200
    assert res.json()["line"] == ""
    opening = model.calls[0]
    assert asked not in opening[0]["content"]
    assert "answer what you just said" in opening[0]["content"]
    assert {"role": "assistant", "content": asked} in opening
    model.calls.clear()
    turn(client, "cop", "On a coach from Literal Village.")
    assert {"role": "assistant", "content": asked} in model.calls[0]


# Requirement: The prompt from the NPC model (#547). Scenario: An id the sheet doesn't have.
@pytest.mark.parametrize(
    ("character", "plan_patch", "deals_patch", "expected_key", "expected_id"),
    [
        ("bartender", {"says": ["deadbeef"]}, None, "says", "deadbeef"),
        ("bartender", {"situation": ["deadbeef"]}, None, "situation", "deadbeef"),
        ("bartender", {"knowsText": ["deadbeef"]}, None, "knowsText", "deadbeef"),
        ("bartender", {"mustNotReveal": ["deadbeef"]}, None, "mustNotReveal", "deadbeef"),
        ("bartender", {"must_say": ["deadbeef"]}, None, "must_say", "deadbeef"),
        ("bartender", {"goals": ["deadbeef"]}, None, "goals", "deadbeef"),
        ("bartender", {"brief": ["deadbeef"]}, None, "brief", "deadbeef"),
        (
            "bartender",
            {"triggers": [{"id": "no-such-trigger", "state": "open"}]},
            None,
            "triggers",
            "no-such-trigger",
        ),
        (
            "bartender",
            {"triggers": [{"id": "serve-milk", "state": "notYet", "not_yet": "deadbeef"}]},
            None,
            "trigger_not_yet",
            "serve-milk:deadbeef",
        ),
        ("bartender", {"answers": ["no-such-knowledge"]}, None, "answers", "no-such-knowledge"),
        ("bartender", {"told": ["no-such-knowledge"]}, None, "told", "no-such-knowledge"),
        (
            "bartender",
            {"hints": [{"id": "no-such-goal", "step": 0}]},
            None,
            "hints",
            "no-such-goal:0",
        ),
        (
            "bartender",
            {},
            {"bartender": [{"id": "no-such-deal", "state": "stated"}]},
            "deals",
            "no-such-deal",
        ),
        (
            "shop-owner",
            {},
            {
                "shop-owner": [
                    {"id": "redeem-jimi-guitar", "state": "stated", "not_yet": "deadbeef"}
                ]
            },
            "deal_not_yet",
            "redeem-jimi-guitar:deadbeef",
        ),
    ],
)
def test_unknown_plan_id_is_refused_with_400_without_calling_model_or_spending_turn(
    character: str,
    plan_patch: dict,
    deals_patch: dict | None,
    expected_key: str,
    expected_id: str,
) -> None:
    from punland_api.dialogue_store import TurnAllowance

    model = FakeModel()
    allowance = TurnAllowance(per_day=1)
    client = TestClient(create_app(settings(), model=model, allowance=allowance, rules=[]))
    state: dict = {"plan": plan_patch}
    if deals_patch is not None:
        state["deals"] = deals_patch
    res = client.post(
        "/dialogue/turn",
        headers=PLAYER,
        json={"character": character, "reply": "Hi.", "state": state},
    )
    assert res.status_code == 400
    detail = res.json()["detail"]
    assert detail["unknown"][expected_key] == [expected_id]
    assert model.calls == []
    # The single allowed turn was not spent.
    ok = client.post(
        "/dialogue/turn",
        headers=PLAYER,
        json={"character": character, "reply": "Hi.", "state": {"plan": {}}},
    )
    assert ok.status_code == 200
    assert len(model.calls) == 1


def test_trigger_not_yet_stripped_keeps_trigger_outstanding() -> None:
    from punland_api.dialogue import unknown_ids
    from punland_api.eligibility import has_unspent_triggers, not_yet_triggers, objective_done
    from punland_api.facts import GameFacts, PromptPlan, TriggerPlan

    goat = load_characters()["pub-regular-goat"]
    other_spent = [f"pub-regular-goat/{t.id}" for t in goat.triggers if t.id != "billy-plan"]
    facts = GameFacts(
        spent=other_spent,
        plan=PromptPlan(triggers=[TriggerPlan(id="billy-plan", state="notYet")]),
    )
    assert unknown_ids(facts, goat, (), ()) == {}
    assert not_yet_triggers(goat, facts) == ()
    assert has_unspent_triggers(goat, facts) is True
    assert objective_done(goat, facts) is False


# Requirement: The prompt from the NPC model (#547). Scenario: A game from before the plan.
def test_missing_plan_returns_canned_line_on_turn_and_400_on_prompt_and_evaluate() -> None:
    from accounts import signed_in as dev_player

    from punland_api import auth
    from punland_api.dialogue_store import TurnAllowance

    model = FakeModel()
    allowance = TurnAllowance(per_day=1)
    client = TestClient(create_app(settings(), model=model, allowance=allowance, rules=[]))
    cop = load_characters()["cop"]

    # /dialogue/turn with no state or no plan answers canned + unavailable, spending no turn.
    for body in (
        {"character": "cop", "reply": "Hi."},
        {"character": "cop", "reply": "Hi.", "state": {"act": "1"}},
    ):
        res = client.post("/dialogue/turn", headers=PLAYER, json=body)
        assert res.status_code == 200
        assert res.json() == {
            "line": cop.canned,
            "options": [],
            "goal_reached": False,
            "ended": True,
            "reason": "unavailable",
        }
    assert model.calls == []

    # /dialogue/prompt and /dialogue/evaluate refuse a missing plan with 400.
    dev = dev_player(site=auth.DEV)
    assert (
        client.post(
            "/dialogue/prompt", headers=dev, json={"character": "cop", "reply": "Hi."}
        ).status_code
        == 400
    )
    assert (
        client.post(
            "/dialogue/evaluate",
            headers=dev,
            json={"character": "cop", "reply": "Hi.", "raw_text": "{}"},
        ).status_code
        == 400
    )

    # The 1-turn allowance is still intact.
    ok = client.post(
        "/dialogue/turn",
        headers=PLAYER,
        json={"character": "cop", "reply": "Hi.", "state": {"plan": {}}},
    )
    assert ok.status_code == 200
    assert len(model.calls) == 1
