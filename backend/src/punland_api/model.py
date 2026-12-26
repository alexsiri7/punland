"""The dialogue model: chat messages in, the raw text of the answer out.

Given tools (a character's triggers, conversation.py), it answers with a Reply instead: its text,
if any, and the tools it called. A model called without tools still answers with text alone.
"""

import asyncio
import copy
import json
import logging
import re
import time
import traceback
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx

from . import config, limits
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
# Persistent per-NPC relational attitude toward Paws across turns and return visits.
ATTITUDES = ("cold", "annoyed", "guarded", "neutral", "warm", "impressed", "fond")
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
        "attitude": {
            "anyOf": [{"type": "string", "enum": list(ATTITUDES)}, {"type": "null"}],
            "description": (
                "Your ongoing attitude toward the cat after this exchange (cold, annoyed, "
                "guarded, neutral, warm, impressed, or fond)."
            ),
        },
        "remember": {
            "anyOf": [{"type": "string"}, {"type": "null"}],
            "description": (
                "Optional short 1-sentence memory (<=120 chars) ONLY if something memorable "
                "happened this turn (promise, insult, compliment, apology, joke, or personal "
                "detail); null on routine turns."
            ),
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
        "attitude": {
            "anyOf": [{"type": "string", "enum": list(ATTITUDES)}, {"type": "null"}],
            "description": (
                "Your ongoing attitude toward the cat after this exchange (cold, annoyed, "
                "guarded, neutral, warm, impressed, or fond)."
            ),
        },
        "remember": {
            "anyOf": [{"type": "string"}, {"type": "null"}],
            "description": (
                "Optional short 1-sentence memory (<=120 chars) ONLY if something memorable "
                "happened this turn (promise, insult, compliment, apology, joke, or personal "
                "detail); null on routine turns."
            ),
        },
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
_NON_REASONING_HINTS = (
    "non-reasoning",
    "flash-lite",
    "gpt-4.1",
    "deepseek-chat",
    "mistral-medium",
    "mistral-small",
)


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
    """The model answered, but with no message to use: an error body, or no content at all.

    Its text goes to the log, so it never holds what the provider wrote (see `error_label`)."""


_ERROR_WORD = re.compile(r"[A-Za-z0-9_.\[\]-]{1,64}")


def error_label(error: Any) -> str:
    """A provider's error as the log may hold it: its type, code and param, the fields that are
    single words. Never its message, which can quote the request, and so what the player typed."""
    fields = error if isinstance(error, dict) else {}
    named = [
        f"{key}={fields[key]}"
        for key in ("type", "code", "param")
        if _ERROR_WORD.fullmatch(str(fields.get(key) or ""))
    ]
    return " ".join(named) or "no error type"


def _refusal(status: int, body: str) -> str:
    """A refused call as the log may hold it: the status and the error's label."""
    try:
        data = json.loads(body)
    except ValueError:
        data = None
    return f"{status} {error_label(data.get('error') if isinstance(data, dict) else None)}"


def failure_label(exc: Exception) -> str:
    """A failed model call as the log may hold it. Other exceptions' text can quote the call, so
    they are named by their type and the line that raised them."""
    name = type(exc).__name__
    if isinstance(exc, ModelUnusable):
        return f"{name}: {exc}"
    if isinstance(exc, httpx.HTTPStatusError):
        return f"{name}: {exc.response.status_code}"
    raised = traceback.extract_tb(exc.__traceback__)[-1]
    return f"{name} at {Path(raised.filename).name}:{raised.lineno}"


_JSON_ESCAPES = {
    '"': '"',
    "\\": "\\",
    "/": "/",
    "b": "\b",
    "f": "\f",
    "n": "\n",
    "r": "\r",
    "t": "\t",
}


class _LineDeltaExtractor:
    """Incrementally extracts decoded characters of the top-level JSON `"line"` string field.

    If `"triggers"` is non-empty (or `abort()` is called for a tool_use block), extraction aborts
    silently so trigger-fidelity validation can finish before any text is streamed to the client.
    """

    def __init__(self) -> None:
        self._state = "init"
        self._depth = 0
        self._in_str = False
        self._str_escape = False
        self._key_buf: list[str] = []
        self._capturing_key = False
        self._pending_key: str | None = None
        self._line_escape = False
        self._unicode_buf: list[str] | None = None
        self._high_surrogate: int | None = None
        self.aborted = False

    def abort(self) -> None:
        self.aborted = True
        self._state = "done"

    def feed(self, chunk: str) -> str:
        if self.aborted or self._state == "done" or not chunk:
            return ""
        out: list[str] = []
        for ch in chunk:
            if self.aborted or self._state == "done":
                break
            if self._state == "in_line":
                self._feed_line_char(ch, out)
                continue
            if self._state == "wait_line_quote":
                if ch.isspace():
                    continue
                if ch == '"':
                    self._state = "in_line"
                else:
                    self._state = "done"
                continue
            if self._state == "check_triggers_bracket":
                if ch.isspace():
                    continue
                if ch == "[":
                    self._depth += 1
                    self._state = "check_triggers_empty"
                else:
                    self.abort()
                continue
            if self._state == "check_triggers_empty":
                if ch.isspace():
                    continue
                if ch == "]":
                    self._depth -= 1
                    self._state = "scan"
                else:
                    self.abort()
                continue
            if self._state == "wait_colon":
                if ch.isspace():
                    continue
                if ch == ":":
                    key = self._pending_key
                    self._pending_key = None
                    if key == "line":
                        self._state = "wait_line_quote"
                    elif key == "triggers":
                        self._state = "check_triggers_bracket"
                    else:
                        self._state = "scan"
                    continue
                self._pending_key = None
                self._state = "scan"

            # General JSON scanner tracking depth and string literals.
            if self._in_str:
                if self._str_escape:
                    if self._capturing_key:
                        self._key_buf.append(_JSON_ESCAPES.get(ch, ch))
                    self._str_escape = False
                elif ch == "\\":
                    self._str_escape = True
                elif ch == '"':
                    self._in_str = False
                    if self._capturing_key:
                        self._pending_key = "".join(self._key_buf)
                        self._key_buf.clear()
                        self._capturing_key = False
                        self._state = "wait_colon"
                elif self._capturing_key:
                    self._key_buf.append(ch)
                continue

            if ch == '"':
                self._in_str = True
                if self._depth == 1:
                    self._capturing_key = True
                    self._key_buf.clear()
            elif ch in "{[":
                self._depth += 1
                if self._state == "init" and ch == "{":
                    self._state = "scan"
            elif ch in "}]":
                self._depth = max(0, self._depth - 1)
        return "".join(out)

    def _feed_line_char(self, ch: str, out: list[str]) -> None:
        if self._unicode_buf is not None:
            self._unicode_buf.append(ch)
            if len(self._unicode_buf) == 4:
                hex_str = "".join(self._unicode_buf)
                self._unicode_buf = None
                try:
                    code = int(hex_str, 16)
                except ValueError:
                    return
                if 0xD800 <= code <= 0xDBFF:
                    self._high_surrogate = code
                elif 0xDC00 <= code <= 0xDFFF and self._high_surrogate is not None:
                    combined = 0x10000 + ((self._high_surrogate - 0xD800) << 10) + (code - 0xDC00)
                    self._high_surrogate = None
                    out.append(chr(combined))
                else:
                    self._high_surrogate = None
                    out.append(chr(code))
            return
        if self._line_escape:
            self._line_escape = False
            if ch == "u":
                self._unicode_buf = []
            else:
                self._high_surrogate = None
                out.append(_JSON_ESCAPES.get(ch, ch))
            return
        if ch == "\\":
            self._line_escape = True
        elif ch == '"':
            self._state = "done"
        else:
            self._high_surrogate = None
            out.append(ch)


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
    supports_line_streaming: bool = True

    def __init__(
        self,
        api_key: str,
        model: str,
        base_url: str = REQUESTY_BASE_URL,
        transport: httpx.AsyncBaseTransport | None = None,
        effort: str | None = None,
        timeout: float = 15,
        cat_options_model: str | None = None,
        dev_api_key: str | None = None,
    ) -> None:
        self._api_key = api_key
        # The dev site's own Requesty key (REQUESTY_API_KEY_DEV): its calls are billed apart from
        # the live game's. None: the dev site uses `api_key` too.
        self._dev_api_key = dev_api_key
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
                dev_api_key=dev_api_key,
            )
            if cat_model and cat_model != model
            else None
        )
        # One client, kept open, so each call reuses the router's connection instead of opening
        # a new TLS one (per event loop: a client can't outlive the loop it was made in).
        self._client: httpx.AsyncClient | None = None
        self._client_loop: asyncio.AbstractEventLoop | None = None

    def _key(self) -> str:
        """The Requesty key for this call: the dev site's own when it has one, else the main key."""
        if self._dev_api_key and limits.current_site.get() == limits.DEV_SITE:
            return self._dev_api_key
        return self._api_key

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
        on_line_delta: Callable[[str], None] | None = None,
    ) -> str | Reply:
        if schema_kind == "cat_options" and self._cat_model is not None and not tools:
            return await self._cat_model(messages, max_tokens=max_tokens, schema_kind="cat_options")
        # A caller's own cap (a song's), else the dialogue's, larger when it offers triggers.
        cap = max_tokens or (config.TRIGGER_MAX_TOKENS if tools else config.MAX_TOKENS)
        if self._thinking_off and max_tokens is None:
            reply = await self._without_thinking(
                messages,
                tools,
                tool_choice,
                cap,
                schema_kind=schema_kind,
                on_line_delta=on_line_delta,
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
        if on_line_delta is not None and schema_kind == "npc":
            return await self._post_stream(
                body,
                lower_effort=max_tokens is None,
                tools=tools,
                on_line_delta=on_line_delta,
            )
        # A chat line asks for less thinking; a caller with its own cap (a song) keeps the default.
        data = await self._post(body, lower_effort=max_tokens is None)
        choices = data.get("choices") if isinstance(data, dict) else None
        choice = choices[0] if isinstance(choices, list) and choices else None
        message = choice.get("message") if isinstance(choice, dict) else None
        if not isinstance(message, dict):
            error = data.get("error") if isinstance(data, dict) else None
            raise ModelUnusable(f"no message (error: {error_label(error)})")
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
        on_line_delta: Callable[[str], None] | None = None,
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
        key = self._key()
        headers = {
            "Authorization": f"Bearer {key}",
            "x-api-key": key,
            "anthropic-version": "2023-06-01",
        }
        if on_line_delta is not None and schema_kind == "npc":
            return await self._without_thinking_stream(
                body, headers, tools, on_line_delta=on_line_delta
            )
        started = time.monotonic()
        res = await self._http().post(
            f"{self._base_url}/messages",
            headers=headers,
            json=body,
        )
        if 400 <= res.status_code < 500 and res.status_code != 429:
            log.warning(
                "messages endpoint refused a call, now chat completions: %s",
                _refusal(res.status_code, res.text),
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
            raise ModelUnusable(f"no message (error: {error_label(error)})")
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

    async def _without_thinking_stream(
        self,
        body: dict[str, Any],
        headers: dict[str, str],
        tools: list[dict[str, Any]] | None,
        *,
        on_line_delta: Callable[[str], None],
    ) -> str | Reply | None:
        """Stream an Anthropic Messages call, forwarding `"line"` text deltas as they arrive."""
        started = time.monotonic()
        stream_body = {**body, "stream": True}
        extractor = _LineDeltaExtractor()
        blocks: dict[int, dict[str, Any]] = {}
        stop_reason: str | None = None
        usage: Any = None
        async with self._http().stream(
            "POST",
            f"{self._base_url}/messages",
            headers=headers,
            json=stream_body,
        ) as res:
            if 400 <= res.status_code < 500 and res.status_code != 429:
                err_text = (await res.aread()).decode("utf-8", errors="replace")
                log.warning(
                    "messages endpoint refused a streaming call, now chat completions: %s",
                    _refusal(res.status_code, err_text),
                )
                self._thinking_off = False
                return None
            res.raise_for_status()
            async for raw in res.aiter_lines():
                if not raw.startswith("data:"):
                    continue
                payload = raw[5:].strip()
                if not payload or payload == "[DONE]":
                    continue
                try:
                    ev = json.loads(payload)
                except ValueError:
                    continue
                if not isinstance(ev, dict):
                    continue
                ev_type = ev.get("type")
                if ev_type == "error":
                    raise ModelUnusable(f"stream error: {error_label(ev.get('error'))}")
                if ev_type == "content_block_start":
                    idx = int(ev.get("index", len(blocks)))
                    cb = ev.get("content_block")
                    if not isinstance(cb, dict):
                        continue
                    btype = cb.get("type")
                    if btype == "text":
                        initial = str(cb.get("text") or "")
                        blocks[idx] = {"type": "text", "text": initial}
                        if initial:
                            delta_line = extractor.feed(initial)
                            if delta_line:
                                on_line_delta(delta_line)
                    elif btype == "tool_use":
                        extractor.abort()
                        blocks[idx] = {
                            "type": "tool_use",
                            "id": str(cb.get("id", "")),
                            "name": str(cb.get("name", "")),
                            "input": cb.get("input"),
                            "input_json": "",
                        }
                elif ev_type == "content_block_delta":
                    idx = int(ev.get("index", 0))
                    delta = ev.get("delta")
                    if not isinstance(delta, dict):
                        continue
                    dtype = delta.get("type")
                    if dtype == "text_delta":
                        chunk = str(delta.get("text") or "")
                        block = blocks.setdefault(idx, {"type": "text", "text": ""})
                        block["text"] = f"{block.get('text', '')}{chunk}"
                        if chunk:
                            delta_line = extractor.feed(chunk)
                            if delta_line:
                                on_line_delta(delta_line)
                    elif dtype == "input_json_delta":
                        chunk = str(delta.get("partial_json") or "")
                        block = blocks.get(idx)
                        if block is not None:
                            block["input_json"] = f"{block.get('input_json', '')}{chunk}"
                elif ev_type == "message_delta":
                    delta = ev.get("delta")
                    if isinstance(delta, dict) and delta.get("stop_reason"):
                        stop_reason = str(delta["stop_reason"])
                    if ev.get("usage") is not None:
                        usage = ev["usage"]
        seconds = time.monotonic() - started
        if seconds >= SLOW_CALL_SECONDS:
            log.warning("slow model call: %.1f s, thinking off (stream), usage %s", seconds, usage)
        ordered = [blocks[i] for i in sorted(blocks)]
        text = "".join(str(b.get("text", "")) for b in ordered if b.get("type") == "text")
        if not tools:
            if not text:
                raise ModelUnusable(f"no content (stop_reason: {stop_reason})")
            return text
        calls = tuple(
            ToolCall(
                id=str(b.get("id", "")),
                name=str(b["name"]),
                arguments=b["input_json"]
                if b.get("input_json")
                else json.dumps(b.get("input") or {}),
            )
            for b in ordered
            if b.get("type") == "tool_use" and isinstance(b.get("name"), str)
        )
        return Reply(text=text or None, tool_calls=calls)

    async def _post_stream(
        self,
        body: dict[str, Any],
        *,
        lower_effort: bool,
        tools: list[dict[str, Any]] | None,
        on_line_delta: Callable[[str], None],
    ) -> str | Reply:
        """Stream an OpenAI-compatible /v1/chat/completions call, emitting `"line"` deltas live."""
        extra = self._variants[0] if lower_effort else {}
        started = time.monotonic()

        async def _run_stream(
            payload: dict[str, Any],
        ) -> tuple[int, str, str, list[dict[str, Any]], str | None, Any]:
            extractor = _LineDeltaExtractor()
            parts: list[str] = []
            tool_map: dict[int, dict[str, Any]] = {}
            finish: str | None = None
            usage: Any = None
            async with self._http().stream(
                "POST",
                f"{self._base_url}/chat/completions",
                headers={"Authorization": f"Bearer {self._key()}"},
                json={**payload, "stream": True},
            ) as res:
                if res.status_code >= 400:
                    err = (await res.aread()).decode("utf-8", errors="replace")
                    return res.status_code, err, "", [], None, None
                async for raw in res.aiter_lines():
                    if not raw.startswith("data:"):
                        continue
                    chunk = raw[5:].strip()
                    if not chunk or chunk == "[DONE]":
                        continue
                    try:
                        ev = json.loads(chunk)
                    except ValueError:
                        continue
                    if not isinstance(ev, dict):
                        continue
                    if ev.get("error"):
                        raise ModelUnusable(f"stream error: {error_label(ev.get('error'))}")
                    if ev.get("usage") is not None:
                        usage = ev["usage"]
                    choices = ev.get("choices")
                    if not isinstance(choices, list) or not choices:
                        continue
                    choice = choices[0]
                    if not isinstance(choice, dict):
                        continue
                    if choice.get("finish_reason"):
                        finish = str(choice["finish_reason"])
                    delta = choice.get("delta")
                    if not isinstance(delta, dict):
                        continue
                    content = delta.get("content")
                    if isinstance(content, str) and content:
                        parts.append(content)
                        delta_line = extractor.feed(content)
                        if delta_line:
                            on_line_delta(delta_line)
                    tcalls = delta.get("tool_calls")
                    if isinstance(tcalls, list) and tcalls:
                        extractor.abort()
                        for tc in tcalls:
                            if not isinstance(tc, dict):
                                continue
                            idx = int(tc.get("index", len(tool_map)))
                            entry = tool_map.setdefault(
                                idx, {"id": "", "name": "", "arguments": ""}
                            )
                            if tc.get("id"):
                                entry["id"] = str(tc["id"])
                            fn = tc.get("function")
                            if isinstance(fn, dict):
                                if fn.get("name"):
                                    entry["name"] = f"{entry['name']}{fn['name']}"
                                if fn.get("arguments"):
                                    entry["arguments"] = f"{entry['arguments']}{fn['arguments']}"
            ordered_tools = [tool_map[i] for i in sorted(tool_map)]
            return 200, "", "".join(parts), ordered_tools, finish, usage

        status, err, text, ordered_tools, finish, usage = await _run_stream({**body, **extra})
        if status == 400 and extra:
            status2, err2, text, ordered_tools, finish, usage = await _run_stream(body)
            if status2 != 400:
                log.warning(
                    "model refused %s (stream), now dropped: %s",
                    list(extra),
                    _refusal(status, err),
                )
                if self._variants and self._variants[0] is extra:
                    self._variants.pop(0)
            status, err = status2, err2
        if status >= 400:
            req = httpx.Request("POST", f"{self._base_url}/chat/completions")
            resp = httpx.Response(status, text=err, request=req)
            resp.raise_for_status()
        seconds = time.monotonic() - started
        if seconds >= SLOW_CALL_SECONDS:
            log.warning(
                "slow model call: %.1f s, effort %s (stream), usage %s", seconds, extra, usage
            )
        if not tools:
            if not text:
                raise ModelUnusable(f"no content (finish_reason: {finish})")
            return text
        calls = tuple(
            ToolCall(
                id=str(tc["id"]),
                name=str(tc["name"]),
                arguments=str(tc["arguments"] or "{}"),
            )
            for tc in ordered_tools
            if tc.get("name")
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
                log.warning(
                    "model refused %s, now dropped: %s",
                    list(extra),
                    _refusal(res.status_code, res.text),
                )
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
            headers={"Authorization": f"Bearer {self._key()}"},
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
        dev_api_key=settings.requesty_api_key_dev,
    )
