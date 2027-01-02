import type { BandMember, StageSlot } from './band';
import { type Stamps, TOWN_MORNING_MINUTE } from './clock';
import type { Content, Effect, FadeColour, FlagValue, Hotspot, PlacedGoal, PlayMode, StringPin, StringCard, BoardStory, BoardMiddle } from './content';
import type { FloorPoint } from './geometry';
import type { LookoutState } from './lookout';
import type { JourneyState, Place } from './journey';
import type { Composing, Met, Song } from './song';
import { MUSICIANS_STAT } from './stats';
import { hasShuffledSockets } from './sockets';
import { hasSpread } from './spread';
import { type DayPending, randomWeekSeed, type WeekClosing, type WeekResult, weeksActive } from './weeks';

/** Who says a line: the protagonist, or a character by id. */
export type Speaker = 'player' | string;

/** Where a placed entity stands: where a `move` left it, else where its hotspot puts it. */
export function placedAt(state: Pick<GameState, 'placed'>, room: string, hotspot: string, at: FloorPoint): FloorPoint {
  return state.placed[`${room}/${hotspot}`] ?? at;
}

/**
 * Whether what a hotspot of `room` places is on its rounds (`patrol`): not once a `move` has taken
 * it off them, when it stands where the move left it and is walked round like anything else.
 */
export function onRounds(state: Pick<GameState, 'placed'>, room: string, hotspot: Hotspot): boolean {
  return 'entity' in hotspot.target && Boolean(hotspot.target.patrol) && !Object.hasOwn(state.placed, `${room}/${hotspot.id}`);
}

/**
 * Whether a goal of the current act is shown (progress spec, "Goals as a tree"): it is reached,
 * or it and every goal above it is either not hidden or added.
 */
export function isGoalShown(state: Pick<GameState, 'goals' | 'addedGoals'>, { goal, above }: PlacedGoal): boolean {
  if (state.goals.includes(goal.id)) return true;
  return [...above, goal].every((g) => !g.hidden || state.addedGoals.includes(g.id));
}

/**
 * Whether a goal of the current act is still to do: it is shown and not reached, and nor is any
 * goal above it. Once a goal is reached another way than by all its children, the rest of them
 * are moot: two of the band were enough, so nobody has to ask the others.
 */
export function isGoalOpen(state: Pick<GameState, 'goals' | 'addedGoals'>, placed: PlacedGoal): boolean {
  return isGoalShown(state, placed) && ![...placed.above, placed.goal].some((g) => state.goals.includes(g.id));
}

/** How long a spoken line stays up, in ms: longer lines for longer. */
export function speechMs(line: string): number {
  return Math.max(3000, 60 * line.length);
}

/**
 * The whole game as plain data (docs/ARCHITECTURE.md, section 3). The rules (src/rules) turn
 * one state into the next. `selected`, `walk`, `saying` and `cue` are transient and never saved.
 */
/** A line of a ranking's chart: its place (1 is the top) and name, and whether it is the player. */
export interface ChartPlace {
  place: number;
  name: string;
  player?: true;
  /** Places climbed (positive) or dropped (negative) since the chart was last closed. */
  delta?: number;
  /** True when this entry represents a musician the player can recruit into the band. */
  recruitable?: true;
}

export interface GameState {
  room: string;
  at: FloorPoint;
  inventory: { carried: string[]; pickedUp: string[] };
  /**
   * The carried items the player wears (a `wear` effect, schema 1.36), in the order put on: their
   * `worn_<item>` nodes are drawn. None when left out.
   */
  worn?: string[];
  journey: JourneyState;
  flags: Record<string, FlagValue>;
  /** Career stats by stat id. */
  stats: Record<string, number>;
  /** The act being played. */
  act: string;
  /** The reached goals of the current act. */
  goals: string[];
  /** The hidden goals of the current act an `addGoal` or `reachGoal` has shown. */
  addedGoals: string[];
  /**
   * The goals reached in the acts that are over (progress spec, "Goals of finished acts"; schema
   * 1.35): they still count for `goal` and `shown` conditions; none when left out.
   */
  pastGoals?: string[];
  /** The rooms the player has been in. */
  visited: string[];
  /** The characters' triggers (and once-deals) that have fired, as `<character>/<id>` (domain/content.ts firedKey), and the `once` chatter heard (domain/chatter.ts chatterKey). */
  fired: string[];
  /** The characters' deals that have been stated (revealed), as `<character>/<deal>` (schema 1.47); none when left out. */
  stated?: string[];
  /** The knowledge items the player has been given (docs/CONVERSATIONS.md); none when left out. */
  known?: string[];
  /** The questions an `ask` opened; none when left out. */
  asked?: string[];
  /**
   * The characters with a `stranger` description whose names the player has heard (schema 1.65,
   * domain/names.ts), first heard first; none when left out.
   */
  named?: string[];
  /** Who is in the band, in the order they joined, and what each plays in it; their raises are in `stats`. */
  band: BandMember[];
  /** Stage positions of `'player'` and band members on the Band Page lineup plot; optional & saved. */
  bandPositions?: Record<string, StageSlot>;
  /** The player's chosen name for the band (schema 1.50, #602); absent while unnamed. Saved. */
  bandName?: string;
  /**
   * The band-name prompt is open (`nameBand` effect or clicking the feed banner, schema 1.50):
   * effects after it wait until the player saves or cancels. Not saved.
   */
  namingBand?: { effects: Effect[]; hotspot: string | null };
  /**
   * Billy Gruff's chewed magazine clipping checklist is open (`showArticle` effect or `openArticle`):
   * effects after it wait until the player closes it. Not saved.
   */
  article?: { effects: Effect[]; hotspot: string | null };
  /**
   * The Gutter Lane complaints corkboard lyric-arranger is open (`arrangeComplaints` effect or
   * `openComplaintsBoard`): effects after it wait until the player closes or solves it. Not saved.
   */
  complaintsBoard?: { effects: Effect[]; hotspot: string | null };
  /**
   * Baa-nksy's 3D map-view lookout minigame is active (`lookout` effect, schema 1.113).
   * Transient, never saved.
   */
  lookout?: LookoutState;
  /**
   * The interactive Band Lineup / Stage Rearrangement overlay is open (dragging performers to stage
   * positions and dragging/assigning instruments). Not saved.
   */
  arrangingBand?: true;
  /**
   * A `prompt` is open (schema 1.73): its question, the options offered with what each does, and
   * the effects after it, which wait until the player picks one. Not saved.
   */
  prompting?: { text: string; options: { text: string; effects: Effect[] }[]; effects: Effect[]; hotspot: string | null; spoken?: true };
  /**
   * A `connect` string board is open (schema 1.66): its pins and links, the links tied so far (by
   * index), `solved` once all are, and what waits for it to close: `onSolved` (only if solved),
   * then `effects`. Nothing else takes input meanwhile. Not saved. With `check: "end"` (schema
   * 1.69), `strung` holds the strings tied so far, right or wrong, until there are as many as links.
   */
  connecting?: {
    pins: StringPin[];
    links: [string, string][];
    tied: number[];
    check?: 'end';
    strung?: [string, string][];
    /**
     * A deduction board's conclusion cards and the story told from its strings (schema 1.74): `strung`
     * holds the [photo, photo] strings tied so far; `telling` is the story asked for (its
     * teller's name, and whether the strings are right) and, once told, its lines.
     */
    cards?: StringCard[];
    story?: BoardStory;
    middle?: BoardMiddle;
    /** A patch bay of leads and sockets, not photos (schema 1.78), and the line said as strings snap. */
    look?: 'cables';
    onWrong?: string;
    onRight?: string;
    /** A patch bay's hook-up chart pinned beside the sockets (schema 1.79). */
    chart?: true;
    /**
     * A deduction board's pins missing as it opened (schema 1.95): their `when` didn't hold. Each
     * shows as an empty slot with what is pencilled in it; while any is missing no story is told.
     */
    missing?: { id: string; name: string; missing?: string }[];
    telling?: { right: boolean; by: string; lines?: string[] };
    solved?: true;
    onSolved: Effect[];
    effects: Effect[];
    hotspot: string | null;
  };
  /** Partial deduction-board strings kept when closed early, keyed by `<room>/<its photos' ids>`. */
  savedStrings?: Record<string, [string, string][]>;
  /** The watches without `repeat` that have fired, which never fire again; none when left out. */
  watched?: string[];
  /**
   * What is waiting to run once nothing is playing: watches' ids, and `quit/<character>` for a
   * band member's `onQuit`, in the order they came due; none when left out.
   */
  due?: string[];
  /**
   * The online world's hotspots the player has tried, by `<room>/<hotspot>`: which of its
   * interactions (by index) were the ones to play right after the player last used it. One whose
   * `when` holds now and isn't among them is news (rules `news`). Saved; none when left out.
   */
  checked?: Record<string, number[]>;
  /** Where `move` effects left placed entities, by `<room>/<hotspot>`; the rest stand where their hotspot puts them. */
  placed: Record<string, FloorPoint>;
  /**
   * The characters, objects and items the player came across, by id: how (the
   * strongest way so far) and where (worlds spec, "A song from the dream").
   */
  met: Record<string, Met>;
  /** The latest song a `compose` made, once one has (in sync with the last entry of `songs`). */
  song: Song | null;
  /** Every song composed in this game, oldest first (schema 1.48, #544); `sing` sings the latest. */
  songs?: Song[];
  /** Number of songs actually written in this game (schema 1.50, #602). Saved. */
  songsWritten: number;
  /** A song being written: a `compose` waiting for its picks and then for the song. Not saved. */
  composing?: Composing;
  /**
   * The hotspots of the room whose characters come and go (a `visit`) that are away now; reset as
   * the player enters a room. Not saved.
   */
  away?: string[];
  /** The colour the view is faded to, from a `fade out` until a `fade in` or the cutscene's end; not saved. */
  fade?: FadeColour;
  /** The player is out of the scene, between a cutscene's `hide` and `show`; not saved. */
  hidden: boolean;
  /** The seat of the room the player sits on (a `sit` effect, schema 1.39), until they stand; not saved. */
  seated?: string;
  /**
   * The player lies on `seated` (a `lie` effect, schema 1.63): what they say to a click that would
   * move them, and the hotspots whose interactions run where they lie; not saved.
   */
  lying?: { stay?: string; allow: string[] };
  /** Where a `goBack` effect returns to: where the player last left a room by `goTo` or `goBack`. */
  back: Place | null;
  selected: string | null;
  /**
   * Where the player is walking, and what happens on arrival: `hotspot`'s interaction, or using
   * `item` on it; `run` on a double click, at RUN_SPEED.
   */
  walk: {
    target: FloorPoint;
    then: { hotspot: string; item: string | null } | null;
    run?: true;
    /** Where the player set off running from, on a run of his own (not a `move`), for the `ran` condition. */
    from?: FloorPoint;
    /** He has run far enough for the `ran` condition already, whichever way he turned or slowed since. */
    ran?: true;
    /** How fast the player is going now, in a room in metres (m/s): walks ease in and out (#494). */
    speed?: number;
    /** Ground velocity (m/s) from the previous step, for smooth local avoidance (#521). */
    velocity?: FloorPoint;
    /** How long the player has waited while blocked or making no net progress, in ms (#521). */
    waited?: number;
    /** Shortest remaining route length (m) reached on this walk, to detect pinch-point ping-pong. */
    bestDist?: number;
    /** Re-planned bypass corners (walk space) after waiting GIVE_WAY_MS in a blocked corridor (#521). */
    detour?: readonly FloorPoint[];
    /** Whether no way round existed after waiting GIVE_WAY_MS, so the player walks on without deadlocking (#521). */
    yielded?: true;
  } | null;
  /** The room the player has just run in, only until the next command: for the `ran` condition (schema 1.105). Not saved. */
  ran?: string;
  /** The line said last; `overheard`: the room's chatter (its id) it is of, which walking doesn't cut short. */
  saying: { line: string; by: Speaker; overheard?: string } | null;
  /** A `wait` effect counting down: then the rest of its effects run, as an interaction with `hotspot` if it is set. */
  /** A wait under way, and the effects after it; `line` when it holds a line up, which "." may skip. */
  cue: { ms: number; effects: Effect[]; hotspot: string | null; line?: true } | null;
  /** The character a cutscene's `chat` talks with, until the cutscene ends, a `talk` or the room changes. */
  chat?: string;
  /**
   * The character a conversation (a `talk`) is open with, until the player leaves it or the room
   * changes; meanwhile the player's other input is refused. Not saved.
   */
  talking?: string;
  /** An item used on a character that nothing else takes: shown to it as its conversation opens. Not saved. */
  showing?: string;
  /** The improv node a conversation's `talk` came from, whose outcomes are the character's triggers meanwhile. Not saved. */
  improv?: { conversation: string; node: string; after: Effect[]; fellBack?: true; stay?: true };
  /** Effects waiting for a plain `talk` conversation to end when the player leaves it. Not saved. */
  afterTalk?: Effect[];
  /**
   * A conversation's choice the player is to pick from: its conversation and node, and the
   * effects that wait for the conversation to end. Meanwhile the player's other input is
   * refused. Not saved.
   */
  choosing?: { conversation: string; node: string; effects: Effect[]; hotspot: string | null; play?: PlayMode };
  /**
   * Normalized lines and choice keys the player has already spoken or picked in the current
   * `converse` chat (including a leading `{ say, to }` line): non-leaving choice options matching
   * one are hidden until the chat ends so the player is never offered a line they just said. Not saved.
   */
  saidInChat?: readonly string[];
  /**
   * A ranking's chart, open (`showRanking`, a board's look): its places as they were when it opened,
   * and the effects that wait for it to close. Nothing else takes input meanwhile. Not saved.
   */
  board?: {
    ranking: string;
    name: string;
    subtitle?: string;
    places: ChartPlace[];
    effects: Effect[];
    hotspot: string | null;
  };
  /**
   * Last-seen chart places per ranking (`lastPlaces[rankingId][entryId] = place`), updated when a
   * board closes so the next look can highlight who climbed or slipped without showing raw scores.
   */
  lastPlaces?: Record<string, Record<string, number>>;
  /** Story steps taken by the player (#538). Saved. */
  steps: number;
  /** Clock stamps for flags set, goals shown, deals stated, and stats raised (#538, #553). Saved. */
  stamps?: Stamps;
  /** How many times the player asked any hint-giver about each goal or deal target id (#553). Saved. */
  hintAsks?: Record<string, number>;
  /** Current week number: 0 before weeks begin, 1+ while weeks run (#570). Saved. */
  week?: number;
  /** Story step (`steps`) when the current week started (#570). Saved. */
  weekStartStep?: number;
  /** Cumulative day counter: 0 before days begin, 1+ once days run (#604). Saved. */
  day?: number;
  /** Cumulative day count when the current week started, for `weeks.unit === "days"` (#604). Saved. */
  weekStartDay?: number;
  /**
   * Pending day transition (`start` from `startDay`, `end` from `endDay`) waiting for the current
   * reaction or conversation to finish (#604), or the eve before show night being played (`eve`)
   * and then let end by a `sleep` effect (`sleep`, schema 1.72). Saved so a reload during an open
   * chat, or on the eve, still plays it.
   */
  dayPending?: DayPending;
  /**
   * The game's seed (#571): for the offline week director fallback, and who in town holds spread
   * knowledge (schema 1.58, domain/spread.ts). Saved.
   */
  weekSeed?: number;
  /** Results of closed weeks, saved before being shown so reloads never rerun effects (#570, #571). */
  weekResults?: WeekResult[];
  /** Pending week close: waiting on the week director or displaying the week's news screen (#570, #571). Saved while pending. */
  weekClosing?: WeekClosing;
  /**
   * Current town clock minute of the day (0–1439, schema 1.61, #684). Starts at morning
   * (`TOWN_MORNING_MINUTE` = 540, 09:00), steps on room ticks and room travel, pauses during chat
   * and cutscenes, and resets to morning on `startDay`/`endDay`. Saved.
   */
  townMinute: number;
  /**
   * Sub-minute tick accumulator in ms (`0 <= townClockMs < TOWN_MS_PER_MINUTE`) so frame ticks
   * accumulate into whole minutes without floating-point drift. Transient, never saved.
   */
  townClockMs?: number;
  /**
   * Transient marker while a `startDay`/`endDay` sleep sequence is travelling to the sleep room,
   * so that waking up stays at `TOWN_MORNING_MINUTE` without a travel bump. Never saved.
   */
  waking?: true;
}

/** A new game: the start room's start point, carrying the start items, in the first act with the start stats. */
export function newGame(content: Content, weekSeed?: number): GameState {
  const room = content.rooms[content.start.room];
  if (!room) throw new Error(`start room "${content.start.room}" is not in the content`);
  const act = content.acts[0];
  if (!act) throw new Error('the content has no act');
  const stats = Object.fromEntries(
    content.stats.flatMap((stat) => (stat.sumOf ? [] : [[stat.id, stat.id === MUSICIANS_STAT ? 0 : stat.start]])),
  );
  const flags: Record<string, FlagValue> = {};
  const active = weeksActive(content, { act: act.id, flags });
  const hasRoutine = content.routines !== undefined && Object.keys(content.routines).length > 0;
  const seed = content.weeks || hasSpread(content) || hasRoutine || hasShuffledSockets(content) ? (weekSeed ?? randomWeekSeed()) : undefined;
  return {
    room: content.start.room,
    at: { ...room.start },
    inventory: { carried: [...content.start.items], pickedUp: [] },
    journey: { left: {}, gathered: [] },
    flags,
    stats,
    act: act.id,
    goals: [],
    addedGoals: [],
    visited: [content.start.room],
    fired: [],
    // Names heard (schema 1.65): kept only where the game has strangers (domain/names.ts).
    ...(Object.values(content.characters).some((c) => c.stranger) && { named: [] }),
    band: [],
    placed: {},
    met: Object.fromEntries(content.start.items.map((item) => [item, { how: 'held', room: content.start.room }])),
    song: null,
    songsWritten: 0,
    hidden: false,
    back: null,
    selected: null,
    walk: null,
    saying: null,
    cue: null,
    steps: 0,
    townMinute: TOWN_MORNING_MINUTE,
    ...(seed !== undefined && { weekSeed: seed }),
    ...(active && { week: 1, weekStartStep: 0, ...(content.weeks?.unit === 'days' && { weekStartDay: 0 }) }),
  };
}
