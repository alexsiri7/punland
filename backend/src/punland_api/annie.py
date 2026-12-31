"""The character sheets of a game played straight from Annie, on the dev site.

The dev site reads a game from Annie's export with a game-export token the author connected it
with, and each dialogue turn names that Annie project and token. The sheets are then read from
the same export, server to server, so a conversation plays the author's latest saved sheet text
(changed, added or removed conditions take effect once the page reloads).
This is the one way the backend reads a sheet that is not on main: the token is Annie's proof
that the author wrote it (a game-export token reads only its owner's exports), and only Annie's
own address is ever fetched. The browser still never sends a sheet. Tokens are never logged.
"""

import asyncio
import hashlib
import json
import logging
import time
from collections.abc import Callable
from dataclasses import dataclass

import httpx

from .bundles import (
    ACTS_FILE,
    CHARACTER_ID_MAX,
    CHARACTERS_FILE,
    MAX_SHEETS,
    SAYS_FILE,
    SHEET_FILE,
)
from .characters import (
    Character,
    Deal,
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

ANNIE_ORIGIN = "https://annie.interstellarai.net"
# Annie's project ids (cuid) and personal tokens (annie_pat_ + 32 random bytes in base64url).
PROJECT_ID = r"^[a-z0-9]{1,40}$"
TOKEN_PATTERN = r"^annie_pat_[A-Za-z0-9_-]{20,100}$"  # noqa: S105 (a pattern, not a secret)
# Short, so reworded sheet text saved in Annie shows within seconds (changed, added or removed
# conditions need a reload), yet a conversation's turns don't each read the whole export, only ask
# whether the token still stands.
TTL = 15.0
# How long a cached read waits for Annie to say whether its token still stands.
CHECK_TIMEOUT = 3.0
MAX_ENTRIES = 50
MAX_BYTES = 4_000_000
# Their conversations are kept apart from Tune Story's and every bundle's, and by project.
GAME_KEY = "annie"

log = logging.getLogger(__name__)


def conversation_key(project: str, character: str) -> str:
    """A conversation's stored key: a digest, since a project id alone can fill the column."""
    digest = hashlib.sha256(f"{project}/{character}".encode()).hexdigest()[:32]
    return f"{GAME_KEY}/{digest}"


@dataclass
class _Entry:
    sheets: dict[str, Character]
    says: tuple[Says, ...]
    hints: tuple[HintLadder, ...]
    read_at: float


class AnnieSheets:
    """A project's sheets and `says` lines from Annie, per project and token, cached for TTL.

    Cached sheets are served only while Annie still takes the token, or can't be asked."""

    def __init__(
        self,
        origin: str = ANNIE_ORIGIN,
        transport: httpx.AsyncBaseTransport | None = None,
        ttl: float = TTL,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._origin = origin
        self._transport = transport
        self._ttl = ttl
        self._clock = clock
        self._cache: dict[tuple[str, str], _Entry] = {}
        self._locks: dict[tuple[str, str], asyncio.Lock] = {}

    async def load(self, project: str, token: str) -> tuple[dict[str, Character], tuple[Says, ...]]:
        sheets, says, _ = await self.load_all(project, token)
        return sheets, says

    async def load_all(
        self, project: str, token: str
    ) -> tuple[dict[str, Character], tuple[Says, ...], tuple[HintLadder, ...]]:
        key = (project, hashlib.sha256(token.encode()).hexdigest())
        async with self._locks.setdefault(key, asyncio.Lock()):
            entry = self._cache.get(key)
            if entry is not None and self._clock() - entry.read_at < self._ttl:
                if entry.sheets and await self._revoked(project, token):
                    entry = self._cache[key] = _Entry({}, (), (), entry.read_at)
                return entry.sheets, entry.says, entry.hints
            sheets, says, hints = await self._read(project, token)
            self._cache.pop(key, None)
            while len(self._cache) >= MAX_ENTRIES:
                oldest = next(iter(self._cache))
                del self._cache[oldest]
                self._locks.pop(oldest, None)
            self._cache[key] = _Entry(sheets, says, hints, self._clock())
            return sheets, says, hints

    async def characters(self, project: str, token: str) -> dict[str, Character]:
        sheets, _ = await self.load(project, token)
        return sheets

    async def _revoked(self, project: str, token: str) -> bool:
        """Whether Annie no longer takes the token, asked of its light version route."""
        url = f"{self._origin}/api/projects/{project}/game/version"
        try:
            async with httpx.AsyncClient(
                transport=self._transport, timeout=CHECK_TIMEOUT
            ) as client:
                res = await client.get(url, headers={"Authorization": f"Bearer {token}"})
        except httpx.HTTPError as exc:
            log.warning("annie %s: token not checked: %s", project, type(exc).__name__)
            return False
        if res.status_code == 401:
            log.warning("annie %s: token refused, its cached sheets dropped", project)
        elif res.status_code != 200:
            log.warning(
                "annie %s: token not checked: version answered %s", project, res.status_code
            )
        return res.status_code == 401

    async def _read(
        self, project: str, token: str
    ) -> tuple[dict[str, Character], tuple[Says, ...], tuple[HintLadder, ...]]:
        url = f"{self._origin}/api/projects/{project}/game/export"
        try:
            async with httpx.AsyncClient(transport=self._transport, timeout=10) as client:
                headers = {"Authorization": f"Bearer {token}"}
                async with client.stream("GET", url, headers=headers) as res:
                    if res.status_code != 200:
                        log.warning("annie %s: export answered %s", project, res.status_code)
                        return {}, (), ()
                    body = bytearray()
                    async for chunk in res.aiter_bytes():
                        body += chunk
                        if len(body) > MAX_BYTES:
                            log.warning("annie %s: export too large", project)
                            return {}, (), ()
        except httpx.HTTPError as exc:
            log.warning("annie %s unavailable: %s", project, type(exc).__name__)
            return {}, (), ()
        try:
            export = json.loads(body)
        except ValueError:
            log.warning("annie %s: export is not JSON", project)
            return {}, (), ()
        files = export.get("files") if isinstance(export, dict) else None
        if not isinstance(files, list):
            return {}, (), ()
        sheets: dict[str, Character] = {}
        deals_by_char: dict[str, tuple[Deal, ...]] = {}
        hint_givers: frozenset[str] = frozenset()
        trigger_items: dict[str, dict[str, str]] = {}
        people: tuple[Person, ...] = ()
        protagonist: str | None = None
        goal_hints: tuple[HintLadder, ...] = ()
        goal_names: dict[str, str] = {}
        says: tuple[Says, ...] = ()
        for file in files:
            if not isinstance(file, dict) or not isinstance(file.get("content"), str):
                continue
            path = file.get("path")
            if path == SAYS_FILE:
                try:
                    says = says_from(json.loads(file["content"]), path)
                except ValueError as exc:
                    log.warning("annie %s: %s skipped: %s", project, path, exc)
                continue
            if path == CHARACTERS_FILE:
                try:
                    char_data = json.loads(file["content"])
                    deals_by_char = deals_from_content(char_data, path)
                    protagonist = protagonist_from_content(char_data)
                    hint_givers = gives_hints_from_content(char_data, path)
                    trigger_items = trigger_items_from_content(char_data, path)
                    people = people_from_content(char_data, path)
                except ValueError as exc:
                    log.warning("annie %s: %s skipped: %s", project, path, exc)
                continue
            if path == ACTS_FILE:
                try:
                    goal_hints, goal_names = acts_hints_from_content(
                        json.loads(file["content"]), path
                    )
                except ValueError as exc:
                    log.warning("annie %s: %s skipped: %s", project, path, exc)
                continue
            if len(sheets) >= MAX_SHEETS:
                continue
            match = SHEET_FILE.fullmatch(path) if isinstance(path, str) else None
            if match is None:
                continue
            character_id = match[1]
            if len(character_id) > CHARACTER_ID_MAX:
                log.warning("annie %s: %s skipped, its id is too long", project, path)
                continue
            try:
                sheets[character_id] = character_from(
                    json.loads(file["content"]), character_id, path
                )
            except ValueError as exc:
                log.warning("annie %s: %s skipped: %s", project, path, exc)
        sheets = attach_gives_hints(attach_deals(sheets, deals_by_char), hint_givers)
        sheets = attach_trigger_items(sheets, trigger_items)
        sheets = attach_people(attach_protagonist(sheets, protagonist), people)
        hints = collect_hints(goal_hints, sheets, goal_names)
        return sheets, says, hints
