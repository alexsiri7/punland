"""Tests for structured option parsing, 1-call inline triggers, continuity, compact mode,
instrument inference, trim_line safeguard, multi-mark stripping, and non-PII turn telemetry."""

import json
import logging
from typing import Any

import pytest
from accounts import settings, signed_in
from fastapi.testclient import TestClient

from punland_api import app as app_module
from punland_api.app import create_app
from punland_api.characters import Trigger, character_from, load_characters
from punland_api.conversation import (
    COMPACT_ANSWER_FORMAT,
    LINE_MAX,
    PAST_TALK,
    SOFT_MAX,
    Answer,
    Conversation,
    Option,
    conclude,
    fired_triggers,
    infer_choice,
    json_fire,
    option_of,
    parse_answer,
    prepare,
    trim_line,
    with_picked,
    with_suggested,
    without_repeats,
)
from punland_api.facts import DealFact, GameFacts, PromptPlan, Story, TriggerPlan, Whereabout
from punland_api.model import Reply, ToolCall

PLAYER = signed_in("6f1c0e2a-4b7d-4c1e-9a53-2d8e7f0b1c94")

RUSSELL = character_from(
    {
        "name": "Russell Caw",
        "sheet": "You are Russell Caw, the third crow.",
        "canned": "Prove you live here.",
        "triggers": [
            {
                "id": "explained-rules",
                "condition": "you told the cat all three crows must agree",
                "line": "All three of us must say yes.",
            },
            {
                "id": "asked-for-proof",
                "condition": "you asked the cat for proof he lives here",
                "line": "Prove you're one of us.",
            },
            {"id": "extra-three", "condition": "third", "line": "Third."},
            {"id": "extra-four", "condition": "fourth", "line": "Fourth."},
        ],
    },
    "third-crow",
    "test",
)

ELVIS = character_from(
    {
        "name": "Elvis Parsley",
        "sheet": "You are Elvis Parsley, a rock-and-roll herb.",
        "canned": "Not yet, kid.",
        "deals": [
            {
                "id": "join",
                "asks": "a real name on the High Street",
                "line": "All right, kid — count me in!",
                "done": "You're already in the cat's band.",
                "choices": ["guitar", "bass", "vocals"],
            }
        ],
    },
    "elvis-parsley",
    "test",
)


class ScriptedModel:
    def __init__(self, *replies: Reply | str | dict[str, Any]) -> None:
        self.replies = list(replies)
        self.calls: list[dict[str, Any]] = []

    async def __call__(self, messages: list[dict[str, Any]], **kwargs: Any) -> Reply | str:
        self.calls.append({"messages": messages, **kwargs})
        reply = self.replies.pop(0)
        if isinstance(reply, dict):
            reply = json.dumps(reply)
        if "tools" in kwargs and isinstance(reply, str):
            return Reply(text=reply)
        if "tools" not in kwargs and isinstance(reply, Reply):
            return reply.text or ""
        return reply


def test_structured_options_parse_and_validate_with_full_backwards_compat() -> None:
    raw = json.dumps(
        {
            "line": "Evening, stranger.",
            "options": [
                {"text": "Who are you?", "kind": "name"},
                {"text": "Look at my guitar.", "kind": "show", "item": "Broken guitar"},
                {"text": "What are the rules?", "kind": "trigger", "trigger": "explained-rules"},
            ],
            "mood": "curious",
            "gesture": "look",
        }
    )
    ans = parse_answer(raw)
    assert ans is not None
    assert ans.options == ("Who are you?", "Look at my guitar.", "What are the rules?")
    assert ans.option_specs is not None

    facts = GameFacts(
        carrying=["broken-guitar"],
        story=Story(carrying=["Broken guitar"]),
        strangers=["third-crow"],
        plan=PromptPlan(triggers=[TriggerPlan(id="explained-rules", state="open")]),
    )
    prompt = prepare(RUSSELL, Conversation(), "Hi.", facts=facts)
    conv, outcome = conclude(Conversation(), prompt, ans)
    assert outcome.options == (
        Option(text="Who are you?", names=True),
        Option(text="Look at my guitar.", show="Broken guitar"),
        Option(text="What are the rules?", fires="explained-rules"),
    )
    # Persisted option tags survive round-trip.
    assert Conversation.from_state(conv.to_state()) == conv

    # Uncarried show item is dropped; question marked kind="leave" does not leave;
    # stray legacy bracket mark inside structured text is still stripped.
    mixed = parse_answer(
        json.dumps(
            {
                "line": "Hmm.",
                "options": [
                    {"text": "Show map (leave)", "kind": "show", "item": "Map"},
                    {"text": "Are you busy?", "kind": "leave"},
                    "See you later! (leave)",
                ],
                "mood": "neutral",
            }
        )
    )
    assert mixed is not None
    _, out2 = conclude(Conversation(), prompt, mixed)
    assert [(o.text, o.show, o.leave) for o in out2.options] == [
        ("Show map", None, False),
        ("Are you busy?", None, False),
        ("See you later!", None, True),
    ]


def test_structured_trigger_option_carries_instrument_through_pick() -> None:
    ready = GameFacts(
        act="2",
        spent=[],
        deals={"elvis-parsley": [DealFact(id="join", state="ready", can_give=True)]},
    )
    p1 = prepare(ELVIS, Conversation(), "Hey Elvis.", facts=ready)
    ans = parse_answer(
        json.dumps(
            {
                "line": "What's cooking, kid?",
                "options": [
                    {
                        "text": "Play with us!",
                        "kind": "trigger",
                        "trigger": "give:join",
                        "instrument": "bass",
                    },
                    {"text": "Nice hair.", "kind": "talk"},
                    {"text": "Catch you later.", "kind": "leave"},
                ],
                "mood": "smug",
            }
        )
    )
    assert ans is not None
    conv, outcome = conclude(Conversation(), p1, ans)
    assert outcome.options[0].fires == "give:join"
    assert outcome.options[0].instrument == "bass"

    # Survives state serialization and uses explicit instrument on pick.
    restored = Conversation.from_state(conv.to_state())
    p2 = prepare(ELVIS, restored, "Play with us!", facts=ready)
    assert p2.picked is not None and p2.picked.id == "give:join"
    assert p2.picked_instrument == "bass"
    fired_ids, choices = with_picked(p2, (), None)
    assert fired_ids == ("give:join",)
    assert choices == {"give:join": "bass"}


def test_one_call_inline_triggers_fire_without_second_model_call(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(app_module, "load_characters", lambda: {"third-crow": RUSSELL})
    inline_reply = {
        "line": "All three of us must say yes, and you'll have to prove you live here.",
        "options": [
            {"text": "How do I prove it?", "kind": "talk"},
            {"text": "Who are the others?", "kind": "talk"},
            {"text": "Got it, bye.", "kind": "leave"},
        ],
        "mood": "smug",
        "gesture": "nod",
        "triggers": [
            {"id": "explained-rules"},
            {"id": "explained-rules"},  # duplicate ignored
            {"id": "not-offered"},  # invalid ignored
            {"id": "asked-for-proof"},
            {"id": "extra-three"},
            {"id": "extra-four"},  # 4th dropped (MAX_FIRES=3)
        ],
    }
    model = ScriptedModel(inline_reply)
    client = TestClient(create_app(settings(), model=model, rules=[]))
    res = client.post(
        "/dialogue/turn",
        headers=PLAYER,
        json={
            "character": "third-crow",
            "reply": "Can I play here?",
            "state": {
                "act": "1",
                "plan": {"triggers": [{"id": t.id, "state": "open"} for t in RUSSELL.triggers]},
            },
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert body["fired"] == ["explained-rules", "asked-for-proof", "extra-three"]
    assert body["line"] == inline_reply["line"]
    # Exactly ONE model call (no 2nd after_firing call!).
    assert len(model.calls) == 1


def test_one_call_inline_choice_deal_infers_instrument_from_reply(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(app_module, "load_characters", lambda: {"elvis-parsley": ELVIS})
    ready_state = {
        "act": "2",
        "spent": [],
        "deals": {"elvis-parsley": [{"id": "join", "state": "ready", "can_give": True}]},
        "plan": {},
    }
    inline_no_inst = {
        "line": "Count me in on the low end, kid!",
        "options": [
            {"text": "Awesome!", "kind": "talk"},
            {"text": "See you at rehearsal.", "kind": "leave"},
            {"text": "Ready to rock?", "kind": "talk"},
        ],
        "mood": "smug",
        "triggers": [{"id": "give:join"}],
    }
    model = ScriptedModel(inline_no_inst)
    client = TestClient(create_app(settings(), model=model, rules=[]))
    res = client.post(
        "/dialogue/turn",
        headers=PLAYER,
        json={
            "character": "elvis-parsley",
            "reply": "Will you join my band on bass?",
            "state": ready_state,
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert body["fired"] == ["give:join"]
    assert body["choices"] == {"give:join": "bass"}
    assert len(model.calls) == 1


def test_multi_mark_stripping_never_leaks_raw_tags() -> None:
    o1 = option_of("Who are you? (name) (leave)", (), (), stranger=True)
    assert o1 == Option(text="Who are you?", leave=False, names=True)

    o2 = option_of("Sure, tell me the rules. (trigger: x) (leave)", (), ("x",))
    assert o2 == Option(text="Sure, tell me the rules.", leave=True, fires="x")

    o3 = option_of("Here is my guitar (show: Guitar) (leave)", ("Guitar",))
    assert o3 == Option(text="Here is my guitar", leave=True, show="Guitar")

    o4 = option_of("Bye! (name) (trigger: nope) (leave)", (), ("x",), stranger=True)
    assert "(" not in o4.text and ")" not in o4.text
    assert o4.text == "Bye!" and o4.leave is True


def test_with_suggested_skips_name_options_and_resolves_slot_one_contention() -> None:
    hen = character_from(
        {
            "name": "Egg Sheeran",
            "sheet": "You stack shelves.",
            "canned": "Busy.",
        },
        "egg-sheeran",
        "test",
    )
    facts = GameFacts.model_validate(
        {
            "strangers": ["egg-sheeran"],
            "objectives": [{"id": "get-egg", "name": "Get an egg"}],
            "here": ["get-egg"],
            "spent": [],
            "pending": [],
        }
    )
    prompt = prepare(hen, Conversation(), "Hi.", facts=facts)
    assert prompt.suggest == "How do I get an egg?"
    # Prompt explicitly clarifies slot-1 goal move vs slots 2 & 3.
    assert "that fills his goal move" in prompt.messages[0]["content"]

    # Option 0 asks stranger's name -> with_suggested must NOT overwrite it, replaces option 1!
    ans = Answer(
        line="Hello there.",
        options=("What's your name? (name)", "Nice shelves!", "See you. (leave)"),
    )
    _, outcome = conclude(Conversation(), prompt, ans)
    assert [(o.text, o.names, o.leave) for o in outcome.options] == [
        ("What's your name?", True, False),
        ("How do I get an egg?", False, False),
        ("See you.", False, True),
    ]

    # Legacy string helper also skips (name) and unmarked name asks.
    assert with_suggested(("What's your name?", "Nice shelves!", "Bye. (leave)"), "Got eggs?") == (
        "What's your name?",
        "Got eggs?",
        "Bye. (leave)",
    )


def test_instrument_inference_on_picked_and_fired_triggers() -> None:
    assert infer_choice(("guitar", "bass", "vocals"), "Can you handle vocals?") == "vocals"
    assert infer_choice(("guitar", "bass", "vocals"), "Need a BASSIST tonight!") == "bass"
    assert infer_choice(("guitar", "bass", "vocals"), "Join my band!") is None

    ready = GameFacts(
        act="2",
        spent=[],
        deals={"elvis-parsley": [DealFact(id="join", state="ready", can_give=True)]},
    )
    p1 = prepare(ELVIS, Conversation(), "Hi.", facts=ready)
    conv, _ = conclude(
        Conversation(),
        p1,
        Answer(
            line="Hey.",
            options=("Join on vocals? (trigger: give:join)", "Nice jacket.", "Bye. (leave)"),
        ),
    )
    p2 = prepare(ELVIS, conv, "Join on vocals?", facts=ready)
    assert with_picked(p2, (), None) == (("give:join",), {"give:join": "vocals"})

    # Tool call omitting instrument infers from context_text before defaulting to choices[0].
    offered = (Trigger(id="give:join", condition="agree", choices=("guitar", "bass", "vocals")),)
    bare = Reply(
        text=None, tool_calls=(ToolCall("c1", "fire_trigger", '{"trigger": "give:join"}'),)
    )
    actions = fired_triggers(bare, offered, context_text="Could you play bass for us?")
    assert len(actions) == 1 and actions[0].choice == "bass"


def test_trim_line_safeguard_keeps_two_short_trigger_sentences_under_line_max() -> None:
    s1 = "Well now, a guitar that actually holds a tune and shines like new, darling!"
    s2 = "Sheryl Caw agrees: you have got yourself a real slot on the pub stage tonight, kid."
    combined = f"{s1} {s2}"
    assert SOFT_MAX < len(combined) <= LINE_MAX

    # Normal turn still soft-trims at SOFT_MAX.
    assert trim_line(combined) == s1
    # Trigger confirmation safeguard (soft=False) keeps both sentences intact!
    assert trim_line(combined, soft=False) == combined
    parsed = parse_answer(
        json.dumps({"line": combined, "options": ["A", "B", "C"]}), allow_long=True
    )
    assert parsed is not None and parsed.line == combined

    # Over LINE_MAX still trims cleanly to <= LINE_MAX.
    huge = combined + " " + ("And one more rambling sentence that goes way over the cap. " * 4)
    cut = trim_line(huge, soft=False)
    assert len(cut) <= LINE_MAX and cut.endswith(".")


def test_with_past_preserves_compact_continuity_summary() -> None:
    sheryl = load_characters()["sheryl-caw"]
    before = Conversation(
        history=(
            {"speaker": "cat", "text": "Here is my working guitar!"},
            {"speaker": "character", "text": "Caw! That guitar sings, darling. You can play."},
        ),
        settled=("saw-broken-guitar",),
    )
    after_facts = GameFacts(
        act="1",
        spent=["sheryl-caw/saw-broken-guitar", "sheryl-caw/saw-working-guitar"],
        pending=[],
    )
    prompt = prepare(sheryl, before, "Thanks!", facts=after_facts)
    # Past messages are NOT sent as turns.
    assert [m["content"] for m in prompt.messages[1:]] == ["Thanks!"]
    system = prompt.messages[0]["content"]
    assert PAST_TALK in system
    assert "Last exchange before that:" in system
    assert "working guitar" in system
    assert "That guitar sings" in system


def test_compact_mode_caps_history_whereabouts_and_prompt_size() -> None:
    bartender = load_characters()["bartender"]
    facts = GameFacts(
        act="1",
        carrying=["broken-guitar", "map"],
        questions=["where-string"],
        story=Story(
            active=["Play the pub", "Fix the guitar"],
            reached=["Arrive in Punland"],
            carrying=["Broken guitar", "Map"],
            at="The Three Crows",
        ),
        whereabouts=[
            Whereabout(name=f"Townie {i}", where=f"Location {i} off High Street") for i in range(10)
        ],
        plan=PromptPlan(),
    )
    history = tuple(
        {"speaker": sp, "text": f"Exchange {i} {sp} message."}
        for i in range(8)
        for sp in ("cat", "character")
    )
    full = prepare(bartender, Conversation(history=history), "Milk please!", facts=facts)
    slim = prepare(
        bartender, Conversation(history=history), "Milk please!", facts=facts, compact=True
    )
    assert slim.compact is True and full.compact is False
    assert COMPACT_ANSWER_FORMAT in slim.messages[0]["content"]
    # History capped to 3 exchanges (6 messages) + system + current reply = 8 messages.
    assert len(slim.messages) == 8
    assert len(full.messages) > len(slim.messages)
    # Whereabouts capped to at most 4 entries.
    assert "Townie 0" in slim.messages[0]["content"]
    assert "Townie 3" in slim.messages[0]["content"]
    assert "Townie 4" not in slim.messages[0]["content"]
    # Total prompt comfortably fits 4,096-token on-device context window.
    total_chars = sum(len(m["content"]) for m in slim.messages)
    assert total_chars < sum(len(m["content"]) for m in full.messages)
    assert total_chars // 4 < 2500

    # POST /dialogue/prompt honors compact=True.
    client = TestClient(create_app(settings(), model=ScriptedModel(), rules=[]))
    res = client.post(
        "/dialogue/prompt",
        headers=PLAYER,
        json={
            "character": "bartender",
            "reply": "Milk please!",
            "state": facts.model_dump(),
            "use_store": True,
            "compact": True,
        },
    )
    assert res.status_code == 200
    assert COMPACT_ANSWER_FORMAT in res.json()["messages"][0]["content"]


def test_turn_telemetry_logs_structured_non_pii_summary(caplog: pytest.LogCaptureFixture) -> None:
    player_reply = "My secret phone number is 555-0199 and my email is paws@example.com"
    model = ScriptedModel(
        {
            "line": "Evening, kid.",
            "options": [
                {"text": "Nice bar.", "kind": "talk"},
                {"text": "Got music?", "kind": "talk"},
                {"text": "Bye.", "kind": "leave"},
            ],
            "mood": "neutral",
        }
    )
    client = TestClient(create_app(settings(), model=model, rules=[]))
    with caplog.at_level(logging.INFO, logger="punland_api.dialogue"):
        res = client.post(
            "/dialogue/turn",
            headers=PLAYER,
            json={"character": "bartender", "reply": player_reply, "state": {"plan": {}}},
        )
    assert res.status_code == 200
    records = [
        r.getMessage() for r in caplog.records if r.getMessage().startswith("dialogue_turn ")
    ]
    assert len(records) == 1
    payload = json.loads(records[0].removeprefix("dialogue_turn "))
    assert payload["character"] == "bartender"
    assert payload["calls"] == 1
    assert payload["compact"] is False
    assert payload["fired"] == 0
    assert isinstance(payload["latency_ms"], int) and payload["latency_ms"] >= 0
    assert payload["suggested_modified"] is False
    assert payload["shows_modified"] is False
    assert payload["repaired"] is False
    assert payload["fallback"] is None
    # Strictly no player text or PII anywhere in telemetry log!
    assert "555-0199" not in records[0]
    assert "paws@example.com" not in records[0]
    assert player_reply not in records[0]


def test_json_fire_accepts_triggers_array_and_legacy_trigger() -> None:
    multi = json_fire(
        json.dumps(
            {
                "line": "Sure.",
                "options": ["A", "B", "C"],
                "triggers": [{"id": "give:join", "instrument": "bass"}, {"id": "serve-milk"}],
            }
        )
    )
    assert multi is not None and len(multi.tool_calls) == 2
    assert json.loads(multi.tool_calls[0].arguments) == {
        "trigger": "give:join",
        "instrument": "bass",
    }
    assert json.loads(multi.tool_calls[1].arguments) == {"trigger": "serve-milk"}

    legacy = json_fire(json.dumps({"line": "Sure.", "options": ["A", "B", "C"], "trigger": "t1"}))
    assert legacy is not None and len(legacy.tool_calls) == 1
    assert json.loads(legacy.tool_calls[0].arguments) == {"trigger": "t1"}


def test_telemetry_reports_two_call_tool_fallback_and_option_repairs(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.setattr(app_module, "load_characters", lambda: {"third-crow": RUSSELL})
    tool_only = Reply(
        text=None,
        tool_calls=(ToolCall("c1", "fire_trigger", '{"trigger": "explained-rules"}'),),
    )
    second_call_answer = {
        "line": "All three of us must agree before you play on our stage.",
        "options": ["Nice feathers.", "What a pub.", "Bye. (leave)"],
        "mood": "smug",
    }
    model = ScriptedModel(tool_only, second_call_answer)
    client = TestClient(create_app(settings(), model=model, rules=[]))
    state = {
        "act": "1",
        "objectives": [{"id": "get-egg", "name": "Get an egg"}],
        "here": ["get-egg"],
        "spent": [],
        "pending": [],
        "plan": {"triggers": [{"id": "explained-rules", "state": "open"}]},
    }
    with caplog.at_level(logging.INFO, logger="punland_api.dialogue"):
        res = client.post(
            "/dialogue/turn",
            headers=PLAYER,
            json={"character": "third-crow", "reply": "Can I play?", "state": state},
        )
    assert res.status_code == 200
    assert res.json()["fired"] == ["explained-rules"]
    records = [
        r.getMessage() for r in caplog.records if r.getMessage().startswith("dialogue_turn ")
    ]
    payload = json.loads(records[-1].removeprefix("dialogue_turn "))
    assert payload["calls"] == 2
    assert payload["fired"] == 1
    # A trigger fired, so what was to be asked before it isn't pushed under its line.
    assert payload["suggested_modified"] is False


def test_evaluate_supports_inline_triggers_and_instrument_inference(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(app_module, "load_characters", lambda: {"elvis-parsley": ELVIS})
    client = TestClient(create_app(settings(), model=ScriptedModel(), rules=[]))
    ready_state = {
        "act": "2",
        "spent": [],
        "deals": {"elvis-parsley": [{"id": "join", "state": "ready", "can_give": True}]},
        "plan": {},
    }
    raw = json.dumps(
        {
            "line": "Bass it is, kid!",
            "options": [
                {"text": "Awesome!", "kind": "talk"},
                {"text": "See ya.", "kind": "leave"},
                {"text": "Ready?", "kind": "talk"},
            ],
            "mood": "smug",
            "triggers": [{"id": "give:join"}],
        }
    )
    res = client.post(
        "/dialogue/evaluate",
        headers=PLAYER,
        json={
            "character": "elvis-parsley",
            "reply": "Join my band on bass!",
            "state": ready_state,
            "raw_text": raw,
            "record": True,
            "compact": True,
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert body["parsed"] is True
    assert body["fired"] == ["give:join"]
    assert body["choices"] == {"give:join": "bass"}


def test_a_goal_about_somebody_else_is_no_question_for_a_bystander() -> None:
    """Blind run 2026-12-28: "Can I bring Edgar Allan Caw an original song?" to the whole pub."""
    chars = load_characters()
    onion = chars["pub-patron-onion"]
    song = {
        "id": "own-song",
        "name": "Bring a song",
        "ask": f"Can I bring {chars['second-crow'].name} a song?",
    }
    egg = {"id": "get-egg", "name": "Get an egg"}
    state = {"objectives": [egg, song], "here": ["get-egg", "own-song"]}
    prompt = prepare(onion, Conversation(), "Hi.", facts=GameFacts.model_validate(state))
    assert prompt.suggest == "How do I get an egg?"


def test_an_option_that_asks_again_makes_way() -> None:
    """Blind run 2026-12-28: a reply asked for what he had asked, or for a name he knew."""
    onion = load_characters()["pub-patron-onion"]
    asked = "Do you sell guitar strings here?"
    prompt = prepare(onion, Conversation(), asked, facts=GameFacts.model_validate({}))
    conv = Conversation()
    line = f"I'm {onion.name}, and I sell nothing."
    options = (
        Option(text="Do you sell any guitar strings here?"),
        Option(text="What's your name?"),
        Option(text="Do you know my name?"),
        Option(text="Why the green coat?"),
        Option(text="See you.", leave=True),
    )
    kept = [o.text for o in without_repeats(options, prompt, conv, line)]
    assert kept == ["Why the green coat?", "See you."]
    # What he most needs to ask takes the place of the first.
    kept = [o.text for o in without_repeats(options, prompt, conv, line, "Who has an egg?")]
    assert kept == ["Who has an egg?", "Why the green coat?", "See you."]
    # Never left with a goodbye alone.
    alone = without_repeats((options[0], options[4]), prompt, conv, line)
    assert alone == (options[0], options[4])
