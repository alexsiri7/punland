"""What each Act 1 character is told, state by state, as text (#527).

backend/tests/snapshots/<character>/<state>.json is a game state and what the cat says in it;
<state>.txt beside it is every prompt that turn sends the model. The story it is told from is the
copy in snapshots/story/, not the live one, so a story sync never changes a snapshot.

    cd frontend && npx vitest run tests/unit/prompt-snapshots.test.ts -u  # rebuild *.plan.json
    cd backend && python tests/prompt_snapshots.py                        # write *.txt again
    cd backend && python tests/prompt_snapshots.py --take-story           # copy live story first

Then read `git diff tests/snapshots`: it is what the characters are told differently.
"""

import argparse
import json
import shutil
from pathlib import Path
from unittest.mock import patch

from punland_api import characters
from punland_api.conversation import (
    Conversation,
    build_cat_options_messages,
    fire_tool,
    prepare,
)
from punland_api.dialogue import unknown_ids
from punland_api.facts import GameFacts, with_names

SNAPSHOTS = Path(__file__).parent / "snapshots"
STORY = SNAPSHOTS / "story"
LIVE = Path(characters.__file__).parent
# Stands for the line the model gives, which the cat's options are asked for after.
NPC_LINE = "(what the character says)"

STATES = sorted(
    f"{path.parent.name}/{path.stem}"
    for path in SNAPSHOTS.glob("*/*.json")
    if not path.name.endswith(".plan.json")
)


def story_for(state: str) -> Path:
    """The frozen story folder for `state`: a character's own `story/` when present, else STORY."""
    own = SNAPSHOTS / state.split("/")[0] / "story"
    return own if own.is_dir() else STORY


def _validate_facts(
    state: str,
    raw: dict,
    sheets: dict[str, characters.Character],
    goal_ids: frozenset[str],
) -> GameFacts:
    """Validate snapshot facts against GameFacts and the frozen story's goal and offer ids."""
    facts = GameFacts.model_validate(raw, extra="forbid")
    used_goals = (
        set(facts.goals)
        | set(facts.shown)
        | set(facts.helps)
        | set(facts.here)
        | {o.id for o in facts.objectives}
    )
    bad_goals = sorted(used_goals - goal_ids)
    if bad_goals:
        raise ValueError(f"{state}: unknown goal ids: {bad_goals}")
    deals = {f"{cid}/{deal.id}" for cid, sheet in sheets.items() for deal in sheet.deals}
    offered = deals | {
        f"{cid}/{trigger.id}" for cid, sheet in sheets.items() for trigger in sheet.triggers
    }
    bad_pending = sorted((set(facts.pending or ()) | set(facts.spent or ())) - offered)
    if bad_pending:
        raise ValueError(f"{state}: unknown trigger/deal ids: {bad_pending}")
    bad_deals = sorted(
        (set(facts.deals) - set(sheets))
        | ({f"{cid}/{df.id}" for cid, dfs in facts.deals.items() for df in dfs} - deals)
    )
    if bad_deals:
        raise ValueError(f"{state}: unknown deal ids: {bad_deals}")
    return facts


def _merge_plan(state: str, raw: dict) -> dict:
    """Merge the TS-compiled `<state>.plan.json` into a copy of `raw`."""
    plan_path = SNAPSHOTS / f"{state}.plan.json"
    plan_data = json.loads(plan_path.read_text(encoding="utf-8"))
    merged = json.loads(json.dumps(raw))
    merged["plan"] = plan_data["plan"]
    not_yet = plan_data.get("not_yet") or {}
    char_id = state.split("/")[0]
    if not_yet and char_id in merged.get("deals", {}):
        merged["deals"][char_id] = [
            {**df, "not_yet": not_yet[df["id"]]} if df["id"] in not_yet else df
            for df in merged["deals"][char_id]
        ]
    return merged


def render(state: str) -> str:
    """Every prompt of the state's turn, told from its frozen story folder."""
    turn = json.loads((SNAPSHOTS / f"{state}.json").read_text(encoding="utf-8"))
    story = story_for(state)
    with patch.object(characters, "files", lambda _package: story):
        sheets = characters.load_characters()
        says = characters.load_says()
        hints = characters.load_hints(sheets)
        goal_ids = characters.load_goal_ids()
    facts = with_names(
        _validate_facts(state, _merge_plan(state, turn["facts"]), sheets, goal_ids),
        {cid: sheet.name for cid, sheet in sheets.items()},
    )
    character = sheets[state.split("/")[0]]
    bad = unknown_ids(facts, character, says, hints)
    if bad:
        raise ValueError(f"{state}: unknown plan ids: {bad}")
    prompt = prepare(
        character,
        Conversation(),
        turn["reply"],
        frozenset(facts.carrying),
        facts,
        says=says,
        hints=hints,
    )
    tools = [fire_tool(prompt.offered)] if prompt.offered else []
    parts = [
        ("The character (build_npc_messages)", prompt.npc_messages),
        (
            "The cat's options (build_cat_options_messages)",
            build_cat_options_messages(prompt, npc_line=NPC_LINE),
        ),
        ("Both in one call (build_messages)", prompt.messages),
    ]
    text = [f"When: {turn['when']}"]
    for title, messages in parts:
        text.append(f"\n================ {title} ================")
        text += [f"\n---- {m['role']} ----\n{m['content']}" for m in messages]
    text.append("\n================ Tools (fire_tool) ================\n")
    text.append(json.dumps(tools, indent=2, ensure_ascii=False))
    return "\n".join(text) + "\n"


def take_story() -> None:
    shutil.rmtree(STORY, ignore_errors=True)
    shutil.copytree(LIVE / "content", STORY / "content")


def main() -> None:
    parser = argparse.ArgumentParser(description="Write the prompt snapshots again.")
    parser.add_argument("--take-story", action="store_true", help="copy the live story first")
    if parser.parse_args().take_story:
        take_story()
    for state in STATES:
        (SNAPSHOTS / f"{state}.txt").write_text(render(state), encoding="utf-8")


if __name__ == "__main__":
    main()
