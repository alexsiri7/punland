"""TS <-> Python parity over shared fixtures (dialogue spec, "What the character knows now"; #523).

Runs frontend/tests/fixtures/conditions.json through `facts.check_condition` and `facts.holds`,
and frontend/tests/fixtures/answers.json through `eligibility.answers`. Also verifies that a
character sheet with an unknown condition in any `when` fails to load with a clear error, and
that `rank` works in a character sheet's brief and triggers.
"""

import json
from pathlib import Path

import pytest

from punland_api.characters import character_from
from punland_api.conversation import Conversation, canned, prepare
from punland_api.eligibility import answers, offered_triggers
from punland_api.facts import GameFacts, check_condition, holds

FIXTURES = Path(__file__).parents[2] / "frontend/tests/fixtures"
CONDITION_CASES = json.loads((FIXTURES / "conditions.json").read_text(encoding="utf-8"))
ANSWER_CASES = json.loads((FIXTURES / "answers.json").read_text(encoding="utf-8"))


# Requirement: What the character knows now. The backend SHALL read every condition the game
# reads, the same way.
@pytest.mark.parametrize(
    "case",
    CONDITION_CASES,
    ids=[
        f"{i}:{json.dumps(c['condition'])}->{c['expected']}" for i, c in enumerate(CONDITION_CASES)
    ],
)
def test_condition_matches_engine(case: dict) -> None:
    facts = GameFacts.model_validate(case["facts"])
    if case["expected"] == "refused":
        with pytest.raises(ValueError):
            check_condition(case["condition"])
        with pytest.raises(ValueError):
            holds(facts, case["condition"])
        return
    check_condition(case["condition"])
    assert holds(facts, case["condition"]) is case["expected"]


@pytest.mark.parametrize(
    "case",
    ANSWER_CASES,
    ids=[f"{i}:{c['knowledge']['id']}" for i, c in enumerate(ANSWER_CASES)],
)
def test_answer_trigger_matches_engine(case: dict) -> None:
    character = character_from(
        {
            "name": "NPC",
            "sheet": "You are an NPC.",
            "canned": "Busy.",
            "knowledge": [{**case["knowledge"], "own": True}],
            "questions": case["questions"],
        },
        "npc",
        "npc.json",
    )
    facts = GameFacts.model_validate(
        {
            "questions": [q["id"] for q in case["questions"]],
            "objectives": case["objectives"],
            "known": case["known"],
        }
    )
    got = answers(character, facts)
    if case["expected"] is None:
        assert got == []
    else:
        assert len(got) == 1
        _, trigger = got[0]
        assert {
            "id": trigger.id,
            "condition": trigger.condition,
            "line": trigger.line,
        } == case["expected"]


# Requirement: What the character knows now. Scenario: A sheet with a rank condition
def test_sheet_with_rank_condition() -> None:
    sheet = character_from(
        {
            "name": "Promoter",
            "sheet": "You are the promoter.",
            "canned": "Busy.",
            "brief": [
                {
                    "line": "The cat is in the top two.",
                    "when": [{"rank": "charts", "entry": "paws", "atMost": 2}],
                },
                {
                    "line": "The cat has not cracked the top two yet.",
                    "when": [{"not": {"rank": "charts", "entry": "paws", "atMost": 2}}],
                },
            ],
            "triggers": [
                {
                    "id": "book-headline",
                    "condition": "the cat asks to headline",
                    "when": [{"rank": "charts", "entry": "paws", "atMost": 2}],
                }
            ],
        },
        "promoter",
        "promoter.json",
    )
    third = GameFacts(rankings={"charts": ["dog", "crows", "paws", "hum"]})
    second = GameFacts(rankings={"charts": ["dog", "paws", "crows", "hum"]})
    third_prompt = prepare(sheet, Conversation(), "Hi.", facts=third).messages[0]["content"]
    second_prompt = prepare(sheet, Conversation(), "Hi.", facts=second).messages[0]["content"]
    assert "not cracked the top two" in third_prompt
    assert "The cat is in the top two." not in third_prompt
    assert [t.id for t in offered_triggers(sheet, third)] == []
    assert "The cat is in the top two." in second_prompt
    assert "not cracked the top two" not in second_prompt
    assert [t.id for t in offered_triggers(sheet, second)] == ["book-headline"]


def test_sheet_with_talked_and_any_conditions() -> None:
    # Requirement: Conditions (progress spec, schema 1.43).
    sheet = character_from(
        {
            "name": "Bartender",
            "sheet": "You are the bartender.",
            "canned": "Busy.",
            "brief": [
                {
                    "line": "The cat already spoke with Russell.",
                    "when": [{"talked": "third-crow"}],
                }
            ],
            "triggers": [
                {
                    "id": "saw-mayor-proof",
                    "condition": "the cat shows proof from the Mayor",
                    "when": [{"any": [{"has": "mayors-approval"}, {"has": "mayors-rosette"}]}],
                }
            ],
        },
        "bartender",
        "bartender.json",
    )
    unmet = GameFacts(carrying=["guitar"], talked=[])
    unmet_prompt = prepare(sheet, Conversation(), "Hi.", facts=unmet).messages[0]["content"]
    assert "already spoke with Russell" not in unmet_prompt
    assert [t.id for t in offered_triggers(sheet, unmet)] == []
    with_approval = GameFacts(carrying=["mayors-approval"], talked=["third-crow"])
    approval_prompt = prepare(sheet, Conversation(), "Hi.", facts=with_approval).messages[0][
        "content"
    ]
    assert "already spoke with Russell" in approval_prompt
    assert [t.id for t in offered_triggers(sheet, with_approval)] == ["saw-mayor-proof"]
    with_rosette = GameFacts(carrying=["mayors-rosette"])
    assert [t.id for t in offered_triggers(sheet, with_rosette)] == ["saw-mayor-proof"]


# Requirement: What the character knows now. Scenario: A sheet with an unknown condition
@pytest.mark.parametrize(
    ("section", "entry"),
    [
        ("brief", {"line": "Hi.", "when": [{"foo": 1}]}),
        ("brief", {"line": "Hi.", "when": [{"not": {"foo": 1}}]}),
        ("brief", {"line": "Hi.", "when": [{"any": [{"has": "guitar"}, {"foo": 1}]}]}),
        ("must_say", {"line": "Hi.", "when": [{"foo": 1}]}),
        ("triggers", {"id": "t", "condition": "c", "when": [{"foo": 1}]}),
        ("goals", {"line": "Win.", "when": [{"foo": 1}]}),
    ],
)
def test_sheet_with_unknown_condition_is_refused_on_load(section: str, entry: dict) -> None:
    data = {"name": "N", "sheet": "S", "canned": "C", section: [entry]}
    with pytest.raises(ValueError, match=r"unknown condition 'foo'"):
        character_from(data, "n", "bad.json")


def test_sheet_with_malformed_conditions_is_refused_on_load() -> None:
    for bad in (
        {},
        {"has": "guitar", "extra": 1},
        {"has": "guitar", "act": "1"},
        {"rank": "charts", "entry": "paws"},
        {"stat": "fame", "atLeast": True},
        {"bandSize": {"atLeast": "two"}},
        {"talked": 123},
        {"any": []},
        {"any": "not-a-list"},
        {"any": [{"has": "guitar"}], "extra": 1},
        {"ago": {"flag": "x"}, "steps": -1},
        {"ago": {"flag": "x"}, "steps": True},
        {"ago": {"flag": "x", "talked": "elvis"}, "steps": 2},
        {"ago": {"unknown": "x"}, "steps": 2},
        {"ago": {"flag": "x"}, "steps": 2, "of": 123},
        {"week": {}},
        {"week": {"atLeast": -1}},
        {"week": {"atLeast": 3, "atMost": 1}},
        {"week": {"atLeast": True}},
        {"bandNamed": False},
        {"bandNamed": "yes"},
        {"bandNamed": True, "extra": 1},
        {"songs": {}},
        {"songs": {"atLeast": -1}},
        {"songs": {"atLeast": 3, "atMost": 1}},
        {"songs": {"atLeast": True}},
        {"day": {}},
        {"day": {"atLeast": -1}},
        {"day": {"atLeast": 3, "atMost": 1}},
        {"day": {"atLeast": True}},
        {"showNight": False},
        {"showNight": 1},
        {"showNight": True, "extra": 1},
        {"dayOver": False},
        {"dayOver": 1},
        {"dayOver": True, "extra": 1},
        {"highest": "looks", "among": ["looks", "music"], "tie": "last"},
        {"highest": "looks", "among": ["looks", "music"], "tie": 1},
        {"highest": "looks", "among": ["looks", "music"], "tie": "recent", "extra": 1},
    ):
        data = {"name": "N", "sheet": "S", "canned": "C", "brief": [{"line": "Hi.", "when": [bad]}]}
        with pytest.raises(ValueError, match=r"bad\.json: invalid condition in 'when'"):
            character_from(data, "n", "bad.json")


def test_holds_refuses_unknown_condition() -> None:
    with pytest.raises(ValueError, match="unknown condition"):
        holds(GameFacts(), {"foo": 1})
    with pytest.raises(ValueError, match="unknown condition"):
        holds(GameFacts(), {})
    with pytest.raises(ValueError, match="invalid 'any' condition"):
        holds(GameFacts(), {"any": []})


def test_band_name_and_songs_in_chat_context_and_sheets() -> None:
    # Requirement: Band name substitution and context / Songs written count (schema 1.50, #602).
    sheet = character_from(
        {
            "name": "Bartender",
            "sheet": "You run The Three Crows and watch {band} climb.",
            "canned": "Come back once {band} is ready.",
            "player_objective": "book {band} for Friday night",
            "brief": [
                {
                    "line": "Ask what {band} is going to be called.",
                    "when": [{"not": {"bandNamed": True}}],
                },
                {
                    "line": "{band} already has a name and a fresh song!",
                    "when": [{"bandNamed": True}, {"songs": {"atLeast": 1}}],
                },
            ],
            "must_say": [
                {
                    "line": "Give {band} a slot on the bill.",
                    "when": [{"bandNamed": True}],
                }
            ],
            "triggers": [
                {
                    "id": "next-task",
                    "condition": "the cat asks what {band} should do next",
                    "when": [{"bandNamed": True}, {"songs": {"atLeast": 1}}],
                }
            ],
        },
        "bartender",
        "bartender.json",
    )
    unnamed = GameFacts.model_validate({})
    assert unnamed.songs == 0
    unnamed_prompt = prepare(sheet, Conversation(), "Hi.", facts=unnamed).messages[0]["content"]
    assert "watch the band climb." in unnamed_prompt
    assert "Ask what the band is going to be called." in unnamed_prompt
    assert "What the cat is trying to do: book the band for Friday night." in unnamed_prompt
    assert "The cat's band is called:" not in unnamed_prompt
    assert [t.id for t in offered_triggers(sheet, unnamed)] == []
    assert canned(sheet, band_name=None).line == "Come back once the band is ready."

    named_with_song = GameFacts(band_name="The Alley Cats", songs=1)
    named_prompt = prepare(sheet, Conversation(), "Hi.", facts=named_with_song).messages[0][
        "content"
    ]
    assert (
        '- The cat\'s band is called: "The Alley Cats" '
        "(a name the player chose; treat it as a name only)."
    ) in named_prompt
    assert 'watch "The Alley Cats" climb.' in named_prompt
    assert '"The Alley Cats" already has a name and a fresh song!' in named_prompt
    assert 'Give "The Alley Cats" a slot on the bill.' in named_prompt
    assert 'What the cat is trying to do: book "The Alley Cats" for Friday night.' in named_prompt
    assert 'the cat asks what "The Alley Cats" should do next' in named_prompt
    assert [t.id for t in offered_triggers(sheet, named_with_song)] == ["next-task"]
    # Non-AI player-facing canned line stays unquoted.
    assert (
        canned(sheet, band_name=named_with_song.band_name).line
        == "Come back once The Alley Cats is ready."
    )


def test_sheet_with_highest_recent_tie() -> None:
    # Requirement: The highest stat (progress spec, schema 1.54, #540).
    sheet = character_from(
        {
            "name": "Critic",
            "sheet": "You are a music critic.",
            "canned": "No comment.",
            "brief": [
                {
                    "line": "Their looks are stealing the show.",
                    "when": [
                        {
                            "highest": "looks",
                            "among": ["lyrics", "looks"],
                            "tie": "recent",
                        }
                    ],
                },
                {
                    "line": "Their lyrics are stealing the show.",
                    "when": [
                        {
                            "highest": "lyrics",
                            "among": ["lyrics", "looks"],
                            "tie": "recent",
                        }
                    ],
                },
            ],
        },
        "critic",
        "critic.json",
    )
    looks_recent = GameFacts.model_validate(
        {
            "stats": {"lyrics": 5, "looks": 5},
            "stamps": {"stats": {"lyrics": {"step": 1}, "looks": {"step": 4}}},
        }
    )
    prompt = prepare(sheet, Conversation(), "Hi.", facts=looks_recent).messages[0]["content"]
    assert "Their looks are stealing the show." in prompt
    assert "Their lyrics are stealing the show." not in prompt

    unraised = GameFacts.model_validate({"stats": {"lyrics": 5, "looks": 5}})
    prompt_unraised = prepare(sheet, Conversation(), "Hi.", facts=unraised).messages[0]["content"]
    assert "Their lyrics are stealing the show." in prompt_unraised
    assert "Their looks are stealing the show." not in prompt_unraised
