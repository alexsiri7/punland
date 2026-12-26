"""The obvious-lines review: an AI judge reads every stored line of the story and flags the ones
that break the stored-lines rules (Alex, 2026-12-10/11/12):

- nothing obvious: a line never spells out the joke, a clue's meaning, the next step or why the
  player is here ("Long enough to remember why I got off that coach");
- show, don't narrate: Paws never describes what he is doing or what just happened on screen
  ("I press the buzzer. A crackly voice answers");
- no line says what its speaker can't know yet.

The content is the repo copy (frontend/src/content, what a story sync writes from Annie's export).
Lines are read in groups (one effects list, so a line is judged with the lines around it), a
batch of groups a model call. `punland-lines` runs it; see backend/evals/README.md.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
import subprocess  # noqa: S404  (git show, for --since)
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from ..config import Settings
from ..model import Model, RequestyModel

REPO = Path(__file__).resolve().parents[4]
CONTENT = REPO / "frontend" / "src" / "content"
# Lines a person looked at and kept on purpose: {"<line>": "why it stays"}.
ACCEPTED = REPO / "backend" / "evals" / "lines-ok.json"

PLAYER = "Paws"
# Keys whose string is a stored line someone says out loud. Hints, briefs, facts and goals are
# not lines: hints are meant to point the way, and briefs are the AI's instructions.
LINE_KEYS = ("say", "noUse", "line", "stay", "endLine", "nudge")
# Lists of {text} entries that a character says (a band member's "not yet" answers).
TEXT_LISTS = ("notYet",)
GROUPS_PER_CALL = 8
# The judge: Haiku flagged one line in three of a room (2026-12-12); Sonnet only the real ones.
JUDGE_MODEL = "anthropic/claude-sonnet-5-5"


@dataclass
class Line:
    id: str
    speaker: str
    text: str


@dataclass
class Group:
    """Lines said together, with where and when they are said."""

    file: str
    where: str
    lines: list[Line] = field(default_factory=list)
    # The story beats around the lines, as short notes in order (the lines' ids among them).
    beats: list[str] = field(default_factory=list)

    @property
    def key(self) -> str:
        text = "\n".join(f"{line.speaker}: {line.text}" for line in self.lines)
        return hashlib.sha1(text.encode(), usedforsecurity=False).hexdigest()[:10]


@dataclass
class Flag:
    line: Line
    group: Group
    kind: str
    why: str
    better: str


def _names(content: Path) -> dict[str, str]:
    names: dict[str, str] = {}

    def walk(node: Any) -> None:
        if isinstance(node, dict):
            if isinstance(node.get("id"), str) and isinstance(node.get("name"), str):
                names.setdefault(node["id"], node["name"])
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    for path in sorted(content.rglob("*.json")):
        walk(json.loads(path.read_text(encoding="utf-8")))
    return names


def _short(value: Any, limit: int = 140) -> str:
    text = json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    return text if len(text) <= limit else text[: limit - 1] + "…"


def _beat(effect: Any) -> str:
    """A non-line effect as a short note, so the judge sees what the player sees happen."""
    if isinstance(effect, dict):
        keys = [k for k in effect if k not in ("when", "at", "via")]
        return "[" + _short({k: effect[k] for k in keys}, 100) + "]"
    return "[" + _short(effect, 100) + "]"


def collect(content: Path = CONTENT) -> list[Group]:
    """Every stored line in the content, in groups."""
    names = _names(content)
    player = PLAYER
    groups: list[Group] = []

    def speaker_of(entry: dict[str, Any], default: str) -> str:
        by = entry.get("by")
        return names.get(by, by) if isinstance(by, str) else default

    def where_of(stack: list[dict[str, Any]]) -> str:
        parts: list[str] = []
        for node in stack:
            if not isinstance(node, dict):
                continue
            label = node.get("name") or node.get("id")
            if isinstance(node.get("verb"), str) and "interactions" not in node:
                bits = [f"verb {node['verb']}"]
                if node.get("item"):
                    bits.append(f"with {names.get(node['item'], node['item'])}")
                parts.append(" ".join(bits))
            elif isinstance(label, str) and ("hotspots" in node or "target" in node):
                parts.append(f"{label}")
            elif isinstance(node.get("id"), str) and len(parts) < 2:
                parts.append(node["id"])
            for key in ("when", "presentWhen", "condition"):
                if key in node and isinstance(node[key], (list, dict, str)):
                    parts.append(f"{key} {_short(node[key], 160)}")
        return " > ".join(parts)

    def walk(node: Any, path: str, stack: list[dict[str, Any]], file: str) -> None:
        if isinstance(node, list):
            said = [
                (i, e)
                for i, e in enumerate(node)
                if isinstance(e, dict) and any(isinstance(e.get(k), str) for k in ("say", "sing"))
            ]
            if said:
                group = Group(file=file, where=where_of(stack))
                for i, entry in enumerate(node):
                    if isinstance(entry, dict) and isinstance(entry.get("say"), str):
                        line = Line(f"{path}/{i}", speaker_of(entry, player), entry["say"])
                        group.lines.append(line)
                        group.beats.append(f"<{line.id}> {line.speaker}: {line.text}")
                    elif isinstance(entry, dict) and isinstance(entry.get("sing"), str):
                        group.beats.append(f"{speaker_of(entry, player)} sings: {entry['sing']}")
                    else:
                        group.beats.append(_beat(entry))
                if group.lines:
                    groups.append(group)
            for i, entry in enumerate(node):
                walk(entry, f"{path}/{i}", stack, file)
            return
        if not isinstance(node, dict):
            return
        stack = [*stack, node]
        owner = node.get("character") or node.get("id")
        default = names.get(owner, owner) if isinstance(owner, str) else "?"
        for key, value in node.items():
            if key in LINE_KEYS and key != "say" and isinstance(value, str):
                speaker = player if key == "noUse" or file.endswith("items.json") else default
                if key == "line" and "deals" not in path and "triggers" not in path:
                    speaker = default if file.endswith("characters.json") else speaker
                group = Group(file=file, where=f"{where_of(stack)} ({key})")
                line = Line(f"{path}/{key}", speaker, value)
                group.lines.append(line)
                group.beats.append(f"<{line.id}> {line.speaker}: {line.text}")
                groups.append(group)
            elif key in TEXT_LISTS and isinstance(value, list) and "triggers" not in path:
                group = Group(file=file, where=f"{where_of(stack)} ({key}: a band ask refused)")
                for i, entry in enumerate(value):
                    if isinstance(entry, dict) and isinstance(entry.get("text"), str):
                        line = Line(f"{path}/{key}/{i}", default, entry["text"])
                        group.lines.append(line)
                        when = _short(entry.get("when"), 120) if entry.get("when") else ""
                        group.beats.append(f"<{line.id}> {line.speaker}: {line.text} {when}")
                if group.lines:
                    groups.append(group)
            if key != "say":
                walk(value, f"{path}/{key}", stack, file)

    for file in sorted(content.rglob("*.json")):
        rel = file.relative_to(content).as_posix()
        walk(json.loads(file.read_text(encoding="utf-8")), rel, [], rel)
    return groups


def _git_ref(value: str) -> str:
    if value.startswith("-"):
        raise argparse.ArgumentTypeError(f"{value!r} is not a git ref")
    return value


def old_lines(since: str, content: Path = CONTENT) -> set[str]:
    """The line texts the content held at git ref `since`, to review only what is new."""
    rel = content.relative_to(REPO).as_posix()
    out = subprocess.run(  # noqa: S603
        ["git", "ls-tree", "-r", "--name-only", "--end-of-options", since, rel],  # noqa: S607
        cwd=REPO,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.split()
    texts: set[str] = set()

    def walk(node: Any) -> None:
        if isinstance(node, dict):
            for key, value in node.items():
                if key in (*LINE_KEYS, "text") and isinstance(value, str):
                    texts.add(value)
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    for name in out:
        if not name.endswith(".json"):
            continue
        blob = subprocess.run(  # noqa: S603
            ["git", "show", "--end-of-options", f"{since}:{name}"],  # noqa: S607
            cwd=REPO,
            capture_output=True,
            text=True,
            check=True,
        ).stdout
        walk(json.loads(blob))
    return texts


RULES = """You review the stored lines of Tune Story, a comic point-and-click adventure in the
style of the classic LucasArts games. Paws, a cat in his mid-twenties from Literal Village (a place
where everyone takes words literally), comes to Punland to make it as a musician. Everything in
Punland runs on puns. The player clicks on things and characters; Paws or a character then says a
stored line. Good lines are short, dry and funny, and trust the player.

Flag a line only when it clearly breaks one of these rules:

1. obvious: the line explains instead of trusting the player. That is: it explains the joke or
   the pun; it states a puzzle's solution outright (what to use on what, or where to take it);
   it recaps the story, Paws's motive or the game's theme as a reminder for the player ("Long
   enough to remember why I got off that coach", "Home. The Colonel kept the songs, I kept the
   guitar"); it reads out a to-do list or a plan the player already has ("Amps, bathroom and
   the omelette. All done. Back to the bartender"); or it spells out what a clue means ("Of
   course he wants cheese, he's a rat, and there's no cheese in the co-op").
2. narrating: Paws describes his own action as he does it, or what happens on screen, instead
   of the game showing it ("I press the buzzer. A crackly voice answers.", "I tear the contract
   in half", "Lie back, close my eyes and drift off", "Head down. Glasses on.").
3. unknowable: the speaker states something they could not know at this point (a name never
   heard, a fact not yet found), judged from the line's own conditions and the lines around it.

These are FINE, never flag them:
- A refusal when the player tries something that can't work yet, naming the obstacle in
  character ("There isn't a clean plate in this kitchen", "Not while he's looking at me",
  "Gordon's waiting"). Pointing at the obstacle is how the genre works; only flag one that
  hands over the full solution.
- A look line that notices something, with a joke, an opinion or a detail.
- Another character telling Paws something in conversation, answering his question, giving him
  a task, or reacting to what he did.
- Song lyrics, jokes, mild flavour, a short reaction.
When in doubt, do not flag. A good story has few flags: expect one in twenty lines or fewer.

For each flag give: the line's id (the <...> tag), the rule (obvious, narrating or unknowable),
why in one sentence, and a better line in the same voice (or "" to cut it).
Answer with JSON only: {"flags": [{"id": "...", "rule": "...", "why": "...", "better": "..."}]}
An empty list when nothing breaks the rules."""


def _prompt(groups: list[Group]) -> str:
    parts = []
    for n, group in enumerate(groups, 1):
        beats = "\n".join(f"  {b}" for b in group.beats)
        parts.append(f"Group {n}: {group.file}: {group.where}\n{beats}")
    return "\n\n".join(parts)


def _parse(raw: Any) -> list[dict[str, Any]]:
    text = raw if isinstance(raw, str) else str(getattr(raw, "text", "") or "")
    try:
        data = json.loads(text[text.index("{") : text.rindex("}") + 1])
    except ValueError:
        return []
    flags = data.get("flags") if isinstance(data, dict) else None
    return [f for f in flags or [] if isinstance(f, dict)]


async def review(
    groups: list[Group], model: Model, concurrency: int = 4, max_tokens: int = 4000
) -> tuple[list[Flag], int]:
    """The flags the judge raised, and how many batches it failed to answer."""
    batches = [groups[i : i + GROUPS_PER_CALL] for i in range(0, len(groups), GROUPS_PER_CALL)]
    gate = asyncio.Semaphore(concurrency)
    flags: list[Flag] = []
    failed = 0

    async def one(batch: list[Group]) -> None:
        nonlocal failed
        by_id = {line.id: (line, group) for group in batch for line in group.lines}
        messages = [
            {"role": "system", "content": RULES},
            {"role": "user", "content": _prompt(batch)},
        ]
        raw: Any = None
        async with gate:
            for attempt in (1, 2):
                try:
                    raw = await model(messages, max_tokens=max_tokens)
                    break
                except Exception as exc:  # noqa: BLE001  (a failed batch is reported, not fatal)
                    name = type(exc).__name__
                    print(f"punland-lines: a batch failed ({attempt}/2): {name}", file=sys.stderr)
            else:
                failed += 1
                return
        for item in _parse(raw):
            found = by_id.get(str(item.get("id", "")).strip("<>"))
            if found is None:
                continue
            line, group = found
            flags.append(
                Flag(
                    line,
                    group,
                    str(item.get("rule", "?")),
                    str(item.get("why", ""))[:300],
                    str(item.get("better", ""))[:300],
                )
            )

    await asyncio.gather(*(one(b) for b in batches))
    flags.sort(key=lambda f: (f.group.file, f.line.id))
    return flags, failed


def to_markdown(flags: list[Flag], reviewed: int, failed: int) -> str:
    out = [
        f"# Obvious-lines review: {len(flags)} flagged of {reviewed} lines",
        "",
    ]
    if failed:
        out += [f"{failed} batch(es) got no answer from the model and were not reviewed.", ""]
    for flag in flags:
        out += [
            f"- **{flag.kind}** `{flag.line.id}` ({flag.group.where})",
            f'  - {flag.line.speaker}: "{flag.line.text}"',
            f"  - Why: {flag.why}",
            f"  - Better: {flag.better or '(cut it)'}",
        ]
    return "\n".join(out) + "\n"


def main(argv: list[str] | None = None, model: Model | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="punland-lines",
        description="An AI review of the story's stored lines for obvious, narrating or "
        "unknowable lines (backend/evals/README.md).",
    )
    parser.add_argument("--content", type=Path, default=CONTENT)
    parser.add_argument(
        "--since",
        type=_git_ref,
        help="Review only lines that are new since this git ref (e.g. origin/main).",
    )
    parser.add_argument("--filter", help="Review only lines whose file or id contains this.")
    parser.add_argument("--model", default=JUDGE_MODEL, help=f"The Requesty model ({JUDGE_MODEL}).")
    parser.add_argument("--md-out", type=Path)
    parser.add_argument("--json-out", type=Path)
    parser.add_argument(
        "--dry-run", action="store_true", help="Count the lines and batches; call no model."
    )
    args = parser.parse_args(argv)

    accepted: dict[str, str] = {}
    if ACCEPTED.exists():
        accepted = json.loads(ACCEPTED.read_text(encoding="utf-8"))
    groups = collect(args.content)
    seen = old_lines(args.since, args.content) if args.since else set()
    keep = []
    for group in groups:
        fresh = [line for line in group.lines if line.text not in accepted]
        if args.since:
            fresh = [line for line in fresh if line.text not in seen]
        if args.filter:
            fresh = [line for line in fresh if args.filter in line.id]
        if fresh:
            keep.append(Group(group.file, group.where, fresh, group.beats))
    reviewed = sum(len(g.lines) for g in keep)
    calls = -(-len(keep) // GROUPS_PER_CALL)
    if args.dry_run:
        total = sum(len(g.lines) for g in groups)
        print(f"punland-lines: {reviewed} of {total} lines to review, {calls} model call(s).")
        return 0
    if not keep:
        print("punland-lines: no lines to review.")
        return 0
    if model is None:
        settings = Settings.from_env()
        key = settings.requesty_api_key or os.environ.get("REQUESTY_API_KEY", "")
        if not key:
            print("punland-lines: REQUESTY_API_KEY is not set.", file=sys.stderr)
            return 2
        model = RequestyModel(key, args.model, effort="", timeout=120)
    flags, failed = asyncio.run(review(keep, model))
    markdown = to_markdown(flags, reviewed, failed)
    if args.md_out:
        args.md_out.write_text(markdown, encoding="utf-8")
    if args.json_out:
        args.json_out.write_text(
            json.dumps(
                [
                    {
                        "id": f.line.id,
                        "file": f.group.file,
                        "where": f.group.where,
                        "speaker": f.line.speaker,
                        "line": f.line.text,
                        "rule": f.kind,
                        "why": f.why,
                        "better": f.better,
                    }
                    for f in flags
                ],
                indent=1,
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
    print(markdown, end="")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
