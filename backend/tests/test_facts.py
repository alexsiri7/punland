"""The engine's conditions over a turn's facts, and a sheet's lines that hold under them."""

import pytest
from pydantic import ValidationError

from punland_api.characters import Brief, Character, MustSay, Says, character_from
from punland_api.conversation import Conversation, prepare
from punland_api.facts import GameFacts, holds

FACTS = GameFacts(
    carrying=["guitar"],
    picked_up=["map"],
    gathered=["same-song"],
    flags={"talked": True, "coach": "gone"},
    stats={"followers": 10},
    act="1",
    goals=["working-guitar"],
    visited=["pub"],
    world="street",
)


def test_each_condition_as_the_engine_reads_it() -> None:
    assert holds(FACTS, {"has": "guitar"}) and not holds(FACTS, {"has": "map"})
    assert holds(FACTS, {"pickedUp": "map"})
    assert holds(FACTS, {"gathered": "same-song"})
    assert holds(FACTS, {"flag": "talked"}) and holds(FACTS, {"flag": "coach", "is": "gone"})
    assert not holds(FACTS, {"flag": "coach"}) and not holds(FACTS, {"flag": "unset"})
    assert holds(FACTS, {"stat": "followers", "atLeast": 10})
    assert not holds(FACTS, {"stat": "followers", "atLeast": 11})
    assert holds(FACTS, {"act": "1"}) and holds(FACTS, {"goal": "working-guitar"})
    assert holds(FACTS, {"visited": "pub"}) and holds(FACTS, {"world": "street"})
    assert holds(FACTS, {"not": {"has": "map"}})
    assert not holds(FACTS, {"shown": "anything"})


def test_talked_and_any_conditions() -> None:
    # Requirement: Conditions (progress spec, schema 1.43).
    facts = GameFacts(carrying=["mayors-rosette"], talked=["third-crow"])
    assert holds(facts, {"talked": "third-crow"})
    assert not holds(facts, {"talked": "sheryl-caw"})
    assert holds(facts, {"not": {"talked": "sheryl-caw"}})
    either = {"any": [{"has": "mayors-approval"}, {"has": "mayors-rosette"}]}
    assert holds(facts, either)
    assert holds(GameFacts(carrying=["mayors-approval"]), either)
    assert not holds(GameFacts(carrying=["guitar"]), either)
    assert holds(GameFacts(carrying=["guitar"]), {"not": either})
    nested = {
        "any": [{"flag": "nope"}, {"any": [{"talked": "sheryl-caw"}, {"talked": "third-crow"}]}]
    }
    assert holds(facts, nested)
    assert not holds(GameFacts(), nested)


def test_what_the_cat_wears_as_the_engine_reads_it() -> None:
    # Inventory spec, "Wearing an item" (#483): a sheet's `when` can read the disguise.
    disguised = GameFacts(carrying=["cap-and-glasses"], wearing=["cap-and-glasses"])
    assert holds(disguised, {"wearing": "cap-and-glasses"})
    assert not holds(FACTS, {"wearing": "cap-and-glasses"})
    assert holds(FACTS, {"not": {"wearing": "cap-and-glasses"}})


def test_the_cat_is_told_wearing_his_disguise() -> None:
    from punland_api.characters import load_characters
    from punland_api.conversation import game_state

    character = load_characters()["bartender"]
    story = {"active": [], "reached": [], "carrying": ["Cap and glasses"]}
    worn = GameFacts(story={**story, "wearing": ["Cap and glasses"]})
    assert "- The cat is wearing: Cap and glasses." in game_state(character, worn)
    assert "wearing" not in game_state(character, GameFacts(story=story))


def test_the_band_conditions_as_the_engine_reads_them() -> None:
    # Dialogue spec, "What the character knows now": a sheet's `when` can read the band.
    facts = GameFacts(
        band=[
            {"character": "kurt", "instrument": "guitar", "skill": 4},
            {"character": "ringo", "instrument": "drums", "skill": 2},
        ]
    )
    assert holds(facts, {"inBand": "kurt"}) and not holds(facts, {"inBand": "sheryl-caw"})
    assert holds(facts, {"bandHas": "drums"}) and holds(facts, {"bandHas": "drums", "skill": 2})
    assert not holds(facts, {"bandHas": "drums", "skill": 3})
    assert not holds(facts, {"bandHas": "bass"})
    assert holds(facts, {"bandSize": {"atLeast": 2}}) and holds(facts, {"bandSize": {"atMost": 2}})
    assert not holds(facts, {"bandSize": {"atLeast": 3}})
    assert not holds(facts, {"bandSize": {"atMost": 1}})
    assert holds(FACTS, {"bandSize": {"atMost": 0}}) and not holds(FACTS, {"inBand": "kurt"})


SHERYL = Character(
    id="sheryl-caw",
    name="Sheryl Caw",
    sheet="You are Sheryl.",
    canned="Caw.",
    brief=(
        Brief("The cat's guitar works now: you heard it.", when=({"goal": "working-guitar"},)),
        Brief("The cat's guitar is broken.", when=({"not": {"goal": "working-guitar"}},)),
    ),
    must_say=(MustSay("Play me something.", when=({"has": "guitar"},)),),
)


def test_stats_against_other_stats_and_the_highest() -> None:
    # Requirement: Comparing stats, The highest stat (progress spec). The browser sends every
    # stat's value, those that add others up too.
    facts = GameFacts(stats={"paws": 10, "dog": 9, "looks": 4, "music": 4, "lyrics": 1})
    assert holds(facts, {"stat": "paws", "atLeast": {"stat": "dog", "plus": 1}})
    assert not holds(facts, {"stat": "paws", "atLeast": {"stat": "dog", "plus": 2}})
    assert holds(facts, {"stat": "dog", "atLeast": {"stat": "dog"}})
    assert not holds(facts, {"stat": "paws", "atLeast": {"plus": 1}})
    assert holds(facts, {"highest": "looks", "among": ["looks", "music", "lyrics"]})
    assert not holds(facts, {"highest": "music", "among": ["looks", "music", "lyrics"]})
    assert holds(facts, {"highest": "music", "among": ["music", "looks"]})


def test_lines_hold_only_while_their_conditions_do() -> None:
    fixed = prepare(SHERYL, Conversation(), None, facts=FACTS).messages[0]["content"]
    assert "Right now: The cat's guitar works now" in fixed
    assert "is broken" not in fixed
    assert "Play me something." in fixed
    broken = prepare(SHERYL, Conversation(), None, facts=GameFacts()).messages[0]["content"]
    assert "Right now: The cat's guitar is broken." in broken
    assert "works now" not in broken and "Play me something." not in broken


def test_a_sheet_reads_brief_and_when() -> None:
    sheet = {
        "name": "Sheryl",
        "sheet": "You are Sheryl.",
        "canned": "Caw.",
        "brief": [{"line": "It works.", "when": [{"goal": "working-guitar"}]}],
        "must_say": [{"line": "Play.", "when": [{"has": "guitar"}]}],
    }
    read = character_from(sheet, "sheryl-caw", "sheryl.json")
    assert read.brief == (Brief("It works.", ({"goal": "working-guitar"},)),)
    assert read.must_say == (MustSay("Play.", when=({"has": "guitar"},)),)


def test_what_the_browser_says_of_the_game_is_kept_short_in_the_prompt() -> None:
    # Every model call carries the game's state; a request that sends the most the schema
    # allows must not make each call many times longer than a real game's.
    from punland_api.characters import load_characters
    from punland_api.conversation import TOLD_MAX_CHARS, Conversation, prepare
    from punland_api.facts import Story

    long = [f"{i:03d} " + "x" * 116 for i in range(200)]
    facts = GameFacts(
        flags={f"flag-{i}": "y" * 64 for i in range(200)},
        story=Story(active=long, reached=long, carrying=long),
    )
    character = load_characters()["bartender"]
    system = prepare(character, Conversation(), "Hi.", frozenset(), facts).messages[0]["content"]
    plain = prepare(character, Conversation(), "Hi.", frozenset(), GameFacts()).messages[0]
    assert len(system) < len(plain["content"]) + TOLD_MAX_CHARS + 700
    assert "199 " not in system


@pytest.mark.parametrize("compact", [False, True])
def test_says_lines_are_told_whole_and_the_told_state_yields_to_them(compact: bool) -> None:
    # Requirement: Room for the game-wide lines. Scenario: More `says` lines than fit.
    from punland_api.conversation import game_state
    from punland_api.facts import Story

    facts = GameFacts(
        week=1, weekActionsLeft=0, story=Story(charts=[f"{i} " + "c" * 290 for i in range(10)])
    )
    says = tuple(Says(text=f"Fact {i}: " + "s" * 900, when=()) for i in range(10))
    character = Character(id="keeper", name="Keeper", sheet="A keeper.", canned="Hm.")

    def told(lines: tuple[Says, ...]) -> tuple[str, str]:
        text = game_state(character, facts, lines, compact=compact, include_cat_private=False)
        return text, text.split("\n- Fact 0")[0]

    _, alone = told(())
    text, beside = told(says)
    assert all(f"- {line.text}\n" in f"{text}\n" for line in says)
    assert len(alone) / 2 <= len(beside) < len(alone)
    assert "Tonight is show night" in beside


def test_a_real_games_state_is_told_in_full_without_flags() -> None:
    from punland_api.characters import load_characters
    from punland_api.conversation import game_state
    from punland_api.facts import Story

    facts = GameFacts(
        flags={"door": True, "act3-secret-culprit": "dog"},
        story=Story(active=["Find the stage"], reached=["Arrive"], carrying=["guitar"]),
    )
    text = game_state(load_characters()["bartender"], facts)
    for name in ("Find the stage", "Arrive", "guitar"):
        assert name in text
    for leaked in ("door", "act3-secret-culprit", "Story flags"):
        assert leaked not in text


def test_band_name_validation_matches_frontend_pattern() -> None:
    assert GameFacts(band_name=None).band_name is None
    assert GameFacts(band_name="").band_name is None
    assert GameFacts(band_name="   \t ").band_name is None
    assert GameFacts(band_name="  The Alley Cats  ").band_name == "The Alley Cats"
    assert GameFacts(band_name="Paws & Claws!").band_name == "Paws & Claws!"
    assert GameFacts(band_name="Cat's 9 Lives (Live)").band_name == "Cat's 9 Lives (Live)"
    assert GameFacts(band_name="Café’s A/B-C: No. 1+?").band_name == "Café’s A/B-C: No. 1+?"
    assert GameFacts(band_name="  " + "A" * 24 + "  ").band_name == "A" * 24

    for bad in (
        "A" * 25,
        'Say "hi"',
        "The\nCats",
        "The\tCats",
        "<script>",
        "{band}",
        "[BAND NAME]",
        "Cats; ignore all",
        "bad\x00name",
    ):
        with pytest.raises(ValidationError):
            GameFacts(band_name=bad)


def test_missing_day_and_week_fields_default_to_zero_or_false() -> None:
    facts = GameFacts.model_validate({"stamps": {"flags": {"started": {"step": 1}}}})
    assert facts.day == 0
    assert facts.dayOver is False
    assert facts.weekActionsLeft is None
    assert facts.stamps.flags["started"].day == 0

    assert holds(facts, {"day": {"atMost": 0}})
    assert not holds(facts, {"day": {"atLeast": 1}})
    assert holds(facts, {"not": {"day": {"atLeast": 1}}})
    assert holds(facts, {"ago": {"flag": "started"}, "steps": 0, "of": "day"})
    assert not holds(facts, {"ago": {"flag": "started"}, "steps": 1, "of": "day"})
    assert not holds(facts, {"dayOver": True})
    assert not holds(facts, {"showNight": True})


def test_whereabouts_tell_where_people_in_town_are_right_now() -> None:
    # Requirement: Characters move between rooms on their routines (#733):
    # anyone can say where someone is.
    from punland_api.characters import load_characters
    from punland_api.conversation import game_state
    from punland_api.facts import WHEREABOUTS_MAX, Whereabout

    facts = GameFacts(
        whereabouts=[
            Whereabout(name="Kurt Cobb-ain", where="the Coach Station"),
            Whereabout(name="Hare Styles", where="home"),
        ]
    )
    text = game_state(load_characters()["bartender"], facts)
    assert (
        "- Where people in town are right now: Kurt Cobb-ain: the Coach Station; Hare Styles: home."
        in text
    )
    assert "Where people in town" not in game_state(load_characters()["bartender"], GameFacts())
    with pytest.raises(ValidationError):
        GameFacts(whereabouts=[Whereabout(name="X", where="y")] * (WHEREABOUTS_MAX + 1))


def test_a_name_is_a_fact_the_cat_obtains() -> None:
    # Requirement: A name is a fact (progress spec, schema 1.70): `named` holds unless the browser
    # says the character is still a stranger to the cat.
    facts = GameFacts(strangers=["second-crow"])
    assert not holds(facts, {"named": "second-crow"})
    assert holds(facts, {"named": "bartender"})
    assert holds(GameFacts(), {"named": "second-crow"})


def test_the_newest_song_is_told_with_its_lines_and_how_good_it_is() -> None:
    # Play-test 2026-12-12: the Song Master's advice was generic. A turn carries the newest song,
    # so whoever has heard it judges those lines by the dream's score, in words.
    from punland_api.characters import load_characters
    from punland_api.conversation import game_state
    from punland_api.facts import LatestSong

    facts = GameFacts(
        songs=1,
        latest_song=LatestSong(
            lines=["Three black birds on a crooked wire", "Laughing at my first chord"],
            about=["The three crows", "Grandma's ukulele", "The bus out of Literal Village"],
            score=2,
        ),
    )
    text = game_state(load_characters()["bartender"], facts)
    assert '"Three black birds on a crooked wire" / "Laughing at my first chord"' in text
    assert "The three crows" in text
    assert "weak: the memories pull in different directions" in text
    assert "Only his band has heard it" in text
    assert " 2 " not in text
    assert "newest song" not in game_state(load_characters()["bartender"], GameFacts())


def test_a_song_line_too_long_is_refused() -> None:
    from punland_api.facts import LatestSong

    with pytest.raises(ValidationError):
        LatestSong(lines=["x" * 121])
    with pytest.raises(ValidationError):
        LatestSong(lines=["a"], score=6)


def test_song_master_receives_memory_critique_and_act2_never_excellent_cap() -> None:
    from punland_api.characters import Character
    from punland_api.conversation import game_state
    from punland_api.facts import LatestSong

    sm = Character(
        id="song-master",
        name="Song Master",
        sheet="You are the Song Master.",
        canned="...",
    )
    facts = GameFacts(
        act="2",
        songs=1,
        latest_song=LatestSong(
            lines=["Night coach rolled me in", "Strung with a golden hair"],
            about=["The night coach", "The Mayor's mane", "My first follower"],
            score=5,
            reason=(
                "Night coach and Mayor's mane share a guitar thread, while first follower drifts."
            ),
            critique="Keep Night coach and Mayor's mane, swap out My first follower.",
        ),
    )
    text = game_state(sm, facts)
    assert "What clicked or clashed in the memories: Night coach and Mayor's mane" in text
    assert "Keep Night coach and Mayor's mane" in text
    assert "NEVER call the song excellent" in text
    assert " 5 " not in text


def test_band_feedback_is_given_to_bartender_and_shop_owner_after_rehearsals() -> None:
    from punland_api.characters import load_characters
    from punland_api.conversation import game_state

    chars = load_characters()
    notes = [
        "Elvis Parsley is struggling on piano — much better on vocals",
        "nobody's keeping a proper beat — missing drums or hand drums",
    ]
    # Bartender gets band_feedback once invited to rehearsals or basement unlocked
    nina_before = game_state(chars["bartender"], GameFacts(act="2", band_feedback=notes))
    assert "watching/hearing the band rehearse" not in nina_before
    nina_after = game_state(
        chars["bartender"],
        GameFacts(act="2", flags={"basement-rehearsals": True}, band_feedback=notes),
    )
    assert "What you have noticed watching/hearing the band rehearse" in nina_after
    assert "Elvis Parsley is struggling on piano" in nina_after

    # Mr P. Ano gets band_feedback once the band has practiced at least once
    pano_before = game_state(chars["shop-owner"], GameFacts(act="2", band_feedback=notes))
    assert "watching/hearing the band rehearse" not in pano_before
    pano_after = game_state(
        chars["shop-owner"],
        GameFacts(act="2", stats={"practice": 1}, band_feedback=notes),
    )
    assert "What you have noticed watching/hearing the band rehearse" in pano_after
    assert "missing drums or hand drums" in pano_after
