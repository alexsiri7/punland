"""Characters as content data: one JSON file per character in content/characters/<id>.json.

A character's optional `must_say` lists lines it must work into a conversation; one with
`unless_carrying`, an item id from frontend/src/content/items.json, only while the cat
doesn't carry that item, and one with `when`, engine conditions (facts.py), only while they
all hold. Its optional `brief` lists what it knows only while their `when` holds, such as that
the cat's guitar works now. Its optional `player_objective` is what the cat is trying to do, and
its optional `triggers` are what it may set off in a conversation (dialogue spec, "Objectives and
triggers"): each an `id`, a `condition` in plain words the model judges, the engine conditions
(`when`) that must hold for it to be offered, and the `line` it says as it fires. The game runs a
fired trigger's effects itself, after checking it again.
"""

import json
import re
from dataclasses import dataclass
from importlib.resources import files

# The game whose sheets are packaged in content/characters/.
TUNE_STORY = "tune-story"


@dataclass(frozen=True)
class MustSay:
    line: str
    unless_carrying: str | None = None
    when: tuple[dict, ...] = ()


@dataclass(frozen=True)
class Brief:
    """What the character knows while every condition of `when` holds."""

    line: str
    when: tuple[dict, ...] = ()


@dataclass(frozen=True)
class Trigger:
    id: str
    condition: str
    when: tuple[dict, ...] = ()
    line: str | None = None


@dataclass(frozen=True)
class Character:
    id: str
    name: str
    sheet: str
    canned: str
    goal: str | None
    must_say: tuple[MustSay, ...] = ()
    brief: tuple[Brief, ...] = ()
    player_objective: str | None = None
    triggers: tuple[Trigger, ...] = ()


def _text(data: dict, key: str, source: str) -> str:
    value = data.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{source}: {key!r} must be a non-empty string")
    return value


def _when(entry: dict, source: str) -> tuple[dict, ...]:
    when = entry.get("when", [])
    if not isinstance(when, list) or not all(isinstance(c, dict) and len(c) > 0 for c in when):
        raise ValueError(f"{source}: 'when' must be a list of conditions")
    return tuple(when)


def _brief(data: dict, source: str) -> tuple[Brief, ...]:
    entries = data.get("brief", [])
    if not isinstance(entries, list) or not all(isinstance(e, dict) for e in entries):
        raise ValueError(f"{source}: 'brief' must be a list of objects")
    return tuple(Brief(line=_text(e, "line", source), when=_when(e, source)) for e in entries)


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
            when=_when(entry, source),
        )
        for entry in entries
    )


TRIGGER_ID = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


def _triggers(data: dict, source: str) -> tuple[Trigger, ...]:
    entries = data.get("triggers", [])
    if not isinstance(entries, list) or not all(isinstance(e, dict) for e in entries):
        raise ValueError(f"{source}: 'triggers' must be a list of objects")
    triggers = []
    for entry in entries:
        trigger_id = _text(entry, "id", source)
        if not TRIGGER_ID.match(trigger_id) or any(t.id == trigger_id for t in triggers):
            raise ValueError(
                f"{source}: trigger id {trigger_id!r} must be unique letters, digits, - or _"
            )
        triggers.append(
            Trigger(
                id=trigger_id,
                condition=_text(entry, "condition", source),
                when=_when(entry, source),
                line=_text(entry, "line", source) if "line" in entry else None,
            )
        )
    return tuple(triggers)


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
        brief=_brief(data, source),
        player_objective=(
            _text(data, "player_objective", source) if "player_objective" in data else None
        ),
        triggers=_triggers(data, source),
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
