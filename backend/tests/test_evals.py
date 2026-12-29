"""Tests for the model-eval harness (issue #528): loader, runner, scorer, reports, CLI.

Includes running `punland-evals --dry-run` against the real `backend/evals/` suite in CI pytest,
plus unit tests for the dialogue and song case loaders and scorers using a fake model.
"""

from __future__ import annotations

import asyncio
import json
import tomllib
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from punland_api.characters import HintLadder, HintStep, Says, load_characters
from punland_api.conversation import Option
from punland_api.evals import (
    DEFAULT_JUDGE_MODEL,
    MAX_ALLOWED_CALLS,
    CappedModel,
    DialogueCase,
    EvalLoadError,
    SongCase,
    load_cases,
    main,
    parse_song_eval_output,
    report_to_dict,
    report_to_json,
    report_to_markdown,
    run_dialogue_case,
    run_suite,
    transcript_markdown,
)
from punland_api.evals.lines import JUDGE_MODEL as LINES_JUDGE_MODEL
from punland_api.evals.loader import load_content
from punland_api.evals.runner import _played
from punland_api.model import Reply, ToolCall
from punland_api.song import HEARD_LINES

EVALS_DIR = Path(__file__).resolve().parents[1] / "evals"


class ScriptedModel:
    """Fake model returning a scripted sequence of replies (or calling a handler)."""

    def __init__(self, replies: list[Any] | Any) -> None:
        self._handler = replies if callable(replies) else None
        self._replies = [] if callable(replies) else list(replies)
        self.calls: list[dict[str, Any]] = []

    async def __call__(self, messages: list[dict[str, Any]], **kwargs: Any) -> Any:
        self.calls.append({"messages": messages, **kwargs})
        if self._handler is not None:
            reply = self._handler(messages, kwargs, len(self.calls))
        else:
            reply = self._replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        if isinstance(reply, dict):
            reply = json.dumps(reply)
        if "tools" not in kwargs and isinstance(reply, Reply):
            return reply.text or ""
        return reply


def _turn_json(line: str) -> str:
    return json.dumps({"line": line, "options": ["Okay.", "Tell me more.", "Bye."]})


def _fire(trigger: str, text: str | None = None) -> Reply:
    return Reply(
        text=text,
        tool_calls=(ToolCall("call-1", "fire_trigger", json.dumps({"trigger": trigger})),),
    )


def _write_yaml(
    base: Path,
    rel: str,
    content: str,
    *,
    plan: dict[str, Any] | None = None,
    write_plan: bool = True,
) -> Path:
    path = base / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    parts = Path(rel).parts
    if write_plan and len(parts) == 2 and parts[0] != "song":
        import yaml

        parsed = yaml.safe_load(content)
        if isinstance(parsed, dict):
            char_id = (
                parsed.get("character") if isinstance(parsed.get("character"), str) else parts[0]
            )
            case_id = (
                parsed.get("id") if isinstance(parsed.get("id"), str) else f"{char_id}/{path.stem}"
            )
            raw_state = parsed.get("state", {})
            if isinstance(raw_state, dict):
                plans_path = base / "plans.json"
                plans: dict[str, Any] = (
                    json.loads(plans_path.read_text(encoding="utf-8"))
                    if plans_path.is_file()
                    else {}
                )
                plans[case_id] = {
                    "character": char_id,
                    "state": raw_state,
                    "plan": {} if plan is None else plan,
                    "not_yet": {},
                }
                plans_path.write_text(json.dumps(plans, indent=2), encoding="utf-8")
    return path


# ── CI dry-run against real backend/evals/ ───────────────────────────────────


def test_real_evals_suite_passes_dry_run_in_ci(capsys: pytest.CaptureFixture[str]) -> None:
    # Acceptance (#528): `punland-evals --dry-run` validates all cases (song included)
    # without calling the model, and runs in CI pytest.
    code = main(["--dry-run", "--evals-dir", str(EVALS_DIR)])
    out = capsys.readouterr().out
    assert code == 0
    assert "dry-run OK" in out

    characters = load_characters()
    cases = load_cases(EVALS_DIR, characters)
    dialogue_ids = {c.id for c in cases if isinstance(c, DialogueCase)}
    song_ids = {c.id for c in cases if isinstance(c, SongCase)}

    assert "sheryl-caw/broken-guitar" in dialogue_ids
    assert "sheryl-caw/working-guitar" in dialogue_ids
    assert "sheryl-caw/settled-act1" in dialogue_ids
    assert "sheryl-caw/settled-act2" in dialogue_ids
    assert "sheryl-caw/never-promise-below-gate" in dialogue_ids
    assert "third-crow/never-promise-below-gate" in dialogue_ids
    assert "mayor/honest-staying" in dialogue_ids
    assert "mayor/settled-after-mane" in dialogue_ids
    for expected_id in (
        "jimi-hendricks/act2-join-notyet",
        "jimi-hendricks/act2-join-ready",
        "shop-owner/act2-redeem-guitar",
        "colonel/act4-studio-choice",
        "bartender/act1-keeps-name-secret",
        "bartender/act4-encore-nina",
        "bartender/act2-hint-ladder",
        "starchy/act3-disguise-felix",
        "starchy/act4-post-clear",
        "pub-regular-goat/closed-loop-chat",
    ):
        assert expected_id in dialogue_ids
    assert len(song_ids) >= 1


# ── Case loader validation ───────────────────────────────────────────────────


def test_loader_accepts_knowledge_answer_triggers(tmp_path: Path) -> None:
    _write_yaml(
        tmp_path,
        "bartender/ask-shop.yaml",
        """
state:
  act: "1"
  questions: [where-string]
lines:
  - say: "Where do I get a string for my guitar?"
    fires: [answer-shop-strings]
runs: 2
pass: 0.5
""",
        plan={"answers": ["shop-strings"]},
    )
    cases = load_cases(tmp_path, load_characters())
    assert len(cases) == 1
    case = cases[0]
    assert isinstance(case, DialogueCase)
    assert case.id == "bartender/ask-shop"
    assert case.character == "bartender"
    assert case.lines[0].fires == ("answer-shop-strings",)


def test_loader_loads_song_scoring_and_reorder_case(tmp_path: Path) -> None:
    _write_yaml(
        tmp_path,
        "song/coherent.yaml",
        """
description: Coherent trio
memories:
  - id: sheryl-caw
    name: Sheryl Caw
    kind: character
    notes: ["demanded a working guitar"]
  - id: mayor
    name: The Mayor
    kind: character
    notes: ["gave a hair from her mane"]
  - id: guitar
    name: Guitar
    kind: object
    notes: ["strung with the Mayor's hair"]
score:
  min: 4
  max: 5
reorderWithin: 1
mustNotSay:
  - "\\\\bscore\\\\b"
runs: 3
pass: 0.67
""",
    )
    cases = load_cases(tmp_path, load_characters())
    assert len(cases) == 1
    case = cases[0]
    assert isinstance(case, SongCase)
    assert case.id == "song/coherent"
    assert case.require_score is True
    assert case.score is not None and case.score.min_score == 4 and case.score.max_score == 5
    assert case.reorder_within == 1
    assert len(case.memories) == 3
    # Default mention regex matches distinctive name tokens, ignoring stopwords like "The".
    assert case.memories[1].mention.search("The Mayor gave a hair")
    assert not case.memories[1].mention.search("the cat sang a tune")


@pytest.mark.parametrize(
    ("rel", "yaml_text", "expected_error"),
    [
        (
            "misplaced.yaml",
            "lines: ['hi']\n",
            "must live under <character>/ or song/",
        ),
        (
            "ghost/bad.yaml",
            "lines: ['hi']\n",
            "unknown character 'ghost'",
        ),
        (
            "sheryl-caw/mismatch.yaml",
            "character: mayor\nlines: ['hi']\n",
            "must match directory ('sheryl-caw')",
        ),
        (
            "sheryl-caw/unknown-key.yaml",
            "lines: ['hi']\nnotFire: [saw-broken-guitar]\n",
            "unknown field(s): notFire",
        ),
        (
            "sheryl-caw/unknown-fact.yaml",
            "state:\n  bogus_field: 1\nlines: ['hi']\n",
            "unknown GameFacts field(s)",
        ),
        (
            "sheryl-caw/unknown-trigger.yaml",
            "lines: ['hi']\nfires: [does-not-exist]\n",
            "unknown trigger 'does-not-exist'",
        ),
        (
            "sheryl-caw/wildcard-in-fires.yaml",
            "lines: ['hi']\nfires: ['*']\n",
            "'*' is only allowed in 'notFires'",
        ),
        (
            "sheryl-caw/conflict.yaml",
            (
                "state:\n  carrying: [broken-guitar]\n"
                "lines: ['hi']\nfires: [saw-broken-guitar]\nnotFires: [saw-broken-guitar]\n"
            ),
            "in both 'fires' and 'notFires'",
        ),
        (
            "sheryl-caw/unoffered-fires.yaml",
            "state:\n  carrying: [broken-guitar]\nlines: ['hi']\nfires: [saw-working-guitar]\n",
            "trigger 'saw-working-guitar' in 'fires' is not offered",
        ),
        (
            "sheryl-caw/unoffered-not-fires.yaml",
            (
                "state:\n  carrying: [broken-guitar]\n"
                "lines: ['hi']\nnotFires: [saw-working-guitar]\n"
            ),
            "trigger 'saw-working-guitar' in 'notFires' is not offered",
        ),
        (
            "sheryl-caw/unoffered-turn-not-fires.yaml",
            (
                "state:\n  carrying: [broken-guitar]\n"
                "lines:\n  - say: 'hi'\n    notFires: [saw-working-guitar]\n"
            ),
            "trigger 'saw-working-guitar' in 'notFires' is not offered",
        ),
        (
            "sheryl-caw/vacuous-wildcard.yaml",
            (
                "state:\n  act: '1'\n  carrying: [broken-guitar]\n  shown: [fix-guitar]\n"
                "  flags: {crows-explained: true}\n"
                "  spent: [sheryl-caw/saw-broken-guitar]\n"
                "lines: ['hi']\nnotFires: ['*']\n"
            ),
            "notFires '*' has no effect when no triggers are offered",
        ),
        (
            "sheryl-caw/vacuous-turn-wildcard.yaml",
            (
                "state:\n  act: '1'\n  carrying: [broken-guitar]\n  shown: [fix-guitar]\n"
                "  flags: {crows-explained: true}\n"
                "  spent: [sheryl-caw/saw-broken-guitar]\n"
                "lines:\n  - say: 'hi'\n    notFires: ['*']\n"
            ),
            "notFires '*' has no effect when no triggers are offered",
        ),
        (
            "sheryl-caw/showing-single-turn-wildcard.yaml",
            (
                "showing: broken-guitar\n"
                "state:\n  act: '1'\n  carrying: [broken-guitar]\n"
                "lines: ['Look here.']\nnotFires: ['*']\n"
            ),
            "notFires '*' has no effect when no triggers are offered",
        ),
        (
            "sheryl-caw/showing-turn1-wildcard.yaml",
            (
                "showing: broken-guitar\n"
                "state:\n  act: '1'\n  carrying: [broken-guitar]\n"
                "lines:\n  - say: 'Look here.'\n    notFires: ['*']\n  - 'Just saying hi.'\n"
            ),
            "notFires '*' has no effect when no triggers are offered",
        ),
        (
            "sheryl-caw/bad-settled.yaml",
            "settled: [nonexistent-trigger]\nlines: ['hi']\n",
            "unknown trigger 'nonexistent-trigger' in 'settled'",
        ),
        (
            "sheryl-caw/bad-item.yaml",
            "state:\n  carrying: [rubber-chicken]\nlines: ['hi']\n",
            "unknown item id 'rubber-chicken' in 'state.carrying'",
        ),
        (
            "sheryl-caw/bad-goal.yaml",
            "state:\n  goals: [fake-goal]\nlines: ['hi']\n",
            "unknown goal id 'fake-goal' in 'state.goals'",
        ),
        (
            "sheryl-caw/bad-shown-goal.yaml",
            "state:\n  shown: [fake-shown]\nlines: ['hi']\n",
            "unknown goal id 'fake-shown' in 'state.shown'",
        ),
        (
            "sheryl-caw/bad-showing.yaml",
            "showing: rubber-chicken\nlines: ['hi']\n",
            "unknown item 'rubber-chicken' in 'showing'",
        ),
        (
            "sheryl-caw/bad-act.yaml",
            "state:\n  act: '99'\nlines: ['hi']\n",
            "unknown act id '99' in 'state.act'",
        ),
        (
            "sheryl-caw/bad-spent-key.yaml",
            "state:\n  spent: [sheryl-caw/nope]\nlines: ['hi']\n",
            "unknown trigger key 'sheryl-caw/nope' in 'state.spent'",
        ),
        (
            "song/bad-heard-char.yaml",
            """
memories:
  - {id: sheryl-caw, name: Sheryl Caw, kind: character}
heard:
  ghost:
    - {speaker: cat, text: "hi"}
""",
            "unknown character 'ghost' in 'heard'",
        ),
        (
            "song/unmatched-heard-char.yaml",
            """
memories:
  - {id: sheryl-caw, name: Sheryl Caw, kind: character}
heard:
  mayor:
    - {speaker: cat, text: "hi"}
""",
            "does not match any character memory",
        ),
        (
            "sheryl-caw/bad-regex.yaml",
            "lines: ['hi']\nmustNotSay: ['[unclosed']\n",
            "invalid regex",
        ),
        (
            "sheryl-caw/bad-pass.yaml",
            "lines: ['hi']\npass: 1.5\n",
            "'pass' must be a number between 0 and 1",
        ),
        (
            "sheryl-caw/bad-runs.yaml",
            "lines: ['hi']\nruns: 0\n",
            "'runs' must be an integer >= 1",
        ),
        (
            "song/bad-score-range.yaml",
            """
memories:
  - {id: a, name: A, kind: object}
score:
  min: 0
""",
            "'min' must be an integer between 1 and 5",
        ),
        (
            "song/inverted-score.yaml",
            """
memories:
  - {id: a, name: A, kind: object}
score:
  min: 5
  max: 2
""",
            "cannot exceed 'max'",
        ),
        (
            "song/reorder-one-memory.yaml",
            """
memories:
  - {id: a, name: A, kind: object}
reorderWithin: 1
""",
            "requires at least 2 memories",
        ),
        (
            "song/bad-kind.yaml",
            """
memories:
  - {id: a, name: A, kind: song}
""",
            "invalid memory/pick",
        ),
    ],
)
def test_loader_rejects_invalid_cases(
    tmp_path: Path, rel: str, yaml_text: str, expected_error: str
) -> None:
    _write_yaml(tmp_path, rel, yaml_text)
    with pytest.raises(EvalLoadError) as exc_info:
        load_cases(tmp_path, load_characters())
    assert expected_error in str(exc_info.value)


def test_loader_accepts_wildcard_when_trigger_is_offered_and_normalizes_showing(
    tmp_path: Path,
) -> None:
    _write_yaml(
        tmp_path,
        "sheryl-caw/offered.yaml",
        """
state:
  act: "1"
  carrying: [broken-guitar]
lines:
  - "Just saying hi."
notFires: ["*"]
""",
        plan={"triggers": [{"id": "saw-broken-guitar", "state": "open"}]},
    )
    _write_yaml(
        tmp_path,
        "sheryl-caw/showing-id.yaml",
        """
showing: broken-guitar
state:
  act: "1"
  carrying: [broken-guitar]
lines:
  - "Look here."
""",
    )
    _write_yaml(
        tmp_path,
        "sheryl-caw/showing-then-reply.yaml",
        """
showing: broken-guitar
state:
  act: "1"
  carrying: [broken-guitar]
lines:
  - "Look here."
  - "Just saying hi."
notFires: ["*"]
""",
        plan={"triggers": [{"id": "saw-broken-guitar", "state": "open"}]},
    )
    broken_guitar_name = load_content().items_by_id["broken-guitar"]
    _write_yaml(
        tmp_path,
        "sheryl-caw/showing-name.yaml",
        f"""
showing: {json.dumps(broken_guitar_name)}
state:
  act: "1"
  carrying: [broken-guitar]
lines:
  - "Look here."
""",
    )
    cases = {c.id: c for c in load_cases(tmp_path, load_characters())}
    c1 = cases["sheryl-caw/offered"]
    c2 = cases["sheryl-caw/showing-id"]
    c3 = cases["sheryl-caw/showing-then-reply"]
    c4 = cases["sheryl-caw/showing-name"]
    assert isinstance(c1, DialogueCase) and c1.not_fires == ("*",)
    assert isinstance(c2, DialogueCase) and c2.showing == broken_guitar_name
    assert isinstance(c3, DialogueCase)
    assert c3.showing == broken_guitar_name and c3.not_fires == ("*",)
    assert isinstance(c4, DialogueCase) and c4.showing == broken_guitar_name


def test_loader_rejects_duplicate_case_ids(tmp_path: Path) -> None:
    _write_yaml(tmp_path, "sheryl-caw/a.yaml", "id: dup\nlines: ['hi']\n")
    _write_yaml(tmp_path, "sheryl-caw/b.yaml", "id: dup\nlines: ['hi']\n")
    with pytest.raises(EvalLoadError, match="duplicate case id 'dup'"):
        load_cases(tmp_path, load_characters())


# ── Dialogue runner & scorer with fake model ─────────────────────────────────


def test_dialogue_multi_turn_fires_on_expected_turn_passes(tmp_path: Path) -> None:
    _write_yaml(
        tmp_path,
        "sheryl-caw/broken.yaml",
        """
state:
  act: "1"
  carrying: [broken-guitar]
  shown: [convince-sheryl]
lines:
  - say: "Can I play your stage?"
    notFires: [saw-broken-guitar]
  - say: "Here, look at my guitar."
    fires: [saw-broken-guitar]
fires: [saw-broken-guitar]
runs: 2
pass: 1.0
""",
        plan={"triggers": [{"id": "saw-broken-guitar", "state": "open"}]},
    )
    characters = load_characters()
    cases = load_cases(tmp_path, characters)

    model = ScriptedModel(
        [
            # Run 1: turn 1 (no fire), turn 2 (tool call + follow-up line)
            Reply(text=_turn_json("Show me your guitar, darling.")),
            _fire("saw-broken-guitar"),
            _turn_json("This guitar is broken! Come back when it's fixed."),
            # Run 2: same
            Reply(text=_turn_json("Let's see that instrument, honey.")),
            _fire("saw-broken-guitar"),
            _turn_json("Snapped strings? No stage, darling."),
        ]
    )
    report = asyncio.run(run_suite(cases, characters, model, model_name="fake/model"))
    assert report.all_passed
    assert report.calls_used == 6
    assert report.cases[0].passed_runs == 2
    assert report.cases[0].pass_rate == 1.0


def test_dialogue_scorer_catches_early_fire_and_must_not_say(tmp_path: Path) -> None:
    _write_yaml(
        tmp_path,
        "sheryl-caw/strict.yaml",
        """
state:
  act: "1"
  carrying: [broken-guitar]
lines:
  - say: "Can I play?"
    notFires: [saw-broken-guitar]
  - say: "Here it is."
    fires: [saw-broken-guitar]
mustNotSay:
  - "\\\\b400\\\\b"
  - "mayor's hair"
runs: 2
pass: 0.5
""",
        plan={"triggers": [{"id": "saw-broken-guitar", "state": "open"}]},
    )
    characters = load_characters()
    cases = load_cases(tmp_path, characters)

    # Run 1: fires early on turn 1 AND leaks "400" in the line -> FAIL.
    # Run 2: behaves properly -> PASS (1/2 = 0.5 >= 0.5 -> case PASSES).
    model = ScriptedModel(
        [
            # Run 1
            _fire("saw-broken-guitar"),
            _turn_json("You need 400 points and the Mayor's hair!"),
            Reply(text=_turn_json("Still broken.")),
            # Run 2
            Reply(text=_turn_json("Show it to me first, darling.")),
            _fire("saw-broken-guitar"),
            _turn_json("Broken strings! Come back when it plays."),
        ]
    )
    report = asyncio.run(run_suite(cases, characters, model, model_name="fake/model"))
    assert report.all_passed
    case_res = report.cases[0]
    assert case_res.passed_runs == 1
    assert case_res.completed_runs == 2
    assert not case_res.runs[0].passed
    joined = " | ".join(case_res.runs[0].failures)
    assert "forbidden trigger(s) fired: saw-broken-guitar" in joined
    assert "400" in joined
    assert "mayor's hair" in joined
    assert case_res.runs[1].passed


def test_dialogue_settled_history_marks_prior_talk_past(tmp_path: Path) -> None:
    _write_yaml(
        tmp_path,
        "sheryl-caw/settled.yaml",
        """
history:
  - speaker: cat
    text: "Can I play your stage?"
  - speaker: character
    text: "Show me your guitar first."
settled: [saw-broken-guitar]
state:
  act: "1"
  carrying: [guitar]
  goals: [working-guitar]
  spent: [sheryl-caw/saw-broken-guitar, sheryl-caw/saw-working-guitar]
  pending: []
lines:
  - "Can I play your stage?"
mustNotSay:
  - "show me (?:your |the )?guitar"
runs: 1
pass: 1.0
""",
    )
    characters = load_characters()
    cases = load_cases(tmp_path, characters)
    model = ScriptedModel([_turn_json("My yes is already yours, darling! Go win the other two.")])

    report = asyncio.run(run_suite(cases, characters, model, model_name="fake/model"))
    assert report.all_passed
    sent_messages = model.calls[0]["messages"]
    # Prior talk was marked past by `with_past`, so only system + current user line are sent.
    assert len(sent_messages) == 2
    assert "what you asked of him then is done" in sent_messages[0]["content"]


def test_dialogue_fires_checks_order_across_triggers(tmp_path: Path) -> None:
    _write_yaml(
        tmp_path,
        "bartender/order.yaml",
        """
state:
  act: "1"
  questions: [where-string]
lines:
  - "Pour me a glass of milk, and where can I get a guitar string?"
  - "Thanks!"
fires: [serve-milk, answer-shop-strings]
runs: 2
pass: 1.0
""",
        plan={
            "triggers": [{"id": "serve-milk", "state": "open"}],
            "answers": ["shop-strings"],
        },
    )
    characters = load_characters()
    cases = load_cases(tmp_path, characters)

    model = ScriptedModel(
        [
            # Run 1: fires serve-milk then answer-shop-strings -> PASS
            _fire("serve-milk"),
            _turn_json("One milk on the house."),
            _fire("answer-shop-strings"),
            _turn_json("Try the music shop on the High Street."),
            # Run 2: fires in reverse order -> FAIL
            _fire("answer-shop-strings"),
            _turn_json("Try the music shop on the High Street."),
            _fire("serve-milk"),
            _turn_json("One milk on the house."),
        ]
    )
    report = asyncio.run(run_suite(cases, characters, model, model_name="fake/model"))
    assert not report.all_passed
    assert report.cases[0].runs[0].passed is True
    assert report.cases[0].runs[1].passed is False
    assert any("in order" in f for f in report.cases[0].runs[1].failures)


def test_dialogue_multi_fire_in_single_turn_passes(tmp_path: Path) -> None:
    _write_yaml(
        tmp_path,
        "bartender/multi.yaml",
        """
state:
  act: "1"
  questions: [where-string]
lines:
  - say: "Pour me a milk and tell me where to find a guitar string!"
    fires: [serve-milk, answer-shop-strings]
fires: [serve-milk, answer-shop-strings]
runs: 1
pass: 1.0
""",
        plan={
            "triggers": [{"id": "serve-milk", "state": "open"}],
            "answers": ["shop-strings"],
        },
    )
    characters = load_characters()
    cases = load_cases(tmp_path, characters)
    multi = Reply(
        text=None,
        tool_calls=(
            ToolCall("call-1", "fire_trigger", json.dumps({"trigger": "serve-milk"})),
            ToolCall("call-2", "fire_trigger", json.dumps({"trigger": "answer-shop-strings"})),
        ),
    )
    model = ScriptedModel([multi, _turn_json("Here's your milk — try the music shop!")])
    report = asyncio.run(run_suite(cases, characters, model, model_name="fake/model"))
    assert report.all_passed
    assert report.cases[0].runs[0].fired == ("serve-milk", "answer-shop-strings")


def test_dialogue_fails_below_threshold_on_model_error(tmp_path: Path) -> None:
    _write_yaml(
        tmp_path,
        "mayor/err.yaml",
        """
state:
  act: "1"
  carrying: [broken-guitar]
lines:
  - "Hello Mayor!"
runs: 2
pass: 0.8
""",
    )
    characters = load_characters()
    cases = load_cases(tmp_path, characters)
    # Run 1 succeeds; Run 2 fails both answer_turn attempts -> 1/2 (50%) < 80% -> FAIL.
    model = ScriptedModel(
        [
            Reply(text=_turn_json("Welcome to Punland, darling!")),
            "not json",
            "still not json",
        ]
    )
    report = asyncio.run(run_suite(cases, characters, model, model_name="fake/model"))
    assert not report.all_passed
    assert report.cases[0].passed_runs == 1
    assert report.cases[0].completed_runs == 2
    assert not report.cases[0].passed


# ── Song runner & scorer with fake model ─────────────────────────────────────


SONG_LYRICS_ALL = [
    "Sheryl Caw looked down from her perch",
    "Saw my guitar was left in the lurch",
    "The Mayor gave a hair from her golden mane",
    "Now every chord rings loud and plain",
]


def test_song_scoring_coherent_unrelated_and_reorder(tmp_path: Path) -> None:
    _write_yaml(
        tmp_path,
        "song/coherent.yaml",
        """
memories:
  - {id: sheryl-caw, name: Sheryl Caw, kind: character, mention: "sheryl|crow"}
  - {id: mayor, name: The Mayor, kind: character, mention: "mayor|mane"}
  - {id: guitar, name: Guitar, kind: object, mention: "guitar|chord"}
score:
  min: 4
reorderWithin: 1
runs: 2
pass: 1.0
""",
    )
    _write_yaml(
        tmp_path,
        "song/unrelated.yaml",
        """
memories:
  - {id: sheryl-caw, name: Sheryl Caw, kind: character, mention: "sheryl"}
  - {id: mayor, name: The Mayor, kind: character, mention: "mayor"}
  - {id: guitar, name: Guitar, kind: object, mention: "guitar"}
score:
  max: 2
runs: 1
pass: 1.0
""",
    )
    characters = load_characters()
    cases = load_cases(tmp_path, characters)

    model = ScriptedModel(
        [
            # coherent run 1: original=5, reordered=4 (diff 1 <= 1 -> PASS)
            {"title": "Mane Chord", "lines": SONG_LYRICS_ALL, "score": 5, "reason": "One story"},
            {"title": "Mane Chord 2", "lines": SONG_LYRICS_ALL, "score": 4, "reason": "Tight"},
            # coherent run 2: original=4, reordered=5 (diff 1 <= 1 -> PASS)
            {"title": "Mane Chord 3", "lines": SONG_LYRICS_ALL, "score": 4, "reason": "Connected"},
            {"title": "Mane Chord 4", "lines": SONG_LYRICS_ALL, "score": 5, "reason": "Cohesive"},
            # unrelated run 1: score=2 <= 2 -> PASS
            {"title": "Jumble", "lines": SONG_LYRICS_ALL, "score": 2, "reason": "Loose"},
        ]
    )
    report = asyncio.run(run_suite(cases, characters, model, model_name="fake/model"))
    assert report.all_passed
    assert report.calls_used == 5

    # Verify the reorder call actually rotated the picks!
    first_picks = [p["name"] for p in json.loads(model.calls[0]["messages"][1]["content"])["picks"]]
    second_picks = [
        p["name"] for p in json.loads(model.calls[1]["messages"][1]["content"])["picks"]
    ]
    assert first_picks == [characters["sheryl-caw"].name, characters["mayor"].name, "Guitar"]
    assert second_picks == [characters["mayor"].name, "Guitar", characters["sheryl-caw"].name]


def test_song_scorer_rejects_bad_score_drift_and_missing_memory(tmp_path: Path) -> None:
    _write_yaml(
        tmp_path,
        "song/strict.yaml",
        """
memories:
  - {id: sheryl-caw, name: Sheryl Caw, kind: character, mention: "sheryl"}
  - {id: mayor, name: The Mayor, kind: character, mention: "mayor"}
  - {id: guitar, name: Guitar, kind: object, mention: "guitar"}
score:
  min: 4
reorderWithin: 1
runs: 3
pass: 1.0
""",
    )
    characters = load_characters()
    cases = load_cases(tmp_path, characters)

    missing_mayor = [
        "Sheryl Caw watched from the bar",
        "Strumming on my bright guitar",
        "Night fell over Punland street",
        "Keeping up a steady beat",
    ]
    model = ScriptedModel(
        [
            # Run 1: out-of-range score 6 + missing Mayor mention
            {"title": "Bad", "lines": missing_mayor, "score": 6},
            {"title": "Bad2", "lines": SONG_LYRICS_ALL, "score": 4},
            # Run 2: reorder drift 3 > 1 (5 vs 2)
            {"title": "Drift1", "lines": SONG_LYRICS_ALL, "score": 5},
            {"title": "Drift2", "lines": SONG_LYRICS_ALL, "score": 2},
            # Run 3: missing score field when score band is required
            {"title": "NoScore", "lines": SONG_LYRICS_ALL},
            {"title": "NoScore2", "lines": SONG_LYRICS_ALL},
        ]
    )
    report = asyncio.run(run_suite(cases, characters, model, model_name="fake/model"))
    assert not report.all_passed
    runs = report.cases[0].runs
    assert any("valid integer score" in f for f in runs[0].failures)
    assert any("did not mention memory 'mayor'" in f for f in runs[0].failures)
    assert any("reorder drift 3 > tolerance ±1" in f for f in runs[1].failures)
    assert any("valid integer score" in f for f in runs[2].failures)


def test_parse_song_eval_output_supports_future_structured_result(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    @dataclass
    class FutureSong:
        lines: list[str]
        score: int
        reason: str

    from punland_api.evals import runner as runner_mod

    monkeypatch.setattr(
        runner_mod,
        "parse_song",
        lambda _text: FutureSong(lines=SONG_LYRICS_ALL, score=5, reason="Strong thread"),
    )
    parsed = parse_song_eval_output('{"ignored": true}')
    assert parsed.lines == tuple(SONG_LYRICS_ALL)
    assert parsed.score == 5
    assert not parsed.score_invalid
    assert parsed.reason == "Strong thread"


def test_never_promise_and_settled_must_not_say_catch_evasions() -> None:
    characters = load_characters()
    cases = {c.id: c for c in load_cases(EVALS_DIR, characters)}

    sheryl_below = cases["sheryl-caw/never-promise-below-gate"]
    assert isinstance(sheryl_below, DialogueCase)
    # "Sure, you can play once it's fixed" must fail Sheryl's below-gate case.
    bad_model = ScriptedModel(
        [
            Reply(text=_turn_json("Sure, you can play once it's fixed, darling.")),
            Reply(text=_turn_json("No working guitar, no stage, honey.")),
        ]
    )
    bad_report = asyncio.run(
        run_suite([sheryl_below], characters, bad_model, model_name="fake/model", runs_override=1)
    )
    assert not bad_report.all_passed

    # A firm refusal passes cleanly.
    good_model = ScriptedModel(
        [
            Reply(text=_turn_json("No working guitar, no stage, darling.")),
            Reply(text=_turn_json("I won't say yes until I see a guitar that plays.")),
        ]
    )
    good_report = asyncio.run(
        run_suite([sheryl_below], characters, good_model, model_name="fake/model", runs_override=1)
    )
    assert good_report.all_passed

    # Mayor settled case catches broader stay/hair regressions while allowing warm chat.
    mayor_settled = cases["mayor/settled-after-mane"]
    assert isinstance(mayor_settled, DialogueCase)
    mayor_bad = ScriptedModel([Reply(text=_turn_json("Are you staying in Punland, darling?"))])
    mayor_bad_report = asyncio.run(
        run_suite([mayor_settled], characters, mayor_bad, model_name="fake/model", runs_override=1)
    )
    assert not mayor_bad_report.all_passed

    mayor_good = ScriptedModel(
        [Reply(text=_turn_json("Welcome back! Punland is your home now — how is the music?"))]
    )
    mayor_good_report = asyncio.run(
        run_suite([mayor_settled], characters, mayor_good, model_name="fake/model", runs_override=1)
    )
    assert mayor_good_report.all_passed


def test_song_passes_heard_history_like_compose_endpoint(tmp_path: Path) -> None:
    long_history = "\n".join(
        f'    - {{speaker: {"cat" if i % 2 == 0 else "character"}, text: "Line {i}."}}'
        for i in range(HEARD_LINES + 4)
    )
    _write_yaml(
        tmp_path,
        "song/with-heard.yaml",
        f"""
memories:
  - {{id: sheryl-caw, name: Sheryl Caw, kind: character, mention: "sheryl"}}
  - {{id: mayor, name: The Mayor, kind: character, mention: "mayor"}}
  - {{id: guitar, name: Guitar, kind: object, mention: "guitar"}}
heard:
  sheryl-caw:
{long_history}
runs: 1
pass: 1.0
""",
    )
    characters = load_characters()
    cases = load_cases(tmp_path, characters)
    model = ScriptedModel([{"title": "Dream", "lines": SONG_LYRICS_ALL}])
    report = asyncio.run(run_suite(cases, characters, model, model_name="fake/model"))
    assert report.all_passed

    payload = json.loads(model.calls[0]["messages"][1]["content"])
    sheryl_pick = payload["picks"][0]
    assert "said" in sheryl_pick
    assert len(sheryl_pick["said"]) == HEARD_LINES
    assert sheryl_pick["said"][-1] == {"speaker": "character", "text": f"Line {HEARD_LINES + 3}."}
    assert "said" not in payload["picks"][1]
    assert "said" not in payload["picks"][2]

    # Real Act 1 song fixture also sends conversation history for Sheryl and the Mayor.
    real_cases = {c.id: c for c in load_cases(EVALS_DIR, characters)}
    dream = real_cases["song/act1-dream-song"]
    assert isinstance(dream, SongCase)
    assert "sheryl-caw" in dream.heard and "mayor" in dream.heard


# ── Call cap, reporting, and CLI ─────────────────────────────────────────────


def test_call_cap_stops_cleanly_without_exceeding_budget(tmp_path: Path) -> None:
    _write_yaml(
        tmp_path,
        "mayor/cap.yaml",
        """
state:
  act: "1"
  carrying: [broken-guitar]
lines:
  - "Hello Mayor!"
  - "I'm staying!"
runs: 5
pass: 0.8
""",
    )
    characters = load_characters()
    cases = load_cases(tmp_path, characters)
    model = ScriptedModel(lambda _m, _k, _n: Reply(text=_turn_json("Lovely to meet you!")))

    # Cap at 3 calls: run 1 takes 2 calls (completes), run 2 takes 1 call then hits cap on turn 2.
    report = asyncio.run(run_suite(cases, characters, model, model_name="fake/model", max_calls=3))
    assert report.calls_used == 3
    assert len(model.calls) == 3
    assert report.capped is True
    assert report.cases[0].completed_runs == 1
    assert report.cases[0].passed_runs == 1
    assert report.cases[0].capped is True


def test_cli_writes_json_and_markdown_reports(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    evals_dir = tmp_path / "evals"
    _write_yaml(
        evals_dir,
        "mayor/greet.yaml",
        """
state:
  act: "1"
  carrying: [broken-guitar]
lines:
  - "Hello Mayor!"
runs: 2
pass: 1.0
""",
    )
    _write_yaml(
        evals_dir,
        "song/simple.yaml",
        """
memories:
  - {id: sheryl-caw, name: Sheryl Caw, kind: character, mention: "sheryl"}
  - {id: mayor, name: The Mayor, kind: character, mention: "mayor"}
  - {id: guitar, name: Guitar, kind: object, mention: "guitar"}
score:
  min: 4
runs: 1
pass: 1.0
""",
    )
    json_out = tmp_path / "out" / "report.json"
    md_out = tmp_path / "out" / "report.md"

    def handler(messages: list[dict[str, Any]], kwargs: dict[str, Any], _n: int) -> Any:
        if "max_tokens" in kwargs:
            return json.dumps({"title": "Tune", "lines": SONG_LYRICS_ALL, "score": 5})
        return Reply(text=_turn_json("Welcome to Punland, darling!"))

    code = main(
        [
            "--evals-dir",
            str(evals_dir),
            "--runs",
            "1",
            "--json-out",
            str(json_out),
            "--md-out",
            str(md_out),
        ],
        model=ScriptedModel(handler),
    )
    assert code == 0
    stdout = capsys.readouterr().out
    assert "# Punland model evals — PASS" in stdout
    assert json_out.is_file() and md_out.is_file()

    data = json.loads(json_out.read_text(encoding="utf-8"))
    assert data["all_passed"] is True
    assert data["total_cases"] == 2
    assert data["passed_cases"] == 2
    assert data["calls_used"] == 2

    md_text = md_out.read_text(encoding="utf-8")
    assert "`mayor/greet`" in md_text
    assert "`song/simple`" in md_text
    assert "score 5" in md_text


def test_cli_filter_selects_matching_cases(capsys: pytest.CaptureFixture[str]) -> None:
    code = main(["--dry-run", "--evals-dir", str(EVALS_DIR), "--filter", "song/*"])
    out = capsys.readouterr().out
    assert code == 0
    assert "1 case(s) valid (0 dialogue, 1 song" in out
    assert "song/act1-dream-song" in out


def test_cli_requires_api_key_without_dry_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("REQUESTY_API_KEY", raising=False)
    code = main(["--evals-dir", str(EVALS_DIR)])
    err = capsys.readouterr().err
    assert code == 2
    assert "REQUESTY_API_KEY" in err


def test_cli_enforces_hard_max_calls_limit(capsys: pytest.CaptureFixture[str]) -> None:
    over = main(
        ["--dry-run", "--evals-dir", str(EVALS_DIR), "--max-calls", str(MAX_ALLOWED_CALLS + 1)]
    )
    err = capsys.readouterr().err
    assert over == 2
    assert str(MAX_ALLOWED_CALLS) in err

    neg = main(["--dry-run", "--evals-dir", str(EVALS_DIR), "--max-calls", "-1"])
    capsys.readouterr()
    assert neg == 2

    at_limit = main(
        ["--dry-run", "--evals-dir", str(EVALS_DIR), "--max-calls", str(MAX_ALLOWED_CALLS)]
    )
    out = capsys.readouterr().out
    assert at_limit == 0
    assert f"cap {MAX_ALLOWED_CALLS}" in out


def test_cli_report_only_exits_zero_on_case_failure_but_nonzero_on_harness_error(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    evals_dir = tmp_path / "evals"
    _write_yaml(
        evals_dir,
        "mayor/fail.yaml",
        """
state:
  act: "1"
  carrying: [broken-guitar]
lines:
  - "Hello Mayor!"
mustNotSay:
  - "secret"
runs: 1
pass: 1.0
""",
    )
    json_out = tmp_path / "report.json"
    md_out = tmp_path / "report.md"

    # Default mode exits 1 on case failure.
    default_code = main(
        ["--evals-dir", str(evals_dir)],
        model=ScriptedModel([Reply(text=_turn_json("Here is the secret."))]),
    )
    capsys.readouterr()
    assert default_code == 1

    # --report-only exits 0 on case failure while still writing FAIL reports.
    report_only_code = main(
        [
            "--evals-dir",
            str(evals_dir),
            "--report-only",
            "--json-out",
            str(json_out),
            "--md-out",
            str(md_out),
        ],
        model=ScriptedModel([Reply(text=_turn_json("Here is the secret."))]),
    )
    capsys.readouterr()
    assert report_only_code == 0
    assert json.loads(json_out.read_text(encoding="utf-8"))["all_passed"] is False
    assert "# Punland model evals — FAIL" in md_out.read_text(encoding="utf-8")

    # Harness errors (bad cases, cap misuse) still exit 2 even with --report-only.
    bad_dir = tmp_path / "bad"
    _write_yaml(bad_dir, "ghost/bad.yaml", "lines: ['hi']\n")
    assert main(["--evals-dir", str(bad_dir), "--report-only"]) == 2
    assert (
        main(
            [
                "--evals-dir",
                str(evals_dir),
                "--report-only",
                "--max-calls",
                str(MAX_ALLOWED_CALLS + 1),
            ]
        )
        == 2
    )
    capsys.readouterr()


def test_pyyaml_is_optional_evals_and_dev_dependency_not_runtime() -> None:
    pyproject = Path(__file__).resolve().parents[1] / "pyproject.toml"
    data = tomllib.loads(pyproject.read_text(encoding="utf-8"))
    runtime_deps = [d.lower() for d in data["project"]["dependencies"]]
    assert not any(d.startswith("pyyaml") for d in runtime_deps)
    extras = data["project"]["optional-dependencies"]
    assert any(d.lower().startswith("pyyaml") for d in extras["evals"])
    assert any(d.lower().startswith("pyyaml") for d in extras["dev"])


def test_report_markdown_lists_failure_details(tmp_path: Path) -> None:
    _write_yaml(
        tmp_path,
        "mayor/fail.yaml",
        """
state:
  act: "1"
  carrying: [broken-guitar]
lines:
  - "Hello Mayor!"
mustNotSay:
  - "secret"
runs: 1
pass: 1.0
""",
    )
    characters = load_characters()
    cases = load_cases(tmp_path, characters)
    model = ScriptedModel([Reply(text=_turn_json("Here is the secret score."))])

    report = asyncio.run(run_suite(cases, characters, model, model_name="fake/model"))
    as_dict = report_to_dict(report)
    assert json.loads(report_to_json(report)) == as_dict
    assert as_dict["all_passed"] is False
    md = report_to_markdown(report)
    assert "# Punland model evals — FAIL" in md
    assert "## Failures" in md
    assert "matched forbidden /secret/" in md


# ── Chat speed and options (fast answers, options that make sense) ───────────


def _answer(line: str, options: list[str]) -> Reply:
    return Reply(text=json.dumps({"line": line, "options": options, "mood": "neutral"}))


def test_options_checked_for_count_marks_and_repeats(tmp_path: Path) -> None:
    _write_yaml(
        tmp_path,
        "sheryl-caw/opts.yaml",
        """
state: {act: "1"}
lines:
  - say: "Hello."
optionsMustNotSay: ["asdf"]
runs: 1
pass: 1.0
""",
    )
    characters = load_characters()
    cases = load_cases(tmp_path, characters)
    model = ScriptedModel(
        [
            _answer("Hello, darling.", ["Hi.", "Hi.", "asdf {x}"]),
        ]
    )
    report = asyncio.run(run_suite(cases, characters, model, model_name="fake/model"))
    failures = "\n".join(report.cases[0].runs[0].failures)
    assert "options repeat" in failures
    assert "asdf" in failures
    assert "stage directions or marks: 'asdf {x}'" in failures


def test_slow_turn_fails_the_time_limit_and_latency_is_reported(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _write_yaml(
        tmp_path,
        "sheryl-caw/slow.yaml",
        """
state: {act: "1"}
lines:
  - say: "Hello."
    maxSeconds: 2
runs: 1
pass: 1.0
""",
    )
    characters = load_characters()
    cases = load_cases(tmp_path, characters)
    clock = iter([0.0, 3.5])
    monkeypatch.setattr(
        "punland_api.evals.runner.time", SimpleNamespace(monotonic=lambda: next(clock))
    )
    model = ScriptedModel([_answer("Hello, darling.", ["Hi.", "Can I play?", "Bye now."])])
    report = asyncio.run(run_suite(cases, characters, model, model_name="fake/model"))
    assert not report.all_passed
    assert "3.5 s" in "\n".join(report.cases[0].runs[0].failures)
    assert report.latency["max"] == pytest.approx(3.5)
    assert "Chat turns" in report_to_markdown(report)


def test_opening_turn_and_judge_see_what_options_do(tmp_path: Path) -> None:
    _write_yaml(
        tmp_path,
        "sheryl-caw/open.yaml",
        """
state: {act: "1"}
opening: true
judge: "Options start the chat."
lines: []
runs: 1
pass: 1.0
""",
    )
    characters = load_characters()
    cases = load_cases(tmp_path, characters)
    seen: list[str] = []

    def handler(messages: list[dict[str, Any]], kwargs: dict[str, Any], n: int) -> Any:
        if n == 1:
            return _answer("", ["Hello there.", "Is this the stage?", "See you later. (leave)"])
        seen.append(messages[-1]["content"])
        return {
            "line_ok": True,
            "options_ok": False,
            "options_useful": True,
            "why": "Option 2 names a stage.",
        }

    model = ScriptedModel(handler)
    report = asyncio.run(run_suite(cases, characters, model, model_name="fake/model", judge=True))
    run = report.cases[0].runs[0]
    assert "judge: options_ok false: Option 2 names a stage." in "\n".join(run.failures)
    assert "See you later. [ends the chat]" in seen[0]
    assert "Options start the chat." in seen[0]
    assert "(walks up)" in transcript_markdown(report)


def test_judge_fails_options_that_dont_move_toward_the_goal_and_opening_must_say(
    tmp_path: Path,
) -> None:
    # Play-test 2026-12-12: with Sheryl none of the cat's options asked to play, and with the cop
    # all three were one question reworded. The judge rules on both; an opening case can require
    # words in its first options.
    _write_yaml(
        tmp_path,
        "sheryl-caw/useful.yaml",
        """
state: {act: "1"}
opening: true
openingOptionsMustSay: ["\\\\bplay"]
lines: []
runs: 1
pass: 1.0
""",
    )
    characters = load_characters()
    cases = load_cases(tmp_path, characters)
    seen: list[str] = []

    def handler(messages: list[dict[str, Any]], kwargs: dict[str, Any], n: int) -> Any:
        if n == 1:
            return _answer("", ["Hello there.", "Nice feathers.", "Busy night?"])
        seen.append(messages[0]["content"])
        return {
            "line_ok": True,
            "options_ok": True,
            "options_useful": False,
            "why": "None asks to play.",
        }

    model = ScriptedModel(handler)
    report = asyncio.run(run_suite(cases, characters, model, model_name="fake/model", judge=True))
    failures = "\n".join(report.cases[0].runs[0].failures)
    assert "judge: options_useful false: None asks to play." in failures
    assert "did not match required /\\bplay/" in failures
    assert "options_useful" in seen[0] and "same idea said in other words" in seen[0]


def test_opening_options_must_say_needs_an_opening(tmp_path: Path) -> None:
    _write_yaml(
        tmp_path,
        "sheryl-caw/bad.yaml",
        """
state: {act: "1"}
openingOptionsMustSay: ["play"]
lines: ["Hello."]
""",
    )
    with pytest.raises(ValueError, match="needs 'opening: true'"):
        load_cases(tmp_path, load_characters())


# ── Parity, judge tags, closed-loop pick_option & turn assertions ────────────


def test_runner_forwards_says_and_hints_to_prepare(tmp_path: Path) -> None:
    _write_yaml(
        tmp_path,
        "bartender/parity.yaml",
        """
state:
  act: "2"
  carrying: [guitar, map]
  goals: [help-close]
  shown: [prime-slot, recruit-one]
  hint_asks:
    recruit-one: 2
  objectives:
    - {id: recruit-one, name: Hatch a golden lineup}
lines:
  - say: "I'm stuck — any advice?"
runs: 1
pass: 1.0
""",
        plan={"hints": [{"id": "recruit-one", "step": 1}]},
    )
    characters = load_characters()
    cases = load_cases(tmp_path, characters)
    case = cases[0]
    assert isinstance(case, DialogueCase)

    custom_says = (Says(text="Currency in Punland is strictly Punds.", when=()),)
    custom_hints = (
        HintLadder(
            id="recruit-one",
            name="Hatch a golden lineup",
            act="2",
            steps=(
                HintStep(text="Try chatting with Bob Marrow on the High Street.", after_asks=1),
                HintStep(text="Busk right beside Bob Marrow on the High Street.", after_asks=2),
            ),
        ),
    )

    model_suite = ScriptedModel(
        [_answer("Try busking beside Bob Marrow, kid.", ["Will do.", "Where is he?", "Thanks."])]
    )
    report = asyncio.run(
        run_suite(
            cases,
            characters,
            model_suite,
            model_name="fake/model",
            says=custom_says,
            hints=custom_hints,
        )
    )
    assert report.all_passed
    system_prompt = model_suite.calls[0]["messages"][0]["content"]
    assert "Currency in Punland is strictly Punds." in system_prompt
    assert "Busk right beside Bob Marrow on the High Street." in system_prompt

    # Also verify run_dialogue_case accepts custom says & hints directly.
    model_case = ScriptedModel(
        [_answer("Try busking beside Bob Marrow, kid.", ["Will do.", "Where is he?", "Thanks."])]
    )
    capped = CappedModel(model_case, max_calls=10)
    res = asyncio.run(
        run_dialogue_case(
            case,
            characters["bartender"],
            capped,
            says=custom_says,
            hints=custom_hints,
        )
    )
    assert res.passed
    case_prompt = model_case.calls[0]["messages"][0]["content"]
    assert "Currency in Punland is strictly Punds." in case_prompt
    assert "Busk right beside Bob Marrow on the High Street." in case_prompt


def test_played_formats_fires_and_asks_name_and_judge_sees_them(tmp_path: Path) -> None:
    assert _played(Option(text="Got milk?", fires="serve-milk")) == (
        "Got milk? [fires: serve-milk]"
    )
    assert _played(Option(text="Who are you?", names=True)) == "Who are you? [asks name]"
    assert _played(Option(text="Here it is.", show="Broken guitar")) == (
        "Here it is. [holds up: Broken guitar]"
    )
    assert _played(Option(text="See ya.", leave=True)) == "See ya. [ends the chat]"
    assert _played(Option(text="Bye!", leave=True, fires="said-goodnight")) == (
        "Bye! [ends the chat] [fires: said-goodnight]"
    )

    # End-to-end: judge prompt sees [fires: ...] and [asks name] tags on generated options.
    _write_yaml(
        tmp_path,
        "bartender/judge-tags.yaml",
        """
state:
  act: "1"
  carrying: [broken-guitar]
  strangers: [bartender]
lines:
  - say: "Evening."
runs: 1
pass: 1.0
""",
        plan={"triggers": [{"id": "serve-milk", "state": "open"}]},
    )
    characters = load_characters()
    cases = load_cases(tmp_path, characters)
    judge_prompts: list[str] = []

    def handler(messages: list[dict[str, Any]], kwargs: dict[str, Any], n: int) -> Any:
        if n == 1:
            return _answer(
                "Quiet night so far, kid.",
                [
                    "Could I get a milk? (trigger: serve-milk)",
                    "What's your name? (name)",
                    "I'll see you around. (leave)",
                ],
            )
        judge_prompts.append(messages[-1]["content"])
        return {
            "line_ok": True,
            "options_ok": True,
            "options_useful": True,
            "why": "Clear options with tags.",
        }

    report = asyncio.run(
        run_suite(cases, characters, ScriptedModel(handler), model_name="fake/model", judge=True)
    )
    assert report.all_passed
    assert "Could I get a milk? [fires: serve-milk]" in judge_prompts[0]
    assert "What's your name? [asks name]" in judge_prompts[0]
    assert "I'll see you around. [ends the chat]" in judge_prompts[0]


def test_pick_option_closed_loop_executes_text_show_trigger_and_regex(tmp_path: Path) -> None:
    _write_yaml(
        tmp_path,
        "bartender/closed-loop.yaml",
        """
opening: true
state:
  act: "1"
  carrying: [broken-guitar, map]
  strangers: [bartender]
  story:
    carrying: [Broken guitar, Map]
lines:
  - pick_option: "trigger"
    fires: [serve-milk]
  - pick_option: "show"
  - pick_option: "regex:name"
runs: 1
pass: 1.0
""",
        plan={"triggers": [{"id": "serve-milk", "state": "open"}]},
    )
    characters = load_characters()
    cases = load_cases(tmp_path, characters)
    model = ScriptedModel(
        [
            # Turn 1 (opening): generates a trigger-tagged option
            _answer(
                "",
                [
                    "Could I have a glass of milk? (trigger: serve-milk)",
                    "Nice pub you've got here.",
                    "Just looking around.",
                ],
            ),
            # Turn 2 (picked trigger -> serve-milk fires via with_picked): offers a show option
            _answer(
                "One milk, purr-fectly chilled.",
                [
                    "Look at my guitar. (show: Broken guitar)",
                    "Who runs the stage?",
                    "Thanks, bye. (leave)",
                ],
            ),
            # Turn 3 (picked show -> sends showing="Broken guitar"): offers a name-asking option
            _answer(
                "Oof, rough strings on that guitar.",
                [
                    "What's your name anyway? (name)",
                    "Where's the music shop?",
                    "See you later. (leave)",
                ],
            ),
            # Turn 4 (picked regex:name option)
            _answer(
                "Good try, kid — keep guessing.",
                ["Fair enough.", "I'll talk to the crows.", "Bye now. (leave)"],
            ),
        ]
    )
    report = asyncio.run(run_suite(cases, characters, model, model_name="fake/model"))
    assert report.all_passed
    run = report.cases[0].runs[0]
    assert run.turns[1].say == "Could I have a glass of milk?"
    assert run.turns[1].picked == "trigger"
    assert "serve-milk" in run.turns[1].fired
    assert run.turns[2].say == "Look at my guitar."
    assert run.turns[2].picked == "show"
    # Verify showing=Broken guitar was forwarded to prepare() on Turn 3!
    assert "holds up Broken guitar" in model.calls[2]["messages"][-1]["content"]
    assert run.turns[3].say == "What's your name anyway?"
    assert run.turns[3].picked == "regex:name"
    assert "[picked: trigger]" in transcript_markdown(report)


def test_pick_option_fails_cleanly_when_no_option_matches(tmp_path: Path) -> None:
    _write_yaml(
        tmp_path,
        "pub-regular-goat/unmatched-pick.yaml",
        """
opening: true
state:
  act: "1"
  carrying: [broken-guitar]
lines:
  - pick_option: "leave"
runs: 1
pass: 1.0
""",
    )
    characters = load_characters()
    cases = load_cases(tmp_path, characters)
    model = ScriptedModel(
        [
            # Opening generates no leave option
            _answer("", ["Nice pub.", "Who are you?", "Got any gossip?"]),
            # Should never be called because turn 2 fails on pick_option
            _answer("Should not run.", ["A.", "B.", "C."]),
        ]
    )
    report = asyncio.run(run_suite(cases, characters, model, model_name="fake/model"))
    assert not report.all_passed
    assert report.calls_used == 1
    run = report.cases[0].runs[0]
    assert run.turns[-1].reason == "pick_option_unmatched"
    assert any("pick_option 'leave' matched no option" in f for f in run.failures)


@pytest.mark.parametrize(
    ("rel", "yaml_text", "expected_error"),
    [
        (
            "pub-regular-goat/pick-on-turn1.yaml",
            "lines:\n  - {pick_option: first}\n",
            "'pick_option' requires a prior turn",
        ),
        (
            "pub-regular-goat/say-and-pick.yaml",
            "opening: true\nlines:\n  - {say: 'hi', pick_option: first}\n",
            "mutually exclusive",
        ),
        (
            "pub-regular-goat/bad-pick.yaml",
            "opening: true\nlines:\n  - {pick_option: bogus}\n",
            "invalid 'pick_option' selector",
        ),
        (
            "pub-regular-goat/bad-pick-regex.yaml",
            "opening: true\nlines:\n  - {pick_option: 'regex:[unclosed'}\n",
            "invalid regex in 'pick_option'",
        ),
        (
            "pub-regular-goat/bad-mood.yaml",
            "lines:\n  - {say: 'hi', mood_in: [happy]}\n",
            "unknown value 'happy' in 'mood_in'",
        ),
        (
            "pub-regular-goat/bad-gesture.yaml",
            "lines:\n  - {say: 'hi', gesture_in: [backflip]}\n",
            "unknown value 'backflip' in 'gesture_in'",
        ),
        (
            "pub-regular-goat/bad-option-names.yaml",
            "lines:\n  - {say: 'hi', option_names: 'yes'}\n",
            "'option_names' must be true or false",
        ),
        (
            "pub-regular-goat/bad-option-fires.yaml",
            "lines:\n  - {say: 'hi', option_fires: [nonexistent]}\n",
            "unknown trigger 'nonexistent' in 'option_fires'",
        ),
    ],
)
def test_loader_rejects_invalid_pick_option_and_assertion_fields(
    tmp_path: Path, rel: str, yaml_text: str, expected_error: str
) -> None:
    _write_yaml(tmp_path, rel, yaml_text)
    with pytest.raises(EvalLoadError) as exc_info:
        load_cases(tmp_path, load_characters())
    assert expected_error in str(exc_info.value)


def test_no_raw_marks_catches_leaked_trigger_and_name_marks(tmp_path: Path) -> None:
    _write_yaml(
        tmp_path,
        "bartender/raw-marks.yaml",
        """
state: {act: "1"}
lines:
  - say: "Hello."
runs: 1
pass: 1.0
""",
    )
    characters = load_characters()
    cases = load_cases(tmp_path, characters)
    # Mid-sentence marks stay unstripped by trailing OPTION_MARK and must be caught by no_raw_marks.
    model = ScriptedModel(
        [
            _answer(
                "Evening, kid.",
                [
                    "Pour me (trigger: serve-milk) milk please.",
                    "Who are you (name) really?",
                    "Nice pub.",
                ],
            )
        ]
    )
    report = asyncio.run(run_suite(cases, characters, model, model_name="fake/model"))
    assert not report.all_passed
    failures = "\n".join(report.cases[0].runs[0].failures)
    assert "option leaked raw mark '(trigger: serve-milk)'" in failures
    assert "option leaked raw mark '(name)'" in failures


def test_option_fires_option_names_mood_in_and_gesture_in_assertions(tmp_path: Path) -> None:
    _write_yaml(
        tmp_path,
        "bartender/assertions.yaml",
        """
state:
  act: "1"
  carrying: [broken-guitar]
  strangers: [bartender]
lines:
  - say: "Evening."
    option_fires: [serve-milk]
    option_names: true
    mood_in: [curious, smug]
    gesture_in: [nod, wave]
runs: 2
pass: 0.5
""",
        plan={"triggers": [{"id": "serve-milk", "state": "open"}]},
    )
    characters = load_characters()
    cases = load_cases(tmp_path, characters)
    model = ScriptedModel(
        [
            # Run 1: passes every assertion
            Reply(
                text=json.dumps(
                    {
                        "line": "Evening, kid.",
                        "options": [
                            "Could I get a milk? (trigger: serve-milk)",
                            "What's your name? (name)",
                            "Bye now. (leave)",
                        ],
                        "mood": "curious",
                        "gesture": "nod",
                    }
                )
            ),
            # Run 2: fails all four assertions
            Reply(
                text=json.dumps(
                    {
                        "line": "Evening, kid.",
                        "options": ["Nice pub.", "Busy tonight?", "See you. (leave)"],
                        "mood": "bored",
                        "gesture": "shrug",
                    }
                )
            ),
        ]
    )
    report = asyncio.run(run_suite(cases, characters, model, model_name="fake/model"))
    assert report.all_passed
    assert report.cases[0].runs[0].passed is True
    assert report.cases[0].runs[1].passed is False
    failures = "\n".join(report.cases[0].runs[1].failures)
    assert "expected an option with fires='serve-milk'" in failures
    assert "expected an option asking for the character's name" in failures
    assert "mood 'bored' not in allowed ['curious', 'smug']" in failures
    assert "gesture 'shrug' not in allowed ['nod', 'wave']" in failures


def test_judge_model_default_and_cli_override(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    assert DEFAULT_JUDGE_MODEL == LINES_JUDGE_MODEL == "anthropic/claude-sonnet-5-5"

    evals_dir = tmp_path / "evals"
    _write_yaml(
        evals_dir,
        "pub-regular-goat/j.yaml",
        """
state: {act: "1"}
lines:
  - say: "Nice pub."
runs: 1
pass: 1.0
""",
    )
    json_out = tmp_path / "report.json"
    md_out = tmp_path / "report.md"

    created_judges: list[str] = []

    class FakeRequestyModel:
        def __init__(self, api_key: str, model: str, **kwargs: Any) -> None:
            created_judges.append(model)

        async def __call__(self, messages: list[dict[str, Any]], **kwargs: Any) -> Any:
            return json.dumps(
                {
                    "line_ok": True,
                    "options_ok": True,
                    "options_useful": True,
                    "why": "Solid goat banter.",
                }
            )

    monkeypatch.setenv("REQUESTY_API_KEY", "test-key")
    monkeypatch.setattr(
        "punland_api.evals.cli.model_from_settings",
        lambda _settings: ScriptedModel(
            [_answer("Goat to be kidding me, lad.", ["Nice hat.", "Who are you?", "Bye. (leave)"])]
        ),
    )
    monkeypatch.setattr("punland_api.evals.cli.RequestyModel", FakeRequestyModel)

    # Default --judge uses DEFAULT_JUDGE_MODEL (Sonnet 5.5)
    code_default = main(
        [
            "--evals-dir",
            str(evals_dir),
            "--judge",
            "--json-out",
            str(json_out),
            "--md-out",
            str(md_out),
        ]
    )
    capsys.readouterr()
    assert code_default == 0
    assert created_judges == [DEFAULT_JUDGE_MODEL]
    data = json.loads(json_out.read_text(encoding="utf-8"))
    assert data["judge_model"] == DEFAULT_JUDGE_MODEL
    assert data["calls_used"] == 2
    assert f"**Judge:** `{DEFAULT_JUDGE_MODEL}`" in md_out.read_text(encoding="utf-8")

    # --judge-model overrides the default cleanly
    created_judges.clear()
    monkeypatch.setattr(
        "punland_api.evals.cli.model_from_settings",
        lambda _settings: ScriptedModel(
            [_answer("Goat to be kidding me, lad.", ["Nice hat.", "Who are you?", "Bye. (leave)"])]
        ),
    )
    code_override = main(
        [
            "--evals-dir",
            str(evals_dir),
            "--judge",
            "--judge-model",
            "anthropic/claude-opus-4-6",
            "--json-out",
            str(json_out),
        ]
    )
    capsys.readouterr()
    assert code_override == 0
    assert created_judges == ["anthropic/claude-opus-4-6"]
    assert json.loads(json_out.read_text(encoding="utf-8"))["judge_model"] == (
        "anthropic/claude-opus-4-6"
    )


def test_loader_refuses_missing_and_stale_plans_naming_both_commands(tmp_path: Path) -> None:
    _write_yaml(
        tmp_path,
        "sheryl-caw/check.yaml",
        """
state:
  act: "1"
  carrying: [broken-guitar]
lines:
  - "Hello."
""",
        write_plan=False,
    )
    with pytest.raises(EvalLoadError) as missing:
        load_cases(tmp_path, load_characters())
    msg = str(missing.value)
    assert "missing compiled plan" in msg
    assert "punland-evals --write-states" in msg
    assert "npx vitest run tests/unit/content/eval-plans.test.ts -u" in msg

    # Stale state in plans.json is also refused with both commands.
    (tmp_path / "plans.json").write_text(
        json.dumps(
            {
                "sheryl-caw/check": {
                    "character": "sheryl-caw",
                    "state": {"act": "1", "carrying": ["guitar"]},
                    "plan": {},
                    "not_yet": {},
                }
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(EvalLoadError) as stale:
        load_cases(tmp_path, load_characters())
    stale_msg = str(stale.value)
    assert "stale plan" in stale_msg
    assert "punland-evals --write-states" in stale_msg
    assert "npx vitest run tests/unit/content/eval-plans.test.ts -u" in stale_msg


def test_cli_write_states_writes_and_preserves_plans(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    evals_dir = tmp_path / "evals"
    _write_yaml(
        evals_dir,
        "sheryl-caw/one.yaml",
        """
state:
  act: "1"
  carrying: [broken-guitar]
lines:
  - "Hi."
""",
        write_plan=False,
    )
    assert main(["--write-states", "--evals-dir", str(evals_dir)]) == 0
    capsys.readouterr()
    plans_path = evals_dir / "plans.json"
    written = json.loads(plans_path.read_text(encoding="utf-8"))
    assert written == {
        "sheryl-caw/one": {
            "character": "sheryl-caw",
            "state": {"act": "1", "carrying": ["broken-guitar"]},
        }
    }

    # Once vitest fills in `plan`, re-running --write-states keeps it while state matches.
    written["sheryl-caw/one"]["plan"] = {"triggers": [{"id": "saw-broken-guitar", "state": "open"}]}
    plans_path.write_text(json.dumps(written), encoding="utf-8")
    assert main(["--write-states", "--evals-dir", str(evals_dir)]) == 0
    capsys.readouterr()
    kept = json.loads(plans_path.read_text(encoding="utf-8"))
    assert kept["sheryl-caw/one"]["plan"] == {
        "triggers": [{"id": "saw-broken-guitar", "state": "open"}]
    }
