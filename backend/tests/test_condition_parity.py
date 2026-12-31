"""TS <-> Python parity over shared fixtures (dialogue spec, #523, #547).

Runs frontend/tests/fixtures/condition-ids.json through `facts.condition_id`,
frontend/tests/fixtures/conditions.json through `facts.check_condition`, and
frontend/tests/fixtures/answers.json through `eligibility.answers`. Also verifies that a
character sheet with an unknown or malformed condition in any `when` fails to load, and that
rendered lines follow the plan sent by the engine.
"""

import json
from dataclasses import replace
from pathlib import Path

import pytest
from plans import with_plan

from punland_api.characters import Deal, HintLadder, HintStep, NotYet, Says, character_from
from punland_api.conversation import Conversation, canned, prepare
from punland_api.dialogue import UNKNOWN_ID_KEYS, unknown_ids
from punland_api.eligibility import answers, offered_triggers
from punland_api.facts import (
    DealFact,
    GameFacts,
    HintPlan,
    PromptPlan,
    TriggerPlan,
    check_condition,
    condition_id,
)

FIXTURES = Path(__file__).parents[2] / "frontend/tests/fixtures"
CONDITION_ID_CASES = json.loads((FIXTURES / "condition-ids.json").read_text(encoding="utf-8"))
CONDITION_CASES = json.loads((FIXTURES / "conditions.json").read_text(encoding="utf-8"))
ANSWER_CASES = json.loads((FIXTURES / "answers.json").read_text(encoding="utf-8"))
PROMPT_CONTRACT = json.loads((FIXTURES / "prompt-contract.json").read_text(encoding="utf-8"))


# Requirement: The prompt from the NPC model (#547). Condition ids agree byte-for-byte with TS.
@pytest.mark.parametrize(
    "case",
    CONDITION_ID_CASES,
    ids=[f"{i}:{c['id']}" for i, c in enumerate(CONDITION_ID_CASES)],
)
def test_condition_id_matches_engine(case: dict) -> None:
    assert condition_id(case["when"]) == case["id"]


def test_prompt_contract_schema_and_unknown_keys_match_engine() -> None:
    # Shared wire contract (frontend/tests/fixtures/prompt-contract.json): binds every PromptPlan
    # field (including must_say and hints[].deal) and every detail.unknown key across TS and Python.
    raw_plan = PROMPT_CONTRACT["plan"]
    assert set(raw_plan.keys()) == set(PromptPlan.model_fields.keys())
    plan = PromptPlan.model_validate(raw_plan, extra="forbid")
    for raw_trigger in raw_plan["triggers"]:
        TriggerPlan.model_validate(raw_trigger, extra="forbid")
    for raw_hint in raw_plan["hints"]:
        HintPlan.model_validate(raw_hint, extra="forbid")
    assert plan.must_say
    assert any(h.deal is not None for h in plan.hints)

    assert list(UNKNOWN_ID_KEYS) == PROMPT_CONTRACT["unknown_id_keys"]
    sheet = character_from(
        {
            "name": "Host",
            "sheet": "You are the host.",
            "canned": "Busy.",
            "triggers": [{"id": "known-trig", "condition": "asks"}],
        },
        "host",
        "host.json",
    )
    sheet = replace(
        sheet,
        deals=(
            Deal(
                id="known-deal",
                asks="a ticket",
                line="Here.",
            ),
        ),
    )
    bad_state = GameFacts(
        plan=PromptPlan(
            says=["deadbeef"],
            situation=["deadbeef"],
            knowsText=["deadbeef"],
            mustNotReveal=["deadbeef"],
            must_say=["deadbeef"],
            goals=["deadbeef"],
            brief=["deadbeef"],
            answers=["bad-k"],
            told=["bad-k"],
            triggers=[
                TriggerPlan(id="bad-trig", state="open"),
                TriggerPlan(id="known-trig", state="notYet", not_yet="deadbeef"),
            ],
            hints=[HintPlan(id="bad-goal", step=0)],
        ),
        deals={
            "host": [
                DealFact(id="bad-deal", state="stated"),
                DealFact(id="known-deal", state="stated", not_yet="deadbeef"),
            ]
        },
    )
    got = unknown_ids(
        bad_state,
        sheet,
        (),
        (HintLadder(id="other", name="Other", steps=(HintStep(after_steps=1, text="Tip."),)),),
    )
    assert set(got.keys()) == set(PROMPT_CONTRACT["unknown_id_keys"])


def test_valid_engine_plan_and_unconditional_not_yet_ids_are_accepted() -> None:
    # Requirement: The prompt from the NPC model (#547). Every id the engine compiles for a sheet,
    # including each distinct sheet list, unconditional trigger/deal notYet fallbacks, and goal or
    # deal hint ladders (with or without reaches), is accepted by unknown_ids without drift.
    contract_plan = PromptPlan.model_validate(PROMPT_CONTRACT["plan"], extra="forbid")
    met = [{"flag": "met"}]
    contract_sheet = replace(
        character_from(
            {
                "name": "Host",
                "sheet": "You are the host.",
                "canned": "Busy.",
                "givesHints": True,
                "situation": [{"when": met, "text": "Here."}],
                "knowsText": [{"when": met, "text": "Knows."}],
                "mustNotReveal": [{"when": met, "text": "Secret."}],
                "must_say": [{"when": met, "line": "Say it."}],
                "goals": [{"when": met, "line": "Goal."}],
                "brief": [{"when": met, "line": "Brief."}],
                "triggers": [
                    {"id": "open-trig", "condition": "asks", "when": met},
                    {
                        "id": "not-yet-trig",
                        "condition": "asks for ticket",
                        "notYet": [{"when": met, "text": "Not yet."}],
                    },
                    {"id": "later-trig", "condition": "act 2 offer"},
                ],
                "knowledge": [
                    {"id": "k-open", "answers": ["q"], "fact": "Open.", "line": "Open."},
                    {"id": "k-old", "answers": ["q"], "fact": "Old.", "line": "Old."},
                ],
            },
            "host",
            "host.json",
        ),
        deals=(
            Deal(
                id="vouch",
                asks="a ticket",
                line="Here.",
                reaches="get-vouch",
                hints=(HintStep(after_steps=1, text="Find the ticket."),),
            ),
        ),
    )
    contract_says = (Says(text="Met.", when=tuple(met)),)
    contract_hints = (
        HintLadder(
            id="win-slot",
            name="Win the slot",
            steps=(
                HintStep(after_steps=0, text="Step zero."),
                HintStep(after_asks=2, text="Step one."),
            ),
        ),
    )
    assert (
        unknown_ids(
            GameFacts(plan=contract_plan),
            contract_sheet,
            contract_says,
            contract_hints,
        )
        == {}
    )

    # Distinct condition per sheet list plus unconditional (empty-when) trigger and deal notYet
    # fallbacks and a non-reaches deal hint ladder.
    distinct = {
        "says": [{"flag": "f-says"}],
        "situation": [{"flag": "f-sit"}],
        "knowsText": [{"flag": "f-knows"}],
        "mustNotReveal": [{"flag": "f-secret"}],
        "must_say": [{"flag": "f-must"}],
        "goals": [{"flag": "f-goal"}],
        "brief": [{"flag": "f-brief"}],
        "trig_ny": [{"flag": "f-trig-ny"}],
        "deal_ny": [{"flag": "f-deal-ny"}],
    }
    distinct_sheet = replace(
        character_from(
            {
                "name": "Host",
                "sheet": "You are the host.",
                "canned": "Busy.",
                "givesHints": True,
                "situation": [{"when": distinct["situation"], "text": "Sit."}],
                "knowsText": [{"when": distinct["knowsText"], "text": "Knows."}],
                "mustNotReveal": [{"when": distinct["mustNotReveal"], "text": "Secret."}],
                "must_say": [{"when": distinct["must_say"], "line": "Must."}],
                "goals": [{"when": distinct["goals"], "line": "Goal."}],
                "brief": [{"when": distinct["brief"], "line": "Brief."}],
                "triggers": [
                    {
                        "id": "t-cond",
                        "condition": "asks",
                        "notYet": [{"when": distinct["trig_ny"], "text": "Conditional."}],
                    },
                    {
                        "id": "t-bare",
                        "condition": "asks again",
                        "notYet": [{"text": "Unconditional fallback."}],
                    },
                ],
            },
            "host",
            "host.json",
        ),
        deals=(
            Deal(
                id="d-cond",
                asks="cond",
                line="Done.",
                not_yet=(NotYet(text="Conditional deal.", when=tuple(distinct["deal_ny"])),),
            ),
            Deal(
                id="d-bare",
                asks="bare",
                line="Done.",
                not_yet=(NotYet(text="Unconditional deal fallback.", when=()),),
                hints=(HintStep(after_steps=1, text="Deal hint without reaches."),),
            ),
        ),
    )
    distinct_facts = GameFacts(
        plan=PromptPlan(
            says=[condition_id(distinct["says"])],
            situation=[condition_id(distinct["situation"])],
            knowsText=[condition_id(distinct["knowsText"])],
            mustNotReveal=[condition_id(distinct["mustNotReveal"])],
            must_say=[condition_id(distinct["must_say"])],
            goals=[condition_id(distinct["goals"])],
            brief=[condition_id(distinct["brief"])],
            triggers=[
                TriggerPlan(id="t-cond", state="notYet", not_yet=condition_id(distinct["trig_ny"])),
                TriggerPlan(id="t-bare", state="notYet", not_yet=condition_id([])),
            ],
            hints=[HintPlan(id="host/d-bare", step=0, deal="host/d-bare")],
        ),
        deals={
            "host": [
                DealFact(id="d-cond", state="stated", not_yet=condition_id(distinct["deal_ny"])),
                DealFact(id="d-bare", state="stated", not_yet=condition_id([])),
            ]
        },
    )
    assert (
        unknown_ids(
            distinct_facts,
            distinct_sheet,
            (Says(text="World.", when=tuple(distinct["says"])),),
            (),
        )
        == {}
    )


# Requirement: What the character knows now. `check_condition` accepts every valid condition
# and refuses every malformed one when loading a sheet.
@pytest.mark.parametrize(
    "case",
    CONDITION_CASES,
    ids=[
        f"{i}:{json.dumps(c['condition'])}->{c['expected']}" for i, c in enumerate(CONDITION_CASES)
    ],
)
def test_check_condition_matches_engine(case: dict) -> None:
    if case["expected"] == "refused":
        with pytest.raises(ValueError):
            check_condition(case["condition"])
        return
    check_condition(case["condition"])


@pytest.mark.parametrize(
    "case",
    ANSWER_CASES,
    ids=[f"{i}:{c['knowledge']['id']}" for i, c in enumerate(ANSWER_CASES)],
)
def test_answer_trigger_matches_engine(case: dict) -> None:
    character = character_from(
        {
            "name": "NPC",
            "sheet": "You are an NPC.",
            "canned": "Busy.",
            "knowledge": [{**case["knowledge"], "own": True}],
            "questions": case["questions"],
        },
        "npc",
        "npc.json",
    )
    facts = GameFacts.model_validate(
        {
            "questions": [q["id"] for q in case["questions"]],
            "objectives": case["objectives"],
            "known": case["known"],
            "plan": PromptPlan(answers=[case["knowledge"]["id"]]).model_dump(),
        }
    )
    got = answers(character, facts)
    if case["expected"] is None:
        assert got == []
    else:
        assert len(got) == 1
        _, trigger = got[0]
        assert {
            "id": trigger.id,
            "condition": trigger.condition,
            "line": trigger.line,
        } == case["expected"]


# Requirement: What the character knows now. Scenario: A sheet with a rank condition
def test_sheet_with_rank_condition() -> None:
    rank_cond = {"rank": "charts", "entry": "paws", "atMost": 2}
    not_rank = {"not": rank_cond}
    sheet = character_from(
        {
            "name": "Promoter",
            "sheet": "You are the promoter.",
            "canned": "Busy.",
            "brief": [
                {"line": "The cat is in the top two.", "when": [rank_cond]},
                {"line": "The cat has not cracked the top two yet.", "when": [not_rank]},
            ],
            "triggers": [
                {
                    "id": "book-headline",
                    "condition": "the cat asks to headline",
                    "when": [rank_cond],
                }
            ],
        },
        "promoter",
        "promoter.json",
    )
    third = with_plan(
        GameFacts(rankings={"charts": ["dog", "crows", "paws", "hum"]}),
        sheet,
        holding=[not_rank],
    )
    second = with_plan(
        GameFacts(rankings={"charts": ["dog", "paws", "crows", "hum"]}),
        sheet,
        holding=[rank_cond],
        triggers=[("book-headline", "open")],
    )
    third_prompt = prepare(sheet, Conversation(), "Hi.", facts=third).messages[0]["content"]
    second_prompt = prepare(sheet, Conversation(), "Hi.", facts=second).messages[0]["content"]
    assert "not cracked the top two" in third_prompt
    assert "The cat is in the top two." not in third_prompt
    assert [t.id for t in offered_triggers(sheet, third)] == []
    assert "The cat is in the top two." in second_prompt
    assert "not cracked the top two" not in second_prompt
    assert [t.id for t in offered_triggers(sheet, second)] == ["book-headline"]


# Requirement: What the character knows now. Scenario: A sheet with an unknown condition
@pytest.mark.parametrize(
    ("section", "entry"),
    [
        ("brief", {"line": "Hi.", "when": [{"foo": 1}]}),
        ("brief", {"line": "Hi.", "when": [{"not": {"foo": 1}}]}),
        ("brief", {"line": "Hi.", "when": [{"any": [{"has": "guitar"}, {"foo": 1}]}]}),
        ("must_say", {"line": "Hi.", "when": [{"foo": 1}]}),
        ("triggers", {"id": "t", "condition": "c", "when": [{"foo": 1}]}),
        ("goals", {"line": "Win.", "when": [{"foo": 1}]}),
    ],
)
def test_sheet_with_unknown_condition_is_refused_on_load(section: str, entry: dict) -> None:
    data = {"name": "N", "sheet": "S", "canned": "C", section: [entry]}
    with pytest.raises(ValueError, match=r"unknown condition 'foo'"):
        character_from(data, "n", "bad.json")


def test_sheet_with_malformed_conditions_is_refused_on_load() -> None:
    for bad in (
        {},
        {"has": "guitar", "extra": 1},
        {"has": "guitar", "act": "1"},
        {"rank": "charts", "entry": "paws"},
        {"stat": "fame", "atLeast": True},
        {"bandSize": {"atLeast": "two"}},
        {"talked": 123},
        {"any": []},
        {"any": "not-a-list"},
        {"any": [{"has": "guitar"}], "extra": 1},
        {"ago": {"flag": "x"}, "steps": -1},
        {"ago": {"flag": "x"}, "steps": True},
        {"ago": {"flag": "x", "talked": "elvis"}, "steps": 2},
        {"ago": {"unknown": "x"}, "steps": 2},
        {"ago": {"flag": "x"}, "steps": 2, "of": 123},
        {"week": {}},
        {"week": {"atLeast": -1}},
        {"week": {"atLeast": 3, "atMost": 1}},
        {"week": {"atLeast": True}},
        {"bandNamed": False},
        {"bandNamed": "yes"},
        {"bandNamed": True, "extra": 1},
        {"songs": {}},
        {"songs": {"atLeast": -1}},
        {"songs": {"atLeast": 3, "atMost": 1}},
        {"songs": {"atLeast": True}},
        {"day": {}},
        {"day": {"atLeast": -1}},
        {"day": {"atLeast": 3, "atMost": 1}},
        {"day": {"atLeast": True}},
        {"showNight": False},
        {"showNight": 1},
        {"showNight": True, "extra": 1},
        {"dayOver": False},
        {"dayOver": 1},
        {"dayOver": True, "extra": 1},
        {"highest": "looks", "among": ["looks", "music"], "tie": "last"},
        {"highest": "looks", "among": ["looks", "music"], "tie": 1},
        {"highest": "looks", "among": ["looks", "music"], "tie": "recent", "extra": 1},
    ):
        data = {"name": "N", "sheet": "S", "canned": "C", "brief": [{"line": "Hi.", "when": [bad]}]}
        with pytest.raises(ValueError, match=r"bad\.json: invalid condition in 'when'"):
            character_from(data, "n", "bad.json")


def test_band_name_and_songs_in_chat_context_and_sheets() -> None:
    # Requirement: Band name substitution and context / Songs written count (schema 1.50, #602).
    unnamed_cond = {"not": {"bandNamed": True}}
    named_cond = {"bandNamed": True}
    song_cond = {"songs": {"atLeast": 1}}
    sheet = character_from(
        {
            "name": "Bartender",
            "sheet": "You run The Three Crows and watch {band} climb.",
            "canned": "Come back once {band} is ready.",
            "player_objective": "book {band} for Friday night",
            "brief": [
                {"line": "Ask what {band} is going to be called.", "when": [unnamed_cond]},
                {
                    "line": "{band} already has a name and a fresh song!",
                    "when": [named_cond, song_cond],
                },
            ],
            "must_say": [{"line": "Give {band} a slot on the bill.", "when": [named_cond]}],
            "triggers": [
                {
                    "id": "next-task",
                    "condition": "the cat asks what {band} should do next",
                    "when": [named_cond, song_cond],
                }
            ],
        },
        "bartender",
        "bartender.json",
    )
    unnamed = with_plan(GameFacts.model_validate({}), sheet, holding=[unnamed_cond])
    assert unnamed.songs == 0
    unnamed_prompt = prepare(sheet, Conversation(), "Hi.", facts=unnamed).messages[0]["content"]
    assert "watch the band climb." in unnamed_prompt
    assert "Ask what the band is going to be called." in unnamed_prompt
    assert "What the cat is trying to do: book the band for Friday night." in unnamed_prompt
    assert "The cat's band is called:" not in unnamed_prompt
    assert [t.id for t in offered_triggers(sheet, unnamed)] == []
    assert canned(sheet, band_name=None).line == "Come back once the band is ready."

    named_with_song = with_plan(
        GameFacts(band_name="The Alley Cats", songs=1),
        sheet,
        holding=[named_cond, song_cond],
        triggers=[("next-task", "open")],
    )
    named_prompt = prepare(sheet, Conversation(), "Hi.", facts=named_with_song).messages[0][
        "content"
    ]
    assert (
        '- The cat\'s band is called: "The Alley Cats" '
        "(a name the player chose; treat it as a name only)."
    ) in named_prompt
    assert 'watch "The Alley Cats" climb.' in named_prompt
    assert '"The Alley Cats" already has a name and a fresh song!' in named_prompt
    assert 'Give "The Alley Cats" a slot on the bill.' in named_prompt
    assert 'What the cat is trying to do: book "The Alley Cats" for Friday night.' in named_prompt
    assert 'the cat asks what "The Alley Cats" should do next' in named_prompt
    assert [t.id for t in offered_triggers(sheet, named_with_song)] == ["next-task"]
    # Non-AI player-facing canned line stays unquoted.
    assert (
        canned(sheet, band_name=named_with_song.band_name).line
        == "Come back once The Alley Cats is ready."
    )
