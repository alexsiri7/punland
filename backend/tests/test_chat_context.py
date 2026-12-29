"""What a character is told about the cat and the game, and the replies it may suggest."""

from test_deals import ELVIS

from punland_api.conversation import (
    CAT_KNOWS,
    FIRST_MEETING,
    MET_BEFORE,
    NAME_UNKNOWN,
    SIGN_OFF,
    Conversation,
    prepare,
    real_asks,
)
from punland_api.facts import GameFacts


def test_a_made_up_ask_about_reply_is_swapped_for_a_real_one() -> None:
    # Requirement: replies never ask about what the cat isn't after (play-test 2026-12-10).
    asks = ("Ask about: Fix the guitar",)
    options = ("Ask about: Convince Russell Caw", "Ask about: Fix the guitar", "Bye.")
    assert real_asks(options, asks) == (SIGN_OFF, "Ask about: Fix the guitar", "Bye.")
    assert real_asks(("ask about the weather", "Hi.", "Bye."), ("Where's Bob?",)) == (
        "Where's Bob?",
        "Hi.",
        "Bye.",
    )


def test_a_character_whose_name_the_cat_has_not_heard_introduces_itself() -> None:
    # Requirement: scenes spec, "Strangers until they say their name" (schema 1.65): while the
    # game calls a character by its description, it is told the cat doesn't know its name.
    def system(facts: GameFacts, reply: str | None) -> str:
        return prepare(ELVIS, Conversation(), reply, facts=facts).messages[0]["content"]

    for reply in (None, "Hello?"):
        assert NAME_UNKNOWN in system(GameFacts(strangers=["elvis-parsley"]), reply)
        assert NAME_UNKNOWN not in system(GameFacts(strangers=["third-crow"]), reply)
        assert NAME_UNKNOWN not in system(GameFacts(), reply)


def test_someone_the_cat_has_met_is_greeted_as_known_unless_he_is_disguised() -> None:
    def system(facts: GameFacts) -> str:
        return prepare(ELVIS, Conversation(), None, facts=facts).messages[0]["content"]

    assert MET_BEFORE not in system(GameFacts())
    assert MET_BEFORE in system(GameFacts(talked=["elvis-parsley"]))
    assert MET_BEFORE not in system(
        GameFacts(talked=["elvis-parsley"], wearing=["incognito-glasses"])
    )


def test_the_first_conversation_is_a_first_meeting_until_it_is_over() -> None:
    # Requirement: meeting is something the cat obtains (play-test 2026-12-12: "Hello, Edgar. Nice
    # to see you again." on the first talk). The browser counts a character as talked with from
    # the moment the talk starts, and as met (`met`) only once a talk with it is over.
    def system(facts: GameFacts) -> str:
        return prepare(ELVIS, Conversation(), None, facts=facts).messages[0]["content"]

    first = system(GameFacts(talked=["elvis-parsley"], met=[]))
    assert FIRST_MEETING in first
    assert MET_BEFORE not in first
    again = system(GameFacts(talked=["elvis-parsley"], met=["elvis-parsley"]))
    assert MET_BEFORE in again
    assert FIRST_MEETING not in again
    assert FIRST_MEETING in system(GameFacts())


def test_the_cats_options_hold_only_what_he_knows() -> None:
    # Requirement: his first words to the cop never name The Three Crows, which only the cop
    # knows; he asks where the musicians play (play-test 2026-12-10).
    for reply in (None, "Hi."):
        system = prepare(ELVIS, Conversation(), reply, facts=GameFacts()).messages[0]["content"]
        assert CAT_KNOWS in system
    opening = prepare(ELVIS, Conversation(), None, facts=GameFacts()).messages[0]["content"]
    assert "for what he is trying to do right now" in opening


def test_the_chart_is_told_in_words() -> None:
    # Requirement: characters never misplace anyone on the chart (play-test 2026-12-10).
    from punland_api.facts import Story

    chart = "Charts: #1 Hare Styles, #2 Bark Anthony, #3 Mariah Carrot; the cat is #7"
    facts = GameFacts(story=Story(charts=[chart]))
    system = prepare(ELVIS, Conversation(), "Who's top?", facts=facts).messages[0]["content"]
    assert f"never move anyone up or down): {chart}." in system


def test_a_line_that_gives_a_deals_terms_sets_off_its_reveal() -> None:
    # Requirement: terms said without the tool call still count (play-test 2026-12-10).
    from punland_api.characters import Trigger
    from punland_api.conversation import said_reveal

    reveal = Trigger(
        id="reveal:join",
        condition="the cat has asked",
        line="Whooo? A band? Be loud enough to keep an old owl awake past dawn, mate.",
    )
    said = "Flattered, mate, but you're not loud enough to keep this old owl awake past dawn."
    assert said_reveal(said, (reveal,)) is not None
    assert said_reveal("Hoo, half awake on my night shift, mate.", (reveal,)) is None
    give = Trigger(id="give:join", condition="you agree", line=reveal.line)
    assert said_reveal(said, (give,)) is None


def test_a_reply_always_offers_the_item_a_trigger_takes() -> None:
    # Requirement: the cat can always hand over what a character's trigger waits for (play-test
    # 2026-12-10: Edgar never got the Song Master's song, because no reply showed it).
    from punland_api.characters import character_from
    from punland_api.conversation import SHOW_LINE, Answer, conclude
    from punland_api.facts import PromptPlan, Story, TriggerPlan

    edgar = character_from(
        {
            "name": "Edgar Allan Caw",
            "sheet": "S",
            "canned": "C",
            "triggers": [
                {
                    "id": "heard-own-song",
                    "condition": "the cat has sung you a song of his own",
                    "when": [{"has": "master-song"}],
                    "onFire": [{"effects": []}],
                    "useItem": "master-song",
                }
            ],
        },
        "second-crow",
        "test",
    )
    facts = GameFacts(
        carrying=["map", "master-song"],
        story=Story(carrying=["Map", "The Song Master's song"]),
        plan=PromptPlan(triggers=[TriggerPlan(id="heard-own-song", state="open")]),
    )
    answer = Answer(
        line="Sing it, then.", options=("Here goes.", "It's about a pub.", "Bye. (leave)")
    )
    for reply in (None, "I wrote a song."):
        prompt = prepare(edgar, Conversation(), reply, facts=facts)
        _, outcome = conclude(Conversation(), prompt, answer)
        assert [(o.text, o.show, o.leave) for o in outcome.options] == [
            ("Here goes.", None, False),
            (SHOW_LINE, "The Song Master's song", False),
            ("Bye.", None, True),
        ]
    # Not once the trigger is spent, nor when the model already shows it.
    spent = GameFacts(**{**facts.model_dump(), "spent": ["second-crow/heard-own-song"]})
    _, outcome = conclude(
        Conversation(), prepare(edgar, Conversation(), "Hi.", facts=spent), answer
    )
    assert all(o.show is None for o in outcome.options)
    shown = Answer(line="Well?", options=("Here. (show: The Song Master's song)", "Hm.", "Bye."))
    _, outcome = conclude(Conversation(), prepare(edgar, Conversation(), "Hi.", facts=facts), shown)
    assert [o.show for o in outcome.options].count("The Song Master's song") == 1
