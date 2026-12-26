"""The live site's model calls and chat turns of the day, kept in the database so a restart or a
deploy doesn't reset them.

limits.BudgetedModel and dialogue_store.TurnAllowance count in memory (the API is one process).
This keeps the model calls of the day's budget ("total") and of each account ("account:<id>"),
and each account's turns ("turns:<id>"), in the model_calls table: read back when the database is
first usable, written every FLUSH_SECONDS and when the API stops. The per-address counts are not
kept: addresses are many and cheap, each would be a row, and it would store where players connect
from. Rows of earlier days are deleted as today's are written.

The day's play events and feedback (telemetry.py) are counted in the same table, by `add`, under
"<table>:total" and "<table>:<account id>".
"""

import asyncio
import datetime as dt
import logging
from collections.abc import Callable
from itertools import batched

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql, sqlite
from starlette.concurrency import run_in_threadpool

from .limits import DailyCounter
from .saves import model_calls

FLUSH_SECONDS = 60.0
# Three parameters a row: Postgres takes at most 65,535 in one statement, SQLite 32,766.
ROWS_PER_WRITE = 5_000
TOTAL = "total"
ACCOUNT = "account:"
TURNS = "turns:"

log = logging.getLogger(__name__)


def load(engine: sa.Engine, day: dt.date) -> dict[str, int]:
    with engine.connect() as connection:
        rows = connection.execute(
            sa.select(model_calls.c.key, model_calls.c.calls).where(model_calls.c.day == day)
        )
        return {key: int(calls) for key, calls in rows}


def save(engine: sa.Engine, day: dt.date, counts: dict[str, int]) -> None:
    """Writes the day's counts (a stored count that is larger stays) and drops earlier days."""
    with engine.begin() as connection:
        connection.execute(sa.delete(model_calls).where(model_calls.c.day < day))
        pg = engine.dialect.name == "postgresql"
        insert = postgresql.insert if pg else sqlite.insert
        larger = sa.func.greatest if pg else sa.func.max
        for rows in batched(counts.items(), ROWS_PER_WRITE):
            stmt = insert(model_calls).values(
                [{"day": day, "key": key, "calls": calls} for key, calls in rows]
            )
            stmt = stmt.on_conflict_do_update(
                index_elements=[model_calls.c.day, model_calls.c.key],
                set_={"calls": larger(model_calls.c.calls, stmt.excluded.calls)},
            )
            connection.execute(stmt)


def add(connection: sa.Connection, day: dt.date, counts: dict[str, int]) -> dict[str, int]:
    """Adds to the day's stored counts, in the caller's transaction; what they come to."""
    insert = postgresql.insert if connection.dialect.name == "postgresql" else sqlite.insert
    stmt = insert(model_calls).values(
        [{"day": day, "key": key, "calls": calls} for key, calls in counts.items()]
    )
    added = stmt.on_conflict_do_update(
        index_elements=[model_calls.c.day, model_calls.c.key],
        set_={"calls": model_calls.c.calls + stmt.excluded.calls},
    ).returning(model_calls.c.key, model_calls.c.calls)
    return {key: int(calls) for key, calls in connection.execute(added)}


class KeptCalls:
    """Moves the day's budget and the counts per account to and from the database.

    `by_account` has a counter per kind of count, by the prefix of its keys (ACCOUNT, TURNS).
    """

    def __init__(self, total: DailyCounter, by_account: dict[str, DailyCounter]) -> None:
        self._total = total
        self._by_account = by_account
        self._loaded = False

    def _counts(self, today: dt.date) -> dict[str, int]:
        """Today's counts; a counter last used on an earlier day has none."""
        counts: dict[str, int] = {}
        day, total = self._total.counts()
        if day == today and None in total:
            counts[TOTAL] = total[None]
        for prefix, counter in self._by_account.items():
            day, accounts = counter.counts()
            if day == today:
                counts.update({f"{prefix}{key}": used for key, used in accounts.items()})
        return counts

    def restore(self, engine: sa.Engine, day: dt.date) -> None:
        """Blocking: call it in a thread."""
        stored = load(engine, day)
        if TOTAL in stored:
            self._total.restore(day, {None: stored[TOTAL]})
        for prefix, counter in self._by_account.items():
            counter.restore(
                day,
                {k.removeprefix(prefix): v for k, v in stored.items() if k.startswith(prefix)},
            )
        self._loaded = True

    def flush(self, engine: sa.Engine, today: dt.date) -> None:
        """Blocking: call it in a thread. Reads the stored counts first, the first time."""
        if not self._loaded:
            self.restore(engine, today)
        save(engine, today, self._counts(today))

    async def keep(
        self,
        engine: Callable[[], sa.Engine | None],
        today: Callable[[], dt.date],
        every: float = FLUSH_SECONDS,
    ) -> None:
        """Flushes now and every `every` seconds, for as long as the API runs."""
        while True:
            await self.flush_now(engine, today)
            await asyncio.sleep(every)

    async def flush_now(
        self, engine: Callable[[], sa.Engine | None], today: Callable[[], dt.date]
    ) -> None:
        current = engine()
        if current is None:
            return
        try:
            await run_in_threadpool(self.flush, current, today())
        except Exception as exc:  # noqa: BLE001 (the counts in memory go on regardless)
            log.warning("model calls not kept: %s", type(exc).__name__)
