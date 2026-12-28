"""The character sheets of games other than Tune Story, read from their published bundles.

A bundle is published in frontend/public/bundles/<game>/ and served by the production site,
the same files the browser plays it from (docs/ARCHITECTURE.md section 3). Its manifest.json
lists its files; the sheets are the characters/<id>.json among them, in the format of
content/characters/. Only the production site is read, never an address from a request and
never a preview deployment: what it serves is on main, as reviewed as the packaged sheets.
The request only names the game, a slug put in the path.
"""

import asyncio
import json
import logging
import re
import time
from collections.abc import Callable
from dataclasses import dataclass

import httpx

from .characters import (
    TUNE_STORY,
    Character,
    HintLadder,
    Person,
    Says,
    acts_hints_from_content,
    attach_deals,
    attach_gives_hints,
    attach_people,
    attach_protagonist,
    attach_trigger_items,
    character_from,
    collect_hints,
    deals_from_content,
    gives_hints_from_content,
    people_from_content,
    protagonist_from_content,
    says_from,
    trigger_items_from_content,
)
from .saves import conversations

BUNDLE_SITE = "https://punland.interstellarai.net"
# frontend/src/content/manifest.ts holds the same two; test_bundle_loading.py keeps them equal.
GAME_ID = r"^[a-z0-9][a-z0-9-]*$"
GAME_ID_MAX = 40
KEY_MAX = conversations.c.character.type.length
# The longest character id a request can name: Tune Story's are stored bare.
CHARACTER_ID_MAX = KEY_MAX
SHEET_FILE = re.compile(r"^characters/([a-z0-9][a-z0-9-]*)\.json$")
ACTS_FILE = "content/acts.json"
CHARACTERS_FILE = "content/characters.json"
SAYS_FILE = "content/says.json"
# A published bundle may change without the backend redeploying, so its sheets are re-read.
TTL = 300.0
MAX_GAMES = 100
MAX_BYTES = 256_000
MAX_SHEETS = 50

log = logging.getLogger(__name__)


def conversation_key(game: str, character: str) -> str:
    """What a conversation is stored under: Tune Story's by the bare id, as before bundles."""
    return character if game == TUNE_STORY else f"{game}/{character}"


class Unavailable(Exception):
    pass


@dataclass
class _Entry:
    sheets: dict[str, Character]
    says: tuple[Says, ...]
    hints: tuple[HintLadder, ...]
    read_at: float


class BundleSheets:
    """Each game's sheets and `says` lines, fetched once per TTL; empty when unavailable."""

    def __init__(
        self,
        site: str = BUNDLE_SITE,
        transport: httpx.AsyncBaseTransport | None = None,
        ttl: float = TTL,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._site = site
        self._transport = transport
        self._ttl = ttl
        self._clock = clock
        self._cache: dict[str, _Entry] = {}
        self._locks: dict[str, asyncio.Lock] = {}

    async def load(self, game: str) -> tuple[dict[str, Character], tuple[Says, ...]]:
        sheets, says, _ = await self.load_all(game)
        return sheets, says

    async def load_all(
        self, game: str
    ) -> tuple[dict[str, Character], tuple[Says, ...], tuple[HintLadder, ...]]:
        if not re.fullmatch(GAME_ID, game):
            return {}, (), ()
        async with self._locks.setdefault(game, asyncio.Lock()):
            entry = self._cache.get(game)
            if entry is not None and self._clock() - entry.read_at < self._ttl:
                return entry.sheets, entry.says, entry.hints
            sheets, says, hints = await self._read(game)
            self._cache.pop(game, None)
            while len(self._cache) >= MAX_GAMES:
                oldest = next(iter(self._cache))
                del self._cache[oldest]
                self._locks.pop(oldest, None)
            self._cache[game] = _Entry(sheets, says, hints, self._clock())
            return sheets, says, hints

    async def characters(self, game: str) -> dict[str, Character]:
        sheets, _ = await self.load(game)
        return sheets

    async def _read(
        self, game: str
    ) -> tuple[dict[str, Character], tuple[Says, ...], tuple[HintLadder, ...]]:
        base = f"{self._site}/bundles/{game}/"
        try:
            async with httpx.AsyncClient(transport=self._transport, timeout=5) as client:
                manifest = await _json(client, base + "manifest.json")
                if not isinstance(manifest, dict) or manifest.get("game") != game:
                    raise Unavailable("not this game's manifest")
                files = manifest.get("files")
                if not isinstance(files, list):
                    raise Unavailable("no files listed")
                listed = [m for f in files if isinstance(f, str) and (m := SHEET_FILE.fullmatch(f))]
                sheets = {}
                for match in listed[:MAX_SHEETS]:
                    character_id = match[1]
                    if len(conversation_key(game, character_id)) > KEY_MAX:
                        log.warning("bundle %s: %s skipped, its id is too long", game, match[0])
                        continue
                    try:
                        data = await _json(client, base + match[0])
                        sheets[character_id] = character_from(data, character_id, match[0])
                    except (Unavailable, ValueError, httpx.HTTPError) as exc:
                        log.warning("bundle %s: %s skipped: %s", game, match[0], exc)
                people: tuple[Person, ...] = ()
                if CHARACTERS_FILE in files:
                    try:
                        data = await _json(client, base + CHARACTERS_FILE)
                        sheets = attach_protagonist(sheets, protagonist_from_content(data))
                        sheets = attach_deals(sheets, deals_from_content(data, CHARACTERS_FILE))
                        sheets = attach_gives_hints(
                            sheets, gives_hints_from_content(data, CHARACTERS_FILE)
                        )
                        sheets = attach_trigger_items(
                            sheets, trigger_items_from_content(data, CHARACTERS_FILE)
                        )
                        people = people_from_content(data, CHARACTERS_FILE)
                    except (Unavailable, ValueError, httpx.HTTPError) as exc:
                        log.warning("bundle %s: %s skipped: %s", game, CHARACTERS_FILE, exc)
                sheets = attach_people(sheets, people)
                goal_hints: tuple[HintLadder, ...] = ()
                goal_names: dict[str, str] = {}
                if ACTS_FILE in files:
                    try:
                        data = await _json(client, base + ACTS_FILE)
                        goal_hints, goal_names = acts_hints_from_content(data, ACTS_FILE)
                    except (Unavailable, ValueError, httpx.HTTPError) as exc:
                        log.warning("bundle %s: %s skipped: %s", game, ACTS_FILE, exc)
                says: tuple[Says, ...] = ()
                if SAYS_FILE in files:
                    try:
                        data = await _json(client, base + SAYS_FILE)
                        says = says_from(data, SAYS_FILE)
                    except (Unavailable, ValueError, httpx.HTTPError) as exc:
                        log.warning("bundle %s: %s skipped: %s", game, SAYS_FILE, exc)
                hints = collect_hints(goal_hints, sheets, goal_names)
                return sheets, says, hints
        except (Unavailable, httpx.HTTPError) as exc:
            log.warning("bundle %s unavailable: %s", game, type(exc).__name__)
            return {}, (), ()


async def _json(client: httpx.AsyncClient, url: str) -> object:
    async with client.stream("GET", url) as res:
        if res.status_code != 200:
            raise Unavailable(f"HTTP {res.status_code}")
        body = bytearray()
        async for chunk in res.aiter_bytes():
            body += chunk
            if len(body) > MAX_BYTES:
                raise Unavailable("too large")
    try:
        return json.loads(body)
    except ValueError as exc:
        raise Unavailable("not JSON") from exc
