---
name: adversarial-playtest
description: Two-pass adversarial QA audit for Punland story content and gameplay — static full-corpus audit against story/WRITING_RULES.md followed by blind CLI playtesting in offline and AI modes.
---

# Adversarial Playtest QA Auditor

Use this skill whenever auditing a Punland act, reviewing an Annie story sync, or verifying dialogue, puzzle flow, and writing quality before shipping.

## Mindset

Your goal is **not** to speedrun or "beat" an act. Never reward rushing to completion — reward finding real defects across the **8 failure classes**:

1. **Puzzle spoilers:** Any line telling the player where an item is, who to talk to, or what to do next ("go do this").
2. **Lore contradictions:** Lines that clash with Punland's world, timeline, or established room/character facts.
3. **Premature or stale lines:** Untimed content missing `when` / `presentWhen` gates (mentioning things before the player encounters them, or repeating solved problems).
4. **Omniscience / 4th-wall breaks / designer-voice blockers:** Characters knowing things they didn't witness or couldn't plausibly hear, referencing game mechanics, or giving refusals that sound like the game blocking the player (*"I can't wake up until I finish this song"*) instead of the character's own motivation (*"I'm in the zone, I want to finish it"*).
5. **Comedy / tone slips:** Locals winking at or explaining puns, Paws breaking his Literal → Catching on arc, or exposition dumps longer than 1–2 sentences.
6. **Missing reactions to "wrong" actions:** Unhandled out-of-order attempts, wrong item combinations, or silent/generic fallbacks where a funny or clarifying reaction is expected.
7. **Rule 8 conversation craft failures:** NPC self-introductions before the player speaks, flat transactional Q&A menus instead of multi-turn banter, verbose/multi-sentence speeches, sitcom anecdotes (*"One in 2004..."*, *"Last Tuesday..."*), cartoonish exclamation-mark patter, or open villain confessions instead of a character's hidden agenda leaking through subtly.
8. **Rule 9 warmth, pacing & lived-in voice failures:** Brittle/cynical AI-quippy one-liners where warm plain speech fits better; missed species/character wordplay or telegraphed puns; two-thought NPC monologues that should be split into back-and-forth beats with Paws; ungrounded lines that ignore what just happened or leave chat open after sending Paws to fetch something nearby; rooms with silent bystanders who could naturally chime in.

Always read `story/WRITING_RULES.md` before starting either pass. Run `python3 scripts/audit-conversations.py --style` to surface structural and pacing smells before manual review.

---

## Pass 1 — Static Full-Corpus Audit

Inspect every player-facing string in the target content directory (default `frontend/src/content/`, or an Annie export directory) against all 8 rules in `story/WRITING_RULES.md`:

- `knowledge.json` — every `questions` entry and every character's `knows` / `hints` lines
- `chats.json` — all written offline chat stages, replies, and options
- `characters.json` — AI `brief`, `triggers`, `deals`, `stays`, `onQuit`, and stranger descriptions
- `rooms/*.json` — room `hint`s, hotspot `names`, `say` lines, `when` / `presentWhen` gates, `calls`, and `chatter` (each one's `lines` and `when`)
- `items.json` — item names, descriptions, and `onUse` / `combine` lines
- `acts.json` — act goals, intros, and `onReach` narration
- `conversations/*.json` — scripted conversation nodes and choices (if present)

Flag every string that violates a rule, even if it sits on a rare branch or optional question.

---

## Pass 2 — Adversarial Blind Playtest

### Rules of a blind playthrough

The player finds out what a player would, and nothing else. Whoever did Pass 1 has read every line, so **a different agent plays**: a fresh one each time, never one that has played or read any of the game before. Give it these rules:

1. **Only the game tells you things.** Everything you know comes from what `playtest-cli.ts` prints. Don't open, list or search the repo, the content, Annie, the state file, project notes or an earlier playthrough's transcript or report. If you see any of them by accident, say so in the report.
2. **Only do what a player could.** Use the ids the game has printed, never a guessed one. No `--content` or `--state` of your own, and no editing the state.
3. **Don't rush, and don't linger.** Look at everything once, and again when something changed. In a chat, ask what a curious player would, not every last question.
4. **Try wrong things too:** the wrong item, the wrong person, the wrong order, going back to someone whose problem is solved.
5. **Being stuck is a finding.** After about 40 commands without progress, write down where, what you think you should do and why. After about 80, stop and report: don't ask for the answer.
6. **No resets** unless the game can't go on, and the report says so.
7. **Stop** when the next act starts, or after about 600 commands.

Whoever sends the player sets the game up first: a wrapper script that fixes `--content` and `--state` and logs every command and what it printed. Afterwards check each finding against the transcript and the content before reporting it, as a blind player can't tell a story fault from a harness fault.

To iterate, fix what is broken, then send a **new** blind player from the start of the act.

### Running it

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
