"""Telemetry and feedback: what players do, where they get stuck, and what they tell us.

POST /telemetry takes a batch of the game's play events (rooms entered, goals reached, items
used, conversations, a heartbeat of active play with the open goals) and keeps one row each in
play_events; POST /feedback keeps a player's message, with where they were in the game when
they let it go along. Both are the signed-in account's, under its id (a UUID from the Google
`sub`, never the email), and both are best effort: the game never waits on them.

The game sends no telemetry when the player turns "Share play data" off in Settings. Events are
kept RETAIN_DAYS and then pruned; feedback is kept. scripts/play_report.sql reads them.
"""

import datetime as dt
import json
import logging
import re
import threading
import time
from typing import Annotated, Any

import sqlalchemy as sa
from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, Field, field_validator
from starlette.concurrency import run_in_threadpool

from .auth import SignedIn
from .limits import DailyCounter
from .saves import feedback, play_events

logger = logging.getLogger(__name__)

# A batch holds at most this many events, each with this much data (as JSON).
MAX_EVENTS = 100
MAX_EVENT_DATA = 2048
# Events one account may send in a UTC day; past it they are dropped (204, no error).
EVENTS_PER_DAY = 5000
# Feedback one account may send in a UTC day, its length, and the context sent with it (as JSON).
FEEDBACK_PER_DAY = 30
MAX_MESSAGE = 4000
MAX_CONTEXT = 96 * 1024
# How long events are kept, and how often the older ones are pruned.
RETAIN_DAYS = 180
PRUNE_EVERY = 3600.0
# How far back a client's event time may lie behind the batch it came in (a page left open).
MAX_AGE = dt.timedelta(days=1)

KIND = re.compile(r"^[A-Za-z][A-Za-z0-9_.-]{0,39}$")

Text40 = Annotated[str, Field(min_length=1, max_length=40)]
Text80 = Annotated[str, Field(min_length=1, max_length=80)]


class PlayEvent(BaseModel):
    kind: Text40
    # The client's clock, in milliseconds since the epoch, when it happened.
    t: int
    data: dict[str, Any] = Field(default_factory=dict)

    @field_validator("kind")
    @classmethod
    def _kind(cls, kind: str) -> str:
        if not KIND.match(kind):
            raise ValueError("not an event kind")
        return kind

    @field_validator("data")
    @classmethod
    def _small(cls, data: dict[str, Any]) -> dict[str, Any]:
        if len(json.dumps(data)) > MAX_EVENT_DATA:
            raise ValueError(f"an event's data is at most {MAX_EVENT_DATA} bytes")
        return data


class Batch(BaseModel):
    # One page's play, from the game starting to the page closing.
    session: Text40
    game: Text80
    # The client's clock when it sent the batch, to place its events on the server's.
    sent: int
    events: list[PlayEvent] = Field(max_length=MAX_EVENTS)


class Feedback(BaseModel):
    session: Text40
    game: Text80
    message: Annotated[str, Field(min_length=1, max_length=MAX_MESSAGE)]
    context: dict[str, Any] = Field(default_factory=dict)

    @field_validator("message")
    @classmethod
    def _said(cls, message: str) -> str:
        if not message.strip():
            raise ValueError("an empty message")
        return message.strip()

    @field_validator("context")
    @classmethod
    def _small(cls, context: dict[str, Any]) -> dict[str, Any]:
        if len(json.dumps(context)) > MAX_CONTEXT:
            raise ValueError(f"the context is at most {MAX_CONTEXT} bytes")
        return context


def _when(now: dt.datetime, sent: int, t: int) -> dt.datetime:
    """The server's time of an event the client stamped `t` in a batch it stamped `sent`."""
    behind = dt.timedelta(milliseconds=max(0, sent - t))
    return now - min(behind, MAX_AGE)


def record(engine: sa.Engine, rows: list[dict[str, Any]]) -> None:
    with engine.begin() as connection:
        connection.execute(sa.insert(play_events), rows)


def keep_feedback(engine: sa.Engine, row: dict[str, Any]) -> None:
    with engine.begin() as connection:
        connection.execute(sa.insert(feedback).values(**row))


def prune(engine: sa.Engine, now: dt.datetime) -> None:
    with engine.begin() as connection:
        connection.execute(
            sa.delete(play_events).where(play_events.c.at < now - dt.timedelta(days=RETAIN_DAYS))
        )


class Pruner:
    """Prunes old events at most every PRUNE_EVERY seconds, on the way of a write."""

    def __init__(self, every: float = PRUNE_EVERY) -> None:
        self._every = every
        self._last = -float("inf")
        self._lock = threading.Lock()

    def due(self) -> bool:
        with self._lock:
            now = time.monotonic()
            if now - self._last < self._every:
                return False
            self._last = now
            return True


def router() -> APIRouter:
    events_today = DailyCounter(EVENTS_PER_DAY)
    feedback_today = DailyCounter(FEEDBACK_PER_DAY)
    pruner = Pruner()
    routes = APIRouter()

    def engine_of(request: Request) -> sa.Engine:
        engine: sa.Engine | None = getattr(request.app.state, "saves_engine", None)
        if engine is None:
            raise HTTPException(503, "telemetry is unavailable")
        return engine

    @routes.post("/telemetry", status_code=204)
    async def post_telemetry(batch: Batch, request: Request, account: SignedIn) -> Response:
        engine = engine_of(request)
        now = dt.datetime.now(dt.UTC)
        rows = []
        for event in batch.events:
            if not events_today.take(account.id):
                break
            rows.append(
                {
                    "at": _when(now, batch.sent, event.t),
                    "account": account.id,
                    "site": account.site,
                    "session": batch.session,
                    "game": batch.game,
                    "kind": event.kind,
                    "data": event.data,
                }
            )
        try:
            if rows:
                await run_in_threadpool(record, engine, rows)
            if pruner.due():
                await run_in_threadpool(prune, engine, now)
        except sa.exc.SQLAlchemyError as error:
            logger.warning("play events not kept: %s", type(error).__name__)
            raise HTTPException(503, "telemetry is unavailable") from error
        return Response(status_code=204)

    @routes.post("/feedback", status_code=201)
    async def post_feedback(sent: Feedback, request: Request, account: SignedIn) -> dict[str, bool]:
        engine = engine_of(request)
        if not feedback_today.take(account.id):
            raise HTTPException(429, "that's a lot of feedback for one day; thank you!")
        row = {
            "at": dt.datetime.now(dt.UTC),
            "account": account.id,
            "site": account.site,
            "session": sent.session,
            "game": sent.game,
            "message": sent.message,
            "context": sent.context,
        }
        try:
            await run_in_threadpool(keep_feedback, engine, row)
        except sa.exc.SQLAlchemyError as error:
            logger.warning("feedback not kept: %s", type(error).__name__)
            raise HTTPException(503, "feedback is unavailable") from error
        # At warning level so it shows in the deploy log, where someone may be watching.
        logger.warning("feedback received (%d characters)", len(sent.message))
        return {"ok": True}

    return routes
