"""The turn engine: one turn played with the model, apart from HTTP and storage.

Between conversation.py's prepare and conclude: `answer_turn` calls the model (in one call, or the
character's brain and then the cat's), retries, and says why when there is no answer. Which
triggers a reply set off is worked out from the reply and the prompt alone (`resolve_reply` and
the steps it is made of), so there is one place to add a way for a model to signal a trigger.
"""

import logging
import time
from collections.abc import Callable
from dataclasses import replace
from typing import Any, Literal

import httpx

from . import config
from .conversation import (
    Answer,
    FiredAction,
    NpcAnswer,
    Prompt,
    after_firing,
    agrees_with,
    build_cat_options_messages,
    fire_tool,
    fired_triggers,
    json_fire,
    parse_answer,
    parse_cat_options,
    parse_npc_answer,
    said_reveal,
    says_name,
    trigger_line_faithful,
    with_band_name,
)
from .limits import BudgetSpent
from .model import Model, Reply, failure_label

log = logging.getLogger(__name__)

# Why a turn was answered without the model (dialogue spec, "Never silent while a character holds
# what you need"): the model failed or gave no usable answer, the account's turns for the day are
# used up, or the day's model budget (for everyone, or this client address) is spent.
Fallback = Literal["unavailable", "turns", "budget"]

# Replies to offer after a trigger's line said as written.
AFTER_FIRING = ("Okay.", "Wait, hear me out.", "I'll be back.")

# Model calls a turn tries before it falls back on the scripted turn: a failure that is quick (an
# error, an answer that isn't one) is tried once more; a timeout or a spent budget is not.
ATTEMPTS = 2

# How a reply set off its triggers, for the turn's metrics: by the tool with the line in the same
# reply, inline in its JSON, by saying a deal's terms, or with the line still to be asked for.
TriggerPath = Literal["tool_1call", "inline", "said_reveal", "tool_2call"]


def explicit_triggers(
    reply: Reply, prompt: Prompt
) -> tuple[list[FiredAction], Literal["tool", "inline"] | None]:
    """The offered triggers the reply names, and where: its tool calls, else inline in its JSON."""
    if not prompt.offered:
        return [], None
    if fired := fired_triggers(reply, prompt.offered, context_text=prompt.reply):
        return fired, "tool"
    if (in_json := json_fire(reply.text)) is not None and (
        fired := fired_triggers(in_json, prompt.offered, context_text=prompt.reply)
    ):
        return fired, "inline"
    return [], None


def revealed_triggers(line: str, prompt: Prompt) -> list[FiredAction]:
    """The offered deal whose terms the line says without naming it, if any."""
    terms = said_reveal(line, prompt.offered)
    if terms is None:
        return []
    return fired_triggers(terms, prompt.offered, context_text=prompt.reply)


def ids_and_choices(fired: list[FiredAction]) -> tuple[tuple[str, ...], dict[str, str] | None]:
    """The fired triggers' ids, in order, and the chosen values by id (None without any)."""
    choices = {a.trigger.id: a.choice for a in fired if a.choice is not None}
    return tuple(a.trigger.id for a in fired), choices or None


def shown_line(prompt: Prompt) -> str | None:
    """The written line of the trigger the game set off as the cat showed or said what it takes."""
    fired = prompt.just_fired
    if fired is None or not fired.line:
        return None
    return with_band_name(fired.line, prompt.band_name)


def authored_line(fired: list[FiredAction]) -> str:
    """The fired triggers' lines as written, for when the model didn't voice them; may be empty."""
    return " ".join(a.trigger.line for a in fired if a.trigger.line)


def resolve_reply[A: (Answer, NpcAnswer)](
    reply: Reply,
    prompt: Prompt,
    parse: Callable[[str, bool], A | None],
    *,
    check_fidelity: bool,
) -> tuple[list[FiredAction], A | None, TriggerPath | None]:
    """The triggers a reply set off, its answer, and how it set them off.

    `parse` reads the answer from the reply's text; its second argument allows a long line, as one
    voicing a trigger may be. Triggers without an answer still need their line voiced.
    """
    fired, source = explicit_triggers(reply, prompt)
    allow_long = prompt.just_fired is not None or bool(fired)
    answer = parse(reply.text, allow_long) if reply.text else None
    if source == "tool":
        return fired, answer, "tool_1call" if answer is not None else "tool_2call"
    if answer is None:
        # Inline triggers count only in an answer that parses.
        return [], None, None
    if source == "inline":
        if check_fidelity and not trigger_line_faithful(answer.line, fired):
            # The line dropped required proper names or key authored facts: have it voiced again.
            return fired, None, "tool_2call"
        return fired, answer, "inline"
    fired = revealed_triggers(answer.line, prompt)
    if not fired:
        return [], answer, None
    if reply.text and not allow_long:
        answer = parse(reply.text, True) or answer
    return fired, answer, "said_reveal"


async def _call_model(
    model: Model,
    messages: list[dict[str, Any]],
    *,
    tools: list[dict[str, Any]] | None = None,
    tool_choice: str = "auto",
    schema_kind: str = "full",
    on_line_delta: Callable[[str], None] | None = None,
) -> Any:
    kwargs: dict[str, Any] = {}
    if tools is not None:
        kwargs["tools"] = tools
        if tool_choice != "auto":
            kwargs["tool_choice"] = tool_choice
    if schema_kind != "full" and getattr(model, "supports_schema_kind", False):
        kwargs["schema_kind"] = schema_kind
    if on_line_delta is not None and getattr(model, "supports_line_streaming", False):
        kwargs["on_line_delta"] = on_line_delta
    return await model(messages, **kwargs)


async def _ask_split(
    model: Model,
    prompt: Prompt,
    opening: bool,
    *,
    metrics: dict[str, Any] | None = None,
    on_npc_line: Callable[[dict[str, Any]], None] | None = None,
    on_npc_delta: Callable[[str], None] | None = None,
) -> tuple[Answer | None, tuple[str, ...], dict[str, str] | None]:
    """Two-brain turn execution: Call 1 (NPC Brain) -> Call 2 (Cat Brain).

    Opening turns skip Call 1 completely and run only Cat Brain (0% NPC-sheet leak, 1 call).
    """

    def bump_calls() -> None:
        if metrics is not None:
            metrics["calls"] = int(metrics.get("calls", 0)) + 1

    if opening:
        bump_calls()
        cat_msgs = build_cat_options_messages(prompt, npc_line="", fired_ids=())
        raw_cat = await _call_model(model, cat_msgs, schema_kind="cat_options")
        cat_text = raw_cat.text if isinstance(raw_cat, Reply) else str(raw_cat or "")
        cat_ans = parse_cat_options(cat_text) if cat_text else None
        if metrics is not None:
            metrics["npc_seconds"] = 0.0
        if cat_ans is None:
            return None, (), None
        return (
            Answer(line="", options=cat_ans.options, option_specs=cat_ans.option_specs),
            (),
            None,
        )

    if prompt.npc_messages is None:
        return None, (), None
    npc_started = time.monotonic()
    fired: list[FiredAction] = []
    npc_ans: NpcAnswer | None = None
    # Stream live token deltas only when we won't need to prepend a stranger's name retroactively.
    # Nor when the line may be put right: one voicing what the game has set off (below).
    checked = getattr(model, "checks_trigger_fidelity", False)
    authored = shown_line(prompt) if checked else None
    line_delta = on_npc_delta if not prompt.asked_name and authored is None else None
    if not prompt.offered:
        bump_calls()
        raw = await _call_model(
            model, prompt.npc_messages, schema_kind="npc", on_line_delta=line_delta
        )
        text = raw.text if isinstance(raw, Reply) else str(raw or "")
        npc_ans = parse_npc_answer(text, allow_long=prompt.just_fired is not None) if text else None
    else:
        tools = [fire_tool(prompt.offered)]
        bump_calls()
        reply = await _call_model(
            model,
            prompt.npc_messages,
            tools=tools,
            schema_kind="npc",
            on_line_delta=line_delta,
        )
        if not isinstance(reply, Reply):
            reply = Reply(text=str(reply))
        fired, npc_ans, path = resolve_reply(
            reply,
            prompt,
            lambda text, allow_long: parse_npc_answer(text, allow_long=allow_long),
            check_fidelity=checked,
        )
        if path is not None and metrics is not None:
            metrics["trigger_path"] = path
        if fired and npc_ans is None:
            try:
                bump_calls()
                follow = await _call_model(
                    model,
                    after_firing(prompt.npc_messages, reply, fired),
                    tools=tools,
                    tool_choice="none",
                    schema_kind="npc",
                )
                text = follow.text if isinstance(follow, Reply) else str(follow or "")
                npc_ans = parse_npc_answer(text, allow_long=True) if text else None
            except Exception as exc:
                log.warning("dialogue NPC model failed after a trigger: %s", type(exc).__name__)
            if npc_ans is None:
                fallback_line = authored_line(fired)
                if fallback_line:
                    npc_ans = NpcAnswer(line=fallback_line)
                    if metrics is not None:
                        metrics["fallback_line"] = True

    if metrics is not None:
        metrics["npc_seconds"] = time.monotonic() - npc_started
    fired_ids, choices = ids_and_choices(fired)
    if npc_ans is None:
        return None, fired_ids, choices
    if authored is not None and not agrees_with(npc_ans.line, authored):
        # What the game has just done stands, so the character says so.
        npc_ans = replace(npc_ans, line=authored, mood=None, gesture=None, attitude=None)
        if metrics is not None:
            metrics["fallback_line"] = True

    visible_line = npc_ans.line
    if prompt.asked_name and visible_line and not says_name(prompt.asked_name, visible_line):
        visible_line = f"I'm {prompt.asked_name}. {visible_line}"

    next_attitude = npc_ans.attitude or prompt.previous_attitude
    attitude_changed = bool(
        next_attitude
        and next_attitude != prompt.previous_attitude
        and not (prompt.previous_attitude is None and next_attitude == "neutral")
    )
    if on_npc_line is not None and visible_line:
        preview: dict[str, Any] = {"line": visible_line}
        if npc_ans.mood is not None:
            preview["mood"] = npc_ans.mood
        if npc_ans.gesture is not None:
            preview["gesture"] = npc_ans.gesture
        if next_attitude is not None:
            preview["attitude"] = next_attitude
        if attitude_changed:
            preview["attitude_changed"] = True
        on_npc_line(preview)

    cat_ans = None
    try:
        bump_calls()
        cat_msgs = build_cat_options_messages(
            prompt,
            npc_line=visible_line,
            fired_ids=fired_ids,
            npc_attitude=next_attitude,
            new_memory=npc_ans.remember,
        )
        raw_cat = await _call_model(model, cat_msgs, schema_kind="cat_options")
        cat_text = raw_cat.text if isinstance(raw_cat, Reply) else str(raw_cat or "")
        cat_ans = parse_cat_options(cat_text) if cat_text else None
    except BudgetSpent as exc:
        if on_npc_line is None:
            raise
        log.warning("dialogue Cat Brain hit budget after streaming NPC line: %s", exc)
    except Exception as exc:
        log.warning("dialogue Cat Brain failed: %s", type(exc).__name__)

    if cat_ans is None:
        return (
            Answer(
                line=npc_ans.line,
                options=AFTER_FIRING,
                mood=npc_ans.mood,
                gesture=npc_ans.gesture,
                attitude=npc_ans.attitude,
                remember=npc_ans.remember,
            ),
            fired_ids,
            choices,
        )
    return (
        Answer(
            line=npc_ans.line,
            options=cat_ans.options,
            mood=npc_ans.mood,
            gesture=npc_ans.gesture,
            attitude=npc_ans.attitude,
            remember=npc_ans.remember,
            option_specs=cat_ans.option_specs,
        ),
        fired_ids,
        choices,
    )


async def ask(
    model: Model,
    prompt: Prompt,
    opening: bool,
    *,
    metrics: dict[str, Any] | None = None,
    on_npc_line: Callable[[dict[str, Any]], None] | None = None,
    on_npc_delta: Callable[[str], None] | None = None,
) -> tuple[Answer | None, tuple[str, ...], dict[str, str] | None]:
    """The model's answer to the prompt, and up to 3 triggers/deals it set off in order (#536).

    With triggers offered, the model gets both the fire_trigger tool and inline `triggers` in
    ANSWER_SCHEMA. When it emits inline `triggers` (or legacy `trigger`) alongside valid `line` +
    `options` JSON in call 1, triggers validate and fire in 1 single model call. A model that
    calls the tool alone still gets one second call (`after_firing`, tool_choice='none') to voice
    all of them; should that fail, the triggers still fired and their lines are said as written.
    """
    split_forced = config.split_options_explicit()
    if (
        config.use_split_options()
        and (getattr(model, "supports_schema_kind", False) or split_forced is True)
        and not prompt.compact
        and prompt.npc_messages is not None
        and prompt.cat_context is not None
    ):
        return await _ask_split(
            model,
            prompt,
            opening,
            metrics=metrics,
            on_npc_line=on_npc_line,
            on_npc_delta=on_npc_delta,
        )

    def bump_calls() -> None:
        if metrics is not None:
            metrics["calls"] = int(metrics.get("calls", 0)) + 1

    if not prompt.offered:
        bump_calls()
        raw = await model(prompt.messages)
        return (
            parse_answer(raw, opening=opening, allow_long=prompt.just_fired is not None),
            (),
            None,
        )
    tools = [fire_tool(prompt.offered)]
    bump_calls()
    reply = await model(prompt.messages, tools=tools)
    if not isinstance(reply, Reply):
        reply = Reply(text=str(reply))
    fired, answer, path = resolve_reply(
        reply,
        prompt,
        lambda text, allow_long: parse_answer(text, opening=opening, allow_long=allow_long),
        check_fidelity=getattr(model, "checks_trigger_fidelity", False),
    )
    if path is not None and metrics is not None:
        metrics["trigger_path"] = path
    if not fired:
        return answer, (), None
    if answer is None:
        try:
            bump_calls()
            follow = await model(
                after_firing(prompt.messages, reply, fired), tools=tools, tool_choice="none"
            )
            text = follow.text if isinstance(follow, Reply) else str(follow)
            answer = parse_answer(text, opening=opening, allow_long=True) if text else None
        except Exception as exc:
            log.warning("dialogue model failed after a trigger: %s", type(exc).__name__)
        if answer is None:
            fallback_line = authored_line(fired)
            if fallback_line:
                answer = Answer(line=fallback_line, options=AFTER_FIRING)
                if metrics is not None:
                    metrics["fallback_line"] = True
    fired_ids, choices = ids_and_choices(fired)
    return answer, fired_ids, choices


async def answer_turn(
    model: Model,
    prompt: Prompt,
    opening: bool,
    character: str,
    *,
    metrics: dict[str, Any] | None = None,
    on_npc_line: Callable[[dict[str, Any]], None] | None = None,
    on_npc_delta: Callable[[str], None] | None = None,
) -> tuple[Answer | None, tuple[str, ...], dict[str, str] | None, Fallback | None]:
    """The model's answer and triggers, or why there is none, logged so the silences show."""
    reason: Fallback = "unavailable"
    fired: tuple[str, ...] = ()
    choices: dict[str, str] | None = None
    for attempt in range(1, ATTEMPTS + 1):
        try:
            answer, fired, choices = await ask(
                model,
                prompt,
                opening=opening,
                metrics=metrics,
                on_npc_line=on_npc_line,
                on_npc_delta=on_npc_delta if attempt == 1 else None,
            )
        except BudgetSpent as exc:
            log.warning("dialogue answered without the model: budget (%s) for %s", exc, character)
            return None, (), None, "budget"
        except httpx.TimeoutException:
            log.warning("dialogue model timed out for %s", character)
            return None, (), None, reason
        except Exception as exc:
            log.warning(
                "dialogue model failed for %s (attempt %d): %s",
                character,
                attempt,
                failure_label(exc),
            )
            continue
        if answer is not None or fired:
            return answer, fired, choices, None if answer is not None else reason
        log.warning("dialogue model gave no usable answer for %s (attempt %d)", character, attempt)
    return None, fired, choices, reason
