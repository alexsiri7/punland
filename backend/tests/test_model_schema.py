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
    assert trig_props["id"]["type"] == "string"
    assert "enum" not in trig_props["id"]
    assert trig_props["instrument"]["type"] == "string"
    assert "enum" not in trig_props["instrument"]
    # Static across different offered tool sets so Anthropic caches the compiled grammar.
    other_tool = fire_tool((Trigger(id="other-trigger", condition="other"),))
    assert anthropic_answer_schema([other_tool], tool_choice="auto") == with_tools
    # Key order puts triggers before line and option_check before options for 1-call grounding.
    keys = list(with_tools["properties"].keys())
    assert keys.index("triggers") < keys.index("line")
    assert keys.index("line") < keys.index("option_check") < keys.index("options")
    assert with_tools["required"] == ["triggers", "line", "mood", "option_check", "options"]
    assert plain["required"] == ["line", "mood", "option_check", "options"]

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
    assert schema["properties"]["triggers"]["items"]["properties"]["id"]["type"] == "string"
    assert "enum" not in schema["properties"]["triggers"]["items"]["properties"]["id"]


def test_conclude_does_not_auto_promote_talk_option_when_explicit_leave_exists() -> None:
    from punland_api.characters import Character
    from punland_api.conversation import (
        Answer,
        Conversation,
        OptionSpec,
        conclude,
        prepare,
    )

    bartender = Character(id="bartender", name="Nina", sheet="Bartender.", canned="Busy.")
    prompt = prepare(bartender, Conversation(), "Where do I find a musician?")
    answer = Answer(
        line="Bob Marrow busks on the High Street.",
        options=(
            "How do I get the High Street humming?",
            "Bob Marrow busks there, right? I'll go find him.",
            "Cheers for the tip. See you tonight.",
        ),
        option_specs=(
            OptionSpec(kind="talk"),
            OptionSpec(kind="talk"),
            OptionSpec(kind="leave"),
        ),
    )
    _, outcome = conclude(Conversation(), prompt, answer)
    assert [o.leave for o in outcome.options] == [False, False, True]


def test_trigger_line_faithful_catches_dropped_proper_names() -> None:
    from punland_api.conversation import FiredAction, trigger_line_faithful
    from punland_api.model import ToolCall

    trigger = Trigger(
        id="explained-rules",
        condition="explained crow rules",
        line=(
            "Want our stage, honey? I'm Sheryl Caw, and all three of us say yes or nobody plays: "
            "me, Edgar Allan Caw and Russell Caw."
        ),
    )
    action = FiredAction(trigger=trigger, call=ToolCall("c1", "fire_trigger", "{}"))
    assert not trigger_line_faithful(
        "Nobody plays The Three Crows unless all three of us say yes, honey.",
        [action],
    )
    assert trigger_line_faithful(
        "I'm Sheryl Caw — nobody plays unless me, Edgar Allan Caw and Russell Caw all agree.",
        [action],
    )


def test_secret_name_strips_unspoken_vocative_even_when_not_in_strangers() -> None:
    from punland_api.characters import load_characters
    from punland_api.conversation import Answer, Conversation, conclude, prepare
    from punland_api.facts import GameFacts, PromptPlan, condition_id

    bartender = load_characters()["bartender"]
    name_guard = next(p for p in bartender.must_not_reveal if "your name" in p.text.lower())
    facts = GameFacts(
        act="2",
        talked=["bartender"],
        strangers=[],
        plan=PromptPlan(mustNotReveal=[condition_id(name_guard.when)] if name_guard.when else []),
    )
    prompt = prepare(bartender, Conversation(), "Hey there!", facts=facts)
    assert prompt.hide_name is True
    answer = Answer(
        line="Evening, kid.",
        options=(
            f"Thanks, {bartender.name}. What's new?",
            "Nice pub.",
            f"See you, {bartender.name}.",
        ),
    )
    _, outcome = conclude(Conversation(), prompt, answer)
    assert all(bartender.name not in o.text for o in outcome.options)
