# Punland Dialogue & Line-Change Process

This is the repeatable, low-friction workflow for writing, evaluating, reviewing, and shipping dialogue changes in Punland — **one scene/NPC at a time, edited in Google Docs, synced live to Annie (`-dev`)**.

## Why This Exists
- Editing JSON or chatting back-and-forth for every individual line is slow and exhausting.
- Writing dialogue inside a heavy coding session produces stiff or try-hard "jokoid" lines.
- Separating **clean creative generation** (Requesty workshop) + **automated evals** + **human review in Google Docs** + **automated Annie sync** keeps quality high and creator effort low.

---

## The 5-Step Loop

### Step 1: Pick One Scene / NPC & Define the Brief
Add or update a scene entry in `scripts/dialogue-workshop/scenes.json` with:
- Character agendas & voices
- Canon constraints (pronouns, forbidden spoilers, required puzzle phrases, player-speaks-first)
- Required gameplay beats (`## BEAT: <Name>`)

### Step 2: Run the Workshop & Automated Evals
Run the workshop using the dedicated agent Requesty key (from Doppler `shared/dev`):

```bash
(
  export REQUESTY_API_KEY="$(doppler secrets get AGENT_REQUESTY_API_KEY --project shared --config dev --plain --silent)"
  python3 scripts/dialogue-workshop/workshop.py run \
    --scene three_crows \
    --out /tmp/three_crows_review.md
)
```

What happens automatically:
1. **Draft Pool (4 drafts):** `anthropic/claude-opus-5-6` (×2) + `anthropic/claude-sonnet-5-6` (×2).
2. **Surgical Editor Pass:** `anthropic/claude-opus-5-6` cuts weak/cliché/try-hard lines, sharpens Paws's literalness, and auto-repairs any hard-gate violations.
3. **Hard Deterministic Gate:** Verifies canon constraints, zero puzzle spoilers before return beats, **Player-Speaks-First** in every beat, zero banned jokoids/disclaimers, and lean cadence (`4–10 words/line`).
4. **Blinded Position-Swapped Pairwise Tournament:** 3 empirically validated order-invariant judges (`claude-opus-5-6` 87%, `claude-sonnet-5-6` 100%, `claude-fable-5.2` 90%) vote on every pair in both `AB` and `BA` order. The top 2 scripts are exported to Markdown.

### Step 3: Review & Edit in Google Docs
Publish the workshop output to a Google Doc:

```bash
gdocs mutate import-md /tmp/three_crows_review.md \
  --title "Punland Review — <Scene Name>" \
  --auto-fit-tables
```

- **For subsequent revisions on the same scene:** Create a new tab (`gdocs mutate create-tab`) instead of overwriting in place, so all creator comments are preserved.
- The creator reads **Option 1** (and **Option 2** if mixing lines), edits lines directly in Google Docs, or leaves comments — **no JSON, no chatting per line**.

### Step 4: Apply Approved Lines to Annie & Verify
When the creator says `"apply <doc link>"` (or `"apply Option 1 with my edits"`):
1. Read the edited Google Doc (`gdocs readonly read <DOC_ID>`).
2. Run the deterministic sanity gate (`workshop.py eval --scene <id> --script <exported.md> --det-only`) to catch accidental canon/pronoun/player-first regressions.
3. Update the target Annie room/conversation via `save_game_object` (one save per turn, preserving all existing flags, conditions, and `actions`).
4. Run `lint_game` and confirm **0 errors**.

### Step 5: Playtest on `-dev`
Because Annie is the live source of truth for `-dev`, the updated lines are immediately playable on `-dev`. Any further tweaks go straight back into the scene's Google Doc (Step 3).

---

## Model & Eval Benchmark Notes (Dec 2026)
- **Best pipeline:** `claude-sonnet-5-6` or `claude-opus-5-6` draft → `claude-opus-5-6` surgical editor (`71.7%` pairwise win rate vs. `58.3%` Opus 1-pass and `45.0%` Sonnet 1-pass).
- **Why pairwise > 1–5 rubric:** Absolute 1–5 scores saturate above `4.6` for top models; position-swapped pairwise tournaments cleanly separate good from great.
- **Judge reliability warning:** Always audit order-invariance before adding a new judge model. In testing, `openai/gpt-5.6-sol` (`20%` order-invariant) and `openai/gpt-5.4` (`10%`, picked slot A 95% of the time) had severe position bias, whereas `claude-sonnet-5-6` (`100%`), `claude-fable-5.2` (`90%`), and `claude-opus-5-6` (`87%`) were reliable.
