---
name: dialogue-workshop
description: End-to-end workflow for drafting, evaluating, reviewing in Google Docs, and syncing Punland dialogue changes into Annie. Use whenever rewriting or polishing NPC/scene dialogue in Punland.
---

# Punland Dialogue Workshop & Line-Change Skill

Follow `story/DIALOGUE_PROCESS.md` whenever the user asks to rewrite, workshop, or apply dialogue changes for a Punland scene or NPC.

## Core Rules
1. **Work on one scene/NPC at a time.** Never dump a whole Act into one doc.
2. **Use `scripts/dialogue-workshop/workshop.py`** with Doppler `AGENT_REQUESTY_API_KEY` (`shared/dev`) — never print or log the key.
3. **Never ask the user to edit `.md` or JSON directly.** Always publish the top 1–2 workshopped scripts to a Google Doc via `gdocs mutate import-md` (or a new tab if updating an existing doc with comments) and share the clickable URL.
4. **Preserve comments:** If an existing Google Doc has comments, read them with `gdocs readonly read <DOC_ID>` and address them in a new tab.
5. **Applying approved lines back to Annie:**
   - Read the approved tab from Google Docs (`gdocs readonly read <DOC_ID> --tab <TAB_ID>`).
   - Run `python3 scripts/dialogue-workshop/workshop.py eval --scene <id> --script <file> --det-only` to verify zero canon/player-first/spoiler regressions.
   - Fetch the current Annie room via `get_game_object`, update the `converse` / cutscene lines while preserving all game-logic flags, conditions, and actions, save via `save_game_object` (one save per turn), and verify `lint_game` returns **0 errors**.

## Quick Commands

```bash
# List scenes
python3 scripts/dialogue-workshop/workshop.py list

# Run best-of-4 2-pass workshop + order-invariant pairwise tournament
(
  export REQUESTY_API_KEY="$(doppler secrets get AGENT_REQUESTY_API_KEY --project shared --config dev --plain --silent)"
  python3 scripts/dialogue-workshop/workshop.py run --scene three_crows --out /tmp/three_crows_review.md
)

# Publish to Google Docs
gdocs mutate import-md /tmp/three_crows_review.md --title "Punland Review — Three Crows" --auto-fit-tables

# Run deterministic gate on user-edited script before syncing to Annie
python3 scripts/dialogue-workshop/workshop.py eval --scene three_crows --script /tmp/edited.md --det-only

# Verify judge calibration
(
  export REQUESTY_API_KEY="$(doppler secrets get AGENT_REQUESTY_API_KEY --project shared --config dev --plain --silent)"
  python3 scripts/dialogue-workshop/workshop.py calibrate
)
```
