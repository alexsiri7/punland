"""Test helper to build a `PromptPlan` without evaluating conditions (#547).

Tests declare which condition dicts hold by equality, or pass explicit ids for triggers, answers,
told knowledge, and hints. Nothing here evaluates a condition against GameFacts.
"""

from collections.abc import Iterable, Mapping, Sequence

from punland_api.characters import Character, Says
from punland_api.facts import GameFacts, HintPlan, PromptPlan, TriggerPlan, condition_id


def _matches(when: tuple[dict, ...], holding: Sequence[dict]) -> bool:
    return all(cond in holding for cond in when)


def plan_for(
    character: Character | None = None,
    *,
    holding: Sequence[dict] = (),
    says: tuple[Says, ...] = (),
    triggers: Iterable[TriggerPlan | tuple[str, str] | tuple[str, str, Sequence[dict]]] = (),
    answers: Sequence[str] = (),
    told: Sequence[str] = (),
    hints: Sequence[HintPlan | tuple[str, int] | tuple[str, int, str]] = (),
) -> PromptPlan:
    """Build a `PromptPlan` from explicit holding conditions (matched by equality) and ids."""
    says_ids = list(
        dict.fromkeys(condition_id(s.when) for s in says if s.when and _matches(s.when, holding))
    )
    if character is None:
        return PromptPlan(says=says_ids)

    def _sheet_ids(entries: Sequence) -> list[str]:
        return list(
            dict.fromkeys(
                condition_id(e.when) for e in entries if e.when and _matches(e.when, holding)
            )
        )

    trig_plans: list[TriggerPlan] = []
    for item in triggers:
        if isinstance(item, TriggerPlan):
            trig_plans.append(item)
        elif len(item) == 2:
            tid, state = item
            trig_plans.append(TriggerPlan(id=tid, state=state))  # type: ignore[arg-type]
        else:
            tid, state, ny_when = item
            trig_plans.append(
                TriggerPlan(id=tid, state=state, not_yet=condition_id(ny_when))  # type: ignore[arg-type]
            )

    hint_plans: list[HintPlan] = []
    for item in hints:
        if isinstance(item, HintPlan):
            hint_plans.append(item)
        elif len(item) == 2:
            hid, step = item
            hint_plans.append(HintPlan(id=hid, step=step))
        else:
            hid, step, deal = item
            hint_plans.append(HintPlan(id=hid, step=step, deal=deal))

    return PromptPlan(
        says=says_ids,
        situation=_sheet_ids(character.situation),
        knowsText=_sheet_ids(character.knows_text),
        mustNotReveal=_sheet_ids(character.must_not_reveal),
        must_say=_sheet_ids(character.must_say),
        goals=_sheet_ids(character.goals),
        brief=_sheet_ids(character.brief),
        triggers=trig_plans,
        answers=list(answers),
        told=list(told),
        hints=hint_plans,
    )


def open_triggers(character: Character, holding: Sequence[dict] = ()) -> list[TriggerPlan]:
    """Triggers on `character` whose `when` is a subset of `holding`, by equality."""
    out: list[TriggerPlan] = []
    for t in character.triggers:
        if _matches(t.when, holding):
            out.append(TriggerPlan(id=t.id, state="open"))
        else:
            ny = next((e for e in t.not_yet if _matches(e.when, holding)), None)
            if ny is not None:
                out.append(TriggerPlan(id=t.id, state="notYet", not_yet=condition_id(ny.when)))
    return out


def with_plan(
    facts: GameFacts,
    character: Character | None = None,
    *,
    holding: Sequence[dict] = (),
    says: tuple[Says, ...] = (),
    triggers: Iterable[TriggerPlan | tuple[str, str] | tuple[str, str, Sequence[dict]]] = (),
    answers: Sequence[str] = (),
    told: Sequence[str] = (),
    hints: Sequence[HintPlan | tuple[str, int] | tuple[str, int, str]] = (),
    deal_not_yet: Mapping[str, Sequence[dict]] | None = None,
) -> GameFacts:
    """Return a copy of `facts` with its `plan` (and optional deal `not_yet` ids) populated."""
    plan = plan_for(
        character,
        holding=holding,
        says=says,
        triggers=triggers,
        answers=answers,
        told=told,
        hints=hints,
    )
    deals = dict(facts.deals)
    if character is not None and deal_not_yet and character.id in deals:
        deals[character.id] = [
            df.model_copy(update={"not_yet": condition_id(deal_not_yet[df.id])})
            if df.id in deal_not_yet
            else df
            for df in deals[character.id]
        ]
    return facts.model_copy(update={"plan": plan, "deals": deals})
