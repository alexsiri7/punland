"""Execute dialogue and song eval cases against a Model and score each run.

Dialogue cases go through the real `prepare`, `answer_turn` and `conclude` functions.
Song cases go through the real `song.build_messages` and `song.parse_song` functions.
A `CappedModel` wrapper enforces the total model-call cap across the whole suite.
"""

from __future__ import annotations

import json
import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Literal

from .. import config
from ..characters import Character
from ..conversation import Conversation, conclude, prepare
from ..dialogue import answer_turn
from ..limits import BudgetSpent
from ..model import Model
from ..song import build_messages as build_song_messages
from ..song import parse_song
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

DEFAULT_MAX_CALLS = 200
MAX_ALLOWED_CALLS = 500


class CallCapReached(BudgetSpent):
    """Raised when an eval run hits its model-call cap.

    Subclasses `BudgetSpent` so `dialogue.answer_turn` stops immediately instead of retrying.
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

    @property
    def remaining(self) -> int:
        return max(0, self.max_calls - self.calls)

    async def __call__(self, *args: Any, **kwargs: Any) -> Any:
        if self.calls >= self.max_calls:
            self.hit_cap = True
            raise CallCapReached(f"eval call cap reached ({self.max_calls})")
        self.calls += 1
        return await self._model(*args, **kwargs)


@dataclass(frozen=True)
class TurnResult:
    say: str
    line: str
    fired: tuple[str, ...]
    reason: str | None = None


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


async def _run_dialogue_once(
    case: DialogueCase,
    character: Character,
    capped: CappedModel,
    run_number: int,
) -> DialogueRunResult | None:
    """Run one trial of a dialogue case. Returns None if aborted by the call cap."""
    conv = Conversation(history=case.history, settled=case.settled)
    all_fired: list[str] = []
    turn_results: list[TurnResult] = []
    failures: list[str] = []

    for idx, turn in enumerate(case.lines):
        if capped.remaining <= 0:
            capped.hit_cap = True
            return None
        scope = f"turn {idx + 1}"
        prompt = prepare(
            character,
            conv,
            turn.say,
            frozenset(case.state.carrying),
            case.state,
            showing=case.showing if idx == 0 else None,
        )
        answer, fired_raw, reason = await answer_turn(
            capped, prompt, opening=False, character=character.id
        )
        if capped.hit_cap:
            return None

        turn_fired = _normalize_fired(fired_raw)
        all_fired.extend(turn_fired)
        if answer is None:
            failures.append(f"{scope}: model gave no usable answer (reason={reason})")
            turn_results.append(TurnResult(say=turn.say, line="", fired=turn_fired, reason=reason))
            continue

        conclude_fired = (
            fired_raw
            if isinstance(fired_raw, str) or fired_raw is None
            else (turn_fired[0] if turn_fired else None)
        )
        conv, outcome = conclude(conv, prompt, answer, conclude_fired)
        line = outcome.line
        turn_results.append(TurnResult(say=turn.say, line=line, fired=turn_fired, reason=reason))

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


async def run_case(
    case: EvalCase,
    characters: dict[str, Character],
    capped: CappedModel,
    *,
    runs_override: int | None = None,
) -> CaseResult:
    """Run all trials of one eval case up to the call cap and summarize its pass rate."""
    target_runs = runs_override if runs_override is not None else case.runs
    results: list[RunResult] = []
    case_capped = False

    for i in range(1, target_runs + 1):
        if capped.hit_cap or capped.remaining <= 0:
            case_capped = True
            break
        if isinstance(case, DialogueCase):
            result: RunResult | None = await _run_dialogue_once(
                case, characters[case.character], capped, i
            )
        else:
            result = await _run_song_once(case, characters, capped, i)
        if result is None:
            case_capped = True
            break
        results.append(result)

    completed = len(results)
    passed_runs = sum(1 for r in results if r.passed)
    pass_rate = (passed_runs / completed) if completed > 0 else 0.0
    passed = completed > 0 and pass_rate >= case.pass_rate
    kind: Literal["dialogue", "song"] = "dialogue" if isinstance(case, DialogueCase) else "song"
    character = case.character if isinstance(case, DialogueCase) else None

    return CaseResult(
        case_id=case.id,
        kind=kind,
        character=character,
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
) -> EvalReport:
    """Run a sequence of eval cases under a shared model-call cap."""
    capped = CappedModel(model, max_calls=max_calls)
    results: list[CaseResult] = []
    for case in cases:
        results.append(await run_case(case, characters, capped, runs_override=runs_override))
    return EvalReport(
        model=model_name,
        calls_used=capped.calls,
        max_calls=max_calls,
        capped=capped.hit_cap or any(r.capped for r in results),
        cases=tuple(results),
    )
