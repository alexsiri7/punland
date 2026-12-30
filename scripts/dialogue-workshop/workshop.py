#!/usr/bin/env python3
"""
Punland Dialogue Workshop & Eval CLI (zero external dependencies; Python 3 stdlib).

Pipeline validated via 10-model benchmark + 180-vote position-swapped tournament:
  1. Draft pool: anthropic/claude-sonnet-5-6 + anthropic/claude-opus-5-6
  2. Surgical Editor: anthropic/claude-opus-5-6 (with auto-repair on hard gate fails)
  3. Hard Deterministic Gate: canon, pronouns, spoilers, player-speaks-first, banned
     jokoids/disclaimers, and line-length cadence.
  4. Blinded Position-Swapped Pairwise Tournament across 3 empirically verified
     order-invariant judges (>=86% order-invariant):
       - anthropic/claude-sonnet-5-6 (100% order-invariant)
       - anthropic/claude-fable-5.2  (90% order-invariant)
       - anthropic/claude-opus-5-6   (87% order-invariant)

Usage:
  REQUESTY_API_KEY=... python3 scripts/dialogue-workshop/workshop.py list
  REQUESTY_API_KEY=... python3 scripts/dialogue-workshop/workshop.py run --scene three_crows --out /tmp/three_crows_review.md
  REQUESTY_API_KEY=... python3 scripts/dialogue-workshop/workshop.py eval --scene three_crows --script /tmp/edited.md
  REQUESTY_API_KEY=... python3 scripts/dialogue-workshop/workshop.py calibrate
"""
import argparse
import concurrent.futures
import itertools
import json
import os
import re
import statistics
import sys
import time
import urllib.request
from pathlib import Path
from typing import Any

API_URL = "https://router.requesty.ai/v1/chat/completions"
SCRIPT_DIR = Path(__file__).resolve().parent
DEFAULT_SCENES_PATH = SCRIPT_DIR / "scenes.json"

DRAFTER_MODELS = [
    ("opus-a", "anthropic/claude-opus-5-6"),
    ("opus-b", "anthropic/claude-opus-5-6"),
    ("sonnet-a", "anthropic/claude-sonnet-5-6"),
    ("sonnet-b", "anthropic/claude-sonnet-5-6"),
]
EDITOR_MODEL = "anthropic/claude-opus-5-6"
PAIRWISE_JUDGES = [
    "anthropic/claude-opus-5-6",
    "anthropic/claude-sonnet-5-6",
    "anthropic/claude-fable-5.2",
]

WRITER_SYSTEM = """You are writing dialogue for Punland, a dry, charming point-and-click adventure game (in the spirit of LucasArts / Monkey Island and Portal) about Paws Anka, an earnest, slightly literal-minded cat from Literal Village trying to become a musician in a city of pun-named animals and vegetables.

YOUR CORE CRAFT PHILOSOPHY (Steve Kaplan + John Vorhaus + Ron Gilbert):
1. NEVER TRY TO BE FUNNY. If a line feels like "Get it? I'm saying a joke!", delete it.
2. ZERO JOKOIDS. Do not write snappy sitcom comebacks or zingers on every turn. Characters are NOT stand-up comedians commenting on the scene.
3. EARNESTNESS & BLINDNESS ARE THE ENGINE. Characters take themselves and their small, petty, misguided agendas 100% seriously. They do not know they are ridiculous.
4. LET THE SCENE BREATHE. Most lines should be plain, short, natural speech (4-10 words). If every line tries to be clever, the scene becomes dense and exhausting. Aim for 2-3 genuine comic moments per scene, surrounded by normal, dry talk.
5. SHOW, NEVER PRE-CHEW. Never have Paws summarize what just happened. Never have NPCs explain their own flaws out loud. Never put game-designer disclaimers in character mouths ("Not a promise, not a receipt - bring it here").
6. PLAYER SPEAKS FIRST. Every beat MUST start with PAWS speaking first. No NPC self-introductions before the player asks.
7. NO PADDING. Every line must move the conversation or reveal character naturally. Cut small talk.

TASTE CALIBRATION - WHAT THE CREATOR ACTUALLY LIKES:
- GOOD:
  PAWS: Why are you shouting at a saucepan?
  GORDON: Because the last apprentice quit, and somebody has to listen to me.
  (Earnest, genuinely frustrated, zero winking.)
- GOOD:
  LANDLORD: Call me when you're famous and I'll charge you eighty.
  (Selfish agenda slips out casually, deadpan.)
- GOOD:
  SHERYL: Well, we haven't discovered anyone new in a while - and I like to foment the arts.
  RUSSELL: What you want is to be on TV again.
  (Real petty sibling friction, not a manufactured zinger.)
- GOOD:
  PAWS: I want to be a star!
  COP: Are you sure, kid? You don't look too bright.
  (Deadpan pun; Paws is literal and doesn't get it.)

TASTE CALIBRATION - INSTANT FAILS (NEVER WRITE THESE):
- BAD: "Says the bird who's been writing the same four-line poem for seven years." (Jokoid / trying too hard)
- BAD: "That's a lot of pearls for a pub." / "Oh, these old things?" (Unfunny filler banter)
- BAD: "A working guitar, darling. Not a promise, not a receipt - bring it here and let me see it." (Game designer in a wig)
- BAD: "One in 2004..." / "Last Tuesday..." (Sitcom anecdote)
- BAD: "He tried to bribe the Song Master with a basket of cheese." (Pre-chewing what the player just saw)

OUTPUT FORMAT:
Write ONLY the clean, playable script. Use `## BEAT: <Beat Name>` section headers and `SPEAKER: line` format (one line per turn). No commentary, no meta-notes, minimal stage directions."""

EDITOR_SYSTEM = """You are a ruthless, taste-calibrated comedy script doctor for the point-and-click adventure game Punland (LucasArts / Monkey Island / Portal tone).

You are given a GOOD first draft of a dialogue scene. Your job is NOT to rewrite it from scratch or make it longer/denser. Your job is surgical editing:
1. CUT OR REPLACE any line that sounds try-hard, cliché, aphoristic, or sitcom-ish.
2. PROTECT what already works - keep the genuinely dry, effortless character beats untouched.
3. SHARPEN Paws's earnest literalness if a beat feels flat, without adding jokes-for-jokes'-sake.
4. ENFORCE ALL HARD RULES STRICTLY:
   - Every `## BEAT:` section MUST start with `PAWS:` speaking first.
   - Zero game-designer disclaimers, zero narrator wrap-ups, zero puzzle spoilers.
   - Keep average line length lean (4-10 words). Do not bloat the script.
   - Fix any listed deterministic gate issues if provided.

Return ONLY the edited script with `## BEAT: <Name>` headers and `SPEAKER: line` lines. No commentary."""

PAIRWISE_JUDGE_SYSTEM = """You are a ruthless, taste-calibrated comedy editor for the point-and-click adventure game Punland (LucasArts / Monkey Island / Portal tone).

You will be shown TWO candidate scripts (SCRIPT A and SCRIPT B) for the same scene.
Pick the ONE script you would actually ship in the game.

CREATOR'S TASTE (IN PRIORITY ORDER):
1. EFFORTLESS CHARACTER COMEDY: Laughs come from petty agendas, deadpan earnestness, and Paws's literalness - NEVER from try-hard jokoids, sitcom zingers, or clever aphorisms.
2. DISTINCT VOICES: Each character sounds unmistakably like themselves; Paws is polite, earnest, and slightly literal.
3. AIRY ECONOMY: Short, unhurried lines (4-10 words); zero filler banter, zero wrap-ups, zero bloated speeches.
4. GAME CRAFT: Player speaks first in every beat, clean puzzle beats, zero spoilers, zero game-designer disclaimers, strict canon.

Do NOT reward length, cleverness, or joke density. Prefer the script with the sharpest, driest, most human moments and the fewest weak lines.

Return ONLY valid JSON (no markdown fences):
{
  "winner": "A" | "B",
  "margin": "slight" | "clear" | "decisive",
  "reason": "<1-2 crisp sentences citing specific lines from A and/or B>"
}"""

RUBRIC_JUDGE_SYSTEM = """You are a ruthless, taste-calibrated comedy editor for the point-and-click adventure game Punland (LucasArts / Monkey Island / Portal tone).

Score the candidate script strictly against the creator's actual taste (1.0 to 5.0):
- 4.5-5.0: Dry, deadpan character truth; effortless laughs from petty agendas & Paws's literalness; airy 4-10 word pacing; zero craft sins.
- 2.8-3.4: Clean, short, functional, zero-jokoid placeholder, but flat / little spark.
- 1.0-2.2: Try-hard jokoids, unfunny filler banter, game-designer disclaimers, puzzle spoilers, or narrator wrap-ups.

Return ONLY valid JSON (no markdown fences):
{
  "comedy_craft": <float 1-5>,
  "character_voice": <float 1-5>,
  "economy_pacing": <float 1-5>,
  "game_craft": <float 1-5>,
  "overall": <float 1-5>,
  "best_moment": "<quote best moment or 'None'>",
  "worst_line": "<quote weakest line or 'None'>",
  "verdict": "<1-2 crisp sentences>"
}"""

LINE_RE = re.compile(r"^(?:[-*]\s+)?(?:\*\*)?([A-Z][A-Za-z .'-]{1,22})(?:\*\*)?:\s*(?:\*\*)?\s*(.+)$")
BEAT_RE = re.compile(r"^(?:#{1,4}\s*(?:BEAT:\s*)?|\*\*)([A-Za-z0-9 '&,:/()-]+?)(?:\*\*)?$")

GLOBAL_ANTIPATTERNS = [
    (r"not a promise,\s*not a receipt", "game-designer disclaimer"),
    (r"\bget it\?", "jokoid wink"),
    (r"\bwonderwall\b", "cliche pop-culture joke"),
    (r"\bnot bad\b", "generic filler praise"),
    (r"\bsays the bird\b", "sitcom jokoid"),
    (r"\bpearls for a pub\b", "rejected filler banter"),
    (r"\bhere is (?:your|the) script\b", "meta preamble"),
]


def call_requesty(model: str, system: str, user: str, api_key: str, timeout: int = 120) -> str:
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
    }
    req = urllib.request.Request(
        API_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return (data["choices"][0]["message"].get("content") or "").strip()


def parse_beats(script: str) -> list[tuple[str, list[tuple[str, str]]]]:
    beats: list[tuple[str, list[tuple[str, str]]]] = []
    cur_name = "START"
    cur_lines: list[tuple[str, str]] = []
    for raw in script.splitlines():
        s = raw.strip()
        if not s or s == "---":
            continue
        m_line = LINE_RE.match(s)
        if m_line:
            speaker = m_line.group(1).strip().upper()
            text = re.sub(r"\*[^*]+\*", "", m_line.group(2)).strip()
            if text:
                cur_lines.append((speaker, text))
            continue
        if s.startswith("#") or (s.startswith("**") and s.endswith("**") and ":" not in s):
            if cur_lines:
                beats.append((cur_name, cur_lines))
                cur_lines = []
            cur_name = re.sub(r"^#+\s*(?:BEAT:\s*)?|\*\*", "", s).strip()
    if cur_lines:
        beats.append((cur_name, cur_lines))
    return beats


def deterministic_eval(script: str, spec: dict[str, Any]) -> dict[str, Any]:
    low = script.lower()
    beats = parse_beats(script)
    all_lines = [line for _, blines in beats for line in blines]
    word_counts = [len(re.findall(r"\b\w+(?:'\w+)?\b", t)) for _, t in all_lines]

    avg_words = round(statistics.mean(word_counts), 2) if word_counts else 0.0
    max_words = max(word_counts) if word_counts else 0
    pct_long = round(100.0 * sum(1 for w in word_counts if w > 16) / len(word_counts), 1) if word_counts else 0.0
    pct_excl = round(100.0 * sum(1 for _, t in all_lines if "!" in t) / len(all_lines), 1) if all_lines else 0.0

    missing_req = [
        label for pat, label in spec.get("required_patterns", [])
        if not re.search(pat, low)
    ]
    violations: list[str] = []
    for pat, label in GLOBAL_ANTIPATTERNS:
        if re.search(pat, low):
            violations.append(label)
    for pat, label in spec.get("forbidden_patterns", []):
        if re.search(pat, low):
            violations.append(label)

    # Player-speaks-first gate across every beat
    if spec.get("player_first", True):
        for bname, blines in beats:
            if blines and not blines[0][0].startswith("PAWS"):
                violations.append(f"NPC spoke before Paws in beat '{bname}' ({blines[0][0]})")

    # Spoiler check before first return beat
    if spec.get("no_spoiler_before_return"):
        split_m = re.search(r"(?:^|\n)[^\n]*return", low)
        first_half = low[: split_m.start()] if split_m else low[: len(low) // 2]
        for pat, label in spec["no_spoiler_before_return"]:
            if re.search(pat, first_half):
                violations.append(label)

    score = 100.0
    score -= 12.0 * len(missing_req)
    score -= 15.0 * len(violations)
    if avg_words > 11.5:
        score -= min(20.0, (avg_words - 11.5) * 4.0)
    if pct_long > 15.0:
        score -= min(15.0, (pct_long - 15.0) * 0.5)
    if max_words > 24:
        score -= 8.0
    if pct_excl > 12.0:
        score -= min(10.0, (pct_excl - 12.0) * 0.5)
    if len(all_lines) < 12:
        score -= 20.0
    score = max(0.0, round(score, 1))

    return {
        "det_score": score,
        "passed_hard_gate": len(missing_req) == 0 and len(violations) == 0,
        "beat_count": len(beats),
        "line_count": len(all_lines),
        "avg_words": avg_words,
        "max_words": max_words,
        "pct_long_gt16": pct_long,
        "pct_excl": pct_excl,
        "missing_req": missing_req,
        "violations": violations,
    }


def parse_json_obj(raw: str) -> dict[str, Any]:
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw.strip(), flags=re.DOTALL)
    m = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
    if not m:
        raise ValueError(f"Non-JSON response: {raw[:180]}")
    return json.loads(m.group(0))


def edit_and_repair(draft: str, spec: dict[str, Any], api_key: str) -> tuple[str, dict[str, Any]]:
    det0 = deterministic_eval(draft, spec)
    issues = det0["missing_req"] + det0["violations"]
    issue_block = ""
    if issues:
        issue_block = "\n\nHARD GATE ISSUES YOU MUST FIX:\n- " + "\n- ".join(issues)

    user = f"SCENE: {spec['name']}\n\nDRAFT TO EDIT:\n---\n{draft}\n---{issue_block}\n\nReturn ONLY the surgically edited script."
    edited = call_requesty(EDITOR_MODEL, EDITOR_SYSTEM, user, api_key)
    det1 = deterministic_eval(edited, spec)

    # One automatic repair pass if any hard gate still failed
    if not det1["passed_hard_gate"]:
        issues2 = det1["missing_req"] + det1["violations"]
        user2 = (
            f"SCENE: {spec['name']}\n\nSCRIPT:\n---\n{edited}\n---\n\n"
            f"Fix ONLY these remaining hard gate violations without harming the comedy:\n- "
            + "\n- ".join(issues2)
            + "\n\nReturn ONLY the fixed script."
        )
        edited = call_requesty(EDITOR_MODEL, EDITOR_SYSTEM, user2, api_key)
        det1 = deterministic_eval(edited, spec)
    return edited, det1


def run_pairwise_tournament(
    candidates: dict[str, str],
    scene_name: str,
    api_key: str,
) -> dict[str, Any]:
    names = sorted(candidates.keys())
    jobs = []
    for c1, c2 in itertools.combinations(names, 2):
        for jm in PAIRWISE_JUDGES:
            jobs.append((c1, c2, jm, "AB"))
            jobs.append((c2, c1, jm, "BA"))

    def _vote(item):
        a, b, jm, order = item
        user = (
            f"SCENE: {scene_name}\n\n"
            f"=== SCRIPT A ===\n{candidates[a]}\n\n"
            f"=== SCRIPT B ===\n{candidates[b]}\n\n"
            f"Which script should ship? Return JSON only."
        )
        try:
            res = parse_json_obj(call_requesty(jm, PAIRWISE_JUDGE_SYSTEM, user, api_key, timeout=90))
            winner = a if res.get("winner") == "A" else b
            return {"a": a, "b": b, "judge": jm, "order": order, "winner": winner, "reason": res.get("reason", "")}
        except Exception as e:
            return {"a": a, "b": b, "judge": jm, "order": order, "error": str(e)}

    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as ex:
        votes = list(ex.map(_vote, jobs))

    # Score order-invariant pairs: same winner in AB & BA -> 1.0 win; flip -> 0.5 tie
    pair_map: dict[tuple[str, str, str], dict[str, str]] = {}
    for v in votes:
        if "error" in v:
            continue
        key = (*sorted([v["a"], v["b"]]), v["judge"])
        pair_map.setdefault(key, {})[v["order"]] = v["winner"]

    points = {n: 0.0 for n in names}
    matches = {n: 0 for n in names}
    consistent = 0
    total_pairs = 0
    for (p1, p2, _jm), orders in pair_map.items():
        if "AB" in orders and "BA" in orders:
            total_pairs += 1
            matches[p1] += 1
            matches[p2] += 1
            if orders["AB"] == orders["BA"]:
                consistent += 1
                points[orders["AB"]] += 1.0
            else:
                points[p1] += 0.5
                points[p2] += 0.5

    ranked = sorted(names, key=lambda n: points[n] / max(1, matches[n]), reverse=True)
    return {
        "ranked": ranked,
        "points": points,
        "matches": matches,
        "order_invariance_pct": round(100.0 * consistent / max(1, total_pairs), 1),
        "votes": votes,
    }


def format_for_gdocs(script: str) -> str:
    """Format script into clean Markdown headings + bold speaker bullets for Google Docs."""
    out: list[str] = []
    for raw in script.splitlines():
        s = raw.strip()
        if not s or s == "---":
            continue
        m_line = LINE_RE.match(s)
        if m_line:
            speaker = m_line.group(1).strip().upper()
            text = m_line.group(2).strip()
            out.append(f"- **{speaker}:** {text}")
        elif s.startswith("#"):
            title = re.sub(r"^#+\s*", "", s).strip()
            out.append(f"\n### {title}\n")
        elif s.startswith("**") and s.endswith("**"):
            title = s.strip("*").strip()
            out.append(f"\n### {title}\n")
        else:
            out.append(s)
    return "\n".join(out).strip()


def cmd_run(args, scenes: dict[str, Any], api_key: str) -> None:
    if args.scene not in scenes:
        sys.exit(f"Unknown scene '{args.scene}'. Available: {', '.join(scenes)}")
    spec = scenes[args.scene]
    t0 = time.time()
    print(f"[workshop] Running best-of-{len(DRAFTER_MODELS)} 2-pass pipeline for '{args.scene}'...", flush=True)

    # Stage 1: Draft + Surgical Edit + Auto-Repair in parallel
    candidates: dict[str, str] = {}
    det_map: dict[str, dict[str, Any]] = {}

    def _produce(item):
        tag, model = item
        draft = call_requesty(model, WRITER_SYSTEM, spec["prompt"], api_key)
        edited, det = edit_and_repair(draft, spec, api_key)
        return tag, model, edited, det

    with concurrent.futures.ThreadPoolExecutor(max_workers=len(DRAFTER_MODELS)) as ex:
        for tag, model, edited, det in ex.map(_produce, DRAFTER_MODELS):
            candidates[tag] = edited
            det_map[tag] = det
            status = "PASS" if det["passed_hard_gate"] else f"FAIL({det['violations'] + det['missing_req']})"
            print(f"  [{tag:8s}] ({model}) det={det['det_score']:5.1f} w/l={det['avg_words']:4.1f} {status}", flush=True)

    # Filter to hard-gate passers if any exist
    passing = {k: v for k, v in candidates.items() if det_map[k]["passed_hard_gate"]}
    pool = passing if len(passing) >= 2 else candidates

    # Stage 2: Position-swapped blinded pairwise tournament
    print(f"[workshop] Running position-swapped pairwise tournament across {len(pool)} candidates...", flush=True)
    tourney = run_pairwise_tournament(pool, spec["name"], api_key)
    ranked = tourney["ranked"]
    elapsed = round(time.time() - t0, 1)

    print(f"\n=== TOURNAMENT RESULTS ({args.scene}, {elapsed}s, order-invariance={tourney['order_invariance_pct']}%) ===")
    for i, name in enumerate(ranked, 1):
        wr = 100.0 * tourney["points"][name] / max(1, tourney["matches"][name])
        d = det_map[name]
        print(f"  {i}. {name:10s} | WinRate={wr:5.1f}% ({tourney['points'][name]:.1f}/{tourney['matches'][name]}) | det={d['det_score']} w/l={d['avg_words']}")

    # Build review-ready Markdown document (top 2 candidates)
    winner = ranked[0]
    runner_up = ranked[1] if len(ranked) > 1 else None
    md_parts = [
        f"# {spec['name']} — Dialogue Review",
        "",
        f"**Annie target:** `{', '.join(spec.get('annie_targets', []))}`  ",
        f"**Pipeline:** Best-of-{len(DRAFTER_MODELS)} (`opus-5-6` + `sonnet-5-6` drafts → `opus-5-6` surgical editor → deterministic gate → 3-judge order-invariant tournament, {tourney['order_invariance_pct']}% order-invariant).",
        "",
        "**How to review:** Edit lines directly or leave Google Docs comments on your preferred version. When ready, tell the agent `apply <doc link>` to sync into Annie.",
        "",
        "## Scorecard",
        "",
        "| Rank | Candidate | Pairwise Win Rate | Det Gate | Avg Words/Line | Beats |",
        "|---:|---|---:|---:|---:|---:|",
    ]
    for i, name in enumerate(ranked, 1):
        wr = 100.0 * tourney["points"][name] / max(1, tourney["matches"][name])
        d = det_map[name]
        gate = "PASS" if d["passed_hard_gate"] else "FAIL"
        md_parts.append(f"| {i} | `{name}` | **{wr:.1f}%** | {gate} ({d['det_score']}) | {d['avg_words']} | {d['beat_count']} |")

    md_parts += [
        "",
        f"## Option 1 (Recommended Winner — `{winner}`)",
        "",
        format_for_gdocs(pool[winner]),
    ]
    if runner_up:
        md_parts += [
            "",
            f"## Option 2 (Runner-Up — `{runner_up}`)",
            "",
            format_for_gdocs(pool[runner_up]),
        ]

    md_text = "\n".join(md_parts) + "\n"
    if args.out:
        Path(args.out).write_text(md_text, encoding="utf-8")
        print(f"Wrote review markdown to {args.out}")
    else:
        print("\n" + md_text)


def cmd_eval(args, scenes: dict[str, Any], api_key: str) -> None:
    if args.scene not in scenes:
        sys.exit(f"Unknown scene '{args.scene}'. Available: {', '.join(scenes)}")
    spec = scenes[args.scene]
    script = Path(args.script).read_text(encoding="utf-8")
    det = deterministic_eval(script, spec)
    print(f"Deterministic Gate: {'PASS' if det['passed_hard_gate'] else 'FAIL'} (score={det['det_score']})")
    print(f"  lines={det['line_count']} beats={det['beat_count']} avg_words={det['avg_words']} max_words={det['max_words']} excl={det['pct_excl']}%")
    if det["missing_req"]:
        print(f"  MISSING REQUIRED: {det['missing_req']}")
    if det["violations"]:
        print(f"  VIOLATIONS: {det['violations']}")
    if not args.det_only:
        user = f"SCENE: {spec['name']}\n\nCANDIDATE SCRIPT:\n---\n{script}\n---\n\nEvaluate strictly as JSON."
        res = parse_json_obj(call_requesty(EDITOR_MODEL, RUBRIC_JUDGE_SYSTEM, user, api_key))
        print(f"Rubric Judge ({EDITOR_MODEL}): overall={res['overall']} (comedy={res['comedy_craft']} voice={res['character_voice']} pace={res['economy_pacing']} game={res['game_craft']})")
        print(f"  BEST:  {res['best_moment']}")
        print(f"  WORST: {res['worst_line']}")
        print(f"  NOTE:  {res['verdict']}")
    if not det["passed_hard_gate"]:
        sys.exit(2)


def cmd_calibrate(scenes: dict[str, Any], api_key: str) -> None:
    spec = scenes["three_crows"]
    bad = """## BEAT: First Meeting
SHERYL: Oh, these old things? Darling, I'm Sheryl Caw!
RUSSELL: Says the bird who's been wearing the same pearls since 1998! Get it?
PAWS: How do I get a slot downstairs?
SHERYL: Bring me a working guitar, darling. Not a promise, not a receipt - bring it here and let me see it!
RUSSELL: Bring me approval from a Punlander of long standing. Like the Mayor at City Hall!
PAWS: I understand! I need a guitar, a song, and the Mayor!"""
    flat = """## BEAT: First Meeting
PAWS: Excuse me. How do I get a slot at The Holding Pen?
SHERYL: All three of us have to say yes. Sheryl Caw, Edgar Allan Caw, Russell Caw.
SHERYL: We haven't discovered anyone new in a while. I like to foment the arts.
RUSSELL: What you want is to be on TV again.
PAWS: What do you need?
SHERYL: A guitar that works.
EDGAR: An original song.
RUSSELL: Approval from a Punlander of long standing.
## BEAT: Returning
PAWS: I fixed the guitar, wrote a song, and got the Mayor's seal.
SHERYL: Then you have my yes.
EDGAR: Then you have my yes.
RUSSELL: Then you have my yes."""
    strong = """## BEAT: First Meeting
PAWS: Excuse me. How do I get a slot on the basement stage?
SHERYL: The Holding Pen? You ask us, darling.
PAWS: May I have a slot on the basement stage?
EDGAR: No.
SHERYL: Edgar. All three of us have to say yes. Sheryl Caw, Edgar Allan Caw, Russell Caw.
RUSSELL: We're full.
PAWS: Who's playing?
RUSSELL: Nobody.
SHERYL: We haven't discovered anyone in a while. And I like to foment the arts.
RUSSELL: You want to be on TV again.
SHERYL: I haven't thought about TV in years.
EDGAR: You wave at the security camera.
SHERYL: It's polite.
## BEAT: Asking Russell
PAWS: What do you need, sir?
RUSSELL: Approval from a Punlander of long standing.
## BEAT: Returning
PAWS: Sir, I brought the Mayor's seal. She stamped it herself.
RUSSELL: And she's of long standing, is she?
PAWS: She was standing the whole time I was there.
RUSSELL: Hm. Fine. Yes."""

    scores = {}
    for label, txt in (("REJECTED_JOKOID", bad), ("FLAT", flat), ("STRONG", strong)):
        det = deterministic_eval(txt, spec)
        user = f"SCENE: {spec['name']}\n\nCANDIDATE SCRIPT:\n---\n{txt}\n---\n\nEvaluate strictly as JSON."
        res = parse_json_obj(call_requesty(EDITOR_MODEL, RUBRIC_JUDGE_SYSTEM, user, api_key))
        scores[label] = float(res["overall"])
        print(f"{label:16s} | det={det['det_score']:5.1f} (pass={det['passed_hard_gate']}) | judge={res['overall']} | {res['verdict']}")
    ok = scores["REJECTED_JOKOID"] < 2.3 and scores["FLAT"] > scores["REJECTED_JOKOID"] + 0.5 and scores["STRONG"] > scores["FLAT"] + 0.7
    print(f"CALIBRATION {'PASSED' if ok else 'FAILED'}")
    if not ok:
        sys.exit(1)


def main() -> None:
    parser = argparse.ArgumentParser(description="Punland Dialogue Workshop & Eval CLI")
    parser.add_argument("--scenes", default=str(DEFAULT_SCENES_PATH), help="Path to scenes.json")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("list", help="List configured scenes")

    p_run = sub.add_parser("run", help="Run best-of-N 2-pass workshop + pairwise tournament")
    p_run.add_argument("--scene", required=True)
    p_run.add_argument("--out", help="Output markdown path (for Google Docs import)")

    p_eval = sub.add_parser("eval", help="Evaluate a script against deterministic gate + rubric")
    p_eval.add_argument("--scene", required=True)
    p_eval.add_argument("--script", required=True)
    p_eval.add_argument("--det-only", action="store_true", help="Run only deterministic gate (no API call)")

    sub.add_parser("calibrate", help="Run judge anchor calibration self-test")

    args = parser.parse_args()
    scenes = json.loads(Path(args.scenes).read_text(encoding="utf-8"))

    if args.cmd == "list":
        for k, v in scenes.items():
            print(f"{k:20s} | {v['name']} | targets={v.get('annie_targets', [])}")
        return

    api_key = os.environ.get("REQUESTY_API_KEY")
    if not api_key and not (args.cmd == "eval" and args.det_only):
        sys.exit("Missing REQUESTY_API_KEY (inject via Doppler: AGENT_REQUESTY_API_KEY in shared/dev)")

    if args.cmd == "run":
        cmd_run(args, scenes, api_key)
    elif args.cmd == "eval":
        cmd_eval(args, scenes, api_key)
    elif args.cmd == "calibrate":
        cmd_calibrate(scenes, api_key)


if __name__ == "__main__":
    main()
