"""FastAPI application factory."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import sqlalchemy as sa
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from . import __version__, auth, dialogue, dialogue_store, limits, saves, song
from .annie import AnnieSheets
from .bundles import BundleSheets
from .characters import load_characters
from .collaborators import Collaborators
from .config import Settings
from .model import Model, model_from_settings

logger = logging.getLogger(__name__)

# New players' first saves one client address can make per UTC day.
NEW_PLAYERS_PER_CLIENT = 20


def default_rules() -> list[limits.Rule]:
    """Requests one client address can make to each route: a burst, then so many a minute."""
    return [
        limits.Rule(frozenset({"POST"}), "/dialogue/turn", limits.RateLimiter(20, 20)),
        limits.Rule(frozenset({"POST"}), "/song/compose", limits.RateLimiter(5, 5)),
        limits.Rule(frozenset({"PUT", "DELETE"}), "/saves", limits.RateLimiter(30, 30)),
        limits.Rule(frozenset({"GET"}), "/saves", limits.RateLimiter(30, 30)),
        limits.Rule(frozenset({"POST"}), "/saves/import", limits.RateLimiter(5, 5)),
        limits.Rule(frozenset({"POST"}), "/auth/google", limits.RateLimiter(10, 10)),
    ]


def create_app(
    settings: Settings | None = None,
    model: Model | None = None,
    allowance: dialogue_store.TurnAllowance | None = None,
    bundles: BundleSheets | None = None,
    annie: AnnieSheets | None = None,
    rules: list[limits.Rule] | None = None,
    keys: auth.GoogleKeys | None = None,
    collaborators: Collaborators | None = None,
    exchange: auth.Exchange | None = None,
) -> FastAPI:
    settings = settings or Settings.from_env()
    quota = saves.StorageQuota(settings.max_saves, settings.max_storage_bytes)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        # A database that is missing, misconfigured, down or fails to migrate disables saves
        # (503), never the API: the game keeps its saves in the browser meanwhile.
        app.state.saves_engine = None
        engine: sa.Engine | None = None
        if settings.database_url:
            try:
                engine = saves.connect(settings.database_url)
                saves.migrate(engine)
                app.state.saves_engine = engine
            except Exception:
                logger.exception("autosave disabled: database unusable or migration failed")
        yield
        if engine is not None:
            engine.dispose()

    app = FastAPI(
        title="Tune Story API",
        lifespan=lifespan,
        version=__version__,
        docs_url=None if settings.environment == "production" else "/docs",
        redoc_url=None,
        openapi_url=None if settings.environment == "production" else "/openapi.json",
        # No OpenTelemetry logs: the API exports none, and FastAPI 0.165.1's request logger calls
        # opentelemetry-api 1.46's get_logger with positional arguments it no longer takes, failing
        # every request (its check for an unconfigured provider misses 1.46's moved proxy class).
        telemetry={"logs": False},
    )
    # At warning level so it shows in the deploy log (no logging setup raises app loggers to info).
    logger.warning(
        "client addresses from %s",
        f"the {settings.edge_header} header" if settings.edge_header else "the socket",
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
        address=limits.ClientAddress(settings.edge_header, settings.cloudflare_ranges),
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
    # The dialogue and the dream's songs share the model's budgets, the account's turns for the
    # day, the conversations (a song hears what a character said) and the games' sheets.
    budgeted = limits.BudgetedModel(
        model or model_from_settings(settings),
        total=limits.DailyCounter(settings.daily_model_calls),
        per_client=limits.DailyCounter(settings.client_model_calls),
    )
    characters = load_characters()
    store = dialogue_store.DialogueStore(
        lambda: getattr(app.state, "saves_engine", None), quota=quota
    )
    turns = allowance or dialogue_store.TurnAllowance(per_day=settings.account_turns_per_day)
    bundles = bundles or BundleSheets()
    annie = annie or AnnieSheets()
    app.include_router(dialogue.router(budgeted, characters, store, turns, bundles, annie))
    app.include_router(song.router(budgeted, characters, store, turns, bundles, annie))
    return app


app = create_app()
