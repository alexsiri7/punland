"""The conversation rules on their own: prepare and conclude, without the app or a database."""

import json

from punland_api.characters import Character, MustSay
from punland_api.conversation import (
    ANSWER_FORMAT,
    HISTORY_LIMIT,
    Answer,
    Conversation,
    Option,
    conclude,
    parse_answer,
    prepare,
)

BOUNCER = Character(
    id="bouncer", name="Bouncer", sheet="You guard the stairs.", canned="Move along.", goal="X"
)
COP = Character(id="cop", name="Cop", sheet="You walk the beat.", canned="Move along.", goal=None)
HM = Answer(line="Hm.", options=("One.", "Two.", "Three."), goal_reached=False)
YES = Answer(line="Fine.", options=("One.", "Two.", "Three."), goal_reached=True)


def turn(
    character: Character, conv: Conversation, reply: str | None, answer: Answer = HM
) -> tuple[Conversation, list[str], bool]:
    after, outcome = conclude(conv, prepare(character, conv, reply), answer)
    return after, [o.text for o in outcome.options if o.reaches_goal], outcome.goal_reached


def test_goal_options_escalate() -> None:
    conv, _, _ = turn(BOUNCER, Conversation(), None)
    counts = []
    for _ in range(6):
        conv, reaching, _ = turn(BOUNCER, conv, "Hello?")
        counts.append(len(reaching))
    assert counts == [0, 0, 1, 1, 1, 3]


def test_the_reaching_options_are_the_last_ones() -> None:
    conv = Conversation(attempts=2)
    _, reaching, _ = turn(BOUNCER, conv, "Hello?")
    assert reaching == ["Three."]


def test_picking_a_reaching_option_concedes_whatever_the_model_says() -> None:
    conv = Conversation(offered=(Option("One.", False), Option("Three.", True)))
    prompt = prepare(BOUNCER, conv, " Three. ")
    assert prompt.conceding
    assert "wins you over" in prompt.messages[0]["content"]

    after, outcome = conclude(conv, prompt, HM)
    assert outcome.goal_reached and outcome.ended
    assert outcome.options == () and after.offered == ()
    assert after.goal_reached


def test_a_picked_option_that_does_not_reach_is_not_judged_by_the_model() -> None:
    conv = Conversation(offered=(Option("One.", False), Option("Three.", True)))
    _, _, reached = turn(BOUNCER, conv, "One.", YES)
    assert reached is False


def test_a_typed_reply_is_judged_by_the_model() -> None:
    conv = Conversation(offered=(Option("One.", False),))
    _, _, reached = turn(BOUNCER, conv, "I'm the band.", YES)
    assert reached is True
    _, _, reached = turn(BOUNCER, conv, "I'm the band.", HM)
    assert reached is False


def test_coming_back_is_never_judged() -> None:
    _, _, reached = turn(BOUNCER, Conversation(), None, YES)
    assert reached is False


def test_attempts_count_only_replies_while_the_goal_is_open() -> None:
    assert prepare(BOUNCER, Conversation(attempts=4), "Hi.").attempts == 5
    assert prepare(BOUNCER, Conversation(attempts=4), None).attempts == 4
    assert prepare(BOUNCER, Conversation(attempts=4, goal_reached=True), "Hi.").attempts == 4
    assert prepare(COP, Conversation(), "Hi.").attempts == 0


def test_a_reached_goal_offers_no_reaching_options() -> None:
    conv = Conversation(attempts=10, goal_reached=True)
    prompt = prepare(BOUNCER, conv, "Hi.")
    assert not prompt.goal_open and prompt.reaching == 0
    after, reaching, reached = turn(BOUNCER, conv, "Hi.", YES)
    assert reaching == [] and reached is False
    assert after.goal_reached
    assert "The cat wants you to" not in prompt.messages[0]["content"]


def test_must_say_lines_hold_for_what_the_cat_carries() -> None:
    cop = Character(
        id="cop",
        name="Cop",
        sheet="You walk the beat.",
        canned="Move along.",
        goal=None,
        must_say=(MustSay("Pub's up the road."), MustSay("Take a map.", unless_carrying="map")),
    )
    without = prepare(cop, Conversation(), None).messages[0]["content"]
    assert "You must say this, in your own words: Pub's up the road." in without
    assert "You must say this, in your own words: Take a map." in without
    carrying = prepare(cop, Conversation(), None, frozenset({"map"})).messages[0]["content"]
    assert "Pub's up the road." in carrying
    assert "Take a map." not in carrying


def test_history_keeps_the_last_turns() -> None:
    conv = Conversation()
    for i in range(HISTORY_LIMIT):
        conv, _, _ = turn(COP, conv, f"Reply {i}.")
    assert len(conv.history) == HISTORY_LIMIT
    assert conv.history[0] == {"speaker": "cat", "text": f"Reply {HISTORY_LIMIT // 2}."}
    assert conv.history[-1] == {"speaker": "character", "text": "Hm."}


def test_conclude_leaves_the_conversation_it_was_given() -> None:
    conv = Conversation()
    after, _, _ = turn(BOUNCER, conv, "Hello?")
    assert conv == Conversation()
    assert after.history == (
        {"speaker": "cat", "text": "Hello?"},
        {"speaker": "character", "text": "Hm."},
    )
    assert after.attempts == 1


def test_a_conversation_survives_its_stored_state() -> None:
    conv = Conversation(
        history=({"speaker": "cat", "text": "Hi."},),
        attempts=3,
        offered=(Option("One.", False), Option("Three.", True)),
    )
    assert Conversation.from_state(conv.to_state()) == conv


def test_parse_answer() -> None:
    raw = 'Sure: {"line": " Hm. ", "options": ["a", "b", "c", "d"], "goal_reached": true}'
    assert parse_answer(raw) == Answer(line="Hm.", options=("a", "b", "c"), goal_reached=True)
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
        goal=None,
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
