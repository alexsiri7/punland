"""Characters as content data: one JSON file per character in content/characters/<id>.json.

A character's optional `must_say` lists lines it must work into a conversation; one with
`unless_carrying`, an item id from frontend/src/content/items.json, only while the cat
doesn't carry that item.
"""

import json
from dataclasses import dataclass
from importlib.resources import files

# The game whose sheets are packaged in content/characters/.
TUNE_STORY = "tune-story"


@dataclass(frozen=True)
class MustSay:
    line: str
    unless_carrying: str | None = None


@dataclass(frozen=True)
class Character:
    id: str
    name: str
    sheet: str
    canned: str
    goal: str | None
    must_say: tuple[MustSay, ...] = ()


def _text(data: dict, key: str, source: str) -> str:
    value = data.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{source}: {key!r} must be a non-empty string")
    return value


def _must_say(data: dict, source: str) -> tuple[MustSay, ...]:
    entries = data.get("must_say", [])
    if not isinstance(entries, list) or not all(isinstance(e, dict) for e in entries):
        raise ValueError(f"{source}: 'must_say' must be a list of objects")
    return tuple(
        MustSay(
            line=_text(entry, "line", source),
            unless_carrying=(
                _text(entry, "unless_carrying", source) if "unless_carrying" in entry else None
            ),
        )
        for entry in entries
    )


def character_from(data: dict, character_id: str, source: str) -> Character:
    """The character a sheet's JSON describes; ValueError if it isn't a valid sheet."""
    if not isinstance(data, dict):
        raise ValueError(f"{source}: must be a JSON object")
    return Character(
        id=character_id,
        name=_text(data, "name", source),
        sheet=_text(data, "sheet", source),
        canned=_text(data, "canned", source),
        goal=_text(data, "goal", source) if "goal" in data else None,
        must_say=_must_say(data, source),
    )


def load_characters() -> dict[str, Character]:
    """Tune Story's sheets, packaged with the backend; other games' come from bundles.py."""
    characters = {}
    for entry in (files("punland_api") / "content" / "characters").iterdir():
        if not entry.name.endswith(".json"):
            continue
        data = json.loads(entry.read_text(encoding="utf-8"))
        character_id = entry.name.removesuffix(".json")
        characters[character_id] = character_from(data, character_id, entry.name)
    return characters
