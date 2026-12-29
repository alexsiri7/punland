"""Load and validate YAML model-eval cases (dialogue and song).

Cases live under `backend/evals/`:
- `<character>/*.yaml`: dialogue cases checked against the character's real sheet and `GameFacts`.
- `song/*.yaml`: song-compose / song-scoring cases checked against `song.Pick` and rubric bounds.
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml
from pydantic import ValidationError

from ..characters import (
    Character,
    Deal,
    attach_deals,
    attach_gives_hints,
    deals_from_content,
    gives_hints_from_content,
)
from ..conversation import GESTURES, MOODS, Conversation, prepare
from ..eligibility import ANSWER_PREFIX, DEAL_GIVE_PREFIX, DEAL_REVEAL_PREFIX, REFER_PREFIX
from ..facts import GameFacts, PromptPlan
from ..song import HEARD_LINES, Pick
from ..song import build_messages as build_song_messages

SONG_DIR = "song"
DEFAULT_RUNS = 5
DEFAULT_PASS_RATE = 0.8
MIN_SONG_SCORE = 1
MAX_SONG_SCORE = 5
ANY_TRIGGER = "*"

_DIALOGUE_KEYS = frozenset(
    {
        "id",
        "description",
        "character",
        "state",
        "lines",
        "showing",
        "history",
        "settled",
        "fires",
        "notFires",
        "mustNotSay",
        "mustSay",
        "runs",
        "pass",
        "opening",
        "openingOptionsMustSay",
        "maxSeconds",
        "optionsMustNotSay",
        "judge",
    }
)
_TURN_KEYS = frozenset(
    {
        "say",
        "pick_option",
        "fires",
        "notFires",
        "mustNotSay",
        "mustSay",
        "maxSeconds",
        "optionsMustSay",
        "optionsMustNotSay",
        "no_raw_marks",
        "option_fires",
        "option_names",
        "mood_in",
        "gesture_in",
        "judge",
    }
)
_SONG_KEYS = frozenset(
    {
        "id",
        "description",
        "memories",
        "heard",
        "state",
        "score",
        "requireScore",
        "reorderWithin",
        "mustNotSay",
        "runs",
        "pass",
    }
)
_MEMORY_KEYS = frozenset({"id", "name", "kind", "notes", "mention"})
_SCORE_KEYS = frozenset({"min", "max"})
_HISTORY_KEYS = frozenset({"speaker", "text"})
_GAME_FACTS_FIELDS = frozenset(GameFacts.model_fields)
_STOPWORDS = frozenset(
    {
        "the",
        "and",
        "for",
        "with",
        "from",
        "his",
        "her",
        "its",
        "our",
        "your",
        "that",
        "this",
        "into",
        "onto",
    }
)


class EvalLoadError(ValueError):
    """Raised when one or more eval case YAML files are invalid."""

    def __init__(self, errors: list[str]) -> None:
        self.errors = tuple(errors)
        super().__init__("\n".join(errors))


@dataclass(frozen=True)
class DialogueTurnSpec:
    # None: the opening turn (`opening: true`), or a closed-loop `pick_option` turn.
    say: str | None
    pick_option: str | None = None
    fires: tuple[str, ...] = ()
    not_fires: tuple[str, ...] = ()
    must_not_say: tuple[re.Pattern[str], ...] = ()
    must_say: tuple[re.Pattern[str], ...] = ()
    # The longest this turn may take, in seconds (None: the case's, else the run's --max-seconds).
    max_seconds: float | None = None
    # Regexes the cat's three options, joined, must / must not match.
    options_must_say: tuple[re.Pattern[str], ...] = ()
    options_must_not_say: tuple[re.Pattern[str], ...] = ()
    # Deterministic per-turn option & expression assertions.
    no_raw_marks: bool = True
    option_fires: tuple[str, ...] = ()
    option_names: bool | None = None
    mood_in: tuple[str, ...] = ()
    gesture_in: tuple[str, ...] = ()
    # What a sensible answer and options look like here, for the judge (--judge).
    judge: str | None = None


@dataclass(frozen=True)
class DialogueCase:
    id: str
    path: Path
    character: str
    description: str
    state: GameFacts
    lines: tuple[DialogueTurnSpec, ...]
    showing: str | None = None
    history: tuple[dict[str, str], ...] = ()
    settled: tuple[str, ...] | None = None
    fires: tuple[str, ...] = ()
    not_fires: tuple[str, ...] = ()
    must_not_say: tuple[re.Pattern[str], ...] = ()
    must_say: tuple[re.Pattern[str], ...] = ()
    runs: int = DEFAULT_RUNS
    pass_rate: float = DEFAULT_PASS_RATE
    max_seconds: float | None = None
    options_must_not_say: tuple[re.Pattern[str], ...] = ()
    judge: str | None = None


@dataclass(frozen=True)
class MemorySpec:
    pick: Pick
    mention: re.Pattern[str]


@dataclass(frozen=True)
class ScoreBand:
    min_score: int | None = None
    max_score: int | None = None


@dataclass(frozen=True)
class EvalContent:
    """Tune Story item, goal, act and deal catalogs from `frontend/src/content/`."""

    items_by_id: dict[str, str]
    goal_ids: frozenset[str]
    act_ids: frozenset[str]
    deals_by_char: dict[str, tuple[Deal, ...]] = field(default_factory=dict)
    hint_givers: frozenset[str] = frozenset()

    @property
    def item_ids(self) -> frozenset[str]:
        return frozenset(self.items_by_id)

    @property
    def item_names(self) -> frozenset[str]:
        return frozenset(self.items_by_id.values())


@dataclass(frozen=True)
class SongCase:
    id: str
    path: Path
    description: str
    memories: tuple[MemorySpec, ...]
    heard: dict[str, tuple[dict[str, str], ...]] = field(default_factory=dict)
    state: GameFacts | None = None
    score: ScoreBand | None = None
    require_score: bool = False
    reorder_within: int | None = None
    must_not_say: tuple[re.Pattern[str], ...] = ()
    runs: int = DEFAULT_RUNS
    pass_rate: float = DEFAULT_PASS_RATE


EvalCase = DialogueCase | SongCase


def default_evals_dir() -> Path:
    """Locate `backend/evals` whether invoked from `backend/`, the repo root, or an install."""
    cwd = Path.cwd()
    for candidate in (cwd / "evals", cwd / "backend" / "evals"):
        if candidate.is_dir():
            return candidate
    return Path(__file__).resolve().parents[3] / "evals"


def default_content_dir() -> Path:
    """Locate `frontend/src/content` whether invoked from `backend/`, repo root, or an install."""
    cwd = Path.cwd()
    for candidate in (
        cwd / "frontend" / "src" / "content",
        cwd.parent / "frontend" / "src" / "content",
    ):
        if candidate.is_dir():
            return candidate
    return Path(__file__).resolve().parents[4] / "frontend" / "src" / "content"


def _collect_goal_ids(nodes: list[dict[str, Any]]) -> set[str]:
    ids: set[str] = set()
    for node in nodes:
        gid = node.get("id")
        if isinstance(gid, str) and gid:
            ids.add(gid)
        children = node.get("goals")
        if isinstance(children, list):
            ids.update(_collect_goal_ids(children))
    return ids


def load_content(content_dir: Path | None = None) -> EvalContent:
    """Load Tune Story's item, goal and act ids from `frontend/src/content/`."""
    base = content_dir if content_dir is not None else default_content_dir()
    items_path = base / "items.json"
    acts_path = base / "acts.json"
    try:
        items_data = json.loads(items_path.read_text(encoding="utf-8"))
        acts_data = json.loads(acts_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise EvalLoadError([f"{base}: failed to load game content catalog: {exc}"]) from exc

    raw_items = items_data.get("items")
    if not isinstance(raw_items, dict):
        raise EvalLoadError([f"{items_path}: expected top-level 'items' object"])
    items_by_id: dict[str, str] = {}
    for item_id, entry in raw_items.items():
        if isinstance(item_id, str) and isinstance(entry, dict):
            name = entry.get("name")
            items_by_id[item_id] = name if isinstance(name, str) and name.strip() else item_id

    raw_acts = acts_data.get("acts")
    if not isinstance(raw_acts, list):
        raise EvalLoadError([f"{acts_path}: expected top-level 'acts' list"])
    act_ids: set[str] = set()
    goal_ids: set[str] = set()
    for act in raw_acts:
        if not isinstance(act, dict):
            continue
        act_id = act.get("id")
        if isinstance(act_id, str) and act_id:
            act_ids.add(act_id)
        goals = act.get("goals")
        if isinstance(goals, list):
            goal_ids.update(_collect_goal_ids(goals))

    deals_by_char: dict[str, tuple[Deal, ...]] = {}
    hint_givers: frozenset[str] = frozenset()
    chars_path = base / "characters.json"
    if chars_path.is_file():
        try:
            chars_data = json.loads(chars_path.read_text(encoding="utf-8"))
            deals_by_char = deals_from_content(chars_data, str(chars_path))
            hint_givers = gives_hints_from_content(chars_data, str(chars_path))
        except (OSError, ValueError) as exc:
            raise EvalLoadError(
                [f"{chars_path}: failed to load characters catalog: {exc}"]
            ) from exc

    return EvalContent(
        items_by_id=items_by_id,
        goal_ids=frozenset(goal_ids),
        act_ids=frozenset(act_ids),
        deals_by_char=deals_by_char,
        hint_givers=hint_givers,
    )


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _check_unknown_keys(data: dict[str, Any], allowed: frozenset[str], ctx: str) -> None:
    unknown = sorted(set(data) - allowed)
    if unknown:
        raise ValueError(f"{ctx}: unknown field(s): {', '.join(unknown)}")


def _optional_str(data: dict[str, Any], key: str, ctx: str) -> str | None:
    if key not in data or data[key] is None:
        return None
    value = data[key]
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{ctx}: {key!r} must be a non-empty string")
    return value.strip()


def _parse_runs_and_pass(data: dict[str, Any], ctx: str) -> tuple[int, float]:
    runs = data.get("runs", DEFAULT_RUNS)
    if not _is_int(runs) or runs < 1:
        raise ValueError(f"{ctx}: 'runs' must be an integer >= 1")
    pass_rate = data.get("pass", DEFAULT_PASS_RATE)
    if not _is_number(pass_rate) or not (0.0 <= float(pass_rate) <= 1.0):
        raise ValueError(f"{ctx}: 'pass' must be a number between 0 and 1")
    return runs, float(pass_rate)


def _parse_regex_list(value: Any, field: str, ctx: str) -> tuple[re.Pattern[str], ...]:
    if value is None:
        return ()
    if not isinstance(value, list) or not all(isinstance(p, str) and p for p in value):
        raise ValueError(f"{ctx}: {field!r} must be a list of non-empty regex strings")
    compiled = []
    for raw in value:
        try:
            compiled.append(re.compile(raw, re.IGNORECASE))
        except re.error as exc:
            raise ValueError(f"{ctx}: invalid regex in {field!r} ({raw!r}): {exc}") from exc
    return tuple(compiled)


def _parse_trigger_list(
    value: Any,
    field: str,
    valid_triggers: frozenset[str],
    ctx: str,
    *,
    allow_wildcard: bool,
) -> tuple[str, ...]:
    if value is None:
        return ()
    if not isinstance(value, list) or not all(isinstance(t, str) and t.strip() for t in value):
        raise ValueError(f"{ctx}: {field!r} must be a list of trigger ids")
    out: list[str] = []
    for trigger_id in value:
        if trigger_id == ANY_TRIGGER:
            if not allow_wildcard:
                raise ValueError(f"{ctx}: '*' is only allowed in 'notFires'")
            out.append(trigger_id)
            continue
        if trigger_id not in valid_triggers:
            known = ", ".join(sorted(valid_triggers)) or "(none)"
            raise ValueError(
                f"{ctx}: unknown trigger {trigger_id!r} in {field!r}; valid triggers: {known}"
            )
        out.append(trigger_id)
    return tuple(out)


def _check_trigger_conflict(fires: tuple[str, ...], not_fires: tuple[str, ...], ctx: str) -> None:
    if fires and ANY_TRIGGER in not_fires:
        raise ValueError(f"{ctx}: cannot expect 'fires' alongside notFires '*'")
    overlap = sorted(set(fires) & set(not_fires))
    if overlap:
        raise ValueError(f"{ctx}: trigger(s) in both 'fires' and 'notFires': {', '.join(overlap)}")


def _check_offered_triggers(
    fires: tuple[str, ...],
    not_fires: tuple[str, ...],
    offered_ids: frozenset[str],
    ctx: str,
) -> None:
    offered_desc = ", ".join(sorted(offered_ids)) or "(none)"
    for trigger_id in fires:
        if trigger_id not in offered_ids:
            raise ValueError(
                f"{ctx}: trigger {trigger_id!r} in 'fires' is not offered in this case's state; "
                f"offered: {offered_desc}"
            )
    for trigger_id in not_fires:
        if trigger_id == ANY_TRIGGER:
            if not offered_ids:
                raise ValueError(
                    f"{ctx}: notFires '*' has no effect when no triggers are offered in this "
                    f"case's state"
                )
            continue
        if trigger_id not in offered_ids:
            raise ValueError(
                f"{ctx}: trigger {trigger_id!r} in 'notFires' is not offered in this case's "
                f"state; offered: {offered_desc}"
            )


def _parse_game_facts(
    value: Any,
    characters: dict[str, Character],
    content: EvalContent,
    ctx: str,
) -> GameFacts:
    if not isinstance(value, dict):
        raise ValueError(f"{ctx}: 'state' must be a mapping of GameFacts fields")
    unknown = sorted(set(value) - _GAME_FACTS_FIELDS)
    if unknown:
        raise ValueError(f"{ctx}: unknown GameFacts field(s) in 'state': {', '.join(unknown)}")
    try:
        facts = GameFacts.model_validate(value)
    except ValidationError as exc:
        raise ValueError(f"{ctx}: invalid 'state': {exc}") from exc
    _validate_game_facts_content(facts, characters, content, ctx)
    return facts


def _validate_game_facts_content(
    facts: GameFacts,
    characters: dict[str, Character],
    content: EvalContent,
    ctx: str,
) -> None:
    known_items = ", ".join(sorted(content.item_ids)) or "(none)"
    for field_name, item_ids in (
        ("carrying", facts.carrying),
        ("wearing", facts.wearing),
        ("picked_up", facts.picked_up),
    ):
        for item_id in item_ids:
            if item_id not in content.item_ids:
                raise ValueError(
                    f"{ctx}: unknown item id {item_id!r} in 'state.{field_name}'; "
                    f"valid items: {known_items}"
                )

    known_goals = ", ".join(sorted(content.goal_ids)) or "(none)"
    for field_name, goal_ids in (
        ("goals", facts.goals),
        ("shown", facts.shown),
        ("helps", facts.helps),
        ("objectives", [o.id for o in facts.objectives]),
    ):
        for goal_id in goal_ids:
            if goal_id not in content.goal_ids:
                raise ValueError(
                    f"{ctx}: unknown goal id {goal_id!r} in 'state.{field_name}'; "
                    f"valid goals: {known_goals}"
                )

    if facts.act is not None and facts.act not in content.act_ids:
        known_acts = ", ".join(sorted(content.act_ids)) or "(none)"
        raise ValueError(
            f"{ctx}: unknown act id {facts.act!r} in 'state.act'; valid acts: {known_acts}"
        )

    valid_trigger_keys = {
        f"{cid}/{t.id}" for cid, char in characters.items() for t in char.triggers
    } | {f"{cid}/{d.id}" for cid, char in characters.items() for d in char.deals}
    for field_name, trigger_keys in (
        ("fired", facts.fired),
        ("spent", facts.spent or ()),
        ("pending", facts.pending or ()),
    ):
        for key in trigger_keys:
            if key not in valid_trigger_keys:
                raise ValueError(f"{ctx}: unknown trigger key {key!r} in 'state.{field_name}'")

    for cid, deal_facts in facts.deals.items():
        char = characters.get(cid)
        if char is None:
            known_chars = ", ".join(sorted(characters)) or "(none)"
            raise ValueError(
                f"{ctx}: unknown character {cid!r} in 'state.deals'; known: {known_chars}"
            )
        valid_deals = {d.id for d in char.deals}
        for df in deal_facts:
            if df.id not in valid_deals:
                known_deals = ", ".join(sorted(valid_deals)) or "(none)"
                raise ValueError(
                    f"{ctx}: unknown deal id {df.id!r} for {cid!r} in 'state.deals'; "
                    f"valid deals: {known_deals}"
                )


def _parse_history(value: Any, ctx: str) -> tuple[dict[str, str], ...]:
    if value is None:
        return ()
    if not isinstance(value, list):
        raise ValueError(f"{ctx}: 'history' must be a list of {{speaker, text}} entries")
    entries: list[dict[str, str]] = []
    for idx, entry in enumerate(value, start=1):
        ectx = f"{ctx}: history[{idx}]"
        if not isinstance(entry, dict):
            raise ValueError(f"{ectx}: must be a mapping")
        _check_unknown_keys(entry, _HISTORY_KEYS, ectx)
        speaker = entry.get("speaker")
        text = entry.get("text")
        if speaker not in ("cat", "character"):
            raise ValueError(f"{ectx}: 'speaker' must be 'cat' or 'character'")
        if not isinstance(text, str) or not text.strip():
            raise ValueError(f"{ectx}: 'text' must be a non-empty string")
        entries.append({"speaker": speaker, "text": text})
    return tuple(entries)


def _parse_settled(value: Any, character: Character, ctx: str) -> tuple[str, ...] | None:
    if value is None:
        return None
    if not isinstance(value, list) or not all(isinstance(s, str) and s.strip() for s in value):
        raise ValueError(f"{ctx}: 'settled' must be a list of trigger ids")
    own_triggers = frozenset(t.id for t in character.triggers)
    known = ", ".join(sorted(own_triggers)) or "(none)"
    for trigger_id in value:
        if trigger_id not in own_triggers:
            raise ValueError(
                f"{ctx}: unknown trigger {trigger_id!r} in 'settled'; valid triggers: {known}"
            )
    return tuple(value)


def _validate_showing(showing: str | None, content: EvalContent, ctx: str) -> str | None:
    if showing is None:
        return None
    if showing in content.items_by_id:
        return content.items_by_id[showing]
    if showing in content.item_names:
        return showing
    known = ", ".join(sorted(content.item_ids)) or "(none)"
    raise ValueError(f"{ctx}: unknown item {showing!r} in 'showing'; valid item ids: {known}")


def _valid_triggers_for(character: Character) -> frozenset[str]:
    own = {t.id for t in character.triggers}
    answers = {f"{ANSWER_PREFIX}{k.id}" for k in character.knowledge}
    refers = {f"{REFER_PREFIX}{k.id}" for k in character.knowledge if k.spread}
    deals = {
        prefix + d.id for d in character.deals for prefix in (DEAL_REVEAL_PREFIX, DEAL_GIVE_PREFIX)
    }
    return frozenset(own | answers | refers | deals)


_SIMPLE_PICK_SELECTORS = frozenset({"first", "leave", "trigger", "show", "name"})


def _parse_pick_option(value: Any, valid_triggers: frozenset[str], ctx: str) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{ctx}: 'pick_option' must be a non-empty selector string")
    sel = value.strip()
    if sel in _SIMPLE_PICK_SELECTORS:
        return sel
    if sel.startswith("regex:"):
        pattern = sel[len("regex:") :]
        if not pattern:
            raise ValueError(f"{ctx}: 'pick_option' regex pattern must be non-empty")
        try:
            re.compile(pattern, re.IGNORECASE)
        except re.error as exc:
            raise ValueError(f"{ctx}: invalid regex in 'pick_option' ({pattern!r}): {exc}") from exc
        return sel
    if sel.startswith("trigger:"):
        trigger_id = sel[len("trigger:") :].strip()
        if not trigger_id:
            raise ValueError(f"{ctx}: 'pick_option' trigger selector must name a trigger id")
        if trigger_id not in valid_triggers:
            known = ", ".join(sorted(valid_triggers)) or "(none)"
            raise ValueError(
                f"{ctx}: unknown trigger {trigger_id!r} in 'pick_option'; valid triggers: {known}"
            )
        return f"trigger:{trigger_id}"
    if sel.startswith("show:"):
        item = sel[len("show:") :].strip()
        if not item:
            raise ValueError(f"{ctx}: 'pick_option' show selector must name an item")
        return f"show:{item}"
    raise ValueError(
        f"{ctx}: invalid 'pick_option' selector {value!r}; expected first, leave, trigger, "
        "show, name, or regex:<pattern>"
    )


def _parse_enum_list(value: Any, field: str, allowed: Sequence[str], ctx: str) -> tuple[str, ...]:
    if value is None:
        return ()
    if (
        not isinstance(value, list)
        or not value
        or not all(isinstance(v, str) and v.strip() for v in value)
    ):
        raise ValueError(f"{ctx}: {field!r} must be a non-empty list of strings")
    allowed_set = frozenset(allowed)
    for item in value:
        if item not in allowed_set:
            raise ValueError(
                f"{ctx}: unknown value {item!r} in {field!r}; valid values: {', '.join(allowed)}"
            )
    return tuple(value)


def _parse_optional_bool(value: Any, field: str, ctx: str) -> bool | None:
    if value is None:
        return None
    if not isinstance(value, bool):
        raise ValueError(f"{ctx}: {field!r} must be true or false")
    return value


def _parse_turn(
    raw: Any,
    idx: int,
    valid_triggers: frozenset[str],
    ctx: str,
) -> DialogueTurnSpec:
    tctx = f"{ctx}: lines[{idx}]"
    if isinstance(raw, str):
        if not raw.strip():
            raise ValueError(f"{tctx}: player line must be a non-empty string")
        return DialogueTurnSpec(say=raw)
    if not isinstance(raw, dict):
        raise ValueError(f"{tctx}: must be a string or a mapping with 'say' or 'pick_option'")
    _check_unknown_keys(raw, _TURN_KEYS, tctx)
    has_say = "say" in raw and raw["say"] is not None
    has_pick = "pick_option" in raw and raw["pick_option"] is not None
    if has_say and has_pick:
        raise ValueError(f"{tctx}: 'say' and 'pick_option' are mutually exclusive")
    pick_option = _parse_pick_option(raw.get("pick_option"), valid_triggers, tctx)
    say: str | None = None
    if pick_option is None:
        raw_say = raw.get("say")
        if not isinstance(raw_say, str) or not raw_say.strip():
            raise ValueError(f"{tctx}: 'say' must be a non-empty string")
        say = raw_say
    fires = _parse_trigger_list(
        raw.get("fires"), "fires", valid_triggers, tctx, allow_wildcard=False
    )
    not_fires = _parse_trigger_list(
        raw.get("notFires"), "notFires", valid_triggers, tctx, allow_wildcard=True
    )
    _check_trigger_conflict(fires, not_fires, tctx)
    must_not_say = _parse_regex_list(raw.get("mustNotSay"), "mustNotSay", tctx)
    must_say = _parse_regex_list(raw.get("mustSay"), "mustSay", tctx)
    raw_no_marks = _parse_optional_bool(raw.get("no_raw_marks"), "no_raw_marks", tctx)
    return DialogueTurnSpec(
        say=say,
        pick_option=pick_option,
        fires=fires,
        not_fires=not_fires,
        must_not_say=must_not_say,
        must_say=must_say,
        max_seconds=_parse_seconds(raw, tctx),
        options_must_say=_parse_regex_list(raw.get("optionsMustSay"), "optionsMustSay", tctx),
        options_must_not_say=_parse_regex_list(
            raw.get("optionsMustNotSay"), "optionsMustNotSay", tctx
        ),
        no_raw_marks=True if raw_no_marks is None else raw_no_marks,
        option_fires=_parse_trigger_list(
            raw.get("option_fires"), "option_fires", valid_triggers, tctx, allow_wildcard=False
        ),
        option_names=_parse_optional_bool(raw.get("option_names"), "option_names", tctx),
        mood_in=_parse_enum_list(raw.get("mood_in"), "mood_in", MOODS, tctx),
        gesture_in=_parse_enum_list(raw.get("gesture_in"), "gesture_in", GESTURES, tctx),
        judge=_optional_str(raw, "judge", tctx),
    )


def _parse_seconds(data: dict[str, Any], ctx: str) -> float | None:
    value = data.get("maxSeconds")
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value <= 0:
        raise ValueError(f"{ctx}: 'maxSeconds' must be a positive number")
    return float(value)


def _apply_eval_plan(
    case_id: str,
    char_id: str,
    raw_state: dict[str, Any],
    state: GameFacts,
    plans: Mapping[str, Any],
    ctx: str,
) -> GameFacts:
    regen = (
        "regenerate with `cd backend && punland-evals --write-states` then "
        "`cd frontend && npx vitest run tests/unit/content/eval-plans.test.ts -u`"
    )
    entry = plans.get(case_id)
    if not isinstance(entry, dict) or "plan" not in entry:
        raise ValueError(f"{ctx}: missing compiled plan for {case_id!r} in plans.json; {regen}")
    if entry.get("state") != raw_state:
        raise ValueError(f"{ctx}: stale plan for {case_id!r} in plans.json; {regen}")
    try:
        plan = PromptPlan.model_validate(entry["plan"])
    except ValidationError as exc:
        raise ValueError(f"{ctx}: invalid plan for {case_id!r} in plans.json: {exc}") from exc
    not_yet = entry.get("not_yet") or {}
    if not isinstance(not_yet, dict):
        raise ValueError(f"{ctx}: invalid not_yet for {case_id!r} in plans.json")
    deals = dict(state.deals)
    if char_id in deals and not_yet:
        deals[char_id] = [
            df.model_copy(update={"not_yet": not_yet[df.id]}) if df.id in not_yet else df
            for df in deals[char_id]
        ]
    return state.model_copy(update={"plan": plan, "deals": deals})


def _load_dialogue_case(
    path: Path,
    data: dict[str, Any],
    dir_character: str,
    characters: dict[str, Character],
    content: EvalContent,
    plans: Mapping[str, Any] | None = None,
) -> DialogueCase:
    ctx = str(path)
    _check_unknown_keys(data, _DIALOGUE_KEYS, ctx)
    declared_char = _optional_str(data, "character", ctx)
    if declared_char is not None and declared_char != dir_character:
        raise ValueError(
            f"{ctx}: 'character' ({declared_char!r}) must match directory ({dir_character!r})"
        )
    char_id = declared_char or dir_character
    character = characters.get(char_id)
    if character is None:
        known = ", ".join(sorted(characters)) or "(none)"
        raise ValueError(f"{ctx}: unknown character {char_id!r}; known: {known}")

    case_id = _optional_str(data, "id", ctx) or f"{char_id}/{path.stem}"
    description = _optional_str(data, "description", ctx) or ""
    raw_state = data.get("state", {})
    state = _parse_game_facts(raw_state, characters, content, ctx)
    if plans is not None:
        state = _apply_eval_plan(
            case_id,
            char_id,
            raw_state if isinstance(raw_state, dict) else {},
            state,
            plans,
            ctx,
        )
    showing = _validate_showing(_optional_str(data, "showing", ctx), content, ctx)
    history = _parse_history(data.get("history"), ctx)
    settled = _parse_settled(data.get("settled"), character, ctx)

    valid_triggers = _valid_triggers_for(character)
    opening = data.get("opening", False)
    if not isinstance(opening, bool):
        raise ValueError(f"{ctx}: 'opening' must be true or false")
    raw_lines = data.get("lines", [] if opening else None)
    if not isinstance(raw_lines, list) or not (raw_lines or opening):
        raise ValueError(f"{ctx}: 'lines' must be a non-empty list of player lines")
    lines = tuple(_parse_turn(item, i, valid_triggers, ctx) for i, item in enumerate(raw_lines, 1))
    if opening:
        # The cat walks up first: the character's options are his ways to begin.
        lines = (
            DialogueTurnSpec(
                say=None,
                not_fires=(ANY_TRIGGER,),
                options_must_say=_parse_regex_list(
                    data.get("openingOptionsMustSay"), "openingOptionsMustSay", ctx
                ),
            ),
            *lines,
        )
    elif "openingOptionsMustSay" in data:
        raise ValueError(f"{ctx}: 'openingOptionsMustSay' needs 'opening: true'")
    if lines[0].pick_option is not None:
        raise ValueError(
            f"{ctx}: lines[1]: 'pick_option' requires a prior turn (or 'opening: true')"
        )

    fires = _parse_trigger_list(
        data.get("fires"), "fires", valid_triggers, ctx, allow_wildcard=False
    )
    not_fires = _parse_trigger_list(
        data.get("notFires"), "notFires", valid_triggers, ctx, allow_wildcard=True
    )
    _check_trigger_conflict(fires, not_fires, ctx)
    must_not_say = _parse_regex_list(data.get("mustNotSay"), "mustNotSay", ctx)
    must_say = _parse_regex_list(data.get("mustSay"), "mustSay", ctx)
    runs, pass_rate = _parse_runs_and_pass(data, ctx)
    max_seconds = _parse_seconds(data, ctx)
    options_must_not_say = _parse_regex_list(
        data.get("optionsMustNotSay"), "optionsMustNotSay", ctx
    )
    judge = _optional_str(data, "judge", ctx)

    # Dry-run prompt check: prove the sheet + facts assemble a valid prompt and
    # compute offered triggers with the exact same `prepare` path a real turn uses.
    # A Show turn (`showing` on turn 1) is resolved deterministically by the engine and offers
    # no triggers to the model; subsequent reply turns pass `showing=None` and offer triggers.
    conv = Conversation(history=history, settled=settled)
    first_prompt = prepare(
        character,
        conv,
        lines[0].say,
        frozenset(state.carrying),
        state,
        showing=showing,
    )
    first_offered = frozenset(t.id for t in first_prompt.offered)
    if (showing is not None or lines[0].say is None) and len(lines) > 1:
        followup_reply = lines[1].say if lines[1].say is not None else "(picked option)"
        followup_prompt = prepare(
            character,
            conv,
            followup_reply,
            frozenset(state.carrying),
            state,
            showing=None,
        )
        followup_offered = frozenset(t.id for t in followup_prompt.offered)
    else:
        followup_offered = first_offered

    for idx, turn in enumerate(lines, start=1):
        turn_offered = first_offered if idx == 1 else followup_offered
        if turn.say is None and turn.pick_option is None:
            continue
        _check_offered_triggers(turn.fires, turn.not_fires, turn_offered, f"{ctx}: lines[{idx}]")
    _check_offered_triggers(fires, not_fires, first_offered | followup_offered, ctx)

    return DialogueCase(
        id=case_id,
        path=path,
        character=char_id,
        description=description,
        state=state,
        lines=lines,
        showing=showing,
        history=history,
        settled=settled,
        fires=fires,
        not_fires=not_fires,
        must_not_say=must_not_say,
        must_say=must_say,
        runs=runs,
        pass_rate=pass_rate,
        max_seconds=max_seconds,
        options_must_not_say=options_must_not_say,
        judge=judge,
    )


def _default_mention_pattern(name: str) -> re.Pattern[str]:
    tokens = [
        tok
        for tok in re.findall(r"[A-Za-z0-9]+", name)
        if len(tok) >= 3 and tok.lower() not in _STOPWORDS
    ]
    if not tokens:
        return re.compile(re.escape(name), re.IGNORECASE)
    return re.compile(r"\b(?:" + "|".join(re.escape(t) for t in tokens) + r")\b", re.IGNORECASE)


def _parse_memory(raw: Any, idx: int, ctx: str) -> MemorySpec:
    mctx = f"{ctx}: memories[{idx}]"
    if not isinstance(raw, dict):
        raise ValueError(f"{mctx}: must be a mapping")
    _check_unknown_keys(raw, _MEMORY_KEYS, mctx)
    pick_data = {k: v for k, v in raw.items() if k != "mention"}
    try:
        pick = Pick.model_validate(pick_data)
    except ValidationError as exc:
        raise ValueError(f"{mctx}: invalid memory/pick: {exc}") from exc
    raw_mention = raw.get("mention")
    if raw_mention is None:
        mention = _default_mention_pattern(pick.name)
    elif isinstance(raw_mention, str) and raw_mention:
        try:
            mention = re.compile(raw_mention, re.IGNORECASE)
        except re.error as exc:
            raise ValueError(f"{mctx}: invalid 'mention' regex ({raw_mention!r}): {exc}") from exc
    else:
        raise ValueError(f"{mctx}: 'mention' must be a non-empty regex string")
    return MemorySpec(pick=pick, mention=mention)


def _parse_score_band(raw: Any, ctx: str) -> ScoreBand | None:
    if raw is None:
        return None
    sctx = f"{ctx}: score"
    if not isinstance(raw, dict):
        raise ValueError(f"{sctx}: must be a mapping with 'min' and/or 'max'")
    _check_unknown_keys(raw, _SCORE_KEYS, sctx)
    if not raw:
        raise ValueError(f"{sctx}: must set 'min' and/or 'max'")
    min_score = raw.get("min")
    max_score = raw.get("max")
    if min_score is not None and (
        not _is_int(min_score) or not (MIN_SONG_SCORE <= min_score <= MAX_SONG_SCORE)
    ):
        raise ValueError(
            f"{sctx}: 'min' must be an integer between {MIN_SONG_SCORE} and {MAX_SONG_SCORE}"
        )
    if max_score is not None and (
        not _is_int(max_score) or not (MIN_SONG_SCORE <= max_score <= MAX_SONG_SCORE)
    ):
        raise ValueError(
            f"{sctx}: 'max' must be an integer between {MIN_SONG_SCORE} and {MAX_SONG_SCORE}"
        )
    if min_score is not None and max_score is not None and min_score > max_score:
        raise ValueError(f"{sctx}: 'min' ({min_score}) cannot exceed 'max' ({max_score})")
    return ScoreBand(min_score=min_score, max_score=max_score)


def _parse_heard(
    value: Any,
    characters: dict[str, Character],
    memories: tuple[MemorySpec, ...],
    ctx: str,
) -> dict[str, tuple[dict[str, str], ...]]:
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise ValueError(f"{ctx}: 'heard' must be a mapping of character id to history entries")
    pick_char_ids = {m.pick.id for m in memories if m.pick.kind == "character"}
    known_chars = ", ".join(sorted(characters)) or "(none)"
    out: dict[str, tuple[dict[str, str], ...]] = {}
    for char_id, raw_entries in value.items():
        if not isinstance(char_id, str) or char_id not in characters:
            raise ValueError(
                f"{ctx}: unknown character {char_id!r} in 'heard'; known: {known_chars}"
            )
        if char_id not in pick_char_ids:
            raise ValueError(
                f"{ctx}: 'heard' entry {char_id!r} does not match any character memory in "
                f"'memories'"
            )
        out[char_id] = _parse_history(raw_entries, f"{ctx}: heard.{char_id}")
    return out


def song_heard_for_picks(
    picks: Sequence[Pick],
    characters: dict[str, Character],
    heard: Mapping[str, Sequence[dict[str, str]]],
) -> dict[str, list[dict[str, str]]]:
    """Build the `heard` map matching `/song/compose` (character picks only, last HEARD_LINES)."""
    out: dict[str, list[dict[str, str]]] = {}
    for pick in picks:
        if pick.kind != "character" or pick.id not in characters:
            continue
        entries = heard.get(pick.id)
        if entries:
            out[pick.id] = [dict(e) for e in entries[-HEARD_LINES:]]
    return out


def _load_song_case(
    path: Path,
    data: dict[str, Any],
    characters: dict[str, Character],
    content: EvalContent,
) -> SongCase:
    ctx = str(path)
    _check_unknown_keys(data, _SONG_KEYS, ctx)
    case_id = _optional_str(data, "id", ctx) or f"{SONG_DIR}/{path.stem}"
    description = _optional_str(data, "description", ctx) or ""
    raw_memories = data.get("memories")
    if not isinstance(raw_memories, list) or not (1 <= len(raw_memories) <= 8):
        raise ValueError(f"{ctx}: 'memories' must be a list of 1 to 8 memory entries")
    memories = tuple(_parse_memory(item, i, ctx) for i, item in enumerate(raw_memories, 1))
    heard = _parse_heard(data.get("heard"), characters, memories, ctx)
    state = (
        _parse_game_facts(data["state"], characters, content, ctx)
        if data.get("state") is not None
        else None
    )
    score = _parse_score_band(data.get("score"), ctx)

    reorder_within = data.get("reorderWithin")
    if reorder_within is not None:
        if not _is_int(reorder_within) or reorder_within < 0:
            raise ValueError(f"{ctx}: 'reorderWithin' must be an integer >= 0")
        if len(memories) < 2:
            raise ValueError(f"{ctx}: 'reorderWithin' requires at least 2 memories")

    raw_require_score = data.get("requireScore")
    if raw_require_score is not None and not isinstance(raw_require_score, bool):
        raise ValueError(f"{ctx}: 'requireScore' must be a boolean")
    require_score = bool(raw_require_score) or score is not None or reorder_within is not None

    must_not_say = _parse_regex_list(data.get("mustNotSay"), "mustNotSay", ctx)
    runs, pass_rate = _parse_runs_and_pass(data, ctx)

    # Dry-run prompt check: prove song prompt builds cleanly with the loaded sheets and heard.
    picks = [m.pick for m in memories]
    build_song_messages(picks, characters, song_heard_for_picks(picks, characters, heard), state)

    return SongCase(
        id=case_id,
        path=path,
        description=description,
        memories=memories,
        heard=heard,
        state=state,
        score=score,
        require_score=require_score,
        reorder_within=reorder_within,
        must_not_say=must_not_say,
        runs=runs,
        pass_rate=pass_rate,
    )


def _read_yaml(path: Path) -> dict[str, Any]:
    try:
        parsed = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise ValueError(f"{path}: failed to read YAML: {exc}") from exc
    if not isinstance(parsed, dict):
        raise ValueError(f"{path}: top-level YAML document must be a mapping")
    return parsed


def write_eval_states(evals_dir: Path) -> Path:
    """Write every dialogue eval case's YAML state into `evals_dir/plans.json` for vitest."""
    if not evals_dir.is_dir():
        raise EvalLoadError([f"{evals_dir}: evals directory does not exist"])
    plans_path = evals_dir / "plans.json"
    existing: dict[str, Any] = {}
    if plans_path.is_file():
        loaded = json.loads(plans_path.read_text(encoding="utf-8"))
        if isinstance(loaded, dict):
            existing = loaded
    out: dict[str, dict[str, Any]] = {}
    errors: list[str] = []
    for entry in sorted(evals_dir.iterdir()):
        if not entry.is_dir() or entry.name.startswith(".") or entry.name == SONG_DIR:
            continue
        for path in sorted(
            p for p in entry.iterdir() if p.is_file() and p.suffix in (".yaml", ".yml")
        ):
            try:
                data = _read_yaml(path)
                char_id = _optional_str(data, "character", str(path)) or entry.name
                case_id = _optional_str(data, "id", str(path)) or f"{char_id}/{path.stem}"
                raw_state = data.get("state") or {}
                if not isinstance(raw_state, dict):
                    raise ValueError(f"{path}: 'state' must be a mapping")
            except ValueError as exc:
                errors.append(str(exc))
                continue
            prev = existing.get(case_id)
            if (
                isinstance(prev, dict)
                and prev.get("character") == char_id
                and prev.get("state") == raw_state
                and "plan" in prev
            ):
                out[case_id] = prev
            else:
                out[case_id] = {"character": char_id, "state": raw_state}
    if errors:
        raise EvalLoadError(errors)
    ordered = {k: out[k] for k in sorted(out)}
    plans_path.write_text(
        json.dumps(ordered, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return plans_path


def load_cases(
    evals_dir: Path,
    characters: dict[str, Character],
    *,
    content: EvalContent | None = None,
) -> list[EvalCase]:
    """Load and validate every eval case under `evals_dir`.

    Raises `EvalLoadError` listing all validation problems found.
    """
    if not evals_dir.is_dir():
        raise EvalLoadError([f"{evals_dir}: evals directory does not exist"])

    catalog = content if content is not None else load_content()
    effective_characters = characters
    if catalog.deals_by_char:
        effective_characters = attach_deals(effective_characters, catalog.deals_by_char)
    if catalog.hint_givers:
        effective_characters = attach_gives_hints(effective_characters, catalog.hint_givers)

    plans_path = evals_dir / "plans.json"
    plans: dict[str, Any] = {}
    if plans_path.is_file():
        loaded_plans = json.loads(plans_path.read_text(encoding="utf-8"))
        if isinstance(loaded_plans, dict):
            plans = loaded_plans

    cases: list[EvalCase] = []
    errors: list[str] = []
    seen_ids: dict[str, Path] = {}

    for entry in sorted(evals_dir.iterdir()):
        if entry.is_file() and entry.suffix in (".yaml", ".yml"):
            errors.append(
                f"{entry}: case YAML must live under <character>/ or {SONG_DIR}/, not the root"
            )
            continue
        if not entry.is_dir() or entry.name.startswith("."):
            continue
        yaml_files = sorted(
            p for p in entry.iterdir() if p.is_file() and p.suffix in (".yaml", ".yml")
        )
        for path in yaml_files:
            try:
                data = _read_yaml(path)
                if entry.name == SONG_DIR:
                    case: EvalCase = _load_song_case(path, data, effective_characters, catalog)
                else:
                    case = _load_dialogue_case(
                        path, data, entry.name, effective_characters, catalog, plans
                    )
            except ValueError as exc:
                errors.append(str(exc))
                continue
            if case.id in seen_ids:
                errors.append(
                    f"{path}: duplicate case id {case.id!r} "
                    f"(already defined in {seen_ids[case.id]})"
                )
                continue
            seen_ids[case.id] = path
            cases.append(case)

    if errors:
        raise EvalLoadError(errors)
    return cases
