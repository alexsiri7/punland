"""Dialogue spec: up to 3 fires per reply (#536), deals in play (#546), and choice deals (#552)."""

import json
from typing import Any

import httpx
import pytest
from accounts import settings, signed_in
from fastapi.testclient import TestClient

from punland_api import app as app_module
from punland_api.annie import AnnieSheets
from punland_api.app import create_app
from punland_api.bundles import BundleSheets
from punland_api.characters import Character, Deal, attach_deals, character_from, deals_from_content
from punland_api.conversation import Conversation, conclude, fire_tool, prepare, scripted
from punland_api.eligibility import offered_triggers
from punland_api.facts import DealFact, GameFacts, PromptPlan, condition_id
from punland_api.model import Reply, ToolCall

PLAYER = signed_in("6f1c0e2a-4b7d-4c1e-9a53-2d8e7f0b1c94")

RUSSELL = character_from(
    {
        "name": "Russell Caw",
        "sheet": "You are Russell Caw, the third crow.",
        "canned": "Prove you live here.",
        "player_objective": "win Russell's yes",
        "triggers": [
            {
                "id": "explained-rules",
                "condition": "you told the cat all three crows must agree",
                "line": "All three of us must say yes.",
            },
            {
                "id": "asked-for-proof",
                "condition": "you asked the cat for proof he lives here",
                "line": "Prove you're one of us.",
            },
            {
                "id": "extra-three",
                "condition": "third trigger",
                "line": "Third.",
            },
            {
                "id": "extra-four",
                "condition": "fourth trigger",
                "line": "Fourth.",
            },
        ],
    },
    "third-crow",
    "test",
)

RUSSELL_DEALS = character_from(
    {
        "name": "Russell Caw",
        "sheet": "You are Russell Caw, the third crow.",
        "canned": "Prove you live here.",
        "player_objective": "win Russell's yes",
        "deals": [
            {
                "id": "vouch",
                "asks": "proof you live here: someone in charge on your side, and honest work",
                "reveal_line": "Bring proof someone in charge backs you, and honest work in town.",
                "notYet": [
                    {
                        "when": [{"not": {"goal": "hired"}}],
                        "text": "No honest work yet: no vouching.",
                    },
                    {"text": "You still need someone in charge backing you."},
                ],
                "line": "Fine. I'll vouch for you.",
                "done": "You vouched for him: he's a Punlander.",
            }
        ],
    },
    "third-crow",
    "test",
)

ELVIS = character_from(
    {
        "name": "Elvis Parsley",
        "sheet": "You are Elvis Parsley, a rock-and-roll herb.",
        "canned": "Not big enough yet, kid.",
        "player_objective": "recruit Elvis for your band",
        "deals": [
            {
                "id": "join",
                "asks": "a real name on the High Street before joining a band",
                "notYet": [{"text": "Come back when folk on the High Street know your name."}],
                "line": "All right, kid — count me in!",
                "done": "You're already in the cat's band.",
                "choices": ["guitar", "bass", "vocals"],
            }
        ],
    },
    "elvis-parsley",
    "test",
)

LINE = {
    "line": "All three of us must agree, and you'll have to prove you live here.",
    "options": ["Got it.", "How?", "Bye."],
}


class ScriptedModel:
    def __init__(self, *replies: Reply | str | dict) -> None:
        self.replies = list(replies)
        self.calls: list[dict[str, Any]] = []

    async def __call__(self, messages: list[dict[str, Any]], **kwargs: Any) -> Reply | str:
        self.calls.append({"messages": messages, **kwargs})
        reply = self.replies.pop(0)
        if isinstance(reply, dict):
            reply = json.dumps(reply)
        if "tools" not in kwargs and isinstance(reply, Reply):
            return reply.text or ""
        return reply


def calls(*items: tuple[str, dict[str, Any]]) -> Reply:
    return Reply(
        text=None,
        tool_calls=tuple(
            ToolCall(f"call-{i + 1}", "fire_trigger", json.dumps(args))
            for i, (_, args) in enumerate(items)
        ),
    )


def post_turn(client: TestClient, character: str, reply: str | None, state: dict) -> dict:
    sent = {"plan": {}, **state} if "plan" not in state else state
    res = client.post(
        "/dialogue/turn",
        headers=PLAYER,
        json={"character": character, "reply": reply, "state": sent},
    )
    assert res.status_code == 200
    return res.json()


RUSSELL_PLAN = {"triggers": [{"id": t.id, "state": "open"} for t in RUSSELL.triggers]}


def test_up_to_three_fires_in_order_deduplicated_and_fourth_dropped(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # #536: accept up to MAX_FIRES = 3 distinct offered triggers in order, deduplicated.
    monkeypatch.setattr(app_module, "load_characters", lambda: {"third-crow": RUSSELL})
    multi = calls(
        ("fire_trigger", {"trigger": "explained-rules"}),
        ("fire_trigger", {"trigger": "explained-rules"}),  # duplicate
        ("fire_trigger", {"trigger": "not-offered"}),  # invalid
        ("fire_trigger", {"trigger": "asked-for-proof"}),
        ("fire_trigger", {"trigger": "extra-three"}),
        ("fire_trigger", {"trigger": "extra-four"}),  # 4th -> dropped
    )
    model = ScriptedModel(LINE, multi, LINE)
    client = TestClient(create_app(settings(), model=model))
    post_turn(client, "third-crow", None, {"act": "1", "plan": RUSSELL_PLAN})
    result = post_turn(client, "third-crow", "Can I play?", {"act": "1", "plan": RUSSELL_PLAN})
    assert result["fired"] == ["explained-rules", "asked-for-proof", "extra-three"]
    assert result["line"] == LINE["line"]
    # Budget stays 2 calls for the turn (opening = call 0; turn = call 1 + call 2).
    assert len(model.calls) == 3
    follow_messages = model.calls[2]["messages"]
    tool_msgs = [m for m in follow_messages if m.get("role") == "tool"]
    assert [m["tool_call_id"] for m in tool_msgs] == ["call-1", "call-4", "call-5"]
    assert "covering all of this" in tool_msgs[-1]["content"]


def test_multi_fire_failed_second_call_joins_fallback_lines(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(app_module, "load_characters", lambda: {"third-crow": RUSSELL})
    two = calls(
        ("fire_trigger", {"trigger": "explained-rules"}),
        ("fire_trigger", {"trigger": "asked-for-proof"}),
    )
    model = ScriptedModel(LINE, two, "not valid json")
    client = TestClient(create_app(settings(), model=model))
    post_turn(client, "third-crow", None, {"act": "1", "plan": RUSSELL_PLAN})
    result = post_turn(client, "third-crow", "Can I play?", {"act": "1", "plan": RUSSELL_PLAN})
    assert result["fired"] == ["explained-rules", "asked-for-proof"]
    assert result["line"] == "All three of us must say yes. Prove you're one of us."


def test_deal_sheet_validation_rejects_bad_deals() -> None:
    with pytest.raises(ValueError, match="collides with a trigger"):
        character_from(
            {
                "name": "X",
                "sheet": "S",
                "canned": "C",
                "triggers": [{"id": "dup", "condition": "c"}],
                "deals": [{"id": "dup", "asks": "a", "line": "l"}],
            },
            "x",
            "test",
        )
    with pytest.raises(ValueError, match="notYet"):
        character_from(
            {
                "name": "X",
                "sheet": "S",
                "canned": "C",
                "deals": [{"id": "d", "asks": "a", "line": "l", "not_yet": ["old"]}],
            },
            "x",
            "test",
        )


def test_deals_read_once_from_content_characters_json() -> None:
    # Deals are authored once in content/characters.json and attached to sheets without duplication.
    content_json = {
        "protagonist": {"name": "Paws Anka"},
        "characters": [
            {
                "id": "elvis-parsley",
                "name": "Elvis Parsley",
                "plays": [
                    {"instrument": "guitar"},
                    {"instrument": "bass"},
                    {"instrument": "vocals"},
                ],
                "deals": [
                    {
                        "id": "join",
                        "asks": "a real name on the High Street",
                        "reveal": {
                            "effects": [],
                            "line": "Make a name for yourself first, {protagonist}.",
                        },
                        "notYet": [
                            {
                                "when": [{"not": {"stat": "followers", "atLeast": 400}}],
                                "text": "Come back when folk know your name.",
                            }
                        ],
                        "choose": {"from": "plays"},
                        "gives": {
                            "effects": [{"join": "elvis-parsley", "as": "$choice"}],
                            "line": "All right, kid — count me in!",
                        },
                        "done": "You're already in the cat's band.",
                    }
                ],
            }
        ],
    }
    sheet = character_from(
        {
            "name": "Elvis Parsley",
            "sheet": "You are Elvis Parsley.",
            "canned": "Not big enough yet, kid.",
        },
        "elvis-parsley",
        "characters/elvis-parsley.json",
    )
    assert sheet.deals == ()
    merged = attach_deals(
        {"elvis-parsley": sheet}, deals_from_content(content_json, "content/characters.json")
    )
    elvis = merged["elvis-parsley"]
    assert len(elvis.deals) == 1
    deal = elvis.deals[0]
    assert deal.id == "join"
    assert deal.asks == "a real name on the High Street"
    assert deal.reveal_line == "Make a name for yourself first, Paws Anka."
    assert deal.line == "All right, kid — count me in!"
    assert deal.choices == ("guitar", "bass", "vocals")
    assert len(deal.not_yet) == 1
    assert deal.not_yet[0].text == "Come back when folk know your name."


def test_bundle_and_annie_load_deals_from_content_characters_json() -> None:
    content_chars = {
        "characters": [
            {
                "id": "elvis",
                "name": "Elvis Parsley",
                "plays": [{"instrument": "guitar"}, {"instrument": "bass"}],
                "deals": [
                    {
                        "id": "join",
                        "asks": "a real name on the High Street",
                        "reveal": {"effects": [], "line": "Prove your name on the High Street."},
                        "notYet": [{"text": "Folk don't know you yet."}],
                        "choose": {"from": "plays"},
                        "gives": {
                            "effects": [{"join": "elvis", "as": "$choice"}],
                            "line": "Count me in!",
                        },
                        "done": "Already in the band.",
                    }
                ],
            }
        ]
    }
    sheet = {"name": "Elvis Parsley", "sheet": "You are Elvis.", "canned": "Busy."}

    # Published bundle: sheet has no `deals`; backend reads them from content/characters.json.
    bundle_files = {
        "deals-game/manifest.json": {
            "game": "deals-game",
            "name": "Deals Game",
            "schemaVersion": "1.47",
            "files": ["content/characters.json", "characters/elvis.json"],
        },
        "deals-game/content/characters.json": content_chars,
        "deals-game/characters/elvis.json": sheet,
    }

    def bundle_handler(request: httpx.Request) -> httpx.Response:
        path = str(request.url).removeprefix("https://punland.interstellarai.net/bundles/")
        if path in bundle_files:
            return httpx.Response(200, content=json.dumps(bundle_files[path]))
        return httpx.Response(404)

    model = ScriptedModel(LINE, LINE)
    client = TestClient(
        create_app(
            settings(),
            model=model,
            bundles=BundleSheets(transport=httpx.MockTransport(bundle_handler)),
        )
    )
    res = client.post(
        "/dialogue/turn",
        headers=PLAYER,
        json={
            "game": "deals-game",
            "character": "elvis",
            "reply": "Join my band?",
            "state": {
                "act": "2",
                "spent": [],
                "deals": {"elvis": [{"id": "join", "state": "unrevealed"}]},
                "plan": {},
            },
        },
    )
    assert res.status_code == 200
    assert "Prove your name on the High Street." in model.calls[-1]["messages"][0]["content"]

    # Annie export: same single-source reading from content/characters.json.
    export = {
        "files": [
            {"path": "content/characters.json", "content": json.dumps(content_chars)},
            {"path": "characters/elvis.json", "content": json.dumps(sheet)},
        ]
    }

    def annie_handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=json.dumps(export))

    annie = AnnieSheets(transport=httpx.MockTransport(annie_handler))
    import asyncio

    loaded_sheets, _ = asyncio.run(annie.load("proj1", "annie_pat_" + "a" * 32))
    assert loaded_sheets["elvis"].deals[0].choices == ("guitar", "bass")
    assert loaded_sheets["elvis"].deals[0].reveal_line == "Prove your name on the High Street."


def test_deal_states_drive_prompt_tools_reveal_line_not_yet_and_settledness(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Unrevealed -> offers reveal:vouch with authored reveal_line (not deal.asks).
    unrevealed = GameFacts(
        act="1",
        spent=[],
        deals={"third-crow": [DealFact(id="vouch", state="unrevealed")]},
        plan=PromptPlan(),
    )
    p_unrev = prepare(RUSSELL_DEALS, Conversation(), "Can I play?", facts=unrevealed)
    assert [t.id for t in p_unrev.offered] == ["reveal:vouch"]
    assert p_unrev.offered[0].line == (
        "Bring proof someone in charge backs you, and honest work in town."
    )
    assert "Don't volunteer what you want" in p_unrev.messages[0]["content"]
    assert not p_unrev.done

    # Fallback when second call fails after reveal:vouch uses reveal.line.
    monkeypatch.setattr(app_module, "load_characters", lambda: {"third-crow": RUSSELL_DEALS})
    reveal_call = calls(("fire_trigger", {"trigger": "reveal:vouch"}))
    model = ScriptedModel(LINE, reveal_call, "not valid json")
    client = TestClient(create_app(settings(), model=model))
    post_turn(client, "third-crow", None, unrevealed.model_dump())
    res = post_turn(client, "third-crow", "What would it take?", unrevealed.model_dump())
    assert res["fired"] == ["reveal:vouch"]
    assert res["line"] == "Bring proof someone in charge backs you, and honest work in town."

    # Stated -> offers NO tool, renders the notYet entry named by `DealFact.not_yet`.
    stated_no_job = GameFacts(
        act="1",
        spent=[],
        goals=[],
        deals={
            "third-crow": [
                DealFact(
                    id="vouch",
                    state="stated",
                    not_yet=condition_id([{"not": {"goal": "hired"}}]),
                )
            ]
        },
        plan=PromptPlan(),
    )
    p_stated = prepare(RUSSELL_DEALS, Conversation(), "Vouch for me!", facts=stated_no_job)
    assert p_stated.offered == ()
    assert "No honest work yet: no vouching." in p_stated.messages[0]["content"]
    assert "never promise it" in p_stated.messages[0]["content"]
    assert not p_stated.done

    # No-AI scripted path while stated shows the first holding notYet line rather than canned.
    _, no_ai_no_job = scripted(RUSSELL_DEALS, Conversation(), p_stated)
    assert no_ai_no_job.line == "No honest work yet: no vouching."

    # Once `hired` goal holds, second notYet entry is selected (both online and no-AI).
    stated_with_job = GameFacts(
        act="1",
        spent=[],
        goals=["hired"],
        deals={"third-crow": [DealFact(id="vouch", state="stated", not_yet=condition_id([]))]},
        plan=PromptPlan(),
    )
    p_stated_job = prepare(RUSSELL_DEALS, Conversation(), "Vouch for me!", facts=stated_with_job)
    assert "You still need someone in charge backing you." in p_stated_job.messages[0]["content"]
    _, no_ai_with_job = scripted(RUSSELL_DEALS, Conversation(), p_stated_job)
    assert no_ai_with_job.line == "You still need someone in charge backing you."

    # Ready engine show deal (can_give=False) -> offers NO give tool (showing is an engine fact!).
    ready_show = GameFacts(
        act="1",
        spent=[],
        deals={"third-crow": [DealFact(id="vouch", state="ready", can_give=False)]},
    )
    p_ready_show = prepare(RUSSELL_DEALS, Conversation(), "I have the rosette.", facts=ready_show)
    assert p_ready_show.offered == ()
    assert "Wait until the cat actually shows it" in p_ready_show.messages[0]["content"]

    # Done -> no tool, listed under Already settled by `done` text, objective_done = True.
    done = GameFacts(
        act="1",
        spent=["third-crow/vouch"],
        deals={"third-crow": [DealFact(id="vouch", state="done")]},
    )
    p_done = prepare(RUSSELL_DEALS, Conversation(), "Hi again!", facts=done)
    assert p_done.offered == ()
    assert p_done.done is True
    assert "Already settled, one way or another:" in p_done.messages[0]["content"]
    assert "You vouched for him: he's a Punlander." in p_done.messages[0]["content"]
    assert p_done.settled == ("vouch",)

    # Done only because its act is over (lapsed): it never happened, so it's no longer to do.
    lapsed = GameFacts(
        act="2",
        spent=["third-crow/vouch"],
        deals={"third-crow": [DealFact(id="vouch", state="done", lapsed=True)]},
    )
    p_lapsed = prepare(RUSSELL_DEALS, Conversation(), "Hi again!", facts=lapsed)
    lapsed_prompt = p_lapsed.messages[0]["content"]
    assert "You vouched for him" not in lapsed_prompt
    assert "- No longer to do" in lapsed_prompt
    assert "What you once asked of the cat: proof you live here" in lapsed_prompt

    # Settledness change marks prior talk as past (#546).
    conv, _ = conclude(
        Conversation(history=({"speaker": "cat", "text": "Can I play?"},), settled=()),
        p_done,
        answer=type(
            "A",
            (),
            {
                "line": "Hey.",
                "options": ("a", "b", "c"),
                "mood": None,
                "gesture": None,
            },
        )(),
    )
    assert conv.history[0].get("past") is True


def test_choose_deal_offers_instrument_enum_and_returns_choice(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # #552: Elvis's RECRUIT deal tool offers `instrument` enum of his `plays` and returns choices.
    monkeypatch.setattr(app_module, "load_characters", lambda: {"elvis-parsley": ELVIS})
    ready_state = {
        "act": "2",
        "spent": [],
        "deals": {"elvis-parsley": [{"id": "join", "state": "ready", "can_give": True}]},
    }
    offered = offered_triggers(ELVIS, GameFacts(**ready_state))
    assert [t.id for t in offered] == ["give:join"]
    tool = fire_tool(offered)["function"]["parameters"]
    assert tool["properties"]["instrument"] == {
        "type": "string",
        "enum": ["guitar", "bass", "vocals"],
    }
    assert tool["required"] == ["trigger", "instrument"]

    # Valid instrument choice succeeds.
    join_call = calls(("fire_trigger", {"trigger": "give:join", "instrument": "bass"}))
    model = ScriptedModel(LINE, join_call, {**LINE, "line": "All right, kid — bass it is!"})
    client = TestClient(create_app(settings(), model=model))
    post_turn(client, "elvis-parsley", None, ready_state)
    res = post_turn(client, "elvis-parsley", "Join my band on bass!", ready_state)
    assert res["fired"] == ["give:join"]
    assert res["choices"] == {"give:join": "bass"}

    # Invalid instrument choice is ignored.
    bad_call = Reply(
        text=json.dumps({**LINE, "line": "I don't play kazoo."}),
        tool_calls=(
            ToolCall(
                "c1", "fire_trigger", json.dumps({"trigger": "give:join", "instrument": "kazoo"})
            ),
        ),
    )
    model2 = ScriptedModel(LINE, bad_call)
    client2 = TestClient(create_app(settings(), model=model2))
    post_turn(client2, "elvis-parsley", None, ready_state)
    res2 = post_turn(client2, "elvis-parsley", "Play kazoo!", ready_state)
    assert "fired" not in res2
    assert "choices" not in res2

    # No instrument named: the first of its plays, its best.
    bare = calls(("fire_trigger", {"trigger": "give:join"}))
    model3 = ScriptedModel(LINE, bare, {**LINE, "line": "Count me in, kid!"})
    client3 = TestClient(create_app(settings(), model=model3))
    post_turn(client3, "elvis-parsley", None, ready_state)
    res3 = post_turn(client3, "elvis-parsley", "Join my band!", ready_state)
    assert res3["choices"] == {"give:join": "guitar"}


def test_show_deal_just_fired_tells_model_and_reacts_offline(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Mid-chat Show completing an engine show-deal sends showing + fired="give:<deal>":
    # the model is told what happened with the deal's gives.line (and not told it was already
    # settled on that reaction turn), and offline scripted() plays the deal's gives.line.
    russell = Character(
        id="third-crow",
        name="Russell Caw",
        sheet="You are Russell Caw.",
        canned="No vouching.",
        deals=(
            Deal(
                id="vouch",
                asks="proof you live here and have honest work",
                line="You live here and you've got backing. Fine. I'll vouch for you.",
                reveal_line="Bring proof someone in charge backs you, and honest work in town.",
                done="You vouched for him: he's a Punlander.",
                show=("mayors-rosette", "mayors-approval"),
            ),
        ),
    )
    conv = Conversation(history=({"speaker": "cat", "text": "Can you vouch for me?"},), settled=())
    after_show = GameFacts(
        act="1",
        carrying=["mayors-rosette"],
        fired=["third-crow/vouch"],
        spent=["third-crow/vouch"],
        deals={"third-crow": [DealFact(id="vouch", state="done")]},
        plan=PromptPlan(),
    )

    p = prepare(
        russell,
        conv,
        None,
        carrying=frozenset({"mayors-rosette"}),
        facts=after_show,
        showing="Mayor's rosette",
        fired="give:vouch",
    )
    assert p.just_fired is not None
    assert p.just_fired.id == "give:vouch"
    assert p.just_fired.line == "You live here and you've got backing. Fine. I'll vouch for you."
    assert p.done is False
    assert p.opening is False
    assert p.offered == ()
    system = p.messages[0]["content"]
    assert "Just now, this happened:" in system
    assert "You live here and you've got backing. Fine. I'll vouch for you." in system
    assert "Already settled, one way or another:" not in system
    assert p.messages[-1] == {
        "role": "user",
        "content": "(The cat holds up Mayor's rosette (this really happened).)",
    }

    # Offline scripted path reacts with the deal's gives.line.
    _, offline = scripted(russell, conv, p)
    assert offline.line == "You live here and you've got backing. Fine. I'll vouch for you."
    assert offline.ended is True

    # Forged fired="give:vouch" when not fired and showing an unrelated item is rejected.
    unfired = GameFacts(
        act="1",
        carrying=["map"],
        fired=[],
        spent=[],
        deals={"third-crow": [DealFact(id="vouch", state="stated")]},
        plan=PromptPlan(),
    )
    forged = prepare(russell, conv, None, facts=unfired, showing="Map", fired="give:vouch")
    assert forged.just_fired is None

    # End-to-end HTTP turn with showing + fired="give:vouch".
    monkeypatch.setattr(app_module, "load_characters", lambda: {"third-crow": russell})
    model = ScriptedModel(
        LINE,
        {**LINE, "line": "A rosette! All right, I'll vouch for you."},
    )
    client = TestClient(create_app(settings(), model=model))
    post_turn(client, "third-crow", None, unfired.model_dump())
    res = client.post(
        "/dialogue/turn",
        json={
            "character": "third-crow",
            "reply": None,
            "carrying": ["mayors-rosette"],
            "state": after_show.model_dump(),
            "showing": "Mayor's rosette",
            "fired": "give:vouch",
        },
        headers=PLAYER,
    )
    assert res.status_code == 200
    assert res.json()["line"] == "A rosette! All right, I'll vouch for you."
    assert "Just now, this happened:" in model.calls[-1]["messages"][0]["content"]
    assert (
        "(The cat holds up Mayor's rosette (this really happened).)"
        in (model.calls[-1]["messages"][-1]["content"])
    )


def test_unrevealed_join_deal_allows_option_without_volunteering_terms() -> None:
    facts = GameFacts(
        act="2",
        spent=[],
        deals={ELVIS.id: [DealFact(id="join", state="unrevealed")]},
    )
    p = prepare(ELVIS, Conversation(), None, facts=facts)
    prompt = p.messages[0]["content"]
    assert "Don't volunteer what you want" in prompt
    assert "join his band" in prompt
