"""What a character may do now: the story's eligibility rules, apart from the prompt's wording.

Pure functions of a character's sheet and the game's facts: which triggers, answers, referrals,
deals and hints are open to the cat, and what is spent. Which conditions hold is the game's to say,
in the facts' plan (facts.py `PromptPlan`); `answers` words its triggers as the engine's `answers`
(frontend/src/rules/apply.ts) does, which tests/test_condition_parity.py checks against fixtures
shared with the frontend.
"""

import re
from collections.abc import Iterable, Mapping

from .characters import (
    Character,
    Deal,
    HintLadder,
    HintStep,
    Knowledge,
    NotYet,
    Says,
    Trigger,
    collect_hints,
)
from .facts import Conditional, DealFact, GameFacts, Objective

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
            if k.id == kid and (facts is None or applies_now(k, facts)):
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
    """The character's triggers and deal actions that may fire now: the unspent triggers the
    plan lists, answers to open questions/objectives, unrevealed deals (`reveal:<id>`), and
    ready model-judged deals (`give:<id>`)."""
    if facts is None:
        return ()
    spent = spent_keys(facts)
    own = tuple(
        t
        for t in character.triggers
        if f"{character.id}/{t.id}" not in spent and t.id in facts.applies.triggers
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
    return any(
        facts is None or facts.spent is None or left_to_do(character, t, facts)
        for t in character.triggers
        if f"{character.id}/{t.id}" not in spent
    )


def left_to_do(character: Character, trigger: Trigger, facts: GameFacts) -> bool:
    """Whether an unspent trigger is still left for the cat: it still reaches a goal (`pending`),
    may fire now, or can't yet for a reason the character may have to give."""
    return (
        f"{character.id}/{trigger.id}" in (facts.pending or ())
        or trigger.id in facts.applies.triggers
        or trigger.id in facts.applies.not_yet
    )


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
        if k.id in facts.known or k.id not in facts.applies.answers:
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


def applies_now(k: Knowledge, facts: GameFacts) -> bool:
    """Whether a knowledge item on the character's sheet is of the act being played (#532): the
    plan has it, as one the cat already has or as one it can give."""
    return k.id in facts.applies.known or k.id in facts.applies.answers


def told_already(character: Character, facts: GameFacts) -> list[Knowledge]:
    """The knowledge items on the character's sheet that the cat already has."""
    return [k for k in character.knowledge if k.id in facts.known and applies_now(k, facts)]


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


def _not_yet_named(item: Trigger | Deal, part: str | None) -> NotYet | None:
    """The `notYet` entry of `item` the plan names, if any."""
    return next((entry for entry in item.not_yet if entry.part == part), None)


def deal_not_yet(deal: Deal, facts: GameFacts) -> NotYet | None:
    """Why a stated deal isn't ready, if its sheet gives a reason that applies."""
    return _not_yet_named(deal, facts.applies.deal_not_yet.get(deal.id))


def not_yet_triggers(
    character: Character, facts: GameFacts, just_fired: Trigger | None = None
) -> tuple[tuple[Trigger, NotYet], ...]:
    """The unspent triggers of this act that can't fire yet, each with why."""
    spent = spent_keys(facts)
    skip = just_fired.id if just_fired is not None else None
    out: list[tuple[Trigger, NotYet]] = []
    for t in character.triggers:
        if t.id == skip or f"{character.id}/{t.id}" in spent:
            continue
        entry = _not_yet_named(t, facts.applies.not_yet.get(t.id))
        if entry is not None:
            out.append((t, entry))
    return tuple(out)


def stated_deal_not_yet(character: Character, facts: GameFacts | None) -> str | None:
    """First holding `notYet` text of a deal in state `stated`, for the no-AI path."""
    if facts is None:
        return None
    for deal, fact in deal_states(character, facts):
        if fact.state == "stated":
            entry = deal_not_yet(deal, facts)
            if entry is not None:
                return entry.text
    return None


def objective_done(character: Character, facts: GameFacts | None) -> bool:
    """Whether nothing the character holds is left for the cat: none of its triggers, none of its
    deals, and none of its knowledge.

    A trigger is left while it is not spent and `left_to_do` (a gated trigger the character must
    still refuse in character keeps the objective open); a deal while its state is unrevealed,
    stated or ready; its own knowledge while the cat doesn't know it and one of its questions isn't
    closed (`closed`: answered, or closed by the story) or one of its goals is an open objective,
    and common knowledge while it answers one of his open questions or objectives. Only a game that
    says what is spent (`spent`) and what applies (`plan`) can tell; any other keeps the objective.
    """
    if facts is None or facts.spent is None or facts.plan is None:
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
    return not any(
        f"{character.id}/{t.id}" not in spent and left_to_do(character, t, facts)
        for t in character.triggers
    )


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
    """The hint step the plan gives now of each ladder, with what the ladder is for (#553).

    Non-hint-givers (`character.gives_hints is False`) never receive any hints.
    """
    if not character.gives_hints or facts is None:
        return []
    steps = {hint.id: hint.step for hint in facts.applies.hints}
    names = {o.id: o.name for o in facts.objectives}
    return [
        (ladder, names.get(ladder.id, ladder.name), ladder.steps[steps[ladder.key]])
        for ladder in collect_hints(hints, {character.id: character})
        if ladder.key in steps
    ]


def unknown_ids(
    facts: GameFacts,
    says: tuple[Says, ...],
    character: Character | None = None,
    hints: tuple[HintLadder, ...] = (),
) -> dict[str, list[str]]:
    """The ids in the game's plan, by field, that these lines and this sheet don't have, and under
    `deals` those of the character's deals: the game was loaded with another version of them. With
    no character, only the plan's `says` is looked at."""
    plan = facts.applies

    def missing(sent: Iterable[str], known: Iterable[str]) -> list[str]:
        have = frozenset(known)
        return [i for i in sent if i not in have]

    def missing_parts(sent: list[str], entries: tuple[Conditional, ...]) -> list[str]:
        return missing(sent, (entry.part for entry in entries))

    unknown = {"says": missing_parts(plan.says, says)}
    if character is not None:
        triggers = {t.id: t for t in character.triggers}
        deals = {d.id: d for d in character.deals}
        steps = {ladder.key: len(ladder.steps) for ladder in hints}
        knowledge = [k.id for k in character.knowledge]
        unknown |= {
            "situation": missing_parts(plan.situation, character.situation),
            "knows": missing_parts(plan.knows, character.knows_text),
            "must_not_reveal": missing_parts(plan.must_not_reveal, character.must_not_reveal),
            "must_say": missing_parts(plan.must_say, character.must_say),
            "briefs": missing_parts(plan.briefs, character.brief),
            "goals": missing_parts(plan.goals, character.goals),
            "triggers": missing(plan.triggers, triggers),
            "not_yet": _missing_not_yet(plan.not_yet, triggers),
            "deal_not_yet": _missing_not_yet(plan.deal_not_yet, deals),
            "answers": missing(plan.answers, knowledge),
            "known": missing(plan.known, knowledge),
            "hints": [h.id for h in plan.hints if h.step >= steps.get(h.id, 0)],
            "deals": missing((d.id for d in facts.deals.get(character.id, ())), deals),
        }
    return {field: ids for field, ids in unknown.items() if ids}


def _missing_not_yet(
    sent: Mapping[str, str | None], items: Mapping[str, Trigger | Deal]
) -> list[str]:
    """The items of a `not_yet` map that don't exist, and the entries those that do don't have."""
    return [item for item in sent if item not in items] + [
        part
        for item, part in sent.items()
        if part is not None and item in items and _not_yet_named(items[item], part) is None
    ]
