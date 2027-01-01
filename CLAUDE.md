# Punland (Tune Story) — notes for Claude Code

Monkey Island-style point-and-click adventure in the browser. A cat in his mid-twenties leaves Literal Village and comes to Punland to make it as a musician. Working title **Tune Story**. Specs live in `openspec/specs/` (punland, scenes, inventory, dialogue, worlds, progress); work items are GitHub issues created from Lachesis.

## Look and feel: read docs/design/STYLE.md first

Every new scene, character, prop or piece of UI follows [`docs/design/STYLE.md`](docs/design/STYLE.md). It is the owner's "Tune Story" design canvas, and the source boards are in `docs/design/canvas/`. In short:

- Indie dusk palette. Two tones per material, light from the upper left, hard flat shadows, no outlines on characters, and a grain overlay.
- Bebas Neue for in-world signs and titles, Inter for the UI. Both are self-hosted, never Google Fonts, because of the CSP.
- Each room is one 3D scene model, `frontend/public/models/scenes/<room>.glb`, seen from its `cam_main` in a 1280 × 640 view, with the UI bar 160 px under it. Every model file follows the asset contract in [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) section 8. The room SVGs in `docs/design/rooms/` are the 2D reference art the placeholder rooms are laid out from.

Every model that ships meets the quality bar in [`docs/design/MODEL_QUALITY.md`](docs/design/MODEL_QUALITY.md) before it ships: look at its previews and at it in the game, then add it to `art/quality.json` as `passed` with its previews folder (`tests/unit/model-quality.test.ts` fails a registry model without an entry). No box heads, hands or feet. Never point Annie at a model until it is live on the dev site: -dev plays Annie's export, so a model Annie names before it is deployed breaks playtesting.

Take colours from `src/presentation/theme.ts` and the CSS variables, not new hex values. The opening pub is **The Three Crows**. The protagonist is **Paws Anka**, a placeholder name chosen 2026-10-24 that may change: it lives only in `frontend/src/content/protagonist.ts`, so read it from there and don't build anything that depends on the exact name.

## Stack

| Part | Tech | Hosted |
| --- | --- | --- |
| `frontend/` | Three.js + Vite + TypeScript. Title screen is DOM; rooms are drawn in 3D on a canvas in a `#game` container, with a DOM UI over it. | Cloudflare Pages project `punland`, git-connected: every push to `main` deploys https://punland.interstellarai.net, and PR branches get preview URLs (`<branch>.punland.pages.dev`). Root dir `frontend`, build `npm run build`, output `dist`. The build first runs `tests/unit/content/shippable.test.ts`: a commit whose content or models don't hold together with its code fails to build, and the site stays on the last good deploy. |
| `backend/` | Python 3.12, FastAPI, uvicorn. | Railway project `punland`, service `api`, root dir `/backend`, deploys `main` from GitHub (Dockerfile + `railway.toml`, healthcheck `/health`). Public at https://punland-api.interstellarai.net. |
| Database (from #10) | Postgres on the shared Supabase projects, one schema + role per app: `punland` on Prod (`goxtnasdisqkfrldtbej`), `punland_staging` on Staging (`xhcfolmrdctmtqgqqxec`). Accessed only by the backend, never from the browser. | — |
| AI dialogue (from #6) | Requesty (OpenAI-compatible router), called only by the backend. | — |

Issue #3 originally asked for both parts on Railway. The frontend went to Cloudflare Pages instead (the hosting the owner's other browser games use); the backend stays FastAPI on Railway as the issue says. Don't move either without the owner.

## Commands

```bash
# frontend
cd frontend
npm ci
npm run dev           # Vite dev server on :5173 (talks to a backend on localhost:8000)
npm run typecheck
npm test              # vitest unit tests (tests/unit/)
npm run check:staging # plays every cutscene and interaction and checks who faces whom and where the camera goes (tests/staging/, ~25 min;
                      # STAGE_ONLY='^pub/bartender#' for some): after changing close-ups, facing, scene models or where people stand
npm run build         # tsc + vite build -> dist/
npm run test:e2e      # Playwright against dist/ served by tests/serve.mjs with the production _headers
                      # (first time: npx playwright install chromium)
npm run video:intro   # records videos/intro.mp4 (repo root, gitignored): a new game, the coach up to the chat with the cop
npm run video:promo   # records videos/promo.mp4: the trailer montage of scripts/video/promo.json (needs ffmpeg)

# backend
cd backend
uv sync --locked --extra dev && . .venv/bin/activate   # the versions in uv.lock, as CI and the Docker image install
                      # after changing pyproject.toml's dependencies: uv lock
ruff check . && ruff format --check .
pytest
punland-api           # uvicorn on $PORT (default 8000)
```

CI (`.github/workflows/ci.yml`) runs all of the above plus audits for known vulnerabilities (`uv audit` on the whole backend lock, `npm audit` on the frontend's shipped dependencies, high severity and up), a Docker build of the backend with a `/health` probe, the unsafe-change checker's own tests, and `openspec validate --specs --strict` (`openspec.yml`). All must be green to merge. The Annie snapshots workflow (`annie-snapshots.yml`) runs after merge, on main, and is not a gate.

## Story sync

The story is authored in Annie and synced here by one standing job: `annie-watch.yml` looks hourly for a new version of the game and starts a Claude scheduled task, which opens a `story-sync-<timestamp>` PR that merges when CI is green (no owner gate). To start it by hand: `gh workflow run annie-watch.yml -R alexsiri7/punland`. The rest of the procedure is in [`story/annie/README.md`](story/annie/README.md).

## Conversations: docs/CONVERSATIONS.md

The direction for dialogue, cutscenes and improv is [`docs/CONVERSATIONS.md`](docs/CONVERSATIONS.md): every moment is written once, as a conversation graph of lines, choices, improv turns and effects. Conversations play in the room, as a cutscene, or in the chat window. NPCs have a personality, goals and knowledge, and the player carries open questions. It is landing in phases. Read it before adding new briefs, triggers or copies of a moment.

## Story writing & playtest QA

- **Writing rules:** Every player-facing line, chat, brief, and puzzle hint follows [`story/WRITING_RULES.md`](story/WRITING_RULES.md) (deadpan locals, Paws's literal-to-catching-on arc, zero omniscience, strict `when` timeliness, punchy 1–2 sentence turns, no puzzle spoilers & coherent lore).
- **Adversarial QA:** Before shipping story or dialogue changes, run the Two-Pass Adversarial QA workflow in [`.agents/skills/adversarial-playtest/SKILL.md`](.agents/skills/adversarial-playtest/SKILL.md) using the CLI playtest harness (`scripts/playtest-cli.ts`) in both offline and AI modes.

### Delivery & Verification Protocol (Default Loop)
Unless the user explicitly asks to pause for review before merging:
1. **Fix & PR:** Implement fixes (3D models, code, docs) on a branch and open a PR; apply live story updates in Annie.
2. **Merge & deploy immediately once CI is green:** Do **not** stop midway to ask the user for permission to merge a PR whose CI checks have passed — squash-merge and delete the branch so changes deploy to `-dev`.
3. **Validate with Adversarial QA:** After fixes are applied, run the two-pass `.agents/skills/adversarial-playtest/SKILL.md` audit to verify zero remaining defects, iterating until clean.
4. **Hand off ready to play:** Report back only when everything is merged, deployed, and verified clean so the user can playtest immediately.

## Architecture: read docs/ARCHITECTURE.md before changing frontend/src

[`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) is the target structure (specs: `openspec/specs/architecture`, `openspec/specs/models`). It splits the code into a pure domain and rules layer (commands to state and events), content and a model registry validated by schemas, and presentation behind a renderer interface (Three.js 3D; the Phaser 2D renderer was removed in B7). It also holds the 3D asset contract for model files. The refactor landed as issues `A1`…`A9` and the 3D work as `B1`…`B7`; both phases are done. The layout below is the current code. Each step updates both this file and ARCHITECTURE.md. Layering is enforced by `tests/unit/architecture.test.ts` (from A1), not by a linter: TypeScript 7 has no JS compiler API for typescript-eslint or dependency-cruiser.

## Layout

```
frontend/
  index.html            title screen markup (Tune Story, New game, Continue); loads src/app/main.ts
  src/domain/           pure model: floor geometry (FloorPoint in a room's FloorUnits, metres or scene pixels, #233; walking round a floor's dents), content types (content.ts),
                        GameState and newGame (state.ts), Command and GameEvent (commands.ts), SaveGame with toSave/fromSave
                        (save.ts), inventory/journey save state, DialogueTurn and the facts a turn sends (dialogue.ts), settled.ts (which characters' triggers are spent or still pending, so a character never asks again for what is done), band.ts (the band: who is in it on what, and the band conditions), a song from the dream (song.ts: what the
                        player came across, a `compose`'s candidates and their hotspots, the fallback song), stats.ts (a stat's value now: its own, or the sum of its parts; the highest of several), spread.ts (who in town holds or points to spread knowledge this game, from its seed), effects.ts (each effect of a list, nested ones too), carry.ts (what can stand on a room's places, and what a patroller may hold at each stop, for the content checks), patrol.ts (a character's rounds of a room: its legs round the floor's dents, and
                        where it is on them), visit.ts (townsfolk who come and go: away, coming, here, going), visitors.ts (routine visitors: a routine character's hotspots follow its routine, made from its defaults where a room has none, #685, only in the rooms its routine names, #733), whereabouts.ts (whereIs and `{where:<character>}` in lines, #733), acts.ts (acts grouped by number, and the acts an item or condition is of, for dev mode's filter), lineup.ts (`{lineup:<ranking>}` in lines: the acts on after the player), notice.ts (NPCs noticing the player, #731: whom each glances at, greetings, fidgets, table chatter, seeded), chatter.ts (overheard chatter, #732: which of a room's `chatter` may play and which does, seeded), names.ts (strangers: a character's `stranger` description until a line the player hears says its name, schema 1.65), sockets.ts (a shuffled patch bay's socket shapes from the game's seed, and `{socket:<pin>}` in lines, schema 1.78), prompt.ts (what of a character's sheet applies now, by id: the plan a chat turn sends, which the backend turns into the prompt, #547), thoughts.ts (the goal to work on now, and the cat's thought of it when left standing about), modelfile.ts (the asset contract's
                        location rule, which assets/validate.ts and Annie's export both run); index.ts exports it all
  src/rules/            pure rules: apply(content, state, command) -> {state, events}, running interactions; isPresent;
                        a room in metres is walked in domain/walkspace.ts (the rooms' camera's scene pixels, #233)
  src/content/          content data: rooms/<room>.json, conversations/<id>.json (conversations as graphs, docs/CONVERSATIONS.md), knowledge.json (the player's questions and what characters know, optional), rankings.json (charts the player climbs, optional), instruments.json (what band members can play, optional), watches.json (what happens by itself once its conditions come to hold, optional), chats.json (the characters' written chats, which Character AI "Offline" plays, schema 1.94, optional), presets.json (dev mode's playtest presets, schema 1.99, optional), items.json, worlds.json, characters.json (with each character's `stays` and `onQuit`, a band member's terms, each character's
                        `deals`, and `plays`: what they play in the band), objects.json, stats.json
                        (career stats), acts.json (acts, their goals, what reaching each does (`onReach`) and which act comes next), protagonist.ts, characters/<id>.json (the
                        character sheets, of which the engine reads the conditions; identical to the backend's copies);
                        validate.ts checks the files ({file, field, message} problems, branded ids); manifest.ts
                        reads a bundle's manifest.json and its schema version; index.ts loadContent() builds Content or throws
  src/content/rooms/<room>.json  room content: its scene model, floor, start point, hotspots: a target (a placed
                        character or object, or a scene node), interactions (verb, item, `when` conditions, effects such
                        as say, goTo, pickUp, talk, changeStat, reachGoal) and `presentWhen` conditions. No screen
                        rects or art names.
  src/content/protagonist.ts  the protagonist's (placeholder) name, the one place it lives in code
  src/assets/           the model registry: models.json (every scene, character and object by model id, e.g.
                        scene/opening, character/bartender: kind and model3d, its glb under public/models/),
                        registry.ts (loads and checks it; model3dFile; modelStates), states.json (each object model's `state_<name>`
                        nodes by file, so they are known without loading it, #590), glb.ts (a dependency-free
                        glb reader), contract.ts (checkModel: one glb against the asset contract; offFloor: floor points
                        on a scene's floor, straight down in metres or raycast from cam_main in scene pixels; groundSeen
                        and seenAt: cam_main's ground through a pixel, and a point back to pixels), metres.ts
                        (roomsToMetres: rooms' floor points from scene pixels to metres through cam_main, #233),
                        sounds.json + sounds.ts (the sound registry: music, ambience and one-shots by id, their
                        .ogg files under public/sounds/ checked against the sound contract, ARCHITECTURE.md §9),
                        pictures.json + pictures.ts (the picture registry: a scene node's full-screen pictures, e.g.
                        the Wall of Fame's band photos in public/pictures/pub/, which a zoom on it opens),
                        effects.ts (every effect outside the room files, for validate.ts to check),
                        validate.ts (validateAssets: the registry against the
                        content and the model files, with each room's hit_<node> nodes and floor points,
                        run in unit tests and as a bundle loads)
  src/services/         api.ts (backend base URL + fetch helpers), auth.ts (sign-in with Google: the redirect, the API's
                        session, Authorization headers), save.ts (SaveStore: local per account + backend), dialogue.ts
                        (BackendDialogue: POST /dialogue/turn), player.ts (the game from before sign-in, and importing it),
                        storage.ts, bundle.ts (fetches a bundle's files), telemetry.ts (play events in batches to POST /telemetry,
                        feedback to POST /feedback; off when Settings' "Share play data" is)
  src/presentation/     renderer.ts (the Renderer interface: SceneView, Pick, AnimationName; no engine imports),
                        audio.ts (the SoundPlayer: Web Audio, silent until the first click or key, cross-fades),
                        theme.ts (design tokens from docs/design/STYLE.md), fonts.ts (self-hosted fonts), style.css,
                        layout.ts (the phone layouts' media queries, which the renderer and style.css's .ui.phone share),
                        fullscreen.ts (full screen and the sideways lock: on the first tap on a touch screen, and ui/fullscreen.ts's button),
                        session.ts (the Session interface the UI sees)
  src/presentation/ui/  the DOM UI over the canvas: index.ts mountUi(container, session, renderer, on, dialogue), overlay.ts
                        (lines it up with the renderer's canvas), uiBar.ts (label, action line, hint), speech.ts, hotspots.ts,
                        inventory.ts (the bag and its panel), callout.ts (an `announce`), remember.ts, worlds.ts, dialogue.ts (the conversation panel), board.ts (a ranking's chart, which a board hotspot or `showRanking` opens), strings.ts (a `connect` string board: photo pins the player ties red string between; with cards, photos strung to conclusions and the story they make, told by the AI); cables.ts draws a `look: "cables"` board as a patch bay: leads hanging from a rail, plugged into shape-marked amp sockets), fade.ts (the view faded to black or white and back by a `fade` effect, a short cut with reduced motion), song.ts (the dream's song: the picks, then
                        the AI asked for the song), progress.ts (career stats, the act's goals),
                        chatEditor.ts (dev mode's chat editor: a box per line of the chat, Save to Annie), lineLog.ts (dev mode's log of the lines said, each there to edit), dev.ts (dev mode, dev site and local builds only, a tab per part, its lists filtered by act (domain/acts.ts): every item to carry or not, and the
                        state of the character being talked to, from the backend's dev-only `debug`),
                        mute.ts (the mute button, and the Settings menu: audio, characterAi.ts's Character AI choice, and
                        feedback.ts's Send feedback report and Share play data),
                        turn.ts (the turn-your-phone-sideways prompt over the game on a phone held upright), picture.ts
                        (the picture view: a zoom on a node with pictures opens them full screen, one per line, whole
                        and still; a click, Escape or Leave closes it, and nothing behind it takes input meanwhile), post.ts (in the online world, a look comes up as a post: a photo of
                        the character a line names, else the thing, the registry's picture or Renderer.photo, with the line as its caption)
  src/presentation/three3d/  the only folder that imports three, the game's renderer: renderer.ts (Three3dRenderer
                        implements Renderer; a WebGL canvas with the scene over the UI bar, the grain overlay, a message on #game
                        without WebGL), room.ts (one SceneView: the room's scene model seen from its cam_main, the models
                        on its floor, floor points <-> the floor mesh, a camera that follows the player in a room bigger than the view, hotspot bounds from models and hit_<node> nodes, picking hotspots then the floor by raycast), actor.ts (a placed model's clips: one AnimationMixer
                        each, cross-faded, idle for a missing clip), dance.ts (the dances any biped does, made from its idle clip), models.ts (the game's registry's glb files, cached, in toon materials, with their clips),
                        look.ts (STYLE.md in 3D: the two-step toon ramp and the lights), mirror.ts (a scene's `mirror_<name>` glass as a real
                        reflection; a zoom on it films over the player's shoulder); room.ts also picks a small hotspot (a map pin)
                        from a finger's width off (44 CSS px, renderer.ts TARGET) and an entity's scene `hit_<hotspot-id>` (the map's buildings), dolly.ts (the camera's moves as pure
                        maths: the dolly zoom on a face, a song's slow push and swing), smoke.ts (a `smoke` effect's cloud, which hides hotspots while they change), face.ts (expressions as morph targets
                        made from a character's face materials, and the open mouth)
  src/app/              main.ts (boot: the game -> title screen -> GameSession -> playGame()), games.ts (the game to
                        play: the built-in one, or loadBundle: a bundle that ?bundle=<manifest path> names, fetched and
                        checked; bundles live in public/bundles/<game>/, ARCHITECTURE.md section 3), game.ts (playGame: the SceneView from the
                        session, canvas clicks -> renderer.pick -> commands, frames -> tick, the UI and mirror),
                        renderers.ts (loads the 3D renderer as its own chunk, after the title screen), title.ts (Continue only when a save of this game exists; why a bundle is refused),
                        signin.ts (the title screen's sign-in gate: nothing plays before it; the dev site's
                        collaborators-only page; the offer to import the game from before sign-in),
                        animation.ts (animate: session events -> the clip each character plays, for renderer.play and the mirror),
                        session.ts (GameSession: the state, dispatch/subscribe, autosave on `saved`, or once what plays by itself is over),
                        sound.ts (soundtrack: the room's music and ambience, the `music` and `sound` effects, to the SoundPlayer),
                        dev.ts (dev mode's store, where there is a dev mode: `__DRAFTS__`),
                        presets.ts (dev mode's playtest presets on the title screen: ready-made games, e.g. a puzzle
                        ready to play, built like a Play from Annie of an act plus conditions made to hold; no saves;
                        the presets themselves are content, content/presets.json, edited in Annie, schema 1.99),
                        chatEdits.ts (dev mode's "Edit chat" on the dev site: the chat just had, fixed, kept in Annie as a written-chat stage),
                        storyRules.ts (all the story requires and gives in a character's chats, read from its triggers, deals, facts,
                        outcomes and hotspots, for Edit chat to show and change, saved by Annie's POST /game/rules),
                        storedLines.ts (which stored line was said, the ones the game says by itself, and fixing one in the game being played),
                        spokenLines.ts (dev mode's Lines log on the dev site: which stored line was said, and fixing it in Annie and in the game being played),
                        characterAi.ts (the Character AI choice: Server, or a model on the device, each turn wrapped in
                        services/deviceDialogue.ts with the server as fallback),
                        notice.ts (drives domain/notice.ts each frame: Renderer.glance, gestures and clips),
                        calls.ts (voices calling now and then from a hotspot of the room, a room's `calls`, schema 1.102: the alley's "Pspsps"),
                        stage.ts (the band on a stage stands idle until a show is on: the player holds their guitar or sings, or somebody performs),
                        chatter.ts (characters of the room talking to each other as the player comes by, a room's `chatter`, schema 1.104),
                        follow.ts (a character walking along with the player, a room's `follows`, schema 1.112; who and where is domain/follow.ts),
                        creep.ts (one character creeping up behind the one the player talks to, a room's `creeps`, schema 1.108; the way is domain/creep.ts),
                        think.ts (left standing about, the cat thinks of the goal to work on now: a `think` after 45 s with no input),
                        rewind.ts (dev mode's list of steps to go to, spokenLines.ts's log, and Pause: goes to a line, room or cutscene beat by drawing the
                        room anew and telling its events again, and holds the game there; presentation/hold.ts is time that stops meanwhile;
                        Replay chat undoes the last chat and starts it again),
                        chatUndo.ts (undoes chats on the backend too: each turn's dev-only `debug.before` sent back to POST /dialogue/restore),
                        patrol.ts (patrols: walks the room's characters round their `patrol` in the renderer, and stops
                        each one the player points at, goes to or talks with, turned to the player),
                        telemetry.ts (trackPlay: the session's events and the player's actions, with what came of
                        them, as play events, a heartbeat of active play with the open goals, and the feedback sender),
                        mirror.ts (data-scene/-world/-player/-hover/-say/-act/-player-animation/-cue on #game)
  scripts/make-placeholders.mjs  writes the placeholder models in public/models/, the room shells laid out in the
                        scene pixels of their reference art, docs/design/rooms/<room>.svg (tests/unit/placeholders.test.ts
                        checks the committed files match it); scripts/glb-container.mjs is the one glb writer it and
                        the test fixtures share
  scripts/annie-snapshots.mjs  after each main deploy, .github/workflows/annie-snapshots.yml runs it to screenshot every
                        room of that deployment and post it with its hotspots to the Annie location that holds the
                        room (named by the room's id), which Annie's room editor draws it in (#130)
  scripts/record-video.mjs  records a clip list (scripts/video/intro.json, promo.json: the room or a new game, a seeded
                        save, steps, scripted improv lines) frame by frame on Playwright's paused clock, waiting on the
                        #game mirror, and encodes it with ffmpeg; .github/workflows/videos.yml records both on main
                        and by hand, as run artifacts, not a gate. --real-model asks a local backend's model instead
  scripts/floor-to-metres.mjs  converts a folder of rooms' floor points from scene pixels to metres (assets/metres.ts),
                        with a report; content is authored in Annie, so converted rooms go back through Annie (#233)
  public/models/<kind>s/<id>.glb  3D models (placeholders, except those built in Blender, which the registry marks
                        "placeholder": false), drawn by three3d: the asset contract, ARCHITECTURE.md §8
  public/sounds/<kind>/<name>.ogg  music, ambience and one-shots, made by art/sound/ (the sound contract, ARCHITECTURE.md §9)
  public/textures/grain.svg  the 3D renderer's grain overlay
  public/title/poster.jpg  the title screen's backdrop (style.css)
  public/_headers       production CSP and security headers (Cloudflare Pages)
  tests/unit/           vitest (jsdom); content/ holds the tests of the real story, and every other unit test runs on
                        fixtures/ (story-free.test.ts enforces it); architecture.test.ts enforces the layers (support/layers.ts holds the layer table);
                        fakes/renderer.ts is a Renderer that records calls, for app tests; renderer.acceptance.test.ts
                        swaps two renderers behind the interface
  tests/e2e/            Playwright; fixtures.ts fails any test on page errors, console errors, CSP violations
  tests/serve.mjs       local stand-in for Pages: serves dist/ with _headers, 404.html for unknown paths
backend/
  src/punland_api/app.py     FastAPI app factory, CORS, /health
  src/punland_api/config.py  settings from env vars
  src/punland_api/auth.py    sign-in with Google (ID token checked against Google's keys), the API's bearer sessions,
                             the signed-in account a request is from; collaborators.py asks Annie who may use the dev site
  src/punland_api/board.py   POST /board/story: a deduction board's story told from the player's strings (only the pairs and
                             whether all are right are sent); {"lines": null} when the model can't, and the board's own lines play
  src/punland_api/telemetry.py  POST /telemetry (play events, kept 180 days in play_events) and POST /feedback
                             (feedback table); scripts/play_report.sql reads where players get stuck
  src/punland_api/song.py    POST /song/compose: the dream's song from the player's picks, by the dialogue's model and
                             budgets (PUNLAND_SONG_MAX_TOKENS); {"lines": null} when the model can't, and the game composes it
  tests/                     pytest
scripts/story-sync.mjs  writes Annie's game export into the repo as .annie-bundle maps it (story/annie/README.md)
art/blender/            the Blender sources: <id>.py builds a model from scratch with bpy and exports its glb to
                        frontend/public/models/ (protagonist.py and opening.py so far), lib/ the helpers they share (rig.py: a
                        biped's armature and anchors from its joints; clips.py: the five clips for it; scene.py: a
                        room's cam_main, floor, hit_<id> nodes, depth ramp and signs, and an interior's closed shell: Room.shell and
                        Room.dress, with close-up previews), examples/rig_demo.py
                        a throwaway second biped, not shipped (ARCHITECTURE.md §8)
art/pictures/           how the 2D pictures were made: wall_of_fame.py (the Wall of Fame's band pictures: prompts,
                        Requesty image model, Real-ESRGAN upscale, 2048 px WebP)
openspec/specs/         the specs (source of truth for behaviour)
docs/design/            STYLE.md (the look) + canvas/ (the owner's design boards) + rooms/ (each room's 2D reference art)
```

## Acceptance tests

Acceptance tests come from the specs (issue #2 and later spec changes): one test per spec scenario, against the public interface only.

- Browser behaviour goes in `frontend/tests/e2e/<capability>.spec.ts` (Playwright). Use the `test` and `expect` from `./fixtures`, not straight from `@playwright/test`.
- Backend behaviour goes in `backend/tests/test_<capability>.py` (pytest, `fastapi.testclient.TestClient`).
- Name each test after the scenario, and put the requirement in a comment.
- A test for a scenario that isn't built yet is marked expected-to-fail. It keeps running, and it flips to a failure as soon as it starts passing, so remove the marker in the PR that implements it:
  - Playwright: `test.fail()` as the first line of the test body, or `test.fail(true, 'needs #4')`.
  - vitest: `it.fails(...)`.
  - pytest: `@pytest.mark.xfail(reason="needs #6")`. `xfail_strict` is on.
- Public interface means what a player sees and does (roles, text, `#game[data-scene]`, the HTTP API), not internal modules.

## Invariants

- **Story is content data.** Rooms, hotspots, items, characters, puzzles and acts are data files, not code (progress spec, "Story as content"). Adding a puzzle must not need a code change. Art is a swappable placeholder file per room, and replacing it must not touch game logic.
- **Sign-in to play** (accounts spec). Every save and chat turn is a signed-in Google account's, keyed by a UUID derived
  from its `sub`, never its email. The browser goes to Google's OpenID Connect redirect (authorization code; no Google script
  on the page, so the CSP has no Google origin), Google sends it back to `/auth/callback`
  (`public/auth/callback.html`), and the API trades the code for its own bearer session. The dev site admits only Annie's
  collaborators, asked of Annie. `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` and `PUNLAND_SESSION_SECRET` on Railway turn it
  on (`scripts/setup-google-login.sh`); a local backend with `PUNLAND_TEST_LOGIN=1` signs in without Google. e2e tests play signed in from a session seeded in storage (`tests/e2e/fixtures.ts`).
- **The model key stays on the server.** The browser never calls Requesty or Supabase directly; everything goes through the backend. No secrets in the repo, in `frontend/`, or in `VITE_*` variables, because anything in the frontend build is public.
- **Secrets** come from env vars on Railway, managed in Doppler. Doppler has no free project slot left, so punland's secrets go in configs inside the existing `shared` project (for example `shared/prd_punland`), synced to Railway. A GitHub Actions workflow's own secrets (`annie-snapshots.yml`'s `ANNIE_API_TOKEN` and `ANNIE_PROJECT_ID`) are GitHub repository secrets instead, since Railway's env vars never reach Actions. `.env` files are gitignored and never committed.
- **AI failures never break the game, and never leave a character silent.** If the AI is unavailable or a turn limit or budget is reached, the character gives a canned in-character line and the panel says why (the turn's `reason`); while it still holds something for the player the panel offers it (rules `offers`: "Show: <item>", "Ask for: <item>", or a trigger's own `ask` words), which plays as using the item on the character; otherwise the conversation ends, saying so (dialogue spec, "Never silent while a character holds what you need"). Every progress trigger needs a way without the AI: a `useItem`, a `use` interaction on the character, or an item its `onFire` gives.
- **CSP without `'unsafe-inline'`.** No inline `<script>`, `<style>`, `style="..."` or `on*=` handlers. Setting `element.style.x` from JS is fine. `connect-src` allows only `'self'` and the API origin. A new origin, or any other header change, needs a matching `frontend/public/_headers` edit, and that edit needs the owner's review.
- **Only build output is served.** Cloudflare Pages serves `frontend/dist/`. Tests, docs and tooling never go into `frontend/public/`.
- **CORS** on the backend allows the production site, `punland.pages.dev` and its preview subdomains (`config.py`), plus localhost outside production. Don't widen it to `*`.
- **Database:** the app touches only its own schema (`punland` / `punland_staging`). No GRANTs, roles, RLS or search_path changes in migrations. Never write to the production database by hand.
- **Desktop browser first** (punland spec). Keep the title screen and the game usable at 960×540 and above. Phones held sideways get their own layout (scenes spec, "Playing on a phone"; `tests/e2e/mobile.spec.ts` runs in the `iphone-13` and `galaxy-s8` Playwright projects).
- For any UI change, run `npm run test:e2e` and look at a screenshot (`await page.screenshot({ path: '/tmp/punland.png' })`), not just the exit code.

## Factory (Archon)

The Archon factory works on this repo: issue pickup, PR review and PR maintenance. A PR for an issue vetted only by the factory's automated screening (`archon:auto-approved`) must pass the `unsafe-change` check (`.github/unsafe-change.yml`). That check holds the following for the owner: changes to CI, `CLAUDE.md`, `frontend/public/_headers` and other Pages routing files, the e2e gate (`tests/serve.mjs`, `tests/e2e/fixtures.ts`, `playwright.config.ts`), `vite.config.ts`, the backend's `config.py`, Docker/Railway config, new dependencies, and new uses of env vars, processes or sockets. Game code, content data, styles and tests pass. Add the `hold` label to park a PR.
