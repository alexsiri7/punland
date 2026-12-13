"""Structured ANSWER_SCHEMA and Anthropic output_config schema compatibility tests."""

import asyncio
import json
from typing import Any

import httpx

from punland_api.characters import Trigger
from punland_api.conversation import fire_tool
from punland_api.model import (
    ANSWER_SCHEMA,
    GESTURES,
    MOODS,
    OPTION_KINDS,
    Reply,
    RequestyModel,
    anthropic_answer_schema,
)


def _walk_objects(node: Any) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = []
    if isinstance(node, dict):
        if node.get("type") == "object":
            found.append(node)
        for v in node.values():
            found.extend(_walk_objects(v))
    elif isinstance(node, list):
        for item in node:
            found.extend(_walk_objects(item))
    return found


def test_answer_schema_has_structured_options_enums_triggers_and_no_additional_props() -> None:
    props = ANSWER_SCHEMA["properties"]
    opts = props["options"]
    assert opts["minItems"] == 3
    assert opts["maxItems"] == 3
    item = opts["items"]
    assert item["type"] == "object"
    assert item["required"] == ["text"]
    assert item["properties"]["kind"]["enum"] == list(OPTION_KINDS)
    assert {"text", "kind", "item", "trigger", "instrument"} <= set(item["properties"])

    # Mood and gesture use explicit enums from MOODS / GESTURES and allow null.
    assert {"type": "string", "enum": list(MOODS)} in props["mood"]["anyOf"]
    assert {"type": "null"} in props["mood"]["anyOf"]
    assert {"type": "string", "enum": list(GESTURES)} in props["gesture"]["anyOf"]
    assert {"type": "null"} in props["gesture"]["anyOf"]

    # Inline triggers array for 1-call trigger execution.
    triggers_item = props["triggers"]["items"]
    assert triggers_item["required"] == ["id"]
    assert {"id", "instrument"} <= set(triggers_item["properties"])

    # Every object schema explicitly forbids additionalProperties.
    objects = _walk_objects(ANSWER_SCHEMA)
    assert len(objects) >= 3
    assert all(obj.get("additionalProperties") is False for obj in objects)


def test_anthropic_answer_schema_strips_unsupported_array_bounds_and_narrows_enums() -> None:
    plain = anthropic_answer_schema()
    assert "maxItems" not in plain["properties"]["options"]
    assert plain["properties"]["options"]["minItems"] == 1
    assert "triggers" not in plain["properties"]
    assert "trigger" not in plain["properties"]
    assert all(obj.get("additionalProperties") is False for obj in _walk_objects(plain))

    offered = (
        Trigger(id="give:join", condition="agree", choices=("guitar", "bass")),
        Trigger(id="serve-milk", condition="milk"),
    )
    tool = fire_tool(offered)
    with_tools = anthropic_answer_schema([tool], tool_choice="auto")
    trig_props = with_tools["properties"]["triggers"]["items"]["properties"]
    assert trig_props["id"]["enum"] == ["give:join", "serve-milk"]
    assert trig_props["instrument"]["enum"] == ["guitar", "bass"]
    assert with_tools["properties"]["trigger"]["enum"] == ["give:join", "serve-milk"]

    # Second call with tool_choice="none" omits triggers again.
    after = anthropic_answer_schema([tool], tool_choice="none")
    assert "triggers" not in after["properties"]


def test_messages_endpoint_receives_anthropic_safe_schema_with_inline_triggers() -> None:
    seen: list[dict[str, Any]] = []
    inline_payload = json.dumps(
        {
            "line": "One milk coming up!",
            "options": [
                {"text": "Thanks!", "kind": "talk"},
                {"text": "Nice pub.", "kind": "talk"},
                {"text": "See you.", "kind": "leave"},
            ],
            "mood": "smug",
            "gesture": "nod",
            "triggers": [{"id": "serve-milk"}],
        }
    )

    def handle(request: httpx.Request) -> httpx.Response:
        seen.append(json.loads(request.content))
        return httpx.Response(
            200,
            json={"content": [{"type": "text", "text": inline_payload}], "stop_reason": "end_turn"},
        )

    model = RequestyModel(
        "k", "m", "https://router.example/v1", httpx.MockTransport(handle), effort="off"
    )
    tool = fire_tool((Trigger(id="serve-milk", condition="milk"),))
    reply = asyncio.run(model([{"role": "user", "content": "Milk please"}], tools=[tool]))
    assert isinstance(reply, Reply)
    assert reply.tool_calls == ()
    assert reply.text == inline_payload

    schema = seen[0]["output_config"]["format"]["schema"]
    assert "maxItems" not in schema["properties"]["options"]
    assert schema["properties"]["triggers"]["items"]["properties"]["id"]["enum"] == ["serve-milk"]
