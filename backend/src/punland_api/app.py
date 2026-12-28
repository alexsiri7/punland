"""FastAPI application factory."""

import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress

import sqlalchemy as sa
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

from . import (
    __version__,
    account_data,
    auth,
    board,
    dialogue,
    dialogue_store,
    director,
    limits,
    saves,
    song,
    telemetry,
    usage,
)
from .annie import AnnieSheets
from .bundles import BundleSheets
from .characters import HintLadder, Says, load_characters, load_hints, load_says
from .collaborators import Collaborators
from .config import Settings
from .model import Model, model_from_settings

logger = logging.getLogger(__name__)

# Seconds between tries at a database that couldn't be used at startup; the last repeats.
MIGRATE_RETRY_DELAYS: tuple[float, ...] = (2, 5, 10, 30, 60)

# New players' first saves one client address can make per UTC day.
NEW_PLAYERS_PER_CLIENT = 20


def default_rules() -> list[limits.Rule]:
    """Requests one client address can make to each route: a burst, then so many a minute."""
    return [
        limits.Rule(frozenset({"POST"}), "/dialogue/turn", limits.RateLimiter(20, 20)),
        limits.Rule(frozenset({"POST"}), "/dialogue/prompt", limits.RateLimiter(60, 60)),
        limits.Rule(frozenset({"POST"}), "/dialogue/evaluate", limits.RateLimiter(60, 60)),
        limits.Rule(frozenset({"POST"}), "/dialogue/restore", limits.RateLimiter(60, 60)),
        limits.Rule(frozenset({"POST"}), "/song/compose", limits.RateLimiter(5, 5)),
        limits.Rule(frozenset({"POST"}), "/week/direct", limits.RateLimiter(5, 5)),
        limits.Rule(frozenset({"POST"}), "/board/story", limits.RateLimiter(5, 5)),
        limits.Rule(frozenset({"PUT", "DELETE"}), "/saves", limits.RateLimiter(30, 30)),
        limits.Rule(frozenset({"GET"}), "/saves", limits.RateLimiter(30, 30)),
        limits.Rule(frozenset({"POST"}), "/saves/import", limits.RateLimiter(5, 5)),
        limits.Rule(frozenset({"POST"}), "/auth/google", limits.RateLimiter(10, 10)),
        limits.Rule(frozenset({"POST"}), "/auth/google/idtoken", limits.RateLimiter(10, 10)),
        limits.Rule(frozenset({"POST"}), "/telemetry", limits.RateLimiter(20, 20)),
        limits.Rule(frozenset({"POST"}), "/feedback", limits.RateLimiter(5, 5)),
        limits.Rule(frozenset({"GET", "DELETE"}), "/account/data", limits.RateLimiter(5, 5)),
        limits.Rule(frozenset({"GET"}), "/dev/", limits.RateLimiter(30, 30)),
        limits.Rule(frozenset({"GET"}), "/dev/report", limits.RateLimiter(5, 5)),
    ]


async def _refuse_invalid(request: Request, error: RequestValidationError) -> JSONResponse:
    """422 without the refused values: a NaN or Infinity among them can't be written as JSON."""
    detail = [{key: e[key] for key in ("type", "loc", "msg")} for e in error.errors()]
    return JSONResponse({"detail": detail}, status_code=422)


def _migrated(engine: sa.Engine, first: bool = False) -> bool:
    """Migrates the database; False (logged) when it can't. Blocking: call it in a thread."""
    try:
        saves.migrate(engine)
        return True
    except Exception:
        if first:
            logger.exception("autosave paused: database unusable or migration failed; retrying")
        else:
            logger.warning("autosave still paused: database unusable or migration failed")
        return False


async def _keep_trying(app: FastAPI, engine: sa.Engine) -> None:
    """Migrates in the background until it works, then turns saves on."""
    tries = 1
    while True:
        await asyncio.sleep(MIGRATE_RETRY_DELAYS[min(tries - 1, len(MIGRATE_RETRY_DELAYS) - 1)])
        tries += 1
        if await run_in_threadpool(_migrated, engine):
            app.state.saves_engine = engine
            logger.warning("autosave enabled after %d tries", tries)
            return


def create_app(
    settings: Settings | None = None,
    model: Model | None = None,
    allowance: dialogue_store.TurnAllowance | None = None,
    bundles: BundleSheets | None = None,
    annie: AnnieSheets | None = None,
    rules: list[limits.Rule] | None = None,
    keys: auth.GoogleKeys | None = None,
    collaborators: Collaborators | None = None,
    used: auth.UsedSignIns | None = None,
    exchange: auth.Exchange | None = None,
    says: tuple[Says, ...] | None = None,
    hints: tuple[HintLadder, ...] | None = None,
) -> FastAPI:
    settings = settings or Settings.from_env()
    quota = saves.StorageQuota(settings.max_saves, settings.max_storage_bytes)
    total_calls = limits.DailyCounter(settings.daily_model_calls)
    account_calls = limits.DailyCounter(settings.account_model_calls)
    turns = allowance or dialogue_store.TurnAllowance(
        per_day=settings.account_turns_per_day, dev_factor=settings.dev_limit_factor
    )
    kept = usage.KeptCalls(total_calls, {usage.ACCOUNT: account_calls, usage.TURNS: turns.live})

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        # A database that is missing, misconfigured, down or fails to migrate disables saves
        # (503), never the API: the game keeps its saves in the browser meanwhile. One that is
        # only out of reach at startup (full up while the last deploy still holds connections)
        # is tried again in the background, and saves come back once it answers.
        app.state.saves_engine = None
        engine: sa.Engine | None = None
        retry: asyncio.Task[None] | None = None
        if settings.database_url:
            try:
                engine = saves.connect(settings.database_url)
            except Exception:
                logger.exception("autosave disabled: DATABASE_URL unusable")
        if engine is not None:
            if await run_in_threadpool(_migrated, engine, True):
                app.state.saves_engine = engine
            else:
                retry = asyncio.create_task(_keep_trying(app, engine))
        # The day's model calls and turns are kept in the database while it is usable (usage.py).
        current = lambda: getattr(app.state, "saves_engine", None)  # noqa: E731
        # Read back before the first request, or a turn that beat it would count from zero.
        await kept.flush_now(current, limits._today)
        keeping = asyncio.create_task(kept.keep(current, limits._today))
        yield
        keeping.cancel()
        with suppress(asyncio.CancelledError):
            await keeping
        await kept.flush_now(current, limits._today)
        if retry is not None:
            retry.cancel()
            with suppress(asyncio.CancelledError):
                await retry
        if engine is not None:
            engine.dispose()

    app = FastAPI(
        title="Tune Story API",
        lifespan=lifespan,
        version=__version__,
        docs_url=None if settings.environment == "production" else "/docs",
        redoc_url=None,
        openapi_url=None if settings.environment == "production" else "/openapi.json",
    )
    app.exception_handler(RequestValidationError)(_refuse_invalid)
    # At warning level so it shows in the deploy log (no logging setup raises app loggers to info).
    logger.warning(
        "client addresses from %s",
        f"the {settings.edge_header} header" if settings.edge_header else "the socket",
    )
    if settings.edge_header and not settings.proxy_key:
        logger.warning(
            "PUNLAND_PROXY_KEY is unset: requests aren't checked to come through our own "
            "Cloudflare zone, so a caller may be able to choose the client it is counted as"
        )
    app.state.storage_quota = quota
    app.state.new_players = limits.DailyCounter(NEW_PLAYERS_PER_CLIENT)
    app.state.auth = auth.Auth(
        client_id=settings.google_client_id,
        secret=settings.session_secret,
        hours=settings.session_hours,
        dev_origins=settings.dev_origins,
        keys=keys or auth.GoogleKeys(),
        collaborators=collaborators or Collaborators(),
        used=used or auth.UsedSignIns(),
        exchange=exchange
        or (
            auth.GoogleCode(settings.google_client_id, settings.google_client_secret)
            if settings.google_client_id and settings.google_client_secret
            else None
        ),
        sites=settings.cors_origins,
        test_login=settings.test_login,
    )
    # Per Google account, on top of the per-address limits below.
    app.state.account_writes = limits.RateLimiter(
        settings.account_save_burst, settings.account_saves_per_minute
    )
    app.state.max_save_bytes = settings.max_save_bytes
    app.state.save_slots = settings.save_slots
    # Added before CORS, so CORS wraps it: a refusal still carries the CORS headers, and
    # preflights are answered before they count.
    app.add_middleware(
        limits.RequestLimits,
        address=limits.ClientAddress(
            settings.edge_header, settings.cloudflare_ranges, settings.proxy_key
        ),
        rules=default_rules() if rules is None else rules,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.cors_origins),
        allow_origin_regex=settings.cors_origin_regex,
        allow_methods=["GET", "POST", "PUT", "DELETE"],
        allow_headers=["Content-Type", "Authorization"],
        max_age=600,
    )
    app.add_middleware(limits.SecurityHeaders)

    @app.get("/health")
    async def health() -> dict[str, str]:
        """Liveness check used by Railway and pipeline-health."""
        return {"status": "ok", "version": __version__}

    app.include_router(auth.router)
    app.include_router(saves.router)
    app.include_router(telemetry.router(dev_log_token=settings.dev_log_token))
    # The dialogue and the dream's songs share the model's budgets, the account's turns for the
    # day, the conversations (a song hears what a character said) and the games' sheets.
    dev = settings.dev_limit_factor
    budgeted = limits.BudgetedModel(
        model or model_from_settings(settings),
        total=total_calls,
        per_client=limits.DailyCounter(settings.client_model_calls),
        per_account=account_calls,
        # The dev site's own budgets, in memory only (a restart there starts the day afresh).
        dev=limits.Budgets(
            total=limits.DailyCounter(settings.daily_model_calls * dev),
            per_client=limits.DailyCounter(settings.client_model_calls * dev),
            per_account=limits.DailyCounter(settings.account_model_calls * dev),
        ),
    )
    characters = load_characters()
    world_says = load_says() if says is None else says
    game_hints = load_hints(characters) if hints is None else hints
    store = dialogue_store.DialogueStore(
        lambda: getattr(app.state, "saves_engine", None), quota=quota
    )
    app.include_router(account_data.router(store))
    bundles = bundles or BundleSheets()
    annie = annie or AnnieSheets()
    app.include_router(
        dialogue.router(
            budgeted,
            characters,
            store,
            turns,
            bundles,
            annie,
            world_says,
            game_hints,
            allow_local_dev=settings.test_login and settings.environment != "production",
        )
    )
    app.include_router(song.router(budgeted, characters, store, turns, bundles, annie))
    app.include_router(director.router(budgeted, turns, world_says))
    app.include_router(board.router(budgeted, turns))
    return app


app = create_app()
