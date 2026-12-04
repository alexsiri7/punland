"""What the dialogue route keeps between turns: conversations and the players' turn allowance.

Each player gets TURNS_PER_DAY model-backed turns per UTC day (dialogue spec, Spending
limits); after that every character answers with its canned line and the reason "turns", and the
game offers what the character still holds (dialogue spec, "Never silent while a character holds
what you need").
"""

import asyncio
import datetime as dt
import json
import logging
import uuid
import weakref
from collections import OrderedDict
from collections.abc import Callable
from typing import Any

import sqlalchemy as sa
from starlette.concurrency import run_in_threadpool

from . import saves
from .conversation import Conversation

TURNS_PER_DAY = 100
# Conversations kept in memory while the database can't take them, and players whose turns
# today are counted: the least recently used go first past these.
MAX_IN_MEMORY = 2_000
MAX_PLAYERS_COUNTED = 20_000

log = logging.getLogger(__name__)


class DialogueStore:
    """Conversations per (player, character), kept in the database next to the player's save.

    Without a usable database (none configured, or an error on this call) they are kept in
    memory instead, so the dialogue never fails because the database does.
    """

    def __init__(
        self,
        engine: Callable[[], sa.Engine | None],
        quota: "saves.StorageQuota | None" = None,
        max_in_memory: int = MAX_IN_MEMORY,
    ) -> None:
        """engine gives the database as of each call: the app only connects once it starts.

        With a quota, a conversation that isn't stored yet is stored only while the quota has
        room; otherwise it is kept in memory.
        """
        self._engine = engine
        self._quota = quota
        self._max_in_memory = max_in_memory
        self._memory: OrderedDict[tuple[uuid.UUID, str], Conversation] = OrderedDict()
        # A lock lives while a turn holds or waits for it, then goes.
        self._locks: weakref.WeakValueDictionary[tuple[uuid.UUID, str], asyncio.Lock] = (
            weakref.WeakValueDictionary()
        )

    def lock(self, player: uuid.UUID, character: str) -> asyncio.Lock:
        """Held from get to put, so overlapping turns in one conversation can't lose one."""
        key = (player, character)
        lock = self._locks.get(key)
        if lock is None:
            lock = self._locks[key] = asyncio.Lock()
        return lock

    async def get(self, player: uuid.UUID, character: str) -> Conversation:
        engine = self._engine()
        if engine is not None:
            try:
                state = await run_in_threadpool(_load, engine, player, character)
                if state is not None:
                    return Conversation.from_state(state)
            except (sa.exc.SQLAlchemyError, ValueError, KeyError, TypeError):
                log.exception("conversation not loaded; using memory")
        return self._memory.get((player, character), Conversation())

    async def put(self, player: uuid.UUID, character: str, conv: Conversation) -> None:
        engine = self._engine()
        if engine is not None:
            try:
                state = conv.to_state()
                if await run_in_threadpool(_store, engine, player, character, state, self._quota):
                    self._memory.pop((player, character), None)
                    return
            except sa.exc.SQLAlchemyError:
                log.exception("conversation not stored; keeping it in memory")
        self._memory.pop((player, character), None)
        self._memory[(player, character)] = conv
        while len(self._memory) > self._max_in_memory:
            self._memory.popitem(last=False)


class TurnAllowance:
    """AI dialogue turns per Google account per UTC day (dialogue spec, Spending limits).

    Kept in memory: the API is one process. Keyed by the account (auth.Account.id), which a
    client can't make up, so this bounds spending per person; the day's model budget for
    everyone together is limits.BudgetedModel's.
    """

    def __init__(
        self,
        per_day: int = TURNS_PER_DAY,
        today: Callable[[], dt.date] = lambda: dt.datetime.now(dt.UTC).date(),
        max_players: int = MAX_PLAYERS_COUNTED,
    ) -> None:
        self._per_day = per_day
        self._today = today
        self._max_players = max_players
        self._day: dt.date | None = None
        self._used: OrderedDict[uuid.UUID, int] = OrderedDict()

    def take(self, player: uuid.UUID) -> bool:
        """Use one of the player's turns today; False once they have none left.

        Synchronous on purpose: check and increment can't interleave on the event loop.
        """
        day = self._today()
        if day != self._day:
            self._day, self._used = day, OrderedDict()
        used = self._used.pop(player, 0)
        self._used[player] = min(used + 1, self._per_day)
        while len(self._used) > self._max_players:
            self._used.popitem(last=False)
        return used < self._per_day


def _load(engine: sa.Engine, player: uuid.UUID, character: str) -> dict[str, Any] | None:
    table = saves.conversations
    query = sa.select(table.c.state).where(
        table.c.player_id == player, table.c.character == character
    )
    with engine.connect() as connection:
        return connection.execute(query).scalar_one_or_none()


def _store(
    engine: sa.Engine,
    player: uuid.UUID,
    character: str,
    state: dict[str, Any],
    quota: saves.StorageQuota | None,
) -> bool:
    """Stores the conversation; False when it is a new row and the quota has no room."""
    if quota is not None:
        table = saves.conversations
        stored = saves.exists(
            engine, table, table.c.player_id == player, table.c.character == character
        )
        if not stored and not quota.admits(engine):
            return False
    saves.upsert(
        engine, saves.conversations, {"player_id": player, "character": character, "state": state}
    )
    if quota is not None:
        quota.added(len(json.dumps(state)))
    return True
