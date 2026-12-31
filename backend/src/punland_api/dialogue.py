"""POST /dialogue/turn: one improvised line from a character and three suggested replies.

The rules of the conversation are in conversation.py and the calls to the model in turn.py; this
route only takes the turn from HTTP to them and back, keeping the conversation in a DialogueStore
between turns. A turn names its game: Tune Story's characters are packaged with the backend, any
other game's come from its published bundle (bundles.py), and a game played from Annie on the dev
site names its Annie project and token, whose export holds its sheets (annie.py). The browser never
sends a sheet.
"""

import asyncio
import json
import logging
import time
from collections.abc import AsyncIterator, Callable
from dataclasses import replace
from typing import Annotated, Any, Literal

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse, Response, StreamingResponse
from pydantic import BaseModel, Field

from . import annie as annie_sheets
from . import config, limits
from .annie import AnnieSheets
from .auth import DEV, Account, SignedIn
from .bundles import CHARACTER_ID_MAX, GAME_ID, GAME_ID_MAX, BundleSheets, conversation_key
from .characters import TUNE_STORY, Character, HintLadder, Says, collect_hints
from .conversation import (
    HISTORY_LIMIT,
    Answer,
    Conversation,
    Outcome,
    Prompt,
    conclude,
    fire_tool,
    parse_answer,
    prepare,
    scripted,
    with_band_name,
    with_picked,
)
from .dialogue_store import DialogueStore, TurnAllowance
from .facts import MANY, GameFacts, Id, Name, condition_id, with_names
from .model import Model, Reply, ToolCall
from .turn import (
    AFTER_FIRING,
    Fallback,
    answer_turn,
    authored_line,
    explicit_triggers,
    ids_and_choices,
)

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
    character: str = Field(max_length=CHARACTER_ID_MAX)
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
    character: str = Field(max_length=CHARACTER_ID_MAX)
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


SHEET_CONDITION_LISTS: tuple[tuple[str, str], ...] = (
    ("situation", "situation"),
    ("knowsText", "knows_text"),
    ("mustNotReveal", "must_not_reveal"),
    ("must_say", "must_say"),
    ("goals", "goals"),
    ("brief", "brief"),
)

UNKNOWN_ID_KEYS: tuple[str, ...] = (
    "says",
    *(plan_key for plan_key, _ in SHEET_CONDITION_LISTS),
    "answers",
    "told",
    "triggers",
    "trigger_not_yet",
    "hints",
    "deals",
    "deal_not_yet",
)


def unknown_ids(
    state: GameFacts | None,
    character: Character,
    says: tuple[Says, ...],
    hints: tuple[HintLadder, ...],
) -> dict[str, list[str]]:
    """Every id in `state.plan` and `state.deals[character.id]` not present on the sheet/story."""
    if state is None or state.plan is None:
        return {}
    plan = state.plan
    unknown: dict[str, list[str]] = {}

    def _check(key: str, sent: list[str], valid: set[str]) -> None:
        bad = list(dict.fromkeys(cid for cid in sent if cid not in valid))
        if bad:
            unknown[key] = bad

    _check("says", plan.says, {condition_id(s.when) for s in says if s.when})
    for list_name, sheet_attr in SHEET_CONDITION_LISTS:
        entries = getattr(character, sheet_attr)
        _check(
            list_name, getattr(plan, list_name), {condition_id(e.when) for e in entries if e.when}
        )

    trig_by_id = {t.id: t for t in character.triggers}
    bad_trigs: list[str] = []
    bad_trig_ny: list[str] = []
    for tp in plan.triggers:
        trig = trig_by_id.get(tp.id)
        if trig is None:
            if tp.id not in bad_trigs:
                bad_trigs.append(tp.id)
        elif tp.not_yet is not None:
            valid_ny = {condition_id(ny.when) for ny in trig.not_yet}
            if tp.not_yet not in valid_ny:
                entry_id = f"{tp.id}:{tp.not_yet}"
                if entry_id not in bad_trig_ny:
                    bad_trig_ny.append(entry_id)
    if bad_trigs:
        unknown["triggers"] = bad_trigs
    if bad_trig_ny:
        unknown["trigger_not_yet"] = bad_trig_ny

    know_ids = {k.id for k in character.knowledge}
    _check("answers", plan.answers, know_ids)
    _check("told", plan.told, know_ids)

    if plan.hints:
        all_ladders = (
            collect_hints(hints, {character.id: character}) if character.gives_hints else ()
        )
        goal_ladders = {ladder.id: ladder for ladder in all_ladders if ladder.deal_owner is None}
        deal_ladders = {
            (f"{ladder.deal_owner}/{ladder.deal_id}", ladder.id): ladder
            for ladder in all_ladders
            if ladder.deal_owner is not None
        }
        bad_hints: list[str] = []
        for hp in plan.hints:
            ladder = (
                deal_ladders.get((hp.deal, hp.id))
                if hp.deal is not None
                else goal_ladders.get(hp.id)
            )
            if ladder is None or not (0 <= hp.step < len(ladder.steps)):
                entry_id = f"{hp.deal or hp.id}:{hp.step}"
                if entry_id not in bad_hints:
                    bad_hints.append(entry_id)
        if bad_hints:
            unknown["hints"] = bad_hints

    deal_by_id = {d.id: d for d in character.deals}
    bad_deals: list[str] = []
    bad_deal_ny: list[str] = []
    for df in state.deals.get(character.id, ()):
        deal = deal_by_id.get(df.id)
        if deal is None:
            if df.id not in bad_deals:
                bad_deals.append(df.id)
        elif df.not_yet is not None:
            valid_ny = {condition_id(ny.when) for ny in deal.not_yet}
            if df.not_yet not in valid_ny:
                entry_id = f"{df.id}:{df.not_yet}"
                if entry_id not in bad_deal_ny:
                    bad_deal_ny.append(entry_id)
    if bad_deals:
        unknown["deals"] = bad_deals
    if bad_deal_ny:
        unknown["deal_not_yet"] = bad_deal_ny

    return unknown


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
    bad = unknown_ids(body.state, character, world_says, game_hints)
    if bad:
        log.warning(
            "unknown prompt plan id(s) for %s/%s: %s",
            game,
            character.id,
            json.dumps(bad, separators=(",", ":"), sort_keys=True),
        )
        raise HTTPException(
            status_code=400,
            detail={"message": "unknown prompt plan id(s)", "unknown": bad},
        )
    with_names(body.state, {cid: sheet.name for cid, sheet in sheets.items()})
    return game, character, world_says, game_hints


def stored_key(annie: AnnieRef | None, game: str | None, character: str) -> str:
    """What the conversation with a request's character is stored under, whichever its game."""
    if annie is not None:
        return annie_sheets.conversation_key(annie.project, character)
    return conversation_key(game or TUNE_STORY, character)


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
    # A device's reply sets off only the triggers it names: a deal's terms said without naming it
    # (revealed_triggers) and a line that drops a trigger's facts (trigger_line_faithful) are
    # checked only in the server's own turns (turn.resolve_reply).
    fired_actions, source = explicit_triggers(reply, prompt)
    accepted_ids = {action.call.id for action in fired_actions} if source == "tool" else set()
    rejected = [
        f"{call.name}({call.arguments})" for call in tool_calls if call.id not in accepted_ids
    ]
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
    fired_ids, choices = ids_and_choices(fired_actions)
    fired_ids, choices = with_picked(prompt, fired_ids, choices)

    if answer is not None:
        after_conv, outcome = conclude(conv, prompt, answer, fired_ids, choices, metrics=metrics)
        reason: Fallback | None = None
    elif fired_actions or prompt.picked is not None:
        fallback_line = authored_line(fired_actions)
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
        # Pre-plan client: answer with the character's canned line without calling the model or
        # spending a turn (dialogue spec, "A game from before the plan").
        if body.state is None or body.state.plan is None:
            band_name = body.state.band_name if body.state is not None else None
            canned_line = (
                with_band_name(character.canned, band_name) if band_name else character.canned
            )
            result = TurnAnswer(line=canned_line, options=[], ended=True, reason="unavailable")
            wants_stream = "text/event-stream" in request.headers.get("accept", "").lower()
            if wants_stream:

                async def canned_stream() -> AsyncIterator[str]:
                    yield _sse("done", result.model_dump(exclude_none=True))

                return StreamingResponse(
                    canned_stream(),
                    media_type="text/event-stream",
                    headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
                )
            return JSONResponse(content=result.model_dump(exclude_none=True))
        # Past the account's turns for the day, the conversation goes on scripted (no model).
        allowed = allowance.take(account.id, account.site)
        if not allowed:
            log.warning("dialogue answered without the model: turns for the day are used up")
        key = stored_key(body.annie, game, character.id)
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
        key = stored_key(body.annie, body.game, body.character)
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
        if body.state is None or body.state.plan is None:
            raise HTTPException(status_code=400, detail="state.plan is required")
        if body.use_store:
            key = stored_key(body.annie, game, character.id)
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
        if body.state is None or body.state.plan is None:
            raise HTTPException(status_code=400, detail="state.plan is required")
        if body.record:
            player = account.player()
            key = stored_key(body.annie, game, character.id)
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
            key = stored_key(body.annie, game, character.id)
            conv = await store.get(account.player(), key)
        else:
            conv = _conversation_from(body)
        response, _, _ = _evaluate_reply(body, character, conv, world_says, game_hints)
        return response

    return api
