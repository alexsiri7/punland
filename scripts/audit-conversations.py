#!/usr/bin/env python3
"""
Static Conversation Tree Auditor for Punland.
Checks every conversation JSON under frontend/src/content/conversations/ for:
  1. Duplicate option texts within the same choice node.
  2. Start options that repeat a leading room `{ say, to }` line (with {protagonist} expanded).
  3. Broken `at` node references from rooms.
  4. Dead/missing `next` / `then` / `else` node targets inside conversations.
  5. With `--style`: Rule 5/9 pacing & writing smells (long multi-sentence NPC bubbles,
     consecutive single-speaker NPC chains without a Paws beat, and puzzle-spoiler hints).
"""
import argparse
import glob
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONTENT = ROOT / "frontend" / "src" / "content"


def norm(text: str, protagonist: str = "Paws Anka") -> str:
    s = text.replace("{protagonist}", protagonist).lower()
    s = re.sub(r"^(?:hi|hey|hello|excuse me)[,.\s!?]+", "", s)
    s = re.sub(r"[^a-z0-9\s]", "", s)
    return re.sub(r"\s+", " ", s).strip()


def count_sentences(text: str) -> int:
    # Split on sentence-ending punctuation, ignoring ellipses and abbreviations like Mr./Mrs./St.
    cleaned = re.sub(r"\b(?:Mr|Mrs|Ms|Dr|St)\.", lambda m: m.group(0).replace(".", ""), text)
    cleaned = cleaned.replace("...", "…")
    parts = [p.strip() for p in re.split(r"[.!?]+", cleaned) if p.strip()]
    return len(parts)


SPOILER_SMELL_PATTERNS = [
    (re.compile(r"\b(?:try|visit|check|find|at) the [a-z\s]+ on the High Street\b", re.I), "points directly to High Street shop"),
    (re.compile(r"\bdon't touch my\b", re.I), "telegraphs reserved item before discovery"),
    (re.compile(r"\bwon't hand over a key\b", re.I), "telegraphs landlord requirement early"),
    (re.compile(r"\bgo (?:grab|get|fetch|ask|check|talk to)\b", re.I), "imperative 'go do X' spoiler phrasing"),
]


def main() -> None:
    parser = argparse.ArgumentParser(description="Audit Punland conversation trees.")
    parser.add_argument("--style", action="store_true", help="Report Rule 5/9 style and pacing warnings.")
    parser.add_argument("--strict-style", action="store_true", help="Exit non-zero if style warnings are found.")
    args = parser.parse_args()

    game = json.loads((CONTENT / "game.json").read_text(encoding="utf-8")) if (CONTENT / "game.json").exists() else {}
    protagonist = game.get("protagonist", {}).get("name", "Paws Anka")

    # 1. Load conversations
    convs: dict[str, dict] = {}
    for p in sorted(glob.glob(str(CONTENT / "conversations" / "*.json"))):
        c = json.loads(Path(p).read_text(encoding="utf-8"))
        convs[c["id"]] = c

    # 2. Scan rooms for converse entries and leading { say, to } lines
    room_entries: dict[str, list[tuple[str, str, str | None, list[str]]]] = {}
    errors: list[str] = []
    warnings: list[str] = []

    def scan_effects(effs, rname: str, loc: str) -> None:
        if not isinstance(effs, list):
            return
        for i, e in enumerate(effs):
            if not isinstance(e, dict):
                continue
            if "converse" in e:
                cid = e["converse"]
                at = e.get("at")
                prev_says = [
                    x.get("say", "")
                    for x in effs[max(0, i - 4) : i]
                    if isinstance(x, dict) and "say" in x and not x.get("by")
                ]
                room_entries.setdefault(cid, []).append((rname, loc, at, prev_says))
                if cid not in convs:
                    errors.append(f"[MISSING_CONV] {rname} {loc}: references unknown conversation '{cid}'")
                elif at is not None:
                    nodes = convs[cid].get("nodes", [])
                    node_ids = {n["id"] for n in nodes} if isinstance(nodes, list) else set(nodes.keys())
                    if at not in node_ids:
                        errors.append(f"[MISSING_AT] {rname} {loc}: '{cid}' has no node '{at}'")
            if "options" in e and isinstance(e["options"], list):
                for j, opt in enumerate(e["options"]):
                    scan_effects(opt.get("effects"), rname, f"{loc}.prompt[{j}]")

    for p in sorted(glob.glob(str(CONTENT / "rooms" / "*.json"))):
        r = json.loads(Path(p).read_text(encoding="utf-8"))
        rname = os.path.basename(p)
        for i, s in enumerate(r.get("onStart", [])):
            scan_effects(s.get("effects"), rname, f"onStart[{i}]")
        for h in r.get("hotspots", []):
            for j, inter in enumerate(h.get("interactions", [])):
                scan_effects(inter.get("effects"), rname, f"hotspot[{h.get('id')}].inter[{j}]")

    # 3. Audit every conversation tree
    for cid, c in sorted(convs.items()):
        raw_nodes = c.get("nodes", [])
        nodes = {n["id"]: n for n in raw_nodes} if isinstance(raw_nodes, list) else raw_nodes
        entry = c.get("entry", "start")
        if entry not in nodes:
            errors.append(f"[MISSING_ENTRY] {cid}: entry '{entry}' not in nodes")
        for nid, node in nodes.items():
            ntype = node.get("type")
            if ntype == "choice":
                opts = node.get("options", [])
                if len(opts) < 2:
                    errors.append(f"[SINGLE_OPTION_CHOICE] {cid}.{nid}: choice has only {len(opts)} option(s) — use a player line node instead")
                seen: set[str] = set()
                for opt in opts:
                    txt = opt.get("text", "")
                    nt = norm(txt, protagonist)
                    if nt in seen:
                        errors.append(f"[DUP_OPTION] {cid}.{nid}: duplicate option {txt!r}")
                    seen.add(nt)
                    nxt = opt.get("next")
                    if nxt is not None and nxt not in nodes:
                        errors.append(f"[BROKEN_NEXT] {cid}.{nid}: option {txt!r} -> missing '{nxt}'")
                    if nid == entry and nxt is not None:
                        for rname, loc, _at, prev_says in room_entries.get(cid, []):
                            for ps in prev_says:
                                if norm(ps, protagonist) == nt and nt:
                                    errors.append(
                                        f"[REPEATS_CUTSCENE] {cid}.{nid}: option {txt!r} repeats {rname} {loc} ({ps!r})"
                                    )
            elif ntype in ("line", "action"):
                nxt = node.get("next")
                if nxt is not None and nxt not in nodes:
                    errors.append(f"[BROKEN_NEXT] {cid}.{nid}: missing next '{nxt}'")
                if ntype == "line" and (args.style or args.strict_style):
                    spk = node.get("speaker", "")
                    txt = node.get("text", "")
                    words = len(txt.split())
                    sents = count_sentences(txt)
                    if spk != "player" and (words > 28 or (sents >= 3 and words >= 20)):
                        warnings.append(
                            f"[LONG_BUBBLE] {cid}.{nid} ({spk}, {sents}s/{words}w): {txt!r}"
                        )
                    for pat, reason in SPOILER_SMELL_PATTERNS:
                        if pat.search(txt):
                            warnings.append(
                                f"[SPOILER_SMELL] {cid}.{nid} ({reason}): {txt!r}"
                            )
                    # Check 3+ consecutive line nodes by the same non-player speaker
                    if spk != "player" and nxt in nodes:
                        n2 = nodes[nxt]
                        if n2.get("type") == "line" and n2.get("speaker") == spk:
                            nxt2 = n2.get("next")
                            if nxt2 in nodes:
                                n3 = nodes[nxt2]
                                if n3.get("type") == "line" and n3.get("speaker") == spk:
                                    warnings.append(
                                        f"[SINGLE_SPEAKER_CHAIN] {cid}.{nid} -> {nxt} -> {nxt2}: 3+ consecutive lines by '{spk}' without a Paws beat"
                                    )
            elif ntype == "branch":
                for k in ("then", "else"):
                    t = node.get(k)
                    if t is not None and t not in nodes:
                        errors.append(f"[BROKEN_BRANCH] {cid}.{nid}: missing {k} '{t}'")

    print(f"Audited {len(convs)} conversation trees: {len(errors)} error(s).")
    for e in errors:
        print(f"  {e}")
    if args.style or args.strict_style:
        print(f"Style audit: {len(warnings)} warning(s).")
        for w in warnings:
            print(f"  {w}")
    if errors or (args.strict_style and warnings):
        sys.exit(1)


if __name__ == "__main__":
    main()
