"""POST /dialogue/turn: one improvised line from a character and three suggested replies.

The rules of the conversation are in conversation.py; this route only takes the turn from
HTTP to them and back, keeping the conversation in a DialogueStore between turns. A turn
names its game: Tune Story's characters are packaged with the backend, any other game's come
from its published bundle (bundles.py), and a game played from Annie on the dev site names its
Annie project and token, whose export holds its sheets (annie.py). The browser never sends a sheet.
"""

import logging
from dataclasses import replace
from typing import Annotated

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from . import annie as annie_sheets
from . import config
from .annie import AnnieSheets
from .auth import SignedIn
from .bundles import GAME_ID, GAME_ID_MAX, BundleSheets, conversation_key
from .characters import TUNE_STORY, Character
from .conversation import (
    Answer,
    Option,
    Outcome,
    Prompt,
    after_firing,
    conclude,
    fire_tool,
    fired_trigger,
    parse_answer,
    prepare,
    scripted,
)
from .dialogue_store import DialogueStore, TurnAllowance
from .facts import GameFacts
from .model import Model, Reply

# The longest reply a player may type (PUNLAND_REPLY_MAX_CHARS); the game's input has the same.
REPLY_MAX = config.REPLY_MAX_CHARS

log = logging.getLogger(__name__)


class AnnieRef(BaseModel):
    """An Annie GAME project and the game-export token the dev site was connected with."""

    project: str = Field(max_length=40, pattern=annie_sheets.PROJECT_ID)
    token: str = Field(max_length=110, pattern=annie_sheets.TOKEN_PATTERN, repr=False)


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
    # A game played straight from Annie: its sheets come from that project's export.
    annie: AnnieRef | None = None


class TurnAnswer(BaseModel):
    line: str
    options: list[Option]
    goal_reached: bool
    ended: bool
    # The character's trigger the model set off this turn; the game checks it before running it.
    fired: str | None = None

    @classmethod
    def of(cls, outcome: Outcome) -> "TurnAnswer":
        return cls(
            line=outcome.line,
            options=list(outcome.options),
            goal_reached=outcome.goal_reached,
            ended=outcome.ended,
            fired=outcome.fired,
        )


async def ask(model: Model, prompt: Prompt, opening: bool) -> tuple[Answer | None, str | None]:
    """The model's answer to the prompt, and the trigger it set off, if any.

    With triggers offered, the model gets the fire_trigger tool. A model that calls it often
    answers with the call alone, so a second call, with the tool's result and no tools to call,
    gets the line it says. Should that fail, the trigger still fired: its line is said as written.
    """
    if not prompt.offered:
        return parse_answer(await model(prompt.messages), opening=opening), None
    tools = [fire_tool(prompt.offered)]
    reply = await model(prompt.messages, tools=tools)
    if not isinstance(reply, Reply):
        reply = Reply(text=str(reply))
    fired = fired_trigger(reply, prompt.offered)
    answer = parse_answer(reply.text, opening=opening) if reply.text else None
    if fired is None:
        return answer, None
    trigger, call = fired
    if answer is None:
        try:
            follow = await model(
                after_firing(prompt.messages, reply, call, trigger), tools=tools, tool_choice="none"
            )
            text = follow.text if isinstance(follow, Reply) else str(follow)
            answer = parse_answer(text, opening=opening) if text else None
        except Exception as exc:
            log.warning("dialogue model failed after a trigger: %s", type(exc).__name__)
        if answer is None and trigger.line:
            answer = Answer(line=trigger.line, options=AFTER_FIRING, goal_reached=False)
    return answer, trigger.id


# Replies to offer after a trigger's line said as written.
AFTER_FIRING = ("Okay.", "Wait, hear me out.", "I'll be back.")


def router(
    model: Model,
    characters: dict[str, Character],
    store: DialogueStore,
    allowance: TurnAllowance,
    bundles: BundleSheets,
    annie: AnnieSheets,
) -> APIRouter:
    api = APIRouter()

    # `fired` is left out when no trigger fired, so the answer keeps its shape.
    @api.post("/dialogue/turn", response_model_exclude_none=True)
    async def turn(body: TurnRequest, account: SignedIn) -> TurnAnswer:
        # Conversations belong to the account's game on this site (its first save slot); the
        # day's turns are counted per account, whichever site or slot.
        player = account.player()
        game = body.game or TUNE_STORY
        if body.annie is not None:
            sheets = await annie.characters(body.annie.project, body.annie.token)
        elif game == TUNE_STORY:
            sheets = characters
        else:
            sheets = await bundles.characters(game)
        character = sheets.get(body.character)
        if character is None:
            raise HTTPException(status_code=404, detail="unknown character")
        # Past the account's turns for the day, the conversation goes on scripted (no model).
        allowed = allowance.take(account.id)
        key = (
            annie_sheets.conversation_key(character.id)
            if body.annie is not None
            else conversation_key(game, character.id)
        )
        async with store.lock(player, key):
            conv = await store.get(player, key)
            prompt = prepare(character, conv, body.reply, frozenset(body.carrying), body.state)
            answer, fired = None, None
            if allowed:
                try:
                    answer, fired = await ask(model, prompt, opening=body.reply is None)
                except Exception as exc:
                    log.warning("dialogue model failed: %s", type(exc).__name__)
            if answer is None:
                conv, outcome = scripted(character, conv, prompt)
                # A trigger set off still counts: the game checks it and runs it.
                outcome = replace(outcome, fired=fired)
            else:
                conv, outcome = conclude(conv, prompt, answer, fired)
            await store.put(player, key, conv)
            return TurnAnswer.of(outcome)

    return api
