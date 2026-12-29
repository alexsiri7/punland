"""Dialogue spec, "Knowledge spread around town" (schema 1.58, docs/CONVERSATIONS.md): a spread
knowledge item is on the sheet of each townsfolk who might know it, marked `spread`. The game
says which of them this game made a holder (`holds`), who gives it as any answer, and which a
pointer (`refers`), who names the holder instead. The holder's name comes from its sheet.
"""

from punland_api.characters import character_from
from punland_api.conversation import Conversation, prepare
from punland_api.eligibility import offered_triggers, trigger_by_id
from punland_api.facts import GameFacts, PromptPlan, with_names


def townsfolk(cid: str, name: str):
    return character_from(
        {
            "name": name,
            "sheet": f"You are {name}, out on the High Street.",
            "canned": "Busy, busy.",
            "knowledge": [
                {
                    "id": "mayor-office",
                    "answers": ["where-mayor"],
                    "fact": "The Mayor's office is off the High Street.",
                    "line": "Off the High Street, dear.",
                    "spread": True,
                }
            ],
            "questions": [{"id": "where-mayor", "text": "Where do I find the Mayor?"}],
        },
        cid,
        "test",
    )


DOLLY = townsfolk("dolly", "Dolly Partridge")
SNOOP = townsfolk("snoop", "Snoop Hog")
NAMES = {"dolly": "Dolly Partridge", "snoop": "Snoop Hog"}


def facts(**kw) -> GameFacts:
    return with_names(GameFacts(questions=["where-mayor"], **kw), NAMES)


def test_the_sheet_reads_spread() -> None:
    assert DOLLY.knowledge[0].spread is True


def test_a_spread_item_is_answered_only_by_this_games_holder() -> None:
    assert [t.id for t in offered_triggers(DOLLY, facts())] == []
    assert [
        t.id
        for t in offered_triggers(
            DOLLY, facts(holds=["mayor-office"], plan=PromptPlan(answers=["mayor-office"]))
        )
    ] == ["answer-mayor-office"]


def test_a_pointer_is_offered_a_refer_trigger_naming_the_holder() -> None:
    f = facts(refers=[{"knowledge": "mayor-office", "to": "dolly"}])
    offered = offered_triggers(SNOOP, f)
    assert [t.id for t in offered] == ["refer-mayor-office"]
    assert "ask Dolly Partridge" in offered[0].condition
    text = prepare(SNOOP, Conversation(), "Hi.", facts=f).messages[0]["content"]
    assert '- "Where do I find the Mayor?": ask Dolly Partridge' in text
    assert "You don't know the answer: never invent one." not in text


def test_no_referral_once_known_fired_or_without_the_holders_name() -> None:
    refer = [{"knowledge": "mayor-office", "to": "dolly"}]
    assert offered_triggers(SNOOP, facts(refers=refer, known=["mayor-office"])) == ()
    assert offered_triggers(SNOOP, facts(refers=refer, fired=["snoop/refer-mayor-office"])) == ()
    unnamed = GameFacts(questions=["where-mayor"], refers=refer)
    assert offered_triggers(SNOOP, unnamed) == ()
    other = [{"knowledge": "mayor-office", "to": "nobody"}]
    assert offered_triggers(SNOOP, facts(refers=other)) == ()


def test_a_fired_referral_is_accepted_as_recorded() -> None:
    f = facts(fired=["snoop/refer-mayor-office"])
    assert trigger_by_id(SNOOP, "refer-mayor-office", f) is not None
    assert trigger_by_id(SNOOP, "refer-other", f) is None


def test_the_browser_cannot_send_the_holders_name() -> None:
    sent = GameFacts.model_validate(
        {"refers": [{"knowledge": "mayor-office", "to": "dolly"}], "_names": {"dolly": "X"}}
    )
    assert sent._names == {}
