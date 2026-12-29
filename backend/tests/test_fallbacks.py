"""Dialogue spec, "Never silent while a character holds what you need", and "Milk at the bar".

A turn the model doesn't answer says why (`reason`: unavailable, turns or budget), so the game
can tell the player and offer what the character still holds; a quick failure is tried once
more first, and every fallback is logged. The model here is a stand-in, mocked per test.
"""

import asyncio
import json
import logging
from typing import Any

import httpx
import pytest
from accounts import settings, signed_in
from fastapi.testclient import TestClient
from plans import plan_for

from punland_api import dialogue_store
from punland_api.app import create_app
from punland_api.characters import load_characters
from punland_api.conversation import Conversation, prepare
from punland_api.facts import GameFacts, PromptPlan
from punland_api.model import ModelUnusable, Reply, RequestyModel, ToolCall

ANSWER = {"line": "Evening, kid.", "options": ["Hi.", "Milk?", "Bye."]}


class Model:
    """Answers each call with the next scripted reply (an exception is raised); records calls."""

    def __init__(self, *replies: Any) -> None:
        self.replies = list(replies)
        self.calls: list[dict[str, Any]] = []

    async def __call__(self, messages: list[dict[str, Any]], **kwargs: Any) -> Any:
        self.calls.append({"messages": messages, **kwargs})
        reply = self.replies.pop(0) if len(self.replies) > 1 else self.replies[0]
        if isinstance(reply, BaseException):
            raise reply
        if isinstance(reply, dict):
            reply = json.dumps(reply)
        if "tools" in kwargs and isinstance(reply, str):
            return Reply(text=reply)
        return reply


def turn(client: TestClient, character: str = "bartender", reply: str | None = "Hi.", **more):
    if "state" not in more:
        more["state"] = {"plan": {}}
    res = client.post(
        "/dialogue/turn",
        headers=signed_in("0b6a1a7e-5d55-4b44-8c9e-2f7a3e0c1d11"),
        json={"character": character, "reply": reply, **more},
    )
    assert res.status_code == 200
    return res.json()


def client_with(model: Any, **kwargs: Any) -> TestClient:
    return TestClient(create_app(settings(**kwargs), model=model, rules=[]))


def test_an_answered_turn_has_no_reason() -> None:
    assert "reason" not in turn(client_with(Model(ANSWER)))


def test_a_quick_failure_is_tried_once_more(caplog: pytest.LogCaptureFixture) -> None:
    model = Model(ConnectionError("blip"), ANSWER)
    with caplog.at_level(logging.WARNING):
        result = turn(client_with(model))
    assert result["line"] == "Evening, kid." and "reason" not in result
    assert len(model.calls) == 2
    assert (
        "dialogue model failed for bartender (attempt 1): ConnectionError at test_fallbacks.py:"
        in caplog.text
    )
    assert "blip" not in caplog.text


def test_a_failing_model_answers_canned_with_the_reason(caplog: pytest.LogCaptureFixture) -> None:
    model = Model(ModelUnusable("no content (finish_reason: length)"))
    with caplog.at_level(logging.WARNING):
        result = turn(client_with(model))
    assert result["reason"] == "unavailable"
    assert result["line"] == load_characters()["bartender"].canned
    assert result["ended"] is True
    assert len(model.calls) == 2
    assert "finish_reason: length" in caplog.text


def test_an_answer_that_is_not_one_is_logged_and_tried_again(
    caplog: pytest.LogCaptureFixture,
) -> None:
    model = Model("{not json")
    with caplog.at_level(logging.WARNING):
        result = turn(client_with(model))
    assert result["reason"] == "unavailable"
    assert len(model.calls) == 2
    assert "gave no usable answer for bartender" in caplog.text


def test_a_timeout_is_not_tried_again() -> None:
    model = Model(httpx.ReadTimeout("slow"))
    assert turn(client_with(model))["reason"] == "unavailable"
    assert len(model.calls) == 1


def test_the_day_budget_spent_says_budget() -> None:
    model = Model(ANSWER)
    client = client_with(model, daily_model_calls=1)
    assert "reason" not in turn(client)
    spent = turn(client)
    assert spent["reason"] == "budget" and spent["ended"] is True
    assert len(model.calls) == 1


def test_the_accounts_turns_used_up_says_turns(caplog: pytest.LogCaptureFixture) -> None:
    model = Model(ANSWER)
    client = TestClient(
        create_app(
            settings(), model=model, rules=[], allowance=dialogue_store.TurnAllowance(per_day=1)
        )
    )
    assert "reason" not in turn(client)
    with caplog.at_level(logging.WARNING):
        limited = turn(client)
    assert limited["reason"] == "turns"
    assert "turns for the day are used up" in caplog.text
    assert len(model.calls) == 1


def requesty(body: dict) -> RequestyModel:
    transport = httpx.MockTransport(lambda _request: httpx.Response(200, json=body))
    return RequestyModel("k", "some/model", "https://router.example/v1", transport, effort="low")


@pytest.mark.parametrize(
    "body",
    [
        # Haiku thinking through all of max_tokens: no content at all, or none to read.
        {"choices": [{"finish_reason": "length", "message": {"role": "assistant"}}]},
        {"choices": [{"finish_reason": "length", "message": {"content": None}}]},
        # An error in a 200, which used to be a KeyError.
        {"error": {"message": "upstream overloaded"}},
        {"choices": []},
    ],
)
def test_requesty_without_a_message_is_unusable_not_a_key_error(body: dict) -> None:
    with pytest.raises(ModelUnusable):
        asyncio.run(requesty(body)([{"role": "user", "content": "hi"}]))


def test_requesty_skips_a_tool_call_without_a_name() -> None:
    body = {
        "choices": [
            {
                "message": {
                    "content": json.dumps(ANSWER),
                    "tool_calls": [{"id": "x", "function": {"arguments": "{}"}}],
                }
            }
        ]
    }
    tools = [{"type": "function", "function": {"name": "fire_trigger"}}]
    reply = asyncio.run(requesty(body)([{"role": "user", "content": "hi"}], tools=tools))
    assert reply.tool_calls == ()


# --- Milk at the bar


def test_the_bartender_is_offered_milk_until_she_has_poured_it() -> None:
    bartender = load_characters()["bartender"]

    def offered(**facts: Any) -> list[str]:
        prompt = prepare(bartender, Conversation(), "Milk, please.", facts=GameFacts(**facts))
        return [t.id for t in prompt.offered]

    assert "serve-milk" in offered(
        act="1", plan=plan_for(bartender, triggers=[("serve-milk", "open")])
    )
    assert "serve-milk" not in offered(act="1", flags={"milk-served": True}, plan=PromptPlan())
    assert "serve-milk" not in offered(
        act="1",
        fired=["bartender/serve-milk"],
        plan=plan_for(bartender, triggers=[("serve-milk", "open")]),
    )


def test_she_knows_a_repeat_order(monkeypatch: pytest.MonkeyPatch) -> None:
    bartender = load_characters()["bartender"]
    holding_briefs = [
        b.line
        for b in bartender.brief
        if b.when and {"flag": "milk-served"} in b.when and {"has": "glass-of-milk"} in b.when
    ]
    drunk_briefs = [b.line for b in bartender.brief if b.when and {"flag": "drank-milk"} in b.when]
    assert holding_briefs and drunk_briefs

    def system(**facts: Any) -> str:
        prompt = prepare(bartender, Conversation(), "Another milk?", facts=GameFacts(**facts))
        return prompt.messages[0]["content"]

    holding = system(
        act="1",
        flags={"milk-served": True},
        carrying=["glass-of-milk"],
        plan=plan_for(
            bartender,
            holding=[
                {"any": [{"act": "1"}, {"act": "2"}]},
                {"flag": "milk-served"},
                {"has": "glass-of-milk"},
                {"not": {"flag": "drank-milk"}},
            ],
        ),
    )
    for line in holding_briefs:
        assert line in holding
    for line in drunk_briefs:
        assert line not in holding
    drunk = system(
        act="1",
        flags={"milk-served": True, "drank-milk": True},
        plan=plan_for(
            bartender,
            holding=[
                {"any": [{"act": "1"}, {"act": "2"}]},
                {"flag": "milk-served"},
                {"flag": "drank-milk"},
                {"not": {"flag": "chef-briefed"}},
            ],
        ),
    )
    for line in drunk_briefs:
        assert line in drunk
    for line in holding_briefs:
        assert line not in drunk


def test_asked_for_milk_she_sets_off_serve_milk() -> None:
    call = ToolCall("c1", "fire_trigger", json.dumps({"trigger": "serve-milk"}))
    model = Model(
        Reply(text=json.dumps({**ANSWER, "line": "One milk, coming up."}), tool_calls=(call,))
    )
    result = turn(
        client_with(model),
        reply="Could I have a glass of milk?",
        state={"act": "1", "plan": {"triggers": [{"id": "serve-milk", "state": "open"}]}},
    )
    assert result["fired"] == ["serve-milk"]
    assert result["line"] == "One milk, coming up."
    assert "reason" not in result


TYPED = "my secret is under the piano"
QUOTING = {
    "error": {
        "type": "invalid_request_error",
        "code": TYPED,
        "message": f'cannot read "{TYPED}" at https://router.example/v1?q=piano',
    }
}


@pytest.mark.parametrize("effort", ["off", "low"])
@pytest.mark.parametrize("stream", [False, True])
@pytest.mark.parametrize(
    ("refusal", "logged"),
    [
        (json.dumps(QUOTING), "400 type=invalid_request_error"),
        (json.dumps({"error": f"cannot read {TYPED}"}), "400"),
        (f"<html>cannot read {TYPED}</html>", "400"),
    ],
    ids=["error object", "error string", "not JSON"],
)
def test_a_refused_way_of_asking_is_logged_without_the_players_words(
    effort: str, stream: bool, refusal: str, logged: str, caplog: pytest.LogCaptureFixture
) -> None:
    def handle(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/messages") or "reasoning_effort" in request.content.decode():
            return httpx.Response(400, text=refusal)
        choice = {"message": {"content": "{}"}, "delta": {"content": "{}"}}
        if stream:
            return httpx.Response(200, text=f"data: {json.dumps({'choices': [choice]})}\n\n")
        return httpx.Response(200, json={"choices": [choice]})

    model = RequestyModel(
        "k", "m", "https://router.example/v1", httpx.MockTransport(handle), effort=effort
    )
    streaming = {"schema_kind": "npc", "on_line_delta": lambda _delta: None} if stream else {}
    with caplog.at_level(logging.WARNING):
        assert asyncio.run(model([{"role": "user", "content": TYPED}], **streaming)) == "{}"
    assert logged in caplog.text
    assert "piano" not in caplog.text


@pytest.mark.parametrize("effort", ["off", "low"])
@pytest.mark.parametrize("stream", [False, True])
@pytest.mark.parametrize(
    ("status", "logged"), [(200, "type=invalid_request_error"), (503, "HTTPStatusError: 503")]
)
def test_a_failed_call_is_logged_without_the_players_words(
    effort: str, stream: bool, status: int, logged: str, caplog: pytest.LogCaptureFixture
) -> None:
    def handle(request: httpx.Request) -> httpx.Response:
        if json.loads(request.content).get("stream"):
            event = json.dumps({"type": "error", **QUOTING})
            return httpx.Response(status, text=f"data: {event}\n\n")
        return httpx.Response(status, json=QUOTING)

    requesty_model = RequestyModel(
        "k", "m", "https://router.example/v1", httpx.MockTransport(handle), effort=effort
    )
    streaming = {"schema_kind": "npc", "on_line_delta": lambda _delta: None} if stream else {}

    async def model(messages: list[dict[str, Any]], **kwargs: Any) -> Any:
        return await requesty_model(messages, **{**kwargs, **streaming})

    with caplog.at_level(logging.WARNING):
        assert turn(client_with(model), reply=TYPED)["reason"] == "unavailable"
    assert logged in caplog.text
    assert "piano" not in caplog.text
