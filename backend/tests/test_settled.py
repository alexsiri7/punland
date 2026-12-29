"""Dialogue spec, "What is settled stays settled": a character after its objective.

Once a character's trigger has fired, or the goal it reaches is reached some other way (the item
used on the character, or an act that is over), the trigger is no longer offered and is told to
the character as done. Once none of its triggers is left for the cat, its objective gives way to a
friendly chat, and its canned line no longer asks for anything. Talk from before what is settled
changed is kept as past, not sent as turns. The facts are what the game sends
(frontend/src/domain/settled.ts); the sheets are the game's own.
"""

from dataclasses import dataclass

import pytest

from punland_api.characters import Character, load_characters
from punland_api.conversation import (
    OBJECTIVE_DONE,
    PAST_TALK,
    Conversation,
    canned,
    conclude,
    parse_answer,
    prepare,
    scripted,
    settled_canned,
)
from punland_api.eligibility import objective_done
from punland_api.facts import DealFact, GameFacts, all_hold

AFTER_SHOW = {"first-show-played": True, "crows-marked": True, "mane-given": True}
ACT1_DONE = ["arrival", "go-crows", "meet-crows", "fix-guitar", "shop-mend", "new-string"]


@dataclass(frozen=True)
class Case:
    """A character before its objective (what it asks for) and after (it must not ask again)."""

    character: str
    before: GameFacts
    after: GameFacts


def facts(**kwargs) -> GameFacts:
    kwargs.setdefault("spent", [])
    kwargs.setdefault("pending", [])
    return GameFacts(**kwargs)


SHERYL_SPENT = [
    "sheryl-caw/saw-broken-guitar",
    "sheryl-caw/saw-working-guitar",
]
EDGAR_SPENT = ["second-crow/heard-own-song"]
RUSSELL_SPENT = ["third-crow/saw-approval", "third-crow/saw-rosette"]
# Sheryl Caw (or another crow) has told the cat how the crows decide.
MET = {"crows-explained": True}

SHERYL_BEFORE = facts(
    act="1",
    goals=ACT1_DONE,
    carrying=["guitar", "master-song", "map"],
    shown=["fix-guitar", "working-guitar"],
    flags={**MET, "talked-sheryl-caw": True},
    fired=["sheryl-caw/saw-broken-guitar"],
    spent=["sheryl-caw/saw-broken-guitar"],
    pending=["sheryl-caw/saw-working-guitar"],
)

CASES = [
    # Her yes by the guitar used on her: the goal is reached, the trigger never fired.
    Case(
        "sheryl-caw",
        SHERYL_BEFORE,
        facts(
            act="1",
            goals=[*ACT1_DONE, "working-guitar", "convince-sheryl"],
            carrying=["guitar", "master-song", "map"],
            shown=["fix-guitar", "working-guitar"],
            flags={**MET, "talked-sheryl-caw": True},
            fired=["sheryl-caw/saw-broken-guitar"],
            spent=SHERYL_SPENT,
        ),
    ),
    # Her yes by her trigger, in the conversation.
    Case(
        "sheryl-caw",
        SHERYL_BEFORE,
        facts(
            act="1",
            goals=[*ACT1_DONE, "working-guitar", "convince-sheryl"],
            carrying=["guitar", "master-song", "map"],
            flags={**MET, "talked-sheryl-caw": True},
            fired=["sheryl-caw/saw-broken-guitar", "sheryl-caw/saw-working-guitar"],
            spent=SHERYL_SPENT,
        ),
    ),
    # Act 2: the act's goals start empty, and she still sees the guitar he carries.
    Case(
        "sheryl-caw",
        SHERYL_BEFORE,
        facts(
            act="2",
            carrying=["guitar", "master-song", "own-song", "map"],
            flags=AFTER_SHOW,
            fired=["sheryl-caw/saw-broken-guitar"],
            spent=SHERYL_SPENT,
        ),
    ),
    Case(
        "sheryl-caw",
        SHERYL_BEFORE,
        facts(
            act="3",
            carrying=["guitar", "master-song", "own-song", "map", "incognito-glasses"],
            flags=AFTER_SHOW,
            fired=["sheryl-caw/saw-broken-guitar"],
            spent=SHERYL_SPENT,
        ),
    ),
    Case(
        "second-crow",
        facts(
            act="1",
            goals=ACT1_DONE,
            flags=MET,
            carrying=["guitar", "master-song"],
            shown=["own-song"],
            fired=["second-crow/asked-for-song"],
            spent=["second-crow/asked-for-song"],
            pending=EDGAR_SPENT,
        ),
        facts(
            act="1",
            goals=[*ACT1_DONE, "own-song", "convince-edgar"],
            flags=MET,
            carrying=["guitar", "master-song"],
            shown=["own-song"],
            fired=["second-crow/asked-for-song"],
            spent=["second-crow/asked-for-song", *EDGAR_SPENT],
        ),
    ),
    Case(
        "second-crow",
        facts(
            act="1",
            goals=ACT1_DONE,
            flags=MET,
            carrying=["guitar", "master-song"],
            fired=["second-crow/asked-for-song"],
            spent=["second-crow/asked-for-song"],
            pending=EDGAR_SPENT,
        ),
        facts(
            act="2",
            carrying=["guitar", "master-song", "own-song"],
            flags=AFTER_SHOW,
            fired=["second-crow/asked-for-song"],
            spent=["second-crow/asked-for-song", "second-crow/asked-for-song-fixed", *EDGAR_SPENT],
        ),
    ),
    Case(
        "third-crow",
        facts(
            act="1",
            goals=ACT1_DONE,
            flags=MET,
            carrying=["guitar"],
            shown=["lives-here"],
            fired=["third-crow/asked-for-proof"],
            spent=["third-crow/asked-for-proof"],
            pending=["third-crow/saw-approval"],
        ),
        facts(
            act="1",
            goals=[*ACT1_DONE, "lives-here", "convince-russell"],
            flags=MET,
            carrying=["guitar"],
            shown=["lives-here"],
            fired=["third-crow/asked-for-proof"],
            spent=["third-crow/asked-for-proof", *RUSSELL_SPENT],
        ),
    ),
    Case(
        "third-crow",
        facts(
            act="1",
            goals=ACT1_DONE,
            flags=MET,
            carrying=["guitar"],
            fired=["third-crow/asked-for-proof"],
            spent=["third-crow/asked-for-proof"],
            pending=["third-crow/saw-approval"],
        ),
        facts(
            act="2",
            carrying=["guitar", "own-song"],
            flags=AFTER_SHOW,
            fired=["third-crow/asked-for-proof"],
            spent=["third-crow/asked-for-proof", *RUSSELL_SPENT],
        ),
    ),
    Case(
        "cop",
        facts(act="arrive", carrying=["map"]),
        facts(
            act="crows",
            carrying=["map"],
            flags={"crows-marked": True},
            known=["crows-pub"],
        ),
    ),
    Case(
        "cop",
        facts(act="arrive", carrying=["map"]),
        facts(
            act="2",
            carrying=["map", "guitar"],
            flags=AFTER_SHOW,
            known=["crows-pub"],
        ),
    ),
    Case(
        "mayor",
        facts(act="1", carrying=["broken-guitar"], pending=["mayor/gave-mane"]),
        facts(
            act="1",
            goals=["new-string"],
            carrying=["broken-guitar", "mane-string"],
            flags={"mane-given": True},
            fired=["mayor/gave-mane"],
            spent=["mayor/gave-mane", "mayor/gave-mane-ticket"],
        ),
    ),
    Case(
        "mayor",
        facts(act="1", carrying=["broken-guitar"], pending=["mayor/gave-mane"]),
        facts(
            act="2",
            carrying=["guitar"],
            flags=AFTER_SHOW,
            fired=["mayor/gave-mane"],
            spent=["mayor/gave-mane", "mayor/gave-mane-ticket"],
        ),
    ),
    Case(
        "shop-owner",
        facts(
            act="1",
            carrying=["broken-guitar"],
            flags={"string-sold-out": True},
            pending=["shop-owner/mended-guitar"],
        ),
        facts(
            act="1",
            goals=["new-string", "shop-mend", "fix-guitar"],
            carrying=["guitar"],
            flags={"string-sold-out": True, "mane-given": True, "guitar-strung": True},
            fired=["shop-owner/strung-guitar", "shop-owner/mended-guitar"],
            closed=["where-new-string"],
            known=["mem-mayor"],
            spent=["shop-owner/strung-guitar", "shop-owner/mended-guitar"],
            deals={"shop-owner": [DealFact(id="redeem-jimi-guitar", state="hidden")]},
        ),
    ),
    Case(
        "shop-owner",
        facts(
            act="1",
            carrying=["broken-guitar"],
            flags={"string-sold-out": True},
            pending=["shop-owner/mended-guitar"],
        ),
        facts(
            act="2",
            carrying=["guitar"],
            flags={**AFTER_SHOW, "string-sold-out": True, "jimi-guitar-redeemed": True},
            fired=["shop-owner/mended-guitar"],
            closed=["where-new-string"],
            spent=["shop-owner/mended-guitar"],
            deals={"shop-owner": [DealFact(id="redeem-jimi-guitar", state="done")]},
        ),
    ),
    # The bartender after the last of her triggers: the festival booker, in the act after.
    Case(
        "bartender",
        facts(
            act="1",
            carrying=["broken-guitar"],
            flags={"milk-served": True},
            pending=["bartender/offered-job"],
        ),
        facts(
            act="4-band",
            carrying=["guitar"],
            flags={**AFTER_SHOW, "milk-served": True, "drank-milk": True, "job-offered": True},
            fired=["bartender/offered-job", "bartender/hired", "bartender/serve-milk"],
            closed=["where-string", "prove-local"],
            known=["shop-strings", "meet-mayor", "trial-job", "job-hired", "prime-slot-ideas"],
            spent=[
                "bartender/offered-job",
                "bartender/hired",
                "bartender/prime-slot-plan",
                "bartender/booked-prime-slot",
                "bartender/serve-milk",
                "bartender/milk-for-omelette",
                "bartender/invited-to-rehearsals",
                "bartender/basement-rehearsals",
                "bartender/told-her-home",
                "bartender/asked-about-her",
                "bartender/thanked-bartender",
            ],
        ),
    ),
]


@pytest.fixture(scope="module")
def sheets() -> dict[str, Character]:
    return load_characters()


def system(character: Character, f: GameFacts) -> str:
    return prepare(character, Conversation(), "Hi! How are you?", facts=f).messages[0]["content"]


def ask_briefs(character: Character, before: GameFacts) -> list[str]:
    """The briefs that hold before the objective: what the character asks for then."""
    return [b.line for b in character.brief if b.when and all_hold(before, b.when)]


@pytest.mark.parametrize("case", CASES, ids=lambda c: f"{c.character}-act{c.after.act}")
def test_after_its_objective_a_character_no_longer_asks(
    sheets: dict[str, Character], case: Case
) -> None:
    # Requirement: what is settled stays settled; the prompt after the objective has none of
    # what the character asked for before it, no spent trigger, and no objective.
    character = sheets[case.character]
    asked = ask_briefs(character, case.before)
    assert asked, "the case's 'before' should be a state where the character asks for something"
    assert not objective_done(character, case.before)
    assert objective_done(character, case.after)

    prompt = prepare(character, Conversation(), "Hi! How are you?", facts=case.after)
    text = prompt.messages[0]["content"]
    for line in asked:
        assert line not in text
    assert prompt.offered == ()
    assert OBJECTIVE_DONE in text
    assert "What the cat is trying to do" not in text
    # Each spent trigger is told to it as done.
    for trigger in character.triggers:
        if f"{character.id}/{trigger.id}" in (case.after.spent or []):
            assert trigger.condition in text
    # What it told the cat is done, as a trigger it set off is (docs/CONVERSATIONS.md). A
    # character whose only triggers are for a later act (the beet cop's Act 3 photo) has none spent.
    if any(f"{character.id}/{t.id}" in (case.after.spent or []) for t in character.triggers):
        assert "never ask the cat for it again" in text
    else:
        assert "already told the cat" in text
    # And it has something to say now: a brief for this state.
    assert any(b.when and all_hold(case.after, b.when) for b in character.brief)


def test_sheryl_after_the_guitar_neither_asks_for_it_nor_offers_her_trigger(
    sheets: dict[str, Character],
) -> None:
    sheryl = sheets["sheryl-caw"]
    asked = ask_briefs(sheryl, SHERYL_BEFORE)
    assert asked
    # Acts 1 and 2, while the guitar is still news; by Act 3 her briefs are about other things.
    for case in [c for c in CASES if c.character == "sheryl-caw" and c.after.act in ("1", "2")]:
        after_briefs = ask_briefs(sheryl, case.after)
        assert after_briefs
        text = system(sheryl, case.after)
        for line in asked:
            assert line not in text
        for line in after_briefs:
            assert line in text


def test_a_trigger_whose_goal_is_reached_another_way_is_not_offered(
    sheets: dict[str, Character],
) -> None:
    sheryl = sheets["sheryl-caw"]
    before = prepare(sheryl, Conversation(), "Look at my guitar!", facts=SHERYL_BEFORE)
    assert [t.id for t in before.offered] == ["saw-working-guitar"]
    # Reached by the guitar used on her: fired lists nothing new, spent does.
    after = CASES[0].after
    assert "sheryl-caw/saw-working-guitar" not in after.fired
    assert prepare(sheryl, Conversation(), "Look!", facts=after).offered == ()


def test_a_game_that_does_not_say_what_is_spent_keeps_the_objective(
    sheets: dict[str, Character],
) -> None:
    sheryl = sheets["sheryl-caw"]
    old = CASES[0].after.model_copy(update={"spent": None, "pending": None})
    assert not objective_done(sheryl, old)
    text = system(sheryl, old)
    assert "What the cat is trying to do" in text
    assert OBJECTIVE_DONE not in text


def test_talk_from_before_the_objective_is_past_not_turns(sheets: dict[str, Character]) -> None:
    # Requirement: history from before what is settled changed doesn't re-anchor the model.
    sheryl = sheets["sheryl-caw"]
    before = Conversation(
        history=(
            {"speaker": "cat", "text": "Can I play?"},
            {"speaker": "character", "text": "Show me that guitar of yours, honey."},
        ),
        settled=("saw-broken-guitar",),
    )
    prompt = prepare(sheryl, before, "Hi again!", facts=CASES[0].after)
    assert [m["content"] for m in prompt.messages[1:]] == ["Hi again!"]
    assert PAST_TALK in prompt.messages[0]["content"]

    answer = parse_answer('{"line": "Darling!", "options": ["a", "b", "c"]}')
    assert answer is not None
    after, _ = conclude(before, prompt, answer)
    assert after.settled == (
        "saw-broken-guitar",
        "saw-working-guitar",
    )
    assert [e.get("past", False) for e in after.history] == [True, True, False, False]
    # Stored and read back, and the next turn sends the new talk as turns again.
    after = Conversation.from_state(after.to_state())
    nxt = prepare(sheryl, after, "What's new?", facts=CASES[0].after)
    assert [m["content"] for m in nxt.messages[1:]] == ["Hi again!", "Darling!", "What's new?"]


def test_talk_is_kept_while_nothing_new_is_settled(sheets: dict[str, Character]) -> None:
    sheryl = sheets["sheryl-caw"]
    conv = Conversation(
        history=({"speaker": "cat", "text": "Hi"}, {"speaker": "character", "text": "Hello."}),
        settled=("saw-broken-guitar",),
    )
    prompt = prepare(sheryl, conv, "Look!", facts=SHERYL_BEFORE)
    assert [m["content"] for m in prompt.messages[1:]] == ["Hi", "Hello.", "Look!"]
    assert PAST_TALK not in prompt.messages[0]["content"]


def test_a_conversation_stored_before_settled_existed_still_loads() -> None:
    state = {
        "history": [{"speaker": "cat", "text": "Hi"}],
        "attempts": 0,
        "goal_reached": False,
        "offered": [],
    }
    conv = Conversation.from_state(state)
    assert conv.settled is None
    assert conv.history == ({"speaker": "cat", "text": "Hi"},)
    assert conv.to_state() == {"history": [{"speaker": "cat", "text": "Hi"}]}


def test_the_canned_line_after_the_objective_asks_for_nothing(
    sheets: dict[str, Character],
) -> None:
    # Requirement: a turn without the model after the objective doesn't ask for it again.
    sheryl = sheets["sheryl-caw"]
    prompt = prepare(sheryl, Conversation(), "Hi", facts=CASES[2].after)
    _, outcome = scripted(sheryl, Conversation(), prompt)
    assert outcome.line == settled_canned(sheryl)
    assert "guitar" not in outcome.line
    # Before it, the canned line is the character's own.
    prompt = prepare(sheryl, Conversation(), "Hi", facts=SHERYL_BEFORE)
    assert scripted(sheryl, Conversation(), prompt)[1].line == sheryl.canned
    assert canned(sheryl).line == sheryl.canned
