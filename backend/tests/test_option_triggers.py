"""Dialogue spec, "Options know what they set off": what picking a reply sets off is worked out
as the reply is made (Alex 2026-12-13), not judged again when the cat says it."""

from punland_api.characters import character_from
from punland_api.conversation import (
    NAME_ASKED,
    Answer,
    Conversation,
    conclude,
    option_of,
    prepare,
    scripted,
    with_picked,
)
from punland_api.facts import GameFacts, PromptPlan, TriggerPlan

OPEN_PLAN = PromptPlan(
    triggers=[
        TriggerPlan(id="explained-rules", state="open"),
        TriggerPlan(id="took-guitar", state="open"),
    ]
)

EDGAR = character_from(
    {
        "name": "Edgar Allan Crow",
        "sheet": "You are Edgar Allan Crow, a crow who reads poems.",
        "canned": "Not now.",
        "triggers": [
            {
                "id": "explained-rules",
                "condition": "you told the cat all three crows must agree",
                "line": "All three of us must say yes.",
            },
            {
                "id": "took-guitar",
                "condition": "the cat gave you the guitar",
                "useItem": "guitar",
            },
        ],
    },
    "second-crow",
    "test",
)


def answer(*options: str, line: str = "Hello there.") -> Answer:
    return Answer(line=line, options=(options[0], options[1], options[2]))


def test_a_marked_option_carries_the_trigger_it_sets_off() -> None:
    # Requirement: an option's "(trigger: <id>)" mark names what picking it sets off, and only a
    # trigger the model was told it may mark counts.
    o = option_of("What are the rules? (trigger: explained-rules)", (), ("explained-rules",))
    assert (o.text, o.fires, o.leave) == ("What are the rules?", "explained-rules", False)
    made_up = option_of("What are the rules? (trigger: open-sesame)", (), ("explained-rules",))
    assert (made_up.text, made_up.fires) == ("What are the rules?", None)


def test_the_model_is_told_which_triggers_an_option_may_set_off_even_on_an_opening() -> None:
    # Requirement: the replies are marked as they are made, the opening's too.
    prompt = prepare(EDGAR, Conversation(), None, facts=GameFacts(plan=OPEN_PLAN))
    system = prompt.messages[0]["content"]
    assert '"(trigger: <id>)"' in system
    assert "- explained-rules:" in system
    # A trigger that takes an item is the game's to fire, on a show.
    assert "took-guitar" not in prompt.taggable


def test_picking_a_marked_option_fires_its_trigger_and_the_model_only_voices_it() -> None:
    # Requirement: the trigger worked out when the reply was made fires when it is picked.
    facts = GameFacts(plan=OPEN_PLAN)
    first = prepare(EDGAR, Conversation(), "Hi.", facts=facts)
    conv, outcome = conclude(
        Conversation(),
        first,
        answer("What are the rules? (trigger: explained-rules)", "Nice hat.", "Bye. (leave)"),
    )
    assert outcome.options[0].fires == "explained-rules"
    assert Conversation.from_state(conv.to_state()) == conv

    picked = prepare(EDGAR, conv, "What are the rules?", facts=facts)
    assert picked.picked is not None and picked.picked.id == "explained-rules"
    assert picked.just_fired is picked.picked
    assert "explained-rules" not in [t.id for t in picked.offered]
    assert (
        "Just now, this happened: you told the cat all three crows must agree"
        in (picked.messages[0]["content"])
    )
    assert with_picked(picked, ("other",), None) == (("explained-rules", "other"), None)
    # Without the model, the trigger's own line is said, and it still fires.
    _, offline = scripted(EDGAR, conv, picked)
    assert offline.line == "All three of us must say yes."


def test_a_reply_typed_differently_or_a_spent_trigger_fires_nothing() -> None:
    # Requirement: only the very option picked, while its trigger may still fire, sets it off.
    first = prepare(EDGAR, Conversation(), "Hi.", facts=GameFacts(plan=OPEN_PLAN))
    conv, _ = conclude(
        Conversation(), first, answer("Rules? (trigger: explained-rules)", "Hm.", "Bye. (leave)")
    )
    assert prepare(EDGAR, conv, "Tell me the rules", facts=GameFacts(plan=OPEN_PLAN)).picked is None
    spent = GameFacts(fired=["second-crow/explained-rules"], plan=OPEN_PLAN)
    assert prepare(EDGAR, conv, "Rules?", facts=spent).picked is None


def test_asking_a_strangers_name_brings_the_name_back() -> None:
    # Requirement: a reply asking a stranger's name is known to bring it back: the answer says it.
    facts = GameFacts(strangers=["second-crow"])
    first = prepare(EDGAR, Conversation(), "Hi.", facts=facts)
    conv, outcome = conclude(
        Conversation(), first, answer("What's your name?", "Nice hat.", "Bye. (leave)")
    )
    assert outcome.options[0].names is True
    assert outcome.options[1].names is False

    asked = prepare(EDGAR, conv, "What's your name?", facts=facts)
    assert asked.asked_name == "Edgar Allan Crow"
    assert NAME_ASKED.format(name="Edgar Allan Crow") in asked.messages[0]["content"]
    _, said = conclude(conv, asked, answer("A.", "B.", "C.", line="I read poems."))
    assert said.line == "I'm Edgar Allan Crow. I read poems."
    _, own = conclude(conv, asked, answer("A.", "B.", "C.", line="Edgar, at your service."))
    assert own.line == "Edgar, at your service."


def test_a_known_name_is_not_marked() -> None:
    # Requirement: only a stranger's name is something to bring back.
    o = option_of("What's your name?", (), (), stranger=False)
    assert o.names is False
