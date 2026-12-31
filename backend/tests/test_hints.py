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
from plans import planned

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
from punland_api.facts import DealFact, GameFacts, Objective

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
    steps=(
        HintStep(text="Folk on the High Street mend broken instruments."),
        HintStep(text="Take it to Mr P. Ano at the music shop with a new string."),
    ),
)


def test_the_planned_step_reaches_hint_givers_only() -> None:
    # Requirement: Hints (#553) — the step the game gives now reaches the bartender's prompt;
    # non-hint-givers never get one. When a step unlocks: frontend/tests/unit/hints.test.ts.
    ladders = (FIX_GUITAR_LADDER,)
    stuck = GameFacts(
        act="1",
        shown=["fix-guitar"],
        objectives=[Objective(id="fix-guitar", name="Fix the guitar")],
    )

    def told(character: Character, **hints: int) -> str:
        facts = planned(character, stuck, hints={k.replace("_", "-"): v for k, v in hints.items()})
        prompt = prepare(character, Conversation(), "Any advice?", facts=facts, hints=ladders)
        return prompt.messages[0]["content"]

    assert "If he seems stuck on Fix the guitar" not in told(BARTENDER)

    first = told(BARTENDER, fix_guitar=0)
    assert (
        "If he seems stuck on Fix the guitar, you may say: "
        "Folk on the High Street mend broken instruments."
    ) in first
    assert "Mr P. Ano" not in first
    # Goal covered by an active hint is not marked as "You can't help with that".
    assert 'The cat is also trying to: "Fix the guitar". You can\'t help with that' not in first

    second = told(BARTENDER, fix_guitar=1)
    assert (
        "If he seems stuck on Fix the guitar, you may say: "
        "Take it to Mr P. Ano at the music shop with a new string."
    ) in second
    assert "Folk on the High Street" not in second

    for step in (0, 1):
        sheryl = told(SHERYL, fix_guitar=step)
        assert "If he seems stuck on" not in sheryl
        assert "Folk on the High Street" not in sheryl and "Mr P. Ano" not in sheryl


def test_a_deals_step_is_told_as_help_with_what_the_deal_is_for() -> None:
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
                    HintStep(text="Ask folk around the pub about steady work."),
                    HintStep(text="Show the bartender your mended guitar."),
                ),
            ),
        ),
    )
    all_hints = collect_hints((), {"third-crow": russell}, {"lives-here": "Prove I live here"})

    assert hints_brief(BARTENDER, planned(BARTENDER, GameFacts()), all_hints) == []
    vouch = GameFacts(deals={"third-crow": [DealFact(id="vouch", state="stated")]})
    second = planned(BARTENDER, vouch, hints={"third-crow/vouch": 1})
    assert hints_brief(BARTENDER, second, all_hints) == [
        "If he seems stuck on Prove I live here, you may say: "
        "Show the bartender your mended guitar."
    ]
    assert hints_brief(russell, second, all_hints) == []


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
    assert deals["elvis"][0].hints[0].text == "Play more shows."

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

    # Step 1 reaches bartender.
    res1 = client.post(
        "/dialogue/turn",
        headers=PLAYER,
        json={
            "game": "hints-game",
            "character": "bartender",
            "reply": "Any tips?",
            "state": {"act": "1", "plan": {"hints": [{"id": "fix-guitar", "step": 0}]}},
        },
    )
    assert res1.status_code == 200
    assert (
        "If he seems stuck on Fix the guitar, you may say: "
        "Someone on the High Street mends instruments."
    ) in model.calls[-1]["messages"][0]["content"]

    # Step 2 replaces step 1 for bartender.
    res2 = client.post(
        "/dialogue/turn",
        headers=PLAYER,
        json={
            "game": "hints-game",
            "character": "bartender",
            "reply": "Ask about: Fix the guitar",
            "state": {"act": "1", "plan": {"hints": [{"id": "fix-guitar", "step": 1}]}},
        },
    )
    assert res2.status_code == 200
    assert (
        "If he seems stuck on Fix the guitar, you may say: Visit Mr P. Ano at the music shop."
    ) in model.calls[-1]["messages"][0]["content"]

    # Non-hint-giver (Sheryl) never gets hints.
    res3 = client.post(
        "/dialogue/turn",
        headers=PLAYER,
        json={
            "game": "hints-game",
            "character": "sheryl",
            "reply": "Ask about: Fix the guitar",
            "state": {"act": "1", "plan": {"hints": [{"id": "fix-guitar", "step": 1}]}},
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
