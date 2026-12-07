"""The dialogue model: chat messages in, the raw text of the answer out.

Given tools (a character's triggers, conversation.py), it answers with a Reply instead: its text,
if any, and the tools it called. A model called without tools still answers with text alone.
"""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

import httpx

from . import config
from .config import Settings

REQUESTY_BASE_URL = "https://router.requesty.ai/v1"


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
    ) -> None:
        self._api_key = api_key
        self._model = model
        self._base_url = base_url.rstrip("/")
        self._transport = transport

    async def __call__(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        tool_choice: str = "auto",
        max_tokens: int | None = None,
        model: str | None = None,
    ) -> str | Reply:
        # A caller's own cap (a song's), else the dialogue's, larger when it offers triggers.
        cap = max_tokens or (config.TRIGGER_MAX_TOKENS if tools else config.MAX_TOKENS)
        body: dict[str, Any] = {
            "model": model or self._model,
            "messages": messages,
            "response_format": {"type": "json_object"},
            "max_tokens": cap,
        }
        if tools:
            body["tools"] = tools
            body["tool_choice"] = tool_choice
        async with httpx.AsyncClient(transport=self._transport, timeout=15) as client:
            res = await client.post(
                f"{self._base_url}/chat/completions",
                headers={"Authorization": f"Bearer {self._api_key}"},
                json=body,
            )
            res.raise_for_status()
            data = res.json()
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


class NoModel:
    async def __call__(self, messages: list[dict[str, Any]], **_: Any) -> str:
        raise ConnectionError("no model configured")


def model_from_settings(settings: Settings) -> Model:
    if not settings.requesty_api_key:
        return NoModel()
    return RequestyModel(settings.requesty_api_key, settings.dialogue_model)
