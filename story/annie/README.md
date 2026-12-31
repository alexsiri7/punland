# Annie sync and mirror

## How the story sync runs

Game content authored in Annie reaches this repository through one standing job:

1. [`.github/workflows/annie-watch.yml`](../../.github/workflows/annie-watch.yml) runs hourly, at
   41 minutes past, and reads the game's version (`/game/version`) from Annie. A version already
   in its Actions cache (`annie-game-<version>`) has been handed over, and nothing happens. For a
   new one it fires the Claude scheduled task "Sync Annie's story into punland", and caches the
   version only once that call has succeeded.
2. The scheduled task opens a `story-sync-<timestamp>` pull request with the new content and any
   test fixes it needs. Its instructions live outside this repository, at
   [claude.ai/code/routines](https://claude.ai/code/routines).
3. The pull request merges when CI is green, with no owner gate (owner's decision, 8 Dec 2026).

### Starting a sync by hand

When Annie has changed and the next hourly run is too far off:

```bash
gh workflow run annie-watch.yml -R alexsiri7/punland
```

This does nothing for a version already handed over. To sync the same version again, run the
scheduled task itself from [claude.ai/code/routines](https://claude.ai/code/routines).

### Writing the export locally

From the repo root, with an Annie token of the `game-export` scope (the `snapshots` token the
workflows use gets a 403):

```bash
ANNIE_API_TOKEN=<game-export token> ANNIE_PROJECT_ID=<project-id> node scripts/story-sync.mjs
```

[`scripts/story-sync.mjs`](../../scripts/story-sync.mjs) fetches Annie's game export and writes it
where [`.annie-bundle`](../../.annie-bundle) says. It writes the files as exported and deletes any
`.json` file the export lacks from the folders mapped there, so **review the diff before
committing and restore what only this repository holds**. Known so far: the phone map in
`content/worlds.json`, and `status` and the order of the models in `assets/models.json`.
`content/chats.json` is merged instead: stages Annie doesn't hold stay.

Character sheets are written to both `backend/src/punland_api/content/characters/` (their words, for
the AI) and `frontend/src/content/characters/` (their conditions, for the engine), and must stay
identical.

### After a sync that changes conditions, triggers, knowledge or hints

Which parts of a sheet apply in the backend's eval and settledness cases is recorded by the engine.
Two tests in `frontend/tests/unit/content/` fail when the story has moved on; refresh the records and
commit them (`backend/evals/plans.json`, `backend/tests/settled_cases.json`):

```bash
cd frontend
npx vitest run tests/unit/content/eval-plans.test.ts tests/unit/content/settled-plans.test.ts -u
```

### Editing while a game is played from Annie

Reworded sheet text is told within seconds. A changed condition, or a new trigger, `notYet` or
knowledge entry, needs a reload: the game being played works out what applies from the sheets it was
opened with, and what those don't have is not told.

### Fixing tests in a sync pull request

A failure in `frontend/tests/unit/content/` is about the story: either the story broke, or it
changed on purpose and the test follows it. Every other unit test under `frontend/tests/unit/` runs
on fixture content (`frontend/tests/unit/story-free.test.ts` guards against reading live content or
calling `readBuiltIn()` / `builtInGame()` elsewhere), so a unit-test failure outside
`frontend/tests/unit/content/` is an engine bug. Backend tests and live-story e2e tests do read the
story. Prompt snapshots (`backend/tests/snapshots/`) use their own frozen copy of the story in
`backend/tests/snapshots/story/`, so a story sync neither fails nor updates them.

In particular, `frontend/tests/unit/content/solver.test.ts` plays every act from its own start
without the AI and prints the frontier when it cannot finish:

- **`stuck`** means the solver ran out of reachable states from its current path without finishing.
  It is **not** proof by itself of a dead end: the greedy phase never backtracks, the solver does
  not wait on the town clock for routine characters, run in rooms (`ran` watches), or track
  step-counted gates (`ago` in steps, step-based `showNight`, or `songs` counts above 3), and it
  only takes its listed moves. Inspect the named open goals, frontier, and last moves first; if the
  route genuinely has no offline path (for example, a progress trigger missing its offline `ask`,
  `useItem`, or `give`, or a gate that cannot be reached in sequence), fix the story in Annie rather
  than editing the test.
- **`budget`** means the solver hit its expansion limit before exhausting the search space (either
  looping on repeatable actions while a goal stays unreachable, or hitting a large search space).
  Inspect the named open goals and frontier first; only raise the budget if the act is genuinely
  solvable and simply larger.

Content unit tests, backend tests, and live-story e2e tests look up story prose, names, choices,
and goals by id rather than quoting text, so rewording a line in Annie should not fail tests
unless the change hits one of the known engine prose contracts:

- **Refused chart band name (`frontend/src/domain/band.ts`):** `TAKEN_BAND_NAMES` reserves
  `"The Beetles"`, checked against `rankings.json` (`the-beetles`) by
  `frontend/tests/unit/content/band-name.test.ts`.
- **Online post portraits and band-chat detection (`frontend/src/domain/post.ts`):** `namedIn()`
  matches character names, `stranger` descriptions, `@handle`, and `#hashtag`; group-chat lines
  match `(?:\{band\}|\bband)(?:['’]?s)? group chat\b`.
- **Stranger name reveal (`frontend/src/domain/names.ts`):** `saysName()` reveals a stranger once a
  spoken line contains their character name (or capitalised first word, excluding titles).
- **Fallback goal icons (`frontend/src/presentation/ui/goalIcons.ts`):** when a goal omits `icon`,
  keywords in `${goal.id} ${goal.name}` pick the icon.
- **Song memory topics (`frontend/src/domain/song.ts`):** `memory.topic` maps to
  `frontend/public/pictures/song/topic-<slug>.svg`.
- **Duplicate offline question folding (`frontend/src/app/alike.ts`):** matching a trigger's
  `ask` against a written-chat topic's `ask` relies on English filler words and shared content
  stems.
- **Backend sheet prose signals (`backend/src/punland_api/conversation.py`):** `"your name"` in
  `mustNotReveal` hides the character's name; option-direction phrases (`"in his options"`,
  `"so his options"`, `"include an option"`) in `brief` pass scene notes to Cat Brain; NPC-only
  hint phrases in `says` filter lines out of Cat Brain; `"money in punland is the pund"` prefix in
  `says` is skipped for Cat Brain; `"The cat has found out: "` is stripped as a prefix in `says`;
  `"ask about"` prefix in an objective's `ask` falls back to `natural_ask`; `"goodnight"` in a
  trigger's `condition` (or id `said-goodnight`) blocks client-side `leave` options.
- **Age wording lint (`backend/tests/test_chat_lengths.py`):** any backend content JSON
  (`backend/src/punland_api/content/**/*.json`) matching `\bteen(age|aged|ager|agers|s)\b` fails,
  except `"teenage grey-brown emu"` and `"teenage emu"` in `charli-d-emu-lio.json`.

### Repository secrets

- **`ANNIE_API_TOKEN` and `ANNIE_PROJECT_ID`** (shared with `annie-snapshots.yml`): read the
  game's version from Annie.
- **`CLAUDE_STORY_SYNC_TOKEN`**: the scheduled task's API trigger token. While it is unset, a
  change in Annie is only reported in the workflow's log.

---

## Annie is trusted

Production depends on Annie's security, and that is accepted. The owner decided on 8 December 2026
([#525](https://github.com/alexsiri7/punland/issues/525#issuecomment-7511798960)) that story sync
pull requests merge once CI is green, with no owner gate. So whoever can change the game in Annie,
or control the export Annie serves, can change what players see and the character sheets the
dialogue AI is prompted with, without anyone here reviewing it first. Protecting Annie's accounts,
tokens and server is part of protecting this game.

What stands between Annie and production:

- **CI, for the folders a sync pull request changes.** The required `ci` check runs the content
  validators, unit and e2e tests when `frontend/` changes, and the backend's tests when `backend/`
  does. Character sheets are in both, so a sync of them gets both. All of these catch a story that is broken, not one that is hostile.
- **The bundle writer, where [`scripts/story-sync.mjs`](../../scripts/story-sync.mjs) is what
  writes the export.** It writes only to the places [`.annie-bundle`](../../.annie-bundle) maps, and
  refuses the whole bundle, before writing anything, if a path would leave them, enter `.git` or go
  to a symlink. It does not follow redirects when fetching. It limits where files go, not their type
  or what they say: the mapped folders also hold code, so the trust is not limited to story text.

The Claude scheduled task that
[`.github/workflows/annie-watch.yml`](../../.github/workflows/annie-watch.yml) starts has its
instructions outside this repository. Don't count on the bundle writer's checks for its pull
requests: nothing here enforces them.

---

## Story bible mirror (`story/annie/`, read-only)

The files in this directory are a read-only mirror of the game's story bible in Annie,
previously written by `ops/cron/story-sync.sh` from a read-only database session. Annie does
not currently expose a token-accessible HTTP endpoint for the structured story bible mirror
or open snapshot annotation IDs, so the story sync leaves this directory untouched. Change the story in Annie rather than editing these files by hand.

`story/CANON.md` is the curated story the game implements. Anything tentative, hedged or
tagged `open` goes to `story/PENDING.md` instead.

A location can also carry:

- `location/<slug>/<NN>-<kind>.webp`: its images (reference, mood or sketch), in
  Annie's order. The location's Markdown file lists them with their captions.
- `location/<slug>.map.json`: its top-down map. `widthM` × `heightM` metres;
  each item has a `kind` (object, character, exit, area, note), a `label`, a
  `description`, its centre `x`, `y` and size `w`, `h` in metres from the map's
  top-left corner (y down), `rotation` in degrees clockwise, an area's `points`
  relative to its centre, and an optional `link` to a story object by `name` and
  `slug` (the path of its file here, without `.md`; `null` when the linked
  object was deleted). `background` is the image the map is drawn over, `null`
  when the map has none.
- `location/<slug>.review.md`: notes and name or description changes the owner
  made on game snapshots of the location and that are not resolved yet. Regions
  are in the snapshot's screenshot pixels; the screenshot itself is not here,
  the block names its build and sha256, or says `pruned` when that snapshot is
  gone.
