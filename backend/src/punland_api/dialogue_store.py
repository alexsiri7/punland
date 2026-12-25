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
from collections import Counter, OrderedDict
from collections.abc import AsyncIterator, Callable, Collection
from contextlib import AsyncExitStack, asynccontextmanager
from typing import Any

import sqlalchemy as sa
from starlette.concurrency import run_in_threadpool

from . import saves
from .conversation import Conversation
from .limits import DEV_SITE

TURNS_PER_DAY = 500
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
        # Conversations whose stored copy couldn't be read: not written until it can be.
        self._unread: OrderedDict[tuple[uuid.UUID, str], None] = OrderedDict()
        # A lock lives while a turn holds or waits for it, then goes.
        self._locks: weakref.WeakValueDictionary[tuple[uuid.UUID, str], asyncio.Lock] = (
            weakref.WeakValueDictionary()
        )
        # Players being erased now, and how many erasures of each have started.
        self._erasing: Counter[uuid.UUID] = Counter()
        self._erasures: Counter[uuid.UUID] = Counter()

    def lock(self, player: uuid.UUID, character: str) -> asyncio.Lock:
        """Held from get to put, so overlapping turns in one conversation can't lose one."""
        key = (player, character)
        lock = self._locks.get(key)
        if lock is None:
            lock = self._locks[key] = asyncio.Lock()
        return lock

    def watch(self, player: uuid.UUID) -> Callable[[], bool]:
        """Call as a request that may store a conversation arrives; then ask it before put.

        False once an erasure of the player has overlapped the request, so what it read or was
        sent before the erasure is never stored after it.
        """
        during = self._erasing[player] > 0
        before = self._erasures[player]
        return lambda: not during and self._erasures[player] == before

    async def get(self, player: uuid.UUID, character: str) -> Conversation:
        """The conversation so far; never fails, whatever the database does.

        One kept in memory is newer than the database's (it is there because storing it
        failed), so it comes first. When the database can't be read, the turn goes on from
        memory (or a fresh conversation), and that conversation is not written over the
        stored one until a later read gets through: a character keeps what it remembers.
        """
        key = (player, character)
        if key in self._memory and key not in self._unread:
            return self._memory[key]
        engine = self._engine()
        if engine is not None:
            try:
                state = await run_in_threadpool(
                    saves.retrying_read, _load, engine, player, character
                )
            except (sa.exc.SQLAlchemyError, ValueError, KeyError, TypeError):
                log.exception("conversation not loaded; using memory, not storing it")
                self._unread[key] = None
                self._unread.move_to_end(key)
                while len(self._unread) > self._max_in_memory:
                    self._unread.popitem(last=False)
            else:
                if key in self._unread:
                    # What the stored conversation holds wins over the turns played without it.
                    del self._unread[key]
                    if state is not None:
                        self._memory.pop(key, None)
                if state is not None:
                    return Conversation.from_state(state)
        return self._memory.get(key, Conversation())

    async def put(self, player: uuid.UUID, character: str, conv: Conversation) -> None:
        key = (player, character)
        engine = self._engine()
        if engine is not None and key not in self._unread:
            try:
                state = conv.to_state()
                if await run_in_threadpool(_store, engine, player, character, state, self._quota):
                    self._memory.pop(key, None)
                    return
            except sa.exc.SQLAlchemyError:
                log.exception("conversation not stored; keeping it in memory")
        self._memory.pop(key, None)
        self._memory[key] = conv
        while len(self._memory) > self._max_in_memory:
            self._memory.popitem(last=False)

    def unstored(self, players: Collection[uuid.UUID]) -> list[tuple[uuid.UUID, str, Conversation]]:
        """The players' conversations held only in memory."""
        return [(*key, conv) for key, conv in self._memory.items() if key[0] in players]

    @asynccontextmanager
    async def erasing(self, players: Collection[uuid.UUID]) -> AsyncIterator[None]:
        """Held while the players' stored conversations are deleted; then forgets the rest.

        It waits for the writes their running turns may be making, and every request that
        overlaps it stores nothing (watch), so none puts a conversation back afterwards. When the
        deletion fails, what is in memory stays too.
        """
        # A set: a Counter would read a mapping's values as counts.
        erased = set(players)
        self._erasures.update(erased)
        self._erasing.update(erased)
        try:
            async with AsyncExitStack() as held:
                for key in sorted(key for key in self._locks if key[0] in players):
                    await held.enter_async_context(self.lock(*key))
                yield
                for kept in (self._memory, self._unread):
                    for key in [key for key in kept if key[0] in players]:
                        del kept[key]
        finally:
            self._erasing.subtract(erased)


class TurnAllowance:
    """AI dialogue turns per Google account per UTC day (dialogue spec, Spending limits).

    Kept in memory: the API is one process. Keyed by the account (auth.Account.id), which a
    client can't make up, so this bounds spending per person; the day's model budget for
    everyone together is limits.BudgetedModel's. An account's turns on the dev site (playtesting,
    collaborators only) are counted apart from its turns on the live site, `dev_factor` times as
    many a day.
    """

    def __init__(
        self,
        per_day: int = TURNS_PER_DAY,
        today: Callable[[], dt.date] = lambda: dt.datetime.now(dt.UTC).date(),
        max_players: int = MAX_PLAYERS_COUNTED,
        dev_factor: int = 1,
    ) -> None:
        self._per_day = per_day
        self._dev_per_day = per_day * dev_factor
        self._today = today
        self._max_players = max_players
        self._day: dt.date | None = None
        self._used: OrderedDict[tuple[uuid.UUID, bool], int] = OrderedDict()

    def take(self, player: uuid.UUID, site: str | None = None) -> bool:
        """Use one of the player's turns today on `site`; False once they have none left.

        Synchronous on purpose: check and increment can't interleave on the event loop.
        """
        day = self._today()
        if day != self._day:
            self._day, self._used = day, OrderedDict()
        dev = site == DEV_SITE
        per_day = self._dev_per_day if dev else self._per_day
        key = (player, dev)
        used = self._used.pop(key, 0)
        self._used[key] = min(used + 1, per_day)
        while len(self._used) > self._max_players:
            self._used.popitem(last=False)
        return used < per_day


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
        stored = saves.retrying_read(
            saves.exists, engine, table, table.c.player_id == player, table.c.character == character
        )
        if not stored and not quota.admits(engine):
            return False
    saves.upsert(
        engine, saves.conversations, {"player_id": player, "character": character, "state": state}
    )
    if quota is not None:
        quota.added(len(json.dumps(state)))
    return True
