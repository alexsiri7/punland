"""A player's own data: a copy of all of it, and deleting it (accounts spec, "Your data").

GET and DELETE /account/data cover the whole Google account, whichever site or save slot a row is
from. The tables come from saves.metadata: rows with a `player_id` are matched on every player id
the account can have, rows with an `account` on the account's own id, so a new table keyed either
way is covered without a change here. A game from before sign-in sits under an anonymous id only
the browser knows, so it is included only when the request names it.
"""

import datetime as dt
import json
import logging
import uuid
from collections.abc import Iterator
from itertools import chain
from typing import Any

import sqlalchemy as sa
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse
from starlette.concurrency import run_in_threadpool

from . import saves
from .auth import DEV, PROD, Account, SignedIn
from .dialogue_store import DialogueStore

# Rows read at a time: an account can have hundreds of thousands of play events, and the
# database pool has two connections, so each page takes one only while it is read.
PAGE_ROWS = 200

log = logging.getLogger(__name__)

# Each player id the account's games are under, and what the export says of it.
Players = dict[uuid.UUID, dict[str, Any]]


class ExportInterrupted(Exception):
    """The database failed part-way through a download, which breaks off."""


def _players(account: Account, slots: int, before_sign_in: uuid.UUID | None) -> Players:
    players: Players = {
        Account(account.sub, site).player(slot): {"site": site, "slot": slot}
        for site in (PROD, DEV)
        for slot in range(slots)
    }
    if before_sign_in is not None:
        # Accounts' ids are UUIDv5s, so nobody can name another account's games here.
        if before_sign_in.version != 4:
            raise HTTPException(422, "player: not an anonymous player id")
        players[before_sign_in] = {"site": None, "slot": None}
    return players


def _owned(table: sa.Table, account: Account, players: Players) -> sa.ColumnElement[bool] | None:
    if "player_id" in table.c:
        return table.c.player_id.in_(players)
    if "account" in table.c:
        return table.c.account == account.id
    return None


def erase(engine: sa.Engine, account: Account, players: Players) -> None:
    """Deletes the account's rows from every table, all or none.

    The day's usage counts (model_calls) stay, or deleting would hand out a new daily allowance;
    usage.save drops them once the day is over.
    """
    with engine.begin() as connection:
        for table in saves.metadata.sorted_tables:
            owned = _owned(table, account, players)
            if owned is not None:
                connection.execute(sa.delete(table).where(owned))


def _page(
    engine: sa.Engine,
    table: sa.Table,
    where: sa.ColumnElement[bool],
    after: sa.RowMapping | None,
) -> list[sa.RowMapping]:
    keys = list(table.primary_key.columns)
    query = sa.select(table).where(where).order_by(*keys).limit(PAGE_ROWS)
    if after is not None:
        last = [sa.literal(after[key.name], key.type) for key in keys]
        query = query.where(sa.tuple_(*keys) > sa.tuple_(*last))
    with engine.connect() as connection:
        return list(connection.execute(query).mappings())


def _pages(
    engine: sa.Engine, table: sa.Table, where: sa.ColumnElement[bool]
) -> Iterator[list[sa.RowMapping]]:
    page = saves.retrying_read(_page, engine, table, where, None)
    yield page
    while len(page) == PAGE_ROWS:
        page = saves.retrying_read(_page, engine, table, where, page[-1])
        yield page


def _exported(row: sa.RowMapping, players: Players) -> dict[str, Any]:
    data = {k: v for k, v in row.items() if k not in ("id", "account", "player_id")}
    return {**players[row["player_id"]], **data} if "player_id" in row else data


def export(
    engine: sa.Engine, account: Account, players: Players, not_stored: list[dict[str, Any]]
) -> Iterator[str]:
    """The account's data as the text of one JSON object, a page of rows at a time."""
    head = {"exported_at": dt.datetime.now(dt.UTC).isoformat(), "account": str(account.id)}
    text = json.dumps(head).removesuffix("}")
    for table in saves.metadata.sorted_tables:
        owned = _owned(table, account, players)
        if owned is None:
            # model_calls: its keys are "<what is counted>:<account id>" (usage.py).
            owned = table.c.key.endswith(f":{account.id}")
        text += f', "{table.name}": ['
        first = True
        for page in _pages(engine, table, owned):
            for row in page:
                text += "" if first else ", "
                text += json.dumps(_exported(row, players), default=lambda at: at.isoformat())
                first = False
            yield text
            text = ""
        text = "]"
    yield f'{text}, "conversations_not_stored": {json.dumps(not_stored)}}}'


def _or_broken_off(parts: Iterator[str]) -> Iterator[str]:
    try:
        yield from parts
    except sa.exc.SQLAlchemyError as error:
        log.warning("account data download broke off: %s", type(error).__name__)
        # `from None`: the database's error holds the player's id, which mustn't reach the log.
        raise ExportInterrupted from None


def _unavailable(error: sa.exc.SQLAlchemyError) -> HTTPException:
    log.warning("account data unavailable: %s", type(error).__name__)
    return HTTPException(503, "account data is unavailable")


def _engine(request: Request) -> sa.Engine:
    engine: sa.Engine | None = request.app.state.saves_engine
    if engine is None:
        raise HTTPException(503, "account data is unavailable")
    return engine


def router(store: DialogueStore) -> APIRouter:
    routes = APIRouter()

    @routes.get("/account/data")
    async def download(
        request: Request, account: SignedIn, player: uuid.UUID | None = None
    ) -> StreamingResponse:
        """Everything kept of the account, as JSON; `player`, a game from before sign-in too."""
        players = _players(account, request.app.state.save_slots, player)
        not_stored = [
            {**players[owner], "character": character, "state": conversation.to_state()}
            for owner, character, conversation in store.unstored(players)
        ]
        parts = export(_engine(request), account, players, not_stored)
        try:
            # Read before answering, so a database that is down is a 503, not half a file.
            first = await run_in_threadpool(next, parts)
        except sa.exc.SQLAlchemyError as error:
            raise _unavailable(error) from error
        return StreamingResponse(
            chain([first], _or_broken_off(parts)),
            media_type="application/json",
            headers={"Cache-Control": "no-store"},
        )

    @routes.delete("/account/data", status_code=204)
    async def delete(request: Request, account: SignedIn, player: uuid.UUID | None = None) -> None:
        """Deletes everything kept of the account but the day's usage counts."""
        players = _players(account, request.app.state.save_slots, player)
        engine = _engine(request)
        try:
            async with store.erasing(players):
                await run_in_threadpool(erase, engine, account, players)
        except sa.exc.SQLAlchemyError as error:
            raise _unavailable(error) from error

    return routes
