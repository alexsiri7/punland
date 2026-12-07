"""Load and validate YAML model-eval cases (dialogue and song).

Cases live under `backend/evals/`:
- `<character>/*.yaml`: dialogue cases checked against the character's real sheet and `GameFacts`.
- `song/*.yaml`: song-compose / song-scoring cases checked against `song.Pick` and rubric bounds.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml
from pydantic import ValidationError

from ..characters import Character
from ..conversation import ANSWER_PREFIX, Conversation, prepare
from ..facts import GameFacts
from ..song import Pick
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
    }
)
_TURN_KEYS = frozenset({"say", "fires", "notFires", "mustNotSay", "mustSay"})
_SONG_KEYS = frozenset(
    {
        "id",
        "description",
        "memories",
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
    say: str
    fires: tuple[str, ...] = ()
    not_fires: tuple[str, ...] = ()
    must_not_say: tuple[re.Pattern[str], ...] = ()
    must_say: tuple[re.Pattern[str], ...] = ()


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


@dataclass(frozen=True)
class MemorySpec:
    pick: Pick
    mention: re.Pattern[str]


@dataclass(frozen=True)
class ScoreBand:
    min_score: int | None = None
    max_score: int | None = None


@dataclass(frozen=True)
class SongCase:
    id: str
    path: Path
    description: str
    memories: tuple[MemorySpec, ...]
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


def _parse_game_facts(value: Any, ctx: str) -> GameFacts:
    if not isinstance(value, dict):
        raise ValueError(f"{ctx}: 'state' must be a mapping of GameFacts fields")
    unknown = sorted(set(value) - _GAME_FACTS_FIELDS)
    if unknown:
        raise ValueError(f"{ctx}: unknown GameFacts field(s) in 'state': {', '.join(unknown)}")
    try:
        return GameFacts.model_validate(value)
    except ValidationError as exc:
        raise ValueError(f"{ctx}: invalid 'state': {exc}") from exc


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


def _parse_settled(value: Any, ctx: str) -> tuple[str, ...] | None:
    if value is None:
        return None
    if not isinstance(value, list) or not all(isinstance(s, str) and s.strip() for s in value):
        raise ValueError(f"{ctx}: 'settled' must be a list of trigger ids")
    return tuple(value)


def _valid_triggers_for(character: Character) -> frozenset[str]:
    own = {t.id for t in character.triggers}
    answers = {f"{ANSWER_PREFIX}{k.id}" for k in character.knowledge}
    return frozenset(own | answers)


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
        raise ValueError(f"{tctx}: must be a string or a mapping with 'say'")
    _check_unknown_keys(raw, _TURN_KEYS, tctx)
    say = raw.get("say")
    if not isinstance(say, str) or not say.strip():
        raise ValueError(f"{tctx}: 'say' must be a non-empty string")
    fires = _parse_trigger_list(
        raw.get("fires"), "fires", valid_triggers, tctx, allow_wildcard=False
    )
    not_fires = _parse_trigger_list(
        raw.get("notFires"), "notFires", valid_triggers, tctx, allow_wildcard=True
    )
    _check_trigger_conflict(fires, not_fires, tctx)
    must_not_say = _parse_regex_list(raw.get("mustNotSay"), "mustNotSay", tctx)
    must_say = _parse_regex_list(raw.get("mustSay"), "mustSay", tctx)
    return DialogueTurnSpec(
        say=say,
        fires=fires,
        not_fires=not_fires,
        must_not_say=must_not_say,
        must_say=must_say,
    )


def _load_dialogue_case(
    path: Path,
    data: dict[str, Any],
    dir_character: str,
    characters: dict[str, Character],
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
    state = _parse_game_facts(data.get("state", {}), ctx)
    showing = _optional_str(data, "showing", ctx)
    history = _parse_history(data.get("history"), ctx)
    settled = _parse_settled(data.get("settled"), ctx)

    valid_triggers = _valid_triggers_for(character)
    raw_lines = data.get("lines")
    if not isinstance(raw_lines, list) or not raw_lines:
        raise ValueError(f"{ctx}: 'lines' must be a non-empty list of player lines")
    lines = tuple(_parse_turn(item, i, valid_triggers, ctx) for i, item in enumerate(raw_lines, 1))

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

    # Dry-run prompt check: prove the sheet + facts assemble a valid prompt.
    conv = Conversation(history=history, settled=settled)
    prepare(
        character,
        conv,
        lines[0].say,
        frozenset(state.carrying),
        state,
        showing=showing,
    )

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


def _load_song_case(
    path: Path,
    data: dict[str, Any],
    characters: dict[str, Character],
) -> SongCase:
    ctx = str(path)
    _check_unknown_keys(data, _SONG_KEYS, ctx)
    case_id = _optional_str(data, "id", ctx) or f"{SONG_DIR}/{path.stem}"
    description = _optional_str(data, "description", ctx) or ""
    raw_memories = data.get("memories")
    if not isinstance(raw_memories, list) or not (1 <= len(raw_memories) <= 8):
        raise ValueError(f"{ctx}: 'memories' must be a list of 1 to 8 memory entries")
    memories = tuple(_parse_memory(item, i, ctx) for i, item in enumerate(raw_memories, 1))
    state = _parse_game_facts(data["state"], ctx) if data.get("state") is not None else None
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

    # Dry-run prompt check: prove song prompt builds cleanly with the loaded sheets.
    build_song_messages([m.pick for m in memories], characters, {}, state)

    return SongCase(
        id=case_id,
        path=path,
        description=description,
        memories=memories,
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


def load_cases(evals_dir: Path, characters: dict[str, Character]) -> list[EvalCase]:
    """Load and validate every eval case under `evals_dir`.

    Raises `EvalLoadError` listing all validation problems found.
    """
    if not evals_dir.is_dir():
        raise EvalLoadError([f"{evals_dir}: evals directory does not exist"])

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
                    case: EvalCase = _load_song_case(path, data, characters)
                else:
                    case = _load_dialogue_case(path, data, entry.name, characters)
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
