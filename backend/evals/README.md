# Punland model evals

YAML eval cases checked by `punland-evals` against the real `answer_turn`
(`backend/src/punland_api/dialogue.py`) and song composition
(`backend/src/punland_api/song.py`).

## Commands

```bash
cd backend
# Install with the evals extra (or .[dev] for tests + linting):
pip install -e ".[evals]"

# Validate all cases (dialogue + song) without calling any model (runs in CI pytest):
punland-evals --dry-run

# Run against the configured Requesty model (capped at 200 calls by default, max 500):
REQUESTY_API_KEY=... punland-evals --json-out eval-report.json --md-out eval-report.md

# Filter to a subset or smoke-test with 1 run per case:
REQUESTY_API_KEY=... punland-evals --filter sheryl-caw --runs 1

# Report-only mode (used by nightly CI: exit 0 on case failures, non-zero only on harness errors):
REQUESTY_API_KEY=... punland-evals --report-only --json-out eval-report.json --md-out eval-report.md
```

## Dialogue cases (`<character>/*.yaml`)

Each case tests one character under a `GameFacts` state:

```yaml
id: sheryl-caw/example          # optional; defaults to <character>/<filename>
character: sheryl-caw           # optional; must match directory name if set
description: Short summary.
history:                        # optional prior turns (for settled / past-talk tests)
  - speaker: cat
    text: "Earlier line."
settled: [saw-broken-guitar]    # optional prior Conversation.settled
state:                          # validated as GameFacts
  act: "1"
  carrying: [broken-guitar]
lines:                          # plain strings or {say, fires?, notFires?, mustNotSay?, mustSay?}
  - say: "Can I play your stage?"
    notFires: [saw-broken-guitar]
  - say: "Here, look at my guitar."
    fires: [saw-broken-guitar]
fires: [saw-broken-guitar]      # offered triggers that must fire across the run (in order)
notFires: []                    # offered triggers forbidden on any turn (use ["*"] when at least one is offered)
mustNotSay:                     # case-insensitive regexes forbidden in every character line
  - "\\b400\\b"
runs: 5
pass: 0.8
```

## Song cases (`song/*.yaml`)

Each case feeds picks/memories through `song.build_messages` and `song.parse_song`:

```yaml
id: song/coherent-fixture
description: Coherent three-memory set scores high on the 1–5 rubric (#544).
memories:
  - id: sheryl-caw
    name: Sheryl Caw
    kind: character
    notes: ["judged the guitar at The Three Crows"]
    mention: "sheryl|crow|caw"  # optional regex (defaults to name tokens)
  - id: mayor
    name: The Mayor
    kind: character
    notes: ["gave a hair from her mane"]
  - id: guitar
    name: Guitar
    kind: object
    notes: ["mended with the Mayor's hair"]
heard:                          # optional per-character conversation history (like /song/compose)
  sheryl-caw:
    - speaker: cat
      text: "Here, inspect my guitar."
    - speaker: character
      text: "A guitar that works. Caw! I agree: you can play."
score:                          # optional 1–5 rubric band (add once #544 lands)
  min: 4
reorderWithin: 1                # optional: reordered memories score within ±1 (#544)
mustNotSay: []
runs: 5
pass: 0.8
```
