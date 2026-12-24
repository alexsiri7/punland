---
name: adversarial-playtest
description: Two-pass adversarial QA audit for Punland story content and gameplay — static full-corpus audit against story/WRITING_RULES.md followed by blind CLI playtesting in offline and AI modes.
---

# Adversarial Playtest QA Auditor

Use this skill whenever auditing a Punland act, reviewing an Annie story sync, or verifying dialogue, puzzle flow, and writing quality before shipping.

## Mindset

Your goal is **not** to speedrun or "beat" an act. Never reward rushing to completion — reward finding real defects across the **6 failure classes**:

1. **Puzzle spoilers:** Any line telling the player where an item is, who to talk to, or what to do next ("go do this").
2. **Lore contradictions:** Lines that clash with Punland's world, timeline, or established room/character facts.
3. **Premature or stale lines:** Untimed content missing `when` / `presentWhen` gates (mentioning things before the player encounters them, or repeating solved problems).
4. **Omniscience / 4th-wall breaks / designer-voice blockers:** Characters knowing things they didn't witness or couldn't plausibly hear, referencing game mechanics, or giving refusals that sound like the game blocking the player (*"I can't wake up until I finish this song"*) instead of the character's own motivation (*"I'm in the zone, I want to finish it"*).
5. **Comedy / tone slips:** Locals winking at or explaining puns, Paws breaking his Literal → Catching on arc, or exposition dumps longer than 1–2 sentences.
6. **Missing reactions to "wrong" actions:** Unhandled out-of-order attempts, wrong item combinations, or silent/generic fallbacks where a funny or clarifying reaction is expected.

Always read `story/WRITING_RULES.md` before starting either pass.

---

## Pass 1 — Static Full-Corpus Audit

Inspect every player-facing string in the target content directory (default `frontend/src/content/`, or an Annie export directory) against all 7 rules in `story/WRITING_RULES.md`:

- `knowledge.json` — every `questions` entry and every character's `knows` / `hints` lines
- `chats.json` — all written offline chat stages, replies, and options
- `characters.json` — AI `brief`, `triggers`, `deals`, `stays`, `onQuit`, and stranger descriptions
- `rooms/*.json` — room `hint`s, hotspot `names`, `say` lines, `when` / `presentWhen` gates, and `calls`
- `items.json` — item names, descriptions, and `onUse` / `combine` lines
- `acts.json` — act goals, intros, and `onReach` narration
- `conversations/*.json` — scripted conversation nodes and choices (if present)

Flag every string that violates a rule, even if it sits on a rare branch or optional question.

---

## Pass 2 — Adversarial Blind Playtest

Drive the game through `scripts/playtest-cli.ts` in **both offline and AI modes**:

```bash
# Offline mode (default content: frontend/src/content)
npx tsx scripts/playtest-cli.ts reset offline 1

# AI mode (against a local backend with PUNLAND_TEST_LOGIN=1)
npx tsx scripts/playtest-cli.ts reset --ai 1

# Optional: test an unmerged Annie export directly
npx tsx scripts/playtest-cli.ts --content /path/to/annie-export reset offline 1
```

During the playtest, deliberately probe edge cases instead of taking the golden path:

- **Inspect every hotspot** in every room both **before and after** state changes (picking up items, reaching goals, advancing acts) to catch stale or premature descriptions.
- **Exhaust every `[ask]` button** (offline) and open-ended follow-up (AI) across **multiple NPCs** — especially NPCs who should *not* know about a task or puzzle.
- **Test out-of-order and "wrong" moves:** try handing over unfinished items (e.g., an unplated pan, an unstrung guitar), combining wrong items, talking to late-act NPCs early, and revisiting solved characters.
- **Compare offline vs. AI behavior:** verify that AI briefs don't leak spoilers, hallucinate omniscient facts, or contradict written chats.

---

## Output Format

Report findings as a prioritized **High / Medium / Low** defect table:

| Severity | File / ID | Verbatim Quote | Rule Violated | 1-Sentence Fix |
| --- | --- | --- | --- | --- |
| High | `rooms/kitchen.json#gordon` | `"Bring it on a clean plate."` | #4 Strict timeliness | Gate behind `when` after Paws tries serving from the pan. |

- **High:** Puzzle spoilers, softlocks, broken `when` gates, blatant omniscience, or lore contradictions.
- **Medium:** Tone/arc slips (winking puns, Paws out of character), multi-sentence exposition dumps, or missing reactions to plausible wrong actions.
- **Low:** Minor phrasing polish, tight trimming, or subtle edge-case improvements.
