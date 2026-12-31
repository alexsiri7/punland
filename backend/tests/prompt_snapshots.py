"""What each Act 1 character is told, state by state, as text (#527).

backend/tests/snapshots/<character>/<state>.json is a game state and what the cat says in it;
<state>.txt beside it is every prompt that turn sends the model. <state>.plan.json is what applies
in that state, which the game works out: `npx vitest run tests/unit/content/prompt-snapshots.test.ts
-u` in frontend/ writes it. The story it is told from is the
copy in snapshots/story/, not the live one, so a story sync never changes a snapshot.

snapshots/deal-fixture/ is every state a deal can be in, of a made-up doorman (DOORMAN), which
frontend/tests/unit/deal-prompts.test.ts plays the game to and writes with its plan.

    python tests/prompt_snapshots.py               # the engine's prompts changed: write them again
    python tests/prompt_snapshots.py --take-story  # copy the live story first

After --take-story, write the plans again with vitest (above) and then run this once more.
Then read `git diff tests/snapshots`: it is what the characters are told differently.
"""

import argparse
import json
import shutil
from pathlib import Path
from typing import Any
from unittest.mock import patch

from punland_api import characters
from punland_api.conversation import (
    Conversation,
    build_cat_options_messages,
    fire_tool,
    prepare,
)
from punland_api.facts import GameFacts, with_names

SNAPSHOTS = Path(__file__).parent / "snapshots"
STORY = SNAPSHOTS / "story"
LIVE = Path(characters.__file__).parent
DEAL_FIXTURE = "deal-fixture"
DOORMAN = Path(__file__).parents[2] / "frontend/tests/fixtures/prompt/doorman.json"
# Stands for the line the model gives, which the cat's options are asked for after.
NPC_LINE = "(what the character says)"

STATES = sorted(
    f"{path.parent.name}/{path.stem}"
    for path in SNAPSHOTS.glob("*/*.json")
    if not path.name.endswith(".plan.json")
)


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


def _from_story(state: str, turn: dict) -> tuple[characters.Character, dict[str, Any]]:
    """The character and what else the turn is prepared from, of the story in snapshots/story/."""
    with patch.object(characters, "files", lambda _package: STORY):
        sheets = characters.load_characters()
        says = characters.load_says()
        hints = characters.load_hints(sheets)
        goal_ids = characters.load_goal_ids()
    plan = json.loads((SNAPSHOTS / f"{state}.plan.json").read_text(encoding="utf-8"))
    facts = with_names(
        _validate_facts(state, {**turn["facts"], "plan": plan}, sheets, goal_ids),
        {cid: sheet.name for cid, sheet in sheets.items()},
    )
    return sheets[state.split("/")[0]], {"facts": facts, "says": says, "hints": hints}


def _from_doorman(turn: dict) -> tuple[characters.Character, dict[str, Any]]:
    """The doorman and his facts, which already have their plan."""
    source = json.loads(DOORMAN.read_text(encoding="utf-8"))
    cid = source["character"]["id"]
    deals = characters.deals_from_content({"characters": [source["character"]]}, str(DOORMAN))
    sheet = characters.character_from(source["sheet"], cid, str(DOORMAN))
    facts = GameFacts.model_validate(turn["facts"], extra="forbid")
    return characters.attach_deals({cid: sheet}, deals)[cid], {"facts": facts}


def render(state: str) -> str:
    """Every prompt of the state's turn."""
    turn = json.loads((SNAPSHOTS / f"{state}.json").read_text(encoding="utf-8"))
    if state.startswith(f"{DEAL_FIXTURE}/"):
        character, told = _from_doorman(turn)
    else:
        character, told = _from_story(state, turn)
    prompt = prepare(
        character,
        Conversation(),
        turn["reply"],
        frozenset(told["facts"].carrying),
        **told,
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
