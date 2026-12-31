"""Dialogue spec, "The prompt from the NPC model" (#532, schema 1.53): act-aware character sheets
(`situation`, `knowsText`, `mustNotReveal`) and act-limited common knowledge (`knowledge[].acts`).
"""

import pytest
from plans import planned

from punland_api.characters import SheetPart, character_from
from punland_api.conversation import Conversation, prepare, sheet_text
from punland_api.eligibility import objective_done, offered_triggers, trigger_by_id
from punland_api.facts import GameFacts

LEGACY_SHEET = {
    "name": "Beet cop",
    "sheet": (
        "You are a police guard.\n\n"
        "What you know: The music lot go to The Three Crows.\n\n"
        "What you must not reveal: the way in words."
    ),
    "canned": "Move along.",
}

STARCHY_SHEET = {
    "name": "Starchy",
    "sheet": "You are Starchy, a gruff potato detective who talks in noir clichés.",
    "canned": "Nothing to report, kid.",
    "situation": [
        {"text": "You always carry a notebook."},
        {"when": [{"act": "1"}], "text": "You are on a stakeout on the High Street."},
        {"when": [{"act": "3"}], "text": "You are in the inbox sorting leads."},
    ],
    "knowsText": [
        {"when": [{"act": "1"}], "text": "The music shop is out of guitar strings."},
        {
            "when": [{"act": "3"}, {"flag": "found-memo"}],
            "text": "The label boss hid the contract in {band}'s folder.",
        },
    ],
    "mustNotReveal": [
        {"when": [{"act": "1"}], "text": "who you are really tailing on the High Street"},
        {"when": [{"act": "3"}], "text": "the inbox passcode"},
    ],
    "knowledge": [
        {
            "id": "shop-strings",
            "answers": ["where-string"],
            "fact": "The music shop on the High Street is where anyone gets guitar strings.",
            "line": "Try the music shop on the High Street.",
            "acts": ["1"],
        },
        {
            "id": "town-gossip",
            "answers": ["town-news"],
            "fact": "Everyone talks at The Three Crows.",
            "line": "Check The Three Crows.",
        },
        {
            "id": "starchy-secret",
            "answers": ["who-boss"],
            "fact": "The record boss owns half the High Street.",
            "line": "The boss owns half the street.",
            "own": True,
        },
    ],
    "questions": [
        {"id": "where-string", "text": "Where do I get a string for my guitar?"},
        {"id": "town-news", "text": "What is the gossip around town?"},
        {"id": "who-boss", "text": "Who runs the record label?"},
    ],
}


def system_prompt(sheet_data: dict, facts: GameFacts, *lines: str) -> str:
    """The prompt while these conditional lines of the sheet apply."""
    char = character_from(sheet_data, "starchy", "test")
    prompt = prepare(char, Conversation(), "Hi.", facts=planned(char, facts, *lines))
    return prompt.messages[0]["content"]


# --- Sheet parsing: old and new ---


def test_legacy_plain_sheet_parses_and_stays_unchanged() -> None:
    char = character_from(LEGACY_SHEET, "cop", "cop.json")
    assert char.sheet == LEGACY_SHEET["sheet"]
    assert char.situation == ()
    assert char.knows_text == ()
    assert char.must_not_reveal == ()
    assert sheet_text(char, GameFacts(act="1")) == LEGACY_SHEET["sheet"]
    assert sheet_text(char, GameFacts(act="2")) == LEGACY_SHEET["sheet"]


def test_new_act_aware_sheet_parses_parts_and_knowledge_acts() -> None:
    char = character_from(STARCHY_SHEET, "starchy", "starchy.json")
    assert char.situation == (
        SheetPart(text="You always carry a notebook.", when=()),
        SheetPart(text="You are on a stakeout on the High Street.", when=({"act": "1"},)),
        SheetPart(text="You are in the inbox sorting leads.", when=({"act": "3"},)),
    )
    assert len(char.knows_text) == 2
    assert len(char.must_not_reveal) == 2
    assert char.knowledge[0].acts == ("1",)
    assert char.knowledge[0].own is False
    assert char.knowledge[1].acts == ()
    assert char.knowledge[2].own is True


@pytest.mark.parametrize(
    "bad",
    [
        {"situation": "on a stakeout"},
        {"situation": [{}]},
        {"situation": [{"text": "   "}]},
        {"situation": [{"text": "Hi", "when": [{"unknown_cond": "x"}]}]},
        {"knowsText": "plain string"},
        {"knowsText": [{"when": "not-a-list", "text": "Hi"}]},
        {"mustNotReveal": ["not-an-object"]},
        {"mustNotReveal": [{"text": "Secret", "when": [{"bogus": 1}]}]},
        {
            "knowledge": [
                {"id": "k", "answers": ["q"], "fact": "F", "line": "L", "acts": "1"},
            ]
        },
        {
            "knowledge": [
                {"id": "k", "answers": ["q"], "fact": "F", "line": "L", "acts": ["bad act id!"]},
            ]
        },
    ],
)
def test_malformed_act_aware_sheet_parts_or_acts_are_refused(bad: dict) -> None:
    with pytest.raises(ValueError):
        character_from({"name": "N", "sheet": "Base.", "canned": "C.", **bad}, "n", "test")


# --- Prompt per act: situation, knowsText, mustNotReveal ---


def test_act_aware_sheet_includes_only_holding_parts_per_act() -> None:
    # Requirement: The prompt from the NPC model — Scenario: Act-aware sheet parts.
    act1 = system_prompt(
        STARCHY_SHEET,
        GameFacts(act="1"),
        "on a stakeout",
        "out of guitar strings",
        "who you are really tailing",
    )
    assert "You always carry a notebook." in act1
    assert "You are on a stakeout on the High Street." in act1
    assert "You are in the inbox sorting leads." not in act1
    assert "What you know: The music shop is out of guitar strings." in act1
    assert "label boss hid the contract" not in act1
    assert "What you must not reveal: who you are really tailing on the High Street" in act1
    assert "the inbox passcode" not in act1

    act3 = system_prompt(
        STARCHY_SHEET,
        GameFacts(act="3", band_name="The Alley Cats"),
        "in the inbox",
        "label boss hid the contract",
        "the inbox passcode",
    )
    assert "You always carry a notebook." in act3
    assert "You are in the inbox sorting leads." in act3
    assert "You are on a stakeout on the High Street." not in act3
    assert 'What you know: The label boss hid the contract in "The Alley Cats"\'s folder.' in act3
    assert "The music shop is out of guitar strings." not in act3
    assert "What you must not reveal: the inbox passcode" in act3
    assert "who you are really tailing" not in act3

    # Act 2: neither act-1 nor act-3 parts apply, so knowsText and mustNotReveal headings drop.
    act2 = system_prompt(STARCHY_SHEET, GameFacts(act="2"))
    assert "You always carry a notebook." in act2
    assert "stakeout" not in act2
    assert "inbox" not in act2
    assert "What you know:" not in act2
    assert "What you must not reveal:" not in act2


# --- Act-limited common knowledge ---


def test_act_limited_common_knowledge_applies_only_in_its_acts() -> None:
    # Requirement: The prompt from the NPC model — Scenario: Act-limited common knowledge.
    starchy = character_from(STARCHY_SHEET, "starchy", "starchy.json")

    # Act 1: offered when question open, and triggers "already told" once known.
    act1_open = planned(
        starchy, GameFacts(act="1", questions=["where-string"]), answers=["shop-strings"]
    )
    assert [t.id for t in offered_triggers(starchy, act1_open)] == ["answer-shop-strings"]
    act1_prompt = prepare(starchy, Conversation(), "Hi.", facts=act1_open).messages[0]["content"]
    assert "The music shop on the High Street is where anyone gets guitar strings." in act1_prompt

    act1_known = planned(
        starchy, GameFacts(act="1", known=["shop-strings"]), known=["shop-strings"]
    )
    act1_known_prompt = prepare(starchy, Conversation(), "Hi.", facts=act1_known).messages[0][
        "content"
    ]
    assert "already told the cat:" in act1_known_prompt
    assert "guitar strings" in act1_known_prompt

    # Act 2: NOT offered when question open, and does NOT add the Act 1 strings guard when known.
    act2_open = planned(starchy, GameFacts(act="2", questions=["where-string"]))
    assert offered_triggers(starchy, act2_open) == ()
    act2_prompt = prepare(starchy, Conversation(), "Hi.", facts=act2_open).messages[0]["content"]
    assert "guitar strings" not in act2_prompt
    assert "You don't know the answer: never invent one." in act2_prompt

    act2_known = planned(starchy, GameFacts(act="2", known=["shop-strings"]))
    act2_known_prompt = prepare(starchy, Conversation(), "Hi.", facts=act2_known).messages[0][
        "content"
    ]
    assert "already told the cat" not in act2_known_prompt
    assert "guitar strings" not in act2_known_prompt

    # Act 2: unconstrained common knowledge and own knowledge still apply.
    act2_other = planned(
        starchy,
        GameFacts(act="2", questions=["town-news", "who-boss"]),
        answers=["town-gossip", "starchy-secret"],
    )
    assert [t.id for t in offered_triggers(starchy, act2_other)] == [
        "answer-town-gossip",
        "answer-starchy-secret",
    ]


def test_act_limited_common_knowledge_does_not_keep_act2_objective_open() -> None:
    char = character_from(
        {
            "name": "Bouncer",
            "sheet": "Base.",
            "canned": "C.",
            "triggers": [{"id": "greet", "condition": "the cat says hi"}],
            "knowledge": [
                {
                    "id": "shop-strings",
                    "answers": ["where-string"],
                    "fact": "Strings at the music shop.",
                    "line": "Try the music shop.",
                    "acts": ["1"],
                }
            ],
            "questions": [{"id": "where-string", "text": "Where do I get a string?"}],
        },
        "bouncer",
        "bouncer.json",
    )
    # In Act 1 with open question, common knowledge keeps the character's objective open.
    asking = GameFacts(spent=["bouncer/greet"], pending=[], questions=["where-string"])
    assert not objective_done(char, planned(char, asking, answers=["shop-strings"]))
    # In Act 2, the Act 1 common knowledge no longer applies, so the character is done.
    assert objective_done(char, planned(char, asking))


def test_trigger_by_id_respects_act_limited_common_knowledge() -> None:
    starchy = character_from(STARCHY_SHEET, "starchy", "starchy.json")
    fired = GameFacts(fired=["starchy/answer-shop-strings"])
    fired_act1 = planned(starchy, fired, known=["shop-strings"])
    fired_act2 = planned(starchy, fired)
    assert trigger_by_id(starchy, "answer-shop-strings", facts=fired_act1) is not None
    assert trigger_by_id(starchy, "answer-shop-strings", facts=fired_act2) is None
