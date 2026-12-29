"""What each Act 1 character is told, state by state, as text (#527).

backend/tests/snapshots/<character>/<state>.json is a game state and what the cat says in it;
<state>.txt beside it is every prompt that turn sends the model. The story it is told from is the
copy in snapshots/story/, not the live one, so a story sync never changes a snapshot.

    python tests/prompt_snapshots.py               # the engine's prompts changed: write them again
    python tests/prompt_snapshots.py --take-story  # copy the live story first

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
from punland_api.facts import GameFacts, with_names

SNAPSHOTS = Path(__file__).parent / "snapshots"
STORY = SNAPSHOTS / "story"
LIVE = Path(characters.__file__).parent
# Stands for the line the model gives, which the cat's options are asked for after.
NPC_LINE = "(what the character says)"

STATES = sorted(f"{path.parent.name}/{path.stem}" for path in SNAPSHOTS.glob("*/*.json"))


def render(state: str) -> str:
    """Every prompt of the state's turn, told from the story in snapshots/story/."""
    turn = json.loads((SNAPSHOTS / f"{state}.json").read_text(encoding="utf-8"))
    with patch.object(characters, "files", lambda _package: STORY):
        sheets = characters.load_characters()
        says = characters.load_says()
        hints = characters.load_hints(sheets)
    facts = with_names(
        GameFacts.model_validate(turn["facts"]), {cid: sheet.name for cid, sheet in sheets.items()}
    )
    prompt = prepare(
        sheets[state.split("/")[0]],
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
    ids = sorted({state.split("/")[0] for state in STATES})
    shutil.rmtree(STORY, ignore_errors=True)
    (STORY / "content" / "characters").mkdir(parents=True)
    names = ["acts.json", "characters.json", "says.json", *(f"characters/{i}.json" for i in ids)]
    for name in names:
        shutil.copyfile(LIVE / "content" / name, STORY / "content" / name)


def main() -> None:
    parser = argparse.ArgumentParser(description="Write the prompt snapshots again.")
    parser.add_argument("--take-story", action="store_true", help="copy the live story first")
    if parser.parse_args().take_story:
        take_story()
    for state in STATES:
        (SNAPSHOTS / f"{state}.txt").write_text(render(state), encoding="utf-8")


if __name__ == "__main__":
    main()
