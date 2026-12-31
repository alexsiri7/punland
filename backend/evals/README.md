# Punland model evals

YAML eval cases checked by `punland-evals` against the real `answer_turn`
(`backend/src/punland_api/turn.py`) and song composition
(`backend/src/punland_api/song.py`).

## Commands

```bash
cd backend
# Install the locked versions with the evals extra (or --extra dev for tests + linting):
uv sync --locked --extra evals && . .venv/bin/activate

# Validate all cases (dialogue + song) without calling any model (runs in CI pytest):
punland-evals --dry-run

# Run against the configured Requesty model (capped at 500 calls by default, max 800):
REQUESTY_API_KEY=... punland-evals --json-out eval-report.json --md-out eval-report.md

# Filter to a subset or smoke-test with 1 run per case:
REQUESTY_API_KEY=... punland-evals --filter sheryl-caw --runs 1

# Chat quality pass: Sonnet 5.5 judges every turn by default (--judge-model to override),
# and the transcripts are written out to read:
REQUESTY_API_KEY=... punland-evals --judge --runs 1 --transcripts-out chats.md
REQUESTY_API_KEY=... punland-evals --judge --judge-model anthropic/claude-sonnet-5-5 --runs 1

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
lines:                          # plain strings or {say | pick_option, fires?, notFires?, ...}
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

### What applies in each case (`plans.json`)

Which parts of the sheet apply in a case's `state` is worked out by the game's engine, not here, and
recorded in `plans.json` with the facts it was worked out from. After adding a case, changing one's
`state`, or changing the story's conditions, triggers, knowledge or hints:

```bash
cd backend && punland-evals --write-states
cd ../frontend && npx vitest run tests/unit/content/eval-plans.test.ts -u
```

A case whose plan is missing or was worked out from other facts fails to load, and `eval-plans.test.ts`
fails when the story has moved on. A case may give its own `state.plan`, which is then used as it is.

The plan is that of the case's start. If the cat learns something mid-chat that the plan waited on,
the run fails with "the case's plan no longer holds": split such a case in two.

### Speed and options

Every dialogue turn is also checked for what the player sees:

- **Speed.** Each turn must answer within `maxSeconds` (on the turn, else the case, else
  `--max-seconds`, 4 s by default). The report gives the turns' p50, p90 and slowest time.
- **Options.** Exactly three, all different, at most 90 characters, no stage directions or
  brackets left in them (the game reads the `(leave)`, `(show: item)`, `(trigger: id)`, and
  `(name)` marks off first), none repeats the character's line, and none that ends the chat is a
  question that isn't a goodbye. `optionsMustSay` / `optionsMustNotSay` (regexes, on a turn or the
  whole case) check their words, e.g. that the cat never names a stranger he hasn't heard of.
- **Deterministic turn assertions.**
  - `no_raw_marks` (boolean, **enabled by default** on every dialogue turn): fails if any
    generated option text still contains an unstripped `(leave)`, `(name)`, `(show: ...)`, or
    `(trigger: ...)` mark.
  - `option_fires` (list of trigger/deal ids): asserts that at least one generated option on the
    turn carries each listed id in `.fires`.
  - `option_names` (boolean): asserts whether at least one generated option has `.names == True`.
  - `mood_in` (list of allowed moods from `conversation.MOODS`) and `gesture_in` (list of allowed
    gestures from `conversation.GESTURES`): assert the character's parsed mood/gesture.
- **Closed-loop option picking (`pick_option`).** Instead of a hardcoded `say`, a follow-up turn
  (after turn 1 or after `opening: true`) may set `pick_option` to pick one of the previous turn's
  generated `Option`s and play its `.text` (plus `showing=opt.show` when it is a show option).
  Supported selectors: `"first"`, `"leave"`, `"trigger"` (or `"trigger:<id>"`), `"show"` (or
  `"show:<item>"`), `"name"`, and `"regex:<pattern>"`. If no generated option matches, the run
  fails cleanly.
- **Opening.** `opening: true` starts the case with the opening turn: the cat walks up, the
  character says nothing yet, and the options are the player's ways to start.
  `openingOptionsMustSay` (regexes) checks the opening options' words, e.g. that one asks to play.
- **World parity (`says` and `hints`).** `punland-evals` loads game-wide `says` and goal/deal
  `hints` via `load_says()` and `load_hints(characters)` (falling back to `frontend/src/content/`
  when not packaged) and forwards both to `conversation.prepare(...)`, matching live `/dialogue/turn`.
- **Judge** (`--judge`). An AI judge (default `anthropic/claude-sonnet-5-5`, matching
  `punland-lines`; override with `--judge-model`) reads the brief, the chat so far, the line and
  the options, each marked with what it does (`[ends the chat]`, `[holds up: item]`,
  `[fires: <trigger>]`, `[asks name]`), and says whether the line fits and the options make sense:
  things the cat could say next, in different directions (never one idea reworded three ways),
  using nothing he doesn't know. It also rules `options_useful`: at least one option plainly moves
  the cat toward his current goal ("I want to play here, how do I do that?"), unless the goal is
  done or the character has nothing to do with it. `judge:` on a case or a
  turn tells it what a good turn looks like there. Judge verdicts are a run's failures like any
  other, so keep `pass` below 1.0 on judged cases.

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

## Obvious-lines review (`punland-lines`)

An AI judge reads every stored line of the story (`say`, `noUse`, deal and trigger `line`s, a
band member's `notYet` answers) in the content folder, each with the lines and effects around it,
and flags the ones that break the stored-lines rules: **obvious** (explains the joke, a clue's
meaning or the solution, recaps Paws's motive or a to-do list, e.g. "Long enough to remember why I
got off that coach"), **narrating** (Paws describes what he does or what the screen shows, e.g. "I
press the buzzer") and **unknowable** (the speaker says what they can't know yet). Hints and chat
briefs are not lines and are not read. The judge is Sonnet 5.5 (`--model` to change it): Haiku
flagged a third of a room's lines.

```bash
cd backend
REQUESTY_API_KEY=x punland-lines --md-out lines.md          # every line (~25 calls, a few minutes)
REQUESTY_API_KEY=x punland-lines --since origin/main        # only lines new since main (a story sync)
REQUESTY_API_KEY=x punland-lines --content /tmp/annie/content --filter rooms/kitchen
punland-lines --dry-run                                     # count lines and calls, no model
```

Fix a flagged line where it is written (Annie, then the story sync brings it here). A line a
person read and kept on purpose goes in `evals/lines-ok.json` with why, and is not read again.
It exits 1 only when a batch got no answer; flags are a report, not a gate.
