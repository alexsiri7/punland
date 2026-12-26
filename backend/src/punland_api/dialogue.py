"""POST /dialogue/turn: one improvised line from a character and three suggested replies.

The rules of the conversation are in conversation.py; this route only takes the turn from
HTTP to them and back, keeping the conversation in a DialogueStore between turns. A turn
names its game: Tune Story's characters are packaged with the backend, any other game's come
from its published bundle (bundles.py), and a game played from Annie on the dev site names its
Annie project and token, whose export holds its sheets (annie.py). The browser never sends a sheet.
"""

import asyncio
import json
import logging
import time
from collections.abc import AsyncIterator, Callable
from dataclasses import replace
from typing import Annotated, Any, Literal

import httpx
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse, Response, StreamingResponse
from pydantic import BaseModel, Field

from . import annie as annie_sheets
from . import config, limits
from .annie import AnnieSheets
from .auth import DEV, Account, SignedIn
from .bundles import GAME_ID, GAME_ID_MAX, BundleSheets, conversation_key
from .characters import TUNE_STORY, Character, HintLadder, Says
from .conversation import (
    HISTORY_LIMIT,
    Answer,
    Conversation,
    NpcAnswer,
    Outcome,
    Prompt,
    after_firing,
    build_cat_options_messages,
    conclude,
    fire_tool,
    fired_triggers,
    json_fire,
    parse_answer,
    parse_cat_options,
    parse_npc_answer,
    prepare,
    said_reveal,
    says_name,
    scripted,
    trigger_line_faithful,
    with_picked,
)
from .dialogue_store import DialogueStore, TurnAllowance
from .facts import MANY, GameFacts, Id, Name, with_names
from .limits import BudgetSpent
from .model import Model, Reply, ToolCall

# The longest reply a player may type (PUNLAND_REPLY_MAX_CHARS); the game's input has the same.
REPLY_MAX = config.REPLY_MAX_CHARS

log = logging.getLogger(__name__)


class AnnieRef(BaseModel):
    """An Annie GAME project and the game-export token the dev site was connected with."""

    project: str = Field(max_length=40, pattern=annie_sheets.PROJECT_ID)
    token: str = Field(max_length=110, pattern=annie_sheets.TOKEN_PATTERN, repr=False)


def annie_on_dev_only(annie: "AnnieRef | None", account: Account) -> None:
    """A game from Annie is played on the dev site, by its collaborators; no other site."""
    if annie is not None and account.site != DEV:
        raise HTTPException(status_code=403, detail="games from Annie play on the dev site")


def dev_only(account: Account, *, allow_local: bool = False) -> None:
    """Dev-only routes run on dev-site sessions (or local dev with test_login); never production."""
    if account.site != DEV and not allow_local:
        raise HTTPException(status_code=403, detail="dev site or local only")


class TurnRequest(BaseModel):
    # The game whose character this is; none means Tune Story.
    game: str | None = Field(default=None, max_length=GAME_ID_MAX, pattern=GAME_ID)
    character: str = Field(max_length=40)
    reply: str | None = Field(default=None, max_length=REPLY_MAX)
    # The item ids the cat carries, for the character's must_say lines.
    carrying: list[Id] = Field(default_factory=list, max_length=MANY)
    # What the game says about the player's game, for lines that hold only under conditions;
    # a game that sends none has only `carrying`.
    state: GameFacts | None = None
    # The name of the item the cat shows the character on this turn (opening or mid-chat).
    showing: Name | None = None
    # Trigger or deal id the engine already fired deterministically on this turn (e.g. from Show).
    fired: str | None = Field(default=None, max_length=130)
    # A game played straight from Annie: its sheets come from that project's export.
    annie: AnnieRef | None = None
    # On an opening, the line the character has just said out loud leading into the talk (a
    # cutscene's line before a `converse`): the cat's ways to begin answer it, and it is the
    # character's first line in the conversation's history.
    said: str | None = Field(default=None, max_length=REPLY_MAX)
    # A conversation the character ends, not the player (a `converse` with `stay`): no option
    # leaves, and the character is told the cat stays until it has finished.
    stay: bool = False


# Why a turn was answered without the model (dialogue spec, "Never silent while a character holds
# what you need"): the model failed or gave no usable answer, the account's turns for the day are
# used up, or the day's model budget (for everyone, or this client address) is spent.
Fallback = Literal["unavailable", "turns", "budget"]


class TurnDebug(BaseModel):
    """What the character was told and holds this turn: on the dev site only, for its dev mode."""

    # The brief the model was given: persona, knowledge, what it must not reveal, the facts.
    brief: str
    # The character's triggers the model could set off this turn, and those already spent.
    offered: list[str]
    settled: list[str] | None
    done: bool
    # Whether the model answered, or the line is canned (the turn's `reason` says why).
    by_model: bool
    # The stored conversation as it was before this turn: what POST /dialogue/restore puts back.
    before: dict[str, Any] | None = None


class TurnOption(BaseModel):
    text: str
    # Picking it ends the chat once the cat has said it (dialogue spec, "Options that leave or
    # show").
    leave: bool = False
    # An item the cat carries, by the name the model was told, which picking it holds up.
    show: str | None = None
    # What picking it sets off, worked out as it was made: the trigger the character sets off on
    # hearing it (fired with the answer, in `fired`), and whether the answer says the
    # character's name. Left out when it sets off neither.
    fires: str | None = None
    names: bool | None = None
    # Compatibility shim for clients loaded before #533 (old `isOption` requires boolean
    # `reaches_goal`); remove one release after #533 ships.
    reaches_goal: bool = False


class TurnAnswer(BaseModel):
    line: str
    options: list[TurnOption]
    # Compatibility shim for clients loaded before #533 (old `isDialogueTurn` requires boolean
    # `goal_reached`); remove one release after #533 ships.
    goal_reached: bool = False
    ended: bool
    # Up to 3 character triggers/deals the model set off this turn, in order (#536).
    fired: list[str] | None = None
    # Chosen values (e.g. instrument id) for fired choice deals, keyed by fired id (#552).
    choices: dict[str, str] | None = None
    # Set only on a turn the model didn't answer: the game says why, and offers what the character
    # still holds for the player.
    reason: Fallback | None = None
    # The character's internal state this turn, on the dev site only.
    debug: TurnDebug | None = None
    # How the character shows what it feels as it says the line (dialogue spec, "NPCs show how
    # they feel"): one of the moods and gestures the game plays, else left out.
    mood: str | None = None
    gesture: str | None = None
    # Evolving relational attitude toward the cat (cold/annoyed/guarded/neutral/warm/impressed/fond)
    # and whether it shifted on this turn.
    attitude: str | None = None
    attitude_changed: bool | None = None

    @classmethod
    def of(
        cls, outcome: Outcome, reason: Fallback | None = None, stay: bool = False
    ) -> "TurnAnswer":
        return cls(
            line=outcome.line,
            options=[
                TurnOption(
                    text=o.text,
                    leave=o.leave and not stay,
                    show=o.show,
                    fires=o.fires,
                    names=o.names or None,
                )
                for o in outcome.options
            ],
            ended=outcome.ended,
            fired=list(outcome.fired) if outcome.fired else None,
            choices=dict(outcome.choices) if outcome.choices else None,
            reason=reason,
            mood=outcome.mood,
            gesture=outcome.gesture,
            attitude=outcome.attitude,
            attitude_changed=True if outcome.attitude_changed else None,
        )


def debug_of(prompt: Prompt, by_model: bool, before: Conversation | None = None) -> TurnDebug:
    """The character's internal state this turn, for the dev site's dev mode."""
    brief = next((m["content"] for m in prompt.messages if m.get("role") == "system"), "")
    return TurnDebug(
        brief=str(brief),
        offered=[t.id for t in prompt.offered],
        settled=list(prompt.settled) if prompt.settled is not None else None,
        done=prompt.done,
        by_model=by_model,
        before=before.to_state() if before is not None else None,
    )


async def _call_model(
    model: Model,
    messages: list[dict[str, Any]],
    *,
    tools: list[dict[str, Any]] | None = None,
    tool_choice: str = "auto",
    schema_kind: str = "full",
    on_line_delta: Callable[[str], None] | None = None,
) -> Any:
    kwargs: dict[str, Any] = {}
    if tools is not None:
        kwargs["tools"] = tools
        if tool_choice != "auto":
            kwargs["tool_choice"] = tool_choice
    if schema_kind != "full" and getattr(model, "supports_schema_kind", False):
        kwargs["schema_kind"] = schema_kind
    if on_line_delta is not None and getattr(model, "supports_line_streaming", False):
        kwargs["on_line_delta"] = on_line_delta
    return await model(messages, **kwargs)


async def _ask_split(
    model: Model,
    prompt: Prompt,
    opening: bool,
    *,
    metrics: dict[str, Any] | None = None,
    on_npc_line: Callable[[dict[str, Any]], None] | None = None,
    on_npc_delta: Callable[[str], None] | None = None,
) -> tuple[Answer | None, tuple[str, ...], dict[str, str] | None]:
    """Two-brain turn execution: Call 1 (NPC Brain) -> Call 2 (Cat Brain).

    Opening turns skip Call 1 completely and run only Cat Brain (0% NPC-sheet leak, 1 call).
    """

    def bump_calls() -> None:
        if metrics is not None:
            metrics["calls"] = int(metrics.get("calls", 0)) + 1

    if opening:
        bump_calls()
        cat_msgs = build_cat_options_messages(prompt, npc_line="", fired_ids=())
        raw_cat = await _call_model(model, cat_msgs, schema_kind="cat_options")
        cat_text = raw_cat.text if isinstance(raw_cat, Reply) else str(raw_cat or "")
        cat_ans = parse_cat_options(cat_text) if cat_text else None
        if metrics is not None:
            metrics["npc_seconds"] = 0.0
        if cat_ans is None:
            return None, (), None
        return (
            Answer(line="", options=cat_ans.options, option_specs=cat_ans.option_specs),
            (),
            None,
        )

    if prompt.npc_messages is None:
        return None, (), None
    npc_started = time.monotonic()
    fired = []
    npc_ans: NpcAnswer | None = None
    # Stream live token deltas only when we won't need to prepend a stranger's name retroactively.
    line_delta = on_npc_delta if not prompt.asked_name else None
    if not prompt.offered:
        bump_calls()
        raw = await _call_model(
            model, prompt.npc_messages, schema_kind="npc", on_line_delta=line_delta
        )
        text = raw.text if isinstance(raw, Reply) else str(raw or "")
        npc_ans = parse_npc_answer(text, allow_long=prompt.just_fired is not None) if text else None
    else:
        tools = [fire_tool(prompt.offered)]
        bump_calls()
        reply = await _call_model(
            model,
            prompt.npc_messages,
            tools=tools,
            schema_kind="npc",
            on_line_delta=line_delta,
        )
        if not isinstance(reply, Reply):
            reply = Reply(text=str(reply))
        fired = fired_triggers(reply, prompt.offered, context_text=prompt.reply)
        inline_fired = (
            fired_triggers(in_json, prompt.offered, context_text=prompt.reply)
            if not fired and reply.text and (in_json := json_fire(reply.text)) is not None
            else []
        )
        allow_long = prompt.just_fired is not None or bool(fired) or bool(inline_fired)
        npc_ans = parse_npc_answer(reply.text, allow_long=allow_long) if reply.text else None
        if not fired and npc_ans is not None and inline_fired:
            fired = inline_fired
            if getattr(model, "checks_trigger_fidelity", False) and not trigger_line_faithful(
                npc_ans.line, fired
            ):
                npc_ans = None
            elif metrics is not None:
                metrics["trigger_path"] = "inline"
        elif fired and npc_ans is not None:
            if metrics is not None:
                metrics["trigger_path"] = "tool_1call"
        if (
            not fired
            and npc_ans is not None
            and (terms := said_reveal(npc_ans.line, prompt.offered))
        ):
            fired = fired_triggers(terms, prompt.offered, context_text=prompt.reply)
            if fired and not allow_long and reply.text:
                npc_ans = parse_npc_answer(reply.text, allow_long=True) or npc_ans
            if fired and metrics is not None:
                metrics["trigger_path"] = "said_reveal"
        if fired and npc_ans is None:
            if metrics is not None:
                metrics["trigger_path"] = "tool_2call"
            try:
                bump_calls()
                follow = await _call_model(
                    model,
                    after_firing(prompt.npc_messages, reply, fired),
                    tools=tools,
                    tool_choice="none",
                    schema_kind="npc",
                )
                text = follow.text if isinstance(follow, Reply) else str(follow or "")
                npc_ans = parse_npc_answer(text, allow_long=True) if text else None
            except Exception as exc:
                log.warning("dialogue NPC model failed after a trigger: %s", type(exc).__name__)
            if npc_ans is None:
                fallback_line = " ".join(a.trigger.line for a in fired if a.trigger.line)
                if fallback_line:
                    npc_ans = NpcAnswer(line=fallback_line)
                    if metrics is not None:
                        metrics["fallback_line"] = True

    if metrics is not None:
        metrics["npc_seconds"] = time.monotonic() - npc_started
    fired_ids = tuple(a.trigger.id for a in fired)
    choices = {a.trigger.id: a.choice for a in fired if a.choice is not None} or None
    if npc_ans is None:
        return None, fired_ids, choices

    visible_line = npc_ans.line
    if prompt.asked_name and visible_line and not says_name(prompt.asked_name, visible_line):
        visible_line = f"I'm {prompt.asked_name}. {visible_line}"

    next_attitude = npc_ans.attitude or prompt.previous_attitude
    attitude_changed = bool(
        next_attitude
        and next_attitude != prompt.previous_attitude
        and not (prompt.previous_attitude is None and next_attitude == "neutral")
    )
    if on_npc_line is not None and visible_line:
        preview: dict[str, Any] = {"line": visible_line}
        if npc_ans.mood is not None:
            preview["mood"] = npc_ans.mood
        if npc_ans.gesture is not None:
            preview["gesture"] = npc_ans.gesture
        if next_attitude is not None:
            preview["attitude"] = next_attitude
        if attitude_changed:
            preview["attitude_changed"] = True
        on_npc_line(preview)

    cat_ans = None
    try:
        bump_calls()
        cat_msgs = build_cat_options_messages(
            prompt,
            npc_line=visible_line,
            fired_ids=fired_ids,
            npc_attitude=next_attitude,
            new_memory=npc_ans.remember,
        )
        raw_cat = await _call_model(model, cat_msgs, schema_kind="cat_options")
        cat_text = raw_cat.text if isinstance(raw_cat, Reply) else str(raw_cat or "")
        cat_ans = parse_cat_options(cat_text) if cat_text else None
    except BudgetSpent as exc:
        if on_npc_line is None:
            raise
        log.warning("dialogue Cat Brain hit budget after streaming NPC line: %s", exc)
    except Exception as exc:
        log.warning("dialogue Cat Brain failed: %s", type(exc).__name__)

    if cat_ans is None:
        return (
            Answer(
                line=npc_ans.line,
                options=AFTER_FIRING,
                mood=npc_ans.mood,
                gesture=npc_ans.gesture,
                attitude=npc_ans.attitude,
                remember=npc_ans.remember,
            ),
            fired_ids,
            choices,
        )
    return (
        Answer(
            line=npc_ans.line,
            options=cat_ans.options,
            mood=npc_ans.mood,
            gesture=npc_ans.gesture,
            attitude=npc_ans.attitude,
            remember=npc_ans.remember,
            option_specs=cat_ans.option_specs,
        ),
        fired_ids,
        choices,
    )


async def ask(
    model: Model,
    prompt: Prompt,
    opening: bool,
    *,
    metrics: dict[str, Any] | None = None,
    on_npc_line: Callable[[dict[str, Any]], None] | None = None,
    on_npc_delta: Callable[[str], None] | None = None,
) -> tuple[Answer | None, tuple[str, ...], dict[str, str] | None]:
    """The model's answer to the prompt, and up to 3 triggers/deals it set off in order (#536).

    With triggers offered, the model gets both the fire_trigger tool and inline `triggers` in
    ANSWER_SCHEMA. When it emits inline `triggers` (or legacy `trigger`) alongside valid `line` +
    `options` JSON in call 1, triggers validate and fire in 1 single model call. A model that
    calls the tool alone still gets one second call (`after_firing`, tool_choice='none') to voice
    all of them; should that fail, the triggers still fired and their lines are said as written.
    """
    split_forced = config.split_options_explicit()
    if (
        config.use_split_options()
        and (getattr(model, "supports_schema_kind", False) or split_forced is True)
        and not prompt.compact
        and prompt.npc_messages is not None
        and prompt.cat_context is not None
    ):
        return await _ask_split(
            model,
            prompt,
            opening,
            metrics=metrics,
            on_npc_line=on_npc_line,
            on_npc_delta=on_npc_delta,
        )

    def bump_calls() -> None:
        if metrics is not None:
            metrics["calls"] = int(metrics.get("calls", 0)) + 1

    if not prompt.offered:
        bump_calls()
        raw = await model(prompt.messages)
        return (
            parse_answer(raw, opening=opening, allow_long=prompt.just_fired is not None),
            (),
            None,
        )
    tools = [fire_tool(prompt.offered)]
    bump_calls()
    reply = await model(prompt.messages, tools=tools)
    if not isinstance(reply, Reply):
        reply = Reply(text=str(reply))
    fired = fired_triggers(reply, prompt.offered, context_text=prompt.reply)
    inline_fired = (
        fired_triggers(in_json, prompt.offered, context_text=prompt.reply)
        if not fired and reply.text and (in_json := json_fire(reply.text)) is not None
        else []
    )
    allow_long = prompt.just_fired is not None or bool(fired) or bool(inline_fired)
    answer = (
        parse_answer(reply.text, opening=opening, allow_long=allow_long) if reply.text else None
    )
    if not fired and answer is not None and inline_fired:
        # 1-call path: triggers emitted inline in JSON alongside voiced line + options.
        fired = inline_fired
        if getattr(model, "checks_trigger_fidelity", False) and not trigger_line_faithful(
            answer.line, fired
        ):
            # Rare safety net: if an inline-fired trigger's line dropped required proper names or
            # key authored facts, voice it cleanly via the single follow-up call.
            answer = None
        elif metrics is not None:
            metrics["trigger_path"] = "inline"
    elif fired and answer is not None:
        if metrics is not None:
            metrics["trigger_path"] = "tool_1call"
    if not fired and answer is not None and (terms := said_reveal(answer.line, prompt.offered)):
        fired = fired_triggers(terms, prompt.offered, context_text=prompt.reply)
        if fired and not allow_long and reply.text:
            answer = parse_answer(reply.text, opening=opening, allow_long=True) or answer
        if fired and metrics is not None:
            metrics["trigger_path"] = "said_reveal"
    if not fired:
        return answer, (), None
    if answer is None:
        if metrics is not None:
            metrics["trigger_path"] = "tool_2call"
        try:
            bump_calls()
            follow = await model(
                after_firing(prompt.messages, reply, fired), tools=tools, tool_choice="none"
            )
            text = follow.text if isinstance(follow, Reply) else str(follow)
            answer = parse_answer(text, opening=opening, allow_long=True) if text else None
        except Exception as exc:
            log.warning("dialogue model failed after a trigger: %s", type(exc).__name__)
        if answer is None:
            fallback_line = " ".join(a.trigger.line for a in fired if a.trigger.line)
            if fallback_line:
                answer = Answer(line=fallback_line, options=AFTER_FIRING)
                if metrics is not None:
                    metrics["fallback_line"] = True
    fired_ids = tuple(a.trigger.id for a in fired)
    choices = {a.trigger.id: a.choice for a in fired if a.choice is not None} or None
    return answer, fired_ids, choices


# Replies to offer after a trigger's line said as written.
AFTER_FIRING = ("Okay.", "Wait, hear me out.", "I'll be back.")

# Model calls a turn tries before it falls back on the scripted turn: a failure that is quick (an
# error, an answer that isn't one) is tried once more; a timeout or a spent budget is not.
ATTEMPTS = 2


def _log_turn_telemetry(
    character_id: str,
    started: float,
    prompt: Prompt,
    metrics: dict[str, Any],
    fired: tuple[str, ...],
    reason: Fallback | None,
    *,
    source: str = "server",
) -> None:
    """Log a compact, strictly non-PII quality telemetry summary for one dialogue turn."""
    summary = {
        "source": source,
        "character": character_id,
        "latency_ms": round((time.monotonic() - started) * 1000),
        "calls": int(metrics.get("calls", 0)),
        "compact": prompt.compact,
        "fired": len(fired),
        "suggested_modified": bool(metrics.get("suggested_modified", False)),
        "shows_modified": bool(metrics.get("shows_modified", False)),
        "repaired": bool(
            metrics.get("asks_repaired")
            or metrics.get("name_prepended")
            or metrics.get("fallback_line")
            or reason is not None
        ),
        "fallback": reason,
    }
    log.info("dialogue_turn %s", json.dumps(summary, separators=(",", ":")))


async def answer_turn(
    model: Model,
    prompt: Prompt,
    opening: bool,
    character: str,
    *,
    metrics: dict[str, Any] | None = None,
    on_npc_line: Callable[[dict[str, Any]], None] | None = None,
    on_npc_delta: Callable[[str], None] | None = None,
) -> tuple[Answer | None, tuple[str, ...], dict[str, str] | None, Fallback | None]:
    """The model's answer and triggers, or why there is none, logged so the silences show."""
    reason: Fallback = "unavailable"
    fired: tuple[str, ...] = ()
    choices: dict[str, str] | None = None
    for attempt in range(1, ATTEMPTS + 1):
        try:
            answer, fired, choices = await ask(
                model,
                prompt,
                opening=opening,
                metrics=metrics,
                on_npc_line=on_npc_line,
                on_npc_delta=on_npc_delta if attempt == 1 else None,
            )
        except BudgetSpent as exc:
            log.warning("dialogue answered without the model: budget (%s) for %s", exc, character)
            return None, (), None, "budget"
        except httpx.TimeoutException:
            log.warning("dialogue model timed out for %s", character)
            return None, (), None, reason
        except Exception as exc:
            log.warning(
                "dialogue model failed for %s (attempt %d): %s: %s",
                character,
                attempt,
                type(exc).__name__,
                str(exc)[:200],
            )
            continue
        if answer is not None or fired:
            return answer, fired, choices, None if answer is not None else reason
        log.warning("dialogue model gave no usable answer for %s (attempt %d)", character, attempt)
    return None, fired, choices, reason


class HistoryEntry(BaseModel):
    """One turn in a stateless history sent to /dialogue/prompt or /dialogue/evaluate."""

    speaker: Literal["cat", "character", "engine"]
    text: str = Field(max_length=2000)
    past: bool = False


class StoredConversation(BaseModel):
    """A conversation as the store keeps it (Conversation.to_state), sent back to be restored."""

    history: list[HistoryEntry] = Field(default_factory=list, max_length=HISTORY_LIMIT)
    settled: list[Annotated[str, Field(max_length=130)]] | None = Field(
        default=None, max_length=MANY
    )
    options: list[dict[str, Annotated[str, Field(max_length=2000)] | bool]] = Field(
        default_factory=list, max_length=20
    )
    attitude: str | None = Field(default=None, max_length=40)
    memories: list[Annotated[str, Field(max_length=2000)]] = Field(
        default_factory=list, max_length=MANY
    )


class RestoreRequest(BaseModel):
    """Whose conversation to put back, as TurnRequest names it, and to what."""

    game: str | None = Field(default=None, max_length=GAME_ID_MAX, pattern=GAME_ID)
    character: str = Field(max_length=40)
    annie: AnnieRef | None = None
    conversation: StoredConversation


class PromptRequest(TurnRequest):
    """Turn request plus the stateless conversation so far, for dev-only prompt & evaluation."""

    history: list[HistoryEntry] = Field(default_factory=list, max_length=HISTORY_LIMIT)
    settled: list[Annotated[str, Field(max_length=130)]] | None = Field(
        default=None, max_length=MANY
    )
    # When True, read the stored conversation from DialogueStore instead of `history`/`settled`.
    use_store: bool = False
    # Slim on-device prompt mode for 4,096-token models (Gemini Nano, WebGPU Gemma).
    compact: bool = False


class PromptResponse(BaseModel):
    """The exact chat messages and tool definitions the backend would send to the model."""

    messages: list[dict[str, Any]]
    tools: list[dict[str, Any]]
    offered: list[str]
    opening: bool
    done: bool
    settled: list[str] | None = None


class RawToolCall(BaseModel):
    """A tool call produced by a device model, in the same shape the tool schema asks for."""

    name: str = Field(max_length=80)
    arguments: str | dict[str, Any] = Field(default_factory=dict)


class EvaluateRequest(PromptRequest):
    """A device model's raw output for a turn, evaluated with the server's dialogue rules."""

    raw_text: str = Field(default="", max_length=16_000)
    tool_calls: list[RawToolCall] = Field(default_factory=list, max_length=10)
    # Dev-only game play (#702): when True, read the conversation from DialogueStore under its lock
    # and persist the concluded turn if the device model's output parsed cleanly (never on parse
    # failure, so a fallback to /dialogue/turn sees the unmodified conversation).
    record: bool = False


class EvaluateResponse(BaseModel):
    """What the game would do with a device model's raw reply, without storing anything."""

    parsed: bool
    outcome: TurnAnswer
    fired: list[str]
    choices: dict[str, str] | None = None
    rejected_tool_calls: list[str]
    offered: list[str]
    opening: bool
    history: list[HistoryEntry]
    settled: list[str] | None = None


def _conversation_from(body: PromptRequest) -> Conversation:
    return Conversation(
        history=tuple(
            {
                "speaker": entry.speaker,
                "text": entry.text,
                **({"past": True} if entry.past else {}),
            }
            for entry in body.history
        ),
        settled=tuple(body.settled) if body.settled is not None else None,
    )


def _history_entries(conv: Conversation) -> list[HistoryEntry]:
    return [
        HistoryEntry(
            speaker=entry["speaker"],
            text=entry["text"],
            past=bool(entry.get("past", False)),
        )
        for entry in conv.history
    ]


async def _load_turn_context(
    body: TurnRequest,
    characters: dict[str, Character],
    says: tuple[Says, ...],
    hints: tuple[HintLadder, ...],
    bundles: BundleSheets,
    annie: AnnieSheets,
) -> tuple[str, Character, tuple[Says, ...], tuple[HintLadder, ...]]:
    game = body.game or TUNE_STORY
    if body.annie is not None:
        sheets, world_says, game_hints = await annie.load_all(body.annie.project, body.annie.token)
    elif game == TUNE_STORY:
        sheets, world_says, game_hints = characters, says, hints
    else:
        sheets, world_says, game_hints = await bundles.load_all(game)
    character = sheets.get(body.character)
    if character is None:
        raise HTTPException(status_code=404, detail="unknown character")
    with_names(body.state, {cid: sheet.name for cid, sheet in sheets.items()})
    return game, character, world_says, game_hints


def _conversation_key(body: TurnRequest, game: str, character: Character) -> str:
    return (
        annie_sheets.conversation_key(body.annie.project, character.id)
        if body.annie is not None
        else conversation_key(game, character.id)
    )


def _evaluate_reply(
    body: EvaluateRequest,
    character: Character,
    conv: Conversation,
    world_says: tuple[Says, ...],
    game_hints: tuple[HintLadder, ...],
) -> tuple[EvaluateResponse, Conversation, bool]:
    started = time.monotonic()
    metrics: dict[str, Any] = {"calls": 1}
    prompt = prepare(
        character,
        conv,
        body.reply,
        frozenset(body.carrying),
        body.state,
        body.showing,
        world_says,
        fired=body.fired,
        hints=game_hints,
        said=body.said,
        compact=body.compact,
        stay=body.stay,
    )
    tool_calls = tuple(
        ToolCall(
            id=f"lab_{i}",
            name=call.name,
            arguments=(
                call.arguments if isinstance(call.arguments, str) else json.dumps(call.arguments)
            ),
        )
        for i, call in enumerate(body.tool_calls)
    )
    reply = Reply(text=body.raw_text, tool_calls=tool_calls)
    fired_actions = (
        fired_triggers(reply, prompt.offered, context_text=prompt.reply) if prompt.offered else []
    )
    accepted_ids = {action.call.id for action in fired_actions}
    rejected = [
        f"{call.name}({call.arguments})" for call in tool_calls if call.id not in accepted_ids
    ]
    if (
        prompt.offered
        and not fired_actions
        and body.raw_text
        and (in_json := json_fire(body.raw_text)) is not None
    ):
        fired_actions = fired_triggers(in_json, prompt.offered, context_text=prompt.reply)
    allow_long = prompt.just_fired is not None or bool(fired_actions)
    answer = (
        parse_answer(body.raw_text, opening=prompt.opening, allow_long=allow_long)
        if body.raw_text
        else None
    )
    # The client wrote this note, and a kept memory goes into later system prompts. A device's
    # compact prompt never asks for one.
    if body.record and answer is not None:
        answer = replace(answer, remember=None)
    fired_ids = tuple(action.trigger.id for action in fired_actions)
    choices = {
        action.trigger.id: action.choice for action in fired_actions if action.choice is not None
    } or None
    fired_ids, choices = with_picked(prompt, fired_ids, choices)

    if answer is not None:
        after_conv, outcome = conclude(conv, prompt, answer, fired_ids, choices, metrics=metrics)
        reason: Fallback | None = None
    elif fired_actions or prompt.picked is not None:
        fallback_line = " ".join(a.trigger.line for a in fired_actions if a.trigger.line)
        if fallback_line:
            metrics["fallback_line"] = True
            after_conv, outcome = conclude(
                conv,
                prompt,
                Answer(line=fallback_line, options=AFTER_FIRING),
                fired_ids,
                choices,
                metrics=metrics,
            )
        else:
            after_conv, outcome = scripted(character, conv, prompt)
            outcome = replace(outcome, fired=fired_ids, choices=choices)
        reason = "unavailable"
    else:
        after_conv, outcome = scripted(character, conv, prompt)
        reason = "unavailable"

    _log_turn_telemetry(character.id, started, prompt, metrics, fired_ids, reason, source="device")
    turn_answer = TurnAnswer.of(outcome, reason, stay=body.stay)
    if body.record:
        turn_answer.debug = debug_of(prompt, by_model=answer is not None)

    response = EvaluateResponse(
        parsed=answer is not None,
        outcome=turn_answer,
        fired=list(fired_ids),
        choices=choices,
        rejected_tool_calls=rejected,
        offered=[t.id for t in prompt.offered],
        opening=prompt.opening,
        history=_history_entries(after_conv),
        settled=list(after_conv.settled) if after_conv.settled is not None else None,
    )
    return response, after_conv, answer is not None


def router(
    model: Model,
    characters: dict[str, Character],
    store: DialogueStore,
    allowance: TurnAllowance,
    bundles: BundleSheets,
    annie: AnnieSheets,
    says: tuple[Says, ...] = (),
    hints: tuple[HintLadder, ...] = (),
    *,
    allow_local_dev: bool = False,
) -> APIRouter:
    api = APIRouter()

    def _sse(event: str, payload: dict[str, Any]) -> str:
        return (
            f"event: {event}\n"
            f"data: {json.dumps(payload, separators=(',', ':'), ensure_ascii=False)}\n\n"
        )

    # `fired` is left out when no trigger fired, so the answer keeps its shape.
    # Supports HTTP content negotiation: callers sending `Accept: text/event-stream` receive an SSE
    # stream (`event: line` immediately after Call 1 NPC Brain, then `event: done` with the full
    # TurnAnswer after Call 2 Cat Brain); all other callers receive plain JSON.
    @api.post("/dialogue/turn", response_model=None)
    async def turn(body: TurnRequest, request: Request, account: SignedIn) -> Response:
        # Conversations belong to the account's game on this site (its first save slot); the
        # day's turns are counted per account, whichever site or slot.
        annie_on_dev_only(body.annie, account)
        player = account.player()
        may_store = store.watch(player)
        game, character, world_says, game_hints = await _load_turn_context(
            body, characters, says, hints, bundles, annie
        )
        # Past the account's turns for the day, the conversation goes on scripted (no model).
        allowed = allowance.take(account.id, account.site)
        if not allowed:
            log.warning("dialogue answered without the model: turns for the day are used up")
        key = _conversation_key(body, game, character)
        started = time.monotonic()
        metrics: dict[str, Any] = {}

        async def _execute_turn(
            on_npc_line: Callable[[dict[str, Any]], None] | None = None,
            on_npc_delta: Callable[[str], None] | None = None,
        ) -> TurnAnswer:
            async with store.lock(player, key):
                conv = before = await store.get(player, key)
                prompt = prepare(
                    character,
                    conv,
                    body.reply,
                    frozenset(body.carrying),
                    body.state,
                    body.showing,
                    world_says,
                    fired=body.fired,
                    hints=game_hints,
                    said=body.said,
                    stay=body.stay,
                )
                answer: Answer | None = None
                fired: tuple[str, ...] = ()
                choices: dict[str, str] | None = None
                reason: Fallback | None = "turns"
                if allowed:
                    with limits.charging(account.id, account.site):
                        answer, fired, choices, reason = await answer_turn(
                            model,
                            prompt,
                            opening=prompt.opening,
                            character=character.id,
                            metrics=metrics,
                            on_npc_line=on_npc_line,
                            on_npc_delta=on_npc_delta,
                        )
                # The picked option's trigger fires, answered by the model or not.
                fired, choices = with_picked(prompt, fired, choices)
                if answer is None:
                    conv, outcome = scripted(character, conv, prompt)
                    # Triggers set off still count: the game checks and runs them.
                    outcome = replace(outcome, fired=fired, choices=choices)
                else:
                    conv, outcome = conclude(conv, prompt, answer, fired, choices, metrics=metrics)
                    reason = None
                if may_store():
                    await store.put(player, key, conv)
                _log_turn_telemetry(character.id, started, prompt, metrics, fired, reason)
                result = TurnAnswer.of(outcome, reason, stay=body.stay)
                if account.site == DEV:
                    result.debug = debug_of(prompt, by_model=answer is not None, before=before)
                return result

        wants_stream = "text/event-stream" in request.headers.get("accept", "").lower()
        if not wants_stream:
            result = await _execute_turn()
            return JSONResponse(content=result.model_dump(exclude_none=True))

        async def event_stream() -> AsyncIterator[str]:
            queue: asyncio.Queue[tuple[str, dict[str, Any]] | None] = asyncio.Queue()

            def emit_delta(text: str) -> None:
                queue.put_nowait(("delta", {"text": text}))

            def emit_line(preview: dict[str, Any]) -> None:
                queue.put_nowait(("line", preview))

            async def run() -> None:
                try:
                    result = await _execute_turn(
                        on_npc_line=emit_line,
                        on_npc_delta=emit_delta,
                    )
                    queue.put_nowait(("done", result.model_dump(exclude_none=True)))
                finally:
                    queue.put_nowait(None)

            task = asyncio.create_task(run())
            try:
                while True:
                    item = await queue.get()
                    if item is None:
                        break
                    event_name, payload = item
                    yield _sse(event_name, payload)
                await task
            finally:
                if not task.done():
                    task.cancel()

        return StreamingResponse(
            event_stream(),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    @api.post("/dialogue/restore", status_code=204)
    async def restore(body: RestoreRequest, account: SignedIn) -> None:
        """Puts the account's own conversation back to what a turn's `debug.before` said it was.

        How dev mode's step back makes a character forget a chat that was undone. Dev site only.
        """
        dev_only(account)
        # The key needs only ids, so the sheets needn't be read.
        key = (
            annie_sheets.conversation_key(body.annie.project, body.character)
            if body.annie is not None
            else conversation_key(body.game or TUNE_STORY, body.character)
        )
        player = account.player()
        may_store = store.watch(player)
        async with store.lock(player, key):
            if may_store():
                conv = Conversation.from_state(body.conversation.model_dump())
                await store.put(player, key, conv)

    @api.post("/dialogue/prompt", response_model_exclude_none=True)
    async def build_prompt(body: PromptRequest, account: SignedIn) -> PromptResponse:
        """The exact chat messages and tools for a turn, without calling the model.

        Reading the account's own conversation (`use_store`) is how the game plays a turn with a
        model on the player's device (the Character AI setting), on any site. A conversation sent
        in the body (the AI lab's) is dev-only.
        """
        if not body.use_store:
            dev_only(account, allow_local=allow_local_dev)
        annie_on_dev_only(body.annie, account)
        game, character, world_says, game_hints = await _load_turn_context(
            body, characters, says, hints, bundles, annie
        )
        if body.use_store:
            key = _conversation_key(body, game, character)
            conv = await store.get(account.player(), key)
        else:
            conv = _conversation_from(body)
        prompt = prepare(
            character,
            conv,
            body.reply,
            frozenset(body.carrying),
            body.state,
            body.showing,
            world_says,
            fired=body.fired,
            hints=game_hints,
            said=body.said,
            compact=body.compact,
            stay=body.stay,
        )
        return PromptResponse(
            messages=prompt.messages,
            tools=[fire_tool(prompt.offered)] if prompt.offered else [],
            offered=[t.id for t in prompt.offered],
            opening=prompt.opening,
            done=prompt.done,
            settled=list(prompt.settled) if prompt.settled is not None else None,
        )

    @api.post("/dialogue/evaluate", response_model_exclude_none=True)
    async def evaluate(body: EvaluateRequest, account: SignedIn) -> EvaluateResponse:
        """Run a device model's raw output through parse_answer and fired_triggers.

        Recording it in the account's own conversation (`record`) is the game playing a turn with a
        model on the player's device, on any site; anything else (the AI lab's) is dev-only.
        """
        if not body.record:
            dev_only(account, allow_local=allow_local_dev)
        annie_on_dev_only(body.annie, account)
        may_store = store.watch(account.player())
        game, character, world_says, game_hints = await _load_turn_context(
            body, characters, says, hints, bundles, annie
        )
        if body.record:
            player = account.player()
            key = _conversation_key(body, game, character)
            async with store.lock(player, key):
                conv = await store.get(player, key)
                response, after_conv, parsed = _evaluate_reply(
                    body, character, conv, world_says, game_hints
                )
                if parsed and may_store():
                    await store.put(player, key, after_conv)
                if account.site == DEV and response.outcome.debug is not None:
                    response.outcome.debug.before = conv.to_state()
                return response
        if body.use_store:
            key = _conversation_key(body, game, character)
            conv = await store.get(account.player(), key)
        else:
            conv = _conversation_from(body)
        response, _, _ = _evaluate_reply(body, character, conv, world_says, game_hints)
        return response

    return api
