"""Which triggers a model's reply sets off (turn.py), from the reply and the prompt alone."""

import json

from punland_api.characters import Trigger
from punland_api.conversation import NpcAnswer, Prompt, parse_npc_answer
from punland_api.model import Reply, ToolCall
from punland_api.turn import authored_line, ids_and_choices, resolve_reply

GUITAR = Trigger("saw-guitar", "the cat showed the guitar", line="Take it to Mortimer Finch.")
TERMS = Trigger(
    "reveal:gig", "the cat asked for a gig", line="Bring me three posters and a working amplifier."
)
JOIN = Trigger("give:join", "the cat asked him to join", choices=("bass", "drums"))
PROMPT = Prompt(reply="Look at this.", messages=[], offered=(GUITAR, TERMS, JOIN))


def resolve(reply: Reply, *, check_fidelity: bool = True):
    return resolve_reply(
        reply,
        PROMPT,
        lambda text, allow_long: parse_npc_answer(text, allow_long=allow_long),
        check_fidelity=check_fidelity,
    )


def says(line: str, **more: object) -> str:
    return json.dumps({"line": line, **more})


def calls(trigger: str, **more: str) -> tuple[ToolCall, ...]:
    return (ToolCall("call-1", "fire_trigger", json.dumps({"trigger": trigger, **more})),)


def test_a_tool_call_with_its_line_fires():
    fired, answer, path = resolve(
        Reply(text=says("I'm in."), tool_calls=calls("give:join", instrument="drums"))
    )
    assert ids_and_choices(fired) == (("give:join",), {"give:join": "drums"})
    assert answer == NpcAnswer(line="I'm in.")
    assert path == "tool_1call"


def test_a_tool_call_wins_over_inline_json():
    fired, _, _ = resolve(
        Reply(text=says("I'm in.", triggers=["reveal:gig"]), tool_calls=calls("give:join"))
    )
    assert ids_and_choices(fired)[0] == ("give:join",)


def test_a_tool_call_alone_still_needs_its_line():
    fired, answer, path = resolve(Reply(text=None, tool_calls=calls("saw-guitar")))
    assert ids_and_choices(fired) == (("saw-guitar",), None)
    assert answer is None
    assert path == "tool_2call"
    assert authored_line(fired) == "Take it to Mortimer Finch."


def test_inline_json_fires():
    line = "Mortimer Finch fixes those."
    fired, answer, path = resolve(Reply(text=says(line, triggers=[{"id": "saw-guitar"}])))
    assert ids_and_choices(fired) == (("saw-guitar",), None)
    assert answer == NpcAnswer(line=line)
    assert path == "inline"


def test_an_inline_trigger_whose_line_drops_its_facts_is_voiced_again():
    reply = Reply(text=says("Nice guitar.", triggers=[{"id": "saw-guitar"}]))
    fired, answer, path = resolve(reply)
    assert ids_and_choices(fired)[0] == ("saw-guitar",)
    assert answer is None
    assert path == "tool_2call"
    # A model that isn't checked keeps its line.
    assert resolve(reply, check_fidelity=False)[1:] == (NpcAnswer(line="Nice guitar."), "inline")


def test_an_inline_trigger_without_a_line_does_not_fire():
    assert resolve(Reply(text=json.dumps({"triggers": ["saw-guitar"]}))) == ([], None, None)


def test_a_said_reveal_fires():
    line = "Three posters and a working amplifier, then we talk."
    fired, answer, path = resolve(Reply(text=says(line)))
    assert ids_and_choices(fired) == (("reveal:gig",), None)
    assert answer == NpcAnswer(line=line)
    assert path == "said_reveal"


def test_a_plain_answer_fires_nothing():
    fired, answer, path = resolve(Reply(text=says("Nice weather.")))
    assert fired == []
    assert answer == NpcAnswer(line="Nice weather.")
    assert path is None
