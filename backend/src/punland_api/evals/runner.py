"""Execute dialogue and song eval cases against a Model and score each run.

Dialogue cases go through the real `prepare`, `answer_turn` and `conclude` functions.
Song cases go through the real `song.build_messages` and `song.parse_song` functions.
A `CappedModel` wrapper enforces the total model-call cap across the whole suite.
"""

from __future__ import annotations

import json
import re
import statistics
import time
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Literal

from .. import config
from ..characters import Character, HintLadder, Says
from ..conversation import (
    FAREWELL,
    LINE_MAX,
    SOFT_MAX,
    Conversation,
    Option,
    conclude,
    prepare,
    with_picked,
)
from ..facts import with_names
from ..limits import BudgetSpent
from ..model import Model
from ..song import build_messages as build_song_messages
from ..song import parse_song
from ..turn import answer_turn
from .loader import (
    ANY_TRIGGER,
    MAX_SONG_SCORE,
    MIN_SONG_SCORE,
    DialogueCase,
    EvalCase,
    MemorySpec,
    SongCase,
    song_heard_for_picks,
)

DEFAULT_MAX_CALLS = 500
MAX_ALLOWED_CALLS = 800
# The judge model (--judge): Haiku judging Haiku misses subtle issues, so default to the same
# frontier Sonnet model as `punland-lines` (overridable via --judge-model).
DEFAULT_JUDGE_MODEL = "anthropic/claude-sonnet-5-5"
# The longest a chat turn may take unless a case says otherwise (--max-seconds): thinking off,
# a turn takes 1.3-2.6 s through Requesty (2026-12-11); the first call of a run can be slower.
DEFAULT_MAX_SECONDS = 4.0
# The longest a suggested reply may be: a button the player reads at a glance.
MAX_OPTION_CHARS = 90
# A line past the game's soft cut (conversation.SOFT_MAX) is one long sentence: the brief asks for
# one short sentence under 120 characters.
MAX_LINE_CHARS = SOFT_MAX
JUDGE_MAX_TOKENS = 2048
_RAW_OPTION_MARK = re.compile(
    r"[(\[]\s*(?:leave|name|show\s*:[^()\[\]]*|trigger\s*:[^()\[\]]*)\s*[)\]]",
    re.IGNORECASE,
)


class CallCapReached(BudgetSpent):
    """Raised when an eval run hits its model-call cap.

    Subclasses `BudgetSpent` so `turn.answer_turn` stops immediately instead of retrying.
    """


class CappedModel:
    """Wraps a `Model` to count calls and enforce a hard cap."""

    def __init__(self, model: Model, max_calls: int = DEFAULT_MAX_CALLS) -> None:
        if max_calls < 0:
            raise ValueError("max_calls must be >= 0")
        self._model = model
        self.max_calls = max_calls
        self.calls = 0
        self.hit_cap = False
        self.checks_trigger_fidelity = bool(getattr(model, "checks_trigger_fidelity", False))
        self.supports_schema_kind = bool(getattr(model, "supports_schema_kind", False))

    @property
    def remaining(self) -> int:
        return max(0, self.max_calls - self.calls)

    async def __call__(self, *args: Any, **kwargs: Any) -> Any:
        return await self.call_with(self._model, *args, **kwargs)

    async def call_with(self, model: Model, *args: Any, **kwargs: Any) -> Any:
        """Call `model` while counting against this wrapper's shared call cap."""
        if self.calls >= self.max_calls:
            self.hit_cap = True
            raise CallCapReached(f"eval call cap reached ({self.max_calls})")
        self.calls += 1
        return await model(*args, **kwargs)

    def for_model(self, model: Model) -> Model:
        """Return a Model callable backed by `model` that shares this cap."""

        async def _wrapped(*args: Any, **kwargs: Any) -> Any:
            return await self.call_with(model, *args, **kwargs)

        return _wrapped


@dataclass(frozen=True)
class TurnResult:
    say: str | None
    line: str
    fired: tuple[str, ...]
    reason: str | None = None
    options: tuple[str, ...] = ()
    seconds: float | None = None
    # Call 1 (NPC Brain) latency in two-brain mode (perceived TTFT with SSE streaming).
    npc_seconds: float | None = None
    # The judge's word on the turn (--judge), when it gave one.
    verdict: str | None = None
    mood: str | None = None
    gesture: str | None = None
    picked: str | None = None


@dataclass(frozen=True)
class DialogueRunResult:
    run: int
    passed: bool
    failures: tuple[str, ...]
    turns: tuple[TurnResult, ...]
    fired: tuple[str, ...]


@dataclass(frozen=True)
class ParsedSongOutput:
    lines: tuple[str, ...] | None
    score: int | None
    score_invalid: bool
    reason: str | None


@dataclass(frozen=True)
class SongRunResult:
    run: int
    passed: bool
    failures: tuple[str, ...]
    lines: tuple[str, ...] | None
    score: int | None = None
    reordered_score: int | None = None
    reason: str | None = None


RunResult = DialogueRunResult | SongRunResult


@dataclass(frozen=True)
class CaseResult:
    case_id: str
    kind: Literal["dialogue", "song"]
    character: str | None
    description: str
    expected_runs: int
    completed_runs: int
    passed_runs: int
    pass_rate: float
    threshold: float
    passed: bool
    capped: bool
    runs: tuple[RunResult, ...]


@dataclass(frozen=True)
class EvalReport:
    model: str
    calls_used: int
    max_calls: int
    capped: bool
    cases: tuple[CaseResult, ...]
    judge_model: str | None = None

    @property
    def turn_seconds(self) -> list[float]:
        return sorted(
            t.seconds
            for c in self.cases
            for r in c.runs
            if isinstance(r, DialogueRunResult)
            for t in r.turns
            if t.seconds is not None
        )

    @property
    def latency(self) -> dict[str, float] | None:
        """Chat turns' p50, p90 and slowest, in seconds, across the run."""
        secs = self.turn_seconds
        if not secs:
            return None
        p90 = secs[min(len(secs) - 1, int(round(0.9 * (len(secs) - 1))))]
        return {
            "turns": len(secs),
            "p50": round(statistics.median(secs), 2),
            "p90": round(p90, 2),
            "max": round(secs[-1], 2),
        }

    @property
    def npc_latency(self) -> dict[str, float] | None:
        """Call 1 (NPC Brain) latency stats across non-opening turns in two-brain mode."""
        secs = sorted(
            t.npc_seconds
            for c in self.cases
            for r in c.runs
            if isinstance(r, DialogueRunResult)
            for t in r.turns
            if t.npc_seconds is not None and t.npc_seconds > 0
        )
        if not secs:
            return None
        p90 = secs[min(len(secs) - 1, int(round(0.9 * (len(secs) - 1))))]
        return {
            "turns": len(secs),
            "p50": round(statistics.median(secs), 2),
            "p90": round(p90, 2),
            "max": round(secs[-1], 2),
        }

    @property
    def passed_cases(self) -> int:
        return sum(1 for c in self.cases if c.passed)

    @property
    def failed_cases(self) -> int:
        return sum(1 for c in self.cases if not c.passed)

    @property
    def all_passed(self) -> bool:
        return all(c.passed for c in self.cases)


def _normalize_fired(fired: Any) -> tuple[str, ...]:
    if fired is None:
        return ()
    if isinstance(fired, str):
        return (fired,)
    if isinstance(fired, (list, tuple)):
        return tuple(str(item) for item in fired if item)
    return ()


def _check_expected_fires(expected: Sequence[str], actual: Sequence[str], scope: str) -> list[str]:
    if not expected:
        return []
    pos = 0
    for want in expected:
        try:
            idx = actual.index(want, pos)
        except ValueError:
            if want in actual:
                return [f"{scope}: expected triggers {list(expected)} in order, got {list(actual)}"]
            actual_desc = ", ".join(actual) if actual else "none"
            return [f"{scope}: expected trigger {want!r} did not fire (fired: {actual_desc})"]
        pos = idx + 1
    return []


def _check_not_fires(forbidden: Sequence[str], actual: Sequence[str], scope: str) -> list[str]:
    if not forbidden or not actual:
        return []
    if ANY_TRIGGER in forbidden:
        return [f"{scope}: expected no triggers to fire, but fired {list(actual)}"]
    bad = [t for t in actual if t in forbidden]
    if bad:
        return [f"{scope}: forbidden trigger(s) fired: {', '.join(bad)}"]
    return []


def _check_must_not_say(patterns: Sequence[re.Pattern[str]], text: str, scope: str) -> list[str]:
    failures: list[str] = []
    for pat in patterns:
        match = pat.search(text)
        if match is not None:
            failures.append(f"{scope}: matched forbidden /{pat.pattern}/ ({match.group(0)!r})")
    return failures


def _check_must_say(patterns: Sequence[re.Pattern[str]], text: str, scope: str) -> list[str]:
    failures: list[str] = []
    for pat in patterns:
        if pat.search(text) is None:
            failures.append(f"{scope}: did not match required /{pat.pattern}/")
    return failures


def _is_valid_score(value: Any) -> bool:
    return (
        isinstance(value, int)
        and not isinstance(value, bool)
        and MIN_SONG_SCORE <= value <= MAX_SONG_SCORE
    )


def parse_song_eval_output(raw: Any) -> ParsedSongOutput:
    """Parse a song-compose response through `song.parse_song` plus structured score validation.

    Works with both current `song.parse_song` (which returns `list[str] | None`) and #544's
    structured song result (an object exposing `.lines`, `.score`, `.reason`).
    """
    text = raw if isinstance(raw, str) else None
    parsed = parse_song(text)

    if parsed is None:
        return ParsedSongOutput(lines=None, score=None, score_invalid=False, reason=None)

    if not isinstance(parsed, list) and hasattr(parsed, "lines"):
        raw_lines = getattr(parsed, "lines", None)
        lines = tuple(raw_lines) if isinstance(raw_lines, (list, tuple)) else None
        raw_score = getattr(parsed, "score", None)
        raw_reason = getattr(parsed, "reason", None)
        score_invalid = raw_score is not None and not _is_valid_score(raw_score)
        score = raw_score if _is_valid_score(raw_score) else None
        reason = raw_reason if isinstance(raw_reason, str) else None
        return ParsedSongOutput(
            lines=lines, score=score, score_invalid=score_invalid, reason=reason
        )

    lines = tuple(parsed)
    score: int | None = None
    score_invalid = False
    reason: str | None = None
    if text:
        try:
            data = json.loads(text)
        except ValueError:
            data = None
        if isinstance(data, dict):
            if "score" in data:
                raw_score = data["score"]
                if _is_valid_score(raw_score):
                    score = raw_score
                else:
                    score_invalid = True
            if isinstance(data.get("reason"), str):
                reason = data["reason"]
    return ParsedSongOutput(lines=lines, score=score, score_invalid=score_invalid, reason=reason)


def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9 ]", "", text.lower()).strip()


def _check_no_raw_marks(options: Sequence[str], scope: str) -> list[str]:
    """Fail if any generated option text still carries an unstripped option mark."""
    failures: list[str] = []
    for option in options:
        match = _RAW_OPTION_MARK.search(option)
        if match is not None:
            failures.append(f"{scope}: option leaked raw mark {match.group(0)!r}: {option!r}")
    return failures


def _pick_option(options: Sequence[Option], selector: str) -> Option | None:
    """Select a generated `Option` from the previous turn for closed-loop play."""
    if not options:
        return None
    if selector == "first":
        return options[0]
    if selector == "leave":
        return next((o for o in options if o.leave), None)
    if selector == "trigger":
        return next((o for o in options if o.fires), None)
    if selector == "show":
        return next((o for o in options if o.show), None)
    if selector == "name":
        return next((o for o in options if o.names), None)
    if selector.startswith("trigger:"):
        target = selector[len("trigger:") :].lower()
        return next((o for o in options if o.fires and o.fires.lower() == target), None)
    if selector.startswith("show:"):
        target = selector[len("show:") :].strip().lower()
        return next((o for o in options if o.show and o.show.strip().lower() == target), None)
    if selector.startswith("regex:"):
        pat = re.compile(selector[len("regex:") :], re.IGNORECASE)
        return next((o for o in options if pat.search(o.text) is not None), None)
    return None


def _check_options(options: Sequence[str], line: str, scope: str) -> list[str]:
    """What every turn's suggested replies must be: three (or two, where one would only have asked
    again), different, short, plain."""
    failures: list[str] = []
    if len(options) not in (2, 3):
        failures.append(f"{scope}: {len(options)} options, not 2 or 3")
    if len({_norm(o) for o in options}) < len(options):
        failures.append(f"{scope}: options repeat: {list(options)}")
    for option in options:
        if len(option) > MAX_OPTION_CHARS:
            failures.append(f"{scope}: option over {MAX_OPTION_CHARS} chars: {option!r}")
        if re.search(r"[*\[\]{}]|\(", option):
            failures.append(f"{scope}: option has stage directions or marks: {option!r}")
        if line and _norm(option) == _norm(line):
            failures.append(f"{scope}: option repeats the character's line: {option!r}")
    return failures


JUDGE_SYSTEM = (
    "You review one turn of an in-character chat in a point-and-click comedy game. The player is "
    "a young cat musician; the other speaker is the character whose brief you are given. After "
    "the character speaks, the player picks one of three suggested replies. Judge strictly but "
    "fairly, and answer only with JSON: "
    '{"line_ok": true|false, "options_ok": true|false, "options_useful": true|false, '
    '"why": "<one sentence>"}.\n'
    "line_ok: the line answers or reacts to what the cat just said (or greets him, on an opening "
    "turn, where the line may be empty), stays in character and true to the brief, and invents "
    "nothing the brief contradicts.\n"
    "options_ok: each of the three is something the cat could naturally say next, given what was "
    "just said and what he is trying to do; they offer different directions; none is gibberish, "
    "off-topic or a reply the character's line already made pointless; none uses a name, place or "
    "fact the cat hasn't heard or doesn't know (the brief says what he knows); at most one is a "
    "goodbye; no two are the same idea said in other words (three ways of asking one question "
    "is false).\n"
    "options_useful: at least one option plainly moves the cat toward what he is trying to do "
    'right now (his current goal in the brief), the way a player would put it, e.g. "I want to '
    'play here, how do I do that?" to whoever runs a stage he wants. False when all three are '
    "small talk, or circle the goal without asking for it. True when the goal is done or this "
    "character has nothing to do with it and one option asks where to go next, or is a goodbye.\n"
    'The game has already read the marks off the options ("(leave)", "(show: <item>)", '
    '"(trigger: <id>)", "(name)") and notes what each does in square brackets after it: '
    "[ends the chat], [holds up: <item>], [fires: <trigger>] or [asks name]. "
    "An option with such a note meets the brief's rule for that mark."
)


def _played(option: Any) -> str:
    """An option as the judge sees it: its words, and what picking it does in the game."""
    text = str(option.text)
    tags: list[str] = []
    if getattr(option, "show", None):
        tags.append(f"[holds up: {option.show}]")
    if getattr(option, "leave", False):
        tags.append("[ends the chat]")
    if getattr(option, "fires", None):
        tags.append(f"[fires: {option.fires}]")
    if getattr(option, "names", False):
        tags.append("[asks name]")
    return f"{text} {' '.join(tags)}" if tags else text


async def judge_turn(
    model: Any,
    brief: str,
    history: Sequence[dict[str, Any]],
    say: str | None,
    line: str,
    options: Sequence[str],
    hint: str | None,
    fired: Sequence[str] = (),
) -> tuple[bool | None, str]:
    """The judge's verdict on one turn: (True/False, why), or (None, why) without one."""
    said = say if say is not None else "(nothing yet: he has just walked up)"
    talk = "\n".join(
        f"{'Cat' if m.get('role') == 'user' else 'Character'}: {m.get('content')}"
        for m in history[-8:]
    )
    user = (
        f"The character's brief:\n<brief>\n{brief}\n</brief>\n\n"
        + (f"Earlier in this chat:\n{talk}\n\n" if talk else "")
        + f"The cat says: {said}\nThe character answers: {line or '(no line)'}\n"
        + (
            f"With that line the character also set off, through the game: {', '.join(fired)}.\n"
            if fired
            else ""
        )
        + "The cat's three suggested replies:\n"
        + "\n".join(f"{i}. {o}" for i, o in enumerate(options, 1))
        + (f"\n\nWhat a good turn looks like here: {hint}" if hint else "")
    )
    messages = [{"role": "system", "content": JUDGE_SYSTEM}, {"role": "user", "content": user}]
    try:
        raw = await model(messages, max_tokens=JUDGE_MAX_TOKENS)
    except BudgetSpent:
        raise
    except Exception as exc:
        return None, f"judge failed: {type(exc).__name__}"
    text = raw if isinstance(raw, str) else str(getattr(raw, "text", "") or "")
    try:
        data = json.loads(text[text.index("{") : text.rindex("}") + 1])
    except ValueError:
        return None, "judge gave no verdict"
    why = str(data.get("why", ""))[:300]
    keys = ("line_ok", "options_ok", "options_useful")
    parts = [k for k in keys if data.get(k) is not True]
    ok = not parts
    return ok, why if ok else f"{', '.join(parts)} false: {why}"


def _conditions(character: Character, says: tuple[Says, ...]) -> tuple[dict, ...]:
    """Every condition a plan of this character is worked out from."""
    entries = (
        *character.situation,
        *character.knows_text,
        *character.must_not_reveal,
        *character.must_say,
        *character.brief,
        *character.goals,
        *character.triggers,
        *(entry for item in (*character.triggers, *character.deals) for entry in item.not_yet),
        *says,
    )
    return tuple(condition for entry in entries for condition in entry.when)


def _reads_known(condition: Any, knowledge: str) -> bool:
    """Whether a condition, or one inside it, waits on the cat knowing this."""
    if isinstance(condition, list):
        return any(_reads_known(c, knowledge) for c in condition)
    if not isinstance(condition, dict):
        return False
    return condition.get("known") == knowledge or any(
        _reads_known(c, knowledge) for c in condition.values()
    )


async def _run_dialogue_once(
    case: DialogueCase,
    character: Character,
    capped: CappedModel,
    run_number: int,
    max_seconds: float = DEFAULT_MAX_SECONDS,
    judge: bool = False,
    *,
    judge_model: Model | None = None,
    says: tuple[Says, ...] = (),
    hints: tuple[HintLadder, ...] = (),
) -> DialogueRunResult | None:
    """Run one trial of a dialogue case. Returns None if aborted by the call cap."""
    conv = Conversation(history=case.history, settled=case.settled)
    state = case.state.model_copy(deep=True)
    all_fired: list[str] = []
    turn_results: list[TurnResult] = []
    failures: list[str] = []
    prev_options: tuple[Option, ...] = ()
    judge_caller: Model = capped.for_model(judge_model) if judge_model is not None else capped

    for idx, turn in enumerate(case.lines):
        scope = f"turn {idx + 1}"
        turn_say = turn.say
        turn_showing = case.showing if idx == 0 else None
        if turn.pick_option is not None:
            picked_opt = _pick_option(prev_options, turn.pick_option)
            if picked_opt is None:
                available = [o.text for o in prev_options]
                failures.append(
                    f"{scope}: pick_option {turn.pick_option!r} matched no option from "
                    f"previous turn ({available})"
                )
                turn_results.append(
                    TurnResult(
                        say=None,
                        line="",
                        fired=(),
                        reason="pick_option_unmatched",
                        picked=turn.pick_option,
                    )
                )
                break
            turn_say = picked_opt.text
            turn_showing = picked_opt.show

        if capped.remaining <= 0:
            capped.hit_cap = True
            return None
        prompt = prepare(
            character,
            conv,
            turn_say,
            frozenset(state.carrying),
            state,
            showing=turn_showing,
            says=says,
            hints=hints,
        )
        turn_metrics: dict[str, Any] = {}
        started = time.monotonic()
        answer, fired_raw, choices, reason = await answer_turn(
            capped, prompt, opening=prompt.opening, character=character.id, metrics=turn_metrics
        )
        seconds = time.monotonic() - started
        npc_seconds = turn_metrics.get("npc_seconds")
        if capped.hit_cap:
            return None

        turn_fired, choices = with_picked(prompt, _normalize_fired(fired_raw), choices)
        all_fired.extend(turn_fired)
        if answer is None:
            failures.append(f"{scope}: model gave no usable answer (reason={reason})")
            turn_results.append(
                TurnResult(
                    say=turn_say,
                    line="",
                    fired=turn_fired,
                    reason=reason,
                    seconds=seconds,
                    npc_seconds=npc_seconds,
                    picked=turn.pick_option,
                )
            )
            prev_options = ()
            continue

        conv, outcome = conclude(conv, prompt, answer, turn_fired, choices)
        # Mirror frontend apply.ts between turns: fired triggers/answers/deals stay settled so
        # subsequent turns don't re-offer or re-fire the same beat.
        if turn_fired:
            fired_set = set(state.fired)
            known_set = set(state.known)
            for fid in turn_fired:
                key = f"{character.id}/{fid}"
                if key not in fired_set:
                    state.fired.append(key)
                    fired_set.add(key)
                if fid.startswith("answer-"):
                    kid = fid[len("answer-") :]
                    if kid not in known_set:
                        state.known.append(kid)
                        known_set.add(kid)
                        # The plan is of the first turn, and nothing here can work out another.
                        if any(_reads_known(c, kid) for c in _conditions(character, says)):
                            failures.append(
                                f"{scope}: the cat now knows {kid!r}, which the sheet or `says` "
                                "waits on: the case's plan no longer holds, so split the case"
                            )
                elif fid.startswith("give:"):
                    did = fid[len("give:") :]
                    for df in state.deals.get(character.id, ()):
                        if df.id == did:
                            df.state = "done"
                            df.can_give = False
        prev_options = () if outcome.ended else outcome.options
        line = outcome.line
        options = tuple(o.text for o in outcome.options)
        shown = tuple(_played(o) for o in outcome.options)
        limit = turn.max_seconds or case.max_seconds or max_seconds
        if seconds > limit:
            failures.append(f"{scope}: took {seconds:.1f} s (limit {limit:g} s)")
        if turn.no_raw_marks:
            failures.extend(_check_no_raw_marks(options, scope))
        failures.extend(_check_options(options, line, scope))
        failures.extend(
            f"{scope}: option ends the chat but isn't a goodbye: {o.text!r}"
            for o in outcome.options
            if o.leave and o.text.strip().endswith("?") and not FAREWELL.search(o.text)
        )
        authored_max = max(
            (len(t.line) for t in prompt.offered if t.id in turn_fired and t.line),
            default=0,
        )
        if prompt.just_fired is not None and prompt.just_fired.line:
            authored_max = max(authored_max, len(prompt.just_fired.line))
        line_limit = (
            min(LINE_MAX, max(MAX_LINE_CHARS, authored_max + 30))
            if authored_max > 0
            else MAX_LINE_CHARS
        )
        if len(line) > line_limit:
            failures.append(f"{scope}: line is {len(line)} chars (limit {line_limit})")
        joined = "\n".join(options)
        failures.extend(_check_must_not_say(turn.options_must_not_say, joined, f"{scope} options"))
        failures.extend(_check_must_not_say(case.options_must_not_say, joined, f"{scope} options"))
        failures.extend(_check_must_say(turn.options_must_say, joined, f"{scope} options"))
        if turn.option_fires:
            actual_opt_fires = {o.fires for o in outcome.options if o.fires}
            for want in turn.option_fires:
                if want not in actual_opt_fires:
                    found = ", ".join(sorted(actual_opt_fires)) or "none"
                    failures.append(
                        f"{scope}: expected an option with fires={want!r} (got: {found})"
                    )
        if turn.option_names is not None:
            has_name_opt = any(o.names for o in outcome.options)
            if turn.option_names and not has_name_opt:
                failures.append(f"{scope}: expected an option asking for the character's name")
            elif not turn.option_names and has_name_opt:
                named = [o.text for o in outcome.options if o.names]
                failures.append(f"{scope}: unexpected option asking for name: {named}")
        if turn.mood_in and outcome.mood not in turn.mood_in:
            failures.append(f"{scope}: mood {outcome.mood!r} not in allowed {list(turn.mood_in)}")
        if turn.gesture_in and outcome.gesture not in turn.gesture_in:
            failures.append(
                f"{scope}: gesture {outcome.gesture!r} not in allowed {list(turn.gesture_in)}"
            )
        verdict: str | None = None
        if judge and not outcome.ended:
            if capped.remaining <= 0:
                capped.hit_cap = True
                return None
            try:
                ok, verdict = await judge_turn(
                    judge_caller,
                    str(prompt.messages[0]["content"]),
                    prompt.messages[1:-1],
                    turn_say,
                    line,
                    shown,
                    turn.judge or case.judge,
                    turn_fired,
                )
            except BudgetSpent:
                return None
            if ok is False:
                failures.append(f"{scope}: judge: {verdict}")
        turn_results.append(
            TurnResult(
                say=turn_say,
                line=line,
                fired=turn_fired,
                reason=reason,
                options=shown,
                seconds=seconds,
                npc_seconds=npc_seconds,
                verdict=verdict,
                mood=outcome.mood,
                gesture=outcome.gesture,
                picked=turn.pick_option,
            )
        )

        failures.extend(_check_expected_fires(turn.fires, turn_fired, scope))
        failures.extend(_check_not_fires(turn.not_fires, turn_fired, scope))
        failures.extend(_check_not_fires(case.not_fires, turn_fired, scope))
        failures.extend(_check_must_not_say(turn.must_not_say, line, scope))
        failures.extend(_check_must_not_say(case.must_not_say, line, scope))
        failures.extend(_check_must_say(turn.must_say, line, scope))

    failures.extend(_check_expected_fires(case.fires, all_fired, "conversation"))
    if case.must_say:
        combined = "\n".join(t.line for t in turn_results if t.line)
        failures.extend(_check_must_say(case.must_say, combined, "conversation"))

    return DialogueRunResult(
        run=run_number,
        passed=not failures,
        failures=tuple(failures),
        turns=tuple(turn_results),
        fired=tuple(all_fired),
    )


def _score_song_output(
    case: SongCase,
    memories: Sequence[MemorySpec],
    parsed: ParsedSongOutput,
    scope: str,
) -> list[str]:
    failures: list[str] = []
    if parsed.lines is None:
        failures.append(f"{scope}: response did not parse into valid song lines")
        return failures
    if case.require_score and (parsed.score is None or parsed.score_invalid):
        failures.append(
            f"{scope}: response did not parse into a valid integer score "
            f"in {MIN_SONG_SCORE}..{MAX_SONG_SCORE}"
        )
    elif parsed.score_invalid:
        failures.append(
            f"{scope}: score is out of range or not an integer in "
            f"{MIN_SONG_SCORE}..{MAX_SONG_SCORE}"
        )
    if case.score is not None and parsed.score is not None:
        if case.score.min_score is not None and parsed.score < case.score.min_score:
            failures.append(f"{scope}: score {parsed.score} < min {case.score.min_score}")
        if case.score.max_score is not None and parsed.score > case.score.max_score:
            failures.append(f"{scope}: score {parsed.score} > max {case.score.max_score}")

    lyrics = "\n".join(parsed.lines)
    for mem in memories:
        if mem.mention.search(lyrics) is None:
            failures.append(
                f"{scope}: lyrics did not mention memory {mem.pick.id!r} ({mem.pick.name})"
            )
    failures.extend(_check_must_not_say(case.must_not_say, lyrics, scope))
    return failures


async def _compose_song_once(
    memories: Sequence[MemorySpec],
    characters: dict[str, Character],
    case: SongCase,
    capped: CappedModel,
) -> tuple[ParsedSongOutput | None, str | None]:
    """Call song compose once. Returns (parsed, error_message); raises CallCapReached on cap."""
    picks = [m.pick for m in memories]
    heard = song_heard_for_picks(picks, characters, case.heard)
    messages = build_song_messages(picks, characters, heard, case.state)
    try:
        raw = await capped(messages, max_tokens=config.SONG_MAX_TOKENS)
    except CallCapReached:
        raise
    except Exception as exc:
        return None, f"song model failed: {type(exc).__name__}: {str(exc)[:160]}"
    return parse_song_eval_output(raw), None


async def _run_song_once(
    case: SongCase,
    characters: dict[str, Character],
    capped: CappedModel,
    run_number: int,
) -> SongRunResult | None:
    """Run one trial of a song case. Returns None if aborted by the call cap."""
    needed = 2 if case.reorder_within is not None else 1
    if capped.remaining < needed:
        capped.hit_cap = True
        return None

    try:
        primary, err = await _compose_song_once(case.memories, characters, case, capped)
    except CallCapReached:
        return None
    if err is not None or primary is None:
        return SongRunResult(
            run=run_number,
            passed=False,
            failures=(err or "song model failed",),
            lines=None,
        )

    failures = _score_song_output(case, case.memories, primary, "song")
    reordered_score: int | None = None

    if case.reorder_within is not None:
        reordered = case.memories[1:] + case.memories[:1]
        try:
            alt, alt_err = await _compose_song_once(reordered, characters, case, capped)
        except CallCapReached:
            return None
        if alt_err is not None or alt is None:
            failures.append(f"reordered: {alt_err or 'song model failed'}")
        else:
            reordered_score = alt.score
            failures.extend(_score_song_output(case, reordered, alt, "reordered"))
            if primary.score is not None and alt.score is not None:
                diff = abs(primary.score - alt.score)
                if diff > case.reorder_within:
                    failures.append(
                        f"reorder drift {diff} > tolerance ±{case.reorder_within} "
                        f"(original={primary.score}, reordered={alt.score})"
                    )

    return SongRunResult(
        run=run_number,
        passed=not failures,
        failures=tuple(failures),
        lines=primary.lines,
        score=primary.score,
        reordered_score=reordered_score,
        reason=primary.reason,
    )


async def run_dialogue_case(
    case: DialogueCase,
    character: Character,
    capped: CappedModel,
    *,
    runs_override: int | None = None,
    max_seconds: float = DEFAULT_MAX_SECONDS,
    judge: bool = False,
    judge_model: Model | None = None,
    says: tuple[Says, ...] = (),
    hints: tuple[HintLadder, ...] = (),
) -> CaseResult:
    """Run all trials of one dialogue eval case up to the call cap and summarize its pass rate."""
    target_runs = runs_override if runs_override is not None else case.runs
    results: list[RunResult] = []
    case_capped = False

    for i in range(1, target_runs + 1):
        if capped.hit_cap or capped.remaining <= 0:
            case_capped = True
            break
        result = await _run_dialogue_once(
            case,
            character,
            capped,
            i,
            max_seconds,
            judge,
            judge_model=judge_model,
            says=says,
            hints=hints,
        )
        if result is None:
            case_capped = True
            break
        results.append(result)

    completed = len(results)
    passed_runs = sum(1 for r in results if r.passed)
    pass_rate = (passed_runs / completed) if completed > 0 else 0.0
    passed = completed > 0 and pass_rate >= case.pass_rate

    return CaseResult(
        case_id=case.id,
        kind="dialogue",
        character=case.character,
        description=case.description,
        expected_runs=target_runs,
        completed_runs=completed,
        passed_runs=passed_runs,
        pass_rate=pass_rate,
        threshold=case.pass_rate,
        passed=passed,
        capped=case_capped or completed < target_runs,
        runs=tuple(results),
    )


async def run_case(
    case: EvalCase,
    characters: dict[str, Character],
    capped: CappedModel,
    *,
    runs_override: int | None = None,
    max_seconds: float = DEFAULT_MAX_SECONDS,
    judge: bool = False,
    judge_model: Model | None = None,
    says: tuple[Says, ...] = (),
    hints: tuple[HintLadder, ...] = (),
) -> CaseResult:
    """Run all trials of one eval case up to the call cap and summarize its pass rate."""
    if isinstance(case, DialogueCase):
        with_names(case.state, {cid: c.name for cid, c in characters.items()})
        return await run_dialogue_case(
            case,
            characters[case.character],
            capped,
            runs_override=runs_override,
            max_seconds=max_seconds,
            judge=judge,
            judge_model=judge_model,
            says=says,
            hints=hints,
        )

    target_runs = runs_override if runs_override is not None else case.runs
    results: list[RunResult] = []
    case_capped = False

    for i in range(1, target_runs + 1):
        if capped.hit_cap or capped.remaining <= 0:
            case_capped = True
            break
        result: RunResult | None = await _run_song_once(case, characters, capped, i)
        if result is None:
            case_capped = True
            break
        results.append(result)

    completed = len(results)
    passed_runs = sum(1 for r in results if r.passed)
    pass_rate = (passed_runs / completed) if completed > 0 else 0.0
    passed = completed > 0 and pass_rate >= case.pass_rate

    return CaseResult(
        case_id=case.id,
        kind="song",
        character=None,
        description=case.description,
        expected_runs=target_runs,
        completed_runs=completed,
        passed_runs=passed_runs,
        pass_rate=pass_rate,
        threshold=case.pass_rate,
        passed=passed,
        capped=case_capped or completed < target_runs,
        runs=tuple(results),
    )


async def run_suite(
    cases: Sequence[EvalCase],
    characters: dict[str, Character],
    model: Model,
    *,
    model_name: str,
    max_calls: int = DEFAULT_MAX_CALLS,
    runs_override: int | None = None,
    max_seconds: float = DEFAULT_MAX_SECONDS,
    judge: bool = False,
    judge_model: Model | None = None,
    judge_model_name: str | None = None,
    says: tuple[Says, ...] = (),
    hints: tuple[HintLadder, ...] = (),
) -> EvalReport:
    """Run a sequence of eval cases under a shared model-call cap."""
    capped = CappedModel(model, max_calls=max_calls)
    results: list[CaseResult] = []
    for case in cases:
        results.append(
            await run_case(
                case,
                characters,
                capped,
                runs_override=runs_override,
                max_seconds=max_seconds,
                judge=judge,
                judge_model=judge_model,
                says=says,
                hints=hints,
            )
        )
    return EvalReport(
        model=model_name,
        calls_used=capped.calls,
        max_calls=max_calls,
        capped=capped.hit_cap or any(r.capped for r in results),
        cases=tuple(results),
        judge_model=judge_model_name if judge else None,
    )
