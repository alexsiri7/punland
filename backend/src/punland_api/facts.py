"""What the game says about the player's game with each turn, for a character's lines that hold
only under conditions (dialogue spec, "What the character knows now").

The conditions are the engine's (frontend/src/rules/apply.ts `holds`), as content writes them:
has, wearing, pickedUp, gathered, flag (with an optional `is`), stat (atLeast a number or another
stat plus `plus`), highest (among, the first listed winning a tie), act, goal, shown, visited,
world, known, inBand, bandHas (with an optional `skill`), bandSize (atLeast, atMost) and not. The
facts come from the player's browser, so they choose only among the lines a sheet already has: a
forged request can turn an authored line on or off, never add one.
"""

import math
from typing import Annotated

from pydantic import BaseModel, Field, field_validator

Id = Annotated[str, Field(max_length=64)]
# A goal's or an item's name, as the game shows it.
Name = Annotated[str, Field(max_length=120)]
FlagValue = bool | int | float | Annotated[str, Field(max_length=64)]
MANY = 200


class Story(BaseModel):
    active: list[Name] = Field(default_factory=list, max_length=MANY)
    reached: list[Name] = Field(default_factory=list, max_length=MANY)
    carrying: list[Name] = Field(default_factory=list, max_length=MANY)
    # What of it the cat wears (a disguise, schema 1.36).
    wearing: list[Name] = Field(default_factory=list, max_length=MANY)


class Objective(BaseModel):
    """A goal the cat can ask about (the engine's `openGoals`): its id, the name the goals panel
    shows, and its own words for asking, if it has any."""

    id: Id
    name: Name
    ask: Name | None = None


class BandMember(BaseModel):
    character: Id
    instrument: Id
    # How well they play it, 1 to 5, for `bandHas` with a `skill`.
    skill: int = Field(ge=1, le=5)


class GameFacts(BaseModel):
    carrying: list[Id] = Field(default_factory=list, max_length=MANY)
    # The carried items the cat wears (the game's `worn`, schema 1.36), for `wearing` conditions.
    wearing: list[Id] = Field(default_factory=list, max_length=MANY)
    picked_up: list[Id] = Field(default_factory=list, max_length=MANY)
    gathered: list[Id] = Field(default_factory=list, max_length=MANY)
    flags: dict[Id, FlagValue] = Field(default_factory=dict)
    stats: dict[Id, float] = Field(default_factory=dict)
    act: Id | None = None
    # The reached goals: of the current act, and of the acts that are over (the game's pastGoals).
    goals: list[Id] = Field(default_factory=list, max_length=MANY)
    visited: list[Id] = Field(default_factory=list, max_length=MANY)
    world: Id | None = None
    # The shown goals of the current act, reached or not, and those reached in acts that are over.
    shown: list[Id] = Field(default_factory=list, max_length=MANY)
    # The characters' triggers that have fired, as "<character>/<trigger>".
    fired: list[Annotated[str, Field(max_length=130)]] = Field(
        default_factory=list, max_length=MANY
    )
    # What the characters' triggers have settled, as "<character>/<trigger>" (dialogue spec, "What
    # is settled stays settled"): the spent ones (fired, their goals reached, or their act over),
    # and those not spent that still reach a goal. None from a game that doesn't say, which leaves
    # only `fired` to go by.
    spent: list[Annotated[str, Field(max_length=130)]] | None = Field(default=None, max_length=MANY)
    pending: list[Annotated[str, Field(max_length=130)]] | None = Field(
        default=None, max_length=MANY
    )
    # The story so far in words: shown goals not yet reached, reached ones, what the cat carries
    # and wears.
    story: Story | None = None
    # The knowledge items the cat was given, and his open questions by id in priority order
    # (docs/CONVERSATIONS.md): their words come from the character's sheet, never the browser.
    known: list[Id] = Field(default_factory=list, max_length=MANY)
    questions: list[Id] = Field(default_factory=list, max_length=MANY)
    # The questions closed for good (answered, or by the story), by id.
    closed: list[Id] = Field(default_factory=list, max_length=MANY)
    # The goals the cat can ask anyone about (shown, not reached, not `ask: false`), in the act's
    # order, with their names as the goals panel shows them (as `story` sends them), and those of
    # them the character can help with by its triggers. A knowledge item answers one by its id.
    objectives: list[Objective] = Field(default_factory=list, max_length=MANY)
    helps: list[Id] = Field(default_factory=list, max_length=MANY)
    # Who is in the band, what each plays in it and how well.
    band: list[BandMember] = Field(default_factory=list, max_length=MANY)

    @field_validator("flags", "stats")
    @classmethod
    def _not_too_many(cls, value: dict) -> dict:
        if len(value) > MANY:
            raise ValueError(f"at most {MANY} entries")
        return value


def holds(facts: GameFacts, condition: object) -> bool:
    """Whether one condition holds; one this backend doesn't know never does."""
    if not isinstance(condition, dict) or len(condition) == 0:
        return False
    if "has" in condition:
        return condition["has"] in facts.carrying
    if "wearing" in condition:
        return condition["wearing"] in facts.wearing
    if "pickedUp" in condition:
        return condition["pickedUp"] in facts.picked_up
    if "gathered" in condition:
        return condition["gathered"] in facts.gathered
    if "flag" in condition:
        flag = condition["flag"]
        return flag in facts.flags and facts.flags[flag] == condition.get("is", True)
    if "stat" in condition:
        at_least = _amount(facts, condition.get("atLeast"))
        if at_least is None:
            return False
        return facts.stats.get(condition["stat"], 0) >= at_least
    if "highest" in condition:
        return _highest(facts, condition.get("among")) == condition["highest"]
    if "act" in condition:
        return facts.act == condition["act"]
    if "goal" in condition:
        return condition["goal"] in facts.goals
    if "shown" in condition:
        return condition["shown"] in facts.shown
    if "visited" in condition:
        return condition["visited"] in facts.visited
    if "world" in condition:
        return facts.world == condition["world"]
    if "known" in condition:
        return condition["known"] in facts.known
    if "inBand" in condition:
        return any(m.character == condition["inBand"] for m in facts.band)
    if "bandHas" in condition:
        skill = condition.get("skill", 1)
        if not isinstance(skill, (int, float)):
            return False
        return any(m.instrument == condition["bandHas"] and m.skill >= skill for m in facts.band)
    if "bandSize" in condition:
        size = condition["bandSize"]
        at_least = size.get("atLeast", 0) if isinstance(size, dict) else None
        at_most = size.get("atMost", math.inf) if isinstance(size, dict) else None
        if not isinstance(at_least, (int, float)) or not isinstance(at_most, (int, float)):
            return False
        return at_least <= len(facts.band) <= at_most
    if "not" in condition:
        return not holds(facts, condition["not"])
    return False


def _amount(facts: GameFacts, amount: object) -> float | None:
    """A number, or another stat plus its offset ({stat, plus?}); None for anything else."""
    if isinstance(amount, bool):
        return None
    if isinstance(amount, (int, float)):
        return amount
    if isinstance(amount, dict) and isinstance(amount.get("stat"), str):
        plus = amount.get("plus", 0)
        if isinstance(plus, bool) or not isinstance(plus, (int, float)):
            return None
        return facts.stats.get(amount["stat"], 0) + plus
    return None


def _highest(facts: GameFacts, among: object) -> str | None:
    """The stat of `among` with the highest value; on a tie the one listed first."""
    if not isinstance(among, list):
        return None
    best: tuple[str, float] | None = None
    for stat in among:
        if not isinstance(stat, str):
            return None
        value = facts.stats.get(stat, 0)
        if best is None or value > best[1]:
            best = (stat, value)
    return best[0] if best else None


def all_hold(facts: GameFacts, conditions: tuple[dict, ...]) -> bool:
    return all(holds(facts, c) for c in conditions)
