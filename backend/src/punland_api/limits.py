"""Per-client request limits, the daily model budget, and the API's response headers.

A client is its IP address. IPv6 clients are counted per /48, the largest block one site is
usually given, so moving about inside it is still one client; people who share one share its
limits, as people behind one IPv4 address do.

Off Railway (local runs, tests) it is the socket address. On Railway it depends on
PUNLAND_PROXY_KEY, which our own Cloudflare zone sends with every request it passes on, because
anyone can send CF-Connecting-IP, and Railway may copy it into X-Real-IP for connections from
Cloudflare:

- With the right key, CF-Connecting-IP names the client (X-Real-IP if it names none).
- Without it, a request that carries CF-Connecting-IP has no address to believe: all such requests
  count as one client.
- Without either, X-Real-IP is the address that connected to Railway's edge.

While the variable is unset, X-Real-IP is the client, or CF-Connecting-IP when X-Real-IP is any of
Cloudflare's addresses, whosever zone the request came through.

Every map here is bounded (least recently used out first), so the API's memory stays flat
however many clients or players it sees.
"""

import contextvars
import datetime as dt
import hmac
import ipaddress
import logging
import time
from collections import OrderedDict
from collections.abc import Awaitable, Callable, Iterable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any

from starlette.types import ASGIApp, Message, Receive, Scope, Send

logger = logging.getLogger(__name__)

# https://www.cloudflare.com/ips/ (PUNLAND_CLOUDFLARE_RANGES replaces the list).
CLOUDFLARE_RANGES = (
    "173.245.48.0/20",
    "103.21.244.0/22",
    "103.22.200.0/22",
    "103.31.4.0/22",
    "141.101.64.0/18",
    "108.162.192.0/18",
    "190.93.240.0/20",
    "188.114.96.0/20",
    "197.234.240.0/22",
    "198.41.128.0/17",
    "162.158.0.0/15",
    "104.16.0.0/13",
    "104.24.0.0/14",
    "172.64.0.0/13",
    "131.0.72.0/22",
    "2400:cb00::/32",
    "2606:4700::/32",
    "2803:f800::/32",
    "2405:b500::/32",
    "2405:8100::/32",
    "2a06:98c0::/29",
    "2c0f:f248::/32",
)

MAX_KEYS = 20_000

PROXY_KEY_HEADER = "x-punland-proxy-key"
# The one client that requests naming their own address without the proxy key count as.
UNVERIFIED = "unverified"

Network = ipaddress.IPv4Network | ipaddress.IPv6Network


def _today() -> dt.date:
    return dt.datetime.now(dt.UTC).date()


def _address(value: str | None) -> ipaddress.IPv4Address | ipaddress.IPv6Address | None:
    if not value:
        return None
    try:
        address = ipaddress.ip_address(value.strip())
    except ValueError:
        return None
    if isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped is not None:
        return address.ipv4_mapped
    return address


def _key(address: ipaddress.IPv4Address | ipaddress.IPv6Address) -> str:
    if isinstance(address, ipaddress.IPv6Address):
        return str(ipaddress.IPv6Network((address, 48), strict=False))
    return str(address)


class ClientAddress:
    """Works out which client a request is from (see the module docstring)."""

    def __init__(
        self,
        edge_header: str | None,
        cloudflare: Iterable[str] = CLOUDFLARE_RANGES,
        proxy_key: str | None = None,
    ) -> None:
        self._edge_header = edge_header.lower() if edge_header else None
        self._cloudflare: tuple[Network, ...] = tuple(
            ipaddress.ip_network(r.strip(), strict=False) for r in cloudflare if r.strip()
        )
        self._proxy_key = proxy_key.encode() if proxy_key else None
        self._warned = False

    def _via_cloudflare(self, address: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
        return any(address.version == net.version and address in net for net in self._cloudflare)

    def _warn_unverified(self) -> None:
        """Once per process: the only sign that our Cloudflare rule is missing or its key wrong."""
        if not self._warned:
            self._warned = True
            logger.warning(
                "a request names its client in CF-Connecting-IP without the proxy key; "
                "such requests share one client's limits"
            )

    def of(self, scope: Scope) -> str:
        headers = {
            k.decode("latin-1").lower(): v.decode("latin-1") for k, v in scope.get("headers", [])
        }
        if self._edge_header and self._proxy_key:
            given = headers.get(PROXY_KEY_HEADER, "").encode("latin-1")
            named = headers.get("cf-connecting-ip")
            if hmac.compare_digest(given, self._proxy_key):
                behind = _address(named)
                if behind is not None:
                    return _key(behind)
            elif named is not None:
                self._warn_unverified()
                return UNVERIFIED
        peer = _address(headers.get(self._edge_header)) if self._edge_header else None
        if peer is None:
            client = scope.get("client")
            peer = _address(client[0] if client else None)
        if peer is None:
            return "unknown"
        if self._via_cloudflare(peer):
            behind = _address(headers.get("cf-connecting-ip"))
            if behind is not None:
                return _key(behind)
        return _key(peer)


class RateLimiter:
    """A token bucket per key: `burst` at once, refilled at `per_minute`."""

    def __init__(
        self,
        burst: int,
        per_minute: float,
        max_keys: int = MAX_KEYS,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._burst = burst
        self._rate = per_minute / 60
        self._max_keys = max_keys
        self._clock = clock
        self._buckets: OrderedDict[str, tuple[float, float]] = OrderedDict()

    def take(self, key: str) -> bool:
        now = self._clock()
        tokens, at = self._buckets.pop(key, (float(self._burst), now))
        tokens = min(float(self._burst), tokens + (now - at) * self._rate)
        allowed = tokens >= 1
        self._buckets[key] = (tokens - 1 if allowed else tokens, now)
        while len(self._buckets) > self._max_keys:
            self._buckets.popitem(last=False)
        return allowed


class DailyCounter:
    """At most `per_day` uses per key per UTC day."""

    def __init__(
        self,
        per_day: int,
        max_keys: int = MAX_KEYS,
        today: Callable[[], dt.date] = _today,
    ) -> None:
        self._per_day = per_day
        self._max_keys = max_keys
        self._today = today
        self._day: dt.date | None = None
        self._used: OrderedDict[Any, int] = OrderedDict()

    def counts(self) -> tuple[dt.date | None, dict[Any, int]]:
        """The day counted and each key's uses that day."""
        return self._day, dict(self._used)

    def restore(self, day: dt.date, counts: dict[Any, int]) -> None:
        """Takes uses counted elsewhere today (before a restart) on top: the larger count wins."""
        if day != self._today():
            return
        if day != self._day:
            self._day, self._used = day, OrderedDict()
        for key, used in counts.items():
            self._used[key] = max(self._used.pop(key, 0), min(int(used), self._per_day))
        while len(self._used) > self._max_keys:
            self._used.popitem(last=False)

    def take(self, key: Any = None) -> bool:
        """Synchronous on purpose: check and increment can't interleave on the event loop."""
        day = self._today()
        if day != self._day:
            self._day, self._used = day, OrderedDict()
        used = self._used.pop(key, 0)
        self._used[key] = used + 1 if used < self._per_day else used
        while len(self._used) > self._max_keys:
            self._used.popitem(last=False)
        return used < self._per_day


# The client of the request being handled, for charging model calls to it (set by RequestLimits).
current_client: contextvars.ContextVar[str | None] = contextvars.ContextVar(
    "current_client", default=None
)

# The signed-in account the model calls being made are for (set by the routes that call it).
current_account: contextvars.ContextVar[str | None] = contextvars.ContextVar(
    "current_account", default=None
)
# The site that account's session is for (auth.DEV or auth.PROD): the dev site has its own budgets.
current_site: contextvars.ContextVar[str | None] = contextvars.ContextVar(
    "current_site", default=None
)
# auth.DEV, kept here as a string so limits.py needs nothing from auth.py.
DEV_SITE = "dev"


@contextmanager
def charging(account: object, site: str | None = None) -> Iterator[None]:
    """Model calls made inside are charged to `account`'s daily calls too, on `site`'s budgets
    (and, on the dev site, its own Requesty key: model.RequestyModel)."""
    token = current_account.set(str(account))
    site_token = current_site.set(site)
    try:
        yield
    finally:
        current_site.reset(site_token)
        current_account.reset(token)


@dataclass(frozen=True)
class Budgets:
    """A site's daily model calls: for everyone together, per client address and per account."""

    total: DailyCounter
    per_client: DailyCounter
    per_account: DailyCounter | None = None


class BudgetSpent(Exception):
    """The day's model calls are used up; the dialogue answers with its canned line."""


class BudgetedModel:
    """The dialogue model, with every call charged to the day's budget, the client's and the
    account's.

    Charging each call, not each turn, counts a turn that calls the model twice as two. Calls
    for a dev-site session are charged to `dev`'s budgets, when given, and never to the live
    site's: playtesting on the dev site neither eats nor is held to the players' budget.
    """

    def __init__(
        self,
        model: Callable[..., Awaitable[Any]],
        total: DailyCounter,
        per_client: DailyCounter,
        per_account: DailyCounter | None = None,
        dev: Budgets | None = None,
    ) -> None:
        self._model = model
        self._live = Budgets(total, per_client, per_account)
        self._dev = dev
        self.checks_trigger_fidelity = bool(getattr(model, "checks_trigger_fidelity", False))
        self.supports_schema_kind = bool(getattr(model, "supports_schema_kind", False))
        self.supports_line_streaming = bool(getattr(model, "supports_line_streaming", False))

    async def __call__(self, *args: Any, **kwargs: Any) -> Any:
        budgets = (
            self._dev if self._dev is not None and current_site.get() == DEV_SITE else self._live
        )
        account = current_account.get()
        if (
            budgets.per_account is not None
            and account is not None
            and not budgets.per_account.take(account)
        ):
            raise BudgetSpent("account")
        client = current_client.get()
        if client is not None and not budgets.per_client.take(client):
            raise BudgetSpent("client")
        if not budgets.total.take():
            raise BudgetSpent("total")
        return await self._model(*args, **kwargs)


@dataclass(frozen=True)
class Rule:
    """A limit on one path or, when `path` ends in a slash, on every path under it together."""

    methods: frozenset[str]
    path: str
    limiter: RateLimiter

    def covers(self, method: str, path: str) -> bool:
        if method not in self.methods:
            return False
        return path.startswith(self.path) if self.path.endswith("/") else path == self.path


class RequestLimits:
    """ASGI middleware: refuses a client's requests to a limited route beyond its rate (429)."""

    def __init__(self, app: ASGIApp, address: ClientAddress, rules: Iterable[Rule]) -> None:
        self.app = app
        self._address = address
        self._rules = tuple(rules)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        client = self._address.of(scope)
        token = current_client.set(client)
        try:
            for rule in self._rules:
                if rule.covers(scope["method"], scope["path"]):
                    if not rule.limiter.take(client):
                        await _too_many(send)
                        return
            await self.app(scope, receive, send)
        finally:
            current_client.reset(token)


async def _too_many(send: Send) -> None:
    body = b'{"detail":"too many requests"}'
    await send(
        {
            "type": "http.response.start",
            "status": 429,
            "headers": [
                (b"content-type", b"application/json"),
                (b"content-length", str(len(body)).encode()),
                (b"retry-after", b"60"),
            ],
        }
    )
    await send({"type": "http.response.body", "body": body})


SECURITY_HEADERS = (
    (b"strict-transport-security", b"max-age=31536000; includeSubDomains"),
    (b"x-content-type-options", b"nosniff"),
    (b"content-security-policy", b"frame-ancestors 'none'"),
)
NO_STORE = (b"cache-control", b"no-store")
# Routes whose answers hold a session or a player's save, never to be kept by a cache.
UNCACHED_PATHS = ("/auth/", "/saves")


class SecurityHeaders:
    """ASGI middleware: SECURITY_HEADERS on every response, no-store under UNCACHED_PATHS.

    Except an unhandled exception's 500, which Starlette sends from outside all app middleware.
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        uncached = scope["path"].startswith(UNCACHED_PATHS)
        added = (*SECURITY_HEADERS, NO_STORE) if uncached else SECURITY_HEADERS

        async def with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                names = {k.lower() for k, _ in message.get("headers", [])}
                extra = [(k, v) for k, v in added if k not in names]
                message = {**message, "headers": [*message.get("headers", []), *extra]}
            await send(message)

        await self.app(scope, receive, with_headers)
