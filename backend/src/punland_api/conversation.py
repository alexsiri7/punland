"""The rules of a conversation with a character, apart from HTTP and storage.

The app, not the model, decides how many suggested replies reach a conversation's goal:
none at first, one after ONE_OPTION_FROM replies, all three after ALL_OPTIONS_FROM. The
model is told which of its replies those are, and picking one reaches the goal.

A turn is prepare (the prompt for the model), the model's answer, then conclude (the
conversation after the turn and what the player sees). Neither changes the conversation
it is given. The prompt tells the model the character's `must_say` lines that hold for
what the cat carries.
"""

import json
import re
from dataclasses import dataclass, replace
from typing import Any

from . import config
from .characters import Character, Trigger
from .facts import GameFacts, all_hold
from .model import Reply, ToolCall

ONE_OPTION_FROM = 3
ALL_OPTIONS_FROM = 6
HISTORY_LIMIT = 40
# Each model call is sent only the last HISTORY_SENT exchanges (a reply and its answer), so a long
# conversation costs no more per turn than a short one; a character's line is at most LINE_MAX
# characters (PUNLAND_HISTORY_EXCHANGES, PUNLAND_LINE_MAX_CHARS).
HISTORY_SENT = config.HISTORY_EXCHANGES
LINE_MAX = config.LINE_MAX_CHARS

THE_CAT = (
    "You are talking to a teenage cat from Literal Village, new in Punland, "
    "who wants to make it as a musician."
)
# Punland runs on puns (dialogue spec, "Characters pun on who they are"): each character puns on
# its own nature (a beetroot cop on root vegetables, a crow on birds), now and then, never at the
# cost of the conversation, and only in its own line: the cat is from Literal Village.
PUNS = (
    "Now and then, not in every line, slip in a pun on who or what you are (your kind, your job, "
    "your world), in your own voice and as part of what you are saying, never instead of it. "
    "Keep the line just as short. The cat's three suggested replies stay plain: he is from "
    "Literal Village and doesn't make puns."
)
ANSWER_FORMAT = (
    "Answer only with JSON: "
    '{"line": "<what you say>", "options": ["<reply>", "<reply>", "<reply>"], '
    '"goal_reached": false}. The options are three short replies the cat could say next.'
)
# The player speaks first (dialogue spec, "The player speaks first"): the turn that opens a
# conversation has no line of the character's, only three ways for the cat to begin.
OPENING_FORMAT = (
    'The cat has not said anything yet: make "line" empty ("") and make the options three '
    "short ways the cat could start talking to you."
)


@dataclass(frozen=True)
class Option:
    text: str
    reaches_goal: bool


@dataclass(frozen=True)
class Conversation:
    history: tuple[dict[str, str], ...] = ()
    attempts: int = 0
    goal_reached: bool = False
    offered: tuple[Option, ...] = ()

    def to_state(self) -> dict[str, Any]:
        return {
            "history": [dict(entry) for entry in self.history],
            "attempts": self.attempts,
            "goal_reached": self.goal_reached,
            "offered": [{"text": o.text, "reaches_goal": o.reaches_goal} for o in self.offered],
        }

    @classmethod
    def from_state(cls, state: dict[str, Any]) -> "Conversation":
        return cls(
            history=tuple({"speaker": e["speaker"], "text": e["text"]} for e in state["history"]),
            attempts=int(state["attempts"]),
            goal_reached=bool(state["goal_reached"]),
            offered=tuple(
                Option(text=str(o["text"]), reaches_goal=bool(o["reaches_goal"]))
                for o in state["offered"]
            ),
        )


@dataclass(frozen=True)
class Prompt:
    reply: str | None
    goal_open: bool
    picked: Option | None
    conceding: bool
    attempts: int
    reaching: int
    messages: list[dict[str, Any]]
    # The triggers the model may set off this turn.
    offered: tuple[Trigger, ...] = ()


@dataclass(frozen=True)
class Answer:
    line: str
    options: tuple[str, str, str]
    goal_reached: bool


@dataclass(frozen=True)
class Outcome:
    line: str
    options: tuple[Option, ...]
    goal_reached: bool
    ended: bool
    # The trigger the model set off this turn.
    fired: str | None = None


def canned(character: Character) -> Outcome:
    """The character's fallback line, which ends the conversation (dialogue spec)."""
    return Outcome(line=character.canned, options=(), goal_reached=False, ended=True)


# The scripted conversation, for when the model can't be asked (dialogue spec, Spending limits):
# the character's canned line and one reply that wins it over, so the story never gets stuck.
SCRIPTED_REPLY = "Please. It would mean a lot to me."


def scripted(
    character: Character, conv: Conversation, prompt: "Prompt"
) -> tuple[Conversation, Outcome]:
    """A turn without the model: canned, then a reply that reaches the goal if one is open.

    With no goal open, the canned line ends the conversation as before. With one open, the
    character says its canned line and offers SCRIPTED_REPLY, which reaches the goal; picking it
    (or any reply already offered that reaches it) reaches the goal with no model call either.
    """
    if not prompt.goal_open:
        return conv, canned(character)
    history = list(conv.history)
    if prompt.reply is not None:
        history.append({"speaker": "cat", "text": prompt.reply})
    if prompt.conceding:
        line = f"{character.name} gives in. All right, then."
        history.append({"speaker": "character", "text": line})
        after = replace(
            conv, history=tuple(history[-HISTORY_LIMIT:]), goal_reached=True, offered=()
        )
        return after, Outcome(line=line, options=(), goal_reached=True, ended=True)
    history.append({"speaker": "character", "text": character.canned})
    offered = (Option(text=SCRIPTED_REPLY, reaches_goal=True),)
    after = replace(
        conv, history=tuple(history[-HISTORY_LIMIT:]), attempts=prompt.attempts, offered=offered
    )
    return after, Outcome(line=character.canned, options=offered, goal_reached=False, ended=False)


def goal_options(attempts: int) -> int:
    if attempts >= ALL_OPTIONS_FROM:
        return 3
    if attempts >= ONE_OPTION_FROM:
        return 1
    return 0


def prepare(
    character: Character,
    conv: Conversation,
    reply: str | None,
    carrying: frozenset[str] = frozenset(),
    facts: GameFacts | None = None,
) -> Prompt:
    goal_open = character.goal is not None and not conv.goal_reached
    reply = reply.strip() if reply is not None else None
    picked = next((o for o in conv.offered if o.text == reply), None)
    conceding = goal_open and picked is not None and picked.reaches_goal
    attempts = conv.attempts + 1 if reply is not None and goal_open else conv.attempts
    n = goal_options(attempts) if goal_open and not conceding else 0
    # The opening turn has no line of the character's, so nothing to set off.
    offered = offered_triggers(character, facts) if reply is not None else ()
    return Prompt(
        reply=reply,
        goal_open=goal_open,
        picked=picked,
        conceding=conceding,
        attempts=attempts,
        reaching=n,
        messages=build_messages(
            character, conv, reply, goal_open, n, conceding, carrying, facts, offered
        ),
        offered=offered,
    )


def offered_triggers(character: Character, facts: GameFacts | None) -> tuple[Trigger, ...]:
    """The character's triggers that may fire now: not fired, their conditions holding."""
    if facts is None:
        return ()
    return tuple(
        t
        for t in character.triggers
        if f"{character.id}/{t.id}" not in facts.fired and all_hold(facts, t.when)
    )


def conclude(
    conv: Conversation, prompt: Prompt, answer: Answer, fired: str | None = None
) -> tuple[Conversation, Outcome]:
    reply = prompt.reply
    goal_reached = prompt.conceding or (
        prompt.goal_open and reply is not None and prompt.picked is None and answer.goal_reached
    )
    history = list(conv.history)
    # Opening: the character says nothing until the cat has spoken.
    line = answer.line if reply is not None else ""
    if reply is not None:
        history.append({"speaker": "cat", "text": reply})
        history.append({"speaker": "character", "text": line})

    offered: tuple[Option, ...] = ()
    if not goal_reached:
        offered = tuple(
            Option(text=text, reaches_goal=i >= 3 - prompt.reaching)
            for i, text in enumerate(answer.options)
        )
    after = replace(
        conv,
        history=tuple(history[-HISTORY_LIMIT:]),
        attempts=prompt.attempts,
        goal_reached=conv.goal_reached or goal_reached,
        offered=offered,
    )
    return after, Outcome(
        line=line,
        options=offered,
        goal_reached=goal_reached,
        ended=goal_reached,
        fired=fired,
    )


def build_messages(
    character: Character,
    conv: Conversation,
    reply: str | None,
    goal_open: bool,
    n: int,
    conceding: bool,
    carrying: frozenset[str] = frozenset(),
    facts: GameFacts | None = None,
    offered: tuple[Trigger, ...] = (),
) -> list[dict[str, Any]]:
    # The game's facts, or, from a game that sends only what the cat carries, just that.
    facts = facts or GameFacts(carrying=sorted(carrying))
    system = [character.sheet, THE_CAT, "Stay in character; say one or two short sentences.", PUNS]
    if character.player_objective:
        system.append(f"What the cat is trying to do: {character.player_objective}.")
    system.append(game_state(character, facts))
    system.extend(
        f"Right now: {brief.line}" for brief in character.brief if all_hold(facts, brief.when)
    )
    system.extend(
        f"You must say this, in your own words: {must.line}"
        for must in character.must_say
        if must.unless_carrying not in facts.carrying and all_hold(facts, must.when)
    )
    if goal_open:
        system.append(f"The cat wants you to {character.goal}.")
        if conceding:
            system.append(f"The cat's reply wins you over: agree to {character.goal} now.")
        elif n:
            system.append(
                f"Exactly the last {n} of your 3 suggested replies would make you agree; "
                "the others must not."
            )
        else:
            system.append("None of your 3 suggested replies may make you agree.")
        if reply is not None and not conceding:
            system.append(
                "Set goal_reached to true only if the cat's last reply would genuinely "
                "make you agree."
            )
    if offered:
        system.append(triggers_brief(offered))
    system.append(ANSWER_FORMAT)
    if reply is None:
        system.append(OPENING_FORMAT)

    messages = [{"role": "system", "content": "\n".join(system)}]
    for entry in conv.history[-2 * HISTORY_SENT :] if HISTORY_SENT > 0 else ():
        role = "user" if entry["speaker"] == "cat" else "assistant"
        messages.append({"role": role, "content": entry["text"]})
    if reply is not None:
        messages.append({"role": "user", "content": reply})
    elif conv.history:
        messages.append({"role": "user", "content": "(The cat comes back to talk to you again.)"})
    else:
        messages.append({"role": "user", "content": "(The cat walks up to you.)"})
    return messages


def game_state(character: Character, facts: GameFacts) -> str:
    """The game as it stands, in words, so the model never has to guess it."""
    story = facts.story
    carrying = story.carrying if story is not None else facts.carrying
    lines = ["The game right now (this is the truth; never guess beyond it):"]
    if story is not None:
        lines.append(f"- The cat is working on: {_listed(story.active)}.")
        lines.append(f"- The cat has already done: {_listed(story.reached)}.")
    lines.append(
        f"- The cat carries: {_listed(carrying)}. You know about an item only once the cat "
        "mentions it or shows it to you in this conversation."
    )
    if facts.flags:
        flags = ", ".join(
            f"{name} = {json.dumps(value)}" for name, value in sorted(facts.flags.items())
        )
        lines.append(f"- Story flags: {flags}.")
    done = [t for t in character.triggers if f"{character.id}/{t.id}" in facts.fired]
    if done:
        lines.append("- Already happened between you and the cat:")
        lines.extend(
            f"  - {t.condition}" + (f' (you said: "{t.line}")' if t.line else "") for t in done
        )
    return "\n".join(lines)


def _listed(names: list[str]) -> str:
    return "; ".join(names) if names else "nothing"


FIRE_TRIGGER = "fire_trigger"


def triggers_brief(offered: tuple[Trigger, ...]) -> str:
    lines = [
        f"You can set things off in the story with the {FIRE_TRIGGER} tool. Call it only when a "
        "trigger's condition has clearly and fully happened in this conversation: not before, "
        "not because you expect it, and not from what the cat carries alone. Triggers:"
    ]
    for t in offered:
        said = f' When you set it off, say: "{t.line}"' if t.line else ""
        lines.append(f"- {t.id}: {t.condition}.{said}")
    return "\n".join(lines)


def fire_tool(offered: tuple[Trigger, ...]) -> dict[str, Any]:
    """The fire_trigger tool, its argument one of the offered triggers' ids."""
    return {
        "type": "function",
        "function": {
            "name": FIRE_TRIGGER,
            "description": "Set off a story trigger whose condition just happened.",
            "parameters": {
                "type": "object",
                "properties": {"trigger": {"type": "string", "enum": [t.id for t in offered]}},
                "required": ["trigger"],
                "additionalProperties": False,
            },
        },
    }


def fired_trigger(reply: Reply, offered: tuple[Trigger, ...]) -> tuple[Trigger, ToolCall] | None:
    """The offered trigger the model's reply set off, if it called the tool with one."""
    for call in reply.tool_calls:
        if call.name != FIRE_TRIGGER:
            continue
        try:
            args = json.loads(call.arguments)
        except ValueError:
            continue
        trigger_id = args.get("trigger") if isinstance(args, dict) else None
        # The model sometimes calls the tool with no argument: with one trigger offered, that one.
        if trigger_id is None and len(offered) == 1:
            trigger_id = offered[0].id
        trigger = next((t for t in offered if t.id == trigger_id), None)
        if trigger is not None:
            return trigger, call
    return None


def after_firing(
    messages: list[dict[str, Any]], reply: Reply, call: ToolCall, trigger: Trigger
) -> list[dict[str, Any]]:
    """The messages for the second call, once the model set off `trigger`: its line now."""
    said = f" Say this, in your own words: {trigger.line}" if trigger.line else ""
    return [
        *messages,
        {
            "role": "assistant",
            "content": reply.text or "",
            "tool_calls": [
                {
                    "id": call.id,
                    "type": "function",
                    "function": {"name": FIRE_TRIGGER, "arguments": call.arguments},
                }
            ],
        },
        {
            "role": "tool",
            "tool_call_id": call.id,
            "content": f"Done: {trigger.id} is set off. Now answer the cat with your JSON.{said}",
        },
    ]


def parse_answer(text: str, opening: bool = False) -> Answer | None:
    """The model's answer, or None if it is not one. An opening turn's line may be empty."""
    try:
        data = json.loads(text[text.index("{") : text.rindex("}") + 1])
    except ValueError:
        return None
    if not isinstance(data, dict):
        return None
    line, options = data.get("line"), data.get("options")
    if opening and line is None:
        line = ""
    if not isinstance(line, str) or (not opening and not line.strip()):
        return None
    if not isinstance(options, list) or len(options) < 3:
        return None
    first, second, third = options[:3]
    if not all(isinstance(o, str) and o.strip() for o in (first, second, third)):
        return None
    return Answer(
        line=trim_line(line.strip()),
        options=(first.strip(), second.strip(), third.strip()),
        goal_reached=data.get("goal_reached") is True,
    )


SENTENCE_END = re.compile(r"[.!?…][\"'”’)\]]*(?=\s|$)")


def trim_line(line: str, limit: int | None = None) -> str:
    """The line, cut to at most `limit` characters (LINE_MAX) at its last full sentence.

    A line with no sentence end within the limit is cut at its last word, with an ellipsis.
    """
    limit = LINE_MAX if limit is None else limit
    if len(line) <= limit:
        return line
    head = line[:limit]
    ends = [m.end() for m in SENTENCE_END.finditer(head)]
    if ends:
        return head[: ends[-1]].rstrip()
    cut = head[: limit - 1].rsplit(" ", 1)[0].rstrip(" ,;:-")
    return f"{cut}…"
