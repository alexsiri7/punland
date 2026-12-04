# Tune Story frontend architecture

This is the target structure of `frontend/src`, the reasons for it, and the plan to get there. The behaviour it promises is in [`openspec/specs/architecture`](../openspec/specs/architecture/spec.md) and [`openspec/specs/models`](../openspec/specs/models/spec.md). The look is still [`docs/design/STYLE.md`](design/STYLE.md).

The work lands in two phases of small issues, wired in order with GitHub `blocked_by` dependencies:

- **Phase A** refactors the 2D game into these layers. The game keeps working and every test stays green after each step.
- **Phase B** adds the Three.js renderer and the 3D models, then removes the 2D path.

Each issue's title starts with its step (`A1` … `A9`, `B1` … `B7`), listed in [Migration plan](#migration-plan). This file is the reference those issues point to. When a step changes the structure, update this file in the same PR.

## 1. Where the code is today (audit, 2026-10-25)

The skeleton is small (about 1,260 lines of TypeScript) and tidy, with good unit and e2e coverage. But the game logic and the 2D engine are fused together, and that would turn into spaghetti as dialogue, stats, acts and 3D arrive.

| # | Finding | Where | Risk |
| --- | --- | --- | --- |
| 1 | **One class runs everything.** `RoomScene` (389 lines, a `Phaser.Scene`) holds the rules: walking and the pending action after it, hotspot actions, pickups, use X on Y, world switching, dream material, presence of hotspots. It also holds the rendering (layers, sprites, speech text, UI bar), the input, the DOM wiring (hotspot, inventory and world layers), the `data-*` mirroring and autosave. | `scenes/RoomScene.ts` | Every new feature (dialogue #8, stats and acts #11, 3D) has to edit it. The rules can't be unit-tested without Phaser. 3D would mean rewriting the rules. |
| 2 | **The game state is mutable and scattered.** `Inventory` and `Journey` are mutable classes handed between scene restarts. The room, the position, the selected item and the walk target are private fields of the scene. A save is put together by hand in `persist()`. | `inventory.ts`, `journey.ts`, `RoomScene` | Nothing owns "the state", so there is no single place to save, restore, replay or test it. #11 would add a third and a fourth mutable bag. |
| 3 | **Content is typed by assertion, not validated.** `rooms.ts` casts JSON to `Room`. `items.json` and `worlds.json` are imported as is. The checks live in unit tests (`rooms.test.ts`), not where the data is loaded. | `content/*.ts` | A typo in a content file gets past the type checker. The only guard is whichever test someone remembered to write. |
| 4 | **Presentation data is mixed into game content.** A hotspot's screen `rect` sits next to its rules. Actors are matched to hotspots by art-layer id (`layer.actor === hotspot.id`), and the protagonist by `PROTAGONIST.actor`. | `content/rooms/*.json`, `RoomScene.create` | A 3D model has no screen rect and no art layer. 3D would need content changes in every room. |
| 5 | **The UI is half canvas, half DOM.** The hotspot buttons, inventory and world switcher are DOM (good). The UI bar text (location label, action line, hint) and the speech line are Phaser text. | `RoomScene.drawUiBar`, `say` | The dialogue panel (#8) and any renderer swap would have to re-implement canvas text. |
| 6 | **The interaction model is closed.** One `action` per hotspot (`say`, `exit`, `pickup`) plus `uses`. There are no conditions, verbs, multiple effects or flags. | `content/rooms.ts` | Talking (#8), stats and acts (#11) and real puzzles need new cases in the `switch` in `RoomScene.run`, which is code, against the "story as content" invariant. |
| 7 | **Infrastructure is tangled with the domain.** `save.ts` holds the save format, its validation, the local store and the HTTP store. `SaveGame` is built in the scene. | `save.ts` | Fine at this size. But the save format should be the domain's serialised `GameState`, and the stores should be swappable services. |
| 8 | **Nothing enforces boundaries.** There is no linter, and no import rules. | — | Clean layering would erode one PR at a time. |

What is already right, and stays: data-driven rooms, the `SaveStore` interface (local plus backend, newest wins), DOM-first accessible controls, the `#game` `data-*` test interface, the CSP discipline, `theme.ts` tokens, and the acceptance-test conventions.

The backend talks to the frontend through two endpoints only: `/saves` (`GET`, `PUT`, `DELETE`, keyed by `X-Player-Id`, body = `SaveGame`) and, from #6, `POST /dialogue/turn` (`{character, reply, carrying}` → `{line, options[{text, reaches_goal}], goal_reached, ended}`). Character sheets for the AI live in the backend (`backend/src/punland_api/content/characters/<id>.json`). The frontend's character ids MUST be the same ids. This plan does not touch `backend/`.

## 2. Layers

```
frontend/src/
  domain/        pure model: ids, geometry, GameState, Content types, inventory/journey state functions
  rules/         pure: commands -> (state, events); tick (walking); interactions, conditions, effects
  content/       JSON content + loaders/validators -> domain Content (worlds, rooms, items, characters, objects); a bundle's manifest
  assets/        model registry: entity id -> its 3D model (glb + metadata) + validators
  services/      infrastructure: api.ts, save stores (local, backend), player id, storage, dialogue client, bundle fetches
  presentation/
    renderer.ts  the Renderer interface and its types (no engine imports)
    ui/          DOM overlay: UI bar, action line, speech, hotspot buttons, inventory, world switcher, dialogue panel
    theme.ts     design tokens (palette, fonts, sizes); fonts.ts; style.css
    three3d/     the 3D renderer: the ONLY folder that imports `three` (from B2)
  app/           composition root: main.ts boot, the game to play (games.ts: built in or a bundle), title screen, GameSession, data-* mirror, autosave wiring, renderer choice
```

**Allowed imports.** A layer may import itself and the layers in its row, nothing else.

| Layer | May import | Must not touch |
| --- | --- | --- |
| `domain` | — | any other layer, `three`, `document`/`window`/`localStorage`/`fetch`, `import.meta.env` |
| `rules` | `domain` | the same as domain |
| `content` | `domain` | renderers, DOM, network. `import.meta.glob` of JSON is allowed. |
| `assets` | `domain` | renderers, DOM, network (JSON manifests only) |
| `services` | `domain` | `rules`, `content`, `presentation` |
| `presentation/renderer.ts`, `presentation/ui` | `domain`, `assets` (types), `presentation/theme` | `rules` (UI only shows events and sends commands through the session), `three` |
| `presentation/three3d` | `presentation/*`, `domain`, `assets`, `three` | `rules`, `services` |
| `app` | everything | — |

**How it is enforced: an architecture unit test, not a linter.** `frontend/tests/unit/architecture.test.ts` (added in A1) reads every file under `src/`. It extracts static imports, `export … from`, dynamic `import()` and `import.meta.glob` specifiers, resolves relative ones to a layer, and fails on any import outside the table above. It names the file and the import. It also fails on browser globals (`document`, `window`, `localStorage`, `fetch`, `navigator`) in `domain/` and `rules/`.

The reasons for a test rather than a lint tool:

- **The tools don't support the compiler.** The repo is on TypeScript 7 (the native compiler), which has no JavaScript compiler API. typescript-eslint (so eslint-plugin-boundaries too) supports `typescript < 6.1`, and dependency-cruiser needs that API (or swc) to parse `.ts`.
- **It costs nothing to add.** A test adds no dependency, no `package.json` script and no CI change, so it runs in the existing `npm test` CI step, and factory PRs that touch it pass the unsafe-change check.

If a TS-7-compatible linter is wanted later, Oxlint (Rust, parses TS itself) is the candidate. The test stays the source of truth for layering.

`tsconfig.json` is `strict`, with `noUncheckedIndexedAccess`, `exactOptionalPropertyTypes` and `noImplicitOverride` on (from A1).

Code that A1 moved into a layer but that still imported across the table was listed in a baseline file, which only shrank as each step removed its imports. The last entry went with A5, and A9 deleted the file: the test checks `src/` against the table alone.

## 3. Domain model (`domain/`)

The domain is plain, serialisable data: no classes with hidden state, no engine types. Ids are branded strings (`type RoomId = string & {readonly __brand: 'RoomId'}`), made only by the content validators.

```ts
// Coordinates on a room's floor, in the room's units (issue #233). In metres, a floor point is
// (x, z) on the scene model's ground plane (glTF axes, the origin at the front centre of the
// walkable area): content writes it {x, z}, and the domain keeps it as {x, y} with y = z, so
// larger y is nearer the camera either way. Any camera can see it, so a room can be bigger than
// one view, with a camera that follows the player (Room.camera). The older form, read while
// content moves to metres, is the scene-pixel position (1280 x 640) where that spot of floor
// appears through the room's fixed cam_main, written {x, y}; the renderer maps it to the floor by
// raycasting from cam_main (section 7). Every point of a room is in its floor's units, and an
// exit's `at` in the units of the room it leads to (content/validate.ts). The rules walk a room
// in metres in the scene pixels of the camera every room is built with (domain/walkspace.ts, a
// projective map of the ground), so the pace on screen and the ways round things stay as they
// were in pixels. Saves write each point as its room's content does, and a point saved in the
// other form is not resumed (the room's start).
// Either way lines on the floor stay straight. The floor may have dents: the player walks round them by their
// corners (domain/geometry.ts walkPath, the shortest way through the floor's concave corners),
// and round the footprints of the characters and props standing on it (see "Walking round
// characters and props" below).
interface FloorPoint { x: number; y: number }
type FloorUnits = 'metres' | 'scene';
// A room bigger than one view: the camera pans from cam_main after the player, within bounds.
interface RoomCamera { follow: true; bounds?: { minX: number; maxX: number; minZ?: number; maxZ?: number } }

interface World     { id: WorldId; name: string; start: RoomId; locked?: string; unlockWhen?: Condition[] }  // locked until they all hold
interface Item      { id: ItemId; name: string; noUse: string; model: ModelId; uses?: ItemUse[]; onUse?: Reaction[] }  // uses: other items used on it; onUse: used on its own
interface Character { id: CharacterId; name: string; model: ModelId; onGoal?: Reaction[] }  // the id is also its backend sheet's id
interface Prop      { id: ObjectId; name: string; model: ModelId }  // a reusable prop, e.g. the Song Master's flyer
interface Room {
  id: RoomId; world: WorldId; model: ModelId;            // the scene's model (its glb)
  label: string; place: { verb: string; name: string }; hint: string;
  start: FloorPoint; walkable: FloorPoint[];             // edges don't cross; dents allowed
  hotspots: Hotspot[];
  onStart?: Reaction[];                                  // its cutscene: at the start of a play (#116) and on coming in
}
interface Hotspot {
  id: HotspotId; name: string; verb: string;             // default verb shown on hover
  target: { entity: CharacterId | ObjectId; at: FloorPoint } // a placed reusable entity...
        | { node: string };                              // ...or a part of the scene model (door, board)
  walkTo: FloorPoint;
  interactions: Interaction[];                           // see rules
  presentWhen?: Condition[];                             // e.g. not picked up, dream material gathered
}

interface GameState {
  room: RoomId; at: FloorPoint;
  inventory: { carried: ItemId[]; pickedUp: ItemId[] };
  journey: { left: Partial<Record<WorldId, Place>>; gathered: string[] };
  flags: Record<string, boolean | number | string>;      // puzzle state
  stats: Record<StatId, number>;                         // career stats
  act: ActId; goals: GoalId[];                           // the act being played, and its reached goals
  addedGoals: GoalId[];                                  // its hidden goals an addGoal or reachGoal showed (#188)
  visited: RoomId[];                                     // every room the player has been in (#116)
  back: Place | null;                                    // where a goBack returns to: the room last left by goTo or goBack
  placed: Record<string, FloorPoint>;                    // where `move` effects left placed entities, by "<room>/<hotspot>" (#175)
  // transient, never saved:
  selected: ItemId | null;
  walk: { target: FloorPoint; then: { hotspot: HotspotId; item: ItemId | null } | null } | null; // on arrival: the hotspot's interaction, or use `item` on it
  saying: { line: string; by: 'player' | CharacterId } | null;
  cue: { ms: number; effects: Effect[]; hotspot: HotspotId | null } | null; // a wait counting down, and the effects after it
}
```

- **Content shapes today.** `domain/content.ts` holds the content types as the files have them: items keyed by id, and no `model` on items yet. `content/characters.json` lists the characters (`{ id, name, model }`) and the protagonist's display data (`protagonist: { model, name? }`: Tune Story's gives no name, so the validator takes it from `content/protagonist.ts`, and another game's bundle names its own); `content/objects.json` lists the props. `Content` carries them by id (`characters`, `objects`, `protagonist`) beside the start room and items. A `model` (`ModelId`) is an id in the model registry (section 6), such as `character/bartender`; since A8 a room has one too (`scene/<room>`). `ModelId` is a plain string: the content validator can't see the registry, so the asset validators check that each one is there. Since A7 a hotspot has `target`, `interactions` and `presentWhen` as above; `node` is the hotspot's id for now.
- **Validated content (A6).** `content/validate.ts` checks `worlds.json`, `items.json` and `rooms/<room>.json` (a room's id is its file name) by hand, in the style of `isSaveGame`: the shapes, that every room, item, world, character and object an id names exists (a `talk` names a character, a `target` a character or an object), known verbs, conditions and effects (each condition and effect has exactly one of its kind's keys), an `item` only on a `use` interaction, unique ids for hotspots per room and for characters and objects, a floor whose edges don't cross with the room's `start`, every `walkTo` and every `goTo`'s `at` on the right floor (an entity's `at` only on its room's 3D floor, which the asset validators check: a shopkeeper may stand behind a counter), `goTo`s that stay in their world, worlds that start in their own rooms, and a `model` on every room (the asset validators check what it names, section 6). A problem is `{file, field, message}`, with `field` a JSON path such as `hotspots[0].interactions[0].effects[0].goTo`. `validateContent(files)` lists every problem, and `content/index.ts` `loadContent(files?)` builds the `Content` from the real files (or the ones given) or throws, listing them; `app/main.ts` loads it before the title screen, through `app/games.ts` `builtInGame()` (or a bundle's, below). A new game starts in the first world's start room. The ids in a `Content` (`RoomId`, `ItemId`, `WorldId`, `HotspotId`, `CharacterId`, `ObjectId`) are branded by the validator. `GameState`, commands, events and the renderer types still hold plain strings: commands and saves hand ids in unchecked, and the rules look them up in the content.
- **Save format.** `SaveGame` stays `version: 1` and only grows by optional fields, so old saves still load (architecture spec, "An older save"). `domain/save.ts` holds `SaveGame` (with an optional `at`, the spot the player stood on, since A7 the optional `flags`, since #11 the optional `act`, `goals` and `stats`, since #116 the optional `visited` and `back`, and since #143 the optional `gameId`, and since #188 the optional `addedGoals`, left out when none are), `isSaveGame(value)`, the shape check every store runs on what it loads (fields it doesn't know are ignored), `toSave(state)` and `fromSave(save, content)`, which drops unknown ids the way `game.ts` does today: an unknown act resumes at the first act, goals (reached or added) not in the act's tree are dropped, a stat the save lacks starts at its `start`, a save without `visited` has visited only its room, and a `back` in a room the content no longer has is dropped. `toSave` leaves out `savedAt`: the rules read no clock, so whoever writes the save stamps it.
- **Bundles (#143, bundle-loading spec).** A game exported by Annie is a bundle: `manifest.json` (`{ game, name, schemaVersion: "<major>.<minor>", files }`, other fields ignored) and the files it lists, at the paths the validators name them by (`content/…`, `assets/models.json`, `characters/<id>.json`). A published bundle lives in `frontend/public/bundles/<game>/`, and `/?bundle=<manifest path>` plays it; with no parameter the game built in (Tune Story, id `tune-story`) plays. `content/manifest.ts` `readManifest` refuses a major schema version other than `SUPPORTED_SCHEMA`'s (any minor of it plays), and `app/games.ts` `loadBundle` refuses a manifest on another origin, then fetches the content files and the registry (`services/bundle.ts`), checks them with `readContent` and `validateAssets`, and hands back the `Game` (`{ id, name, content, registry }`) or the problems, which the title screen lists instead of New game. A bundle names its models by their path on the site, `model3d.file`, as the Punland repository holds them (the owner's decision on interstellarai.net#322): it doesn't carry them. Character sheets are the backend's to read, never the browser's to send: a sheet is the AI's prompt. Each `POST /dialogue/turn` of a bundle game names that game (`services/dialogue.ts` `BackendDialogue`, given `dialogueGame(game)` in `app/main.ts`); Tune Story's send none. The backend keeps Tune Story's sheets in `backend/src/punland_api/content/characters/` and reads any other game's from its bundle on the production site, `https://punland.interstellarai.net/bundles/<game>/`: the `characters/<id>.json` files its manifest lists (`backend/src/punland_api/bundles.py`, re-read every 5 minutes), so a bundle's folder must be named by its game id: `readManifest` takes only a game id the backend does (lowercase letters, digits and dashes, at most 40), and `loadBundle` refuses a manifest anywhere but `/bundles/<game>/manifest.json`. Pages preview deployments' bundles are never read. A bundle game's conversations are stored under `<game>/<character>`, apart from Tune Story's. Saves carry the `gameId` they were made for (`services/save.ts` `savesFor` stamps it); the title screen continues only a save of the game being played, or one without a `gameId`, and says when the save is another game's.
- **Hotspot rects.** A hotspot has no screen rect in the room content (since A8). The renderer derives it from the projected bounds of the hotspot's hit area in its model (B3); the 2D rects that A8 put in the registry went with B7.
- **Stats and acts (#11).** `content/stats.json` lists the career stats in display order (`{ id, name, start }`: followers, musicians, practice, instruments), and `content/acts.json` the acts (`{ id, name, goals: { id, name }[], next?: { act, when? }[] }`); a new game starts in the first act with each stat at its `start`. Goal ids are unique across acts. `GameState.goals` holds the reached goals of the current act only. An act ends when all its top-level goals are reached, and the first `next` entry whose conditions all hold starts at once, with no goals reached; the validator requires the last entry to have no `when`, so one always does. An act without `next` is final. That is how the last act is chosen from the player's decisions (`flag` and `goal` conditions) and stats (`stat`): Acts 1 and 2 have one `next` each, and Act 3 has one per ending. The effects `changeStat` and `reachGoal` and the conditions `stat`, `act` and `goal` (section 4) are the only way the story reads and changes them. A character's `onGoal` reactions (`{ when?, effects }[]`) are what a conversation that reaches its goal does (section 4, "Dialogue"); the validator keeps `goTo`, `goBack`, `pickUp` and `talk` out of them, since they need a hotspot. Act 1's goals are the Three Crows' conditions (#71, `story/CANON.md`): a working guitar, a song of his own and someone who lives here; Acts 2 to 4 are stand-ins until the story has them.
- **A song from the dream (worlds spec, "A song from the dream").** `GameState.met` records what the player came across, by id, with how (`seen`: a character or object a present hotspot of the room places, unless it only leads somewhere, such as a map pin; `held`: an item picked up or given, an object held up; `talked`: a conversation, a chat, a line said, a trigger fired) and the room it was first met in; the rules note it after every command that changed something (`noticing`), and a save from before it works it out from the rooms visited, the items and the triggers fired. A `compose` effect (only in a room's file, where a `wait` may go) shows its candidates (`domain/song.ts` `songCandidates`: talked, then held, then seen, then first met; an item stands for the object of its id; at most one per spot; filled up from `essentials`) at its `spots`, and keeps the rest of its effects in `GameState.composing`, not saved. The renderer draws a room's hotspots as it shows it, so the content loader gives a room with a `compose` a hidden hotspot per candidate (`withMemories`, `Hotspot.memory`, id `memory:<entity>`), present only while it is a candidate, and drawn no taller than the player (`SceneEntity.fit`). While composing, only those take input: a click picks one or drops it (`songPicked`); with all picked, `songRequested` carries the picks with notes of this game, the song sheet (`presentation/ui/song.ts`) asks the backend (`POST /song/compose`) and answers `songComposed` with its lines, or null, when the rules compose it with `fallbackSong`. The song is saved (`GameState.song`) and a `sing` effect says it, two lines at a time, or its own text in a game with none. Bundles from schema 1.9 may use them.
- **Goal trees (#188, progress spec "Goals as a tree").** A goal may hold `goals`, its children at any depth, and be `hidden: true`; ids stay unique across the whole game, nested ones included, so `reachGoal` and `goal` name any of them. `domain/content.ts` `goalTree(act)` walks an act's tree with each goal's ancestors, and `domain/state.ts` `isGoalShown` says whether one shows: it is reached, or it and every goal above it is not hidden or is in `GameState.addedGoals`. The starting goals are the first act's that aren't hidden; an old save has none added. `addGoal` adds a hidden goal of the current act and its hidden ancestors (`goalAdded`; nothing when it already shows), and `reachGoal` adds a hidden goal the same way, silently, as it reaches it. Reaching a goal then reaches each parent whose children are now all reached, hidden ones included, child first and upward, each `goalReached` naming the child that `completedBy` it; a `reachGoal` aimed at a parent leaves its children alone. Only once that chain settles does the act end and the next start (clearing `goals` and `addedGoals`), and the effects after the `reachGoal` run. A goal may list `opens`, goals of its own act that are added (`goalAdded`, as `addGoal`) once it is reached, after the parent chain and before the act can end. The validator reads nested and hidden goals and `opens` (only goals of the same act), rejects a goal id used twice anywhere, and an unknown goal in `addGoal`, `reachGoal`, `goal` and `shown`. Bundles from schema 1.3 may use them.

## 4. Rules (`rules/`): commands, events, interactions

`Command` and `GameEvent` are types in `domain/commands.ts`, so presentation can send the one and draw the other without importing `rules/`; `rules/` re-exports them with `apply`.

```ts
type Command =
  | { type: 'walk'; to: FloorPoint }                       // a floor click; the rules clamp it to the floor
  | { type: 'activate'; hotspot: HotspotId }               // default verb, or "use selected item on"
  | { type: 'select'; item: ItemId | null }
  | { type: 'combine'; item: ItemId; on: ItemId }          // the selected item used on another carried one (#71)
  | { type: 'useItem'; item: ItemId }                      // a carried item used on its own: its onUse, else it is selected (#116)
  | { type: 'enterWorld'; world: WorldId }
  | { type: 'begin' }                                      // the room is first shown: its onStart cutscene (#116)
  | { type: 'tick'; dtMs: number }                         // advances walking and a wait; runs `walk.then` on arrival, the cue's effects once it is over
  | { type: 'dialogueResult'; character: CharacterId; goalReached: boolean }; // from #8's panel

type GameEvent =
  | { type: 'moved'; at: FloorPoint } | { type: 'arrived' }
  | { type: 'said'; line: string; by: 'player' | CharacterId } | { type: 'hushed' }
  | { type: 'pickedUp'; item: ItemId; hotspot: HotspotId } | { type: 'itemAdded' | 'itemRemoved'; item: ItemId }
  | { type: 'used'; item: ItemId; hotspot: HotspotId }    // an accepted use, before its effects (B5)
  | { type: 'selected'; item: ItemId | null }
  | { type: 'roomChanged'; room: RoomId; at: FloorPoint } | { type: 'worldChanged'; world: WorldId }
  | { type: 'worldUnlocked'; world: WorldId }              // its unlockWhen came to hold (#71)
  | { type: 'hotspotShown' | 'hotspotHidden'; hotspot: HotspotId }
  | { type: 'conversationStarted'; character: CharacterId }
  | { type: 'gathered'; material: string }
  | { type: 'statChanged'; stat: StatId; value: number }
  | { type: 'goalReached'; goal: GoalId; completedBy?: GoalId }  // completedBy: the child whose reaching completed it (#188)
  | { type: 'goalAdded'; goal: GoalId }                    // an addGoal showed it (#188)
  | { type: 'actStarted'; act: ActId }                     // the act ended and this one started
  | { type: 'saved' };                                     // state worth persisting changed

function apply(content: Content, state: GameState, command: Command): { state: GameState; events: GameEvent[] };
```

- **Dialogue.** `dialogueResult` and `conversationStarted` arrived with the dialogue panel (#8); A2 has the rest. A `talk` effect starts the conversation, and the panel shows the character's `name` from `characters.json`. The rules keep the character in the transient `GameState.talking` (never saved) until a `leave` command (the panel's Leave or Escape, or the character ending the conversation) or a room change; while it is set, or a cutscene's `chat` is, they refuse `walk`, `activate`, `select`, `combine`, `useItem`, `enterWorld` and `begin`, so a click on another character, the floor or a door does nothing, and the UI makes the room's hotspot buttons, the inventory and the worlds `inert` and ignores canvas clicks (dialogue spec, "Leaving and failure"). A `dialogueResult` that reaches the goal runs the effects of the character's first `onGoal` reaction whose conditions hold, then saves (#11); with none, or when the goal isn't reached, it changes nothing.
- **The rules are pure.** `apply` never mutates its input, reads no clock and no randomness, and needs no DOM. That is how the spec scenario "Playing without a renderer" is tested.
- **Walking is a tick.** `tick` is the old `RoomScene.update()` at `WALK_SPEED`, and the app's frame loop sends it. The `walk` command clamps its target to the floor and out of every footprint with `nearestFree`.
- **Walking round characters and props.** Every character or prop a present hotspot of the room places is an obstacle: `footprint(at)` (`domain/geometry.ts`), an octagon on an ellipse round where it stands now (`placedAt`: where a `move` left it, else `target.at`). Its size is `FOOTPRINT_RADIUS` (0.4 m: the entity's half-width and the player's, since the player walks as a point) through `cam_main`'s lens, which every room shares relative to the front of its floor: a floor metre is about 124 px across at row 480 and 176 at row 612, and a quarter to a third of that deep, so a footprint is about 100 x 21 px at row 480, 118 x 30 at row 540 and 141 x 43 at row 612. It is the same for every model (the rules don't read the model registry; a coach gets a person's footprint). `walkPath(from, to, floor, obstacles)` is a visibility graph over the free floor's corners (the floor's concave corners, the obstacles' corners, and where their edges cross), searched with A*; a segment may run along a footprint's edge but not through it. An obstacle that `from` or `to` is inside is left out, so the player steps out of one they stand in and a hotspot's `walkTo` (or a cutscene's `move` of the player) is reached even inside a footprint. With no way through, the walk ends at the reachable corner nearest the target: `walkOn` ends a walk where its path does, never on an unreachable target. The path is found afresh each tick (a few ms at worst for ten overlapping footprints on a dented floor), so a moved entity is walked round where it stands now; entities moved by cutscenes don't avoid each other. A player `move`'s wait is the path's length at `WALK_SPEED`. Furniture (counters, stands) is not an entity: the room's floor has a dent round it.
- **Interactions** replace `action` and `uses` (A7):

  ```ts
  interface Interaction {
    verb: 'look' | 'use' | 'talk' | 'pickup' | 'go';   // 'use' with `item` is "use X on Y"
    item?: ItemId;
    when?: Condition[];                                // all must hold
    effects: Effect[];                                 // run in order
  }
  type Condition = { has: ItemId } | { pickedUp: ItemId } | { gathered: string } | { flag: string; is?: boolean | number | string } // `is` is true when left out
    | { stat: StatId; atLeast: number } | { act: ActId } | { goal: GoalId }  // `goal`: reached in the current act
    | { shown: GoalId }                                       // shown in the current act, or reached (#188)
    | { visited: RoomId } | { world: WorldId }                // `world`: the player is in it; only in an item's onUse (#116)
    | { not: Condition };
  type Effect =
    | { say: string; by?: CharacterId } | { goTo: RoomId; at?: FloorPoint } | { goBack: true } | { wait: number }  // wait: ms (#116)
    | { pickUp: ItemId } | { give: ItemId } | { take: ItemId }
    | { gather: string } | { set: string; to: boolean | number | string } | { talk: CharacterId }
    | { changeStat: StatId; by: number } | { reachGoal: GoalId }   // a goal of another act, or one reached, does nothing
    | { addGoal: GoalId }                                          // shows a hidden goal and its hidden parents (#188)
    | { move: HotspotId | 'player'; to: FloorPoint; from?: FloorPoint };  // scene points, off-screen for an entity (#175)
  interface Reaction { when?: Condition[]; effects: Effect[] }   // a character's onGoal, an item's onUse, a room's onStart
  interface ItemUse extends Reaction { item: ItemId }              // an item's uses
  ```

  Activating a hotspot with no item selected runs its first interaction without an `item` whose conditions hold; when none holds, nothing happens. With an item selected, it runs the first `use` interaction for that item whose conditions hold, or else says the item's `noUse`. The verb names what an interaction is; the hotspot's `verb` stays the text shown on hover. After the effects, the rules compare each hotspot of the room with its `presentWhen` and send `hotspotShown` or `hotspotHidden` for the ones that changed. `pickUp` records the item as picked up for good (a `presentWhen: [{ not: { pickedUp } }]` hides its hotspot), `give` and `take` only move it in or out of the inventory (`itemAdded`, `itemRemoved`), and `gather` is the dream material that used to be a hotspot's `dreamMaterial`. Adding an effect or condition is a rules change with unit tests. Adding a puzzle that uses existing ones is content only (progress spec, "Adding a puzzle").
- **Lines said by characters (#71).** A `say` with `by` is that character's line, in the `said` event and `GameState.saying`; without it the player says it. Lines said by one command's effects come in turn (section 5), so a run of `say` effects plays like a cutscene, such as the Song Master's lesson. A line said after a `goTo` is dropped with the room it was said in, so content says nothing after one.
- **Items used on items (#71).** `combine` uses the selected `item` on `on`, another carried item: the first of `on`'s `uses` for `item`, then of `item`'s `uses` for `on`, whose conditions hold runs its effects, after deselecting and hushing, as a reaction (no `goTo`, `goBack`, `pickUp` or `talk`). With none, or an item not carried, it selects `on`, as the `select` the inventory sent before it did. The mane string on the broken guitar is one.
- **Cutscenes, the map and going back (#116).** Canon's Act 1 opens with the Arrival in the coach station, and its map opens a Map room that closes back where it was opened. Each is content over four primitives:
  - A room's `onStart` is its cutscene (it may end by leaving with `goTo` or `goBack`, but not `pickUp` or `talk`). Its first reaction whose conditions hold also runs each time the player comes into the room, through a `goTo` or `goBack` (after the effects left in that list) or `enterWorld`, chaining at most 8 rooms in one run (`MAX_ENTERED`), so content that loops stops (scenes spec, "Room cutscenes"). At the start of play, `begin`, which `playGame` dispatches once the first room is drawn (lines said before then are dropped), runs its first reaction whose conditions hold. The Arrival's are `not arrived` and `not visited opening`, so a game started outside the pub before #116 doesn't play it.
  - A `wait` effect paces a cutscene: `runEffects` stops there and keeps the effects after it, with the interaction's hotspot, in the transient `cue`; `tick` counts it down and then runs them, each stretch with its own hotspot diff, `worldUnlocked` and `saved`. While `cue` is set the rules ignore `walk`, `activate`, `select`, `combine`, `useItem`, `enterWorld` and `begin`, so the player has control back when the cutscene ends. A click's effects with two lines or more are an exchange (`exchange` in `rules/apply.ts`): paced the same way, so they hold input too, while a single line may still be clicked away. While `cue` is set or the player is hidden, `playGame` gives the game container the `busy` class, an hourglass pointer over everything. A `chat` effect starts a cutscene's chat (`GameState.chat`, `chatStarted`): the dialogue panel shows its lines (no replies, Leave or input), `speech.ts` shows none over the speakers, and framing holds the close-up on the character, through the player's moves; it ends (`chatEnded`) when the cue runs out, at a `talk`, or on a room change (dialogue spec, "A cutscene's chat"). `begin` follows each line of an `onStart` with a `wait` as long as the speech line shows it (`speechMs`, in the domain so the rules can read it), so the last line has gone before the player can click it away; content writes only the beats between lines. The coach is an entity hotspot shown while the flag `coach` is `in`, set between two waits.
  - `GameState.visited` lists the rooms the player has been in (`arrive` adds each), for the `visited` condition, which marks the High Street on the map. `goTo` and `goBack` into another room set `back` to the room and spot left; `goBack` returns there, or to the world's start with nowhere to go back to. `enterWorld` leaves `back` alone, so the map closes to the street room it was opened from even after a trip to the dream. Both are saved.
  - `useItem` uses a carried item on its own: the first of its `onUse` reactions whose conditions hold runs, after deselecting and hushing, like `combine`; with none it selects the item, as the inventory's click did before. `onUse` may `goTo` and `goBack`, but not `pickUp` or `talk`. The map's is `goTo: map` when the player is in the `street` world: the `world` condition, which only `onUse` may use, since `isPresent` and `isUnlocked` have no content to tell a room's world by.
  - A `move` effect (#175) sends a placed entity, by its hotspot in the current room, or the player, to a scene point, put at `from` first when given. An entity is placed at `to` in `GameState.placed` (saved; the view stands it there, `placedAt`) at once, and `entityMoved` carries the trip, `from`, `to` and `ms`: a character's at `WALK_SPEED`, an object's at `GLIDE_SPEED`. The player walks there along the floor. Either way `runEffects` holds the effects after it in `cue` for `ms`, as a `wait` does. The 3D room turns the entity the way it goes, plays its walk clip (an object has none, so it glides), lerps it there in its frames, which come before the app's `tick`, so the effect after a move finds it arrived, and plays idle. An entity's points may be off the scene, on the floor's plane past the floor mesh; its hotspot button follows it and is hidden while it is wholly off-screen. The validator takes `move` in a room's file only for `player` or a hotspot of that room that places an entity, and the player's points only on its floor; a character's `onGoal` may move any room's placing hotspot (a move of one the current room lacks does nothing). Bundles from schema 1.1 may use it.
  - A character's rounds (`target.patrol`, scenes spec "Characters walk their rounds", schema 1.11) are presentation, not state: `domain/patrol.ts` routes the loop from `at` through the patrol's points and back with `walkPath` in the room's walk space (round the floor's dents and the footprints of what stands still) and steps it at `PATROL_PACE`, pausing at each point. `app/patrol.ts` drives it in the renderer each frame (`moveEntity` with 0 ms, `walk`/`idle` clips, and at each point the patrol's `clip`, `use` or `pickup`, every `BUSY_EVERY_MS`) and stops a character, facing the player, while it is pointed at, walked to, talked or chatted with, or its line is up, and for `LINGER_MS` after. An `activate` of it carries `near` (where it is now, from `GameSession.locate`): the rules walk the player up beside it there instead of to `walkTo`. A patroller is no obstacle in the rules (the player walks past it), its rounds are not saved, and a `move` of it ends them for the visit.
  - A character's `pose` (`target.pose`, scenes spec "Sitting and poses", schema 1.12): `sit` is a looping clip of its model (art/blender/lib/clips.py `sit_clip`), placed with `at` at the seat's front edge. The view passes it as `SceneEntity.pose`; the 3D `Actor` plays it for `idle` when the model has the clip, so the character talks standing (`talk`) and sits again after, and the room turns it back to the way it was placed as it settles.
  - Content text may say `{protagonist}`, which the validator replaces with the protagonist's name (`characters.json`'s, or else the one in `content/protagonist.ts`), so the cat can introduce himself without the name in the story files.

  Canon's `CAMERA:`, `MUSIC:` and `SFX:` stage directions are not staged: each room has one fixed camera (section 7) and there is no audio, so Tune Story's coach appears at its bay and goes; a `move` can drive it in and out once Annie's content does. A character's brief may hold `must_say` lines, one with `unless_carrying` an item; the dialogue panel sends what the cat carries with each turn (`POST /dialogue/turn` `carrying`), so the beetroot cop tells the cat to grab a map only while he has none.
- **Worlds that unlock (#71).** A world with `locked` is locked until all of its `unlockWhen` conditions hold; one without `unlockWhen` stays locked, and one without `locked` is open. `isUnlocked(content, state, world)` (`rules/`) says which, `enterWorld` refuses a locked one, and after any effects the rules send `worldUnlocked` for each world that opened. The dream opens on the flag the dog's song on the pub stage sets, so the unlock is saved in the flags, and the save format doesn't change.
- **The session.** `app/session.ts` (`GameSession`) owns the current `GameState`. It exposes `dispatch(command)` and `subscribe(listener)`, applies the rules and fans the events out to the renderer, the UI, the `data-*` mirror and autosave (on `saved`, through the `SaveStore`, stamping `savedAt`). It is the one stateful object, and it is small. `app/main.ts` builds it from `fromSave` or `newGame` and hands it, with the renderer from `app/renderers.ts`, to `playGame` (`app/game.ts`). The DOM UI may not import `app/`: it sees the session through the `Session` interface in `presentation/session.ts`.

## 5. Presentation

### Renderer interface (`presentation/renderer.ts`)

```ts
interface SceneView {                              // what to draw, built by the app from content + state
  room: RoomId; model: ModelId;                    // the room's scene model
  entities: { hotspot: HotspotId; model?: ModelId; visible: boolean }[]; // model: the entity a hotspot places
  player: { model: ModelId; at: FloorPoint };
}
type Pick = { kind: 'hotspot'; hotspot: HotspotId } | { kind: 'floor'; at: FloorPoint } | { kind: 'none' };

interface Renderer {
  readonly picksHotspots: boolean;                    // 3D: pick finds hotspots, the buttons let the pointer through
  mount(container: HTMLElement): Promise<void>;       // creates its canvas inside #game
  show(view: SceneView): Promise<void>;               // load (cached) assets, draw the room
  setPlayer(at: FloorPoint, facing: 'left' | 'right'): void;
  setVisible(hotspot: HotspotId, visible: boolean): void;
  play(who: 'player' | HotspotId, clip: AnimationName): void;   // from B5
  moveEntity(hotspot: HotspotId, from: FloorPoint, to: FloorPoint, ms: number): void;  // a `move` (#175)
  pick(screen: { x: number; y: number }): Pick;       // screen = scene pixels (1280 x 640)
  hotspotBounds(hotspot: HotspotId): Rect | null;     // scene pixels, for the DOM hotspot buttons
  anchor(who: 'player' | HotspotId, name: 'head' | 'hand_r'): { x: number; y: number } | null; // speech placement
  canvas(): HTMLCanvasElement;                        // for the DOM overlay to line up with
  onResize(callback: () => void): () => void;         // the canvas was resized or moved
  frame(callback: (dtMs: number) => void): () => void;// frame loop; the app sends `tick`
  destroy(): void;
}
```

- **Renderers draw. They decide nothing.** Input goes `canvas pointer → renderer.pick → app → session.dispatch`. A fake renderer (`tests/unit/fakes/renderer.ts`) lets the app and session be tested in jsdom.
- **What A5 built.** `presentation/renderer.ts` has these types with the ids as plain strings, like `GameState` and the commands (section 3). Since A8 every `ModelId` is a registry id (section 6): the view carries the room's scene model, the model of each entity a hotspot places (a `node` hotspot has none), and the protagonist's model, and the renderer looks up how each one looks in the registry. Since B2 an entity also carries its hotspot's `at`, the floor point the 3D renderer stands its model on. `onResize` is new: the overlay lines up again whenever the canvas is resized or moved. `app/game.ts` (`playGame`) builds the `SceneView` from the session, shows it on `roomChanged`, calls `setPlayer` on `moved` and `setVisible` on `hotspotShown` and `hotspotHidden` (A7: a hotspot shown in the room no longer redraws it, so a line or conversation from the same interaction stays up), sends `tick` from `frame`, and turns canvas pointer presses into `walk` through `pick`. A5's 2D renderer implemented it with Phaser until B7 removed it.
- **What B2 built.** `three3d/renderer.ts` (`Three3dRenderer`) checks for a WebGL 2 context first: without one it puts a short message on `#game` and never resolves `mount`, so nothing goes on to use a canvas. Otherwise its canvas is sized and centred in `#game`, the scene drawn in its top 1280 × 640 and the UI bar's ground under it, with the grain overlay (`.grain`, `public/textures/grain.svg`, STYLE.md's noise at 16%) laid over the scene. `three3d/room.ts` builds one `Room` per view: until B3's scene models bring `cam_main`, every room is a default room, a ground plane under the dusk sky seen by a fixed camera that frames the protagonist about 256 px tall at the front of the walk line, with the horizon above every room's floor polygon. A floor point is where the ray through that scene pixel meets `y = 0`, and the player and each placed entity stand there; the player turns to the way they walked. `pick` returns that floor point (none above the horizon), `hotspotBounds` is an entity model's projected bounds (a `node` hotspot's came from the registry's 2D rect until B3), and `anchor` projects the model's `anchor_<name>` node. `three3d/models.ts` loads each registry glb once (`GLTFLoader`; a file that fails to load leaves just that model out of the room, with a console warning, and is tried again by the next room) and gives every material a `MeshToonMaterial` of its base colour with the two-step ramp in `three3d/look.ts`, which also sets the low ambient and the key light from the upper left with hard shadows. The hotspot buttons still take the pointer until B4. Headless Chromium got a WebGL context with no launch flag, so `playwright.config.ts` only gained a second project that ran the whole e2e suite in 3D until B6 made 3D the default.
- **What B3 built.** Every room has a scene model, `models/scenes/<room>.glb`, written by `scripts/make-placeholders.mjs`: a low-poly room shell laid out in the scene pixels of the room's reference art (`docs/design/rooms/<room>.svg`, the 2D art it replaced) through one camera shared by the four rooms (25° high, 2.5 m up, tipped 6° down, placed so the front centre of the walkable area is the origin and the protagonist is about 256 px tall there), with `floor`, `cam_main` and a `hit_<node>` box for each `node` hotspot. `three3d/room.ts` draws the scene model and renders through its `cam_main`, at the 2:1 scene aspect; a floor point is where the ray from `cam_main` through that scene pixel meets the `floor` mesh, and the player and each placed entity stand there. The default room of B2 is gone: a room whose scene model fails to load is the empty sky, with nothing to stand on. A `node` hotspot's view entity carries its node, and `hotspotBounds` is the projected bounds of its `hit_<node>`, as it is of an entity's model, with no 2D rect. Entities come from their one registry entry wherever they are placed: the dog leans on the music shop's counter, plays on the pub's stage and performs in the dream, and `setVisible` hides him in the music shop once he has left it.
- **What B4 built.** The 3D renderer's `pick` raycasts from `cam_main` through the pointer: first the hotspots in the room, the nearest hit winning, each one's `hit_<node>` in the scene model or its entity model's `hit` proxy, else its visible meshes; then the floor; else `none`. A hotspot that is not in the room (`setVisible` false, or not visible in the view) is not picked, `hit_<node>` ones included. Nearest rather than `hit_*` first, so the dog standing in front of the pub stage's `hit_stage` is the dog. `Renderer.picksHotspots` says whether `pick` finds hotspots (true in 3D; the fake renderer of the unit tests leaves it false, as the 2D renderer did): the hotspot layer then gets the `pointer-through` class, which turns pointer events off on its buttons, and they stay for Tab, focus (hover) and Enter (activate) at their projected bounds, in scene-pixel percentages, so a resize keeps them on their models and each room lays them out anew. `app/game.ts` turns canvas pointer moves into `ui.pointed(hotspot | null)`, which hovers the hotspot in the UI bar and `data-hover` as a button hover does, sets the pointer cursor over hotspots, and turns a press on a hotspot into `activate`. The e2e helpers `clickHotspot` and `pointAtHotspot` (`tests/e2e/play.ts`) aim at the centre of a hotspot's button, which in 3D reaches the canvas, and the specs click hotspots through them.
- **What B5 built.** `app/animation.ts` (`animate`) turns the session's events into `renderer.play(who, clip)`: the player plays `walk` while `moved` comes and, standing, `pickup` once after `pickedUp` and `use` once after `used` (a new event: the selected item was taken by one of the hotspot's `use` interactions, before its effects; a refused item sends none), each held for `ONCE_MS` (600 ms, the contract's "about 0.6 s"), then `talk` while their line is up (`speechMs`, until `hushed`), then `idle`. The player's clip settles once a command's events are all in, so arriving to speak goes from `walk` straight to `talk`, and `play` is called only when it changes. A character plays `talk` from `conversationStarted` (its hotspot in the room) until the dialogue panel closes: the player leaves the room, or leaves the conversation with Leave or Escape, which the panel reports through `mountUi`'s `on.left` to the `conversationLeft` that `animate` returns. The app passes the player's clip to the mirror's `playerAnimation`, which writes `data-player-animation` (`idle` from the start). In 3D each placed model (the player and every entity) is a `three3d/actor.ts` `Actor` with an `AnimationMixer` of its own over the clips its glb carries (`Models` keeps them on each copy's `animations`): it starts on `idle`, cross-fades 0.15 s to the clip it is told, plays `pickup` and `use` once and holds their last frame, and plays `idle` for a clip the model lacks. The renderer advances the mixers every frame and keeps the player's clip from room to room. The player turns to the way they walk as since B2. Speech follows `renderer.anchor('player', 'head')` every frame (`ui/speech.ts`), so it stays on `anchor_head` as the model moves.
- **What B6 built.** 3D became the default renderer, with `?renderer=2d` as a fallback until B7, and the e2e suite ran once in each. The title screen loads no engine: the renderer's chunk is fetched after New game or Continue. Screenshots of the four rooms at 1280 × 800 and 960 × 540 are in `docs/screenshots/b6/`.
- **What B7 built.** The 2D path is gone: `presentation/phaser2d`, the `phaser` dependency, the registry's `sprite2d` variants and their checks, `scripts/render-art.mjs`, the rendered layers under `public/rooms/`, `?renderer=2d` and its e2e project. The room SVGs moved to `docs/design/rooms/` as reference art, and the title screen's backdrop to `public/title/poster.jpg`. The production build went from 4.42 MB (2.05 MB of JavaScript, 1.37 MB of it Phaser) to 1.32 MB (0.68 MB of JavaScript). A screenshot of the title screen is in `docs/screenshots/b7/`.
- **Renderer choice.** `app/renderers.ts` is the one place the app names a renderer: it loads the 3D renderer as its own chunk, so the title screen downloads no engine. The architecture spec's "Swapping the renderer" is a unit test (`tests/unit/renderer.acceptance.test.ts`) that plays the same route with two renderers behind the interface: the fake one, whose hotspot buttons take the pointer, and one that picks hotspots on its canvas as the 3D one does.

### DOM UI (`presentation/ui/`)

All controls and text are DOM over the canvas: the UI bar (location label, action line, hint), the speech line, hotspot buttons, inventory, the world switcher, the dialogue panel (#8), and the career stats and the act's goals (#11, `ui/progress.ts`: a `Career stats` list along the foot of the UI bar, and the act's name over a `Goals` list of checkboxes in the scene's top-left corner: the shown goals as an indented tree in the act's order, checked and dimmed once reached, a reached parent folded into one line, re-rendered on `statChanged`, `goalAdded`, `goalReached` and `actStarted`; and a `role="status"` region at the top of the scene whose short toasts say "New objective: …" and "Objective complete: …", a chain of parents reached at once taking over its child's toast, so it names only the highest). They are styled from `style.css` and `theme.ts`, with no inline styles. Setting `element.style.left` and the like from JS is fine under the CSP.

- **Hotspot buttons** get their rects from `renderer.hotspotBounds()` on every layout or camera change: the projected bounds of the hit area.
- **Speech** is positioned at its speaker's head: `renderer.anchor('player', 'head')`, or for a character's line `renderer.anchor(<its hotspot>, 'head')`, else the floor point it stands on. Lines come in turn (`createLineQueue` in `ui/speech.ts`): one said while another is up waits for it, and `hushed` drops them all. `app/animation.ts` has whoever's line is up play `talk` (#71).
- **Pointer input in 3D.** The 3D renderer turns pointer events off on the hotspot buttons. They stay focusable for keyboard and screen-reader players, but mouse hover and click are raycast against what is drawn (models spec, "Picking in 3D"). A renderer whose `picksHotspots` is false leaves the buttons taking the pointer.

- **Phones (#231).** `presentation/layout.ts` holds the media queries for a phone held sideways (`PHONE_LANDSCAPE`: coarse pointer, landscape, at most 540 px tall) and upright (`PHONE_PORTRAIT`). Sideways, the 3D renderer fits the 1280 x 640 scene to the screen and gives the canvas only as much of the UI bar's 160 px as there is room for, so the canvas can be shorter than the 1280 x 800 frame; the overlay root stays the whole frame high (so parts are still placed by scene pixels), gets the class `phone` and `--canvas-height`, and `style.css` lays the UI over the scene's foot in CSS pixels (12 px type, 44 px targets), with the conversation panel fixed to the screen's foot above the on-screen keyboard (`visualViewport`). Picking maps a pointer by the canvas's width, across and down. Upright, `ui/turn.ts` covers the game with a `role="status"` prompt to turn the phone, and the app's frames don't tick under it. On a touch screen (`pointerType` `touch`, in `app/game.ts`) a tap while a line is up skips it, two taps within 300 ms and 24 px run, and a tapped hotspot is named in the UI bar, since touch has no hover. The drawing buffer is capped at 2x the CSS size.
- **Full screen on phones.** `presentation/fullscreen.ts` puts the page full screen (`requestFullscreen({ navigationUI: 'hide' })`) and then locks it sideways (`screen.orientation.lock('landscape')`) where the browser can; `app/main.ts` arms it for the first tap or click on a coarse-pointer screen (once, so a player who leaves full screen stays out), and `ui/fullscreen.ts` is a button at the scene's top right (the phone strip's right end on a phone) that goes in and out, hidden where the browser has no Fullscreen API. iOS Safari has none for a page, so `index.html` links `public/manifest.webmanifest` (`display: fullscreen`, `orientation: landscape`) and sets the `apple-mobile-web-app-*` tags, and the game added to the home screen opens with no browser bars (iOS ignores the manifest's `orientation`, so there the turn prompt still asks for sideways). `#app` is `100dvh` high with the safe-area insets as padding (`viewport-fit=cover`), so the renderer fits the visible screen, clear of the notch.

This is what lets the renderer be swapped with the same public interface (architecture spec, "Replaceable renderer"). It also means the UI needs no canvas text or `loadFonts()` before a scene.

**The mount point (from A4).** `presentation/ui/index.ts` exports `mountUi(container, session, renderer, on, dialogue)`. It puts one overlay root (`ui/overlay.ts`) over the canvas, lines it up with the canvas on every resize and sets `--s`, the canvas scale, so `style.css` sizes everything in scene pixels as `calc(<px> * var(--s))`. In that root go the UI bar (`uiBar.ts`: location label, action line, hint), the career stats and the act's goals (`progress.ts`), the inventory (`inventory.ts`: clicking an item uses it on its own with `useItem`, unselects the selected one, or uses the selected one on it with `combine`), the speech line (`speech.ts`, each line held for `max(3000, 60 * length)` ms, in turn) and the dialogue panel (`dialogue.ts`, #8). Each of these parts is created with the session and subscribes to it itself for what it shows, and dispatches commands for what the player does, so a part can be made and tested without `mountUi`, and a new part is created in `mountUi` and appended to the root with no change to the others. `mountUi` only composes them and holds the room's controls: the app calls the returned `shown()` each time the renderer has drawn the session's room, which shows the room on the UI bar, lets speech show lines again and lays out the room's controls (`createRoomControls` in `index.ts`: the hotspot buttons at `renderer.hotspotBounds()`, which follow `hotspotShown` and `hotspotHidden`, and the world switcher, which is made again on `worldUnlocked`, reading `session.isUnlocked(world)`). Once the session changes room, the old room's controls are removed, and lines said are not shown, until the new room is shown. `walked()`, when the player clicks the floor, clears the hover, and `pointed()` hovers the hotspot the renderer picks under the pointer. The UI reports the hotspot under the pointer to `on.hover` (the mirror's `hover`) and the player leaving a conversation with Leave or Escape to `on.left`. Since A5 the overlay follows `renderer.canvas()` and `renderer.onResize`, and speech goes at `renderer.anchor('player', 'head')`. The dialogue panel opens on `conversationStarted`, closes on Leave, Escape or a room change (dispatching `leave`; walking is refused while it is open), and gets each turn from `dialogue`, a `DialogueBackend` the app passes in (`services/dialogue.ts`, `POST /dialogue/turn` with `X-Player-Id`, and the items the cat carries, #116): presentation imports no services. A reply that reaches the goal dispatches `dialogueResult`.

### The `#game` mirror (`app/mirror.ts`)

`data-scene`, `data-world`, `data-player` ("x,y", the floor point in the room's units: whole scene pixels, or metres to the centimetre, so it is the same whatever the renderer), `data-hover`, `data-say`, `data-act` (#11) and, from B5, `data-player-animation` are written from session events in one place. `data-say` is the line up now, by anyone, in turn as the speech line shows them (#71). They are not written by renderers. Two of them are what only the view knows, which it reports to the mirror rather than writing them: `data-hover` (the pointer's hotspot, which the DOM UI reports) and when a room is drawn and takes input, which is when `data-scene` and `data-world` change. `data-moved` (#175) lists the entities of the room that `move` effects placed, `hotspot:x,y` each, where they are going. `data-cue` (#130) is `on` while a cutscene holds the player's input and `off` otherwise; the app writes it from its frame loop and once the room's cutscene has begun, as the view's knowledge of the session's cue.

## 6. Assets: the model registry (`assets/`)

Each scene, character and object is one registry entry, keyed by a `ModelId` that content refers to. A model is defined once and placed in as many rooms as needed. The protagonist is the same entry in every room. The dog is one entry, `character/rival`, placed in the music shop, on the pub stage and in the dream; the three crows share `character/crow`.

```jsonc
// frontend/src/assets/models.json
{
  "models": [
    { "id": "scene/opening", "kind": "scene",
      "model3d": { "file": "models/scenes/opening.glb", "placeholder": false } },
    { "id": "character/protagonist", "kind": "character",
      "model3d": { "file": "models/characters/protagonist.glb", "placeholder": true, "height": 1.5 } },
    { "id": "object/flyer", "kind": "object",
      "model3d": { "file": "models/objects/flyer.glb", "placeholder": true } }
  ]
}
```

- **What A8 built.** `assets/models.json` lists the entries, like the content files list theirs, so a second entry with the same id is a problem the validator reports rather than a key `JSON.parse` silently drops. `assets/registry.ts` checks the file's shape as it loads (or throws, listing the problems) and holds the `models` by id; `model3dFile(registry, id)` gives the renderer a model's glb, from the registry of the game being played (`createRenderer(registry)`). The protagonist's entry is `character/protagonist`, so nothing hangs on his placeholder name.
- **The model.** Every entry has a `model3d` (since B1; B7 removed the 2D `sprite2d` variants A8 started with): `{file, placeholder, height?}`, the glb's path under `public/`, whether it is still a placeholder, and a character's height in metres.
- **The registry holds no logic.** It never says what a thing does, only how it looks and where its anchors and hit areas are.
- **Validators** (`assets/validate.ts`, run in unit tests over the built-in models, and as a bundle loads over its models, which `app/games.ts` fetches) check two things:
  - every `model` id in content has an entry of the right kind, and every entry's id is used once;
  - every model file is at `models/<kind>s/<id>.glb` and meets the [asset contract](#8-asset-contract-for-the-designer). `assets/glb.ts` reads the glb with no dependency (its header and JSON chunk), and `assets/contract.ts` `checkModel` checks it for its kind, returning `{file, rule, message}`, with the rule's topic from section 8 (`nodes: anchor_head`, `budget: triangles`). The unit tests hand `validateAssets` the files under `public/models/`, and it reports a broken rule with the rule in the field. Since B3 a room's scene file must also have a `hit_<node>` node for each `node` hotspot, and every floor point of the room (its `walkable` corners, `start`, each hotspot's `walkTo` and entity `at`, and every `goTo` exit's `at` into it) must land on the file's `floor`: `contract.ts` `offFloor` casts the ray from `cam_main` with plain math on the camera and the floor's triangles, which `glb.ts` reads from the binary chunk, counting only faces turned to the camera as the renderer does. A point that misses is reported by the content file and field it is in.

  A problem is `{file, field, message}` as in the content validator, with a model named by its id in the field (`models[id=scene/opening].model3d.file`).

- **The picture registry** (`assets/pictures.json`, read by `assets/pictures.ts`) is the 2D art beside the models: full-screen pictures of a scene's node, `{ scene, node, files }`, such as the band photos of the pub's Wall of Fame (`scene/pub`, node `fame`). The files are WebP under `public/pictures/<room>/`, at most 2048 px on the long side (unit-tested, with their size). A `zoom` on a hotspot whose target is that node opens them in the picture view (`presentation/ui/picture.ts`): one picture per line said while it is open, panning slowly, the line as its caption, until the `zoomOut`, or until the player clicks it, presses Escape or Leave, which skips the rest of the lines up to the `zoomOut`. Content needs nothing new: the pictures are found by the hotspot's node. Story-sync doesn't write this file, and a bundle's game gets the pictures of the scene models it shares with Tune Story. `art/pictures/wall_of_fame.py` says how the Wall of Fame's were made.

## 7. 3D: the engine decision

**Three.js. Phaser drew the 2D game until B7 removed it.**

- **It is the smallest option that does the job.** Three.js is about 170 KB gzipped tree-shaken, against Phaser's 1 MB bundle, so the build shrank (section 5, "What B7 built"). Everything the game needs is in the box: `GLTFLoader`, `AnimationMixer`, `Raycaster` for picking, and perspective cameras.
- **The look maps directly.** `MeshToonMaterial` with a 2-step `gradientMap` gives STYLE.md's two tones and hard terminator. A `DirectionalLight` from the upper left with shadow maps gives hard cast shadows down and to the right. There are no outline passes ("no outer outlines"). The grain is a CSS overlay (a self-hosted noise PNG at about 16%) above the canvas, so no post-processing is needed.
- **Babylon.js** is heavier (around 1 MB and up) and has its own GUI and inspector we don't need. **PlayCanvas** is built around its hosted editor. **react-three-fiber or Threlte** adds a UI framework the game doesn't otherwise use. **Phaser** has no 3D.
- **Phaser has no remaining job once the UI is DOM (A4).** It would only draw 2D image layers, which the 3D scene replaces. Keeping it as an overlay would ship two engines for nothing.
- **CSP.** Three.js needs no `eval`, wasm or workers when the asset contract below is followed (no Draco, meshopt or KTX2 decoders), so `_headers` stays as it is. One catch: `GLTFLoader` decodes embedded textures through a `blob:` URL with `fetch`, which `connect-src` does not allow. So the contract starts with **untextured, colour-only materials**, which is also what the flat two-tone style wants. Allowing textures later means adding `blob:` to `connect-src` in `frontend/public/_headers`, and that needs the owner's review.
- **WebGL in CI.** Three.js has no Canvas fallback. B2 must first prove that WebGL works in CI's headless Chromium. Recent Chromium may need `--enable-unsafe-swiftshader` or `--use-angle=swiftshader` in `playwright.config.ts`, which is an unsafe-change path that needs the owner's review. If WebGL is unavailable at run time, the game shows a short message on `#game` rather than a blank canvas.
- **Camera and coordinates.** Each scene model carries one perspective camera node, `cam_main`, rendered at the 2:1 scene aspect (1280 × 640 logical): the room's default view. A floor point in metres (section 3) is a place on the ground, so the renderer stands a model there straight down onto the `floor` (else the scene's ground nearest the floor's height, else `y = 0`), whatever camera draws it, and picking the floor gives back the hit's (x, z) from the current view. A floor point in scene pixels, the older form, is turned into a world position by raycasting from `cam_main` through that scene pixel onto the floor, and goes back by projection. Picking raycasts against the hotspots in the room, the nearest hit winning (`hit_*` nodes and entity meshes alike), then the floor.
  - **A camera that follows (#233).** A room in metres with `camera: { follow: true }` is bigger than one view: `three3d/room.ts` moves `cam_main` along the ground after the player (its height, tilt and lens kept), leaving them alone in the middle 40% of the frame (`DEAD_ZONE`), easing over `FOLLOW_MS`, and in depth too only when the room's `bounds` give `minZ`/`maxZ`. Its position stays within `bounds` (metres), or the floor's width without them. A room starts on the player with no pan. Close-ups, zooms and the hotspot buttons work from wherever it is: `renderer.panned()` tells the room's controls to lay the buttons out again each frame it moves.
  - In metres, changing a scene's `cam_main` changes only what the player sees. In scene pixels, content coordinates are tied to the camera, so changing it means re-checking the room's floor points. The asset validator flags floor points that are not on the scene's `floor` mesh (straight down in metres, seen from `cam_main` in scene pixels).
  - **Moving content to metres.** `assets/metres.ts` converts a room's points through its `cam_main` (contract.ts `groundSeen`, the ground the renderer stands a model on, to the centimetre), and `scripts/floor-to-metres.mjs` runs it over a folder of rooms; `tests/unit/metres.test.ts` checks that today's content converts, holds together, lands on each floor, and is drawn within 2 px of where it was. Content is authored in Annie, so the converted rooms go back through Annie.

## 8. Asset contract (for the designer)

Every model file must follow this. A placeholder model follows it too, so a designer file is a drop-in replacement: same path, same node and clip names, no code or content change (models spec, "Replacing a placeholder"). The unit tests check every rule marked ✓.

| Topic | Rule |
| --- | --- |
| Format ✓ | glTF 2.0 binary, `.glb`, one file per registry entry. No `extensionsRequired`. No `KHR_draco_mesh_compression`, `EXT_meshopt_compression`, `KHR_texture_basisu` (the CSP blocks their wasm decoders). |
| Location and naming ✓ | `frontend/public/models/<kind>/<id>.glb`, where kind is `scenes`, `characters` or `objects` and the id is lowercase kebab-case matching the registry (`characters/protagonist.glb`, `objects/broken-guitar.glb`, `scenes/opening.glb` for the registry entry `scene/opening`). |
| Units and axes ✓ | Metres, +Y up, the model faces +Z (glTF default), right-handed. Apply all transforms (scale 1, no negative scale) before export. |
| Origin ✓ | **Characters:** between the feet, on the ground (`y = 0`). **Objects:** the centre of their resting base. **Scenes:** the floor at `y = 0`, with the origin at the front centre of the walkable area. |
| Scale | The protagonist is about 1.5 m tall including ears (about 5.5 heads). Other animals scale from him. At the front of the walk line, `cam_main` frames him about 256 px tall in the 1280 × 640 view (STYLE.md). |
| Scene nodes ✓ | `cam_main` (perspective camera, the room's view). `floor` (the walkable ground mesh, `y = 0`, may be invisible). Optional raised floors `floor_<name>` over it, such as a stage and its steps (just under their visible tops): in a room in metres a character stands on the topmost floor under it. `hit_<hotspot-id>` for every part of the scene that is a hotspot (`hit_door`, `hit_board`), as a mesh or an invisible proxy. Optional: `light_key` (ignored; lighting comes from the renderer), `spawn_<name>` empties. A mesh named `proxy_<name>` under a `hit_<node>` is a pick-only proxy: picked, never drawn (the space between a railing's balusters, the opening's `proxy_stairs`). A hotspot that places an entity may also have a `hit_<hotspot-id>` in the scene: parts that pick it too, always drawn, picked only while it is present (the map's buildings, `hit_pub` beside the pub's pin; `lib/scene.py` `Room.area`). Optional `mirror_<name>`: a flat mesh, mirror glass, on which `three3d/mirror.ts` draws a real reflection of the room (a three.js Reflector, tinted a little by the glass's colour), under any cracks modelled in front of it; a `zoom` on a hotspot whose node holds one, with the player drawn, films over the player's shoulder at their reflection (the bathroom's `mirror_glass`). |
| Character nodes ✓ | `anchor_head` (above the head: speech is placed here), `anchor_hand_r` (held items), `anchor_back` (the guitar on his back). Optional `hit` proxy mesh, else the visible mesh is picked. Optional `carried_<name>` meshes, a thing the character carries that `object/<name>` stands for, hidden while it holds that object. The player's are drawn only while the item `<name>` is carried (the view's `player.carries`, then `renderer.setCarried`): the cat has `carried_broken-guitar` and, mended, `carried_guitar`, so the one on his back is the one he has. |
| Object nodes | An optional `hit` proxy. `anchor_grip` if a character can hold it (a `hold` effect): the point that goes on the holder's front, its axes the holder's own (+Z out of the holder's front, +X to their left), so a guitar's grip is turned for its neck to rise to the holder's left. |
| Animations ✓ | Exact lowercase clip names. Characters must have `idle` (loop) and `walk` (loop, in place, no root motion; the game moves the character). They should have `talk` (loop), `pickup` and `use` (once, about 0.6 s), and may have `look` and the expressions `bored`, `curious`, `smug`, `panicked`. Objects may have `idle`. |
| Materials | Base colour only: **no textures** (see CSP above), no vertex-colour gradients, metallic 0, roughness 1. Colours come from the STYLE.md palette, one material per part named after it (`fur`, `muzzle`, `hoodie`, `jeans`, `high-tops`, `guitar`, `brick`, …). Give the **base** tone only. The renderer's two-step toon ramp makes the shade tone and the hard terminator. No outlines or inverted-hull meshes. A character's face parts are named `eyes` (the whites), `pupils`, `eye-shine`, `eyelids`, `brows` and `mouth`, both eyes of a part in one material: `three3d/face.ts` makes the `expression` effect's faces from them as morph targets when the model loads (no shape keys needed), and a model without `eyes` keeps its face. |
| Budgets ✓ | Character ≤ 8,000 triangles, ≤ 64 joints, ≤ 1.5 MB. Object ≤ 2,000 triangles, ≤ 300 KB. Scene ≤ 60,000 triangles, ≤ 5 MB. Up to 4 joint influences per vertex. |
| Style | Angular, long tapered limbs, pointed snouts. Flat planes read best under the toon ramp. Silhouettes get lighter and bluer with distance, by material colour on the far set pieces (STYLE.md depth ramp). Light comes from the upper left, set by the renderer, so don't bake lighting. |

**Placeholders.** `frontend/scripts/make-placeholders.mjs` (B1, runs in Node with no new dependencies) writes contract-shaped glb files from simple primitives in the palette:

- a faceted capsule cat with ears and the anchors;
- a flat card for the flyer;
- a box guitar;
- a room shell with a floor, the scene's `hit_*` boxes and `cam_main`, laid out in the scene pixels of the room's reference art (`docs/design/rooms/<room>.svg`).

The output is committed, and each one is marked `"placeholder": true` in the registry. `tests/unit/placeholders.test.ts` checks that the script reproduces the committed files still marked `placeholder` byte for byte, so after changing the script, run it and commit its output with it. B1 writes the protagonist, the bartender (a crow), the flyer and the broken guitar; B3 writes the room shells of `opening`, `pub`, `feed` and `dream`; #71 adds the Act 1 cast (the beetroot cop, a crow on a stool, the dog, the Song Master and the Mayor) and the shells of `high-street`, `music-shop`, `flat` and `mayors-office`. The script no longer writes a file whose entry is not a placeholder. Since the flyer and the broken guitar (#93) no Act 1 entry from before is a placeholder; #116 adds four that start as one: the shells of `coach-station` and `map`, the coach and the map pin. The coach station and the coach are modelled since #133, so the map and the map pin are the placeholders left.

**Blender sources.** A model built in Blender has its source in `art/blender/<id>.py`, a `bpy` script that builds it from scratch (mesh, armature, materials, clips) and exports it, with the helpers the scripts share in `art/blender/lib/` (materials in a base tone, hulls skinned to bones, the export settings this contract needs, the preview renders). A character's skeleton and clips come from two of them (#78), so its script describes only its joints and its body: `lib/rig.py` turns a `Biped`, its joints at rest (limbs given for its left side; a leg of 4 points, plantigrade, or 5, digitigrade; ears and a tail optional), into the armature, the three anchors and the torso's skin, and `lib/clips.py` gives it `idle`, `walk`, `talk`, `pickup` and `use`, the hips' moves scaled by its leg length and the walk tweaked by a `Style` (stride, knee bend, waddle, and how the head is held in the idle). `art/blender/examples/rig_demo.py` is a second biped built the same way, not shipped. A room's script uses `lib/scene.py` (#79), so it describes only its set pieces: `Room` reads the room's content and reference art (`docs/design/rooms/<room>.svg`, checked to be in the 1280 × 640 scene frame) and places `cam_main` exactly as `make-placeholders.mjs` does (25° high, 2.5 m up, tipped 6° down, the walkable area's front centre at the origin), so the content's floor points need no change. Its `Lens` turns the art's scene pixels into points (a box over a pixel rect at a depth, a pixel outline such as `rect()`, `rounded()` or `ellipse()` at a depth, or standing on the floor) and `Wall` lays out a wall that runs back from the camera in metres along it. `Room` also builds the `floor` from an outline round the walkable area, lays floorboards' seams across it (`Room.seams`), stands a pixel outline off the back wall as a panel (`Room.panel`), builds the art's green door on the left, its frame and the door in it (`Room.green_door`), groups the visible parts of a hotspot under its `hit_<id>` (the renderer draws every mesh, so a hit area is what the player sees), gives a far set piece its depth-ramp tone from its distance (`depth-0` to `depth-3`, a step lighter and bluer each time the distance from the camera doubles past the back of the walkable area), sets sign lettering in Bebas Neue (from `frontend/node_modules`, so run `npm ci` first), stands a street's wayfinding signpost on the pavement as its `hit_<id>` (`Room.signpost`, the art's post with a name and an arrow), and renders the previews. The protagonist is the first character (#69), the bartender the second (#80), the beetroot cop the third (#81), the crow the fourth (#82), the rival dog the fifth (#83), the Song Master the sixth (#84), the Mayor the seventh (#85), the opening room the first scene (#79), the pub interior the second (#86), the High Street the third (#87), the music shop the fourth (#88), the Song Master's flat the fifth (#89), the Mayor's office the sixth (#90), the dream stage the seventh (#91), the band's page the eighth (#92), the coach station the ninth (#133), the flyer and the broken guitar the first objects (#93), and the coach the third (#133). An object's script places its parts and an `anchor_grip` empty (`lib/build.py` `anchor`) with its origin at the middle of its resting base; the broken guitar is the one on the protagonist's back, so both scripts build it from `lib/guitar.py`, the guitar in its own frame, each placing it with its own transform:

```bash
blender -b --factory-startup --python art/blender/protagonist.py -- \
  --out frontend/public/models/characters/protagonist.glb --previews docs/screenshots/blender/protagonist
blender -b --factory-startup --python art/blender/bartender.py -- \
  --out frontend/public/models/characters/bartender.glb --previews docs/screenshots/blender/bartender
blender -b --factory-startup --python art/blender/cop.py -- \
  --out frontend/public/models/characters/cop.glb --previews docs/screenshots/blender/cop
blender -b --factory-startup --python art/blender/crow.py -- \
  --out frontend/public/models/characters/crow.glb --previews docs/screenshots/blender/crow
blender -b --factory-startup --python art/blender/rival.py -- \
  --out frontend/public/models/characters/rival.glb --previews docs/screenshots/blender/rival
blender -b --factory-startup --python art/blender/song-master.py -- \
  --out frontend/public/models/characters/song-master.glb --previews docs/screenshots/blender/song-master
blender -b --factory-startup --python art/blender/mayor.py -- \
  --out frontend/public/models/characters/mayor.glb --previews docs/screenshots/blender/mayor
blender -b --factory-startup --python art/blender/opening.py -- \
  --out frontend/public/models/scenes/opening.glb --previews docs/screenshots/blender/opening
blender -b --factory-startup --python art/blender/pub.py -- \
  --out frontend/public/models/scenes/pub.glb --previews docs/screenshots/blender/pub
blender -b --factory-startup --python art/blender/high-street.py -- \
  --out frontend/public/models/scenes/high-street.glb --previews docs/screenshots/blender/high-street
blender -b --factory-startup --python art/blender/music-shop.py -- \
  --out frontend/public/models/scenes/music-shop.glb --previews docs/screenshots/blender/music-shop
blender -b --factory-startup --python art/blender/flat.py -- \
  --out frontend/public/models/scenes/flat.glb --previews docs/screenshots/blender/flat
blender -b --factory-startup --python art/blender/mayors-office.py -- \
  --out frontend/public/models/scenes/mayors-office.glb --previews docs/screenshots/blender/mayors-office
blender -b --factory-startup --python art/blender/dream.py -- \
  --out frontend/public/models/scenes/dream.glb --previews docs/screenshots/blender/dream
blender -b --factory-startup --python art/blender/feed.py -- \
  --out frontend/public/models/scenes/feed.glb --previews docs/screenshots/blender/feed
blender -b --factory-startup --python art/blender/coach-station.py -- \
  --out frontend/public/models/scenes/coach-station.glb --previews docs/screenshots/blender/coach-station
blender -b --factory-startup --python art/blender/kitchen.py -- \
  --out frontend/public/models/scenes/kitchen.glb --previews docs/screenshots/blender/kitchen
blender -b --factory-startup --python art/blender/flyer.py -- \
  --out frontend/public/models/objects/flyer.glb --previews docs/screenshots/blender/objects/flyer
blender -b --factory-startup --python art/blender/broken-guitar.py -- \
  --out frontend/public/models/objects/broken-guitar.glb --previews docs/screenshots/blender/objects/broken-guitar
blender -b --factory-startup --python art/blender/coach.py -- \
  --out frontend/public/models/objects/coach.glb --previews docs/screenshots/blender/objects/coach
```

**A closed set (#232).** The game films a room from more than `cam_main`: the conversation close-up (`Room.twoShot` in `three3d/room.ts`) looks across it from behind the player's head, turned up to 90° from `cam_main`, and the zoom dollies in. So an interior is a closed box, built by `Room.shell(body, left, right, back, height, wall, floor, ceiling)` in `lib/scene.py`: both side walls and a plain front wall `BEHIND` (1 m) behind `cam_main`, as solid low-poly slabs (their inner faces are what is drawn), and optionally a floor slab just under the ground and a ceiling slab just over the walls, so no slab edge shows. The side walls stand at least `MARGIN` (3 m) past the frame's sides at the back wall (`Room.sides(z)`; a script raises if they don't), and a room without a ceiling (the music shop, the Mayor's office, whose key light shines in from above) keeps its left wall far enough out that its shadow falls short of the view. The side the close-ups face, usually the right, is dressed with `Room.dress()`: wainscot, dado rail and skirting along it, a door, framed pictures and a poster, in the room's own materials; the left one gets the wainscot. `cam_main`, `floor` and the `hit_*` nodes don't move, so every floor point stays valid. `tests/unit/sets3d.test.ts` builds each interior with its real models and, for every character placed there, casts rays across its close-up over the conversation panel: at most 3% may pass the set (the sky through a window). `--previews` also renders `closeup-<character>.png` for each character the room's content places, with the camera placed by `two_shot()`, a port of `twoShot()` to keep in step with it, and `reverse.png`, from the front of the walkable area looking back toward `cam_main`.

`--previews` renders, for a character, a turnaround, frames of the clips its script names (`walk` by default) and a shot from a room's `cam_main` (the opening room's at its start by default; the bartender's, the cop's, the crow's, the rival's, the Song Master's and the Mayor's, where their room's content places them); for an object, a turnaround and a shot from a room's `cam_main` where its content places it (the flyer in the High Street; the coach at its bay in the coach station; the broken guitar, placed in no room, at the opening's start); for a room, the view from its `cam_main` with the protagonist at the start, and an overview from above (Eevee, with a two-step ramp like the game's, and each face drawn only from its front, as the game draws it), to look at before committing. The glb is committed with its script and the registry marks it `"placeholder": false`, so CI needs no Blender; after changing a script, run it and commit its output with it.

**Delivering a model.** Everything below runs in `frontend/` (`npm ci` once first; `npx playwright install chromium` once for the e2e tests).

1. Export the model as a glb that follows the table above, to its path: `public/models/<kind>s/<id>.glb`. For a placeholder, that is the file to replace. A new model also needs an entry in the registry, and content that names it (a room's `model`, a character's or object's `model`): that part is a content change.
2. In the registry, `src/assets/models.json`, set the entry's `model3d.placeholder` to `false`, so `make-placeholders.mjs` leaves the file alone. A character's `height` is its height in metres: the contract checks the file against it.
3. Run `npm test`. It checks every rule marked ✓, and for a scene that each of the room's `node` hotspots has its `hit_<node>` and that every floor point of the room's content lands on `floor` seen from `cam_main`. A problem names the file and the rule or field.
4. Look at it in the game: `npm run dev`, then New game at http://localhost:5173. Then run `npm run build` and `npm run test:e2e`, which plays the game in the browser.

A scene's floor points (its walkable area, start, walk-to points, where entities stand and where exits land) are metres on its ground plane, so the camera can move freely. In a room still in scene pixels they are pixels seen through `cam_main`: keep the placeholder's camera, or expect step 3 to list the points that need moving in the room's content.

## 9. Tests

| What | Where | Notes |
| --- | --- | --- |
| Layering | `tests/unit/architecture.test.ts` | A1. The architecture spec, "Layered code". |
| Domain | `tests/unit/walk.test.ts`, `tests/unit/game-save.test.ts` | Pure. Floor geometry, and `isSaveGame`/`toSave`/`fromSave`. |
| Rules | `tests/unit/rules.test.ts`, `tests/unit/rules.acceptance.test.ts` | Pure. Every command and effect, plus the "Playing without a renderer" script. |
| Content and registry | `tests/unit/content.test.ts`, `tests/unit/assets.test.ts`, `tests/unit/models.acceptance.test.ts`, `tests/unit/contract.test.ts`, `tests/unit/placeholders.test.ts` | The validators, against the real files and broken copies, with the glb contract over every `model3d` file and broken fixtures for each of its rules (`tests/fixtures/models/glb.ts`). The placeholders match their script. |
| App and session | `tests/unit/session.test.ts`, `tests/unit/game.test.ts` | The session: the `data-*` mirror and autosave. The app: a game played with the fake renderer (`tests/unit/fakes/renderer.ts`). |
| Fixture content | `tests/unit/fixtures/content.ts` | Small content of its own, with the fake renderer's hotspot bounds, for the rules, session, app, UI, animation and renderer swap tests, so a story edit fails only the tests about the real content. |
| Renderer swap | `tests/unit/renderer.acceptance.test.ts` | The architecture spec, "Swapping the renderer": the same route with two renderers behind the interface (B7). |
| Behaviour | `tests/e2e/*.spec.ts` | Unchanged public interface, played with the 3D renderer. |

Acceptance tests for this spec change are written by its acceptance-tests issue: unit tests for `architecture` and the glb contract, e2e for `models`, marked expected-to-fail until their step lands.

B7 replaced what was tied to the 2D files:

- scenes "Swapping art", which replaced `background.jpg`, went; the scene-model swap the scenes spec names stays;
- `look.spec.ts` "the opening scene loads its art layers" became "the opening scene loads its models";
- the e2e "Swapping the renderer", which played the route with `?renderer=2d` and the 3D renderer, became the unit test above;
- the title screen's backdrop moved from `rooms/opening/poster.jpg` to `public/title/poster.jpg`.

`frontend/tests/e2e/play.ts` stays the single place for the public interface's selectors.

## Migration plan

Each step is one issue and one PR, and each keeps the game playable and CI green. Steps run strictly in order. Nearly every step touches what is left of `RoomScene`, so parallel steps would only conflict.

| Step (issue) | Size | What lands |
| --- | --- | --- |
| **A1** ([#27](https://github.com/alexsiri7/punland/issues/27)), done | 3 | Folders `domain/ rules/ content/ assets/ services/ presentation/ app/`. Move the pure modules (`walk.ts` → `domain/geometry.ts`, inventory and journey state, `Point` types, theme and fonts, api/save/player/storage → `services/`). `architecture.test.ts`. Stricter `tsconfig` flags. No behaviour change. |
| **A2** ([#28](https://github.com/alexsiri7/punland/issues/28)), done | 5 | `domain` `GameState` plus `rules/apply` with commands and events for everything `RoomScene` does today (walk and tick, activate, use X on Y, pickup, exit, enterWorld, gather, presence), with unit tests. Not wired in yet. |
| **A3** ([#29](https://github.com/alexsiri7/punland/issues/29)), done | 5 | `app/session.ts` (`GameSession`): `RoomScene` becomes a view that dispatches commands and draws from events. Autosave and the `data-*` mirror run from session events. Mutable `Inventory` and `Journey` classes are removed. The save format is unchanged. |
| **A4** ([#30](https://github.com/alexsiri7/punland/issues/30)), done | 3 | DOM UI layer: the UI bar text, action line, hint and speech move from Phaser text to `presentation/ui`, driven by the session. Hotspot, inventory and world controls move under `presentation/ui`. The dialogue panel (#8) builds on this. |
| **A5** ([#31](https://github.com/alexsiri7/punland/issues/31)), done | 5 | `presentation/renderer.ts` plus `presentation/phaser2d` (the only `phaser` import), with picking through `renderer.pick` and a fake renderer for unit tests. `game.ts`/`RoomScene` are folded into the 2D renderer and the app. |
| **A6** ([#32](https://github.com/alexsiri7/punland/issues/32)), done | 3 | Content validators: every content file is checked at load and in tests, ids are branded, and errors name the file and the field. |
| **A7** ([#33](https://github.com/alexsiri7/punland/issues/33)), done | 5 | Entities and interactions as data: `characters.json` and `objects.json`, rooms place entities, `interactions` with verbs, conditions and effects replace `action` and `uses`, the `talk` effect, and the four rooms migrated. |
| **A8** ([#34](https://github.com/alexsiri7/punland/issues/34)), done | 3 | Model registry (`assets/models.json`) with the `sprite2d` variants. Hotspot rects and actor/layer mapping move out of room content. Registry validators. |
| **A9** ([#35](https://github.com/alexsiri7/punland/issues/35)), done | 2 | Phase A gate: remove leftover shims, check that every layer matches this document, and update the status line below. Every phase-B step waits on this one. |
| **B1** ([#36](https://github.com/alexsiri7/punland/issues/36)), done | 5 | The 3D asset contract in code: `model3d` registry entries, the glb contract validator (unit tests), and `make-placeholders.mjs` with committed placeholders for the protagonist, bartender, flyer and broken guitar. |
| **B2** ([#37](https://github.com/alexsiri7/punland/issues/37)), done | 5 | `presentation/three3d`: renderer behind `?renderer=3d`. Proves WebGL in CI. Fixed `cam_main` camera, the toon look, floor raycast ↔ floor points, projected hotspot bounds and anchors, and the grain overlay. Adds the `three` dependency. |
| **B3** ([#38](https://github.com/alexsiri7/punland/issues/38)), done | 5 | Placeholder scene models for `opening`, `pub`, `feed` and `dream`, with `cam_main`, `floor` and the `hit_*` nodes matching today's hotspots. Entities placed from the registry, with the flyer reused in two rooms. |
| **B4** ([#39](https://github.com/alexsiri7/punland/issues/39)), done | 3 | 3D picking and hover: raycast `hit_*` and entity meshes, hover drives `data-hover` and the action line, DOM buttons follow the projected bounds. |
| **B5** ([#40](https://github.com/alexsiri7/punland/issues/40)), done | 3 | Character animation: `AnimationMixer` clips from session events (walk, idle, talk, pickup, use), facing, `data-player-animation`. |
| **B6** ([#41](https://github.com/alexsiri7/punland/issues/41)), done | 3 | 3D becomes the default renderer. The whole e2e suite runs against it, and `?renderer=2d` stays as a fallback. |
| **B7** ([#42](https://github.com/alexsiri7/punland/issues/42)), done | 3 | Remove the 2D path: `phaser2d`, the `phaser` dependency, `sprite2d` entries, `scripts/render-art.mjs` and `public/rooms/*` layers. Replace the 2D-specific tests (see Tests). Update CLAUDE.md and STYLE.md's "Scene build" to describe 3D. |

**Status:** design merged (spec change #25); acceptance tests #26 done; phase A done (A1 to A9); phase B done (B1 to B7). Every step is `blocked_by` the one before it and by #26; every B step is also blocked by A9 (#35). Dialogue UI #8 builds on A4 (#30); stats and acts #11 are done.
