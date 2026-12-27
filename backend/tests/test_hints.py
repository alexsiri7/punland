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
from punland_api.facts import DealFact, GameFacts, Objective, Stamp, Stamps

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


def test_step_1_after_5_actions_and_step_2_after_2_asks_reach_hint_giver_only() -> None:
    # Requirement: Hints (#553) — Step 1 after 5 actions and step 2 after 2 asks reach the
    # bartender's prompt; non-hint-givers never get them.
    ladders = (FIX_GUITAR_LADDER,)

    # 4 actions after shown at step 0, 0 asks: nothing unlocked yet.
    facts_before = GameFacts(
        act="1",
        shown=["fix-guitar"],
        objectives=[Objective(id="fix-guitar", name="Fix the guitar")],
        steps=4,
    )
    prompt_before = prepare(
        BARTENDER, Conversation(), "Any advice?", facts=facts_before, hints=ladders
    )
    assert "If he seems stuck on Fix the guitar" not in prompt_before.messages[0]["content"]

    # 5 actions after shown at step 0: step 1 reaches bartender's prompt.
    facts_step1 = facts_before.model_copy(update={"steps": 5})
    prompt_step1 = prepare(
        BARTENDER, Conversation(), "Any advice?", facts=facts_step1, hints=ladders
    )
    sys1 = prompt_step1.messages[0]["content"]
    assert (
        "If he seems stuck on Fix the guitar, you may say: "
        "Folk on the High Street mend broken instruments."
    ) in sys1
    assert "Mr P. Ano" not in sys1
    # Goal covered by an active hint is not marked as "You can't help with that".
    assert 'The cat is also trying to: "Fix the guitar". You can\'t help with that' not in sys1

    # Non-hint-giver never gets hints.
    sheryl_prompt = prepare(SHERYL, Conversation(), "Any advice?", facts=facts_step1, hints=ladders)
    assert "If he seems stuck on" not in sheryl_prompt.messages[0]["content"]
    assert "Folk on the High Street" not in sheryl_prompt.messages[0]["content"]

    # 2 asks to hint-givers: step 2 (highest unlocked step) replaces step 1.
    facts_step2 = facts_step1.model_copy(update={"hint_asks": {"fix-guitar": 2}})
    prompt_step2 = prepare(
        BARTENDER, Conversation(), "Any advice?", facts=facts_step2, hints=ladders
    )
    sys2 = prompt_step2.messages[0]["content"]
    assert (
        "If he seems stuck on Fix the guitar, you may say: "
        "Take it to Mr P. Ano at the music shop with a new string."
    ) in sys2
    assert "Folk on the High Street" not in sys2

    # Non-hint-giver still never gets hints at step 2.
    sheryl_prompt2 = prepare(
        SHERYL, Conversation(), "Any advice?", facts=facts_step2, hints=ladders
    )
    assert "If he seems stuck on" not in sheryl_prompt2.messages[0]["content"]
    assert "Mr P. Ano" not in sheryl_prompt2.messages[0]["content"]


def test_steps_count_from_when_goal_was_shown_and_stop_when_reached() -> None:
    ladders = (FIX_GUITAR_LADDER,)
    # Goal shown at step 3: at step 7 (4 elapsed), still locked; at step 8 (5 elapsed), unlocked.
    shown_at_3 = GameFacts(
        act="1",
        shown=["fix-guitar"],
        stamps=Stamps(shown={"fix-guitar": Stamp(step=3)}),
        steps=7,
    )
    assert hints_brief(BARTENDER, shown_at_3, ladders) == []
    assert hints_brief(BARTENDER, shown_at_3.model_copy(update={"steps": 8}), ladders) == [
        "If he seems stuck on Fix the guitar, you may say: "
        "Folk on the High Street mend broken instruments."
    ]

    # Once reached, hint is gone.
    reached = shown_at_3.model_copy(update={"steps": 12, "goals": ["fix-guitar"]})
    assert hints_brief(BARTENDER, reached, ladders) == []

    # Different act: hint is not active.
    other_act = shown_at_3.model_copy(update={"steps": 12, "act": "2"})
    assert hints_brief(BARTENDER, other_act, ladders) == []


def test_deal_hint_ladders_only_active_while_stated_or_ready() -> None:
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

    # Unrevealed deal: no hint even at 10 steps.
    unrevealed = GameFacts(
        act="1",
        steps=10,
        deals={"third-crow": [DealFact(id="vouch", state="unrevealed")]},
    )
    assert unlocked_hints(BARTENDER, unrevealed, all_hints) == []

    # Stated deal at step 10: at step 13 (3 elapsed) locked; at step 14 (4 elapsed) unlocked.
    stated = GameFacts(
        act="1",
        steps=13,
        stamps=Stamps(stated={"third-crow/vouch": Stamp(step=10)}),
        deals={"third-crow": [DealFact(id="vouch", state="stated")]},
    )
    assert hints_brief(BARTENDER, stated, all_hints) == []
    assert hints_brief(BARTENDER, stated.model_copy(update={"steps": 14}), all_hints) == [
        "If he seems stuck on Prove I live here, you may say: "
        "Ask folk around the pub about steady work."
    ]

    # Ready deal with 2 asks: step 2 unlocked; non-hint-giver Russell never gets hints.
    ready_asked = stated.model_copy(
        update={
            "deals": {"third-crow": [DealFact(id="vouch", state="ready")]},
            "hint_asks": {"lives-here": 2},
        }
    )
    assert hints_brief(BARTENDER, ready_asked, all_hints) == [
        "If he seems stuck on Prove I live here, you may say: "
        "Show the bartender your mended guitar."
    ]
    assert hints_brief(russell, ready_asked, all_hints) == []

    # Done deal: no hint.
    done = ready_asked.model_copy(
        update={"deals": {"third-crow": [DealFact(id="vouch", state="done")]}}
    )
    assert hints_brief(BARTENDER, done, all_hints) == []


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

    # Step 1 (5 actions) reaches bartender.
    res1 = client.post(
        "/dialogue/turn",
        headers=PLAYER,
        json={
            "game": "hints-game",
            "character": "bartender",
            "reply": "Any tips?",
            "state": {"act": "1", "shown": ["fix-guitar"], "steps": 5},
        },
    )
    assert res1.status_code == 200
    assert (
        "If he seems stuck on Fix the guitar, you may say: "
        "Someone on the High Street mends instruments."
    ) in model.calls[-1]["messages"][0]["content"]

    # Step 2 (2 asks) replaces step 1 for bartender.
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
            },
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
            "state": {
                "act": "1",
                "shown": ["fix-guitar"],
                "steps": 5,
                "hint_asks": {"fix-guitar": 2},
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


def test_story_steps_alone_never_skip_a_step_of_the_ladder() -> None:
    # Requirement: Hints, "The first ask gets the vaguest hint". Blind run 2026-12-27: the
    # bartender recited the whole omelette the first time she was asked, its last step unlocked
    # by story steps alone.
    ladder = HintLadder(
        id="cook",
        name="Pass the cooking test",
        act="1",
        steps=(
            HintStep(after_steps=3, after_asks=1, text="Vague."),
            HintStep(after_steps=6, after_asks=2, text="Clearer."),
            HintStep(after_steps=9, after_asks=3, text="The lot."),
        ),
    )

    def told(asks: int, steps: int = 40) -> list[str]:
        facts = GameFacts(act="1", shown=["cook"], steps=steps, hint_asks={"cook": asks})
        return [step.text for _, _, step in unlocked_hints(BARTENDER, facts, (ladder,))]

    assert told(asks=0, steps=2) == []
    assert [told(asks) for asks in range(4)] == [["Vague."], ["Vague."], ["Clearer."], ["The lot."]]
