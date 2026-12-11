"""The dialogue model: chat messages in, the raw text of the answer out.

Given tools (a character's triggers, conversation.py), it answers with a Reply instead: its text,
if any, and the tools it called. A model called without tools still answers with text alone.
"""

import asyncio
import logging
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

import httpx

from . import config
from .config import Settings

REQUESTY_BASE_URL = "https://router.requesty.ai/v1"

log = logging.getLogger(__name__)

# A call slower than this is logged, with its token usage, so slow turns show in the logs.
SLOW_CALL_SECONDS = 2.5


def effort_variants(effort: str) -> list[dict[str, Any]]:
    """The ways to ask the router for less thinking, tried in order until one is accepted.

    "off" turns thinking off (Anthropic's `thinking`, which Haiku 5.5 allows at effort high or
    below), falling back to low effort. A level asks for it by OpenAI's name, `reasoning_effort`,
    which Requesty maps onto Anthropic's thinking, then by Anthropic's, `output_config.effort`. A
    router that refuses one with a 400 gets the next; the last asks for nothing, so a chat never
    breaks over it.
    """
    if not effort:
        return [{}]
    level = "low" if effort == "off" else effort
    variants: list[dict[str, Any]] = [
        {"reasoning_effort": level},
        {"output_config": {"effort": level}},
        {},
    ]
    if effort == "off":
        variants.insert(0, {"thinking": {"type": "disabled"}})
    return variants


@dataclass(frozen=True)
class ToolCall:
    id: str
    name: str
    # The arguments as the model wrote them, a JSON object in text.
    arguments: str


@dataclass(frozen=True)
class Reply:
    text: str | None
    tool_calls: tuple[ToolCall, ...] = ()


# model(messages) -> text; model(messages, tools=..., tool_choice=...) -> Reply.
Model = Callable[..., Awaitable[Any]]


class ModelUnusable(Exception):
    """The model answered, but with no message to use: an error body, or no content at all."""


class RequestyModel:
    """Requesty's OpenAI-compatible chat completions. The key never leaves the backend."""

    def __init__(
        self,
        api_key: str,
        model: str,
        base_url: str = REQUESTY_BASE_URL,
        transport: httpx.AsyncBaseTransport | None = None,
        effort: str | None = None,
    ) -> None:
        self._api_key = api_key
        self._model = model
        self._base_url = base_url.rstrip("/")
        self._transport = transport
        self._variants = effort_variants(config.DIALOGUE_EFFORT if effort is None else effort)
        # One client, kept open, so each call reuses the router's connection instead of opening
        # a new TLS one (per event loop: a client can't outlive the loop it was made in).
        self._client: httpx.AsyncClient | None = None
        self._client_loop: asyncio.AbstractEventLoop | None = None

    def _http(self) -> httpx.AsyncClient:
        loop = asyncio.get_running_loop()
        if self._client is None or self._client_loop is not loop or self._client.is_closed:
            self._client = httpx.AsyncClient(transport=self._transport, timeout=15)
            self._client_loop = loop
        return self._client

    async def __call__(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        tool_choice: str = "auto",
        max_tokens: int | None = None,
    ) -> str | Reply:
        # A caller's own cap (a song's), else the dialogue's, larger when it offers triggers.
        cap = max_tokens or (config.TRIGGER_MAX_TOKENS if tools else config.MAX_TOKENS)
        body: dict[str, Any] = {
            "model": self._model,
            "messages": messages,
            "response_format": {"type": "json_object"},
            "max_tokens": cap,
        }
        if tools:
            body["tools"] = tools
            body["tool_choice"] = tool_choice
        # A chat line asks for less thinking; a caller with its own cap (a song) keeps the default.
        data = await self._post(body, lower_effort=max_tokens is None)
        choices = data.get("choices") if isinstance(data, dict) else None
        choice = choices[0] if isinstance(choices, list) and choices else None
        message = choice.get("message") if isinstance(choice, dict) else None
        if not isinstance(message, dict):
            error = data.get("error") if isinstance(data, dict) else None
            raise ModelUnusable(f"no message (error: {str(error)[:200]})")
        finish = choice.get("finish_reason")
        if not tools:
            content = message.get("content")
            # A model that thinks can spend all of max_tokens before it writes anything.
            if not content:
                raise ModelUnusable(f"no content (finish_reason: {finish})")
            return content
        calls = tuple(
            ToolCall(
                id=str(call.get("id", "")),
                name=str(call["function"]["name"]),
                arguments=str(call["function"].get("arguments") or "{}"),
            )
            for call in message.get("tool_calls") or []
            if isinstance(call, dict)
            and isinstance(call.get("function"), dict)
            and isinstance(call["function"].get("name"), str)
        )
        return Reply(text=message.get("content"), tool_calls=calls)

    async def _post(self, body: dict[str, Any], lower_effort: bool) -> Any:
        extra = self._variants[0] if lower_effort else {}
        started = time.monotonic()
        res = await self._send({**body, **extra})
        if res.status_code == 400 and extra:
            # Refused: is it this way of lowering the effort? The same call without it tells.
            plain = await self._send(body)
            if plain.status_code != 400:
                log.warning("model refused %s, now dropped: %s", list(extra), res.text[:300])
                if self._variants and self._variants[0] is extra:
                    self._variants.pop(0)
            res = plain
        res.raise_for_status()
        data = res.json()
        seconds = time.monotonic() - started
        if seconds >= SLOW_CALL_SECONDS:
            usage = data.get("usage") if isinstance(data, dict) else None
            log.warning("slow model call: %.1f s, effort %s, usage %s", seconds, extra, usage)
        return data

    async def _send(self, body: dict[str, Any]) -> httpx.Response:
        return await self._http().post(
            f"{self._base_url}/chat/completions",
            headers={"Authorization": f"Bearer {self._api_key}"},
            json=body,
        )


class NoModel:
    async def __call__(self, messages: list[dict[str, Any]], **_: Any) -> str:
        raise ConnectionError("no model configured")


def model_from_settings(settings: Settings) -> Model:
    if not settings.requesty_api_key:
        return NoModel()
    return RequestyModel(settings.requesty_api_key, settings.dialogue_model)
