"""Dialogue spec, "Hints" (#553, schema 1.55): hint ladders per goal or deal, given by
hint-givers (`givesHints: true`) as "If he seems stuck on <goal>, you may say: <text>".
Non-hint-givers never get hints.
"""

import asyncio
import json
from typing import Any

import httpx
import pytest
from accounts import settings, signed_in
from fastapi.testclient import TestClient

from punland_api.annie import AnnieSheets
from punland_api.app import create_app
from punland_api.bundles import BundleSheets
from punland_api.characters import (
    Character,
    Deal,
    HintLadder,
    HintStep,
    acts_hints_from_content,
    attach_deals,
    attach_gives_hints,
    character_from,
    collect_hints,
    deals_from_content,
    gives_hints_from_content,
)
from punland_api.conversation import Conversation, hints_brief, prepare
from punland_api.eligibility import unlocked_hints
from punland_api.facts import GameFacts, HintPlan, Objective, PromptPlan

PLAYER = signed_in("6f1c0e2a-4b7d-4c1e-9a53-2d8e7f0b1c94")


class ScriptedModel:
    def __init__(self, *replies: str) -> None:
        self.replies = list(replies)
        self.calls: list[dict[str, Any]] = []

    async def __call__(self, messages: list[dict[str, Any]], **kwargs: Any) -> str:
        self.calls.append({"messages": messages, **kwargs})
        return self.replies.pop(0)


LINE = json.dumps(
    {
        "line": "Try the High Street, kid.",
        "options": ["Thanks.", "Tell me more.", "See you."],
    }
)

BARTENDER = Character(
    id="bartender",
    name="Bartender",
    sheet="You are the bartender of The Three Crows.",
    canned="Busy night, kid.",
    gives_hints=True,
)

SHERYL = Character(
    id="sheryl-caw",
    name="Sheryl Caw",
    sheet="You are Sheryl Caw.",
    canned="Bring me a working guitar.",
    gives_hints=False,
)

FIX_GUITAR_LADDER = HintLadder(
    id="fix-guitar",
    name="Fix the guitar",
    act="1",
    steps=(
        HintStep(after_steps=5, text="Folk on the High Street mend broken instruments."),
        HintStep(after_asks=2, text="Take it to Mr P. Ano at the music shop with a new string."),
    ),
)


def test_step_1_and_step_2_reach_hint_giver_only() -> None:
    # Requirement: Hints (#553) — Step 0 and step 1 named in `plan.hints` reach the bartender's
    # prompt; non-hint-givers never get them.
    ladders = (FIX_GUITAR_LADDER,)

    facts_before = GameFacts(
        act="1",
        shown=["fix-guitar"],
        objectives=[Objective(id="fix-guitar", name="Fix the guitar")],
        plan=PromptPlan(),
    )
    prompt_before = prepare(
        BARTENDER, Conversation(), "Any advice?", facts=facts_before, hints=ladders
    )
    assert "If he seems stuck on Fix the guitar" not in prompt_before.messages[0]["content"]

    facts_step1 = facts_before.model_copy(
        update={"plan": PromptPlan(hints=[HintPlan(id="fix-guitar", step=0)])}
    )
    prompt_step1 = prepare(
        BARTENDER, Conversation(), "Any advice?", facts=facts_step1, hints=ladders
    )
    sys1 = prompt_step1.messages[0]["content"]
    assert (
        "If he seems stuck on Fix the guitar, you may say: "
        "Folk on the High Street mend broken instruments."
    ) in sys1
    assert "Mr P. Ano" not in sys1
    assert 'The cat is also trying to: "Fix the guitar". You can\'t help with that' not in sys1

    # Non-hint-giver never gets hints.
    sheryl_prompt = prepare(SHERYL, Conversation(), "Any advice?", facts=facts_step1, hints=ladders)
    assert "If he seems stuck on" not in sheryl_prompt.messages[0]["content"]
    assert "Folk on the High Street" not in sheryl_prompt.messages[0]["content"]

    facts_step2 = facts_before.model_copy(
        update={"plan": PromptPlan(hints=[HintPlan(id="fix-guitar", step=1)])}
    )
    prompt_step2 = prepare(
        BARTENDER, Conversation(), "Any advice?", facts=facts_step2, hints=ladders
    )
    sys2 = prompt_step2.messages[0]["content"]
    assert (
        "If he seems stuck on Fix the guitar, you may say: "
        "Take it to Mr P. Ano at the music shop with a new string."
    ) in sys2
    assert "Folk on the High Street" not in sys2

    sheryl_prompt2 = prepare(
        SHERYL, Conversation(), "Any advice?", facts=facts_step2, hints=ladders
    )
    assert "If he seems stuck on" not in sheryl_prompt2.messages[0]["content"]
    assert "Mr P. Ano" not in sheryl_prompt2.messages[0]["content"]


def test_deal_hint_ladders_render_from_plan_for_hint_giver_only() -> None:
    russell = Character(
        id="third-crow",
        name="Russell Caw",
        sheet="You are Russell Caw.",
        canned="Prove you live here.",
        deals=(
            Deal(
                id="vouch",
                asks="proof you belong in town",
                line="Fine, I vouch for you.",
                reaches="lives-here",
                hints=(
                    HintStep(after_steps=4, text="Ask folk around the pub about steady work."),
                    HintStep(after_asks=2, text="Show the bartender your mended guitar."),
                ),
            ),
        ),
    )
    all_hints = collect_hints((), {"third-crow": russell}, {"lives-here": "Prove I live here"})

    assert unlocked_hints(BARTENDER, GameFacts(act="1", plan=PromptPlan()), all_hints) == []

    step0 = GameFacts(
        act="1",
        plan=PromptPlan(hints=[HintPlan(id="lives-here", step=0, deal="third-crow/vouch")]),
    )
    assert hints_brief(BARTENDER, step0, all_hints) == [
        "If he seems stuck on Prove I live here, you may say: "
        "Ask folk around the pub about steady work."
    ]

    step1 = GameFacts(
        act="1",
        plan=PromptPlan(hints=[HintPlan(id="lives-here", step=1, deal="third-crow/vouch")]),
    )
    assert hints_brief(BARTENDER, step1, all_hints) == [
        "If he seems stuck on Prove I live here, you may say: "
        "Show the bartender your mended guitar."
    ]
    assert hints_brief(russell, step1, all_hints) == []


def test_content_parsers_and_validation() -> None:
    acts_data = {
        "acts": [
            {
                "id": "1",
                "name": "Act 1",
                "goals": [
                    {
                        "id": "outer",
                        "name": "Outer goal",
                        "goals": [
                            {
                                "id": "inner",
                                "name": "Inner goal",
                                "hints": [
                                    {"after": {"steps": 5}, "text": "Look around the street."},
                                    {"after": {"asks": 2}, "text": "Talk to the shop owner."},
                                ],
                            }
                        ],
                    }
                ],
            }
        ]
    }
    ladders, names = acts_hints_from_content(acts_data, "acts.json")
    assert names == {"outer": "Outer goal", "inner": "Inner goal"}
    assert len(ladders) == 1
    assert ladders[0].id == "inner"
    assert ladders[0].act == "1"
    assert len(ladders[0].steps) == 2

    chars_data = {
        "characters": [
            {"id": "bartender", "name": "Bartender", "givesHints": True},
            {
                "id": "elvis",
                "name": "Elvis",
                "deals": [
                    {
                        "id": "join",
                        "asks": "a name on the High Street",
                        "gives": {"effects": [], "line": "I'm in!"},
                        "hints": [{"after": {"steps": 3, "asks": 1}, "text": "Play more shows."}],
                    }
                ],
            },
        ]
    }
    givers = gives_hints_from_content(chars_data, "characters.json")
    assert givers == frozenset({"bartender"})
    deals = deals_from_content(chars_data, "characters.json")
    assert len(deals["elvis"][0].hints) == 1
    assert deals["elvis"][0].hints[0].after_steps == 3
    assert deals["elvis"][0].hints[0].after_asks == 1

    # Invalid hint specs raise ValueError.
    with pytest.raises(ValueError, match="steps.*asks"):
        acts_hints_from_content(
            {
                "acts": [
                    {
                        "id": "1",
                        "goals": [{"id": "g", "name": "G", "hints": [{"after": {}, "text": "x"}]}],
                    }
                ]
            },
            "acts.json",
        )
    with pytest.raises(ValueError, match="unknown hint"):
        acts_hints_from_content(
            {
                "acts": [
                    {
                        "id": "1",
                        "goals": [
                            {
                                "id": "g",
                                "name": "G",
                                "hints": [{"after": {"minutes": 5}, "text": "x"}],
                            }
                        ],
                    }
                ]
            },
            "acts.json",
        )
    with pytest.raises(ValueError, match="givesHints"):
        character_from({"name": "X", "sheet": "S", "canned": "C", "givesHints": "yes"}, "x", "x")


def test_bundle_and_annie_load_hints_and_serve_dialogue_turn() -> None:
    acts_json = {
        "acts": [
            {
                "id": "1",
                "name": "Act 1",
                "goals": [
                    {
                        "id": "fix-guitar",
                        "name": "Fix the guitar",
                        "hints": [
                            {
                                "after": {"steps": 5},
                                "text": "Someone on the High Street mends instruments.",
                            },
                            {"after": {"asks": 2}, "text": "Visit Mr P. Ano at the music shop."},
                        ],
                    }
                ],
            }
        ]
    }
    chars_json = {
        "characters": [
            {"id": "bartender", "name": "Bartender", "givesHints": True},
            {"id": "sheryl", "name": "Sheryl Caw"},
        ]
    }
    bartender_sheet = {"name": "Bartender", "sheet": "You are the bartender.", "canned": "Busy."}
    sheryl_sheet = {"name": "Sheryl Caw", "sheet": "You are Sheryl.", "canned": "Not now."}

    bundle_files = {
        "hints-game/manifest.json": {
            "game": "hints-game",
            "name": "Hints Game",
            "schemaVersion": "1.55",
            "files": [
                "content/acts.json",
                "content/characters.json",
                "characters/bartender.json",
                "characters/sheryl.json",
            ],
        },
        "hints-game/content/acts.json": acts_json,
        "hints-game/content/characters.json": chars_json,
        "hints-game/characters/bartender.json": bartender_sheet,
        "hints-game/characters/sheryl.json": sheryl_sheet,
    }

    def bundle_handler(request: httpx.Request) -> httpx.Response:
        path = str(request.url).removeprefix("https://punland.interstellarai.net/bundles/")
        if path in bundle_files:
            return httpx.Response(200, content=json.dumps(bundle_files[path]))
        return httpx.Response(404)

    model = ScriptedModel(LINE, LINE, LINE)
    client = TestClient(
        create_app(
            settings(),
            model=model,
            bundles=BundleSheets(transport=httpx.MockTransport(bundle_handler)),
        )
    )

    # Step 1 (step index 0) reaches bartender.
    res1 = client.post(
        "/dialogue/turn",
        headers=PLAYER,
        json={
            "game": "hints-game",
            "character": "bartender",
            "reply": "Any tips?",
            "state": {
                "act": "1",
                "shown": ["fix-guitar"],
                "steps": 5,
                "plan": {"hints": [{"id": "fix-guitar", "step": 0}]},
            },
        },
    )
    assert res1.status_code == 200
    assert (
        "If he seems stuck on Fix the guitar, you may say: "
        "Someone on the High Street mends instruments."
    ) in model.calls[-1]["messages"][0]["content"]

    # Step 2 (step index 1) replaces step 1 for bartender.
    res2 = client.post(
        "/dialogue/turn",
        headers=PLAYER,
        json={
            "game": "hints-game",
            "character": "bartender",
            "reply": "Ask about: Fix the guitar",
            "state": {
                "act": "1",
                "shown": ["fix-guitar"],
                "steps": 5,
                "hint_asks": {"fix-guitar": 2},
                "plan": {"hints": [{"id": "fix-guitar", "step": 1}]},
            },
        },
    )
    assert res2.status_code == 200
    assert (
        "If he seems stuck on Fix the guitar, you may say: Visit Mr P. Ano at the music shop."
    ) in model.calls[-1]["messages"][0]["content"]

    # Non-hint-giver (Sheryl) never gets hints (and an empty plan works cleanly).
    res3 = client.post(
        "/dialogue/turn",
        headers=PLAYER,
        json={
            "game": "hints-game",
            "character": "sheryl",
            "reply": "Ask about: Fix the guitar",
            "state": {
                "act": "1",
                "shown": ["fix-guitar"],
                "steps": 5,
                "hint_asks": {"fix-guitar": 2},
                "plan": {},
            },
        },
    )
    assert res3.status_code == 200
    assert "If he seems stuck on" not in model.calls[-1]["messages"][0]["content"]

    # Annie export loads hints and givesHints identically.
    export = {
        "files": [
            {"path": "content/acts.json", "content": json.dumps(acts_json)},
            {"path": "content/characters.json", "content": json.dumps(chars_json)},
            {"path": "characters/bartender.json", "content": json.dumps(bartender_sheet)},
            {"path": "characters/sheryl.json", "content": json.dumps(sheryl_sheet)},
        ]
    }
    annie = AnnieSheets(
        transport=httpx.MockTransport(lambda _req: httpx.Response(200, content=json.dumps(export)))
    )
    sheets, _, loaded_hints = asyncio.run(annie.load_all("proj1", "annie_pat_" + "a" * 32))
    assert sheets["bartender"].gives_hints is True
    assert sheets["sheryl"].gives_hints is False
    assert len(loaded_hints) == 1
    assert loaded_hints[0].id == "fix-guitar"
    assert len(loaded_hints[0].steps) == 2

    # attach_gives_hints + attach_deals keeps sheet-level givesHints too.
    attached = attach_gives_hints(
        attach_deals({"bartender": character_from(bartender_sheet, "bartender", "b")}, {}),
        frozenset({"bartender"}),
    )
    assert attached["bartender"].gives_hints is True


def test_deal_hint_id_longer_than_64_characters_validates_and_unlocks() -> None:
    owner_id = "character-with-a-fairly-long-identifier-name"
    deal_id = "deal-with-a-fairly-long-identifier-name-without-reaches"
    deal_key = f"{owner_id}/{deal_id}"
    assert len(deal_key) > 64
    deal = Deal(
        id=deal_id,
        asks="bring the rare vinyl record",
        line="Thanks for the vinyl.",
        hints=(HintStep(after_steps=1, text="Check the crate behind the counter."),),
    )
    owner = Character(
        id=owner_id,
        name="Vinyl Collector",
        sheet="You collect rare records.",
        canned="Busy.",
        gives_hints=True,
        deals=(deal,),
    )
    facts = GameFacts.model_validate(
        {
            "plan": {"hints": [{"id": deal_key, "step": 0, "deal": deal_key}]},
        }
    )
    hits = unlocked_hints(owner, facts, collect_hints((), {owner_id: owner}))
    assert len(hits) == 1
    assert hits[0][0].id == deal_key
    assert hits[0][2].text == "Check the crate behind the counter."
