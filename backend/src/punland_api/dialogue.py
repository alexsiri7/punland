"""POST /dialogue/turn: one improvised line from a character and three suggested replies.

The rules of the conversation are in conversation.py; this route only takes the turn from
HTTP to them and back, keeping the conversation in a DialogueStore between turns. A turn
names its game: Tune Story's characters are packaged with the backend, any other game's come
from its published bundle (bundles.py), and a game played from Annie on the dev site names its
Annie project and token, whose export holds its sheets (annie.py). The browser never sends a sheet.
"""

import logging
from dataclasses import replace
from typing import Annotated, Literal

import httpx
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from . import annie as annie_sheets
from . import config, limits
from .annie import AnnieSheets
from .auth import DEV, Account, SignedIn
from .bundles import GAME_ID, GAME_ID_MAX, BundleSheets, conversation_key
from .characters import TUNE_STORY, Character, HintLadder, Says
from .conversation import (
    Answer,
    Outcome,
    Prompt,
    after_firing,
    conclude,
    fire_tool,
    fired_triggers,
    parse_answer,
    prepare,
    scripted,
)
from .dialogue_store import DialogueStore, TurnAllowance
from .facts import GameFacts, with_names
from .limits import BudgetSpent
from .model import Model, Reply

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


class TurnRequest(BaseModel):
    # The game whose character this is; none means Tune Story.
    game: str | None = Field(default=None, max_length=GAME_ID_MAX, pattern=GAME_ID)
    character: str = Field(max_length=40)
    reply: str | None = Field(default=None, max_length=REPLY_MAX)
    # The item ids the cat carries, for the character's must_say lines.
    carrying: list[Annotated[str, Field(max_length=40)]] = Field(
        default_factory=list, max_length=20
    )
    # What the game says about the player's game, for lines that hold only under conditions;
    # a game that sends none has only `carrying`.
    state: GameFacts | None = None
    # The name of the item the cat shows the character on this turn (opening or mid-chat).
    showing: str | None = Field(default=None, max_length=80)
    # Trigger or deal id the engine already fired deterministically on this turn (e.g. from Show).
    fired: str | None = Field(default=None, max_length=80)
    # A game played straight from Annie: its sheets come from that project's export.
    annie: AnnieRef | None = None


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


class TurnOption(BaseModel):
    text: str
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

    @classmethod
    def of(cls, outcome: Outcome, reason: Fallback | None = None) -> "TurnAnswer":
        return cls(
            line=outcome.line,
            options=[TurnOption(text=o.text) for o in outcome.options],
            ended=outcome.ended,
            fired=list(outcome.fired) if outcome.fired else None,
            choices=dict(outcome.choices) if outcome.choices else None,
            reason=reason,
            mood=outcome.mood,
            gesture=outcome.gesture,
        )


def debug_of(prompt: Prompt, by_model: bool) -> TurnDebug:
    """The character's internal state this turn, for the dev site's dev mode."""
    brief = next((m["content"] for m in prompt.messages if m.get("role") == "system"), "")
    return TurnDebug(
        brief=str(brief),
        offered=[t.id for t in prompt.offered],
        settled=list(prompt.settled) if prompt.settled is not None else None,
        done=prompt.done,
        by_model=by_model,
    )


async def ask(
    model: Model, prompt: Prompt, opening: bool
) -> tuple[Answer | None, tuple[str, ...], dict[str, str] | None]:
    """The model's answer to the prompt, and up to 3 triggers/deals it set off in order (#536).

    With triggers offered, the model gets the fire_trigger tool. A model that calls it often
    answers with the call(s) alone, so one second call, with the tool results and no tools to call,
    gets one line covering all of them. Should that fail, the triggers still fired: their lines are
    said as written.
    """
    if not prompt.offered:
        return parse_answer(await model(prompt.messages), opening=opening), (), None
    tools = [fire_tool(prompt.offered)]
    reply = await model(prompt.messages, tools=tools)
    if not isinstance(reply, Reply):
        reply = Reply(text=str(reply))
    fired = fired_triggers(reply, prompt.offered)
    answer = parse_answer(reply.text, opening=opening) if reply.text else None
    if not fired:
        return answer, (), None
    if answer is None:
        try:
            follow = await model(
                after_firing(prompt.messages, reply, fired), tools=tools, tool_choice="none"
            )
            text = follow.text if isinstance(follow, Reply) else str(follow)
            answer = parse_answer(text, opening=opening) if text else None
        except Exception as exc:
            log.warning("dialogue model failed after a trigger: %s", type(exc).__name__)
        if answer is None:
            fallback_line = " ".join(a.trigger.line for a in fired if a.trigger.line)
            if fallback_line:
                answer = Answer(line=fallback_line, options=AFTER_FIRING)
    fired_ids = tuple(a.trigger.id for a in fired)
    choices = {a.trigger.id: a.choice for a in fired if a.choice is not None} or None
    return answer, fired_ids, choices


# Replies to offer after a trigger's line said as written.
AFTER_FIRING = ("Okay.", "Wait, hear me out.", "I'll be back.")

# Model calls a turn tries before it falls back on the scripted turn: a failure that is quick (an
# error, an answer that isn't one) is tried once more; a timeout or a spent budget is not.
ATTEMPTS = 2


async def answer_turn(
    model: Model, prompt: Prompt, opening: bool, character: str
) -> tuple[Answer | None, tuple[str, ...], dict[str, str] | None, Fallback | None]:
    """The model's answer and triggers, or why there is none, logged so the silences show."""
    reason: Fallback = "unavailable"
    fired: tuple[str, ...] = ()
    choices: dict[str, str] | None = None
    for attempt in range(1, ATTEMPTS + 1):
        try:
            answer, fired, choices = await ask(model, prompt, opening=opening)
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


def router(
    model: Model,
    characters: dict[str, Character],
    store: DialogueStore,
    allowance: TurnAllowance,
    bundles: BundleSheets,
    annie: AnnieSheets,
    says: tuple[Says, ...] = (),
    hints: tuple[HintLadder, ...] = (),
) -> APIRouter:
    api = APIRouter()

    # `fired` is left out when no trigger fired, so the answer keeps its shape.
    @api.post("/dialogue/turn", response_model_exclude_none=True)
    async def turn(body: TurnRequest, account: SignedIn) -> TurnAnswer:
        # Conversations belong to the account's game on this site (its first save slot); the
        # day's turns are counted per account, whichever site or slot.
        annie_on_dev_only(body.annie, account)
        player = account.player()
        game = body.game or TUNE_STORY
        if body.annie is not None:
            sheets, world_says, game_hints = await annie.load_all(
                body.annie.project, body.annie.token
            )
        elif game == TUNE_STORY:
            sheets, world_says, game_hints = characters, says, hints
        else:
            sheets, world_says, game_hints = await bundles.load_all(game)
        character = sheets.get(body.character)
        if character is None:
            raise HTTPException(status_code=404, detail="unknown character")
        with_names(body.state, {cid: sheet.name for cid, sheet in sheets.items()})
        # Past the account's turns for the day, the conversation goes on scripted (no model).
        allowed = allowance.take(account.id)
        if not allowed:
            log.warning("dialogue answered without the model: turns for the day are used up")
        key = (
            annie_sheets.conversation_key(character.id)
            if body.annie is not None
            else conversation_key(game, character.id)
        )
        async with store.lock(player, key):
            conv = await store.get(player, key)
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
            )
            answer: Answer | None = None
            fired: tuple[str, ...] = ()
            choices: dict[str, str] | None = None
            reason: Fallback | None = "turns"
            if allowed:
                with limits.charging(account.id):
                    answer, fired, choices, reason = await answer_turn(
                        model, prompt, opening=prompt.opening, character=character.id
                    )
            if answer is None:
                conv, outcome = scripted(character, conv, prompt)
                # Triggers set off still count: the game checks and runs them.
                outcome = replace(outcome, fired=fired, choices=choices)
            else:
                conv, outcome = conclude(conv, prompt, answer, fired, choices)
                reason = None
            await store.put(player, key, conv)
            result = TurnAnswer.of(outcome, reason)
            if account.site == DEV:
                result.debug = debug_of(prompt, by_model=answer is not None)
            return result

    return api
