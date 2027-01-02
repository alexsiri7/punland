import type { ContentIssue } from './validate';

/**
 * A game bundle's manifest.json (bundle-loading spec, "Manifest and schema version"): the game,
 * its title, the schema version of its files (checked as it is read), and the files themselves, by their path in the
 * bundle, since a static host can't list a folder. Fields it doesn't know are ignored.
 */
export interface Manifest {
  /** The game's id, which its saves carry and its bundle's folder is named by. */
  game: string;
  name: string;
  files: string[];
}

/**
 * The schema version of bundle files this engine plays: any minor of this major. Minor 4 added
 * `zoom`, 5 `chat`, 6 rooms in metres with a camera that follows the player (#233), 7 `hold`
 * and `putAway`, 8 characters' objectives, briefs and triggers, 9 `compose` and `sing`, a song
 * from the dream, 10 `dollyZoom` and `expression`, 11 characters' rounds (`patrol`), 12 a
 * character's `pose` (sitting), 13 a goal's `onReach`, what reaching it does, 14 `announce`, a
 * call-out on a button, 15 conversations as graphs (content/conversations/, `converse`), 16 the
 * player's questions and characters' knowledge (content/knowledge.json, `knows`, `ask`, `learn`),
 * 17 conversations played in the room or as a cutscene (`play`), 18 townsfolk who come and go
 * (`visit`), 19 a stat's `hidden`, 20 a stat that adds others up (`sumOf`), 21 a stat compared
 * with another (`atLeast: { stat, plus? }`), 22 the highest stat (`highest`, `among`), 23 `fade`,
 * 24 rankings (content/rankings.json, `rank`), 25 watches (content/watches.json, a character's
 * `stays` and `onQuit`), 26 ranking boards (a hotspot's `board` and `size`, `showRanking`), 27 the
 * band roster (content/instruments.json, a character's `plays`, `join`, `leave`, `inBand`,
 * `bandHas` and `bandSize`), 28 sound: a room's `music` and `ambience`, and the `sound` and
 * `music` effects, 29 a patrol's stops: a clip, `hold` and `putAway` at a point, 30 an act's
 * `startWith`, what a game started in it begins with, 31 a goal's `ask`, and knowledge that
 * answers goals, 32 a character's `faces` and the `face` effect, 33 an item's `model`, its 3D
 * object model in the bag (#456), 34 an act's `start`, the room a game started in it begins in,
 * 35 an act's `onStart`, what plays as it begins (#481); an engine of 1.35 also keeps the goals
 * of finished acts, so `goal` and `shown` conditions on them hold for the rest of the game (#479);
 * 36 wearing an item: the `wear` and `takeOff` effects, the `wearing` condition, and the
 * player's `worn_<item>` nodes drawn while it is worn (#483); 37 an instrument's `clip`, the
 * stage loop it is played with, and the pose `play`, a band member playing it on stage (#486);
 * 38 clips from content (#498): the `gesture` and `perform` effects, the poses `lean` and the
 * stage loops, a patrol's gestures and `lean`, and a patrol stop's `faces`; and 39 seats (#502):
 * a placement's and a patrol stop's `seat`, the `sit` and `stand` effects, and the verb `sit`;
 * and 40 doors (#503): a hotspot's `door`, a `goTo`'s `via`, a visit's and a placement's `via`
 * (a visit's `from` then optional), and the `enter` and `exit` effects; and 41 an interaction's
 * `clip` (#500); and 42 a say's and a line's `gesture` and `mood` (#499); and 43 the `talked` and
 * `any` conditions (#529); and 44 game-wide `says` lines (content/says.json) with flags kept out
 * of the dialogue prompt (#530); and 45 props on places and prop states (#581): a room's `props`,
 * a patrol stop's `putDown`, `pickUp` and `propState`, the `propState` effect, and timed
 * `becomes`/`afterMs` state changes; and 46 gate awareness: `notYet` on triggers (#531); and 47
 * deals (#545, #546, #552): a character's `deals` (with `reveal`, `requires`, `notYet`, `judge`,
 * `show`, `say`, `gives`, `done`, `when`, `choose`, `repeat`) and `$choice` in a `choose` deal's
 * `join`; and 48 memories and scored songs (#543, #544): `Knowledge.memory` (`model`, `reminisce`,
 * `line`, `tags`, optional `name`), `compose`'s `memories: true` (exactly 3 memories, reminisce vs
 * Add to the song), `needMore` line and `quality` stat raised by coherence score (1–5, AI rubric
 * or tag affinity fallback), `songs[]`, and the `write` verb; and 49 the story-step clock, weeks
 * and week director (#538, #570, #571): `ago` and `week` conditions, `closeWeek` effect,
 * `personality` on characters, and `content/weeks.json`; and 50 band name and songs written (#602):
 * `bandName` in state/save, `{band}` text substitution, `nameBand` effect, `bandNamed` condition,
 * `songsWritten` count in state/save, `songs` (`atLeast`/`atMost`) condition, and `compose.onWritten`;
 * and 51 days in a week (#604): `weeks.unit` (`"days"` | `"steps"`), `weeks.day` (`endLine`, `sleep`,
 * `morningLine`, `fadeMs`, `onEnd`, `onMorning`, `startWith`), `startDay` and `endDay` effects,
 * `day`, `showNight` and `dayOver` conditions, and `ago` with `of: "day"`; and 53 act-aware
 * character sheets (#532): `situation`, `knowsText` and `mustNotReveal` (`[{ when?, text }]`)
 * alongside the plain legacy `sheet`, plus act-limited common knowledge (`Knowledge.acts` /
 * `Knowledge.common: { acts }`, and `acts` on sheet `knowledge` entries); and 54 computed stat
 * amounts, recent tie-breaks, and score-row names (#539, #540, #541): `changeStat.by` as
 * `{ stat, times?, plus?, max? }`, `highest.tie` (`"first"` | `"recent"`), and `ScoreRow.name`;
 * and 55 hint ladders (#553): `Goal.hints` and `Deal.hints` (`[{ after: { steps?, asks? }, text }]`)
 * and `Character.givesHints: true`, unlocking steps by story steps since shown or asks to hint-givers.
 * Legacy `onGoal` on characters and `goal` on character sheets are ignored with a warning (#533),
 * so Annie should stop exporting them. And 56 living places round 2 (#598): `presentWhen` on
 * `Room.props`, seated `eat`/`drink`/`chat`/`laugh` clips on placements (`pose` or seated `clip`)
 * and patrol stops (alongside `seat`), and `state` on `hold` effects and patrol stops
 * (`hold: { object, state }` or `hold` + `state`). And 58 knowledge spread around town
 * (`Knowledge.spread`: holders and pointers picked per game, `refer-<knowledge>` triggers); 57 is
 * other work in flight. And 59 table service (#582, reserved as 1.57 before 1.58 landed):
 * customer `orders`, `place` and `consumeMs` on placements and patrol stops, and server `serves`
 * (`from`, `tables`, `back`, `tray`, `capacity`). And 60 errands, queues and groups (#583):
 * one-shot errands (`Patrol.once`), seeded `{ pick, from }` stop pools (`heldStates`), stop
 * `heldState`, `pauseMs`, `queue`, `counterpart`, free-seat pools (`seats`, `Room.seatGroups`),
 * and group visits (`visit.with`) with seated/bar facing and idle chatter. And 61 town clock and
 * daily routines (#684): `GameState.townMinute` / `SaveGame.townMinute` (morning start, ticked in
 * rooms and on travel, paused in chat and cutscenes, reset on `startDay`/`endDay`), optional
 * `content/routines.json` (per character, day slots of `from`, `to`, `room`, `via`/`door`,
 * `errand`, `when` and optional `jitter`), and pure `domain/routine.ts` (`routineAt`). And 62
 * the `caption` effect (a title card, `ms` default CAPTION_MS) and the `enterWorld` effect (into a
 * world as the world switcher takes the player, a hotspot-only effect like `goTo`). And 63 a
 * `move`'s `run` (the player runs there), the `lie` effect (the player lies on a seat, at once;
 * while they lie, a click that would move them says its `stay` line, and its `allow` hotspots
 * run where they lie), and a world's `press` reactions (its button's first one that holds runs
 * instead of going in). And 64 an act's `filter` ("glitter" or "sepia"), a look over the whole
 * view while the act is played. And 65 `Character.stranger`: what the player calls a character
 * (on hover, its hotspot's button, the conversation panel) until its name is said in a line they
 * hear (`GameState.named`, domain/names.ts). And 66 the `connect` effect: a string board of photo
 * pins (`id`, `name`, `picture`) the player ties red string between, its `links`, and `onSolved`
 * effects once every link is tied. And 67 a hotspot's `names`: what the player calls it while
 * their conditions hold (the first that holds), so a thing goes by only what he could know it as.
 * And 68 facts: a knowledge item that answers nothing is a fact the player finds out (a `learn`
 * effect gives it, `known` holds after), with no `answers` or `line`, and any knowledge item's
 * `mentions`, the words that give it away, for checking lines that use it before it is known.
 * And 69 a `connect` board's `check: "end"`: no string snaps until there are as many as links,
 * then all are judged at once, so the board gives nothing away pair by pair.
 * And 70 `named`: the condition that the player knows a character's name (no `stranger`
 * description, or a line he heard said it), so a name is a fact he obtains.
 * And 71 an object hotspot's `place` and `state`: the object stands on a `place_<id>` of the
 * scene (a glass on a table) showing that `state_<name>`, so things to pick up can sit on tables.
 * And 72 `weeks.day.eve`: the day that brings show night ends on its eve, played in a room (the
 * bar's closing shift) with `dayOver` holding, until the `sleep` effect lets the day end.
 * And 73 the `prompt` effect: a question put to the player with a button per option, each with
 * its own effects (the camera's "Should we do a photo shoot?"). With one option only, the cat says
 * it, with no card, and a click anywhere picks it.
 * And 74 a `connect` board's `cards` and `story`: photos strung to conclusion cards, and once all
 * are strung a character tells the story they make (the AI, else the board's own lines).
 * And 76 `sit` and `stand` with `by`: a character placed in the room sits on a seat of the scene
 * (a guest who walks in and takes the sofa) and stands up from it.
 * And 77 the `pullBack` effect: the camera pulls back to one of the scene's own cameras,
 * `cam_<name>`, for a reveal (the band's stage at the end of a whole stadium).
 * And 78 a `connect` board's `look: "cables"`: leads hanging from a rail and sockets on the amps,
 * marked with shapes, instead of photos; and `onWrong`, the line said as strings snap.
 * And 79 a patch bay's lead `cable` colours and `chart` (the hook-up chart beside the sockets),
 * and a patch bay judged at the end waits for every lead.
 * And 80 a `connect` pin's `says`: what the board's teller says about a photo as it is picked up.
 * And 81 a deduction card's `says`: what the teller says as two photos that prove it are tied.
 * And 82 a `sing` effect's `with`: a duet, the player and a character taking a line each.
 * And 83 a room's `lighting`: the mood its scene is lit in (street, pub, bright-interior, noir,
 * dream, screen), instead of the renderer's own pick for the room.
 * And 84 a `converse` effect's `stay`: the character ends the conversation, not the player.
 * And 85 a stat's `notice`: the townsfolk turn to look at the player as he walks by only as that
 * stat (his fame) climbs, from none at `from` to all at `full`, and only while its `when` holds.
 * And 86 a `move`'s `run` for a character too: it runs there (the bartender running out to stop him).
 * And 87 a character's `pronouns` (he, she or they), told to every other character's chat that
 * mentions them.
 * And 88 a goal's `description`: what it is about, shown when the player points at it in the
 * goals panel, or clicks or taps it.
 * And 89 a `say`'s `to`: the character the player says the line to, so a talk with them that
 * starts right after begins with it, and they answer it.
 * And 90 a character trigger's `ask`: the player's offline offer text so progression triggers stay
 * navigable without the AI.
 * And 91 the `closeChat` effect: the chat drawer closes mid-cutscene, and the rest plays in the room.
 * And 92 `sing`'s `along` and `chorus`: the crowd sings along with the player, and sings the last
 * verse back; a `perform` by a character the scene has a part for (the crowd) moves that part.
 * And 93 a stat's `plusCarried`: a number per item that the stat adds while the player carries
 * it, e.g. his weight on a scale with everything in his bag.
 * And 94 `content/chats.json`: the characters' written chats, which Character AI "Offline" plays,
 * kept in the game (Annie) instead of only in the engine.
 * And 95 a deduction board pin's `when`, `missing` and `hunt`: a photo not found yet is an empty
 * slot with a question pencilled in it, and adds the goal to hunt for it.
 * And 96 `weeks.day.sleep`'s `lie`: the seat slept on, so each morning fades in on the player
 * lying there, and they get up.
 * And 97 a hotspot's `wears`: what the character it places has on, each item's `worn_<item>` node
 * drawn while its conditions hold, e.g. the stall key round Bark's neck in Act 3.
 * And 98 an item's `photo`: the item is an instant photo of that picture, shown over the game,
 * developing, as it goes into the bag (Starchy's camera in Act 3).
 * And 99 `content/presets.json`: dev mode's playtest presets, kept in the game (Annie) instead of
 * only in the engine.
 * And 100 the dances `dance`, `disco` and `twist`, as a placement's `pose` or a `perform`, which any
 * biped does; and a room's `lighting` of `party`: low light and coloured lights going round the floor.
 * And 101 a written chat topic's `ends`: the conversation is over once its reply is said.
 * And 102 a room's `calls`: a voice calling now and then from one of its hotspots, by a character
 * not placed there, while its `when` holds (the "Pspsps" from the back alley).
 * And 103 a written chat topic's `when`: the cat can only ask it while its conditions hold; and its
 * `gives`: what the player gets as its reply is said (an item, an objective, a fact, a place on the map).
 * And 104 a room's `chatter`: what characters placed in it say to each other, for the player to
 * overhear as he comes by, while its `when` holds.
 * And 105 a `ran` condition, for watches: the player has just run in that room.
 * And 106 the `snap` effect: a photo of everyone in the room, shown as an instant print developing.
 * And 107 `smoke`: a cloud hides hotspots of the room while they change, then clears.
 * And 108 a room's `creeps`: one of its characters creeps up behind another while the player talks
 * with that one, over and over, while its `when` holds.
 * And 109 a memory's `topic`, `feeling` and `listener`, which a song is scored by, and a knowledge
 * item's `aspect`: knowing it, the player sees that aspect of each memory in the dream.
 * And 110 the `recruitCard` effect: a musician's card, with what they play, what they want and a
 * Recruit button.
 * And 111 a conversation's `title`: what its panel is headed when several characters talk in it.
 * And 112 a room's `follows`: one of its characters walks along with the player while its `when` holds.
 * And 113 the `lookout` effect: Baa-nksy's live 3D map-view lookout minigame with the Big Red Button.
 */
export const SUPPORTED_SCHEMA = { major: 1, minor: 113 } as const;

export const MANIFEST_FILE = 'manifest.json';

/**
 * What a game id may be. The backend reads a bundle's character sheets from bundles/<game>/ and
 * keeps its conversations under "<game>/<character>" (backend/src/punland_api/bundles.py), and
 * refuses a turn for any other id. Its GAME_ID and GAME_ID_MAX there are these two, which
 * backend/tests/test_bundle_loading.py keeps equal.
 */
const GAME_ID = /^[a-z0-9][a-z0-9-]*$/;
const GAME_ID_MAX = 40;

export type ManifestResult = { manifest: Manifest; issues: [] } | { manifest: null; issues: ContentIssue[] };

/** The manifest, checked, or its problems. A major schema version other than the supported one is refused. */
export function readManifest(json: unknown): ManifestResult {
  const issues: ContentIssue[] = [];
  const problem = (field: string, message: string) => issues.push({ file: MANIFEST_FILE, field, message });
  if (typeof json !== 'object' || json === null || Array.isArray(json)) {
    problem('', 'must be an object');
    return { manifest: null, issues };
  }
  const { game, name, schemaVersion, files } = json as Record<string, unknown>;
  const isGameId = typeof game === 'string' && GAME_ID.test(game) && game.length <= GAME_ID_MAX;
  if (!isGameId)
    problem('game', `must be the id of the game: lowercase letters, digits and dashes, at most ${GAME_ID_MAX}`);
  if (!isText(name)) problem('name', 'must be the name of the game');
  const supported = `${SUPPORTED_SCHEMA.major}.x`;
  const version = typeof schemaVersion === 'string' ? /^(\d+)\.(\d+)$/.exec(schemaVersion) : null;
  if (!version) problem('schemaVersion', `must be a version like ${SUPPORTED_SCHEMA.major}.${SUPPORTED_SCHEMA.minor}`);
  else if (Number(version[1]) !== SUPPORTED_SCHEMA.major)
    problem('schemaVersion', `is ${schemaVersion as string}, and this game plays schema version ${supported} only`);
  const isFiles = Array.isArray(files) && files.every((f) => typeof f === 'string');
  if (!isFiles) problem('files', 'must be a list of file paths');
  if (issues.length > 0 || !isGameId || !isText(name) || !version || !isFiles) return { manifest: null, issues };
  return { manifest: { game, name, files }, issues: [] };
}

function isText(value: unknown): value is string {
  return typeof value === 'string' && /\S/.test(value);
}
