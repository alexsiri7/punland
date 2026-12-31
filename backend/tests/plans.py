"""Prompt plans for tests: what applies of a character's sheet, named by its words or ids.

The game works a plan out from its conditions (frontend/src/domain/prompt.ts), and that is tested
there; a test here says what applies and looks at what the backend does with it.
"""

from collections.abc import Iterable, Mapping
from typing import Any

from punland_api.characters import Character, Deal, Says, Trigger
from punland_api.facts import Conditional, GameFacts, PromptPlan


def waiting(entries: Iterable[Conditional], on: str | dict) -> list[str]:
    """The ids of the entries that wait on something and have the words `on` in them, or, for a
    condition, those that wait on it."""
    return [
        e.part
        for e in entries
        if e.when
        and (
            on in getattr(e, "text", getattr(e, "line", ""))
            if isinstance(on, str)
            else on in e.when
        )
    ]


def plan_of(
    character: Character,
    *lines: str | dict,
    says: Iterable[Says] = (),
    triggers: Iterable[str] = (),
    not_yet: Mapping[str, str | None] | None = None,
    deal_not_yet: Mapping[str, str] | None = None,
    answers: Iterable[str] = (),
    known: Iterable[str] = (),
    hints: Mapping[str, int] | None = None,
) -> PromptPlan:
    """The plan in which these `lines` of the sheet apply, each named by a piece of its words or a
    condition of its own, and these `says` lines, triggers, knowledge items and hint steps.
    `not_yet` and `deal_not_yet` name each trigger's or deal's `notYet` entry by a piece of its
    words (None: nothing to tell)."""
    sections: dict[str, tuple[Conditional, ...]] = {
        "situation": character.situation,
        "knows": character.knows_text,
        "must_not_reveal": character.must_not_reveal,
        "must_say": character.must_say,
        "briefs": character.brief,
        "goals": character.goals,
    }
    parts = {field: [p for w in lines for p in waiting(e, w)] for field, e in sections.items()}
    for words in lines:
        assert any(waiting(e, words) for e in sections.values()), f"no conditional line: {words!r}"

    def why(items: Iterable[Trigger | Deal], item_id: str, words: str) -> str:
        item = next(i for i in items if i.id == item_id)
        return next(e.part for e in item.not_yet if words in e.text)

    return PromptPlan(
        **parts,
        says=[line.part for line in says],
        triggers=list(triggers),
        not_yet={
            t: None if words is None else why(character.triggers, t, words)
            for t, words in (not_yet or {}).items()
        },
        deal_not_yet={d: why(character.deals, d, w) for d, w in (deal_not_yet or {}).items()},
        answers=list(answers),
        known=list(known),
        hints=[{"id": ladder, "step": step} for ladder, step in (hints or {}).items()],
    )


def planned(
    character: Character, facts: GameFacts, *lines: str | dict, **applies: Any
) -> GameFacts:
    """The facts with the plan in which these lines and items apply (`plan_of`)."""
    return facts.model_copy(update={"plan": plan_of(character, *lines, **applies)})
