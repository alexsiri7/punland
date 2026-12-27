"""Settings from environment variables. Secrets come from Doppler/Railway, never the repo."""

import os
from dataclasses import dataclass, field

from .limits import CLOUDFLARE_RANGES

# The production site, its Cloudflare Pages preview deployments (<hash>.punland.pages.dev and
# <branch>.punland.pages.dev), the dev site (the Pages project punland-dev, built from main),
# the production Android Capacitor app (https://localhost, treated as production, never dev),
# and the dev Android Capacitor app (https://punland-dev-app.interstellarai.net, treated as dev).
# List only localhost and hostnames the owner controls: whoever controls a hostname can serve pages
# from its origin.
DEFAULT_ORIGINS = (
    "https://punland.interstellarai.net",
    "https://punland.pages.dev",
    "https://punland-dev.pages.dev",
    "https://localhost",
    "https://punland-dev-app.interstellarai.net",
)
DEFAULT_ORIGIN_REGEX = r"https://[a-z0-9-]+\.punland\.pages\.dev"
DEFAULT_DIALOGUE_MODEL = "mistral/mistral-medium-latest"
DAILY_MODEL_CALLS = 5000
CLIENT_MODEL_CALLS = 1200
MAX_SAVES = 10_000
MAX_STORAGE_MB = 50
# The dev site and dev Android app: sign-in there is for Annie's collaborators only (auth.py).
DEV_ORIGINS = (
    "https://punland-dev.pages.dev",
    "https://punland-dev-app.interstellarai.net",
)
# Per Google account (auth.py): AI dialogue turns a day, save writes (a burst, then a minute),
# the largest save, and save slots.
ACCOUNT_TURNS_PER_DAY = 500
# Model calls a day per Google account: a turn may call the model more than once (a trigger's
# follow-up, a retry after a quick failure), so turns alone don't bound what one account spends.
ACCOUNT_MODEL_CALLS = 1000
# The dev site (playtesting, Annie's collaborators only) has its own day's turns and model calls,
# this many times the live site's, so playtesting neither runs out early nor spends the players'.
DEV_LIMIT_FACTOR = 10
ACCOUNT_SAVE_BURST = 10
ACCOUNT_SAVES_PER_MINUTE = 20
MAX_SAVE_KB = 512
SAVE_SLOTS = 1
SESSION_HOURS = 168
# HS256 signs sessions with this secret (auth.py): RFC 7518 wants a key at least as long as the
# hash, and a shorter one could be guessed offline from a single session.
SESSION_SECRET_MIN_BYTES = 32
LOCAL_ORIGINS = ("http://localhost:5173", "http://127.0.0.1:5173", "http://localhost:4173")


def _split(value: str) -> tuple[str, ...]:
    return tuple(v.strip() for v in value.split(",") if v.strip())


def _int(name: str, default: int) -> int:
    value = os.environ.get(name, "").strip()
    return int(value) if value else default


# Improv chat lengths, read once at import (conversation.py, dialogue.py, model.py):
# the longest reply a player may type, in characters; the longest line a character says, in
# characters (cut at its last full sentence); how many earlier exchanges (a reply and its answer)
# each model call is sent; and the model's max_tokens for one answer (its line, three suggested
# replies and the JSON around them), and its max_tokens for a call that offers a character's
# triggers (the fire_trigger tool, and the call for the line after it fires): Haiku 5.5 thinks by
# default, and at 300 those answers came back cut short or empty. Plain answers did too, with a long
# brief and history (finish_reason "length", or no content at all): the character went silent.
REPLY_MAX_CHARS = _int("PUNLAND_REPLY_MAX_CHARS", 300)
LINE_MAX_CHARS = _int("PUNLAND_LINE_MAX_CHARS", 280)
HISTORY_EXCHANGES = _int("PUNLAND_HISTORY_EXCHANGES", 10)
MAX_TOKENS = _int("PUNLAND_DIALOGUE_MAX_TOKENS", 1024)
TRIGGER_MAX_TOKENS = _int("PUNLAND_TRIGGER_MAX_TOKENS", 1024)
# How hard the model thinks before a chat line (model.py): Haiku 5.5 thinks by default at "medium",
# and that thinking was most of a turn's wait (p50 2-4 s, p90 5-6 s, 2026-12-11). "off" (Alex's
# call, 2026-12-11: good context, no thinking) sends chat lines to Requesty's Messages endpoint
# with thinking disabled; chat completions can't turn it off. A level (low, medium, ...) asks chat
# completions for that effort; "" sends nothing and leaves the model's default. Songs and the
# week's director keep the default: they pass their own max_tokens.
DIALOGUE_EFFORT = os.environ.get("PUNLAND_DIALOGUE_EFFORT", "off").strip()
# Two-brain isolation: Call 1 (NPC Brain) sees only NPC sheet/public world and outputs triggers,
# line, mood, gesture; Call 2 (Cat Brain) sees only cat state + spoken transcript and outputs
# the 3 reply options. Opening turns run Call 2 only.
SPLIT_OPTIONS = os.environ.get("PUNLAND_SPLIT_OPTIONS", "1").strip() != "0"
# Faster, 5-10x cheaper model for Call 2 (Cat Brain): measured 80% judged turn pass rate on the
# 10 hardest cases (vs 65% Haiku, 62% Gemini Flash Lite, 48% GPT-5.4-nano) at ~$0.00018/turn.
# Override via PUNLAND_CAT_OPTIONS_MODEL (set "same" to reuse dialogue_model).
DEFAULT_CAT_OPTIONS_MODEL = "xai/grok-4-1-fast-non-reasoning"


def split_options_explicit() -> bool | None:
    """Explicit PUNLAND_SPLIT_OPTIONS override if set in env, else None."""
    raw = os.environ.get("PUNLAND_SPLIT_OPTIONS")
    if raw is None:
        return None
    return raw.strip() not in ("", "0", "false", "False")


def use_split_options() -> bool:
    """Whether two-brain NPC/Cat isolation is enabled for dialogue turns."""
    explicit = split_options_explicit()
    return explicit if explicit is not None else SPLIT_OPTIONS


def cat_options_model_from_env() -> str | None:
    """Model for Call 2 (Cat Brain) in two-brain mode ('same' reuses dialogue_model)."""
    raw = os.environ.get("PUNLAND_CAT_OPTIONS_MODEL")
    if raw is None:
        return DEFAULT_CAT_OPTIONS_MODEL
    cleaned = raw.strip()
    if not cleaned or cleaned.lower() == "same":
        return None
    return cleaned


# The model's max_tokens for a song from the dream (song.py): eight short lines and the JSON round
# them, with room for the model's thinking. Haiku 5.5 spends 1,000 to 2,000 tokens on a song: at
# 1024, two calls in three stopped at "length" with no content, and the game sang its own song.
SONG_MAX_TOKENS = _int("PUNLAND_SONG_MAX_TOKENS", 4096)


@dataclass(frozen=True)
class Settings:
    environment: str = "development"
    cors_origins: tuple[str, ...] = field(default=DEFAULT_ORIGINS)
    cors_origin_regex: str = DEFAULT_ORIGIN_REGEX
    # Unset means no AI: every character answers with its canned line.
    requesty_api_key: str | None = field(default=None, repr=False)
    # The dev site's own key (punland-dev.pages.dev's chats, songs and boards), so its spend shows
    # apart from the live game's. Unset: the dev site uses REQUESTY_API_KEY too.
    requesty_api_key_dev: str | None = field(default=None, repr=False)
    dialogue_model: str = DEFAULT_DIALOGUE_MODEL
    cat_options_model: str | None = None
    # Postgres for saves, authenticating as the app's own role so unqualified table names
    # resolve to its schema (punland / punland_staging). Unset: /saves answers 503.
    database_url: str | None = None
    # The header in which the platform's edge gives the client's address (Railway: X-Real-IP);
    # None uses the socket address. See limits.py.
    edge_header: str | None = None
    cloudflare_ranges: tuple[str, ...] = CLOUDFLARE_RANGES
    # The key our own Cloudflare zone adds to each request. Unset, any Cloudflare address is
    # believed about who the client is. See limits.py.
    proxy_key: str | None = field(default=None, repr=False)
    # AI dialogue: model calls per UTC day for everyone together, and for one client address.
    daily_model_calls: int = DAILY_MODEL_CALLS
    client_model_calls: int = CLIENT_MODEL_CALLS
    # Stored games: at most this many players' saves, and this many bytes in the API's tables.
    # Past either, new players are not stored (their game stays in the browser); existing ones are.
    max_saves: int = MAX_SAVES
    max_storage_bytes: int = MAX_STORAGE_MB * 1024 * 1024
    # Sign-in with Google (auth.py). The client id is public; with it or the session secret
    # unset, nobody can sign in and every save and chat turn is refused (401).
    google_client_id: str | None = None
    google_client_secret: str | None = field(default=None, repr=False)
    # Local development and e2e only: POST /auth/test signs in without Google. Refused on Railway
    # and with PUNLAND_ENV=production, whatever PUNLAND_TEST_LOGIN says.
    test_login: bool = False
    session_secret: str | None = field(default=None, repr=False)
    session_hours: int = SESSION_HOURS
    dev_origins: tuple[str, ...] = DEV_ORIGINS
    # Read-only bearer token for GET /dev/sessions and GET /dev/report (unset disables token auth).
    dev_log_token: str | None = field(default=None, repr=False)
    # Per Google account, on top of the per-address limits.
    account_turns_per_day: int = ACCOUNT_TURNS_PER_DAY
    dev_limit_factor: int = DEV_LIMIT_FACTOR
    account_model_calls: int = ACCOUNT_MODEL_CALLS
    account_save_burst: int = ACCOUNT_SAVE_BURST
    account_saves_per_minute: int = ACCOUNT_SAVES_PER_MINUTE
    max_save_bytes: int = MAX_SAVE_KB * 1024
    save_slots: int = SAVE_SLOTS

    def __post_init__(self) -> None:
        secret = self.session_secret
        if secret is not None and len(secret.encode()) < SESSION_SECRET_MIN_BYTES:
            raise ValueError(
                f"PUNLAND_SESSION_SECRET must be at least {SESSION_SECRET_MIN_BYTES} bytes"
            )

    @classmethod
    def from_env(cls) -> "Settings":
        env = os.environ.get("PUNLAND_ENV", "development")
        origins = _split(os.environ.get("PUNLAND_CORS_ORIGINS", "")) or DEFAULT_ORIGINS
        if env != "production":
            origins = origins + LOCAL_ORIGINS
        return cls(
            environment=env,
            cors_origins=origins,
            requesty_api_key=os.environ.get("REQUESTY_API_KEY") or None,
            requesty_api_key_dev=os.environ.get("REQUESTY_API_KEY_DEV") or None,
            dialogue_model=os.environ.get("PUNLAND_DIALOGUE_MODEL") or DEFAULT_DIALOGUE_MODEL,
            cat_options_model=cat_options_model_from_env(),
            database_url=os.environ.get("DATABASE_URL") or None,
            # Railway sets RAILWAY_ENVIRONMENT_ID in its containers, and X-Real-IP on every request.
            edge_header="X-Real-IP" if os.environ.get("RAILWAY_ENVIRONMENT_ID") else None,
            cloudflare_ranges=_split(os.environ.get("PUNLAND_CLOUDFLARE_RANGES", ""))
            or CLOUDFLARE_RANGES,
            proxy_key=os.environ.get("PUNLAND_PROXY_KEY", "").strip() or None,
            daily_model_calls=_int("PUNLAND_DAILY_MODEL_CALLS", DAILY_MODEL_CALLS),
            client_model_calls=_int("PUNLAND_CLIENT_MODEL_CALLS", CLIENT_MODEL_CALLS),
            max_saves=_int("PUNLAND_MAX_SAVES", MAX_SAVES),
            max_storage_bytes=_int("PUNLAND_MAX_STORAGE_MB", MAX_STORAGE_MB) * 1024 * 1024,
            google_client_id=os.environ.get("GOOGLE_CLIENT_ID", "").strip() or None,
            google_client_secret=os.environ.get("GOOGLE_CLIENT_SECRET", "").strip() or None,
            test_login=os.environ.get("PUNLAND_TEST_LOGIN") == "1"
            and env != "production"
            and not os.environ.get("RAILWAY_ENVIRONMENT_ID"),
            session_secret=os.environ.get("PUNLAND_SESSION_SECRET") or None,
            session_hours=_int("PUNLAND_SESSION_HOURS", SESSION_HOURS),
            dev_origins=_split(os.environ.get("PUNLAND_DEV_ORIGINS", "")) or DEV_ORIGINS,
            dev_log_token=os.environ.get("PUNLAND_DEV_LOG_TOKEN", "").strip() or None,
            account_turns_per_day=_int("PUNLAND_ACCOUNT_TURNS_PER_DAY", ACCOUNT_TURNS_PER_DAY),
            dev_limit_factor=_int("PUNLAND_DEV_LIMIT_FACTOR", DEV_LIMIT_FACTOR),
            account_model_calls=_int("PUNLAND_ACCOUNT_MODEL_CALLS", ACCOUNT_MODEL_CALLS),
            account_save_burst=_int("PUNLAND_ACCOUNT_SAVE_BURST", ACCOUNT_SAVE_BURST),
            account_saves_per_minute=_int(
                "PUNLAND_ACCOUNT_SAVES_PER_MINUTE", ACCOUNT_SAVES_PER_MINUTE
            ),
            max_save_bytes=_int("PUNLAND_MAX_SAVE_KB", MAX_SAVE_KB) * 1024,
            save_slots=_int("PUNLAND_SAVE_SLOTS", SAVE_SLOTS),
        )
