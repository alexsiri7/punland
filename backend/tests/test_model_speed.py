"""The dialogue model's speed settings (model.py): less thinking for a chat line, one open client.

Haiku 5.5 thinks at "medium" by default, which was most of a chat turn's wait. A chat line asks
the router for less; a router that refuses that way of asking gets the next, and a chat never
breaks over it.
"""

import asyncio
import json

import httpx

from punland_api.model import RequestyModel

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


def test_off_turns_thinking_off_first() -> None:
    seen: list[dict] = []
    model = RequestyModel("k", "m", "https://router.example/v1", answering(seen), effort="off")
    asyncio.run(model(MESSAGES))
    assert seen[0]["thinking"] == {"type": "disabled"}
    assert "reasoning_effort" not in seen[0]


def test_off_refused_falls_back_to_low_effort() -> None:
    seen: list[dict] = []
    transport = answering(seen, refuse="thinking")
    model = RequestyModel("k", "m", "https://router.example/v1", transport, effort="off")

    async def two_turns() -> None:
        await model(MESSAGES)
        await model(MESSAGES)

    asyncio.run(two_turns())
    assert seen[2]["reasoning_effort"] == "low"
    assert "thinking" not in seen[2]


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
