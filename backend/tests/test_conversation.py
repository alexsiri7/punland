"""The conversation rules on their own: prepare and conclude, without the app or a database."""

import json

from plans import planned

from punland_api.characters import Character, MustSay, character_from
from punland_api.conversation import (
    ANSWER_FORMAT,
    HISTORY_LIMIT,
    Answer,
    Conversation,
    conclude,
    parse_answer,
    prepare,
)
from punland_api.facts import GameFacts

COP = Character(id="cop", name="Cop", sheet="You walk the beat.", canned="Move along.")
HM = Answer(line="Hm.", options=("One.", "Two.", "Three."))


def turn(
    character: Character, conv: Conversation, reply: str | None, answer: Answer = HM
) -> tuple[Conversation, list[str]]:
    after, outcome = conclude(conv, prepare(character, conv, reply), answer)
    return after, [o.text for o in outcome.options]


def test_stray_goal_in_sheet_is_ignored() -> None:
    # Old bundles with a legacy `goal` field on a character sheet still load cleanly.
    char = character_from(
        {"name": "Cop", "sheet": "You walk the beat.", "canned": "Move along.", "goal": "pass"},
        "cop",
        "cop.json",
    )
    assert char == COP
    assert "goal_reached" not in ANSWER_FORMAT
    prompt = prepare(char, Conversation(), "Hi.")
    assert "goal_reached" not in prompt.messages[0]["content"]
    assert "The cat wants you to" not in prompt.messages[0]["content"]


def test_only_the_must_say_lines_that_apply_are_told() -> None:
    cop = Character(
        id="cop",
        name="Cop",
        sheet="You walk the beat.",
        canned="Move along.",
        must_say=(
            MustSay("Pub's up the road."),
            MustSay("Take a map.", when=({"not": {"has": "map"}},)),
        ),
    )
    mapless = planned(cop, GameFacts(), "Take a map.")
    without = prepare(cop, Conversation(), None, facts=mapless).messages[0]["content"]
    assert "You must say this, in your own words: Pub's up the road." in without
    assert "You must say this, in your own words: Take a map." in without
    carrying = prepare(cop, Conversation(), None, facts=planned(cop, GameFacts())).messages[0][
        "content"
    ]
    assert "Pub's up the road." in carrying
    assert "Take a map." not in carrying


def test_history_keeps_the_last_turns() -> None:
    conv = Conversation()
    for i in range(HISTORY_LIMIT):
        conv, _ = turn(COP, conv, f"Reply {i}.")
    assert len(conv.history) == HISTORY_LIMIT
    assert conv.history[0] == {"speaker": "cat", "text": f"Reply {HISTORY_LIMIT // 2}."}
    assert conv.history[-1] == {"speaker": "character", "text": "Hm."}


def test_conclude_leaves_the_conversation_it_was_given() -> None:
    conv = Conversation()
    after, options = turn(COP, conv, "Hello?")
    assert conv == Conversation()
    assert options == ["One.", "Two.", "Three."]
    assert after.history == (
        {"speaker": "cat", "text": "Hello?"},
        {"speaker": "character", "text": "Hm."},
    )


def test_a_conversation_survives_its_stored_state() -> None:
    conv = Conversation(history=({"speaker": "cat", "text": "Hi."},))
    assert Conversation.from_state(conv.to_state()) == conv


def test_legacy_stored_conversation_loads_cleanly() -> None:
    legacy = {
        "history": [{"speaker": "cat", "text": "Hi."}],
        "attempts": 3,
        "goal_reached": True,
        "offered": [{"text": "One.", "reaches_goal": False}],
        "settled": ["tip"],
    }
    conv = Conversation.from_state(legacy)
    assert conv == Conversation(
        history=({"speaker": "cat", "text": "Hi."},),
        settled=("tip",),
    )


def test_parse_answer() -> None:
    raw = 'Sure: {"line": " Hm. ", "options": ["a", "b", "c", "d"], "goal_reached": true}'
    assert parse_answer(raw) == Answer(line="Hm.", options=("a", "b", "c"))
    assert parse_answer('{"line": "Hm.", "options": ["a", "b"]}') is None
    assert parse_answer('{"line": "Hm.", "options": ["a", " ", "c"]}') is None
    assert parse_answer("no json") is None


def test_a_line_carries_how_the_character_feels() -> None:
    # Requirement: NPCs show how they feel. The model's mood and gesture pass through when the
    # game plays them, and are dropped otherwise; asked for in the answer's format.
    assert "mood" in ANSWER_FORMAT and "smug" in ANSWER_FORMAT and "shrug" in ANSWER_FORMAT
    smug = parse_answer(
        '{"line": "Hm.", "options": ["a", "b", "c"], "mood": "smug", "gesture": "shrug"}'
    )
    assert smug is not None and (smug.mood, smug.gesture) == ("smug", "shrug")
    angry = parse_answer(
        '{"line": "Hm.", "options": ["a", "b", "c"], "mood": "angry", "gesture": 3}'
    )
    assert angry is not None and (angry.mood, angry.gesture) == (None, None)
    prompt = prepare(COP, Conversation(), "Hi.")
    _, outcome = conclude(Conversation(), prompt, smug)
    assert (outcome.mood, outcome.gesture) == ("smug", "shrug")
    # The opening turn has no line, so nothing to show it with.
    _, opening = conclude(Conversation(), prepare(COP, Conversation(), None), smug)
    assert (opening.mood, opening.gesture) == (None, None)


def test_the_player_speaks_first() -> None:
    # Requirement: The player speaks first. The opening turn offers three ways to begin and
    # has no line of the character's, whatever the model writes; nothing joins the history.
    prompt = prepare(COP, Conversation(), None)
    assert "has not said anything yet" in prompt.messages[0]["content"]
    assert (
        "has not said anything yet"
        not in prepare(COP, Conversation(), "Hi.").messages[0]["content"]
    )
    opening = parse_answer(
        '{"line": "", "options": ["Hello?", "Officer!", "Excuse me."]}', opening=True
    )
    assert opening is not None
    after, outcome = conclude(Conversation(), prompt, HM)
    assert outcome.line == "" and [o.text for o in outcome.options] == ["One.", "Two.", "Three."]
    assert after.history == ()
    after, outcome = conclude(after, prepare(COP, after, "One."), HM)
    assert outcome.line == "Hm."
    assert after.history == (
        {"speaker": "cat", "text": "One."},
        {"speaker": "character", "text": "Hm."},
    )


def test_only_an_opening_answer_may_have_no_line() -> None:
    assert parse_answer('{"line": "", "options": ["a", "b", "c"]}') is None
    assert parse_answer('{"options": ["a", "b", "c"]}', opening=True) is not None


def test_characters_pun_on_who_they_are() -> None:
    # Requirement: Characters pun on who they are (dialogue spec). Scenario: A crow's line.
    crow = Character(
        id="sheryl-caw",
        name="Sheryl Caw",
        sheet="You are a crow. Your puns: birds, feathers and cawing.",
        canned="Caw.",
    )
    system = prepare(crow, Conversation(), "Hi.").messages[0]["content"]
    assert "Your puns: birds, feathers and cawing." in system
    assert "pun on who or what you are" in system
    assert "not in every line" in system
    assert "suggested replies stay plain" in system


# Dialogue spec, "Lines are plain speech", scenario "A line with an action and a list".
def test_a_line_drops_actions_markdown_and_a_list_of_replies():
    text = json.dumps(
        {
            "line": "*Leans in, narrowing my eyes.* Let me see it **properly**, darling. "
            "Strum a *chord*.\n\n1. Strum it\n2. Refuse",
            "options": ["*Strums.* Like this?", "**No.**", "Maybe later."],
        }
    )
    answer = parse_answer(text)
    assert answer is not None
    assert answer.line == "Let me see it properly, darling. Strum a chord."
    assert answer.options == ("Like this?", "No.", "Maybe later.")


def test_an_option_that_is_only_an_action_is_no_answer():
    text = json.dumps({"line": "Well?", "options": ["*Shrugs.*", "Yes.", "No."]})
    assert parse_answer(text) is None


def test_the_three_options_are_different_moves() -> None:
    # Requirement: the cat's suggested replies are three different things to say (play-test
    # 2026-12-12: the cop's opening offered one question three ways). Asked of every turn and
    # of the opening one.
    from punland_api.conversation import DISTINCT_OPTIONS, OPENING_FORMAT

    assert DISTINCT_OPTIONS in ANSWER_FORMAT
    assert "never one idea said three ways" in DISTINCT_OPTIONS
    assert "different ways" in OPENING_FORMAT and "asks for nothing" in OPENING_FORMAT
