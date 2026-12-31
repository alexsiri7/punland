"""Characters as content data: one JSON file per character in content/characters/<id>.json.

A character's optional `must_say` lists lines it must work into a conversation; one with
`unless_carrying`, an item id from frontend/src/content/items.json, only while the cat
doesn't carry that item, and one with `when`, engine conditions (facts.py), only while they
all hold. Its optional `brief` lists what it knows only while their `when` holds, such as that
the cat's guitar works now. Its optional `player_objective` is what the cat is trying to do, and
its optional `triggers` are what it may set off in a conversation (dialogue spec, "Objectives and
triggers"): each an `id`, a `condition` in plain words the model judges, the engine conditions
(`when`) that must hold for it to be offered, optional `notYet` entries (`{when?, text}`) told
while `when` fails so the character refuses in character instead of promising what the game won't
do, and the `line` it says as it fires. The game runs a fired trigger's effects itself, after
checking it again.

The NPC model (docs/CONVERSATIONS.md, "The NPC model"): its optional `goals` are what the
character wants for itself, each while its `when` holds; its optional `knowledge` lists the
knowledge items it can give, each with the question ids it `answers`, the `fact` it may say, the
`line` said for it and `own` when it is the character's own rather than common knowledge; and its
optional `questions` are every question of the game by id with its words, so the browser names
questions only by id.
"""

import json
import logging
import re
from collections.abc import Callable
from dataclasses import dataclass, replace
from importlib.resources import files

from .facts import check_condition

log = logging.getLogger(__name__)

# The game whose sheets are packaged in content/characters/.
TUNE_STORY = "tune-story"


@dataclass(frozen=True)
class MustSay:
    line: str
    unless_carrying: str | None = None
    when: tuple[dict, ...] = ()


@dataclass(frozen=True)
class SheetPart:
    """An act-aware part of a character's sheet (`situation`, `knowsText`, `mustNotReveal`),
    included in the prompt only while every condition of `when` holds (#532)."""

    text: str
    when: tuple[dict, ...] = ()


@dataclass(frozen=True)
class Brief:
    """What the character knows while every condition of `when` holds."""

    line: str
    when: tuple[dict, ...] = ()


@dataclass(frozen=True)
class Says:
    """A game-wide fact of the world told to every character while `when` holds."""

    text: str
    when: tuple[dict, ...] = ()


@dataclass(frozen=True)
class NotYet:
    """Why a trigger or deal can't fire yet, told to the character while its own `when` holds."""

    text: str
    when: tuple[dict, ...] = ()


@dataclass(frozen=True)
class Trigger:
    id: str
    condition: str
    when: tuple[dict, ...] = ()
    line: str | None = None
    not_yet: tuple[NotYet, ...] = ()
    use_item: str | None = None
    # Allowed choices (e.g. instrument ids) for a deal with `choose: { from: 'plays' }`.
    choices: tuple[str, ...] = ()


@dataclass(frozen=True)
class HintStep:
    """One step in a goal's or deal's hint ladder (dialogue spec, 'Hints', schema 1.55, #553)."""

    text: str
    after_steps: int | None = None
    after_asks: int | None = None


@dataclass(frozen=True)
class HintLadder:
    """A goal's or deal's hint ladder, read from content/acts.json or content/characters.json."""

    id: str
    name: str
    steps: tuple[HintStep, ...]
    act: str | None = None
    deal_owner: str | None = None
    deal_id: str | None = None
    reaches: str | None = None


@dataclass(frozen=True)
class Deal:
    """A deal's texts and `notYet` gates, read from `content/characters.json` (or a sheet)."""

    id: str
    asks: str
    line: str
    reveal_line: str | None = None
    not_yet: tuple[NotYet, ...] = ()
    done: str | None = None
    choices: tuple[str, ...] = ()
    show: tuple[str, ...] = ()
    reaches: str | None = None
    hints: tuple[HintStep, ...] = ()


@dataclass(frozen=True)
class Goal:
    """What the character wants for itself while every condition of `when` holds."""

    line: str
    when: tuple[dict, ...] = ()


@dataclass(frozen=True)
class Knowledge:
    """An answer the character can give: the questions it answers, what it may say, its line."""

    id: str
    answers: tuple[str, ...]
    fact: str
    line: str
    # The character's own (in its `knows`), not only common knowledge it can give.
    own: bool = False
    # Parsed from Annie exports for schema validation only (schema 1.53, #532); the engine applies
    # common-knowledge act limits from content/knowledge.json and sends eligible ids in
    # plan.answers and plan.told.
    acts: tuple[str, ...] = ()
    # Spread knowledge (schema 1.58): the character gives it only in a game that made it a holder
    # (the turn's `holds`), and may name a holder instead (`refers`).
    spread: bool = False


# A character's pronouns in content/characters.json (schema 1.87), as the model is told them.
PRONOUNS = {"he": "he/him", "she": "she/her", "they": "they/them"}


@dataclass(frozen=True)
class Person:
    """Someone in the game, as other characters' prompts name them: how to refer to them.

    `words` are what marks them as mentioned in a prompt: the name, the first name and the id in
    words (the bartender's sheets say "the bartender", not "Nina")."""

    id: str
    name: str
    pronouns: str | None = None
    words: tuple[str, ...] = ()
    # Visible appearance shown before the cat learns their name (e.g. "Gloomy crow in a scarf").
    appearance: str | None = None


@dataclass(frozen=True)
class Character:
    id: str
    name: str
    sheet: str
    canned: str
    must_say: tuple[MustSay, ...] = ()
    brief: tuple[Brief, ...] = ()
    player_objective: str | None = None
    triggers: tuple[Trigger, ...] = ()
    deals: tuple[Deal, ...] = ()
    goals: tuple[Goal, ...] = ()
    knowledge: tuple[Knowledge, ...] = ()
    # Every question of the game, by id: its words.
    questions: dict[str, str] | None = None
    # Act-aware sheet parts (schema 1.53, #532), included while their `when` holds.
    situation: tuple[SheetPart, ...] = ()
    knows_text: tuple[SheetPart, ...] = ()
    must_not_reveal: tuple[SheetPart, ...] = ()
    # Whether this character gives hints from open goals'/deals' hint ladders (schema 1.55, #553).
    gives_hints: bool = False
    # The cast's pronouns (schema 1.87), every character of the game, read from
    # content/characters.json: told for whoever the prompt mentions, so nobody is misgendered.
    people: tuple[Person, ...] = ()
    # Its own pronouns, from its sheet (schema 1.87), for when content/characters.json isn't there.
    pronouns: str | None = None
    # Visible non-spoiler appearance label shown on screen (from `stranger` in characters.json).
    appearance: str | None = None
    # The protagonist's name (content/characters.json's `protagonist`), for the cat introducing
    # himself on a first meeting.
    protagonist: str | None = None


def _text(data: dict, key: str, source: str) -> str:
    value = data.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{source}: {key!r} must be a non-empty string")
    return value


def _when(entry: dict, source: str) -> tuple[dict, ...]:
    when = entry.get("when", [])
    if not isinstance(when, list):
        raise ValueError(f"{source}: 'when' must be a list of conditions")
    for condition in when:
        try:
            check_condition(condition)
        except ValueError as exc:
            raise ValueError(f"{source}: invalid condition in 'when': {exc}") from exc
    return tuple(when)


def _sheet_parts(data: dict, key: str, source: str) -> tuple[SheetPart, ...]:
    entries = data.get(key, [])
    if not isinstance(entries, list) or not all(isinstance(e, dict) for e in entries):
        raise ValueError(f"{source}: {key!r} must be a list of objects")
    return tuple(SheetPart(text=_text(e, "text", source), when=_when(e, source)) for e in entries)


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


def _not_yet(entry: dict, source: str) -> tuple[NotYet, ...]:
    entries = entry.get("notYet", [])
    if not isinstance(entries, list) or not all(isinstance(e, dict) for e in entries):
        raise ValueError(f"{source}: 'notYet' must be a list of objects")
    return tuple(NotYet(text=_text(e, "text", source), when=_when(e, source)) for e in entries)


def _nonneg_int(data: dict, key: str, source: str) -> int:
    value = data.get(key)
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"{source}: {key!r} must be a non-negative integer")
    return value


def _hints(
    entry: dict, source: str, sub: Callable[[str], str] | None = None
) -> tuple[HintStep, ...]:
    entries = entry.get("hints", [])
    if not isinstance(entries, list) or not all(isinstance(e, dict) for e in entries):
        raise ValueError(f"{source}: 'hints' must be a list of objects")
    steps: list[HintStep] = []
    for item in entries:
        after = item.get("after")
        if not isinstance(after, dict):
            raise ValueError(f"{source}: hint 'after' must be an object")
        extra = [k for k in after if k not in ("steps", "asks")]
        if extra:
            raise ValueError(f"{source}: unknown hint 'after' field(s): {', '.join(sorted(extra))}")
        if "steps" not in after and "asks" not in after:
            raise ValueError(f"{source}: hint 'after' must give 'steps', 'asks' or both")
        after_steps = _nonneg_int(after, "steps", source) if "steps" in after else None
        after_asks = _nonneg_int(after, "asks", source) if "asks" in after else None
        raw_text = _text(item, "text", source)
        text = sub(raw_text) if sub is not None else raw_text
        steps.append(HintStep(text=text, after_steps=after_steps, after_asks=after_asks))
    return tuple(steps)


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
                not_yet=_not_yet(entry, source),
                use_item=_text(entry, "useItem", source) if "useItem" in entry else None,
            )
        )
    return tuple(triggers)


def _goals(data: dict, source: str) -> tuple[Goal, ...]:
    entries = data.get("goals", [])
    if not isinstance(entries, list) or not all(isinstance(e, dict) for e in entries):
        raise ValueError(f"{source}: 'goals' must be a list of objects")
    return tuple(Goal(line=_text(e, "line", source), when=_when(e, source)) for e in entries)


def _ids(entry: dict, key: str, source: str) -> tuple[str, ...]:
    value = entry.get(key)
    if not isinstance(value, list) or not all(
        isinstance(v, str) and TRIGGER_ID.match(v) for v in value
    ):
        raise ValueError(f"{source}: {key!r} must be a list of ids")
    return tuple(value)


def _knowledge(data: dict, source: str) -> tuple[Knowledge, ...]:
    entries = data.get("knowledge", [])
    if not isinstance(entries, list) or not all(isinstance(e, dict) for e in entries):
        raise ValueError(f"{source}: 'knowledge' must be a list of objects")
    items = []
    for entry in entries:
        knowledge_id = _text(entry, "id", source)
        if not TRIGGER_ID.match(knowledge_id) or any(k.id == knowledge_id for k in items):
            raise ValueError(f"{source}: knowledge id {knowledge_id!r} must be a unique id")
        acts = _ids(entry, "acts", source) if "acts" in entry else ()
        items.append(
            Knowledge(
                id=knowledge_id,
                answers=_ids(entry, "answers", source),
                fact=_text(entry, "fact", source),
                line=_text(entry, "line", source),
                own=entry.get("own") is True,
                acts=acts,
                spread=entry.get("spread") is True,
            )
        )
    return tuple(items)


def _questions(data: dict, source: str) -> dict[str, str] | None:
    entries = data.get("questions")
    if entries is None:
        return None
    if not isinstance(entries, list) or not all(isinstance(e, dict) for e in entries):
        raise ValueError(f"{source}: 'questions' must be a list of objects")
    return {_text(e, "id", source): _text(e, "text", source) for e in entries}


def _deals(data: dict, source: str, trigger_ids: frozenset[str]) -> tuple[Deal, ...]:
    entries = data.get("deals", [])
    if not isinstance(entries, list) or not all(isinstance(e, dict) for e in entries):
        raise ValueError(f"{source}: 'deals' must be a list of objects")
    deals: list[Deal] = []
    for entry in entries:
        deal_id = _text(entry, "id", source)
        if not TRIGGER_ID.match(deal_id) or any(d.id == deal_id for d in deals):
            raise ValueError(
                f"{source}: deal id {deal_id!r} must be unique letters, digits, - or _"
            )
        if deal_id in trigger_ids:
            raise ValueError(f"{source}: deal id {deal_id!r} collides with a trigger id")
        if "not_yet" in entry:
            raise ValueError(
                f"{source}: deal {deal_id!r} must use 'notYet' ([{{when?, text}}]), not 'not_yet'"
            )
        choices = _ids(entry, "choices", source) if "choices" in entry else ()
        show = _ids(entry, "show", source) if "show" in entry else ()
        reveal = entry.get("reveal")
        reveal_line: str | None = None
        if isinstance(reveal, dict) and "line" in reveal:
            reveal_line = _text(reveal, "line", source)
        elif "reveal_line" in entry:
            reveal_line = _text(entry, "reveal_line", source)
        gives = entry.get("gives")
        line = (
            _text(gives, "line", source)
            if isinstance(gives, dict)
            else _text(entry, "line", source)
        )
        deals.append(
            Deal(
                id=deal_id,
                asks=_text(entry, "asks", source),
                line=line,
                reveal_line=reveal_line,
                not_yet=_not_yet(entry, source),
                done=_text(entry, "done", source) if "done" in entry else None,
                choices=choices,
                show=show,
                reaches=_text(entry, "reaches", source) if "reaches" in entry else None,
                hints=_hints(entry, source),
            )
        )
    return tuple(deals)


def protagonist_from_content(data: object) -> str | None:
    """The protagonist's name in `content/characters.json`, if it gives one."""
    raw = data.get("protagonist") if isinstance(data, dict) else None
    name = raw.get("name") if isinstance(raw, dict) else None
    return name.strip() if isinstance(name, str) and name.strip() else None


def attach_protagonist(
    characters: dict[str, Character], protagonist: str | None
) -> dict[str, Character]:
    """Tell every sheet the protagonist's name, so the cat can introduce himself."""
    if protagonist is None:
        return characters
    return {k: replace(c, protagonist=protagonist) for k, c in characters.items()}


def _substitute_protagonist(text: str, protagonist: str | None) -> str:
    return text.replace("{protagonist}", protagonist) if protagonist else text


def deals_from_content(data: object, source: str) -> dict[str, tuple[Deal, ...]]:
    """Read each character's deals from `content/characters.json` so sheets stay minimal."""
    if not isinstance(data, dict):
        raise ValueError(f"{source}: must be a JSON object")
    characters = data.get("characters", [])
    if not isinstance(characters, list) or not all(isinstance(c, dict) for c in characters):
        raise ValueError(f"{source}: 'characters' must be a list of objects")
    raw_protagonist = data.get("protagonist")
    protagonist = (
        raw_protagonist["name"]
        if isinstance(raw_protagonist, dict)
        and isinstance(raw_protagonist.get("name"), str)
        and raw_protagonist["name"].strip()
        else None
    )
    sub = lambda s: _substitute_protagonist(s, protagonist)  # noqa: E731
    by_char: dict[str, tuple[Deal, ...]] = {}
    for char in characters:
        raw_deals = char.get("deals")
        if not raw_deals:
            continue
        char_id = _text(char, "id", source)
        if not isinstance(raw_deals, list) or not all(isinstance(d, dict) for d in raw_deals):
            raise ValueError(f"{source}: character {char_id!r} 'deals' must be a list of objects")
        raw_plays = char.get("plays", [])
        plays = (
            tuple(
                p["instrument"]
                # Best first (stable on ties): a give with no instrument named takes the first.
                for p in sorted(
                    (p for p in raw_plays if isinstance(p, dict)),
                    key=lambda p: -p["skill"] if isinstance(p.get("skill"), int) else 0,
                )
                if isinstance(p.get("instrument"), str) and TRIGGER_ID.match(p["instrument"])
            )
            if isinstance(raw_plays, list)
            else ()
        )
        deals: list[Deal] = []
        for entry in raw_deals:
            deal_id = _text(entry, "id", source)
            if not TRIGGER_ID.match(deal_id) or any(d.id == deal_id for d in deals):
                raise ValueError(
                    f"{source}: deal id {deal_id!r} must be unique letters, digits, - or _"
                )
            gives = entry.get("gives")
            if not isinstance(gives, dict):
                raise ValueError(f"{source}: deal {deal_id!r} 'gives' must be an object")
            reveal = entry.get("reveal")
            reveal_line: str | None = None
            if reveal is not None:
                if not isinstance(reveal, dict):
                    raise ValueError(f"{source}: deal {deal_id!r} 'reveal' must be an object")
                if "line" in reveal:
                    reveal_line = sub(_text(reveal, "line", source))
            choose = entry.get("choose")
            choices = plays if isinstance(choose, dict) and choose.get("from") == "plays" else ()
            show = _ids(entry, "show", source) if "show" in entry else ()
            not_yet = tuple(
                NotYet(text=sub(ny.text), when=ny.when) for ny in _not_yet(entry, source)
            )
            deals.append(
                Deal(
                    id=deal_id,
                    asks=sub(_text(entry, "asks", source)),
                    line=sub(_text(gives, "line", source)),
                    reveal_line=reveal_line,
                    not_yet=not_yet,
                    done=sub(_text(entry, "done", source)) if "done" in entry else None,
                    choices=choices,
                    show=show,
                    reaches=_text(entry, "reaches", source) if "reaches" in entry else None,
                    hints=_hints(entry, source, sub),
                )
            )
        by_char[char_id] = tuple(deals)
    return by_char


def gives_hints_from_content(data: object, source: str) -> frozenset[str]:
    """Read which characters have `givesHints: true` from `content/characters.json` (#553)."""
    if not isinstance(data, dict):
        raise ValueError(f"{source}: must be a JSON object")
    characters = data.get("characters", [])
    if not isinstance(characters, list) or not all(isinstance(c, dict) for c in characters):
        raise ValueError(f"{source}: 'characters' must be a list of objects")
    givers: set[str] = set()
    for char in characters:
        if "givesHints" not in char:
            continue
        raw = char["givesHints"]
        if not isinstance(raw, bool):
            raise ValueError(f"{source}: 'givesHints' must be a boolean")
        if raw:
            givers.add(_text(char, "id", source))
    return frozenset(givers)


def trigger_items_from_content(data: object, source: str) -> dict[str, dict[str, str]]:
    """The item each trigger takes (`useItem`), by character and trigger id, for those the cat must
    be carrying (`has` in its `when`), from `content/characters.json`: the sheets leave it out. An
    item that is only another way to set the trigger off is no reason to show it."""
    if not isinstance(data, dict):
        raise ValueError(f"{source}: must be a JSON object")
    characters = data.get("characters", [])
    if not isinstance(characters, list) or not all(isinstance(c, dict) for c in characters):
        raise ValueError(f"{source}: 'characters' must be a list of objects")
    items: dict[str, dict[str, str]] = {}
    for char in characters:
        for trigger in char.get("triggers") or []:
            item = trigger.get("useItem") if isinstance(trigger, dict) else None
            if item is not None and {"has": item} in (trigger.get("when") or []):
                items.setdefault(_text(char, "id", source), {})[_text(trigger, "id", source)] = item
    return items


def attach_trigger_items(
    characters: dict[str, Character], items: dict[str, dict[str, str]]
) -> dict[str, Character]:
    """The sheets, each trigger that takes an item told which (`trigger_items_from_content`)."""
    out = dict(characters)
    for char_id, by_trigger in items.items():
        char = out.get(char_id)
        if char is not None:
            out[char_id] = replace(
                char,
                triggers=tuple(
                    replace(t, use_item=t.use_item or by_trigger.get(t.id)) for t in char.triggers
                ),
            )
    return out


# Words that start a name but don't pick out anyone on their own.
_NOT_FIRST_NAMES = frozenset({"the", "mr", "mrs", "ms", "dr", "old", "big", "little", "young"})


def _mention_words(char_id: str, name: str) -> tuple[str, ...]:
    words = [name, char_id.replace("-", " ")]
    first = re.split(r"[\s.]+", name.strip())[0]
    if len(first) >= 3 and first.lower() not in _NOT_FIRST_NAMES and first != name:
        words.append(first)
    return tuple(dict.fromkeys(w for w in words if w.strip()))


def _pronouns(data: dict, source: str) -> str | None:
    raw = data.get("pronouns")
    if raw is None:
        return None
    if raw not in PRONOUNS:
        raise ValueError(f"{source}: 'pronouns' must be one of {', '.join(PRONOUNS)}")
    return raw


def people_from_content(data: object, source: str) -> tuple[Person, ...]:
    """Every character's pronouns and visible `stranger` label from `content/characters.json`."""
    if not isinstance(data, dict):
        raise ValueError(f"{source}: must be a JSON object")
    characters = data.get("characters", [])
    if not isinstance(characters, list) or not all(isinstance(c, dict) for c in characters):
        raise ValueError(f"{source}: 'characters' must be a list of objects")
    people = []
    for char in characters:
        raw = _pronouns(char, source)
        stranger = char.get("stranger")
        appearance = stranger.strip() if isinstance(stranger, str) and stranger.strip() else None
        if raw is None and appearance is None:
            continue
        char_id = _text(char, "id", source)
        name = _text(char, "name", source)
        people.append(
            Person(
                id=char_id,
                name=name,
                pronouns=raw,
                words=_mention_words(char_id, name),
                appearance=appearance,
            )
        )
    return tuple(people)


def attach_people(
    characters: dict[str, Character], people: tuple[Person, ...]
) -> dict[str, Character]:
    """Give every sheet the cast's pronouns and visible `stranger` appearance."""
    appearances = {p.id: p.appearance for p in people if p.appearance}
    pronoun_people = tuple(p for p in people if p.pronouns is not None)
    listed = {p.id for p in pronoun_people}
    pronoun_people = pronoun_people + tuple(
        Person(
            id=c.id,
            name=c.name,
            pronouns=c.pronouns,
            words=_mention_words(c.id, c.name),
            appearance=c.appearance,
        )
        for c in characters.values()
        if c.pronouns is not None and c.id not in listed
    )
    if not pronoun_people and not appearances:
        return characters
    return {
        char_id: replace(
            char,
            people=pronoun_people if pronoun_people else char.people,
            appearance=char.appearance or appearances.get(char_id),
        )
        for char_id, char in characters.items()
    }


def attach_gives_hints(
    characters: dict[str, Character],
    hint_givers: frozenset[str],
) -> dict[str, Character]:
    """Mark characters listed in `hint_givers` as `gives_hints=True`."""
    if not hint_givers:
        return characters
    out = dict(characters)
    for char_id in hint_givers:
        char = out.get(char_id)
        if char is not None and not char.gives_hints:
            out[char_id] = replace(char, gives_hints=True)
    return out


def acts_hints_from_content(
    data: object, source: str
) -> tuple[tuple[HintLadder, ...], dict[str, str]]:
    """Read every goal's hint ladder and goal id->name map from `content/acts.json` (#553)."""
    if not isinstance(data, dict):
        raise ValueError(f"{source}: must be a JSON object")
    acts = data.get("acts", [])
    if not isinstance(acts, list) or not all(isinstance(a, dict) for a in acts):
        raise ValueError(f"{source}: 'acts' must be a list of objects")
    ladders: list[HintLadder] = []
    names: dict[str, str] = {}

    def walk(goals: object, act_id: str) -> None:
        if not isinstance(goals, list):
            return
        for goal in goals:
            if not isinstance(goal, dict):
                continue
            goal_id = _text(goal, "id", source)
            goal_name = _text(goal, "name", source)
            names[goal_id] = goal_name
            steps = _hints(goal, source)
            if steps:
                ladders.append(HintLadder(id=goal_id, name=goal_name, steps=steps, act=act_id))
            if "goals" in goal:
                walk(goal["goals"], act_id)

    for act in acts:
        act_id = _text(act, "id", source)
        walk(act.get("goals", []), act_id)
    return tuple(ladders), names


def collect_hints(
    goal_hints: tuple[HintLadder, ...],
    characters: dict[str, Character],
    goal_names: dict[str, str] | None = None,
) -> tuple[HintLadder, ...]:
    """Combine goal hint ladders with deal hint ladders across all loaded characters (#553)."""
    out = list(goal_hints)
    seen_deals = {(h.deal_owner, h.deal_id) for h in out if h.deal_owner is not None}
    for char_id, char in characters.items():
        for deal in char.deals:
            if not deal.hints or (char_id, deal.id) in seen_deals:
                continue
            seen_deals.add((char_id, deal.id))
            target_id = deal.reaches or f"{char_id}/{deal.id}"
            label = (
                goal_names.get(deal.reaches) if goal_names and deal.reaches else None
            ) or deal.asks
            out.append(
                HintLadder(
                    id=target_id,
                    name=label,
                    steps=deal.hints,
                    deal_owner=char_id,
                    deal_id=deal.id,
                    reaches=deal.reaches,
                )
            )
    return tuple(out)


def attach_deals(
    characters: dict[str, Character],
    deals_by_char: dict[str, tuple[Deal, ...]],
) -> dict[str, Character]:
    """Attach deals read from `content/characters.json` onto loaded character sheets.

    A sheet that already defines deals keeps its own; otherwise deals from `content/characters.json`
    are attached, skipping any whose id collides with a trigger on the sheet.
    """
    if not deals_by_char:
        return characters
    out = dict(characters)
    for char_id, deals in deals_by_char.items():
        char = out.get(char_id)
        if char is None or char.deals or not deals:
            continue
        trigger_ids = frozenset(t.id for t in char.triggers)
        safe = tuple(d for d in deals if d.id not in trigger_ids)
        if safe:
            out[char_id] = replace(char, deals=safe)
    return out


def character_from(data: dict, character_id: str, source: str) -> Character:
    """The character a sheet's JSON describes; ValueError if it isn't a valid sheet."""
    if not isinstance(data, dict):
        raise ValueError(f"{source}: must be a JSON object")
    if "givesHints" in data and not isinstance(data["givesHints"], bool):
        raise ValueError(f"{source}: 'givesHints' must be a boolean")
    triggers = _triggers(data, source)
    return Character(
        id=character_id,
        name=_text(data, "name", source),
        sheet=_text(data, "sheet", source),
        canned=_text(data, "canned", source),
        must_say=_must_say(data, source),
        brief=_brief(data, source),
        player_objective=(
            _text(data, "player_objective", source) if "player_objective" in data else None
        ),
        triggers=triggers,
        deals=_deals(data, source, frozenset(t.id for t in triggers)),
        goals=_goals(data, source),
        knowledge=_knowledge(data, source),
        questions=_questions(data, source),
        situation=_sheet_parts(data, "situation", source),
        knows_text=_sheet_parts(data, "knowsText", source),
        must_not_reveal=_sheet_parts(data, "mustNotReveal", source),
        gives_hints=data.get("givesHints") is True,
        pronouns=_pronouns(data, source),
        appearance=(
            data["stranger"].strip()
            if isinstance(data.get("stranger"), str) and data["stranger"].strip()
            else None
        ),
    )


def says_from(data: object, source: str) -> tuple[Says, ...]:
    """The game-wide `says` lines from content/says.json; ValueError if it isn't a list of lines.

    A malformed line is left out alone and logged, so it never costs the game the others.
    """
    if not isinstance(data, dict):
        raise ValueError(f"{source}: must be a JSON object")
    entries = data.get("says")
    if not isinstance(entries, list):
        raise ValueError(f"{source}: 'says' must be a list of objects")
    says = []
    for i, entry in enumerate(entries):
        where = f"{source} says[{i}]"
        try:
            if not isinstance(entry, dict):
                raise ValueError(f"{where}: must be an object")
            says.append(Says(text=_text(entry, "text", where), when=_when(entry, where)))
        except ValueError as exc:
            log.warning("says line left out: %s", exc)
    return tuple(says)


def load_says() -> tuple[Says, ...]:
    """Tune Story's game-wide `says` lines, packaged with the backend if present."""
    entry = files("punland_api") / "content" / "says.json"
    if not entry.is_file():
        return ()
    data = json.loads(entry.read_text(encoding="utf-8"))
    return says_from(data, "says.json")


def load_characters() -> dict[str, Character]:
    """Tune Story's sheets, packaged with the backend; other games' come from bundles.py."""
    characters = {}
    for entry in (files("punland_api") / "content" / "characters").iterdir():
        if not entry.name.endswith(".json"):
            continue
        data = json.loads(entry.read_text(encoding="utf-8"))
        character_id = entry.name.removesuffix(".json")
        characters[character_id] = character_from(data, character_id, entry.name)
    content = files("punland_api") / "content" / "characters.json"
    people: tuple[Person, ...] = ()
    if content.is_file():
        data = json.loads(content.read_text(encoding="utf-8"))
        characters = attach_protagonist(characters, protagonist_from_content(data))
        characters = attach_deals(characters, deals_from_content(data, "characters.json"))
        characters = attach_gives_hints(
            characters, gives_hints_from_content(data, "characters.json")
        )
        characters = attach_trigger_items(
            characters, trigger_items_from_content(data, "characters.json")
        )
        people = people_from_content(data, "characters.json")
    return attach_people(characters, people)


def _packaged_goals() -> tuple[tuple[HintLadder, ...], dict[str, str]]:
    """Tune Story's goal hint ladders and goal names, packaged with the backend if present."""
    acts_entry = files("punland_api") / "content" / "acts.json"
    if not acts_entry.is_file():
        return (), {}
    return acts_hints_from_content(json.loads(acts_entry.read_text(encoding="utf-8")), "acts.json")


def load_goal_ids() -> frozenset[str]:
    """Every goal Tune Story defines, subgoals too."""
    _, goal_names = _packaged_goals()
    return frozenset(goal_names)


def load_hints(characters: dict[str, Character]) -> tuple[HintLadder, ...]:
    """Tune Story's goal and deal hint ladders, packaged with the backend if present (#553)."""
    goal_hints, goal_names = _packaged_goals()
    return collect_hints(goal_hints, characters, goal_names)
