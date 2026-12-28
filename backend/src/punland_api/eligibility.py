"""What a character may do now: the story's eligibility rules, apart from the prompt's wording.

Pure functions of a character's sheet and the game's facts: which triggers, answers, referrals,
deals and hints are open to the cat, and what is spent. They are the backend's counterpart of the
engine's rules in frontend/src/rules/apply.ts, and the two must agree:

- `offered_triggers`: `triggersOf`, and `triggerOf` for those that may fire now
- `answers`: `answers`
- `referrals`: `referrals`
- `knowledge_active`: the act limit in `canGive`

tests/test_condition_parity.py checks `answers` against fixtures shared with the frontend.
"""

import re

from .characters import (
    Character,
    Deal,
    HintLadder,
    HintStep,
    Knowledge,
    NotYet,
    Trigger,
    collect_hints,
)
from .facts import DealFact, GameFacts, Objective, all_hold

DEAL_REVEAL_PREFIX = "reveal:"
DEAL_GIVE_PREFIX = "give:"
# A character's trigger that gives a knowledge item (the engine's ANSWER_PREFIX).
ANSWER_PREFIX = "answer-"
# A pointer's trigger that names who knows a spread knowledge item (the engine's REFER_PREFIX).
REFER_PREFIX = "refer-"
# The most names taken from each list the browser sends, so a model call stays short.
STATE_ITEMS = 40


def trigger_by_id(
    character: Character,
    trigger_id: str | None,
    facts: GameFacts | None = None,
    showing: str | None = None,
) -> Trigger | None:
    """The character's trigger, knowledge answer, or show-deal named `trigger_id`, accepted only if
    it is recorded in `facts` or matches the item being shown on this turn."""
    if not trigger_id:
        return None
    if trigger_id.startswith(DEAL_GIVE_PREFIX):
        deal_id = trigger_id[len(DEAL_GIVE_PREFIX) :]
        deal = next((d for d in character.deals if d.id == deal_id), None)
        if deal is None:
            return None
        as_trigger = Trigger(
            id=trigger_id,
            condition=f"the cat showed you what you asked for ({deal.asks}) and you agreed",
            line=deal.line,
        )
        if facts is not None:
            if f"{character.id}/{deal.id}" in facts.fired:
                return as_trigger
            fact = next((f for f in facts.deals.get(character.id, ()) if f.id == deal.id), None)
            if fact is not None and fact.state == "done":
                return as_trigger
        if showing and any(_item_key(item) == _item_key(showing) for item in deal.show):
            return as_trigger
        return None
    found: Trigger | None = None
    for t in character.triggers:
        if t.id == trigger_id:
            found = t
            break
    if found is None and trigger_id.startswith(ANSWER_PREFIX):
        kid = trigger_id[len(ANSWER_PREFIX) :]
        for k in character.knowledge:
            if k.id == kid and (facts is None or knowledge_active(k, facts)):
                found = Trigger(id=trigger_id, condition=k.fact, line=k.line)
                break
    if found is None and trigger_id.startswith(REFER_PREFIX):
        kid = trigger_id[len(REFER_PREFIX) :]
        for k in character.knowledge:
            if k.id == kid and k.spread:
                found = Trigger(id=trigger_id, condition=k.fact)
                break
    if found is None:
        return None
    if facts is not None and f"{character.id}/{found.id}" in facts.fired:
        return found
    if _matches_showing(found, showing):
        return found
    return None


def _item_key(text: str) -> str:
    return " ".join(re.split(r"[\s_-]+", text.strip().lower()))


def _matches_showing(trigger: Trigger, showing: str | None) -> bool:
    if not showing:
        return False
    target = _item_key(showing)
    if trigger.use_item is not None:
        return _item_key(trigger.use_item) == target
    return any(
        isinstance(cond, dict)
        and isinstance(cond.get("has"), str)
        and _item_key(cond["has"]) == target
        for cond in trigger.when
    )


def offered_triggers(character: Character, facts: GameFacts | None) -> tuple[Trigger, ...]:
    """The character's triggers and deal actions that may fire now: not spent triggers whose
    conditions hold, answers to open questions/objectives, unrevealed deals (`reveal:<id>`), and
    ready model-judged deals (`give:<id>`)."""
    if facts is None:
        return ()
    spent = spent_keys(facts)
    own = tuple(
        t
        for t in character.triggers
        if f"{character.id}/{t.id}" not in spent and all_hold(facts, t.when)
    )
    deal_tools: list[Trigger] = []
    for deal, fact in deal_states(character, facts):
        if fact.state == "unrevealed":
            deal_tools.append(
                Trigger(
                    id=f"{DEAL_REVEAL_PREFIX}{deal.id}",
                    condition=(
                        "the cat has asked for it, or what it would take, and you have told "
                        f"him what you want: {deal.asks}. Never just say not yet: say what you "
                        "want, and set this off"
                    ),
                    line=deal.reveal_line or deal.asks,
                )
            )
        elif fact.state == "ready" and fact.can_give:
            if deal.choices:
                choice_list = ", ".join(deal.choices)
                deal_tools.append(
                    Trigger(
                        id=f"{DEAL_GIVE_PREFIX}{deal.id}",
                        condition=(
                            f"you agree to the cat's request ({deal.asks}) on one of your "
                            f"instruments ({choice_list}); pass the chosen instrument"
                        ),
                        line=deal.line,
                        choices=deal.choices,
                    )
                )
            else:
                deal_tools.append(
                    Trigger(
                        id=f"{DEAL_GIVE_PREFIX}{deal.id}",
                        condition=f"the cat has convinced you ({deal.asks}) and you agree",
                        line=deal.line,
                    )
                )
    return (
        own
        + tuple(trigger for _, trigger in answers(character, facts))
        + tuple(trigger for _, _, trigger in referrals(character, facts))
        + tuple(deal_tools)
    )


def has_unspent_triggers(
    character: Character, facts: GameFacts | None, just_fired: Trigger | None = None
) -> bool:
    """Whether the character still has an unspent trigger, answer, or deal left for the cat."""
    spent = spent_keys(facts) if facts is not None else frozenset()
    if just_fired is not None:
        spent = spent | {f"{character.id}/{just_fired.id}"}
    if facts is not None and answers(character, facts):
        return True
    if character.deals and facts is not None:
        for deal, fact in deal_states(character, facts):
            if just_fired is not None and just_fired.id == f"{DEAL_GIVE_PREFIX}{deal.id}":
                continue
            if fact.state in ("unrevealed", "stated", "ready"):
                return True
    pending = frozenset(facts.pending or ()) if facts is not None else frozenset()
    for t in character.triggers:
        key = f"{character.id}/{t.id}"
        if key in spent:
            continue
        if facts is None:
            return True
        if (
            facts.spent is None
            or key in pending
            or all_hold(facts, t.when)
            or not_yet_for(t, facts) is not None
        ):
            return True
    return False


def spent_keys(facts: GameFacts) -> frozenset[str]:
    """The spent triggers, as "<character>/<trigger>": fired, and those the game says are spent."""
    return frozenset(facts.fired) | frozenset(facts.spent or ())


def settled_now(character: Character, facts: GameFacts | None) -> tuple[str, ...] | None:
    """The ids of the character's spent triggers and done deals, or None without facts."""
    if facts is None:
        return None
    spent = spent_keys(facts)
    triggers = tuple(t.id for t in character.triggers if f"{character.id}/{t.id}" in spent)
    done_deals = tuple(
        deal.id for deal, fact in deal_states(character, facts) if fact.state == "done"
    )
    return triggers + done_deals


def answers(character: Character, facts: GameFacts | None) -> list[tuple[Knowledge, Trigger]]:
    """The knowledge items the character can give now, each with its trigger: not known yet, and
    answering one of the cat's open questions or objectives (as the engine's `answers`)."""
    if facts is None or not (facts.questions or facts.objectives):
        return []
    out = []
    for k in character.knowledge:
        if (
            k.id in facts.known
            or not knowledge_active(k, facts)
            or (k.spread and k.id not in facts.holds)
        ):
            continue
        asked = asked_of(character, facts, k)
        if not asked:
            continue
        said = " or ".join(asked)
        yourself = about_yourself(character, k)
        out.append(
            (
                k,
                Trigger(
                    id=f"{ANSWER_PREFIX}{k.id}",
                    condition=(
                        f"the cat has asked you {said}, or as good as, and you have told him: "
                        f"{k.fact}{yourself}"
                    ),
                    # The stored line is the townsfolk's words about the character: said by it,
                    # it talks about itself as someone else (play-test 2026-12-12, Lionel).
                    line="" if yourself else k.line,
                ),
            )
        )
    return out


def referrals(
    character: Character, facts: GameFacts | None
) -> list[tuple[Knowledge, str, Trigger]]:
    """The spread knowledge items the character can point the cat to a holder of now (schema 1.58),
    each with the holder's name and its trigger: in its sheet as spread, not held by it, not known
    yet, answering one of the cat's open questions or objectives, and not pointed to already."""
    if facts is None or not facts.refers or not (facts.questions or facts.objectives):
        return []
    out = []
    for referral in facts.refers:
        k = next((k for k in character.knowledge if k.id == referral.knowledge and k.spread), None)
        name = facts._names.get(referral.to)
        if k is None or name is None or k.id in facts.known or k.id in facts.holds:
            continue
        trigger_id = f"{REFER_PREFIX}{k.id}"
        if f"{character.id}/{trigger_id}" in facts.fired:
            continue
        asked = asked_of(character, facts, k)
        if not asked:
            continue
        said = " or ".join(asked)
        out.append(
            (
                k,
                name,
                Trigger(
                    id=trigger_id,
                    condition=(
                        f"the cat has asked you {said}, or as good as; you don't know that "
                        f"yourself, but you have told him {name} does and he should ask {name}"
                    ),
                    line=f"Couldn't tell you myself. But {name} might know.",
                ),
            )
        )
    return out


def knowledge_active(k: Knowledge, facts: GameFacts) -> bool:
    """Whether a knowledge item on the character's sheet applies in the current act (#532).

    A character's own knowledge always applies; common knowledge with `acts` applies only while
    `facts.act` is one of those acts.
    """
    if k.own or not k.acts:
        return True
    return facts.act is not None and facts.act in k.acts


def asked_of(character: Character, facts: GameFacts, k: Knowledge) -> list[str]:
    """The cat's open questions the knowledge item answers, quoted, then his open objectives it
    answers, as `about "<name>"`. An item with questions of its own waits for one of them to be
    open, as the engine's `askedFor` has it: a goal it answers too never brings it up before the
    cat can ask for it, nor once they are all closed (blind run 2026-12-27: "How do I get a job
    in Punland?" suggested all over town with the bartender's trial already under way)."""
    questions = character.questions or {}
    asked = [f'"{questions[q]}"' for q in facts.questions if q in k.answers and q in questions]
    if not asked and any(q in questions for q in k.answers):
        return []
    return asked + [
        f'about "{o.name}"' for o in objectives_of(character, facts) if o.id in k.answers
    ]


def about_yourself(character: Character, k: Knowledge) -> str:
    """A note for townsfolk's words about the character itself (play-tests 2026-12-10 and 12:
    Lionel said "Lionel Rent-chie lets rooms on Gutter Lane. You'll find him in the Co-op" of
    himself, standing in the Co-op), else ""."""
    if not character.name or (character.name not in k.fact and character.name not in k.line):
        return ""
    return (
        ' (that\'s you: say it as yourself, in the first person, as "I" and "my", and the '
        "cat has found you already, so never tell him where to find you)"
    )


def objectives_of(character: Character, facts: GameFacts) -> list[Objective]:
    """The cat's open objectives, at most STATE_ITEMS: never one with a question's id, which
    `answers` would confuse."""
    questions = character.questions or {}
    return [o for o in facts.objectives if o.id not in questions][:STATE_ITEMS]


def met_before(facts: GameFacts, character: str) -> bool:
    """Whether the cat has met the character: a talk with it is over (facts `met`), or, from a
    browser that doesn't send `met`, he has talked with it."""
    return character in (facts.met if facts.met is not None else facts.talked)


def deal_states(character: Character, facts: GameFacts | None) -> list[tuple[Deal, DealFact]]:
    """Pair each deal on the character's sheet with its engine-derived state from `facts.deals`."""
    if facts is None or not character.deals:
        return []
    by_id = {d.id: d for d in facts.deals.get(character.id, ())}
    return [(deal, by_id[deal.id]) for deal in character.deals if deal.id in by_id]


def not_yet_for(item: Trigger | Deal, facts: GameFacts) -> NotYet | None:
    """The first `notYet` entry of `item` (trigger or deal) whose conditions hold, if any."""
    return next((entry for entry in item.not_yet if all_hold(facts, entry.when)), None)


def not_yet_triggers(
    character: Character, facts: GameFacts, just_fired: Trigger | None = None
) -> tuple[tuple[Trigger, NotYet], ...]:
    """Unspent triggers whose own `when` fails, paired with their first holding `notYet` entry."""
    spent = spent_keys(facts)
    skip = just_fired.id if just_fired is not None else None
    out: list[tuple[Trigger, NotYet]] = []
    for t in character.triggers:
        if t.id == skip or f"{character.id}/{t.id}" in spent or all_hold(facts, t.when):
            continue
        # A trigger of another act is not "not yet": it isn't in this act's story at all.
        if not all_hold(facts, tuple(c for c in t.when if _is_act_condition(c))):
            continue
        entry = not_yet_for(t, facts)
        if entry is not None:
            out.append((t, entry))
    return tuple(out)


def _is_act_condition(condition: dict) -> bool:
    """`{"act": ...}` or `{"not": {"act": ...}}`: a condition on which act is being played."""
    if set(condition) == {"act"}:
        return True
    inner = condition.get("not") if set(condition) == {"not"} else None
    return isinstance(inner, dict) and set(inner) == {"act"}


def stated_deal_not_yet(character: Character, facts: GameFacts | None) -> str | None:
    """First holding `notYet` text of a deal in state `stated`, for the no-AI path."""
    if facts is None:
        return None
    for deal, fact in deal_states(character, facts):
        if fact.state == "stated":
            entry = not_yet_for(deal, facts)
            if entry is not None:
                return entry.text
    return None


def objective_done(character: Character, facts: GameFacts | None) -> bool:
    """Whether nothing the character holds is left for the cat: none of its triggers, none of its
    deals, and none of its knowledge.

    A trigger is left while it is not spent and either may fire now, still reaches a goal
    (`pending`), or has a holding `notYet` entry (a gated trigger the character must still refuse
    in character keeps the objective open); a deal while its state is unrevealed, stated or ready;
    its own knowledge while the cat doesn't know it and one of its questions isn't closed
    (`closed`: answered, or closed by the story) or one of its goals is an open objective, and
    common knowledge while it answers one of his open questions or objectives. Only a game that
    says what is spent (`spent`) can tell; any other keeps the objective, as before.
    """
    if facts is None or facts.spent is None:
        return False
    if (
        not character.triggers
        and not character.deals
        and not any(k.own for k in character.knowledge)
    ):
        return False
    if any(
        k.own
        and k.id not in facts.known
        and any(still_open(character, facts, q) for q in k.answers)
        for k in character.knowledge
    ) or answers(character, facts):
        return False
    if character.deals:
        states = deal_states(character, facts)
        if len(states) < len(character.deals):
            return False
        if any(fact.state in ("unrevealed", "stated", "ready") for _, fact in states):
            return False
    spent = spent_keys(facts)
    pending = frozenset(facts.pending or ())
    for t in character.triggers:
        key = f"{character.id}/{t.id}"
        if key not in spent and (
            key in pending or all_hold(facts, t.when) or not_yet_for(t, facts) is not None
        ):
            return False
    return True


def still_open(character: Character, facts: GameFacts, answer: str) -> bool:
    """Whether a question or goal a knowledge item answers may still be asked: a question until it
    is closed, and a goal (an id the sheet's questions don't have) while it is an open objective.
    A sheet without questions can't tell them apart, and counts each as a question."""
    if character.questions is not None and answer not in character.questions:
        return any(o.id == answer for o in facts.objectives)
    return answer not in frozenset(facts.closed)


def unlocked_hints(
    character: Character,
    facts: GameFacts | None,
    hints: tuple[HintLadder, ...] = (),
) -> list[tuple[HintLadder, str, HintStep]]:
    """The highest unlocked hint step for each open goal or deal visible to `character` (#553).

    Non-hint-givers (`character.gives_hints is False`) never receive any hints.
    """
    if not character.gives_hints or facts is None:
        return []
    all_ladders = collect_hints(hints, {character.id: character})
    if not all_ladders:
        return []
    objective_names = {o.id: o.name for o in facts.objectives}
    seen: set[str] = set()
    out: list[tuple[HintLadder, str, HintStep]] = []
    for ladder in all_ladders:
        if ladder.id in seen:
            continue
        if ladder.deal_owner is None:
            if ladder.act is not None and facts.act is not None and ladder.act != facts.act:
                continue
            if ladder.id in facts.goals:
                continue
            if ladder.id not in facts.shown and ladder.id not in objective_names:
                continue
            stamp = facts.stamps.shown.get(ladder.id)
            elapsed = max(0, facts.steps - (stamp.step if stamp is not None else 0))
            asks = facts.hint_asks.get(ladder.id, 0)
            label = objective_names.get(ladder.id, ladder.name)
        else:
            deal_fact = next(
                (d for d in facts.deals.get(ladder.deal_owner, ()) if d.id == ladder.deal_id),
                None,
            )
            if deal_fact is None or deal_fact.state not in ("stated", "ready"):
                continue
            if ladder.reaches and ladder.reaches in facts.goals:
                continue
            deal_key = f"{ladder.deal_owner}/{ladder.deal_id}"
            stamp = (
                facts.stamps.shown.get(ladder.reaches) if ladder.reaches else None
            ) or facts.stamps.stated.get(deal_key)
            elapsed = max(0, facts.steps - (stamp.step if stamp is not None else 0))
            asks = facts.hint_asks.get(ladder.id, 0)
            label = (
                objective_names.get(ladder.reaches)
                if ladder.reaches and ladder.reaches in objective_names
                else ladder.name
            )
        step = highest_unlocked_hint(ladder.steps, elapsed, asks)
        if step is not None:
            seen.add(ladder.id)
            out.append((ladder, label, step))
    return out


def highest_unlocked_hint(
    steps: tuple[HintStep, ...], elapsed_steps: int, asks: int
) -> HintStep | None:
    """The step of `steps` to give now, or None when none is unlocked yet: the highest unlocked,
    but time alone never skips a step, as in the frontend's domain/hints.ts. Before the player
    asks, and on the first ask, that is the first step; each further ask may go one step on. Steps
    unlocked by their own `asks` count as before."""
    best: HintStep | None = None
    for i, step in enumerate(steps):
        by_asks = step.after_asks is not None and asks >= step.after_asks
        in_turn = i <= max(0, asks - 1)
        if by_asks or (in_turn and hint_step_unlocked(step, elapsed_steps, asks)):
            best = step
    return best


def hint_step_unlocked(step: HintStep, elapsed_steps: int, asks: int) -> bool:
    """Whether one hint step has unlocked from story steps since shown or asks to hint-givers."""
    return (step.after_steps is not None and elapsed_steps >= step.after_steps) or (
        step.after_asks is not None and asks >= step.after_asks
    )
