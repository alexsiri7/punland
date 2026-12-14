"""The dialogue model: chat messages in, the raw text of the answer out.

Given tools (a character's triggers, conversation.py), it answers with a Reply instead: its text,
if any, and the tools it called. A model called without tools still answers with text alone.
"""

import asyncio
import copy
import json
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
    """The ways to ask chat completions for less thinking, tried in order until one is accepted.

    A level asks for it by OpenAI's name, `reasoning_effort`, which Requesty maps onto Anthropic's
    thinking, then by Anthropic's, `output_config.effort`. "off" asks for "low" here: chat
    completions has no way to turn thinking off (Requesty drops `thinking`), so "off" goes to the
    Messages endpoint instead (RequestyModel). A router that refuses one with a 400 gets the next;
    the last asks for nothing, so a chat never breaks over it.
    """
    if not effort:
        return [{}]
    level = "low" if effort == "off" else effort
    return [{"reasoning_effort": level}, {"output_config": {"effort": level}}, {}]


# How a character shows what it feels as it says its line (dialogue spec, "NPCs show how they
# feel"): the game plays them on its body and face. Anything else is dropped.
MOODS = ("neutral", "bored", "curious", "smug", "panicked", "surprised")
GESTURES = ("nod", "headshake", "shrug", "point", "wave", "clap", "look")
OPTION_KINDS = ("talk", "leave", "name", "show", "trigger")

OPTION_ITEM_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "text": {
            "type": "string",
            "description": "Short spoken reply the cat says (under 75 chars, plain words).",
        },
        "kind": {
            "type": "string",
            "enum": list(OPTION_KINDS),
            "description": (
                "Option action: 'talk' (ordinary reply), 'leave' (goodbye ending the chat), "
                "'name' (asks a stranger's name), 'show' (holds up a carried item), "
                "or 'trigger' (saying it immediately sets off a taggable trigger)."
            ),
        },
        "item": {
            "type": "string",
            "description": "Carried item name when kind is 'show'.",
        },
        "trigger": {
            "type": "string",
            "description": "Taggable trigger id when kind is 'trigger'.",
        },
        "instrument": {
            "type": "string",
            "description": "Optional chosen instrument when kind is 'trigger' for a choice deal.",
        },
    },
    "required": ["text"],
    "additionalProperties": False,
}

TRIGGER_FIRE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "id": {
            "type": "string",
            "description": "Offered trigger id whose condition clearly happened this turn.",
        },
        "instrument": {
            "type": "string",
            "description": "Chosen instrument for a choice deal trigger.",
        },
    },
    "required": ["id"],
    "additionalProperties": False,
}

# A chat answer's shape (conversation.py's ANSWER_FORMAT, plus inline "triggers" / legacy "trigger"
# for 1-call trigger execution), asked of the Messages endpoint as structured output: it has no
# JSON mode, and without one Haiku sometimes answered in plain words.
ANSWER_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "triggers": {
            "type": "array",
            "items": TRIGGER_FIRE_SCHEMA,
            "description": (
                "Decide FIRST: list (up to 3) of offered triggers whose exact condition ALREADY "
                "clearly happened in the cat's message right now (empty [] if none). Putting this "
                "first ensures your 'line' includes every required name/fact of any fired trigger "
                "and your 'options' reflect that it happened."
            ),
        },
        "line": {
            "type": "string",
            "description": (
                "What you say out loud: ONE crisp in-character sentence, 50-115 chars "
                "(under 140 unless quoting a required trigger message). Empty '' on opening turns."
            ),
        },
        "mood": {
            "anyOf": [{"type": "string", "enum": list(MOODS)}, {"type": "null"}],
        },
        "gesture": {
            "anyOf": [{"type": "string", "enum": list(GESTURES)}, {"type": "null"}],
        },
        "option_check": {
            "type": "string",
            "description": (
                "Brief check (max 20 words): (A) ONLY names/facts spoken aloud in 'line'/chat "
                "(ZERO sheet/brief words not spoken aloud); (B) what 'line' JUST answered, "
                "refused, or settled (DO NOT ask again!). Write 'opening' on opening turns."
            ),
        },
        "options": {
            "type": "array",
            "minItems": 3,
            "maxItems": 3,
            "items": OPTION_ITEM_SCHEMA,
            "description": (
                "Exactly 3 short (<75 chars), distinct literal replies THE CAT could say next "
                "('I'=the cat, 'you'=this character), grounded STRICTLY in 'option_check' and "
                "'WHAT THE CAT KNOWS & WANTS' (ZERO unmentioned sheet words, ZERO invented "
                "jobs/rooms/memories, ZERO re-asking what 'line' just answered, ZERO puns, "
                "AT MOST ONE goodbye with kind 'leave'): (1) advance the cat's own goal, "
                "(2) react to a concrete detail just spoken in 'line' (or curiosity on opening), "
                "(3) another tone or a single goodbye (include goodbye when settled/done)."
            ),
        },
        "trigger": {"type": "string"},
    },
    "required": ["line", "options", "mood"],
    "additionalProperties": False,
}


def _static_anthropic_schema(*, include_triggers: bool) -> dict[str, Any]:
    schema = copy.deepcopy(ANSWER_SCHEMA)
    opts = schema["properties"]["options"]
    opts.pop("maxItems", None)
    if opts.get("minItems", 0) > 1:
        opts["minItems"] = 1
    schema["properties"].pop("trigger", None)
    if include_triggers:
        schema["required"] = ["triggers", "line", "mood", "option_check", "options"]
    else:
        schema["properties"].pop("triggers", None)
        schema["required"] = ["line", "mood", "option_check", "options"]
    return schema


# Two globally static schemas (without vs with triggers) so Anthropic caches compiled CFG grammars
# across all characters and turns instead of paying ~2s cold compilation per character's enum set.
_ANTHROPIC_SCHEMA_PLAIN = _static_anthropic_schema(include_triggers=False)
_ANTHROPIC_SCHEMA_TRIGGERS = _static_anthropic_schema(include_triggers=True)


def _static_anthropic_npc_schema(*, include_triggers: bool) -> dict[str, Any]:
    props: dict[str, Any] = {
        "line": {
            "type": "string",
            "description": (
                "What you say out loud: ONE crisp in-character sentence, 50-115 chars "
                "(strictly under 135 unless quoting a required trigger message)."
            ),
        },
        "mood": {"anyOf": [{"type": "string", "enum": list(MOODS)}, {"type": "null"}]},
        "gesture": {"anyOf": [{"type": "string", "enum": list(GESTURES)}, {"type": "null"}]},
    }
    if include_triggers:
        return {
            "type": "object",
            "properties": {
                "triggers": copy.deepcopy(ANSWER_SCHEMA["properties"]["triggers"]),
                **props,
            },
            "required": ["triggers", "line", "mood"],
            "additionalProperties": False,
        }
    return {
        "type": "object",
        "properties": props,
        "required": ["line", "mood"],
        "additionalProperties": False,
    }


def _static_anthropic_cat_options_schema() -> dict[str, Any]:
    opts = copy.deepcopy(ANSWER_SCHEMA["properties"]["options"])
    opts.pop("maxItems", None)
    if opts.get("minItems", 0) > 1:
        opts["minItems"] = 1
    return {
        "type": "object",
        "properties": {
            "option_check": {
                "type": "string",
                "description": (
                    "Brief check (max 15 words): what the person's LAST line just answered, "
                    "explained, refused, or settled (DO NOT ask again!). Write 'opening' on "
                    "opening turns."
                ),
            },
            "options": opts,
        },
        "required": ["option_check", "options"],
        "additionalProperties": False,
    }


_ANTHROPIC_NPC_PLAIN = _static_anthropic_npc_schema(include_triggers=False)
_ANTHROPIC_NPC_TRIGGERS = _static_anthropic_npc_schema(include_triggers=True)
_ANTHROPIC_CAT_OPTIONS = _static_anthropic_cat_options_schema()


def anthropic_answer_schema(
    tools: list[dict[str, Any]] | None = None,
    tool_choice: str = "auto",
    *,
    schema_kind: str = "full",
) -> dict[str, Any]:
    """Return a static Anthropic `output_config.format.json_schema` view for dialogue turns.

    Anthropic's constrained decoder rejects `maxItems` and `minItems > 1` with HTTP 400 and
    requires `additionalProperties: false` on every object. Trigger ids and instrument choices are
    validated server-side against `prompt.offered`, keeping the schemas static across characters so
    Anthropic's grammar cache hits on turn 1.
    """
    if schema_kind == "cat_options":
        return copy.deepcopy(_ANTHROPIC_CAT_OPTIONS)
    if schema_kind == "npc":
        if not tools or tool_choice == "none":
            return copy.deepcopy(_ANTHROPIC_NPC_PLAIN)
        return copy.deepcopy(_ANTHROPIC_NPC_TRIGGERS)
    if not tools or tool_choice == "none":
        return copy.deepcopy(_ANTHROPIC_SCHEMA_PLAIN)
    return copy.deepcopy(_ANTHROPIC_SCHEMA_TRIGGERS)


# Non-Anthropic provider prefixes that use /v1/chat/completions directly (never /v1/messages).
_CHAT_ONLY_PREFIXES = (
    "openai/",
    "google/",
    "vertex/gemini",
    "xai/",
    "alibaba/",
    "deepseek/",
    "deepinfra/",
    "doubleword/",
    "azure/",
    "together/",
    "nebius/",
    "mistral/",
    "fireworks/",
    "groq/",
    "cerebras/",
)

# Minimum system prompt size (chars) before attaching an Anthropic ephemeral cache breakpoint.
_ANTHROPIC_CACHE_MIN_CHARS = 1024
# Split marker between static/slow-changing prompt sections and per-turn priority rules.
_PRIORITY_MARKER = "\n### PRIORITY RULES FOR THIS TURN"


# Non-reasoning chat models where sending `reasoning_effort` either errors or forces thinking ON.
_NON_REASONING_HINTS = ("non-reasoning", "flash-lite", "gpt-4.1", "deepseek-chat")


def _chat_effort_variants(model: str, effort: str) -> list[dict[str, Any]]:
    """Chat-completions effort variants tailored for non-Anthropic providers when effort=='off'."""
    lower = model.lower()
    if effort == "off" and lower.startswith(_CHAT_ONLY_PREFIXES):
        if any(hint in lower for hint in _NON_REASONING_HINTS):
            return [{}]
        return [{"reasoning_effort": "none"}, {}]
    return effort_variants(effort)


def _anthropic_system_field(system: list[str]) -> str | list[dict[str, Any]]:
    """Format the Anthropic `system` field, adding an ephemeral cache breakpoint for real prompts.

    Short prompts (e.g. tiny test fixtures under `_ANTHROPIC_CACHE_MIN_CHARS`) stay plain strings;
    real character prompts cache the static prefix before `### PRIORITY RULES FOR THIS TURN` so
    multi-turn chats hit Anthropic's prompt cache (~90% cheaper, lower TTFT on turns 2+).
    """
    joined = "\n\n".join(system)
    if len(joined) < _ANTHROPIC_CACHE_MIN_CHARS:
        return joined
    if _PRIORITY_MARKER in joined:
        prefix, suffix = joined.split(_PRIORITY_MARKER, 1)
        if len(prefix) >= _ANTHROPIC_CACHE_MIN_CHARS:
            return [
                {"type": "text", "text": prefix, "cache_control": {"type": "ephemeral"}},
                {"type": "text", "text": f"### PRIORITY RULES FOR THIS TURN{suffix}"},
            ]
    return [{"type": "text", "text": joined, "cache_control": {"type": "ephemeral"}}]


def to_messages_api(
    messages: list[dict[str, Any]], tools: list[dict[str, Any]] | None, tool_choice: str
) -> dict[str, Any]:
    """Chat-completions messages and tools as an Anthropic Messages request's fields."""
    system: list[str] = []
    out: list[dict[str, Any]] = []
    for m in messages:
        role = m.get("role")
        content = m.get("content") or ""
        if role == "system":
            system.append(str(content))
        elif role == "tool":
            block = {
                "type": "tool_result",
                "tool_use_id": str(m.get("tool_call_id", "")),
                "content": str(content),
            }
            if out and out[-1]["role"] == "user" and isinstance(out[-1]["content"], list):
                out[-1]["content"].append(block)
            else:
                out.append({"role": "user", "content": [block]})
        elif role == "assistant" and m.get("tool_calls"):
            blocks: list[dict[str, Any]] = [{"type": "text", "text": content}] if content else []
            for call in m["tool_calls"]:
                fn = call.get("function") or {}
                try:
                    args = json.loads(fn.get("arguments") or "{}")
                except ValueError:
                    args = {}
                blocks.append(
                    {
                        "type": "tool_use",
                        "id": call.get("id", ""),
                        "name": fn.get("name", ""),
                        "input": args,
                    }
                )
            out.append({"role": "assistant", "content": blocks})
        else:
            out.append({"role": role, "content": str(content)})
    fields: dict[str, Any] = {"messages": out}
    if system:
        fields["system"] = _anthropic_system_field(system)
    if tools:
        fields["tools"] = [
            {
                "name": t["function"]["name"],
                "description": t["function"].get("description", ""),
                "input_schema": t["function"]["parameters"],
            }
            for t in tools
        ]
        fields["tool_choice"] = {"type": "none" if tool_choice == "none" else "auto"}
    return fields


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
    """Requesty's OpenAI-compatible chat completions. The key never leaves the backend.

    A chat line with thinking "off" goes to Requesty's Anthropic Messages endpoint instead, the
    one way through the router that turns Haiku 5.5's thinking off (measured 2026-12-11 with
    scripts/chat_probe.py: a trigger turn's median 3.7 s and ~600 tokens at the default, 1.3 s and
    ~110 tokens with thinking off). Should that endpoint refuse a call (4xx), chat completions at
    low effort takes over for good.
    """

    checks_trigger_fidelity: bool = True
    supports_schema_kind: bool = True

    def __init__(
        self,
        api_key: str,
        model: str,
        base_url: str = REQUESTY_BASE_URL,
        transport: httpx.AsyncBaseTransport | None = None,
        effort: str | None = None,
        timeout: float = 15,
        cat_options_model: str | None = None,
    ) -> None:
        self._api_key = api_key
        self._timeout = timeout
        self._model = model
        self._base_url = base_url.rstrip("/")
        self._transport = transport
        self._effort = config.DIALOGUE_EFFORT if effort is None else effort
        self._variants = _chat_effort_variants(model, self._effort)
        self._thinking_off = self._effort == "off" and not model.lower().startswith(
            _CHAT_ONLY_PREFIXES
        )
        # Optional faster/cheaper sub-model for Call 2 (Cat Brain) in two-brain mode.
        cat_model = (
            cat_options_model
            if cat_options_model is not None
            else config.cat_options_model_from_env()
        )
        self._cat_model: RequestyModel | None = (
            RequestyModel(
                api_key,
                cat_model,
                base_url=base_url,
                transport=transport,
                effort=self._effort,
                timeout=timeout,
                cat_options_model="",
            )
            if cat_model and cat_model != model
            else None
        )
        # One client, kept open, so each call reuses the router's connection instead of opening
        # a new TLS one (per event loop: a client can't outlive the loop it was made in).
        self._client: httpx.AsyncClient | None = None
        self._client_loop: asyncio.AbstractEventLoop | None = None

    def _http(self) -> httpx.AsyncClient:
        loop = asyncio.get_running_loop()
        if self._client is None or self._client_loop is not loop or self._client.is_closed:
            self._client = httpx.AsyncClient(transport=self._transport, timeout=self._timeout)
            self._client_loop = loop
        return self._client

    async def __call__(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        tool_choice: str = "auto",
        max_tokens: int | None = None,
        *,
        schema_kind: str = "full",
    ) -> str | Reply:
        if schema_kind == "cat_options" and self._cat_model is not None and not tools:
            return await self._cat_model(messages, max_tokens=max_tokens, schema_kind="cat_options")
        # A caller's own cap (a song's), else the dialogue's, larger when it offers triggers.
        cap = max_tokens or (config.TRIGGER_MAX_TOKENS if tools else config.MAX_TOKENS)
        if self._thinking_off and max_tokens is None:
            reply = await self._without_thinking(
                messages, tools, tool_choice, cap, schema_kind=schema_kind
            )
            if reply is not None:
                return reply
        body: dict[str, Any] = {
            "model": self._model,
            "messages": messages,
            "response_format": {"type": "json_object"},
            "max_tokens": cap,
            "requesty": {"auto_cache": True},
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

    async def _without_thinking(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None,
        tool_choice: str,
        cap: int,
        *,
        schema_kind: str = "full",
    ) -> str | Reply | None:
        """The answer from the Messages endpoint with thinking off, or None to use chat
        completions instead (the endpoint refused the call, and is not asked again)."""
        body = {
            "model": self._model,
            "max_tokens": cap,
            "thinking": {"type": "disabled"},
            "output_config": {
                "format": {
                    "type": "json_schema",
                    "schema": anthropic_answer_schema(tools, tool_choice, schema_kind=schema_kind),
                }
            },
            **to_messages_api(messages, tools, tool_choice),
        }
        started = time.monotonic()
        res = await self._http().post(
            f"{self._base_url}/messages",
            headers={
                "Authorization": f"Bearer {self._api_key}",
                "x-api-key": self._api_key,
                "anthropic-version": "2023-06-01",
            },
            json=body,
        )
        if 400 <= res.status_code < 500 and res.status_code != 429:
            log.warning(
                "messages endpoint refused a call, now chat completions: %s",
                f"{res.status_code} {res.text[:300]}",
            )
            self._thinking_off = False
            return None
        res.raise_for_status()
        data = res.json()
        seconds = time.monotonic() - started
        if seconds >= SLOW_CALL_SECONDS:
            usage = data.get("usage") if isinstance(data, dict) else None
            log.warning("slow model call: %.1f s, thinking off, usage %s", seconds, usage)
        blocks = data.get("content") if isinstance(data, dict) else None
        if not isinstance(blocks, list):
            error = data.get("error") if isinstance(data, dict) else None
            raise ModelUnusable(f"no message (error: {str(error)[:200]})")
        blocks = [b for b in blocks if isinstance(b, dict)]
        text = "".join(str(b.get("text", "")) for b in blocks if b.get("type") == "text")
        if not tools:
            if not text:
                raise ModelUnusable(f"no content (stop_reason: {data.get('stop_reason')})")
            return text
        calls = tuple(
            ToolCall(
                id=str(b.get("id", "")),
                name=str(b["name"]),
                arguments=json.dumps(b.get("input") or {}),
            )
            for b in blocks
            if b.get("type") == "tool_use" and isinstance(b.get("name"), str)
        )
        return Reply(text=text or None, tool_calls=calls)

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
    return RequestyModel(
        settings.requesty_api_key,
        settings.dialogue_model,
        cat_options_model=settings.cat_options_model or "",
    )
