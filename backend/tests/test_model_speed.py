"""The dialogue model's speed settings (model.py): less thinking for a chat line, one open client.

Haiku 5.5 thinks at "medium" by default, which was most of a chat turn's wait. A chat line asks
the router for less; a router that refuses that way of asking gets the next, and a chat never
breaks over it.
"""

import asyncio
import json

import httpx

from punland_api.model import Reply, RequestyModel, ToolCall, to_messages_api

MESSAGES = [{"role": "user", "content": "Hi."}]


def answering(seen: list[dict], refuse: str | None = None) -> httpx.MockTransport:
    def handle(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        seen.append(body)
        if refuse is not None and refuse in body:
            return httpx.Response(400, json={"error": f"unknown field {refuse}"})
        return httpx.Response(200, json={"choices": [{"message": {"content": "{}"}}]})

    return httpx.MockTransport(handle)


def test_a_chat_line_asks_for_low_effort() -> None:
    seen: list[dict] = []
    model = RequestyModel("k", "m", "https://router.example/v1", answering(seen), effort="low")
    assert asyncio.run(model(MESSAGES)) == "{}"
    assert seen[0]["reasoning_effort"] == "low"


def messages_answer(seen: list[httpx.Request], blocks: list[dict]) -> httpx.MockTransport:
    def handle(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        if request.url.path.endswith("/messages"):
            return httpx.Response(200, json={"content": blocks, "stop_reason": "end_turn"})
        return httpx.Response(200, json={"choices": [{"message": {"content": "{}"}}]})

    return httpx.MockTransport(handle)


def test_off_asks_the_messages_endpoint_with_thinking_disabled() -> None:
    seen: list[httpx.Request] = []
    transport = messages_answer(seen, [{"type": "text", "text": '{"line": "Hi."}'}])
    model = RequestyModel("k", "m", "https://router.example/v1", transport, effort="off")
    messages = [{"role": "system", "content": "Be a cat."}, *MESSAGES]
    assert asyncio.run(model(messages)) == '{"line": "Hi."}'
    assert str(seen[0].url) == "https://router.example/v1/messages"
    body = json.loads(seen[0].content)
    assert body["thinking"] == {"type": "disabled"}
    assert body["output_config"]["format"]["type"] == "json_schema"
    assert body["system"] == "Be a cat."
    assert body["messages"] == MESSAGES


def test_off_sends_triggers_as_tools_and_reads_tool_use() -> None:
    seen: list[httpx.Request] = []
    blocks = [{"type": "tool_use", "id": "t1", "name": "fire_trigger", "input": {"trigger": "x"}}]
    model = RequestyModel(
        "k", "m", "https://router.example/v1", messages_answer(seen, blocks), effort="off"
    )
    tool = {
        "type": "function",
        "function": {"name": "fire_trigger", "description": "d", "parameters": {"type": "object"}},
    }
    reply = asyncio.run(model(MESSAGES, tools=[tool]))
    assert reply == Reply(
        text=None, tool_calls=(ToolCall("t1", "fire_trigger", '{"trigger": "x"}'),)
    )
    body = json.loads(seen[0].content)
    assert body["tools"] == [
        {"name": "fire_trigger", "description": "d", "input_schema": {"type": "object"}}
    ]
    assert body["tool_choice"] == {"type": "auto"}


def test_tool_results_go_back_as_one_user_message() -> None:
    messages = [
        *MESSAGES,
        {
            "role": "assistant",
            "content": "",
            "tool_calls": [
                {"id": "a", "function": {"name": "fire_trigger", "arguments": '{"trigger": "x"}'}},
                {"id": "b", "function": {"name": "fire_trigger", "arguments": '{"trigger": "y"}'}},
            ],
        },
        {"role": "tool", "tool_call_id": "a", "content": "Done: x."},
        {"role": "tool", "tool_call_id": "b", "content": "Done: y."},
    ]
    fields = to_messages_api(messages, None, "none")
    assert fields["messages"][1]["content"][0] == {
        "type": "tool_use",
        "id": "a",
        "name": "fire_trigger",
        "input": {"trigger": "x"},
    }
    assert [b["tool_use_id"] for b in fields["messages"][2]["content"]] == ["a", "b"]
    assert len(fields["messages"]) == 3


def test_a_refused_messages_endpoint_hands_over_to_low_effort() -> None:
    seen: list[httpx.Request] = []

    def handle(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        if request.url.path.endswith("/messages"):
            return httpx.Response(404, json={"error": "no such endpoint"})
        return httpx.Response(200, json={"choices": [{"message": {"content": "{}"}}]})

    model = RequestyModel(
        "k", "m", "https://router.example/v1", httpx.MockTransport(handle), effort="off"
    )

    async def two_turns() -> None:
        assert await model(MESSAGES) == "{}"
        assert await model(MESSAGES) == "{}"

    asyncio.run(two_turns())
    paths = [r.url.path for r in seen]
    assert paths == ["/v1/messages", "/v1/chat/completions", "/v1/chat/completions"]
    assert json.loads(seen[1].content)["reasoning_effort"] == "low"


def test_a_song_keeps_the_models_own_effort() -> None:
    seen: list[dict] = []
    model = RequestyModel("k", "m", "https://router.example/v1", answering(seen), effort="low")
    asyncio.run(model(MESSAGES, max_tokens=4096))
    assert "reasoning_effort" not in seen[0]
    assert "output_config" not in seen[0]


def test_no_effort_set_sends_none() -> None:
    seen: list[dict] = []
    model = RequestyModel("k", "m", "https://router.example/v1", answering(seen), effort="")
    asyncio.run(model(MESSAGES))
    assert "reasoning_effort" not in seen[0]
    assert "output_config" not in seen[0]


def test_a_refused_way_of_asking_is_dropped_for_the_next() -> None:
    seen: list[dict] = []
    transport = answering(seen, refuse="reasoning_effort")
    model = RequestyModel("k", "m", "https://router.example/v1", transport, effort="low")

    async def two_turns() -> None:
        assert await model(MESSAGES) == "{}"
        assert await model(MESSAGES) == "{}"

    asyncio.run(two_turns())
    # First turn: refused, then answered without it. Second: Anthropic's own name for it.
    assert "reasoning_effort" in seen[0]
    assert "reasoning_effort" not in seen[1] and "output_config" not in seen[1]
    assert seen[2]["output_config"] == {"effort": "low"}
    assert len(seen) == 3


def test_a_400_for_another_reason_keeps_the_effort() -> None:
    seen: list[dict] = []

    def handle(request: httpx.Request) -> httpx.Response:
        seen.append(json.loads(request.content))
        return httpx.Response(400, json={"error": "bad messages"})

    model = RequestyModel(
        "k", "m", "https://router.example/v1", httpx.MockTransport(handle), effort="low"
    )
    for _ in range(2):
        try:
            asyncio.run(model(MESSAGES))
        except httpx.HTTPStatusError:
            pass
    assert seen[2]["reasoning_effort"] == "low"


def test_calls_share_one_open_client() -> None:
    seen: list[dict] = []
    model = RequestyModel("k", "m", "https://router.example/v1", answering(seen), effort="low")

    async def two_calls() -> tuple[object, object]:
        await model(MESSAGES)
        first = model._http()
        await model(MESSAGES)
        return first, model._http()

    first, second = asyncio.run(two_calls())
    assert first is second


def test_long_anthropic_system_prompt_adds_cache_control_before_priority_rules() -> None:
    prefix = "### YOUR CHARACTER\n" + ("You are a witty bartender in Punland. " * 40)
    suffix = "\n### PRIORITY RULES FOR THIS TURN\nRight now: pour a milk."
    messages = [{"role": "system", "content": prefix + suffix}, *MESSAGES]
    fields = to_messages_api(messages, None, "none")
    blocks = fields["system"]
    assert isinstance(blocks, list)
    assert len(blocks) == 2
    assert blocks[0] == {"type": "text", "text": prefix, "cache_control": {"type": "ephemeral"}}
    assert blocks[1] == {
        "type": "text",
        "text": "### PRIORITY RULES FOR THIS TURN\nRight now: pour a milk.",
    }


def test_chat_completions_enables_requesty_auto_cache_and_routes_non_claude_directly() -> None:
    seen: list[tuple[str, dict]] = []

    def handle(request: httpx.Request) -> httpx.Response:
        seen.append((request.url.path, json.loads(request.content)))
        return httpx.Response(200, json={"choices": [{"message": {"content": "{}"}}]})

    transport = httpx.MockTransport(handle)
    # Non-reasoning provider goes straight to /chat/completions with auto_cache and no effort.
    grok = RequestyModel(
        "k", "xai/grok-4-1-fast-non-reasoning", "https://router.example/v1", transport, effort="off"
    )
    assert asyncio.run(grok(MESSAGES)) == "{}"
    assert seen[0][0] == "/v1/chat/completions"
    assert seen[0][1]["requesty"] == {"auto_cache": True}
    assert "reasoning_effort" not in seen[0][1]

    # Reasoning non-Claude provider asks for reasoning_effort='none' directly on /chat/completions.
    gemini = RequestyModel(
        "k", "vertex/gemini-3.8-flash", "https://router.example/v1", transport, effort="off"
    )
    assert asyncio.run(gemini(MESSAGES)) == "{}"
    assert seen[1][0] == "/v1/chat/completions"
    assert seen[1][1]["requesty"] == {"auto_cache": True}
    assert seen[1][1]["reasoning_effort"] == "none"
