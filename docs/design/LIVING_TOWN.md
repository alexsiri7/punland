# Living Town: NPC Daily Routines & Errands

**Status:** Design plan (no code). Refs #671; builds on #581, #582, #583, #585, #590, #598, #669.

## 1. Current State

Punland already has data-driven primitives for living rooms (no per-room code; see [`docs/ARCHITECTURE.md`](../ARCHITECTURE.md) and [`docs/CONVERSATIONS.md`](../CONVERSATIONS.md)):

- **Landed (current `SUPPORTED_SCHEMA`: `1.58`):**
  - **Patrols & avoidance:** `domain/patrol.ts`, `domain/giveway.ts` (`steerStep`, `KEEP_APART_M = 0.8 m`), `app/patrol.ts` (looped stops, `clip`, `faces`, `seat`, `hold`/`putAway`, pause on hover/talk).
  - **Visits, doors, seats:** `domain/visit.ts` (`away`/`coming`/`here`/`going`, `stayMs`/`awayMs`, door `via`); `door: true` with `leaf_<node>`/`spawn_<node>` (`1.40`); `seat_<id>` with `sit_down`/`stand_up` and two-layer seated talk (`1.39`, #496).
  - **Living places 1 & 2:** `Room.props` on `place_<id>`, `state_<name>`, `putDown`/`pickUp`/`propState`, `becomes`/`afterMs` (`domain/props.ts`, #581, `1.45`); `Room.props` `presentWhen`, seated `eat`/`drink`/`chat`/`laugh`, held prop `state` (#598, PR #655, `1.56`).
  - **Calendar, spread & longer rooms:** `weeks.unit: "days"` (`GameState.day`, `week`, `showNight`, `dayOver`, `domain/weeks.ts`, `1.51`); seeded knowledge spread (`domain/spread.ts`, `GameState.weekSeed`, `rules/apply.ts` `whereIs`, `1.58`); side-scrolling `scene/high-street.glb` (±18 m, `hit_co-op`) and `scene/co-op.glb` (−9.8..13.2 m, `leaf_door`, `spawn_door`, `place_basket-stack`, `place_till`, `seat_till-stool`, `hit_shelves`/`produce`/`bakery`/`chillers`/`aisle`) (#669, #674); `object/basket.glb` (`state_empty`/`some`/`full`), pub food/drink props, and `character/extra-*` models.
- **Open / in flight:** Table service (#582, `1.57`), errands/queues/groups (#583, `1.59`), living pub content (#585), prop/validation follow-ups (#590).
- **Content gap:** Across 13 rooms in `frontend/src/content/rooms/`, only 3 NPCs patrol (`cop`, `shop-owner`, `third-crow`), 2 sit (`sheryl-caw`, `second-crow`), **0** use `visit` or `Room.props`, and `co-op.json` is not yet exported.

---

## 2. Plan by Area

### (a) Daily routines across rooms

Each town NPC gets an ordered day schedule across rooms (`home` off-screen → `high-street` → `co-op` → `pub` → `home`), driven by a pure **town clock** tied to `GameState.day` and `weeks.json` (`unit: "days"`).

- **Clock:** Add `townMinute` (0–1439, starting at `09:00` = `540`), stepped deterministically by room `tick` (e.g. 1 game min per 3 real sec, paused in dialogue/cutscenes) plus a travel bump on `goTo` (+5 min). `startDay`/`endDay` reset it to morning; `showNight`/`dayOver` select evening slots.
- **Exists:** `GameState.day`, `week`, `dayPending`, `weeks.ts`, `allHold`, `weekSeed` + `mulberry32`.
- **Missing:** `domain/routine.ts` (`routineAt(content, state, id)` → `{ room, slotId, errand, progress, door }`), `GameState.townMinute`, and optional `{ timeOfDay: "morning" | "afternoon" | "evening" }` condition.
- **Schema (`1.60`):** Optional `content/routines.json` (and `SaveGame.townMinute`):
  ```jsonc
  { "character": "tina-turnip", "slots": [
    { "from": "09:00", "to": "10:30", "room": "co-op", "via": "door", "errand": "coop-shop", "when": [{ "not": { "showNight": true } }] },
    { "from": "10:30", "to": "11:30", "room": "high-street", "via": "co-op", "errand": "stroll" },
    { "from": "17:00", "to": "22:00", "room": "pub", "via": "door", "errand": "pub-pint" }
  ]}
  ```

### (b) Worked example: The Co-op

In side-scrolling `scene/co-op` (`camera.follow: true`), a shopper runs one errand:

1. **Enter** `via: "door"` (`leaf_door` opens from `spawn_door`).
2. **Basket:** At `place_basket-stack`, take basket (`hold: { object: "basket", state: "empty" }`).
3. **Aisles:** Deterministically pick 2–3 stops from `[shelves, produce, bakery, chillers, aisle]` (seeded by `weekSeed`, `day`, character, visit). At each stop: face shelf, play `pickup`/`use`, step held basket `empty` → `some` → `full`.
4. **Till, pay & exit:** Queue at `till` (`queue: true`, spaced by `KEEP_APART_M`). At the front: `putDown` basket on `place_till`, play `give` to pay while cashier (`cluck-berry` on `seat_till-stool`) plays `take`, `putAway`, exit `via: "door"`.

- **Exists:** `scene/co-op.glb` (`hit_*`, `place_*`, `seat_till-stool`, `leaf_door`/`spawn_door`), `object/basket.glb`, held `state` (`1.56`), `putDown`/`pickUp` (`1.45`), `camera.follow` (#669), `steerStep` (#521).
- **Missing:** One-shot errands (`once: true`), seeded `pick`/`from` pools, `heldState` stop mutation, `queue` slot reservation & line formation in `domain/patrol.ts` + `app/patrol.ts`, cashier responder clip (`counterpart`), `leaf_co-op`/`spawn_co-op` on `scene/high-street.glb`, and `content/rooms/co-op.json`.
- **Schema (`1.59`, #583):** `Room.errands` / `Patrol.once`, `{ pick, from }` stop pools, stop `heldState`, and `queue: { max?, spacing?, cashier? }`.

### (c) The Pub: arriving, ordering, tables, groups

Patrons enter `via: "door"`, take an unclaimed bar stool (`seat_bar-stool-1..5`) or table seat (`seat_banquette-*`, `seat_stool-*`), order drinks/food (`pint`, `plate-of-stew`, `plate-of-chips`), loop `eat`/`drink`/`chat`/`laugh` while props age `full → half → empty`, and leave.

- **Exists:** `scene/pub.glb` seats & `place_*` nodes (tables, bar, `place_kitchen-hatch`), food/drink/tray GLBs, seated loops (`1.56`), `domain/props.ts` timers.
- **Missing:**
  - **Table & bar service (#582):** Customer `orders`, pure server scheduler (`serves: { from, tables, back }`, delivering in arrival order then clearing empties, cancelling on departure), seat-to-place mapping, and behind-the-bar bartender service.
  - **Free seats & groups (#583):** Claim an unoccupied seat from `seats: [...]`; `visit.with` groups enter/leave together, claim adjacent table seats (`seatGroups`), face each other, and play `chat`/`laugh` without AI calls.
  - **Determinism (#590):** Resolve `state_half` from registry/validated metadata rather than async `renderer.propStates`.
- **Schema (`1.57` #582 + `1.59` #583):** `orders`, `consumeMs`, `serves`, `seats` pool, `visit.with`, `Room.seatGroups`.

### (d) Moving between rooms off-screen & meeting NPCs

- **No off-screen simulation:** Only the active room runs `app/patrol.ts`. Off-screen NPCs are pure functions of `(townMinute, weekSeed, day)`.
- **Live transitions:** On the High Street, when Tina's slot flips `high-street` → `co-op`, `app/patrol.ts` walks her out `via: "co-op"`. Entering the Co-op later, `routineAt` computes `(townMinute - from) / duration` and spawns her at the matching stop (door, aisle, or till).
- **Single character identity:** Routine visitors are synthesised in the active room from `Character` defaults (`name`, `verb`, `conversation`, `deals`, `knows`), avoiding copy-pasted hotspots across rooms.
- **Spread & pointers (`1.58`):** `rules/apply.ts` `whereIs` checks `routineAt` first so pointer lines (`"Try the Co-op"`) and AI facts always match where the NPC is now.
- **Exists:** `whereIs`, `spreadOf`, `via` doors, `Character.conversation`/`deals`/`knows`.
- **Missing:** Routine hotspot synthesis, slot-boundary door exit/entry in `app/patrol.ts`, mid-errand spawn progress in `domain/patrol.ts`, and `whereIs` reading `routineAt`.
- **Schema (`1.60`):** `Character.verb?` default fallback; `Room.errands` keyed by id.

### (e) Interruptions: stopping and resuming

- **Exists:** `app/patrol.ts` stops a patroller/visitor while hovered, approached (`GameSession.locate` live `near`), spoken to, or lingering (`LINGER_MS = 1500 ms`), turns them to the player (or twists upper body if seated), pauses `visit.stayMs`, and resumes from the same stop.
- **Missing:**
  1. **Clock freeze:** Pause `townMinute` during `talking`, `choosing`, `chat`, `cue`, and `composing`.
  2. **Group hold:** Talking to one `with` group member holds the whole group until `LINGER_MS` after chat.
  3. **Queue unblocking:** Talking to a queued shopper pauses them; shoppers behind step past after `LINGER_MS` so the till never deadlocks.
  4. **Prop continuity:** Preserve `round.holding` (e.g. `basket` `state_some`) and errand index across chat unless story `hold`/`putAway` overrides.
- **Schema:** None.

### (f) Annie authoring, lint & export

- **Props & stops (`1.56`–`1.59`):** Editors for `Room.props` (`place_<id>` dropdown, `presentWhen`, `becomes`/`afterMs`), stop `seat`/`seats`/`clip`/`hold.state`/`heldState`/`putDown`/`pickUp`/`queue`, `serves`/`orders`, and `visit.with`.
- **Errands & routines (`1.59`–`1.60`):** Per-room reusable errand editor (ordered stops + `pick`/`from` pool) and per-character day-timeline UI (slots → room, door, errand, `when`), inheriting `Character` conversation/deals.
- **Lint & export:** Bump Annie's pinned validator (`1.57` → `1.59` → `1.60`); lint overlapping routine slots, `via` doors without `leaf_`/`spawn_`, bad `seat_`/`place_`/`state_` ids, and quest/spread NPCs with zero reachable slots.

---

## 3. Determinism, Saves & Performance

- **Determinism:** Seed `pick`/`from`, seat choices, and visit offsets with `mulberry32` from `(GameState.weekSeed, day, characterId)` — no `Math.random()`, keeping unit and Playwright e2e tests reproducible.
- **Saves:** `SaveGame` stays `version: 1`, adding only optional `townMinute?: number` (old saves default to morning). Errand progress, queues, and props are presentation-derived.
- **Performance:** Tick only the active room; cap routine walkers per room (≤6) so `domain/giveway.ts` stays <1 ms/frame and draw calls stay flat.

---

## 4. Ordered Rollout (Issue-Sized Pieces)

| # | Issue | Schema | Acceptance Criteria |
| --- | --- | --- | --- |
| 1 | **Living places follow-ups (#590)** | — | `putDown`/`pickUp` & `propState` validated in all effect contexts; `half` step reads metadata (not async GLB); fake renderer matches 3D. |
| 2 | **Art: High Street Co-op door** | — | `art/blender/high-street.py` adds `leaf_co-op` & `spawn_co-op` on `hit_co-op`; `validateAssets` & model-quality tests pass. |
| 3 | **Table & bar service engine (#582)** | `1.57` | Two seated patrons order; server delivers in order, props empty & clear; early leave cancels cleanly; bartender serves bar stools. |
| 4 | **Errands, queues & groups engine (#583)** | `1.59` | Shopper runs basket → seeded shelves (`empty→some→full`) → till queue (no overlap, cashier `take`) → door out; 3-NPC group claims table, chats, leaves together; talk holds group & unblocks queue. |
| 5 | **Annie authoring & lint (1.56–1.59)** | `1.59` | Annie edits/exports `Room.props`, `serves`, errands, queues, groups; validator pin bumped; lint catches bad places/seats/doors. |
| 6 | **Content: Living Pub (#585) & Co-op** | `1.59` | `co-op.json` (`camera.follow: true`) & High Street Co-op door live; pub waitress/regulars/groups & Co-op shoppers/staff verified in e2e. |
| 7 | **Town clock & routine resolver** | `1.60` | Pure `domain/routine.ts` resolves `(content, state)` → room/errand/progress; `SaveGame.townMinute` round-trips, pauses in chat/cutscenes, resets on `endDay`. |
| 8 | **Cross-room transitions & `whereIs`** | `1.60` | NPC exits High Street via Co-op door at slot boundary and spawns mid-errand in Co-op; `whereIs` & spread pointers report live room; unit + app tests pass. |
| 9 | **Annie routines UI & town content** | `1.60` | Timeline editor + overlap/reachability lint in Annie; townsfolk authored with home → street → Co-op → pub routines across Acts 1–2. |
