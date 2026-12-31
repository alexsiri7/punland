"""What the game says about the player's game with each turn, for a character's lines that hold
only under conditions (dialogue spec, "What the character knows now").

The conditions are the engine's alone to work out (frontend/src/domain/conditions.ts): the game
sends which parts of the character's sheet, and which `says` lines, apply now, by id (`PromptPlan`,
made by frontend/src/domain/prompt.ts), and the backend writes them out from the sheet it loads.
Here a condition is only checked for its shape as a sheet loads (`check_condition`), and hashed
into the id of the entries that wait on it (`part_id`). The facts and the plan come from the
player's browser, so they choose only among the lines a sheet already has: a forged request can
turn an authored line on or off, never add one.
"""

import json
import unicodedata
from collections.abc import Iterable
from functools import cached_property
from typing import Annotated, Literal

from pydantic import BaseModel, Field, PrivateAttr, field_validator

Id = Annotated[str, Field(max_length=64)]
# A goal's or an item's name, as the game shows it.
Name = Annotated[str, Field(max_length=120)]
FlagValue = bool | int | float | Annotated[str, Field(max_length=64)]
MANY = 200
# Band name rules (mirrored from frontend/src/domain/band.ts BAND_NAME_PATTERN / BAND_NAME_MAX).
BAND_NAME_MAX = 24
_BAND_NAME_PUNCT = frozenset(" .,'’&!?():/+_-")


def _allowed_band_char(ch: str) -> bool:
    return ch in _BAND_NAME_PUNCT or unicodedata.category(ch)[0] in ("L", "N")


class Story(BaseModel):
    active: list[Name] = Field(default_factory=list, max_length=MANY)
    reached: list[Name] = Field(default_factory=list, max_length=MANY)
    carrying: list[Name] = Field(default_factory=list, max_length=MANY)
    # What of it the cat wears (a disguise, schema 1.36).
    wearing: list[Name] = Field(default_factory=list, max_length=MANY)
    # The band in words ("<name> on <instrument>"), and where the cat is now (play-test 2026-12-10).
    band: list[Annotated[str, Field(max_length=130)]] | None = Field(default=None, max_length=MANY)
    at: Name | None = None
    # Each ranking in words: its top three and the cat's place.
    charts: list[Annotated[str, Field(max_length=300)]] | None = Field(default=None, max_length=10)


class Referral(BaseModel):
    """A spread knowledge item the character can't give but whose holder it knows (schema 1.58):
    the item and the holder, by id. The holder's name comes from its sheet, never the browser."""

    knowledge: Id
    to: Id


class Objective(BaseModel):
    """A goal the cat can ask about (the engine's `openGoals`): its id, the name the goals panel
    shows, its own words for asking, if it has any, and the open goal it is under, if any (a
    browser from before 2026-12-27 doesn't send it)."""

    id: Id
    name: Name
    ask: Name | None = None
    under: Id | None = None


class Whereabout(BaseModel):
    """Where a character with a daily routine is right now (#733): its name and the place."""

    name: Name
    where: Name


# Most whereabouts a turn may carry: the browser sends at most 24 (dialogue.ts WHEREABOUTS_MAX).
WHEREABOUTS_MAX = 24


# The newest song a turn may carry (dialogue.ts LATEST_SONG_LINES, LATEST_SONG_LINE_MAX).
LATEST_SONG_LINES = 8
SongLine = Annotated[str, Field(max_length=120)]


class LatestSong(BaseModel):
    """The newest song the cat wrote (play-test 2026-12-12): its lines, the memories it is about by
    name, its 1-5 score from the dream, and concrete memory-pairing notes so the Song Master and
    bandmates can tell the cat what clicked and what to try next time."""

    lines: list[SongLine] = Field(default_factory=list, max_length=LATEST_SONG_LINES)
    about: list[SongLine] = Field(default_factory=list, max_length=3)
    score: int | None = Field(default=None, ge=1, le=5)
    reason: Annotated[str, Field(max_length=240)] | None = None
    critique: Annotated[str, Field(max_length=320)] | None = None


class BandMember(BaseModel):
    character: Id
    instrument: Id
    # How well they play it, 1 to 5, for `bandHas` with a `skill`.
    skill: int = Field(ge=1, le=5)


class Stamp(BaseModel):
    """Story-step clock snapshot recorded when a flag, talk or goal happened (#538)."""

    step: int = Field(ge=0)
    week: int = Field(default=0, ge=0)
    day: int = Field(default=0, ge=0)
    stats: dict[Id, float] = Field(default_factory=dict)

    @field_validator("stats")
    @classmethod
    def _not_too_many_stats(cls, value: dict) -> dict:
        if len(value) > MANY:
            raise ValueError(f"at most {MANY} entries")
        return value


class Stamps(BaseModel):
    flags: dict[Id, Stamp] = Field(default_factory=dict)
    talked: dict[Id, Stamp] = Field(default_factory=dict)
    shown: dict[Id, Stamp] = Field(default_factory=dict)
    stated: dict[Annotated[str, Field(max_length=130)], Stamp] = Field(default_factory=dict)
    stats: dict[Id, Stamp] = Field(default_factory=dict)

    @field_validator("flags", "talked", "shown", "stated", "stats")
    @classmethod
    def _not_too_many_stamps(cls, value: dict) -> dict:
        if len(value) > MANY:
            raise ValueError(f"at most {MANY} entries")
        return value


DealState = Literal["hidden", "unrevealed", "stated", "ready", "done"]


class DealFact(BaseModel):
    """Engine-derived state of one deal (domain/deals.ts), sent by id."""

    id: Id
    state: DealState
    can_give: bool = False
    # Done only because its act is over: it never gave, and its goal was not reached (deals.ts).
    lapsed: bool = False


PartId = Annotated[str, Field(pattern=r"^[0-9a-f]{16}$")]
PartIds = Annotated[list[PartId], Field(max_length=MANY)]
Ids = Annotated[list[Id], Field(max_length=MANY)]


class PlannedHint(BaseModel):
    """The step to give now of a hint ladder: a goal's id, or a deal's `<character>/<deal>`."""

    id: Annotated[str, Field(max_length=130)]
    step: int = Field(ge=0)


class PromptPlan(BaseModel):
    """What applies now of the character's sheet and the `says` lines, by id, as the game worked it
    out (frontend/src/domain/prompt.ts). An entry that waits on nothing always applies and is never
    listed."""

    situation: PartIds = []
    knows: PartIds = []
    must_not_reveal: PartIds = []
    must_say: PartIds = []
    briefs: PartIds = []
    goals: PartIds = []
    says: PartIds = []
    # The character's own triggers that may fire now.
    triggers: Ids = []
    # Its triggers that can't fire yet: the `notYet` entry to tell, or None when the trigger is
    # another act's, which still counts as left to do.
    not_yet: Annotated[dict[Id, PartId | None], Field(max_length=MANY)] = {}
    # The `notYet` entry to tell of each deal it has stated.
    deal_not_yet: Annotated[dict[Id, PartId], Field(max_length=MANY)] = {}
    # The knowledge it can give now, and that on its sheet the cat already has.
    answers: Ids = []
    known: Ids = []
    hints: Annotated[list[PlannedHint], Field(max_length=MANY)] = []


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
    # Characters the player has talked with (state.met with how == "talked"), for `talked`.
    talked: list[Id] = Field(default_factory=list, max_length=MANY)
    # Characters the cat has met: a talk with them is over (Met.parted). Talked with but not met is
    # his first conversation with them. None from a browser that doesn't send it: talked counts.
    met: list[Id] | None = Field(default=None, max_length=MANY)
    # The characters whose names the cat hasn't heard yet (schema 1.65): he calls them by how they
    # look until one of them, or someone else, says the name.
    strangers: list[Id] = Field(default_factory=list, max_length=MANY)
    questions: list[Id] = Field(default_factory=list, max_length=MANY)
    # The questions closed for good (answered, or by the story), by id.
    closed: list[Id] = Field(default_factory=list, max_length=MANY)
    # The goals the cat can ask anyone about (shown, not reached, not `ask: false`), in the act's
    # order, with their names as the goals panel shows them (as `story` sends them), and those of
    # them the character can help with by its triggers. A knowledge item answers one by its id.
    objectives: list[Objective] = Field(default_factory=list, max_length=MANY)
    helps: list[Id] = Field(default_factory=list, max_length=MANY)
    # Of the objectives, those something in the room the chat is in can help with (rules
    # `helpsHere`): the egg in the Co-op, whoever the cat is talking to there.
    here: list[Id] = Field(default_factory=list, max_length=MANY)
    # Spread knowledge (schema 1.58): the items this game made the character a holder of, which it
    # gives as its own, and those it points to a holder of instead.
    holds: list[Id] = Field(default_factory=list, max_length=MANY)
    refers: list[Referral] = Field(default_factory=list, max_length=MANY)
    # The referred holders' names, by id, filled from their sheets by the turn (never sent).
    _names: dict[str, str] = PrivateAttr(default_factory=dict)
    # Where the characters with daily routines are right now (#733), never the one talked to.
    whereabouts: list[Whereabout] = Field(default_factory=list, max_length=WHEREABOUTS_MAX)
    # Who is in the band, what each plays in it and how well.
    band: list[BandMember] = Field(default_factory=list, max_length=MANY)
    # Plain-word rehearsal/lineup notes (who shines, who is miscast/restless, what role is missing).
    band_feedback: list[Annotated[str, Field(max_length=200)]] = Field(
        default_factory=list, max_length=8
    )
    # The player's chosen band name (schema 1.50, #602); None while unnamed.
    band_name: Annotated[str, Field(max_length=BAND_NAME_MAX)] | None = None
    # Number of songs actually written in this game (schema 1.50, #602), for `songs` conditions.
    songs: int = Field(default=0, ge=0)
    # The newest song written, when there is one.
    latest_song: LatestSong | None = None
    # Each ranking's placed entry ids in order (1st first), for `rank` conditions.
    rankings: dict[Id, Annotated[list[Id], Field(max_length=MANY)]] = Field(default_factory=dict)
    # Story-step clock (#538), week tracking (#570), and day tracking (#604).
    steps: int = Field(default=0, ge=0)
    week: int = Field(default=0, ge=0)
    day: int = Field(default=0, ge=0)
    weekActionsLeft: int | None = Field(default=None, ge=0)
    dayOver: bool = False
    stamps: Stamps = Field(default_factory=Stamps)
    # Engine-derived deal states per character id (schema 1.47); empty when no character has deals.
    deals: dict[Id, Annotated[list[DealFact], Field(max_length=MANY)]] = Field(default_factory=dict)
    # Count of asks to any hint-giver per goal/deal target id (schema 1.55, #553).
    hint_asks: dict[Annotated[str, Field(max_length=130)], Annotated[int, Field(ge=0)]] = Field(
        default_factory=dict
    )

    # None from a game that sends none (one loaded before #547): what applies can't be told.
    plan: PromptPlan | None = None

    @property
    def applies(self) -> PromptPlan:
        """The plan; without one, only what waits on nothing applies."""
        return self.plan or PromptPlan()

    @field_validator("band_name", mode="before")
    @classmethod
    def _clean_band_name(cls, value: object) -> object:
        if value is None:
            return None
        if not isinstance(value, str):
            return value
        cleaned = value.strip()
        if not cleaned:
            return None
        if len(cleaned) > BAND_NAME_MAX:
            raise ValueError(f"band_name must be at most {BAND_NAME_MAX} characters")
        if not all(_allowed_band_char(ch) for ch in cleaned):
            raise ValueError("band_name contains disallowed characters")
        return cleaned

    @field_validator("flags", "stats", "rankings", "deals", "hint_asks")
    @classmethod
    def _not_too_many(cls, value: dict) -> dict:
        if len(value) > MANY:
            raise ValueError(f"at most {MANY} entries")
        return value


_STRING_KINDS = frozenset(
    {
        "has",
        "wearing",
        "pickedUp",
        "gathered",
        "act",
        "goal",
        "shown",
        "visited",
        "world",
        "known",
        "talked",
        "named",
        "inBand",
    }
)
CONDITION_KINDS = _STRING_KINDS | frozenset(
    {
        "flag",
        "stat",
        "highest",
        "bandHas",
        "bandSize",
        "bandNamed",
        "songs",
        "rank",
        "ago",
        "week",
        "day",
        "showNight",
        "dayOver",
        "any",
        "not",
    }
)
_AGO_TARGETS = frozenset({"flag", "talked", "shown"})


def _is_nonneg_int(value: object) -> bool:
    return not isinstance(value, bool) and isinstance(value, int) and value >= 0


def _is_number(value: object) -> bool:
    return not isinstance(value, bool) and isinstance(value, (int, float))


def _is_amount(amount: object) -> bool:
    if _is_number(amount):
        return True
    if isinstance(amount, dict) and isinstance(amount.get("stat"), str):
        if any(k not in ("stat", "plus") for k in amount):
            return False
        return "plus" not in amount or _is_number(amount["plus"])
    return False


def _check_keys(obj: dict, allowed: set[str]) -> None:
    extra = [k for k in obj if k not in allowed]
    if extra:
        unknown = ", ".join(repr(k) for k in sorted(extra))
        raise ValueError(f"unknown condition field(s): {unknown}")


def check_condition(condition: object) -> None:
    """Validate that `condition` is one this backend knows; raise ValueError otherwise."""
    if not isinstance(condition, dict) or len(condition) == 0:
        raise ValueError(f"condition must be a non-empty object, got {condition!r}")
    kinds = [k for k in CONDITION_KINDS if k in condition]
    if len(kinds) == 0:
        unknown = ", ".join(repr(k) for k in sorted(condition))
        raise ValueError(f"unknown condition {unknown}")
    if len(kinds) > 1:
        raise ValueError(f"condition has more than one kind: {', '.join(sorted(kinds))}")
    kind = kinds[0]
    if kind in _STRING_KINDS:
        _check_keys(condition, {kind})
        if not isinstance(condition[kind], str):
            raise ValueError(f"{kind!r} condition must be a string")
    elif kind == "flag":
        _check_keys(condition, {"flag", "is"})
        if not isinstance(condition["flag"], str):
            raise ValueError("'flag' condition must be a string")
        if "is" in condition and not isinstance(condition["is"], (bool, int, float, str)):
            raise ValueError("'flag' condition 'is' must be a bool, number or string")
    elif kind == "stat":
        _check_keys(condition, {"stat", "atLeast"})
        if not isinstance(condition["stat"], str):
            raise ValueError("'stat' condition must be a string")
        if not _is_amount(condition.get("atLeast")):
            raise ValueError("'stat' condition 'atLeast' must be a number or {stat, plus?}")
    elif kind == "highest":
        _check_keys(condition, {"highest", "among", "tie"})
        among = condition.get("among")
        if not isinstance(condition["highest"], str) or not (
            isinstance(among, list) and all(isinstance(s, str) for s in among)
        ):
            raise ValueError("'highest' condition must name a stat and a list of stats 'among'")
        if "tie" in condition and condition["tie"] not in ("first", "recent"):
            raise ValueError("'highest' condition 'tie' must be 'first' or 'recent'")
    elif kind == "bandHas":
        _check_keys(condition, {"bandHas", "skill"})
        if not isinstance(condition["bandHas"], str):
            raise ValueError("'bandHas' condition must be a string")
        if "skill" in condition and not _is_number(condition["skill"]):
            raise ValueError("'bandHas' condition 'skill' must be a number")
    elif kind == "bandSize":
        _check_keys(condition, {"bandSize"})
        size = condition["bandSize"]
        if not isinstance(size, dict):
            raise ValueError("'bandSize' condition must be an object")
        _check_keys(size, {"atLeast", "atMost"})
        for bound in ("atLeast", "atMost"):
            if bound in size and not _is_number(size[bound]):
                raise ValueError(f"'bandSize' {bound!r} must be a number")
    elif kind == "bandNamed":
        _check_keys(condition, {"bandNamed"})
        if condition["bandNamed"] is not True:
            raise ValueError("'bandNamed' condition must be true")
    elif kind == "songs":
        _check_keys(condition, {"songs"})
        songs = condition["songs"]
        if not isinstance(songs, dict):
            raise ValueError("'songs' condition must be an object")
        _check_keys(songs, {"atLeast", "atMost"})
        if "atLeast" not in songs and "atMost" not in songs:
            raise ValueError("'songs' condition must give atLeast, atMost or both")
        for bound in ("atLeast", "atMost"):
            if bound in songs and not _is_nonneg_int(songs[bound]):
                raise ValueError(f"'songs' {bound!r} must be a non-negative integer")
        if "atLeast" in songs and "atMost" in songs and songs["atLeast"] > songs["atMost"]:
            raise ValueError("'songs' atLeast must not be more than atMost")
    elif kind == "rank":
        _check_keys(condition, {"rank", "entry", "atMost"})
        if (
            not isinstance(condition["rank"], str)
            or not isinstance(condition.get("entry"), str)
            or not _is_number(condition.get("atMost"))
        ):
            raise ValueError(
                "'rank' condition must have string 'rank', 'entry' and number 'atMost'"
            )
    elif kind == "ago":
        _check_keys(condition, {"ago", "steps", "of"})
        target = condition["ago"]
        if not isinstance(target, dict) or len(target) != 1:
            raise ValueError("'ago' condition must name exactly one of flag, talked, shown")
        target_key = next(iter(target))
        if target_key not in _AGO_TARGETS or not isinstance(target[target_key], str):
            raise ValueError("'ago' target must be one of flag, talked, shown with a string value")
        if not _is_nonneg_int(condition.get("steps")):
            raise ValueError("'ago' condition 'steps' must be a non-negative integer")
        if "of" in condition and not isinstance(condition["of"], str):
            raise ValueError("'ago' condition 'of' must be a string")
    elif kind == "week":
        _check_keys(condition, {"week"})
        week = condition["week"]
        if not isinstance(week, dict):
            raise ValueError("'week' condition must be an object")
        _check_keys(week, {"atLeast", "atMost"})
        if "atLeast" not in week and "atMost" not in week:
            raise ValueError("'week' condition must give atLeast, atMost or both")
        for bound in ("atLeast", "atMost"):
            if bound in week and not _is_nonneg_int(week[bound]):
                raise ValueError(f"'week' {bound!r} must be a non-negative integer")
        if "atLeast" in week and "atMost" in week and week["atLeast"] > week["atMost"]:
            raise ValueError("'week' atLeast must not be more than atMost")
    elif kind == "day":
        _check_keys(condition, {"day"})
        day = condition["day"]
        if not isinstance(day, dict):
            raise ValueError("'day' condition must be an object")
        _check_keys(day, {"atLeast", "atMost"})
        if "atLeast" not in day and "atMost" not in day:
            raise ValueError("'day' condition must give atLeast, atMost or both")
        for bound in ("atLeast", "atMost"):
            if bound in day and not _is_nonneg_int(day[bound]):
                raise ValueError(f"'day' {bound!r} must be a non-negative integer")
        if "atLeast" in day and "atMost" in day and day["atLeast"] > day["atMost"]:
            raise ValueError("'day' atLeast must not be more than atMost")
    elif kind == "showNight":
        _check_keys(condition, {"showNight"})
        if condition["showNight"] is not True:
            raise ValueError("'showNight' condition must be true")
    elif kind == "dayOver":
        _check_keys(condition, {"dayOver"})
        if condition["dayOver"] is not True:
            raise ValueError("'dayOver' condition must be true")
    elif kind == "any":
        _check_keys(condition, {"any"})
        items = condition["any"]
        if not isinstance(items, list) or len(items) == 0:
            raise ValueError("'any' condition must be a non-empty list of conditions")
        for item in items:
            check_condition(item)
    elif kind == "not":
        _check_keys(condition, {"not"})
        check_condition(condition["not"])


def _canonical(value: object) -> object:
    """`value` with whole floats as ints, as JavaScript has no other way to write them."""
    if isinstance(value, float) and value.is_integer():
        return int(value)
    if isinstance(value, (list, tuple)):
        return [_canonical(v) for v in value]
    if isinstance(value, dict):
        return {k: _canonical(v) for k, v in value.items()}
    return value


def part_id(when: Iterable[dict]) -> str:
    """The id of the entries that wait on `when`: a hash of the conditions (64-bit FNV-1a), the same
    as the game's `partId` (frontend/src/domain/prompt.ts)."""
    text = json.dumps(
        _canonical(tuple(when)), sort_keys=True, separators=(",", ":"), ensure_ascii=False
    )
    digest = 0xCBF29CE484222325
    for byte in text.encode():
        digest = ((digest ^ byte) * 0x100000001B3) & 0xFFFFFFFFFFFFFFFF
    return f"{digest:016x}"


class Conditional:
    """An entry of a sheet, or a `says` line, that applies while its conditions hold."""

    when: tuple[dict, ...]

    @cached_property
    def part(self) -> str:
        """What a plan names it by; entries that wait on the same conditions share it."""
        return part_id(self.when)


def in_force[E: Conditional](entries: Iterable[E], ids: Iterable[str]) -> list[E]:
    """The entries that apply: those that wait on nothing, and those the plan names in `ids`."""
    named = frozenset(ids)
    return [e for e in entries if not e.when or e.part in named]


def with_names(facts: GameFacts | None, names: dict[str, str]) -> GameFacts | None:
    """The facts with the names of the holders their referrals name, from those sheets."""
    if facts is not None:
        facts._names = {r.to: names[r.to] for r in facts.refers if r.to in names}
    return facts
