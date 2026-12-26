"""Autosave: one saved game per Google account, kept in Postgres (progress spec, Autosave).

The player is the signed-in account (auth.py): its save is stored under a UUID derived from the
account's Google `sub`, the site (production or dev) and the save slot, never under its email.
Before sign-in existed the player was a UUID the browser made up; POST /saves/import moves such a
game into the account that signs in on that browser. The save is an
opaque JSON object: the backend never reads the game state, so new state (stats, acts)
needs no change here or in the schema. Conversations with characters are the backend's own
(dialogue_store.py keeps them in the conversations table) and go when the save is cleared.
"""

import datetime as dt
import json
import logging
import random
import threading
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from typing import Annotated, Any

import sqlalchemy as sa
from alembic import command
from alembic.config import Config
from fastapi import APIRouter, HTTPException, Query, Request, Response
from sqlalchemy.dialects import postgresql, sqlite
from starlette.concurrency import run_in_threadpool

from .auth import Account, SignedIn
from .limits import DailyCounter, RateLimiter, current_client

logger = logging.getLogger(__name__)

MAX_SAVE_BYTES = 512 * 1024

# Must match what migrations/versions build (tests/test_progress.py checks it). Unqualified, so
# it lives in the schema the role's search path names (punland / punland_staging).
metadata = sa.MetaData()
saves = sa.Table(
    "saves",
    metadata,
    sa.Column("player_id", sa.Uuid(), primary_key=True),
    sa.Column("game", sa.JSON().with_variant(postgresql.JSONB(), "postgresql"), nullable=False),
    sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
)
# One conversation per player and character (dialogue spec, Characters remember). It belongs
# to the player's game, so clearing the save (New game) clears it too.
conversations = sa.Table(
    "conversations",
    metadata,
    sa.Column("player_id", sa.Uuid(), primary_key=True),
    sa.Column("character", sa.String(40), primary_key=True),
    sa.Column("state", sa.JSON().with_variant(postgresql.JSONB(), "postgresql"), nullable=False),
    sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
)

# The day's model calls (usage.py), for everyone together ("total") and per account
# ("account:<id>"), and each account's chat turns ("turns:<id>"), so a restart or a deploy doesn't
# hand them out again. The day's play events and feedback are counted here too.
model_calls = sa.Table(
    "model_calls",
    metadata,
    sa.Column("day", sa.Date(), primary_key=True),
    sa.Column("key", sa.String(64), primary_key=True),
    sa.Column("calls", sa.Integer(), nullable=False),
)

# What players do and where they get stuck (telemetry.py): one row per event the game sends,
# under the account's id (a UUID from its Google `sub`, never its email). Pruned after
# telemetry.RETAIN_DAYS.
_ID = sa.BigInteger().with_variant(sa.Integer(), "sqlite")
_DOC = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")
play_events = sa.Table(
    "play_events",
    metadata,
    sa.Column("id", _ID, primary_key=True, autoincrement=True),
    sa.Column("at", sa.DateTime(timezone=True), nullable=False),
    sa.Column("account", sa.Uuid(), nullable=False),
    sa.Column("site", sa.String(8), nullable=False),
    sa.Column("session", sa.String(40), nullable=False),
    sa.Column("game", sa.String(80), nullable=False),
    sa.Column("kind", sa.String(40), nullable=False),
    sa.Column("data", _DOC, nullable=False),
)
# Feedback players send from the Settings menu, with where they were in the game if they let it.
# Pruned after telemetry.FEEDBACK_RETAIN_DAYS.
feedback = sa.Table(
    "feedback",
    metadata,
    sa.Column("id", _ID, primary_key=True, autoincrement=True),
    sa.Column("at", sa.DateTime(timezone=True), nullable=False),
    sa.Column("account", sa.Uuid(), nullable=False),
    sa.Column("site", sa.String(8), nullable=False),
    sa.Column("session", sa.String(40), nullable=False),
    sa.Column("game", sa.String(80), nullable=False),
    sa.Column("message", sa.Text(), nullable=False),
    sa.Column("context", _DOC, nullable=False),
)


# Postgres connections the API holds at most: POOL_SIZE kept, POOL_OVERFLOW more under load.
# The punland role may open 5 on the shared Supabase project (rolconnlimit), and while Railway
# deploys, the old container and the new one are both up: 2 x 2 leaves one for the backups.
# SQLAlchemy's default (5 + 10) ran into "too many connections for role" at every deploy.
POOL_SIZE = 2
POOL_OVERFLOW = 0
# Seconds a request waits for one of those before giving up (503) instead of piling up.
POOL_TIMEOUT = 5
# Connections older than this are replaced, so none outlives a pooler's idle cut-off.
POOL_RECYCLE = 300
CONNECT_TIMEOUT = 5
# Reads retried on a connection error: the waits before the 2nd and 3rd tries (jittered).
READ_RETRY_DELAYS = (0.2, 0.6)


def connect(url: str) -> sa.Engine:
    parsed = sa.make_url(url)
    # Supabase hands out postgresql:// URLs, which SQLAlchemy would give to psycopg2.
    if parsed.drivername == "postgresql":
        parsed = parsed.set(drivername="postgresql+psycopg")
    # hide_parameters keeps the values, which can be what players typed, out of SQLAlchemy's errors.
    # The database's own text can still quote them: see error_label.
    if parsed.get_backend_name() != "postgresql":
        return sa.create_engine(parsed, pool_pre_ping=True, hide_parameters=True)
    return sa.create_engine(
        parsed,
        hide_parameters=True,
        pool_size=POOL_SIZE,
        max_overflow=POOL_OVERFLOW,
        pool_timeout=POOL_TIMEOUT,
        pool_recycle=POOL_RECYCLE,
        pool_pre_ping=True,
        # No server-side prepared statements: Supabase's transaction pooler (port 6543) hands
        # each transaction to any backend, where a statement prepared on another isn't.
        connect_args={"connect_timeout": CONNECT_TIMEOUT, "prepare_threshold": None},
    )


def retrying_read[T](
    read: Callable[..., T],
    *args: Any,
    delays: tuple[float, ...] | None = None,
    sleep: Callable[[float], None] = time.sleep,
) -> T:
    """read(*args), tried again after each of `delays` while the database can't be reached.

    Only for reads (safe to repeat). Blocking: call it in a thread.
    """
    for delay in READ_RETRY_DELAYS if delays is None else delays:
        try:
            return read(*args)
        except sa.exc.OperationalError:
            logger.warning("database read failed; trying again in %.1fs", delay)
            sleep(delay * random.uniform(0.75, 1.25))  # noqa: S311 (jitter, not security)
    return read(*args)


def migrate(engine: sa.Engine) -> None:
    config = Config()
    config.set_main_option("script_location", "punland_api:migrations")
    with engine.begin() as connection:
        config.attributes["connection"] = connection
        command.upgrade(config, "head")


def load(engine: sa.Engine, player: uuid.UUID) -> dict[str, Any] | None:
    with engine.connect() as connection:
        query = sa.select(saves.c.game).where(saves.c.player_id == player)
        return connection.execute(query).scalar_one_or_none()


def upsert(engine: sa.Engine, table: sa.Table, row: dict[str, Any]) -> None:
    """Insert the row, or overwrite the one with its primary key; stamps updated_at."""
    insert = postgresql.insert if engine.dialect.name == "postgresql" else sqlite.insert
    stmt = insert(table).values(**row, updated_at=dt.datetime.now(dt.UTC))
    stmt = stmt.on_conflict_do_update(
        index_elements=list(table.primary_key.columns),
        set_={c.name: stmt.excluded[c.name] for c in table.columns if not c.primary_key},
    )
    with engine.begin() as connection:
        connection.execute(stmt)


def exists(engine: sa.Engine, table: sa.Table, *where: sa.ColumnElement[bool]) -> bool:
    with engine.connect() as connection:
        return (
            connection.execute(sa.select(sa.literal(1)).select_from(table).where(*where)).first()
            is not None
        )


@dataclass(frozen=True)
class Usage:
    saves: int
    bytes: int


def usage(engine: sa.Engine) -> Usage:
    """How many saves there are, and the bytes the API's tables take."""
    with engine.connect() as connection:
        count = connection.execute(sa.select(sa.func.count()).select_from(saves)).scalar_one()
        if engine.dialect.name == "postgresql":
            # Table, indexes and TOAST: the space the database counts against its plan.
            size = connection.execute(
                sa.text(
                    "SELECT pg_total_relation_size('saves')"
                    " + pg_total_relation_size('conversations')"
                )
            ).scalar_one()
        else:
            size = sum(
                connection.execute(
                    sa.select(sa.func.coalesce(sa.func.sum(sa.func.length(t.c[col])), 0))
                ).scalar_one()
                for t, col in ((saves, "game"), (conversations, "state"))
            )
    return Usage(saves=int(count), bytes=int(size))


class StorageQuota:
    """A ceiling on what the API stores: so many saves, so many bytes in its tables.

    Past it, rows for new players are refused; players already stored keep saving. The usage is
    read at most every `ttl` seconds, and what is added in between is counted on top.
    """

    def __init__(
        self,
        max_saves: int,
        max_bytes: int,
        ttl: float = 30.0,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.max_saves = max_saves
        self.max_bytes = max_bytes
        self._ttl = ttl
        self._clock = clock
        self._lock = threading.Lock()
        self._usage: Usage | None = None
        self._read_at = 0.0

    def admits(self, engine: sa.Engine, new_save: bool = False) -> bool:
        """Whether a new row fits; blocking (call it in a thread)."""
        with self._lock:
            if self._usage is None or self._clock() - self._read_at >= self._ttl:
                self._usage = usage(engine)
                self._read_at = self._clock()
            current = self._usage
            fits = current.bytes < self.max_bytes and (
                not new_save or current.saves < self.max_saves
            )
            if fits and new_save:
                self._usage = Usage(saves=current.saves + 1, bytes=current.bytes)
            return fits

    def added(self, size: int) -> None:
        with self._lock:
            if self._usage is not None:
                self._usage = Usage(saves=self._usage.saves, bytes=self._usage.bytes + size)


def store(engine: sa.Engine, player: uuid.UUID, game: dict[str, Any]) -> None:
    upsert(engine, saves, {"player_id": player, "game": game})


def clear(engine: sa.Engine, player: uuid.UUID) -> None:
    with engine.begin() as connection:
        connection.execute(sa.delete(saves).where(saves.c.player_id == player))
        connection.execute(sa.delete(conversations).where(conversations.c.player_id == player))


def move_conversations(engine: sa.Engine, old: uuid.UUID, new: uuid.UUID) -> None:
    """Gives `new` the conversations `old` had with characters `new` hasn't talked to yet."""
    with engine.begin() as connection:
        taken = sa.select(conversations.c.character).where(conversations.c.player_id == new)
        connection.execute(
            sa.update(conversations)
            .where(conversations.c.player_id == old, conversations.c.character.not_in(taken))
            .values(player_id=new)
        )
        connection.execute(sa.delete(conversations).where(conversations.c.player_id == old))
        connection.execute(sa.delete(saves).where(saves.c.player_id == old))


router = APIRouter()


def _engine(request: Request) -> sa.Engine:
    engine: sa.Engine | None = request.app.state.saves_engine
    if engine is None:
        raise HTTPException(503, "saves are unavailable")
    return engine


def error_label(error: sa.exc.SQLAlchemyError) -> str:
    """A failed write as the log may hold it: its type and the driver's, such as
    `DataError (UntranslatableCharacter)`. Never its text, where Postgres can quote the row."""
    cause = getattr(error, "orig", None)
    name = type(error).__name__
    return name if cause is None else f"{name} ({type(cause).__name__})"


def _unavailable(error: sa.exc.SQLAlchemyError) -> HTTPException:
    logger.error("saves database error: %s", error_label(error))
    return HTTPException(503, "saves are unavailable")


def _player(request: Request, account: Account, slot: int) -> uuid.UUID:
    if not 0 <= slot < request.app.state.save_slots:
        raise HTTPException(422, "no such save slot")
    return account.player(slot)


def _write_allowed(request: Request, account: Account) -> None:
    """Save writes per account: a burst, then so many a minute (on top of the per-address one)."""
    writes: RateLimiter | None = getattr(request.app.state, "account_writes", None)
    if writes is not None and not writes.take(str(account.id)):
        raise HTTPException(429, "too many saves", headers={"Retry-After": "60"})


async def _body(request: Request, limit: int) -> dict[str, Any]:
    body = bytearray()
    async for chunk in request.stream():
        body += chunk
        if len(body) > limit:
            raise HTTPException(413, f"a save is at most {limit} bytes")
    try:
        data = json.loads(body)
    except ValueError as error:
        raise HTTPException(422, "a save is a JSON object") from error
    if not isinstance(data, dict):
        raise HTTPException(422, "a save is a JSON object")
    return data


async def _store(request: Request, player: uuid.UUID, game: dict[str, Any]) -> None:
    """Stores a player's game, within the per-address new-player and storage limits."""
    engine = _engine(request)
    quota: StorageQuota | None = getattr(request.app.state, "storage_quota", None)
    new_players: DailyCounter | None = getattr(request.app.state, "new_players", None)
    try:
        if not await run_in_threadpool(
            retrying_read, exists, engine, saves, saves.c.player_id == player
        ):
            # A new player: one client starts only so many a day, and only while there is room.
            client = current_client.get()
            if new_players is not None and client is not None and not new_players.take(client):
                raise HTTPException(429, "too many new players")
            if quota is not None and not await run_in_threadpool(quota.admits, engine, True):
                logger.warning("saves full: a new player's save was not stored")
                raise HTTPException(507, "saves are full")
        await run_in_threadpool(store, engine, player, game)
    except sa.exc.SQLAlchemyError as error:
        raise _unavailable(error) from error
    if quota is not None:
        quota.added(len(json.dumps(game)))


Slot = Annotated[int, Query()]


@router.get("/saves")
def get_save(request: Request, account: SignedIn, slot: Slot = 0) -> Any:
    player = _player(request, account, slot)
    try:
        game = retrying_read(load, _engine(request), player)
    except sa.exc.SQLAlchemyError as error:
        raise _unavailable(error) from error
    # No save is 204, not 404: the browser logs every 404 as a console error.
    return Response(status_code=204) if game is None else game


@router.put("/saves", status_code=204)
async def put_save(request: Request, account: SignedIn, slot: Slot = 0) -> None:
    player = _player(request, account, slot)
    _write_allowed(request, account)
    game = await _body(request, request.app.state.max_save_bytes)
    await _store(request, player, game)


@router.delete("/saves", status_code=204)
def delete_save(request: Request, account: SignedIn, slot: Slot = 0) -> None:
    player = _player(request, account, slot)
    _write_allowed(request, account)
    try:
        clear(_engine(request), player)
    except sa.exc.SQLAlchemyError as error:
        raise _unavailable(error) from error


@router.post("/saves/import", status_code=204)
async def import_save(request: Request, account: SignedIn, slot: Slot = 0) -> None:
    """Brings the game this browser played before sign-in into the account.

    The body is {"player": <the browser's old anonymous id>, "game": <its save>}; with no
    game, the old player's save kept here is taken (a browser whose own copy was lost). The game
    becomes the account's save in `slot`, and the old player's conversations with characters
    move with it (those the account has no conversation with yet); the old player's rows go.
    Only an old anonymous id (a UUIDv4) can be imported from, never another account's.
    """
    player = _player(request, account, slot)
    _write_allowed(request, account)
    data = await _body(request, request.app.state.max_save_bytes + 256)
    try:
        old = uuid.UUID(str(data.get("player")))
    except ValueError as error:
        raise HTTPException(422, "player: not an anonymous player id") from error
    if old.version != 4 or old == player:
        raise HTTPException(422, "player: not an anonymous player id")
    game = data.get("game")
    if game is None:
        try:
            game = await run_in_threadpool(retrying_read, load, _engine(request), old)
        except sa.exc.SQLAlchemyError as error:
            raise _unavailable(error) from error
        if game is None:
            raise HTTPException(404, "no save to import")
    if not isinstance(game, dict):
        raise HTTPException(422, "game: a save is a JSON object")
    await _store(request, player, game)
    try:
        await run_in_threadpool(move_conversations, _engine(request), old, player)
    except sa.exc.SQLAlchemyError as error:
        raise _unavailable(error) from error
