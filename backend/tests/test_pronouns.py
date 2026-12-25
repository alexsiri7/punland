"""Characters' pronouns (schema 1.87): a chat is told how to refer to everyone it mentions.

Requirement (dialogue spec, "Everyone's pronouns"): every character's chat is told the pronouns of
each other character its prompt mentions, so it never guesses someone's gender (owner 2026-12-13:
a chat called Nina the bartender "he").
"""

import pytest

from punland_api.characters import (
    Character,
    attach_people,
    character_from,
    load_characters,
    people_from_content,
)
from punland_api.conversation import Conversation, prepare, pronouns_brief
from punland_api.facts import GameFacts

CONTENT = {
    "characters": [
        {"id": "bartender", "name": "Nina", "pronouns": "she"},
        {"id": "song-master", "name": "Song Master", "pronouns": "he"},
        {"id": "crowd", "name": "The crowd", "pronouns": "they"},
        {"id": "mayor", "name": "The Mayor"},
    ]
}


def sheet(char_id: str, name: str, text: str, **more: object) -> Character:
    return character_from({"name": name, "sheet": text, "canned": "Hm.", **more}, char_id, "t")


def system_prompt(character: Character, reply: str | None = None) -> str:
    prompt = prepare(character, Conversation(), reply)
    return prompt.messages[0]["content"]


def test_a_chat_that_mentions_the_bartender_is_told_she_is_she() -> None:
    cop = sheet("cop", "Beet cop", "You are the cop. The bartender pours you a pint at night.")
    cast = attach_people({"cop": cop}, people_from_content(CONTENT, "characters.json"))
    told = system_prompt(cast["cop"])
    assert "Nina (the bartender): she/her" in told
    assert "never guess anyone's gender" in told
    # Nobody the prompt doesn't mention, and a character without pronouns, is left out.
    assert "Song Master" not in told
    assert "Mayor" not in told


def test_someone_the_cat_mentions_is_told_too() -> None:
    cop = sheet("cop", "Beet cop", "You are the cop.")
    cast = attach_people({"cop": cop}, people_from_content(CONTENT, "characters.json"))
    assert "Song Master: he/him" in system_prompt(cast["cop"], "Have you seen the song master?")
    assert pronouns_brief(cast["cop"], "nothing about anyone") is None


def test_the_character_itself_is_not_listed() -> None:
    nina = sheet("bartender", "Nina", "You are the bartender. Nina is your name.")
    cast = attach_people({"bartender": nina}, people_from_content(CONTENT, "characters.json"))
    assert pronouns_brief(cast["bartender"], "Nina the bartender") is None


def test_a_sheets_own_pronouns_count_without_characters_json() -> None:
    nina = sheet("bartender", "Nina", "You are the bartender.", pronouns="she")
    cop = sheet("cop", "Beet cop", "You drink at Nina's bar.")
    cast = attach_people({"bartender": nina, "cop": cop}, ())
    assert "Nina (the bartender): she/her" in system_prompt(cast["cop"])


def test_pronouns_other_than_he_she_they_are_refused() -> None:
    with pytest.raises(ValueError, match="pronouns"):
        people_from_content({"characters": [{"id": "x", "name": "X", "pronouns": "it"}]}, "c")
    with pytest.raises(ValueError, match="pronouns"):
        sheet("x", "X", "You are X.", pronouns="female")


def test_every_packaged_sheet_has_pronouns() -> None:
    characters = load_characters()
    missing = sorted(c.id for c in characters.values() if c.pronouns is None)
    assert missing == []
    assert characters["bartender"].pronouns == "she"


def test_someone_named_only_in_the_line_leading_in_has_pronouns() -> None:
    nina = sheet("bartender", "Nina", "You are the bartender.", pronouns="she")
    cop = sheet("cop", "Beet cop", "You walk the beat.")
    cast = attach_people({"bartender": nina, "cop": cop}, ())
    prompt = prepare(cast["cop"], Conversation(), None, said="Have you met Nina?")
    assert "Nina (the bartender): she/her" in prompt.messages[0]["content"]


def test_strangers_do_not_leak_their_secret_name_in_pronouns_brief() -> None:
    chef = sheet("chef", "Gordon Ram-sey", "You are the chef. Ask the bartender for milk.")
    cast = attach_people({"chef": chef}, people_from_content(CONTENT, "characters.json"))
    facts = GameFacts(strangers=["bartender"])
    prompt = prepare(cast["chef"], Conversation(), None, facts=facts)
    told = prompt.messages[0]["content"]
    assert "the bartender: she/her" in told
    assert "Nina" not in told


def test_greeting_marked_leave_does_not_end_conversation() -> None:
    from punland_api.conversation import OptionSpec, option_from_spec, option_of

    assert option_of("Hello, Sheryl Caw. (leave)").leave is False
    assert (
        option_from_spec(
            "Hi, I'm a cat from Literal Village aiming to be a star.",
            OptionSpec(kind="leave"),
        ).leave
        is False
    )
    assert option_of("Hi, nice meeting you — I'll be back later! (leave)").leave is True
