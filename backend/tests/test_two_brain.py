"""Tests for two-brain NPC/Cat isolation, opening-turn fast path, and Call 2 model routing."""

from __future__ import annotations

import asyncio
import json
from dataclasses import replace
from typing import Any

import httpx
import pytest
from accounts import settings, signed_in
from fastapi.testclient import TestClient
from plans import plan_for

from punland_api import config
from punland_api.app import create_app
from punland_api.characters import load_characters
from punland_api.conversation import (
    Answer,
    Conversation,
    build_cat_options_messages,
    conclude,
    prepare,
)
from punland_api.facts import GameFacts, LatestSong, PromptPlan, Story
from punland_api.model import RequestyModel, _LineDeltaExtractor
from punland_api.turn import AFTER_FIRING, answer_turn


class SplitMockModel:
    """Two-brain-aware test double recording every call and its `schema_kind`."""

    supports_schema_kind = True
    checks_trigger_fidelity = True

    def __init__(self, responses: list[str | Exception]) -> None:
        self._responses = list(responses)
        self.calls: list[dict[str, Any]] = []

    async def __call__(
        self,
        messages: list[dict[str, Any]],
        *,
        tools: list[dict[str, Any]] | None = None,
        tool_choice: str = "auto",
        max_tokens: int | None = None,
        schema_kind: str = "full",
    ) -> str:
        self.calls.append(
            {
                "messages": messages,
                "tools": tools,
                "tool_choice": tool_choice,
                "max_tokens": max_tokens,
                "schema_kind": schema_kind,
            }
        )
        nxt = self._responses.pop(0)
        if isinstance(nxt, Exception):
            raise nxt
        return nxt


def test_cat_brain_never_sees_npc_sheet_knows_or_unspoken_names() -> None:
    chars = load_characters()

    # Bartender opening: private sheet ("Wall of Fame") and secret name ("Nina") must never appear.
    bartender = chars["bartender"]
    facts = GameFacts(
        act="1",
        carrying=["broken-guitar"],
        story=Story(active=["Talk to the Three Crows"], carrying=["Broken guitar"]),
    )
    prompt = prepare(bartender, Conversation(), None, frozenset(["broken-guitar"]), facts)
    cat_msgs = build_cat_options_messages(prompt, npc_line="", fired_ids=())
    joined = "\n".join(str(m["content"]) for m in cat_msgs)
    assert "Wall of Fame" not in joined
    assert bartender.name not in joined
    assert "the bartender (you do NOT know their name yet)" in joined
    assert all(m["role"] != "assistant" for m in cat_msgs)

    # Sheryl Caw mid-chat before rules explained: other crows must never leak into Cat Brain.
    sheryl = chars["sheryl-caw"]
    sheryl_facts = GameFacts(
        act="1",
        carrying=["guitar"],
        flags={"talked-sheryl-caw": True},
        fired=["sheryl-caw/saw-broken-guitar"],
        spent=["sheryl-caw/saw-broken-guitar"],
        pending=["sheryl-caw/saw-working-guitar"],
        story=Story(active=["Convince Sheryl Caw"], carrying=["Guitar"]),
    )
    sheryl_prompt = prepare(
        sheryl,
        Conversation(),
        "I fixed my guitar! Can I play your stage now?",
        frozenset(["guitar"]),
        sheryl_facts,
    )
    sheryl_cat = build_cat_options_messages(
        sheryl_prompt,
        npc_line="Fixed, you say? Show me that guitar, darling.",
        fired_ids=(),
    )
    sheryl_text = "\n".join(str(m["content"]) for m in sheryl_cat)
    assert chars["second-crow"].name not in sheryl_text
    assert chars["third-crow"].name not in sheryl_text
    assert all(m["role"] != "assistant" for m in sheryl_cat)
    assert "You (the cat): I fixed my guitar! Can I play your stage now?" in sheryl_text


def test_npc_brain_never_sees_cat_private_goals_or_unrelated_inventory() -> None:
    chars = load_characters()
    bartender = chars["bartender"]
    facts = GameFacts(
        act="1",
        carrying=["broken-guitar", "secret-egg"],
        story=Story(
            active=["Find a secret backstage pass"],
            reached=["Stole the cop's keys"],
            carrying=["Broken guitar", "Secret egg"],
        ),
        latest_song=LatestSong(
            lines=["Midnight on Gutter Lane", "Chasing every stray chord"],
            about=["Gutter Lane"],
            score=4,
        ),
    )
    prompt = prepare(
        bartender,
        Conversation(),
        "Evening! Nice pub.",
        frozenset(["broken-guitar", "secret-egg"]),
        facts,
    )
    assert prompt.npc_messages is not None
    npc_system = prompt.npc_messages[0]["content"]
    assert "Find a secret backstage pass" not in npc_system
    assert "Stole the cop's keys" not in npc_system
    assert "Secret egg" not in npc_system
    assert "Midnight on Gutter Lane" not in npc_system
    assert "The cat carries:" not in npc_system


def test_npc_brain_surfaces_only_active_trigger_item_note() -> None:
    chars = load_characters()
    sheryl = chars["sheryl-caw"]
    facts = GameFacts(
        act="1",
        carrying=["guitar", "map"],
        flags={"crows-explained": True},
        fired=["sheryl-caw/saw-broken-guitar"],
        spent=["sheryl-caw/saw-broken-guitar"],
        pending=["sheryl-caw/saw-working-guitar"],
        story=Story(active=["Convince Sheryl Caw"], carrying=["Guitar", "Map"]),
        plan=plan_for(sheryl, triggers=[("saw-working-guitar", "open")]),
    )
    prompt = prepare(
        sheryl,
        Conversation(),
        "Here, inspect my guitar closely.",
        frozenset(["guitar", "map"]),
        facts,
    )
    assert prompt.npc_messages is not None
    npc_system = prompt.npc_messages[0]["content"]
    assert "the cat really does have Guitar right now" in npc_system
    assert "Map" not in npc_system


def test_opening_turn_skips_npc_call_and_runs_cat_brain_only() -> None:
    chars = load_characters()
    prompt = prepare(
        chars["bartender"],
        Conversation(),
        None,
        frozenset(["broken-guitar"]),
        GameFacts(
            act="1",
            carrying=["broken-guitar"],
            story=Story(active=["Talk to the Three Crows"], carrying=["Broken guitar"]),
        ),
    )
    model = SplitMockModel(
        [
            json.dumps(
                {
                    "option_check": "opening",
                    "options": [
                        {"text": "Where can I find the Three Crows?", "kind": "talk"},
                        {"text": "Is this pub busy at night?", "kind": "talk"},
                        {"text": "Hello there.", "kind": "talk"},
                    ],
                }
            )
        ]
    )
    metrics: dict[str, Any] = {}
    answer, fired, choices, reason = asyncio.run(
        answer_turn(model, prompt, opening=True, character="bartender", metrics=metrics)
    )
    assert reason is None
    assert fired == ()
    assert choices is None
    assert answer is not None
    assert answer.line == ""
    assert len(answer.options) == 3
    assert len(model.calls) == 1
    assert model.calls[0]["schema_kind"] == "cat_options"
    assert metrics["npc_seconds"] == 0.0


def test_non_opening_turn_runs_npc_then_cat_and_preserves_line_on_cat_failure() -> None:
    chars = load_characters()
    prompt = prepare(
        chars["bartender"],
        Conversation(),
        "Evening!",
        frozenset(["broken-guitar"]),
        GameFacts(
            act="1",
            carrying=["broken-guitar"],
            story=Story(active=["Talk to the Three Crows"], carrying=["Broken guitar"]),
        ),
    )
    # Happy path: Call 1 (npc) -> Call 2 (cat_options)
    model = SplitMockModel(
        [
            json.dumps({"triggers": [], "line": "Evening, kid.", "mood": "neutral"}),
            json.dumps(
                {
                    "option_check": "greeted",
                    "options": [
                        {"text": "Can you point me to the Three Crows?", "kind": "talk"},
                        {"text": "What's your name?", "kind": "name"},
                        {"text": "See you later.", "kind": "leave"},
                    ],
                }
            ),
        ]
    )
    metrics: dict[str, Any] = {}
    answer, _, _, reason = asyncio.run(
        answer_turn(model, prompt, opening=False, character="bartender", metrics=metrics)
    )
    assert reason is None
    assert answer is not None
    assert answer.line == "Evening, kid."
    assert answer.options[0] == "Can you point me to the Three Crows?"
    assert [c["schema_kind"] for c in model.calls] == ["npc", "cat_options"]
    assert metrics["npc_seconds"] >= 0.0

    # Cat Brain failure preserves NPC line with AFTER_FIRING fallback options.
    flaky = SplitMockModel(
        [
            json.dumps({"triggers": [], "line": "Evening, kid.", "mood": "neutral"}),
            RuntimeError("temporary Cat Brain error"),
        ]
    )
    answer2, _, _, reason2 = asyncio.run(
        answer_turn(flaky, prompt, opening=False, character="bartender")
    )
    assert reason2 is None
    assert answer2 is not None
    assert answer2.line == "Evening, kid."
    assert answer2.options == AFTER_FIRING


def test_requesty_model_routes_cat_options_to_secondary_model() -> None:
    seen: list[tuple[str, dict[str, Any]]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode())
        seen.append((request.url.path, body))
        if request.url.path.endswith("/messages"):
            return httpx.Response(
                200,
                json={
                    "content": [
                        {
                            "type": "text",
                            "text": json.dumps({"line": "Evening, kid.", "mood": "neutral"}),
                        }
                    ]
                },
            )
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "content": json.dumps(
                                {
                                    "option_check": "greeted",
                                    "options": [
                                        {"text": "Opt 1", "kind": "talk"},
                                        {"text": "Opt 2", "kind": "talk"},
                                        {"text": "Bye.", "kind": "leave"},
                                    ],
                                }
                            )
                        }
                    }
                ]
            },
        )

    async def _run() -> tuple[Any, Any]:
        model = RequestyModel(
            api_key="test-key",
            model="anthropic/claude-haiku-5-5",
            cat_options_model="xai/grok-4-1-fast-non-reasoning",
            transport=httpx.MockTransport(handler),
            effort="off",
        )
        npc_raw = await model([{"role": "user", "content": "Hi"}], schema_kind="npc")
        cat_raw = await model([{"role": "user", "content": "Options"}], schema_kind="cat_options")
        return npc_raw, cat_raw

    npc_raw, cat_raw = asyncio.run(_run())
    assert "Evening, kid." in str(npc_raw)
    assert "Opt 1" in str(cat_raw)
    assert seen[0][0].endswith("/messages")
    assert seen[0][1]["model"] == "anthropic/claude-haiku-5-5"
    assert "options" not in seen[0][1]["output_config"]["format"]["schema"]["properties"]
    assert seen[1][0].endswith("/chat/completions")
    assert seen[1][1]["model"] == "xai/grok-4-1-fast-non-reasoning"
    assert "reasoning_effort" not in seen[1][1]
    assert seen[1][1]["requesty"] == {"auto_cache": True}


def test_cat_options_model_env_override(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("PUNLAND_CAT_OPTIONS_MODEL", raising=False)
    assert config.cat_options_model_from_env() == config.DEFAULT_CAT_OPTIONS_MODEL
    monkeypatch.setenv("PUNLAND_CAT_OPTIONS_MODEL", "same")
    assert config.cat_options_model_from_env() is None
    monkeypatch.setenv("PUNLAND_CAT_OPTIONS_MODEL", "google/gemini-3.5-flash-lite")
    assert config.cat_options_model_from_env() == "google/gemini-3.5-flash-lite"


def _parse_sse(raw: str) -> list[tuple[str, dict[str, Any]]]:
    events: list[tuple[str, dict[str, Any]]] = []
    for frame in raw.strip().split("\n\n"):
        if not frame.strip():
            continue
        event_name = "message"
        data_lines: list[str] = []
        for line in frame.splitlines():
            if line.startswith("event:"):
                event_name = line[6:].strip()
            elif line.startswith("data:"):
                data_lines.append(line[5:].strip())
        events.append((event_name, json.loads("\n".join(data_lines))))
    return events


def test_dialogue_turn_sse_streams_line_before_options() -> None:
    model = SplitMockModel(
        [
            json.dumps(
                {
                    "triggers": [],
                    "line": "Evening, kid. What brings you in?",
                    "mood": "curious",
                    "gesture": "nod",
                }
            ),
            json.dumps(
                {
                    "option_check": "greeted",
                    "options": [
                        {"text": "Where can I find the Three Crows?", "kind": "talk"},
                        {"text": "Nice pub.", "kind": "talk"},
                        {"text": "Bye.", "kind": "leave"},
                    ],
                }
            ),
        ]
    )
    client = TestClient(create_app(settings(), model=model, rules=[]))
    headers = {**signed_in("11111111-1111-1111-1111-111111111111"), "Accept": "text/event-stream"}
    res = client.post(
        "/dialogue/turn",
        headers=headers,
        json={
            "character": "bartender",
            "reply": "Evening!",
            "carrying": ["broken-guitar"],
            "state": {"carrying": ["broken-guitar"], "plan": {}},
        },
    )
    assert res.status_code == 200
    assert res.headers["content-type"].startswith("text/event-stream")
    assert res.headers["x-accel-buffering"] == "no"
    events = _parse_sse(res.text)
    assert [name for name, _ in events] == ["line", "done"]
    assert events[0][1] == {
        "line": "Evening, kid. What brings you in?",
        "mood": "curious",
        "gesture": "nod",
    }
    done_payload = events[1][1]
    assert done_payload["line"] == "Evening, kid. What brings you in?"
    assert done_payload["mood"] == "curious"
    assert done_payload["gesture"] == "nod"
    assert [o["text"] for o in done_payload["options"]] == [
        "Where can I find the Three Crows?",
        "Nice pub.",
        "Bye.",
    ]
    assert done_payload["ended"] is False


def test_dialogue_turn_sse_opening_emits_only_done() -> None:
    model = SplitMockModel(
        [
            json.dumps(
                {
                    "option_check": "opening",
                    "options": [
                        {"text": "Where do the musicians play?", "kind": "talk"},
                        {"text": "Is this pub busy?", "kind": "talk"},
                        {"text": "Hello.", "kind": "talk"},
                    ],
                }
            )
        ]
    )
    client = TestClient(create_app(settings(), model=model, rules=[]))
    headers = {**signed_in("22222222-2222-2222-2222-222222222222"), "Accept": "text/event-stream"}
    res = client.post(
        "/dialogue/turn",
        headers=headers,
        json={
            "character": "bartender",
            "reply": None,
            "carrying": ["broken-guitar"],
            "state": {"carrying": ["broken-guitar"], "plan": {}},
        },
    )
    assert res.status_code == 200
    events = _parse_sse(res.text)
    assert [name for name, _ in events] == ["done"]
    assert events[0][1]["line"] == ""
    assert len(events[0][1]["options"]) == 3
    assert len(model.calls) == 1
    assert model.calls[0]["schema_kind"] == "cat_options"


def test_line_delta_extractor_handles_chunks_escapes_and_triggers() -> None:
    # Plain JSON split char-by-char: escaped quotes, em-dash unicode, and emoji surrogate pair.
    raw = r'{"line": "Hello \"kid\"\u2014try\nthis \ud83c\udfb8!", "mood": "curious"}'
    ext = _LineDeltaExtractor()
    parts = [ext.feed(ch) for ch in raw]
    assert "".join(parts) == 'Hello "kid"\u2014try\nthis \U0001f3b8!'

    # Empty triggers array allows streaming "line" right after.
    ext2 = _LineDeltaExtractor()
    chunks = ['{"triggers": [],', ' "line": "Evening, ', 'kid.", "mood": "neutral"}']
    assert "".join(ext2.feed(c) for c in chunks) == "Evening, kid."

    # Non-empty triggers aborts immediately so trigger-fidelity validation runs before showing text.
    ext3 = _LineDeltaExtractor()
    trig_chunks = ['{"triggers": [{"id": "give-key"}],', ' "line": "Here is the key."}']
    assert "".join(ext3.feed(c) for c in trig_chunks) == ""
    assert ext3.aborted is True


def test_requesty_model_streams_npc_line_deltas() -> None:
    frames = [
        (
            "content_block_start",
            {
                "type": "content_block_start",
                "index": 0,
                "content_block": {"type": "text", "text": ""},
            },
        ),
        (
            "content_block_delta",
            {
                "type": "content_block_delta",
                "index": 0,
                "delta": {"type": "text_delta", "text": '{"triggers": [], "line": "Evening, '},
            },
        ),
        (
            "content_block_delta",
            {
                "type": "content_block_delta",
                "index": 0,
                "delta": {"type": "text_delta", "text": 'kid!", "mood": "curious"}'},
            },
        ),
        ("message_delta", {"type": "message_delta", "delta": {"stop_reason": "end_turn"}}),
        ("message_stop", {"type": "message_stop"}),
    ]
    anthropic_sse = "".join(f"event: {ev}\ndata: {json.dumps(data)}\n\n" for ev, data in frames)
    seen_stream: list[bool] = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode())
        seen_stream.append(bool(body.get("stream")))
        return httpx.Response(
            200,
            headers={"content-type": "text/event-stream; charset=utf-8"},
            content=anthropic_sse.encode("utf-8"),
        )

    deltas: list[str] = []

    async def _run() -> Any:
        model = RequestyModel(
            api_key="test-key",
            model="anthropic/claude-haiku-5-5",
            transport=httpx.MockTransport(handler),
            effort="off",
        )
        return await model(
            [{"role": "user", "content": "Hi"}],
            schema_kind="npc",
            on_line_delta=deltas.append,
        )

    full = asyncio.run(_run())
    assert seen_stream == [True]
    assert deltas == ["Evening, ", "kid!"]
    assert json.loads(str(full))["line"] == "Evening, kid!"


def test_requesty_model_streams_chat_completions_npc_deltas_for_mistral() -> None:
    chunks = [
        {"choices": [{"delta": {"content": '{"triggers": [], "line": "Evening, '}}]},
        {"choices": [{"delta": {"content": 'kid!", "mood": "curious"}'}, "finish_reason": "stop"}]},
    ]
    sse = "".join(f"data: {json.dumps(c)}\n\n" for c in chunks) + "data: [DONE]\n\n"
    seen_bodies: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path.endswith("/chat/completions")
        seen_bodies.append(json.loads(request.content.decode()))
        return httpx.Response(
            200,
            headers={"content-type": "text/event-stream; charset=utf-8"},
            content=sse.encode("utf-8"),
        )

    deltas: list[str] = []

    async def _run() -> Any:
        model = RequestyModel(
            api_key="test-key",
            model="mistral/mistral-medium-latest",
            transport=httpx.MockTransport(handler),
            effort="off",
        )
        return await model(
            [{"role": "user", "content": "Hi"}],
            schema_kind="npc",
            on_line_delta=deltas.append,
        )

    full = asyncio.run(_run())
    assert len(seen_bodies) == 1
    assert seen_bodies[0].get("stream") is True
    assert "reasoning_effort" not in seen_bodies[0]
    assert deltas == ["Evening, ", "kid!"]
    assert json.loads(str(full))["line"] == "Evening, kid!"


def test_requesty_model_chat_completions_stream_aborts_deltas_on_tool_call() -> None:
    chunks = [
        {
            "choices": [
                {
                    "delta": {
                        "tool_calls": [
                            {
                                "index": 0,
                                "id": "call_1",
                                "function": {"name": "fire_trigger", "arguments": '{"trigger":'},
                            }
                        ]
                    }
                }
            ]
        },
        {
            "choices": [
                {
                    "delta": {
                        "tool_calls": [{"index": 0, "function": {"arguments": ' "give-key"}'}}]
                    },
                    "finish_reason": "tool_calls",
                }
            ]
        },
    ]
    sse = "".join(f"data: {json.dumps(c)}\n\n" for c in chunks) + "data: [DONE]\n\n"

    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            headers={"content-type": "text/event-stream; charset=utf-8"},
            content=sse.encode("utf-8"),
        )

    deltas: list[str] = []

    async def _run() -> Any:
        model = RequestyModel(
            api_key="test-key",
            model="mistral/mistral-medium-latest",
            transport=httpx.MockTransport(handler),
            effort="off",
        )
        return await model(
            [{"role": "user", "content": "Key please"}],
            tools=[{"type": "function", "function": {"name": "fire_trigger"}}],
            schema_kind="npc",
            on_line_delta=deltas.append,
        )

    reply = asyncio.run(_run())
    assert deltas == []
    assert len(reply.tool_calls) == 1
    assert reply.tool_calls[0].id == "call_1"
    assert reply.tool_calls[0].name == "fire_trigger"
    assert json.loads(reply.tool_calls[0].arguments) == {"trigger": "give-key"}


def test_dialogue_turn_sse_emits_delta_then_line_then_done() -> None:
    class StreamingMockModel(SplitMockModel):
        supports_line_streaming: bool = True

        async def __call__(
            self,
            messages: list[dict[str, Any]],
            tools: list[dict[str, Any]] | None = None,
            tool_choice: str = "auto",
            *,
            schema_kind: str = "full",
            on_line_delta: Any = None,
        ) -> Any:
            if schema_kind == "npc" and on_line_delta is not None:
                on_line_delta("Evening, ")
                on_line_delta("kid.")
            return await super().__call__(
                messages, tools=tools, tool_choice=tool_choice, schema_kind=schema_kind
            )

    model = StreamingMockModel(
        [
            json.dumps({"triggers": [], "line": "Evening, kid.", "mood": "curious"}),
            json.dumps(
                {
                    "option_check": "greeted",
                    "options": [
                        {"text": "Nice pub.", "kind": "talk"},
                        {"text": "Any news?", "kind": "talk"},
                        {"text": "Bye.", "kind": "leave"},
                    ],
                }
            ),
        ]
    )
    client = TestClient(create_app(settings(), model=model, rules=[]))
    headers = {**signed_in("33333333-3333-3333-3333-333333333333"), "Accept": "text/event-stream"}
    res = client.post(
        "/dialogue/turn",
        headers=headers,
        json={
            "character": "bartender",
            "reply": "Evening!",
            "carrying": ["broken-guitar"],
            "state": {"carrying": ["broken-guitar"], "plan": {}},
        },
    )
    assert res.status_code == 200
    events = _parse_sse(res.text)
    assert [name for name, _ in events] == ["delta", "delta", "line", "done"]
    assert [payload["text"] for name, payload in events if name == "delta"] == ["Evening, ", "kid."]
    assert events[2][1] == {"line": "Evening, kid.", "mood": "curious"}
    assert events[3][1]["line"] == "Evening, kid."


def test_edgar_keeps_own_objective_and_appearance_not_other_npcs_pub_chores() -> None:
    from punland_api.facts import Objective

    chars = load_characters()
    edgar = chars["second-crow"]
    assert edgar.appearance

    objs = [
        Objective(id="become-star", name="Become a star"),
        Objective(id="play-crows", name="Get a slot to play"),
        Objective(
            id="convince-edgar",
            name="Convince the gloomy crow",
            ask=f"How do I convince {edgar.name}?",
        ),
        Objective(id="wash-plates", name="Wash a plate to serve it on"),
    ]
    facts = GameFacts(
        act="1",
        carrying=["guitar"],
        flags={"crows-explained": True},
        goals=["arrival", "go-crows", "meet-crows", "convince-sheryl"],
        shown=[o.id for o in objs],
        talked=["second-crow"],
        met=["second-crow"],
        objectives=objs,
        helps=["become-star", "play-crows", "convince-edgar"],
        here=["convince-edgar", "wash-plates"],
        story=Story(
            active=[o.name for o in objs],
            at="Inside The Three Crows",
            carrying=["Guitar"],
        ),
    )

    # Prior visit where the cat already asked about convincing before leaving (not marked past).
    prior_visit = Conversation(
        history=(
            {"speaker": "cat", "text": "How do I convince you?"},
            {"speaker": "character", "text": "All three of us must agree."},
        )
    )
    opening_prompt = prepare(edgar, prior_visit, None, frozenset(["guitar"]), facts)
    assert opening_prompt.suggest == "How do I convince you?"
    cat_user = build_cat_options_messages(opening_prompt)[1]["content"]
    assert f"{edgar.name} ({edgar.appearance.lower()})" in cat_user
    assert "YOUR MAIN GOAL WITH THIS PERSON RIGHT NOW: Convince the gloomy crow" in cat_user
    assert "Priority question for Option 1" in cat_user
    assert '"How do I convince you?"' in cat_user

    # Mid-conversation after asking Edgar's goals: never fall through to Billy's wash-plates!
    mid_prompt = prepare(
        edgar,
        Conversation(
            history=(
                {"speaker": "cat", "text": "How do I convince you?"},
                {"speaker": "cat", "text": "How do I get a slot to play?"},
                {"speaker": "cat", "text": "How do I become a star?"},
            )
        ),
        "Anything else?",
        frozenset(["guitar"]),
        facts,
    )
    assert mid_prompt.suggest != "How do I wash a plate to serve it on?"


def test_meeting_someone_new_the_cat_introduces_himself_as_a_would_be_star() -> None:
    # Requirement: dialogue spec, "The cat introduces himself" (Alex 2026-12-14, a Monkey Island
    # homage): on a first meeting one opener is a fresh take on "Hi, I'm Paws Anka, and I want to
    # be a star!"; not with someone he has met, and not in his Felix disguise.
    elvis = load_characters()["elvis-parsley"]
    assert elvis.protagonist
    intro = f"Hi, I'm {elvis.protagonist}, and I want to be a star!"

    def opening(facts: GameFacts) -> tuple[str, str]:
        prompt = prepare(elvis, Conversation(), None, facts=facts)
        cat = build_cat_options_messages(prompt, npc_line="", fired_ids=())
        return prompt.messages[0]["content"], "\n".join(str(m["content"]) for m in cat)

    for text in opening(GameFacts(act="1")):
        assert intro in text
    for facts in (
        GameFacts(act="1", talked=["elvis-parsley"], met=["elvis-parsley"]),
        GameFacts(act="3", wearing=["incognito-glasses"]),
        # Nor as a newcomer once the whole town knows his face (blind run 2026-12-28).
        GameFacts(act="3"),
    ):
        for text in opening(facts):
            assert intro not in text


def test_crows_own_objectives_beat_common_knowledge_like_where_string() -> None:
    from punland_api.facts import Objective

    chars = load_characters()
    meet = Objective(
        id="meet-crows",
        name="Talk to the Three Crows",
        ask="How do I get a slot from the Three Crows?",
    )
    convince_edgar = Objective(
        id="convince-edgar",
        name="Convince the gloomy crow",
        ask=f"How do I convince {chars['second-crow'].name}?",
    )
    base_objs = [
        Objective(id="become-star", name="Become a star"),
        Objective(id="play-crows", name="Get a slot to play"),
    ]
    # First meeting with any crow while carrying broken-guitar and having `where-string` open:
    # common knowledge (`shop-strings`, own=False) must NOT beat the crow's own `meet-crows` goal.
    for crow_id in ("sheryl-caw", "second-crow", "third-crow"):
        crow = chars[crow_id]
        facts = GameFacts(
            act="1",
            carrying=["broken-guitar"],
            questions=["where-string"],
            objectives=[*base_objs, meet],
            helps=["become-star", "play-crows", "meet-crows"],
            story=Story(
                active=["Become a star", "Get a slot to play", "Talk to the Three Crows"],
                at="Inside The Three Crows",
                carrying=["Broken guitar"],
            ),
        )
        prompt = prepare(crow, Conversation(), None, frozenset(["broken-guitar"]), facts)
        assert prompt.suggest == "How do I get a slot from the Three Crows?"

    # After rules are explained, Edgar's own `convince-edgar` still beats `where-string`.
    facts_edgar = GameFacts(
        act="1",
        carrying=["broken-guitar"],
        flags={"crows-explained": True},
        questions=["where-string"],
        objectives=[*base_objs, convince_edgar],
        helps=["become-star", "play-crows", "convince-edgar"],
        story=Story(
            active=["Become a star", "Get a slot to play", "Convince the gloomy crow"],
            at="Inside The Three Crows",
            carrying=["Broken guitar"],
        ),
    )
    prompt_edgar = prepare(
        chars["second-crow"], Conversation(), None, frozenset(["broken-guitar"]), facts_edgar
    )
    assert prompt_edgar.suggest == "How do I convince you?"


def test_act4_bartender_scene_notes_secret_name_and_no_leave() -> None:
    from punland_api.characters import load_says
    from punland_api.conversation import Answer, OptionSpec, conclude
    from punland_api.facts import Objective

    chars = load_characters()
    bart = chars["bartender"]
    says = load_says()
    story = Story(
        at="The Three Crows (after closing)",
        active=["Sit with the bartender at closing time"],
        reached=["Clear your name", "Play the prime slot"],
        band=["Jimi Hen-dricks", "Bob Marrow"],
        bandName="The Alley Cats",
    )
    # Even if a preset omits `met` / `strangers`, Act 4 bartender is already known to Paws (so no
    # Act-1 star intro) while her real name "Nina" stays hidden until `told-her-name` fires.
    facts = GameFacts(
        act="4",
        stats={"bond": 5},
        flags={},
        objectives=[
            Objective(
                id="last-orders",
                name="Sit with the bartender at closing time",
                ask="How do I sit with the bartender at closing time?",
            )
        ],
        helps=["last-orders"],
        story=story,
        plan=plan_for(
            bart,
            holding=[
                {"act": "4"},
                {"stat": "bond", "atLeast": 4},
                {"not": {"flag": "encore-together"}},
            ],
            triggers=[("told-her-name", "open"), ("said-goodnight", "open")],
        ),
    )
    prompt = prepare(
        bart,
        Conversation(),
        None,
        frozenset(["map", "room-key"]),
        facts,
        says=says,
        stay=True,
        said="Chairs are up. Your milk's on the bar.",
    )
    assert prompt.met is True
    assert prompt.hide_name is True
    assert prompt.stay is True
    assert prompt.has_scene_notes is True

    cat_user = build_cat_options_messages(prompt)[1]["content"]
    assert bart.name not in cat_user
    assert "want to be a star" not in cat_user
    assert "SCENE DIRECTION FOR YOUR OPTIONS" in cat_user
    assert "Your relationship with this person:" in cat_user
    assert "Your story so far:" in cat_user
    assert "What you carry:" not in cat_user
    assert 'NEVER use kind:"leave"' in cat_user

    # Conclude strips `leave=True` on `stay=True` and never overwrites options with suggested ask.
    ans = Answer(
        line="",
        options=("What's your name?", "I've been meaning to tell you.", "Goodnight."),
        option_specs=(
            OptionSpec(kind="talk"),
            OptionSpec(kind="talk"),
            OptionSpec(kind="leave"),
        ),
    )
    _, turn_res = conclude(Conversation(), prompt, ans)
    assert all(not opt.leave for opt in turn_res.options)
    assert not any("sit with the bartender" in opt.text.lower() for opt in turn_res.options)

    # Immediately on the turn `told-her-name` fires, Cat Brain transitions to post-reveal options.
    cat_after = build_cat_options_messages(
        prompt,
        npc_line=f"Took you long enough, kid. It's {bart.name}.",
        fired_ids=("told-her-name",),
    )[1]["content"]
    assert f"She JUST told you her name is {bart.name}" in cat_after
    assert f"name '{bart.name}'" in cat_after


def test_act4_star_pidge_hilton_hides_carried_and_includes_story_context() -> None:
    from punland_api.characters import load_says
    from punland_api.conversation import Answer, OptionSpec, conclude

    chars = load_characters()
    pidge = chars["pidge-hilton"]
    says = load_says()
    story = Story(
        at="Penthouse flat",
        active=["Do the Punland Tonight interview with Pidge Hilton"],
        reached=["Become a star"],
        band=["Jimi Hen-dricks", "Bob Marrow"],
        bandName="The Alley Cats",
    )
    facts = GameFacts(
        act="4-star",
        flags={"encore-together": True},
        helps=["do-interview"],
        story=story,
        plan=plan_for(
            pidge,
            holding=[
                {"act": "4-star"},
                {"not": {"goal": "star-headline"}},
                {"flag": "encore-together"},
            ],
        ),
    )
    prompt = prepare(
        pidge,
        Conversation(),
        None,
        frozenset(["map", "room-key", "interview-notes"]),
        facts,
        says=says,
        stay=True,
        said="Welcome to Punland Tonight! Tell our viewers where it all began for you, darling.",
    )
    assert prompt.stay is True
    assert prompt.has_scene_notes is True

    cat_user = build_cat_options_messages(prompt)[1]["content"]
    assert "Literal Village with only a broken guitar" in cat_user
    assert "formed your band in Punland" in cat_user
    assert "What you carry:" not in cat_user
    assert 'Do NOT use kind:"show" on this turn.' in cat_user
    assert "SCENE DIRECTION FOR YOUR OPTIONS" in cat_user

    ans = Answer(
        line="",
        options=("I came from Literal Village.", "I won over the Three Crows.", "Goodbye."),
        option_specs=(OptionSpec(kind="talk"), OptionSpec(kind="talk"), OptionSpec(kind="leave")),
    )
    _, turn_res = conclude(Conversation(), prompt, ans)
    assert all(not opt.leave for opt in turn_res.options)
    assert all(opt.show is None for opt in turn_res.options)


def test_cat_brain_receives_world_facts_reached_goals_charts_and_past_summary() -> None:
    from punland_api.characters import load_says

    chars = load_characters()
    bob = chars["bob-marrow"]
    says = load_says()
    conv = Conversation(
        history=(
            {"speaker": "cat", "text": "Got any herbs?", "past": True},
            {"speaker": "character", "text": "Jam with me first, man.", "past": True},
        )
    )
    story = Story(
        at="High Street",
        active=["Climb the Punland Charts"],
        reached=["Play your first show", "Write a new song"],
        charts=["1. Bark Anthony", "2. The Alley Cats"],
        band=["Jimi Hen-dricks"],
        bandName="The Alley Cats",
    )
    facts = GameFacts(
        act="2",
        stats={"score": 300},
        flags={"new-song-fresh": True},
        known=["bob-grows-herbs", "gordon-has-cheese"],
        met=["bob-marrow"],
        story=story,
        plan=plan_for(
            bob,
            says=says,
            holding=[
                {"known": "bob-grows-herbs"},
                {"known": "gordon-has-cheese"},
                {"flag": "new-song-fresh"},
            ],
        ),
    )
    prompt = prepare(bob, conv, None, frozenset(["guitar"]), facts, says=says)
    cat_user = build_cat_options_messages(prompt)[1]["content"]

    from punland_api.conversation import _NPC_ONLY_SAYS_HINTS

    herbs_says = [s.text for s in says if s.when and {"known": "bob-grows-herbs"} in s.when]
    cheese_says = [s.text for s in says if s.when and {"known": "gordon-has-cheese"} in s.when]
    npc_only_says = [
        s.text
        for s in says
        if s.when
        and {"flag": "new-song-fresh"} in s.when
        and any(h in s.text.lower() for h in _NPC_ONLY_SAYS_HINTS)
    ]
    assert herbs_says and cheese_says
    for text in (*herbs_says, *cheese_says):
        assert text.removeprefix("The cat has found out: ") in cat_user
    assert "The cat has found out:" not in cat_user
    # NPC-only directive in `new-song-fresh` (`"If he asks one of them..."`) is excluded.
    assert npc_only_says
    for text in npc_only_says:
        assert text not in cat_user
    assert "needed again): Play your first show; Write a new song." in cat_user
    assert "Punland Charts right now: 1. Bark Anthony; 2. The Alley Cats." in cat_user
    assert "What you and this person talked about before:" in cat_user
    assert "Jam with me first" in cat_user


def test_evolving_attitude_and_memories_persist_and_feed_both_brains() -> None:
    from punland_api.conversation import MAX_MEMORIES, Answer, conclude, parse_npc_answer

    # Backward compatibility: old stored states without attitude/memories load cleanly.
    legacy = Conversation.from_state({"history": [{"speaker": "cat", "text": "Hi"}]})
    assert legacy.attitude is None
    assert legacy.memories == ()

    # Round-trip serialization caps at MAX_MEMORIES and keeps valid attitude.
    many = tuple(f"Memorable event number {i}." for i in range(MAX_MEMORIES + 3))
    stored = Conversation(attitude="impressed", memories=many).to_state()
    restored = Conversation.from_state(stored)
    assert restored.attitude == "impressed"
    assert len(restored.memories) == MAX_MEMORIES
    assert restored.memories[-1] == f"Memorable event number {MAX_MEMORIES + 2}."

    # Parse Call 1 JSON with attitude + remember.
    npc = parse_npc_answer(
        json.dumps(
            {
                "line": "Touch my scarf again and you're singing to an empty room.",
                "mood": "smug",
                "gesture": "headshake",
                "attitude": "annoyed",
                "remember": "Paws insulted my scarf.",
            }
        )
    )
    assert npc is not None
    assert npc.attitude == "annoyed"
    assert npc.remember == "Paws insulted my scarf."

    chars = load_characters()
    edgar = chars["second-crow"]
    facts = GameFacts(act="1", met=["second-crow"])
    p1 = prepare(edgar, Conversation(), "Your bow tie looks ridiculous.", facts=facts)
    ans1 = Answer(
        line=npc.line,
        options=("Sorry about the scarf.", "It's a bold look.", "Bye."),
        mood=npc.mood,
        gesture=npc.gesture,
        attitude=npc.attitude,
        remember=npc.remember,
    )
    conv1, out1 = conclude(Conversation(), p1, ans1)
    assert conv1.attitude == "annoyed"
    assert conv1.memories == ("Paws insulted my scarf.",)
    assert out1.attitude == "annoyed"
    assert out1.attitude_changed is True

    # Return visit: opening returns remembered attitude and feeds attitude & memory to Cat Brain.
    p_open = prepare(edgar, conv1, None, facts=facts)
    cat_open = build_cat_options_messages(p_open)[1]["content"]
    assert "How they seem to feel about you right now: annoyed" in cat_open
    assert "Paws insulted my scarf." in cat_open
    _, out_open = conclude(conv1, p_open, Answer(line="", options=("Sorry!", "Hi.", "Bye.")))
    assert out_open.attitude == "annoyed"
    assert out_open.attitude_changed is False

    # Next spoken turn: Call 1 NPC Brain sees stored attitude and remembered moment.
    p2 = prepare(edgar, conv1, "Hey, I'm really sorry about your bow tie.", facts=facts)
    assert p2.npc_messages is not None
    npc_sys = p2.npc_messages[0]["content"]
    assert "YOUR MEMORY & ATTITUDE TOWARD THE CAT" in npc_sys
    assert "Your current attitude toward the cat from earlier chats: annoyed" in npc_sys
    assert "Paws insulted my scarf." in npc_sys

    # SSE endpoint emits attitude + attitude_changed on both `event: line` and `event: done`.
    model = SplitMockModel(
        [
            json.dumps(
                {
                    "triggers": [],
                    "line": "Well... that's decent of you, kid.",
                    "mood": "curious",
                    "gesture": "nod",
                    "attitude": "warm",
                    "remember": "Paws apologized sincerely for teasing my scarf.",
                }
            ),
            json.dumps(
                {
                    "option_check": "accepted apology",
                    "options": [
                        {"text": "Glad we're cool.", "kind": "talk"},
                        {"text": "Can I play here?", "kind": "talk"},
                        {"text": "See you around.", "kind": "leave"},
                    ],
                }
            ),
        ]
    )
    client = TestClient(create_app(settings(), model=model, rules=[]))
    headers = {**signed_in("44444444-4444-4444-4444-444444444444"), "Accept": "text/event-stream"}
    res = client.post(
        "/dialogue/turn",
        headers=headers,
        json={
            "character": "second-crow",
            "reply": "Sorry about earlier.",
            "carrying": [],
            "state": {"plan": {}},
        },
    )
    assert res.status_code == 200
    events = _parse_sse(res.text)
    line_ev = next(payload for name, payload in events if name == "line")
    done_ev = next(payload for name, payload in events if name == "done")
    assert line_ev["attitude"] == "warm"
    assert line_ev["attitude_changed"] is True
    assert done_ev["attitude"] == "warm"
    assert done_ev["attitude_changed"] is True


def test_memory_sanitization_blocks_secret_name_leak() -> None:
    from punland_api.conversation import Answer, conclude

    chars = load_characters()
    bart = chars["bartender"]
    facts = GameFacts(act="1", strangers=["bartender"])
    p = prepare(bart, Conversation(), "What's your name?", facts=facts)
    assert p.hide_name is True
    ans = Answer(
        line="Nice try, kid — buy a milk first.",
        options=("Fair enough.", "One milk please.", "See ya."),
        mood="smug",
        attitude="warm",
        remember=f"The cat tried to guess my secret name {bart.name}.",
    )
    conv_after, out = conclude(Conversation(), p, ans)
    assert conv_after.attitude == "warm"
    assert conv_after.memories == ()
    assert out.attitude == "warm"


def _edgar_with_the_song(**kwargs: Any) -> Any:
    edgar = load_characters()["second-crow"]
    facts = GameFacts(
        act="1",
        carrying=["map", "master-song"],
        goals=["meet-crows"],
        shown=["own-song"],
        flags={"crows-explained": True},
        fired=["second-crow/heard-own-song"] if kwargs.get("fired") else [],
        story=Story(
            active=["Bring Edgar Allan Caw an original song"],
            carrying=["Map", "The Song Master's song"],
        ),
        plan=PromptPlan()
        if kwargs.get("fired")
        else plan_for(edgar, triggers=[("heard-own-song", "open")]),
    )
    return prepare(
        edgar,
        Conversation(),
        None,
        frozenset(facts.carrying),
        facts,
        **kwargs,
    )


def test_a_carried_item_the_character_takes_is_always_on_offer_to_show() -> None:
    # Requirement: Options that leave or show. The sheets don't say which item a trigger takes:
    # content/characters.json does (blind run 2026-12-28: Edgar was never offered the song).
    assert _edgar_with_the_song().shows == ("The Song Master's song",)


def test_a_line_that_refuses_what_the_game_has_just_done_is_put_right() -> None:
    # Requirement: Triggers fire once and for all: what the character says agrees with it.
    heard_line = next(
        t.line for t in load_characters()["second-crow"].triggers if t.id == "heard-own-song"
    )
    assert heard_line
    refusal = "That's his quill, not yours. Nevermore."
    faithful = f"Fine — {heard_line}"
    options = json.dumps({"option_check": "", "options": [{"text": "Bye.", "kind": "leave"}]})
    said = {}
    for line in (refusal, faithful):
        model = SplitMockModel([json.dumps({"triggers": [], "line": line}), options])
        prompt = _edgar_with_the_song(showing="The Song Master's song", fired="heard-own-song")
        answer, _, _, _ = asyncio.run(
            answer_turn(model, prompt, opening=False, character="second-crow")
        )
        assert answer is not None
        said[line] = answer.line
    assert list(said.values()) == [heard_line, faithful]


def test_an_option_that_is_the_characters_own_line_is_left_out() -> None:
    # Requirement: the replies are the cat's (blind run 2026-12-28: the cop's own "Grab a map").
    line = "Grab a map from the stand, and I'll show you on it."
    prompt = _edgar_with_the_song()
    _, outcome = conclude(
        Conversation(),
        replace(prompt, reply="Where is it?", shows=(), suggest=None),
        Answer(line=line, options=(line, "How long is the walk?", "Thanks. (leave)")),
    )
    assert [o.text for o in outcome.options] == ["How long is the walk?", "Thanks."]


def test_holding_an_item_up_does_not_put_the_question_just_asked_again() -> None:
    # Requirement: no question comes back once asked in a chat (blind run 2026-12-28: Russell Caw).
    russell = load_characters()["third-crow"]
    facts = GameFacts(
        act="1",
        carrying=["gutter-lane-key"],
        shown=["lives-here"],
        flags={"crows-explained": True},
        story=Story(active=["Prove to Russell Caw I live here"], carrying=["Key to Gutter Lane"]),
    )
    asked = Conversation(
        history=(
            {"speaker": "cat", "text": "How do I prove to you I live here?"},
            {"speaker": "character", "text": "Find a Punlander who'll vouch for you."},
        )
    )
    shown = prepare(russell, asked, None, facts=facts, showing="Key to Gutter Lane")
    assert shown.suggest is None or "prove to you" not in shown.suggest


def test_act_2_options_leave_the_errands_before_the_show_alone() -> None:
    # Blind run 2026-12-28: in Act 2 the cat asked a stranger where to find cheese, for song
    # lessons and where the Song Master lives, all of them done before his first show.
    bunny = load_characters()["bunny-taylor"]
    prompt = prepare(bunny, Conversation(), None, facts=GameFacts(act="2"))
    cat = build_cat_options_messages(prompt, npc_line="", fired_ids=())
    text = "\n".join(str(m["content"]) for m in cat)
    assert "never ask about them again: a guitar string, herbs" in text
