"""Dialogue spec, "The game says what applies" (#547): the game says which parts of a sheet
apply, by id (`state.plan`), and the backend tells their words, refusing ids the sheet doesn't have.
"""

import json
from typing import Any

import pytest
from accounts import settings, signed_in
from fastapi.testclient import TestClient
from plans import plan_of

from punland_api import app as app_module
from punland_api.app import create_app
from punland_api.characters import (
    HintLadder,
    HintStep,
    attach_deals,
    attach_gives_hints,
    character_from,
    deals_from_content,
    says_from,
)
from punland_api.dialogue_store import TurnAllowance
from punland_api.facts import PromptPlan

PLAYER = signed_in("5a1f6c1e-1f0b-4a5e-8a53-3d5e7f0b1c94", site="dev")
RAINING = [{"flag": "raining"}]
ELSEWHERE = "0123456789abcdef"

CHARACTERS = {
    "characters": [
        {
            "id": "porter",
            "name": "Porter",
            "deals": [
                {
                    "id": "lift",
                    "asks": "a ticket",
                    "notYet": [{"when": RAINING, "text": "Not in this rain."}],
                    "gives": {"effects": [], "line": "Up you go."},
                }
            ],
        }
    ]
}
SHEET = character_from(
    {
        "name": "Porter",
        "sheet": "You are the station porter.",
        "canned": "Mind the doors.",
        "situation": [{"when": RAINING, "text": "You are soaked."}],
        "knowsText": [{"when": RAINING, "text": "The roof leaks."}],
        "mustNotReveal": [
            {"text": "where the lost property goes"},
            {"when": RAINING, "text": "that the umbrella is not yours"},
        ],
        "must_say": [{"when": RAINING, "line": "Mind the puddle."}],
        "brief": [{"when": RAINING, "line": "The cat is dripping on your floor."}],
        "goals": [{"when": RAINING, "line": "Keep dry."}],
        "triggers": [
            {"id": "sold-ticket", "condition": "the cat bought a ticket"},
            {
                "id": "opened-gate",
                "condition": "the cat asked for the gate",
                "when": [{"has": "ticket"}],
                "notYet": [{"when": RAINING, "text": "Not until it clears."}],
            },
        ],
        "knowledge": [
            {"id": "platform", "answers": ["which"], "fact": "Platform two.", "line": "Two."}
        ],
        "questions": [{"id": "which", "text": "Which platform?"}],
    },
    "porter",
    "test",
)
PORTER = attach_gives_hints(
    attach_deals({"porter": SHEET}, deals_from_content(CHARACTERS, "test")), frozenset({"porter"})
)["porter"]
SAYS = says_from({"says": [{"when": RAINING, "text": "It is pouring all over town."}]}, "test")
HINTS = (HintLadder(id="leave", name="Leave town", steps=(HintStep("Try the trains."),)),)
STATED = {"porter": [{"id": "lift", "state": "stated"}]}

# Everything the porter has, and what a turn sends for it.
WHOLE = {
    "deals": STATED,
    "questions": ["which"],
    "plan": plan_of(
        PORTER,
        RAINING[0],
        says=SAYS,
        triggers=["sold-ticket"],
        not_yet={"opened-gate": "until it clears"},
        deal_not_yet={"lift": "in this rain"},
        answers=["platform"],
        hints={"leave": 0},
    ).model_dump(),
}


class Model:
    def __init__(self) -> None:
        self.prompts: list[str] = []

    async def __call__(self, messages: list[dict[str, Any]], **_: Any) -> str:
        self.prompts.append("\n".join(str(m["content"]) for m in messages))
        return json.dumps({"line": "Tickets, please.", "options": ["Here.", "Which?", "Bye."]})


@pytest.fixture
def model() -> Model:
    return Model()


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch, model: Model) -> TestClient:
    """The porter's game, whose player has one turn a day."""
    monkeypatch.setattr(app_module, "load_characters", lambda: {"porter": PORTER})
    allowance = TurnAllowance(per_day=1)
    return TestClient(
        create_app(settings(), model=model, rules=[], allowance=allowance, says=SAYS, hints=HINTS)
    )


def post(client: TestClient, state: dict | None, path: str = "/dialogue/turn", **more: Any):
    body = {"character": "porter", "reply": "Hello.", "state": state, **more}
    return client.post(path, headers=PLAYER, json=body)


def test_every_part_the_plan_names_is_told(client: TestClient, model: Model) -> None:
    assert post(client, WHOLE).status_code == 200
    (prompt,) = model.prompts
    for told in (
        "You are soaked.",
        "The roof leaks.",
        "where the lost property goes",
        "that the umbrella is not yours",
        "Mind the puddle.",
        "dripping on your floor",
        "Keep dry.",
        "sold-ticket: the cat bought a ticket",
        "Not until it clears",
        "Not in this rain",
        "Platform two.",
        "It is pouring all over town.",
        "Try the trains.",
    ):
        assert told in prompt, told


UNKNOWN: list[tuple[str, Any, str]] = [
    *(
        (field, [ELSEWHERE], ELSEWHERE)
        for field in (
            "situation",
            "knows",
            "must_not_reveal",
            "must_say",
            "briefs",
            "goals",
            "says",
        )
    ),
    ("triggers", ["sang"], "sang"),
    ("not_yet", {"sang": None}, "sang"),
    ("not_yet", {"opened-gate": ELSEWHERE}, ELSEWHERE),
    ("deal_not_yet", {"loan": ELSEWHERE}, "loan"),
    ("deal_not_yet", {"lift": ELSEWHERE}, ELSEWHERE),
    ("answers", ["weather"], "weather"),
    ("known", ["weather"], "weather"),
    ("hints", [{"id": "stay", "step": 0}], "stay"),
    ("hints", [{"id": "leave", "step": 1}], "leave"),
]


def test_every_field_of_the_plan_is_checked() -> None:
    assert {field for field, _, _ in UNKNOWN} == set(PromptPlan.model_fields)


# Scenario: Ids the sheet doesn't have
@pytest.mark.parametrize(("field", "sent", "named"), UNKNOWN)
def test_ids_the_sheet_does_not_have_are_refused(
    client: TestClient, model: Model, field: str, sent: Any, named: str
) -> None:
    refused = post(client, {**WHOLE, "plan": {**WHOLE["plan"], field: sent}})
    assert refused.status_code == 400
    assert refused.json()["detail"] == {
        "message": "unknown plan ids",
        "unknown": {field: [named]},
    }
    assert model.prompts == []
    # It cost the player nothing: the day's one turn is still there.
    assert "reason" not in post(client, WHOLE).json()


def test_a_deal_the_character_does_not_have_is_refused(client: TestClient, model: Model) -> None:
    deals = {"porter": [*STATED["porter"], {"id": "loan", "state": "ready"}]}
    refused = post(client, {**WHOLE, "deals": deals})
    assert refused.status_code == 400
    assert refused.json()["detail"]["unknown"] == {"deals": ["loan"]}
    assert model.prompts == []


# Scenario: A game that sends no plan
def test_a_game_that_sends_no_plan_is_answered_without_the_model(
    client: TestClient, model: Model
) -> None:
    turn = post(client, {"act": "1"}).json()
    assert turn["line"] == PORTER.canned
    assert turn["reason"] == "unavailable"
    assert model.prompts == []
    assert "reason" not in post(client, WHOLE).json()


@pytest.mark.parametrize("path", ["/dialogue/prompt", "/dialogue/evaluate"])
def test_a_prompt_to_look_at_needs_a_plan(client: TestClient, path: str) -> None:
    refused = post(client, {"act": "1"}, path, raw_text="{}")
    assert refused.status_code == 400
    assert refused.json()["detail"] == "state has no plan"


def test_what_it_must_never_reveal_is_told_with_an_empty_plan(
    client: TestClient, model: Model
) -> None:
    assert post(client, {"plan": {}}).status_code == 200
    (prompt,) = model.prompts
    assert "where the lost property goes" in prompt
    assert "umbrella" not in prompt


def test_a_character_with_a_trigger_left_is_not_settled_by_another_firing() -> None:
    from punland_api.conversation import Conversation, build_cat_options_messages, prepare
    from punland_api.facts import GameFacts

    def settled(*left: str) -> bool:
        plan = {"triggers": ["sold-ticket", *left]}
        facts = GameFacts.model_validate({"spent": [], "pending": [], "plan": plan})
        prompt = prepare(SHEET, Conversation(), "One ticket.", facts=facts)
        options = build_cat_options_messages(prompt, npc_line="Here.", fired_ids=("sold-ticket",))
        return "is SETTLED now" in options[1]["content"]

    # The other isn't among the game's `pending`: it reaches no goal.
    assert settled()
    assert not settled("opened-gate")
