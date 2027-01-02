import {
  type Act,
  advanceTownClock,
  allHold,
  chatterHolds,
  chatterKey,
  clampTownMinute,
  type GoalId,
  ANSWER_PREFIX,
  DEFAULT_REFER,
  REFER_NAME,
  REFER_PREFIX,
  REFER_WHERE,
  spreadOf,
  candidatePoses,
  candidateSpots,
  changeStatAmount,
  type CharacterId,
  CHOICE_TOKEN,
  type Command,
  COMPLAINTS_LYRICS_REWARD,
  COMPLAINTS_SOLVED_LINES,
  type Compose,
  type BandMember,
  type Condition,
  type Content,
  type ConversationId,
  createLookout,
  dayActionBlocked,
  DEFAULT_NEED_MORE,
  DEFAULT_WEEK_NUDGE,
  directorEffects,
  type Deal,
  DEAL_GIVE_PREFIX,
  DEAL_REVEAL_PREFIX,
  dealCanGive,
  dealNotYet,
  dealState,
  isJoinDeal,
  DOLLY_MS,
  PULL_BACK_MS,
  DOOR_MS,
  FADE_MS,
  SMOKE_MS,
  CAPTION_MS,
  PRINT_MS,
  MUSIC_FADE_MS,
  type Effect,
  type Encounter,
  evaluateComplaintVerse,
  fallbackMemorySong,
  fallbackSong,
  fallbackSongReason,
  featuredSongLine,
  firedKey,
  type FloorPoint,
  footprint,
  SEATED_FOOTPRINT,
  type GameEvent,
  type GameState,
  type Gesture,
  type Mood,
  type Goal,
  goalAsk,
  goalTree,
  hasEndDay,
  hintAskPrompt,
  holds,
  isActCondition,
  isFollowing,
  isVisitingHotspot,
  unlockedHints,
  type Hotspot,
  type HotspotId,
  type InstrumentId,
  type Interaction,
  type ObjectId,
  insideObstacle,
  type Knowledge,
  commonActs,
  isCommonKnowledge,
  isGoalOpen,
  isGoalShown,
  isSeatedPose,
  isShowNight,
  isTownClockPaused,
  routineAt,
  isValidSongScore,
  optimizeTalkSpot,
  playsOf,
  memorable,
  memoryCandidates,
  memoryHotspot,
  memorySongPicks,
  memoryTagScore,
  songFit,
  sameMemories,
  type Song,
  SONG_QUALITY_FACTOR,
  type SongSource,
  canPlayInstrument,
  checkNewBandName,
  moveStageMember,
  withBandCritique,
  withBandName,
  withSongText,
  whereIs,
  withLineup,
  withSocketShapes,
  withSockets,
  withWhereabouts,
  withStats,
  worldMapOf,
  isNamed,
  namesIn,
  nearestFree,
  nearestWalkable,
  onRounds,
  placedAt,
  walkPath,
  type WalkSpace,
  walkSpace,
  type FloorUnits,
  NPC_PACE,
  groundLength,
  insidePolygon,
  easedMs,
  easedSpeed,
  ROUND_RADIUS,
  checkSteerProgress,
  clearanceFrom,
  GIVE_WAY_MS,
  isMoving,
  MAX_STEER_MS,
  type Neighbor,
  otherAt,
  otherVelocity,
  type OtherWalker,
  segmentFree,
  steerStep,
  smoothPath,
  paceIn,
  RUN_SCALE,
  stepToward,
  type Place,
  type Placed,
  type PlacedGoal,
  placeOf,
  type PlayMode,
  type Question,
  rankOf,
  rankingsOf,
  type Room,
  type RoomChatter,
  type ShowMatch,
  songCandidates,
  songPicks,
  type Speaker,
  speechMs,
  stampNow,
  stronger,
  TOWN_MAX_MINUTE,
  TOWN_MORNING_MINUTE,
  TOWN_TRAVEL_MINUTES,
  type Offer,
  outcomeTrigger,
  type Trigger,
  verses,
  weekActionsLeft,
  type WeekDayConfig,
  type WeekDayEve,
  type WeekDirectorProposal,
  type WeekResult,
  weeksActive,
  withStamp,
  type World,
  hasMusiciansStat,
  MUSICIANS_STAT,
  type StatId,
  stepLookout,
  triggerLookoutAlert,
  statValue,
  sumsOf,
  postMessage,
  postSubject,
  type PostSubject,
  thoughtOf,
} from '../domain';
import { gatherDirectorInput, memberMoodOf } from './band';
import { beats } from './beats';
import { meeting } from './meeting';
import { climbedChart, decideWeek, showNightRecap } from './weekClose';

export { allHold, holds, type Placed, rankOf, rankingsOf };

/**
 * How fast the player walks a room in scene pixels, in px a second (none ship now). A room in
 * metres is walked at WALK_PACE m/s on its floor (domain/pace.ts, #492).
 */
export const WALK_SPEED = 320;
/** How fast the player runs, on a double click, in a room in scene pixels, in px a second: RUN_SCALE times the walk. */
export const RUN_SPEED = 640;

/** How fast a moved object (not a character, which walks) glides, in px per second. */
export const GLIDE_SPEED = 480;

/** How many rooms' cutscenes one run of effects may chain, entering room after room: a guard against content that loops. */
const MAX_ENTERED = 8;

/** How many conversation nodes one run of effects may walk with no wait or choice between them: a guard against a loop. */
const MAX_WALKED = 100;

/**
 * The rules: the state after `command`, and the events that say what changed. Pure: the inputs
 * are never mutated, and the same inputs give equal outputs. A command that doesn't apply (a
 * hotspot that isn't there, a locked world) leaves the state as it is, with no events.
 */
/** Options for `apply` (kept optional so existing callers and tests stay untouched). */
export interface ApplyOptions {
  /** When true (Offline mode), `talk` and `improv` nodes route to `<character>-offline` conversation trees when present. */
  readonly offline?: boolean;
}

let offlineMode = false;

/** The character's offline conversation tree (`<character>-offline`), if one exists with no `improv` node. */
export function offlineConversationId(content: Content, character: string): ConversationId | null {
  const id = `${character}-offline` as ConversationId;
  const conv = Object.hasOwn(content.conversations, id) ? content.conversations[id] : undefined;
  if (!conv) return null;
  if (Object.values(conv.nodes).some((n) => n.type === 'improv')) return null;
  return id;
}

export function apply(
  content: Content,
  state: GameState,
  command: Command,
  options?: ApplyOptions,
): { state: GameState; events: GameEvent[] } {
  const prevOffline = offlineMode;
  offlineMode = options?.offline ?? false;
  try {
    const events: GameEvent[] = [];
    // A run in the room (`ran`) holds only as it ends.
    const { ran, ...still } = state;
    const from = ran === undefined ? state : still;
    const s1 = syncWeeks(content, from, step(content, from, command, events), events);
    const s2 = syncWeeks(content, s1, runPendingDay(content, s1, events), events);
    const s3 = syncWeeks(content, s2, watching(content, from, s2, events), events);
    const s4 = syncWeeks(content, s3, runPendingDay(content, s3, events), events);
    const next = givingWay(content, state, s4, events);
    if (next !== state) placesMoved(content, state, next, events);
    const noticed = noticing(content, seeing(content, checking(content, state, next, events)), command, events);
    return { state: naming(content, noticed, command, events), events };
  } finally {
    offlineMode = prevOffline;
  }
}

/**
 * A line the player overhears (`Room.chatter`) gives way to whatever else goes on: another line,
 * something that has the player, another room, or his setting off to one of those talking. It is
 * hushed before the command's own events, so that what comes instead comes at once.
 */
function givingWay(content: Content, before: GameState, next: GameState, events: GameEvent[]): GameState {
  const overheard = before.saying?.overheard;
  if (overheard === undefined || next === before) return next;
  const chatter = content.rooms[before.room]?.chatter?.find((c) => c.id === overheard);
  const givesWay =
    next.room !== before.room ||
    occupied(next) ||
    events.some((e) => e.type === 'said' && !e.overheard) ||
    (chatter !== undefined && setsOffTo(content, next, chatter));
  if (!givesWay) return next;
  if (!events.some((e) => e.type === 'hushed')) events.unshift({ type: 'hushed' });
  return next.saying === before.saying ? { ...next, saying: null } : next;
}

/** Whether the player is on his way to one of those who take part in the chatter. */
function setsOffTo(content: Content, state: GameState, chatter: RoomChatter): boolean {
  const target = hotspotHere(content, state, state.walk?.then?.hotspot ?? null)?.target;
  return target !== undefined && 'entity' in target && chatter.between.some((character) => character === target.entity);
}

/**
 * The strangers whose names were said in a line the player heard in this command (schema 1.65,
 * domain/names.ts): any line said, captioned, written on a print or announced, or the line a `heard` brings.
 */
function naming(content: Content, state: GameState, command: Command, events: GameEvent[]): GameState {
  const lines: string[] = command.type === 'heard' ? [command.line] : [];
  for (const event of events) {
    if (event.type === 'said' || event.type === 'fellBack' || event.type === 'itemShown') {
      if (event.line) lines.push(event.line);
    } else if (event.type === 'captioned' || event.type === 'snapped' || event.type === 'announced') lines.push(event.text);
  }
  let next = state;
  for (const line of lines) {
    for (const character of namesIn(content, next, line)) {
      next = { ...next, named: [...(next.named ?? []), character] };
      events.push({ type: 'named', character });
    }
  }
  if (next !== state && !events.some((e) => e.type === 'saved')) events.push({ type: 'saved' });
  return next;
}

/** The worlds whose rooms flash what is new in them, and the doors to it (rules `news`). */
export const NEWS_WORLDS: readonly string[] = ['online'];

/**
 * The interactions a hotspot offers now without an item: for each verb, the index of the first
 * whose conditions hold, the one that plays.
 */
export function faceOf(content: Content, state: GameState, hotspot: Hotspot): number[] {
  const verbs = new Set<string>();
  const face: number[] = [];
  hotspot.interactions.forEach((interaction, i) => {
    if (interaction.item !== undefined || verbs.has(interaction.verb)) return;
    if (!interactionAvailable(content, state, interaction)) return;
    verbs.add(interaction.verb);
    face.push(i);
  });
  return face;
}

/**
 * Notes, for each hotspot of a news world's room the player used in this command, or whose
 * interaction's effects are still playing out (a wait) or just did, what it offers now
 * (`checked`), added to what it offered before: it is no longer news until it offers something
 * the player has never seen it offer. A daily action that is ready again is not news (Alex,
 * 2026-12-16: the Online world flashed each morning for the same goat and lamp).
 */
function checking(content: Content, before: GameState, state: GameState, events: readonly GameEvent[]): GameState {
  const room = before.room;
  const there = content.rooms[room];
  if (!there || !NEWS_WORLDS.includes(there.world)) return state;
  const used = new Set(events.flatMap((e) => (e.type === 'interacted' ? [e.hotspot] : [])));
  if (before.cue?.hotspot) used.add(before.cue.hotspot);
  if (state.cue?.hotspot && state.room === room) used.add(state.cue.hotspot);
  const checked: Record<string, number[]> = { ...state.checked };
  let changed = false;
  for (const id of used) {
    const hotspot: Hotspot | undefined = there.hotspots.find((h) => h.id === id);
    if (!hotspot) continue;
    const key = `${room}/${hotspot.id}`;
    const was = checked[key] ?? [];
    const face = faceOf(content, state, hotspot).filter((i) => !was.includes(i));
    if (checked[key] !== undefined && face.length === 0) continue;
    checked[key] = [...was, ...face].sort((a, b) => a - b);
    changed = true;
  }
  return changed ? { ...state, checked } : state;
}

/**
 * The first time the player is in a news world, notes what every present hotspot of its rooms
 * offers then (`checked`), and that the world is seen: what was already there is not news, only
 * what comes or changes after (rules `isNews`).
 */
function seeing(content: Content, state: GameState): GameState {
  const world = content.rooms[state.room]?.world;
  if (world === undefined || !NEWS_WORLDS.includes(world)) return state;
  if (state.checked?.[`@${world}`] !== undefined) return state;
  return seen(content, state, world, state);
}

/**
 * `state` with `world` seen as it was in `as`: what each present hotspot of its rooms offered
 * there, noted in `checked` unless already noted, and the world marked seen (rules `isNews`).
 */
export function seen(content: Content, state: GameState, world: string, as: GameState): GameState {
  const checked: Record<string, number[]> = { ...state.checked, [`@${world}`]: [] };
  for (const [id, room] of Object.entries(content.rooms)) {
    if (room.world !== world) continue;
    for (const hotspot of room.hotspots) {
      const key = `${id}/${hotspot.id}`;
      if (checked[key] !== undefined || !isPresent(content, as, hotspot)) continue;
      checked[key] = faceOf(content, as, hotspot);
    }
  }
  return { ...state, checked };
}

/**
 * A game started in an act after the first (a Play from Annie) has seen the news worlds as they
 * were at the end of the act before, where it could reach them then: what this act brings to them
 * (a message, someone waiting) is news, as it is to a player who played up to it.
 */
export function seenBefore(content: Content, state: GameState): GameState {
  const before = content.acts.find((a) => a.next?.some((n) => n.act === state.act));
  return before ? unseenBefore(content, state, { ...state, act: before.id }) : state;
}

/**
 * Each news world `state` hasn't seen yet but could reach in `as` (the act just over), seen as
 * it was there: a player who never went online in that act still finds what the new act brings.
 */
function unseenBefore(content: Content, state: GameState, as: GameState): GameState {
  let next = state;
  for (const world of content.worlds) {
    if (!NEWS_WORLDS.includes(world.id) || next.checked?.[`@${world.id}`] !== undefined) continue;
    if (!isUnlocked(content, as, world)) continue;
    next = seen(content, next, world.id, as);
  }
  return next;
}

/** How many places a ranking's chart shows, unless it says (progress spec, "Ranking boards"). */
export const BOARD_SIZE = 10;

/** A `rankChanged` for each ranking whose player entry's place moved from `before` to `after`. */
function placesMoved(content: Content, before: GameState, after: GameState, events: GameEvent[]): void {
  for (const ranking of Object.values(content.rankings)) {
    const was = placeOf(content, before, ranking, (e) => e.player === true);
    const place = placeOf(content, after, ranking, (e) => e.player === true);
    if (was !== undefined && place !== undefined && place !== was)
      events.push({ type: 'rankChanged', ranking: ranking.id, place, was });
  }
}

/** How many times in one command watches' effects may run and set off more; the rest wait for the next. */
export const MAX_WATCH_ROUNDS = 8;
/** A band member's `onQuit` waiting to run, among the due watches. */
const QUIT = 'quit/';

/**
 * Watches and band members' terms (progress spec, "Watches"), after a command changed `state` to
 * `next`: a band member whose `stays` no longer holds leaves the band, and each watch whose `when`
 * has just come to hold, once a game unless `repeat`, comes due. What is due runs once nothing is
 * playing (a cutscene, a conversation, a song being written, a walk, a ranking's chart open), and what it changes
 * is watched in turn, up to MAX_WATCH_ROUNDS times.
 */
function watching(content: Content, state: GameState, next: GameState, events: GameEvent[]): GameState {
  if (content.watches.length === 0 && next.due === undefined && !next.band.some((m) => content.characters[m.character]?.stays)) {
    return next;
  }
  let before = state;
  let now = next;
  for (let round = 0; round < MAX_WATCH_ROUNDS; round++) {
    if (now !== before) now = comeDue(content, before, now, events);
    if (playing(now) || !now.due?.length) return now;
    const { due, ...idle } = now;
    const effects = due.flatMap((id) => dueEffects(content, id));
    // A line still up (not one overheard) is held up first, if these have lines of their own that would cover it.
    const hold = idle.saying !== null && !idle.saying.overheard && effects.some((e) => 'say' in e) ? [{ wait: speechMs(idle.saying.line) }] : [];
    effects.unshift(...hold);
    before = idle;
    now = runEffects(content, idle, exchange(effects), null, events);
  }
  // What the last round set off waits for the next command.
  return now === before ? now : comeDue(content, before, now, events);
}

/** Whether something is playing that a watch's effects wait for. */
function playing(state: GameState): boolean {
  return (
    state.cue !== null ||
    state.walk !== null ||
    state.talking !== undefined ||
    state.chat !== undefined ||
    state.composing !== undefined ||
    state.board !== undefined ||
    state.article !== undefined ||
    state.complaintsBoard !== undefined ||
    state.lookout !== undefined ||
    state.namingBand !== undefined ||
    state.arrangingBand !== undefined ||
    state.weekClosing !== undefined ||
    state.connecting !== undefined ||
    state.prompting !== undefined
  );
}

/** The effects a due id runs: a watch's, or a band member's `onQuit`; none for one the content no longer has. */
function dueEffects(content: Content, id: string): readonly Effect[] {
  if (id.startsWith(QUIT)) {
    const character = id.slice(QUIT.length);
    return Object.hasOwn(content.characters, character) ? (content.characters[character]!.onQuit ?? []) : [];
  }
  return content.watches.find((w) => w.id === id)?.effects ?? [];
}

/** `next` with the band members out of terms gone, and the watches that came to hold since `before` due. */
function comeDue(content: Content, before: GameState, next: GameState, events: GameEvent[]): GameState {
  let now = next;
  const due = [...(next.due ?? [])];
  for (const { character } of next.band) {
    const terms = Object.hasOwn(content.characters, character) ? content.characters[character]!.stays : undefined;
    if (!terms || allHold(content, now, terms)) continue;
    now = leaveBand(content, now, character, events);
    if (content.characters[character]!.onQuit?.length) due.push(QUIT + character);
  }
  if (now !== next) now = settle(content, next, now, events, roomOf(content, now.room));
  const watched = [...(now.watched ?? [])];
  for (const watch of content.watches) {
    if (!watch.repeat && watched.includes(watch.id)) continue;
    if (allHold(content, before, watch.when) || !allHold(content, now, watch.when)) continue;
    due.push(watch.id);
    if (!watch.repeat) watched.push(watch.id);
  }
  if (due.length === (now.due?.length ?? 0) && watched.length === (now.watched?.length ?? 0)) return now;
  return { ...now, ...(due.length > 0 && { due }), ...(watched.length > 0 && { watched }) };
}

/**
 * Whether the hotspot is in its room: all its `presentWhen` conditions hold; a song's candidate
 * while the song is being written.
 */
export function isPresent(content: Content, state: GameState, hotspot: Hotspot): boolean {
  if (hotspot.memory !== undefined) {
    const isKnowledge = hotspot.memoryModel !== undefined;
    return Boolean(state.composing?.memories) === isKnowledge && (state.composing?.candidates.includes(hotspot.memory) ?? false);
  }
  if (state.away?.includes(hotspot.id)) return false;
  if (hotspot.routine !== undefined && 'entity' in hotspot.target) {
    // A character with a daily routine is where its routine puts it, and nowhere else (#685).
    if (routineAt(content, state, hotspot.target.entity)?.room !== hotspot.routine) return false;
  }
  return allHold(content, state, hotspot.presentWhen);
}

/**
 * What the player came across in this command (worlds spec, "A song from the dream"): the
 * characters and objects of the room's hotspots that are there (seen), and the items picked up,
 * given or held up (held). Who the player talked with is recorded as it happens (`talkedTo`).
 */
function noticing(content: Content, state: GameState, command: Command, events: readonly GameEvent[]): GameState {
  // A command that changed nothing leaves the state as it is; a frame's tick, unless effects ran.
  if (events.length === 0 || (command.type === 'tick' && !events.some((e) => e.type === 'saved'))) return state;
  let met = state.met;
  const meet = (id: string, how: Encounter) => {
    const was = Object.hasOwn(met, id) ? met[id] : undefined;
    const now = stronger(was?.how, how);
    if (was?.how === now) return;
    met = { ...met, [id]: { how: now, room: was?.room ?? state.room } };
  };
  const room = Object.hasOwn(content.rooms, state.room) ? content.rooms[state.room] : undefined;
  for (const h of room?.hotspots ?? []) {
    const entity = memorable(h);
    if (entity !== undefined && isPresent(content, state, h)) meet(entity, 'seen');
  }
  for (const event of events) {
    if (event.type === 'pickedUp' || event.type === 'itemAdded') meet(event.item, 'held');
    else if (event.type === 'held' && event.who === 'player' && event.object !== undefined) meet(event.object, 'held');
  }
  return met === state.met ? state : { ...state, met };
}

/** Whether the world can be entered: it isn't locked, or all its `unlockWhen` conditions hold. */
/**
 * Whether the cutscene `begin` is about to run hides the player before anything else happens
 * (a wait, a move, a line or a show): the first room is then drawn without them, not with them
 * for a frame first.
 */
export function hiddenOnBegin(content: Content, state: GameState, reaction?: number, opening = false): boolean {
  const effects = [...(opening ? (actOf(content, state.act).onStart ?? []) : []), ...(beginning(content, state, reaction)?.effects ?? [])];
  const first = effects.find((e) => 'hide' in e || 'show' in e || 'wait' in e || 'move' in e || 'say' in e);
  return first !== undefined && 'hide' in first;
}

/**
 * The onStart reaction `begin` runs: the one numbered `reaction`, whatever its conditions (a Play
 * of that cutscene from Annie), else the first whose conditions hold.
 */
function beginning(content: Content, state: GameState, reaction?: number) {
  const onStart = roomOf(content, state.room).onStart;
  if (reaction !== undefined) return onStart?.[reaction];
  return onStart?.find(({ when }) => allHold(content, state, when));
}

export function isUnlocked(content: Content, state: GameState, world: World): boolean {
  return world.locked === undefined || (world.unlockWhen !== undefined && allHold(content, state, world.unlockWhen));
}

/**
 * Record that the player has talked with `character` (a conversation, a chat, a trigger or deal, a
 * line of theirs heard), right away so `settle`, `ago` and conditions see it, and stamped with the
 * day it was on even if the command goes on to end that day.
 */
function talkedTo(content: Content, state: GameState, character: string): GameState {
  const was = Object.hasOwn(state.met, character) ? state.met[character] : undefined;
  const at = stampNow(content, state);
  const stamps = withStamp(state.stamps, 'talked', character, at);
  const met =
    was?.how === 'talked'
      ? state.met
      : { ...state.met, [character]: { how: 'talked' as const, room: was?.room ?? state.room } };
  return { ...state, met, stamps };
}

/** Advance the story-step counter by 1 for a handled week action (#538, #570). */
function advanceStep(state: GameState): GameState {
  return { ...state, steps: state.steps + 1 };
}

/**
 * Effects that count as a substantive week action / story step (#538, #570):
 * talking (starting a conversation), show/give (`give`/`take`), a deal (`set`/`join`/`leave`/
 * `reachGoal`/`learn`), a gig, busking, or posting online (`changeStat`/`set`/`compose`/`closeWeek`).
 * Scenery looks (`say`, `zoom`, `showRanking`), walking, travelling (`goTo`/`goBack`), sitting,
 * and floor pickups (`pickUp`) do not count.
 */
export function hasActionEffect(effects: readonly Effect[]): boolean {
  return effects.some(
    (e) =>
      'talk' in e ||
      'converse' in e ||
      'chat' in e ||
      'give' in e ||
      'take' in e ||
      'changeStat' in e ||
      'set' in e ||
      'join' in e ||
      'leave' in e ||
      'reachGoal' in e ||
      'learn' in e ||
      'compose' in e ||
      'closeWeek' in e ||
      'endDay' in e,
  );
}

/**
 * Whether a matched hotspot interaction counts as a week action / story step (#538, #570):
 * - Playing the weekly show (`isShowSpot` or `closeWeek`): counts.
 * - Ending the day (`endDay`): counts as a story step.
 * - Show/give (using an item on a hotspot/character, `item !== null`): counts.
 * - Talking (starting a conversation, `verb === 'talk'`): counts.
 * - Travelling (`verb === 'go'`), sitting (`verb === 'sit'`), floor pickups (`verb === 'pickup'`): do not count.
 * - Other hotspot interactions (a deal, a gig, busking, posting online): count only when they run
 *   an action effect (`hasActionEffect`); looking at scenery does not.
 */
export function countsAsAction(interaction: Interaction, item: string | null, isShowSpot = false): boolean {
  if (isShowSpot || interaction.effects.some((e) => 'closeWeek' in e || 'endDay' in e)) return true;
  if (item !== null) return true;
  if (interaction.verb === 'talk') return true;
  if (interaction.verb === 'go' || interaction.verb === 'sit' || interaction.verb === 'pickup') return false;
  return hasActionEffect(interaction.effects);
}

/** Start week 1 when weeks become active, and emit `weekShowDue` when actions left hits 0 (#570). */
function syncWeeks(content: Content, before: GameState, next: GameState, events: GameEvent[]): GameState {
  const weeks = content.weeks;
  if (!weeks) return next;
  if (!weeksActive(content, next)) return next;
  let current = next;
  if ((current.week ?? 0) <= 0) {
    current = {
      ...current,
      week: 1,
      weekStartStep: current.steps,
      weekStartDay: current.day ?? 0,
      weekSeed: current.weekSeed ?? 1,
    };
    return current;
  }
  const leftBefore = weekActionsLeft(content, before);
  const leftNow = weekActionsLeft(content, current);
  if (
    leftBefore !== undefined &&
    leftBefore > 0 &&
    leftNow === 0 &&
    current.week === before.week &&
    current.weekClosing === undefined &&
    !events.some((e) => e.type === 'weekShowDue')
  ) {
    events.push({ type: 'weekShowDue', week: current.week!, nudge: withBandName(weeks.nudge ?? DEFAULT_WEEK_NUDGE, current.bandName) });
  }
  return current;
}

/** What the player does, which waits while a cutscene's `wait` counts down. */
const INPUT = new Set<Command['type']>(['walk', 'walkToward', 'activate', 'select', 'combine', 'useItem', 'enterWorld', 'openWorldMap', 'begin', 'openBandName', 'openBandLineup', 'openArticle', 'openComplaintsBoard']);

/** The hotspot of the player's room with a stored id; null for none. */
function hotspotHere(content: Content, state: GameState, id: string | null): Hotspot | null {
  if (id === null) return null;
  return roomOf(content, state.room).hotspots.find((h) => h.id === id) ?? null;
}

function step(content: Content, state: GameState, command: Command, events: GameEvent[]): GameState {
  if ((state.cue || state.hidden) && INPUT.has(command.type)) return state;
  // While a song is being written, the player only deals with its candidates, and waits once they are in.
  // Walking stays free (by click or keys), so the player can reach candidates further off in a big room.
  if (state.composing && INPUT.has(command.type) && !(command.type === 'walk' && !state.composing.asked)) {
    if (command.type !== 'activate' || state.composing.asked) return state;
    const hotspot = presentHotspot(content, state, command.hotspot);
    if (hotspot?.memory === undefined) return state;
    return state.composing.memories ? reminisce(content, state, hotspot, events) : pick(content, state, hotspot, events);
  }
  // While a ranking's chart is open, only closing it does anything.
  if (state.board && INPUT.has(command.type)) return state;
  // While Billy's chewed clipping is open, only closing it does anything.
  if (state.article && INPUT.has(command.type)) return state;
  // While the Gutter Lane complaints corkboard is open, only closing or solving it does anything.
  if (state.complaintsBoard && INPUT.has(command.type)) return state;
  // While Baa-nksy's map-view lookout minigame is active, only alerting or stepping down does anything.
  if (state.lookout && INPUT.has(command.type)) return state;
  // While the band-name prompt is open, only saving or cancelling it does anything.
  if (state.namingBand && INPUT.has(command.type)) return state;
  // While the Band Lineup rearrangement overlay is open, only lineup commands and closing it do anything.
  if (state.arrangingBand && INPUT.has(command.type)) return state;
  // While a prompt is open, only answering it does anything.
  if (state.prompting && INPUT.has(command.type)) return state;
  // While the string board is open, only tying string and closing it do anything.
  if (state.connecting && INPUT.has(command.type)) return state;
  // While a week is closing (asking the director or showing the week's news), only closing it does anything.
  if (state.weekClosing && INPUT.has(command.type)) return state;
  // In a conversation, only its panel is played: the rest waits until the player leaves it.
  if ((state.talking !== undefined || state.chat !== undefined) && INPUT.has(command.type)) return state;
  if (state.lying && (command.type === 'walk' || command.type === 'walkToward' || command.type === 'activate')) {
    return whileLying(content, state, command, events);
  }
  switch (command.type) {
    case 'walk': {
      // To the nearest point of the floor that nothing stands on (or that the player stands in).
      // In the room's walk space (domain/walkspace.ts), where the floor is as the camera sees it.
      const { floor, space } = walkingIn(content, state.room);
      const around = obstacles(content, state).filter((o) => !insideObstacle(space.to(state.at), o));
      const target = space.from(nearestFree(space.to(command.to), floor, around));
      return walkTo(select(state, null, events), target, null, events, command.run);
    }
    case 'walkToward':
      return walkToward(content, state, command.toward, events, command.run);
    case 'activate': {
      const hotspot = presentHotspot(content, state, command.hotspot);
      if (!hotspot) return state;
      const item = state.selected;
      if (item === null && ((command.run && isFastExit(content, state, hotspot)) || isClose(content, state, hotspot))) {
        const cleared = hush(select(state, null, events), events);
        return interact(content, { ...cleared, walk: null }, hotspot, null, events);
      }
      const moving =
        'entity' in hotspot.target &&
        (Boolean(hotspot.target.patrol) ||
          Boolean(hotspot.target.serves) ||
          isFollowing(content, state, hotspot.id) ||
          isVisitingHotspot(roomOf(content, state.room), hotspot));
      const isCharacter = 'entity' in hotspot.target && Boolean(content.characters[hotspot.target.entity]);
      let to: FloorPoint;
      if (isCharacter && !sitsPlayerFirst(content, state, hotspot, item)) {
        to = talkingSpot(content, state, hotspot, moving ? command.near : undefined, command.bystanders);
      } else if (command.near !== undefined) {
        const { floor, space } = walkingIn(content, state.room);
        const around = obstacles(content, state).filter((o) => !insideObstacle(space.to(state.at), o));
        to = clearOfCharacters(content, state, space.from(nearestFree(space.to(command.near), floor, around)));
      } else {
        to = clearOfCharacters(content, state, hotspot.walkTo);
      }
      // Small on a map, the player runs to a pin.
      const run = command.run || (item === null && isPin(hotspot));
      return walkTo(select(state, null, events), to, { hotspot: hotspot.id, item }, events, run || undefined);
    }
    case 'select':
      return select(state, command.item, events);
    case 'combine':
      return combine(content, state, command.item, command.on, events);
    case 'useItem':
      return useItem(content, state, command.item, events);
    case 'begin': {
      if (command.talk !== undefined) return runEffects(content, state, [{ talk: command.talk }], null, events);
      // A new game: the act's onStart first (schema 1.35), then the room's cutscene, chosen now.
      const opening = command.opening ? (actOf(content, state.act).onStart ?? []) : [];
      const reaction = beginning(content, state, command.reaction);
      const effects = [...paced(opening), ...paced(reaction?.effects ?? [])];
      return effects.length > 0 ? runEffects(content, state, effects, null, events) : state;
    }
    case 'enterWorld':
      return enterWorld(content, state, command.world, events);
    case 'openWorldMap':
      return openWorldMap(content, state, events);
    case 'tick':
      return tick(content, state, command.dtMs, events, command.others);
    case 'visit':
      return visit(content, state, command.hotspot, command.here, events);
    case 'devItem':
      return devItem(content, state, command.item, command.carried, events);
    case 'devPlace':
      return devPlace(content, state, command.room, command.hotspot, command.shown, events);
    case 'devGoal':
      return devGoal(content, state, command.goal, command.reached, events);
    case 'devBand':
      return devBand(content, state, command.character, command.instrument, events);
    case 'devStat':
      return devStat(content, state, command.stat, command.value, events);
    case 'think':
      return think(content, state, command.n, events);
    case 'call':
      return call(content, state, command.call, command.n, events);
    case 'overhear':
      return overhear(content, state, command.chatter, command.line, events);
    case 'skip': {
      // A spoken prompt's line is up until it is answered: "." doesn't end it.
      if (state.prompting?.spoken) return state;
      // In a cutscene, the wait under way ends now, and the cutscene goes on: one that holds a
      // line up, or one that waits for something to play out (a walk, a door, a fade, a title
      // card, a pause), which the renderer then finishes at once (`hurried`).
      if (!state.cue || state.cue.line) {
        events.push({ type: 'skipped' });
        return state.cue ? countDown(content, state, state.cue, state.cue.ms, events) : state;
      }
      events.push({ type: 'skipped', hurried: true });
      // The cat's own walk in a cutscene (a `move` of the player): he is there now.
      const hurried = state.walk ? finishWalk(content, state, state.walk, { ...state.walk.target }, events) : state;
      return hurried.cue ? countDown(content, hurried, hurried.cue, hurried.cue.ms, events) : hurried;
    }
    case 'trigger': {
      // Only the character being talked to, with a trigger or deal of its own that may fire now: the model is never taken on trust.
      // Not while a cutscene's wait runs, such as a goal's `onReach` a trigger set off: it may yet take the player away.
      if (state.talking !== command.character || state.cue || state.namingBand) return state;
      if (command.trigger.startsWith(DEAL_REVEAL_PREFIX)) {
        const dealId = command.trigger.slice(DEAL_REVEAL_PREFIX.length);
        const deal = dealsOf(content, command.character).find((d) => d.id === dealId);
        if (!deal || dealState(content, state, command.character, deal) !== 'unrevealed') return state;
        return revealDeal(content, state, command.character, deal, false, events);
      }
      if (command.trigger.startsWith(DEAL_GIVE_PREFIX)) {
        const dealId = command.trigger.slice(DEAL_GIVE_PREFIX.length);
        const deal = dealsOf(content, command.character).find((d) => d.id === dealId);
        if (!deal || dealState(content, state, command.character, deal) !== 'ready' || !dealCanGive(deal)) return state;
        if (deal.choose?.from === 'plays') {
          if (command.choice === undefined || !playsOf(content, command.character, command.choice)) return state;
        }
        return giveDeal(content, state, command.character, deal, false, events, command.choice);
      }
      const trigger = triggerOf(content, state, command.character, command.trigger);
      return trigger ? fire(content, state, command.character, trigger, false, events, [], state) : state;
    }
    case 'gifts': {
      if (state.talking !== command.character) return state;
      // The question can be asked again another day: an item had once isn't handed over twice.
      const { carried, pickedUp } = state.inventory;
      const gives = command.gives.filter((gift) => !('give' in gift) || !(carried.includes(gift.give) || pickedUp.includes(gift.give)));
      if (gives.length === 0) return state;
      const items = gives.flatMap((gift) => ('give' in gift ? [gift.give] : []));
      const had = { ...state, inventory: { carried, pickedUp: [...pickedUp, ...items] } };
      return runEffects(content, talkedTo(content, had, command.character), gives, null, events, 0, 0, state);
    }
    case 'show':
      return show(content, state, command.character, command.item, events);
    case 'offer':
      return offer(content, state, command, events);
    case 'recruit': {
      // Online Musicians' Hangout: recruit a free musician via their ready join deal, running all
      // `gives.effects` (`join`, `changeStat`, `endDay`, etc.) identically to the story rules.
      if (state.cue || state.namingBand || state.talking !== undefined || state.chat !== undefined) return state;
      const char = Object.hasOwn(content.characters, command.character) ? content.characters[command.character] : undefined;
      if (!char?.plays?.length || state.band.some((m) => m.character === command.character)) return state;
      const deal = dealsOf(content, command.character).find((d) => d.id === command.deal);
      if (!deal || !isJoinDeal(deal) || dealState(content, state, command.character, deal) !== 'ready') return state;
      if (deal.choose?.from === 'plays') {
        if (command.choice === undefined || !playsOf(content, command.character, command.choice)) return state;
      }
      return giveDeal(content, state, command.character, deal, true, events, command.choice);
    }
    case 'askHint':
      return askHint(content, state, command.character, command.target, events);
    case 'choose':
      return choose(content, state, command.option, events);
    case 'fallback':
      return fallBack(content, state, command.character, events);
    case 'leave': {
      // What waited for the conversation's improvisation runs once the player leaves it. A
      // cutscene still running (its goal's, say) fades the view back in itself as it ends.
      const after = state.improv?.after ?? state.afterTalk ?? [];
      const ended = endTalk(state);
      const goodbye = command.line?.trim();
      if (goodbye) events.push({ type: 'said', line: goodbye, by: 'player' });
      const left: GameState = goodbye ? { ...ended, saying: { line: goodbye, by: 'player' } } : ended;
      if (after.length > 0) return runEffects(content, left, after, null, events);
      return left.cue ? left : fadeIn(left, events);
    }
    case 'songPick':
      return pickMemory(content, state, command.memory, events);
    case 'songComposed':
      return composed(content, state, command.lines, command.score, command.reason, events);
    case 'closeBoard': {
      if (!state.board) return state;
      const { board, ...rest } = state;
      const ranking = Object.hasOwn(content.rankings, board.ranking) ? content.rankings[board.ranking] : undefined;
      const seenPlaces = ranking
        ? Object.fromEntries(rankOf(content, rest, ranking).map(({ entry, place }) => [entry.id, place]))
        : undefined;
      const next: GameState = seenPlaces
        ? { ...rest, lastPlaces: { ...rest.lastPlaces, [board.ranking]: seenPlaces } }
        : rest;
      events.push({ type: 'boardClosed', ranking: board.ranking });
      const on = hotspotHere(content, state, board.hotspot);
      return runEffects(content, next, board.effects, on, events);
    }
    case 'weekDirected': {
      if (state.weekClosing?.status !== 'asking' || state.weekClosing.week !== command.week) return state;
      const { after, week } = state.weekClosing;
      return finalizeWeekClose(content, state, week, command.proposal, after, events);
    }
    case 'dismissWeekResults': {
      if (state.weekClosing?.status !== 'showing') return state;
      const { week, after } = state.weekClosing;
      const { weekClosing: _, ...rest } = state;
      const weekResults = (rest.weekResults ?? []).map((r) => (r.week === week ? { ...r, seen: true } : r));
      const next: GameState = { ...rest, weekResults };
      events.push({ type: 'weekResultsDismissed', week }, { type: 'saved' });
      return after.length > 0 ? runEffects(content, next, after, null, events) : next;
    }
    case 'openBandName': {
      events.push({ type: 'bandNamePrompted' });
      return { ...state, walk: null, namingBand: { effects: [], hotspot: null } };
    }
    case 'setBandName': {
      if (!state.namingBand) return state;
      const check = checkNewBandName(command.name);
      if (!check.ok) return state;
      const { namingBand, ...rest } = state;
      const named: GameState = { ...rest, bandName: check.name };
      events.push({ type: 'bandNamed', name: check.name });
      const on = hotspotHere(content, state, namingBand.hotspot);
      if (namingBand.effects.length > 0) {
        return runEffects(content, named, namingBand.effects, on, events, 0, 0, state);
      }
      return settle(content, state, named, events, roomOf(content, state.room));
    }
    case 'heard':
      // Its line is heard after the step, with every other line of this command (`naming`).
      return state;
    case 'cancelBandName': {
      if (!state.namingBand) return state;
      const { namingBand, ...rest } = state;
      events.push({ type: 'bandNameCancelled' });
      const on = hotspotHere(content, state, namingBand.hotspot);
      return namingBand.effects.length > 0 ? runEffects(content, rest, namingBand.effects, on, events) : rest;
    }
    case 'openBandLineup': {
      events.push({ type: 'bandLineupOpened' });
      return { ...state, walk: null, arrangingBand: true };
    }
    case 'closeBandLineup': {
      if (!state.arrangingBand) return state;
      const { arrangingBand: _, ...rest } = state;
      events.push({ type: 'bandLineupClosed' });
      return rest;
    }
    case 'openArticle': {
      events.push({ type: 'articleShown' });
      return { ...state, walk: null, article: { effects: [], hotspot: null } };
    }
    case 'closeArticle': {
      if (!state.article) return state;
      const { article, ...rest } = state;
      events.push({ type: 'articleClosed' });
      const on = hotspotHere(content, state, article.hotspot);
      return article.effects.length > 0 ? runEffects(content, rest, article.effects, on, events) : rest;
    }
    case 'openComplaintsBoard': {
      events.push({ type: 'complaintsBoardShown' });
      return { ...state, walk: null, complaintsBoard: { effects: [], hotspot: null } };
    }
    case 'closeComplaintsBoard': {
      if (!state.complaintsBoard) return state;
      const { complaintsBoard, ...rest } = state;
      events.push({ type: 'complaintsBoardClosed', solved: false });
      const on = hotspotHere(content, state, complaintsBoard.hotspot);
      return complaintsBoard.effects.length > 0 ? runEffects(content, rest, complaintsBoard.effects, on, events) : rest;
    }
    case 'solveComplaintsBoard': {
      if (!state.complaintsBoard) return state;
      if (!evaluateComplaintVerse(command.slots).solved) return state;
      const { complaintsBoard, ...rest } = state;
      events.push({ type: 'complaintsBoardSolved' });
      events.push({ type: 'complaintsBoardClosed', solved: true });
      const on = hotspotHere(content, state, complaintsBoard.hotspot);
      const payoff: Effect[] = [
        { set: 'pinned-flat-2', to: true },
        { set: 'pinned-flat-3', to: true },
        { set: 'pinned-flat-5', to: true },
        { set: 'verse-right', to: true },
        { set: 'complaints-sung', to: true },
        ...(content.stats.some((s) => s.id === 'lyrics')
          ? [{ changeStat: 'lyrics' as StatId, by: COMPLAINTS_LYRICS_REWARD }]
          : []),
        { perform: 'sing' },
        ...paced(COMPLAINTS_SOLVED_LINES.map((say): Effect => ({ say }))),
        { perform: null },
        { gesture: 'smug' },
        ...complaintsBoard.effects,
      ];
      return runEffects(content, rest, payoff, on, events);
    }
    case 'lookoutAlert': {
      if (!state.lookout || state.lookout.phase !== 'watching') return state;
      const lookout = triggerLookoutAlert(state.lookout);
      events.push({ type: 'sounded', sound: 'sfx/buzzer' });
      events.push({ type: 'lookoutAlerted', outcome: lookout.outcome as 'success' | 'too-early' });
      return { ...state, lookout };
    }
    case 'closeLookout': {
      if (!state.lookout) return state;
      const { lookout, ...rest } = state;
      events.push({ type: 'lookoutClosed', outcome: 'cancelled' });
      const on = hotspotHere(content, state, lookout.hotspot);
      return lookout.effects.length > 0 ? runEffects(content, rest, lookout.effects, on, events) : rest;
    }
    case 'moveBandMember': {
      const moved = moveStageMember(state.band, state.bandPositions, command.member, command.slot);
      if (!moved) return state;
      const next: GameState = { ...state, bandPositions: moved.positions };
      events.push({
        type: 'bandPositionChanged',
        member: command.member,
        slot: command.slot,
        ...(moved.swapped !== undefined && { swapped: moved.swapped }),
      });
      return settle(content, state, next, events, roomOf(content, state.room));
    }
    case 'assignBandInstrument': {
      const member = state.band.find((m) => m.character === command.character);
      if (!member || member.instrument === command.instrument) return state;
      const check = canPlayInstrument(content, state, command.character, command.instrument);
      if (!check.ok) {
        events.push({
          type: 'bandInstrumentRejected',
          character: command.character,
          instrument: command.instrument,
          reason: check.reason,
        });
        return state;
      }
      const next = join(content, state, command.character, command.instrument, events);
      return settle(content, state, next, events, roomOf(content, state.room));
    }
    case 'swapBandInstruments': {
      if (command.a === command.b) return state;
      const memberA = state.band.find((m) => m.character === command.a);
      const memberB = state.band.find((m) => m.character === command.b);
      if (!memberA || !memberB || memberA.instrument === memberB.instrument) return state;
      const checkA = canPlayInstrument(content, state, memberA.character, memberB.instrument);
      if (!checkA.ok) {
        events.push({
          type: 'bandInstrumentRejected',
          character: memberA.character,
          instrument: memberB.instrument,
          reason: checkA.reason,
        });
        return state;
      }
      const checkB = canPlayInstrument(content, state, memberB.character, memberA.instrument);
      if (!checkB.ok) {
        events.push({
          type: 'bandInstrumentRejected',
          character: memberB.character,
          instrument: memberA.instrument,
          reason: checkB.reason,
        });
        return state;
      }
      let next = join(content, state, memberA.character, memberB.instrument, events);
      next = join(content, next, memberB.character, memberA.instrument, events);
      return settle(content, state, next, events, roomOf(content, state.room));
    }
    case 'answer': {
      const prompting = state.prompting;
      const picked = prompting?.options[command.option];
      if (!prompting || !picked) return state;
      const { prompting: _, ...answered } = state;
      // A spoken prompt's line is over now, for everything that follows the lines said.
      const rest = prompting.spoken ? hush(answered, events) : answered;
      events.push({ type: 'answered', option: command.option });
      const on = hotspotHere(content, state, prompting.hotspot);
      return runEffects(content, rest, [...exchange(picked.effects), ...prompting.effects], on, events, 0, 0, state);
    }
    case 'tieString':
      return tieString(state, command.a, command.b, events);
    case 'tellStory':
      return tellStory(content, state, events);
    case 'storyTold':
      return storyTold(state, command.lines, events);
    case 'retryStrings': {
      // A wrong story told, every string snaps off, right ones too (Alex 2026-12-29): keeping the
      // right ones up would tell the player which they were.
      const board = state.connecting;
      if (!board?.cards || board.solved || !board.telling?.lines) return state;
      for (const [a, b] of board.strung ?? []) events.push({ type: 'stringSnapped', a, b });
      const { telling: _told, ...rest } = board;
      return { ...state, connecting: { ...rest, strung: [] } };
    }
    case 'closeStrings': {
      if (!state.connecting) return state;
      const { connecting, ...rest } = state;
      const key = stringsKey(state.room, [...connecting.pins, ...(connecting.missing ?? [])]);
      let savedStrings = rest.savedStrings;
      // Left on a wrong story, its strings are gone as if the player had tried again.
      const toldWrong = connecting.telling?.lines !== undefined && !connecting.solved;
      if (connecting.cards && !connecting.solved && !toldWrong && (connecting.strung?.length ?? 0) > 0) {
        savedStrings = { ...savedStrings, [key]: connecting.strung! };
      } else if (savedStrings && Object.hasOwn(savedStrings, key)) {
        const nextSaved = { ...savedStrings };
        delete nextSaved[key];
        savedStrings = Object.keys(nextSaved).length > 0 ? nextSaved : undefined;
      }
      const cleaned: GameState = savedStrings ? { ...rest, savedStrings } : (({ savedStrings: _, ...s }) => s)(rest);
      events.push({ type: 'stringsClosed', solved: connecting.solved === true });
      if (savedStrings !== state.savedStrings) events.push({ type: 'saved' });
      const on = hotspotHere(content, state, connecting.hotspot);
      const after = [...(connecting.solved ? connecting.onSolved : []), ...connecting.effects];
      return after.length > 0 ? runEffects(content, cleaned, after, on, events) : cleaned;
    }
    default:
      return command satisfies never;
  }
}

/**
 * Where a board's strings are saved: by its room and photos, found or not, so a cutscene that
 * opens the same board as a click on it finds the strings already there.
 */
function stringsKey(room: string, pins: readonly { id: string }[]): string {
  return `${room}/${pins.map((pin) => pin.id).sort().join(',')}`;
}

/**
 * String tied between pins `a` and `b` on the open string board (schema 1.66): a link not yet
 * tied stays, and the board is solved once every link is; any other pair snaps. Once solved, or
 * with a pin the board lacks or a pin to itself, nothing happens.
 */
function tieString(state: GameState, a: string, b: string, events: GameEvent[]): GameState {
  const board = state.connecting;
  if (!board || board.solved || a === b) return state;
  const known = (id: string) => board.pins.some((p) => p.id === id) || (board.cards?.some((c) => c.id === id) ?? false);
  if (!known(a) || !known(b)) return state;
  if (board.cards) return tieToCard(state, board, a, b, events);
  if (board.check === 'end') return tieUnchecked(state, board, a, b, events);
  const link = board.links.findIndex(([x, y]) => (x === a && y === b) || (x === b && y === a));
  if (link === -1 || board.tied.includes(link)) {
    if (link === -1) events.push({ type: 'stringSnapped', a, b });
    return state;
  }
  const tied = [...board.tied, link];
  events.push({ type: 'stringTied', a, b });
  if (tied.length < board.links.length) return { ...state, connecting: { ...board, tied } };
  events.push({ type: 'stringsSolved' });
  return { ...state, connecting: { ...board, tied, solved: true } };
}

/**
 * String tied on a deduction board (schema 1.74): from one photo to another, in either order; the
 * cards are the conclusions, hidden until the story is told right, so a string never runs to one.
 * Tying a pair already strung takes its string off. A photo may take strings to several others, so
 * the strings tie the photos into groups. Nothing is judged until the player asks for the story.
 */
function tieToCard(
  state: GameState,
  board: NonNullable<GameState['connecting']>,
  a: string,
  b: string,
  events: GameEvent[],
): GameState {
  if (board.telling && !board.telling.lines) return state;
  const isPhoto = (id: string) => board.pins.some((p) => p.id === id);
  if (!isPhoto(a) || !isPhoto(b)) return state;
  const same = ([x, y]: [string, string]) => (x === a && y === b) || (x === b && y === a);
  const { telling: _told, ...rest } = board;
  const strung = board.strung ?? [];
  if (strung.some(same)) {
    events.push({ type: 'stringUntied', a, b });
    return { ...state, connecting: { ...rest, strung: strung.filter((pair) => !same(pair)) } };
  }
  // Two photos that prove the same card: a right pair, which the teller answers (schema 1.81).
  const cardOf = (pin: string) => board.links.find(([photo]) => photo === pin)?.[1];
  const proves = cardOf(a);
  // A card with a photo still missing (schema 1.95) stays unanswered: its line speaks of them all.
  const gap = board.missing?.some((pin) => cardOf(pin.id) === proves);
  events.push({ type: 'stringTied', a, b, ...(proves !== undefined && proves === cardOf(b) && !gap && { proves }) });
  return { ...state, connecting: { ...rest, strung: [...strung, [a, b]] } };
}

/** The groups a deduction board's strings tie its photos into, each in the board's order. */
function photoGroups(pins: readonly { id: string }[], strung: readonly [string, string][]): string[][] {
  const group = new Map(pins.map((pin) => [pin.id, pin.id]));
  const root = (id: string): string => (group.get(id) === id ? id : root(group.get(id)!));
  for (const [a, b] of strung) group.set(root(a), root(b));
  const groups = new Map<string, string[]>();
  for (const pin of pins) groups.set(root(pin.id), [...(groups.get(root(pin.id)) ?? []), pin.id]);
  return [...groups.values()];
}

/**
 * The player asks a deduction board for its story (schema 1.74): once every photo is strung, and
 * not while one is being told, it is asked for (`storyRequested`). It is right when each group of
 * photos the strings make is all the photos of one card; only then are the cards' words sent.
 */
function tellStory(content: Content, state: GameState, events: GameEvent[]): GameState {
  const board = state.connecting;
  if (!board?.cards || !board.story || board.solved || (board.telling && !board.telling.lines)) return state;
  // A photo still missing (schema 1.95): there is no story to tell yet.
  if ((board.missing?.length ?? 0) > 0) return state;
  const strung = board.strung ?? [];
  if (!board.pins.every((pin) => strung.some((pair) => pair.includes(pin.id)))) return state;
  const photosOf = (card: string) => board.links.flatMap(([x, y]) => (x === card ? [y] : y === card ? [x] : []));
  const groups = photoGroups(board.pins, strung);
  const cardOf = (group: string[]) =>
    board.cards!.find((card) => {
      const photos = photosOf(card.id);
      return photos.length === group.length && group.every((photo) => photos.includes(photo));
    });
  const right = groups.every((group) => cardOf(group) !== undefined);
  const name = (id: string) => board.pins.find((pin) => pin.id === id)?.name ?? id;
  const asked = groups.map((group) => ({
    photos: group.map(name),
    ...(right && { conclusion: cardOf(group)!.text }),
  }));
  const by = (Object.hasOwn(content.characters, board.story.by) && content.characters[board.story.by]!.name) || board.story.by;
  events.push({ type: 'storyRequested', by, groups: asked, right });
  return { ...state, connecting: { ...board, telling: { right, by } } };
}

/**
 * The deduction board's story comes back (schema 1.74): the AI's lines, or the board's own. Told
 * right, the board is solved; told wrong, its strings stay while it is told, and every one comes off as
 * the player tries again (`retryStrings`) or leaves.
 */
function storyTold(state: GameState, told: string[] | null, events: GameEvent[]): GameState {
  const board = state.connecting;
  if (!board?.story || !board.telling || board.telling.lines) return state;
  const { right, by } = board.telling;
  const lines = told && told.length > 0 ? told : right ? board.story.right : board.story.wrong;
  events.push({ type: 'storyTold', by, lines, right });
  if (!right) return { ...state, connecting: { ...board, telling: { right, by, lines } } };
  events.push({ type: 'stringsSolved' });
  return { ...state, connecting: { ...board, telling: { right, by, lines }, solved: true } };
}

/**
 * String tied on a `check: "end"` board (schema 1.69): it stays, right or wrong, and a pin already
 * strung gives up its old string. Once there are as many strings as links they are judged: all
 * links, the board is solved; otherwise every string snaps, and the player starts again.
 */
function tieUnchecked(
  state: GameState,
  board: NonNullable<GameState['connecting']>,
  a: string,
  b: string,
  events: GameEvent[],
): GameState {
  const strung: [string, string][] = [];
  for (const pair of board.strung ?? []) {
    if (pair.includes(a) || pair.includes(b)) events.push({ type: 'stringUntied', a: pair[0], b: pair[1] });
    else strung.push(pair);
  }
  strung.push([a, b]);
  events.push({ type: 'stringTied', a, b });
  // A patch bay (schema 1.79) is judged once every lead is in, however many links it has.
  const due = board.look === 'cables' ? board.pins.filter((pin) => !pin.socket).length : board.links.length;
  if (strung.length < due) return { ...state, connecting: { ...board, strung } };
  const linkOf = ([x, y]: [string, string]) => board.links.findIndex(([p, q]) => (p === x && q === y) || (p === y && q === x));
  const tied = strung.map(linkOf);
  if (tied.every((link) => link !== -1) && new Set(tied).size === board.links.length) {
    events.push({ type: 'stringsSolved' });
    return { ...state, connecting: { ...board, strung, tied, solved: true } };
  }
  for (const [x, y] of strung) events.push({ type: 'stringSnapped', a: x, b: y });
  return { ...state, connecting: { ...board, strung: [] } };
}

/** A character that comes and goes leaves the room or comes into it: its hotspot is hidden or shown. */
function visit(content: Content, state: GameState, id: string, here: boolean, events: GameEvent[]): GameState {
  const room = roomOf(content, state.room);
  const hotspot = room.hotspots.find((h) => h.id === id);
  if (!hotspot || !isVisitingHotspot(room, hotspot)) return state;
  const away = state.away ?? [];
  if (away.includes(id) !== here) return state;
  const was = isPresent(content, state, hotspot);
  const rest = away.filter((h) => h !== id);
  const { away: _, ...without } = state;
  const next = here ? (rest.length > 0 ? { ...without, away: rest } : without) : { ...state, away: [...away, id] };
  const is = isPresent(content, next, hotspot);
  if (was !== is) events.push({ type: is ? 'hotspotShown' : 'hotspotHidden', hotspot: id });
  return next;
}

/** Dev mode: the item is carried, or not, as the dev panel says; a save follows. */
function devItem(content: Content, state: GameState, item: string, carried: boolean, events: GameEvent[]): GameState {
  if (!Object.hasOwn(content.items, item)) return state;
  const has = state.inventory.carried.includes(item);
  if (has === carried) return state;
  // Put away, an item worn comes off.
  const off = carried ? state : takeOff(state, item, events);
  const inventory = {
    ...off.inventory,
    carried: carried ? [...off.inventory.carried, item] : off.inventory.carried.filter((i) => i !== item),
  };
  events.push({ type: carried ? 'itemAdded' : 'itemRemoved', item });
  const next = { ...off, inventory };
  const unselected = !carried && state.selected === item ? select(next, null, events) : next;
  events.push({ type: 'saved' });
  return unselected;
}

/**
 * Dev mode: a place on the map is shown, its `presentWhen` met as a draft's start meets a
 * cutscene's conditions (flags set, rooms visited...), or hidden, the first of them that holds
 * made not to; a save follows.
 */
function devPlace(content: Content, state: GameState, room: string, id: string, shown: boolean, events: GameEvent[]): GameState {
  const hotspot = Object.hasOwn(content.rooms, room) ? content.rooms[room]!.hotspots.find((h) => h.id === id) : undefined;
  const when = hotspot?.presentWhen;
  if (!hotspot || !when || isPresent(content, state, hotspot) === shown) return state;
  const holding = when.find((c) => allHold(content, state, [c]));
  const next = shown ? meeting(content, state, when) : holding ? meeting(content, state, [{ not: holding }]) : state;
  return settle(content, state, next, events, roomOf(content, state.room));
}

/**
 * Dev mode: a goal of the act being played is reached, as a `reachGoal` effect reaches it (what it
 * opens, its `onReach`, the next act), or no longer reached, with the goals above it that it
 * completed; a save follows.
 */
function devGoal(content: Content, state: GameState, goal: string, reached: boolean, events: GameEvent[]): GameState {
  const placed = placedGoal(content, state, goal);
  if (!placed || state.goals.includes(goal) === reached) return state;
  if (reached) return runEffects(content, state, [{ reachGoal: goal as GoalId }], null, events);
  const undone = new Set([goal, ...placed.above.map((g) => g.id)]);
  const next = { ...state, goals: state.goals.filter((g) => !undone.has(g)) };
  events.push({ type: 'goalUnreached', goal });
  return settle(content, state, next, events, roomOf(content, state.room));
}

/**
 * Dev mode: the character joins the band on the instrument (or changes to it), as a `join` would,
 * or leaves it (`instrument` null), as a `leave` would; a save follows.
 */
function devBand(content: Content, state: GameState, character: string, instrument: string | null, events: GameEvent[]): GameState {
  if (!Object.hasOwn(content.characters, character)) return state;
  const member = state.band.find((m) => m.character === character);
  if (instrument === null ? !member : member?.instrument === instrument || !playsOf(content, character, instrument)) return state;
  const next = instrument === null ? leaveBand(content, state, character, events) : join(content, state, character, instrument, events);
  return settle(content, state, next, events, roomOf(content, state.room));
}

/**
 * Dev mode: a stat of its own set to `value`, as a `changeStat` by the difference would; a stat
 * that adds others up, or the band's size, is not set by hand. A save follows.
 */
function devStat(content: Content, state: GameState, stat: string, value: number, events: GameEvent[]): GameState {
  const own = content.stats.find((s) => s.id === stat);
  if (!own || own.sumOf || (stat === MUSICIANS_STAT && hasMusiciansStat(content)) || !Number.isFinite(value)) return state;
  const by = Math.round(value) - statValue(content, state, stat);
  if (by === 0) return state;
  return settle(content, state, changeStat(content, state, stat, by, events), events, roomOf(content, state.room));
}

function tick(
  content: Content,
  state: GameState,
  dtMs: number,
  events: GameEvent[],
  others?: readonly OtherWalker[],
): GameState {
  if (state.lookout) {
    const stepped = stepLookout(state.lookout, dtMs);
    if (stepped.sound) events.push({ type: 'sounded', sound: stepped.sound });
    if (!stepped.finished) {
      return { ...state, lookout: stepped.lookout };
    }
    const { lookout, ...rest } = state;
    events.push({ type: 'lookoutClosed', outcome: stepped.finished });
    const on = hotspotHere(content, rest, lookout.hotspot);
    const payoff: Effect[] =
      stepped.finished === 'success'
        ? [
            { wait: 250 },
            { move: 'baa-nksy-act2', from: { x: 0.9, y: -2.25 }, to: { x: 0.9, y: -2.25 } },
            { expression: 'neutral', by: 'baa-nksy' as CharacterId },
            { face: 'player', by: 'baa-nksy' as CharacterId },
            ...paced([
              { say: "Right under his roots. Best lookout I've had all year. Hold still.", by: 'baa-nksy' as CharacterId },
            ]),
            { zoom: 'mural' as HotspotId },
            { move: 'baa-nksy-act2', to: { x: 1.15, y: -2.5 } },
            { hold: 'spray-can' as ObjectId, by: 'baa-nksy' as CharacterId },
            { sound: 'sfx/spray' },
            { gesture: 'point', by: 'baa-nksy' as CharacterId },
            { smoke: ['mural' as HotspotId, 'baa-nksy-act2' as HotspotId], ms: 2400 },
            { set: 'portrait-painted', to: true },
            { set: 'baanksy-mural', to: true },
            ...(content.stats.some((s) => s.id === 'looks')
              ? [{ changeStat: 'looks' as StatId, by: 250 }]
              : []),
            { wait: 1800 },
            { zoom: 'mural-paws' as HotspotId },
            ...paced([
              { say: "That's me. He even got my whiskers right." },
              { say: "Six feet tall on a brick wall — now that's a big image." },
            ]),
            { zoomOut: true },
            ...lookout.effects,
          ]
        : stepped.finished === 'too-early'
          ? [
              { wait: 250 },
              { set: 'baanksy-tried', to: true },
              { face: 'player', by: 'baa-nksy' as CharacterId },
              ...paced([
                {
                  say: "False alarm! He was streets away. Wait till he's actually coming down our street next time.",
                  by: 'baa-nksy' as CharacterId,
                },
              ]),
            ]
          : [
              { wait: 250 },
              { set: 'baanksy-tried', to: true },
              { face: 'player', by: 'baa-nksy' as CharacterId },
              ...paced([
                { say: 'Too late — he walked straight in on Baa-nksy.' },
                {
                  say: "Lucky I'm quick on my hooves. Tip me off before he steps in the alley next time.",
                  by: 'baa-nksy' as CharacterId,
                },
              ]),
            ];
    return runEffects(content, rest, payoff, on, events);
  }
  const cued = state.cue ? countDown(content, state, state.cue, dtMs, events) : state;
  const walked = cued.walk ? walkOn(content, cued, cued.walk, dtMs, events, others) : cued;
  if (
    dtMs <= 0 ||
    !Number.isFinite(dtMs) ||
    walked.room !== state.room ||
    isTownClockPaused(state) ||
    isTownClockPaused(walked)
  ) {
    return walked;
  }
  return routineComings(content, walked, stepTownClock(walked, dtMs), events);
}

/**
 * As the town clock moves on, the routine characters of the room come in or go out (#685): their
 * hotspots shown or hidden (and, with a door, walked through it by the app).
 */
function routineComings(content: Content, before: GameState, after: GameState, events: GameEvent[]): GameState {
  if (after.townMinute === before.townMinute || !content.routines) return after;
  const room = Object.hasOwn(content.rooms, after.room) ? content.rooms[after.room]! : undefined;
  for (const h of room?.hotspots ?? []) {
    if (h.routine === undefined) continue;
    const was = isPresent(content, before, h);
    const is = isPresent(content, after, h);
    if (was !== is) events.push({ type: is ? 'hotspotShown' : 'hotspotHidden', hotspot: h.id });
  }
  return after;
}

/** Advance the town clock by `dtMs`, accumulating sub-minute remainders without floating-point drift. */
function stepTownClock(state: GameState, dtMs: number): GameState {
  const { townMinute, townClockMs } = advanceTownClock(state.townMinute, state.townClockMs ?? 0, dtMs);
  if (townMinute === state.townMinute && townClockMs === (state.townClockMs ?? 0)) return state;
  if (townClockMs > 0) return { ...state, townMinute, townClockMs };
  const { townClockMs: _, ...rest } = state;
  return { ...rest, townMinute };
}

/** Apply the +5 min travel bump on room travel, or keep morning when waking from `startDay`/`endDay` sleep. */
function travelTownClock(state: GameState, movedRoom: boolean): GameState {
  if (state.waking) {
    const { waking: _, townClockMs: __, ...rest } = state;
    return { ...rest, townMinute: TOWN_MORNING_MINUTE };
  }
  if (!movedRoom) return state;
  const next = Math.min(TOWN_MAX_MINUTE, clampTownMinute(state.townMinute) + TOWN_TRAVEL_MINUTES);
  const { townClockMs: _, ...rest } = state;
  return { ...rest, townMinute: next };
}

/** A cutscene's effects, each line followed by a wait while it is up, so no click can hush the rest. */
/**
 * A click's effects: with two lines or more (a title card counts, as an online post's message) they
 * are an exchange, a cutscene paced like a room's, each line held while it is up, so the player's
 * clicks wait and a line before a message is read before it (a single line may be clicked away).
 */
function exchange(effects: readonly Effect[]): readonly Effect[] {
  return effects.filter((effect) => 'say' in effect || 'caption' in effect).length > 1 ? paced(effects) : effects;
}

function paced(effects: readonly Effect[]): Effect[] {
  return effects.flatMap((effect): Effect[] => ('say' in effect ? [effect, { wait: speechMs(effect.say) }] : [effect]));
}

/**
 * How long to hold up the line said just before a goal's `onReach`, when that has lines of its own
 * and nothing holds it up already (else the goal's first line would cover it at once); null for no wait.
 */
function held(before: readonly Effect[], onReach: readonly Effect[]): number | null {
  if (!onReach.some((e) => 'say' in e)) return null;
  const last = [...before].reverse().find((e) => 'say' in e || 'wait' in e);
  return last !== undefined && 'say' in last ? speechMs(last.say) : null;
}

/**
 * `effects` with the rest of a chat with `character` left out: one of its nodes took
 * the player to another room (the last crow's yes leads down to the Holding Pen), and the chat ended there.
 */
function withoutChat(content: Content, effects: readonly Effect[], character: string): readonly Effect[] {
  return effects.filter(
    (e) => !('converse' in e && e.at !== undefined && e.play === 'chat' && content.conversations[e.converse]?.character === character),
  );
}

/**
 * A conversation's node, from a `converse` (docs/CONVERSATIONS.md): the panel opens with its
 * character, and the effects that play the node come back, ending in the next node's `converse`;
 * or a choice is offered (`choiceOffered`), for the player to pick from. Null for a conversation
 * or node the content doesn't have. `after`: the effects that wait for the conversation to end.
 */
/** Normalizes a spoken or choice line for per-chat duplicate suppression. */
function normalizeChoiceLine(text: string): string {
  return text
    .toLowerCase()
    .replace(/^(?:hi|hey|hello|excuse me)[,.\s!?]+/, '')
    .replace(/[^a-z0-9\s]/g, '')
    .replace(/\s+/g, ' ')
    .trim();
}

/** Key in `state.fired` recording that a `once: true` choice option has already been picked. */
function choiceOnceKey(conversationId: string, nodeId: string, text: string): string {
  return `choice:${conversationId}/${nodeId}/${text}`;
}

/**
 * Choice options shown to the player for a `choice` node: filters by `when` conditions, hides any
 * `once: true` option already picked (`state.fired`), and hides any non-leaving option whose text
 * was already spoken by the player in a leading `{ say, to }` line (e.g. an opening cutscene line
 * repeated in `start`), falling back if all options were hidden by `saidInChat`.
 */
export function offeredChoiceOptions(
  content: Content,
  state: GameState,
  conversationId: string,
  node: Extract<Content['conversations'][string]['nodes'][string], { type: 'choice' }>,
) {
  const allowed = node.options.filter(
    (o) =>
      allHold(content, state, o.when) &&
      !(o.once && state.fired.includes(choiceOnceKey(conversationId, node.id, o.text))),
  );
  const said = state.saidInChat;
  if (!said || said.length === 0) return allowed;
  const seen = new Set(said);
  const filtered = allowed.filter((o) => {
    if (o.next === null) return true;
    const norm = normalizeChoiceLine(withBandName(o.text, state.bandName));
    return !norm || !seen.has(norm);
  });
  return filtered.length > 0 ? filtered : allowed;
}

function converse(
  content: Content,
  state: GameState,
  { converse: id, at, play }: { converse: string; at?: string; play?: PlayMode },
  after: readonly Effect[],
  events: GameEvent[],
):
  | { state: GameState; effects: Effect[] }
  | { state: GameState; choice: string; play: PlayMode }
  | { state: GameState; improv: { conversation: string; node: string } }
  | null {
  const conversation = Object.hasOwn(content.conversations, id) ? content.conversations[id] : undefined;
  const nodeId = at ?? conversation?.entry;
  const node = conversation && nodeId !== undefined && Object.hasOwn(conversation.nodes, nodeId) ? conversation.nodes[nodeId] : undefined;
  if (!conversation || !node) return null;
  // The mode from here on (docs/CONVERSATIONS.md, "Play modes"): the node's own, else the one it was played in.
  const mode: PlayMode = node.play ?? play ?? conversation.play ?? 'chat';
  let next = state;
  const panel = mode === 'chat' || node.type === 'choice';
  if (panel && next.chat !== conversation.character && node.type !== 'improv') {
    // The conversation takes the panel, from an improvised one too (a goal's onReach a trigger
    // set off): that one ends, and the panel turns to this conversation.
    next = endTalk(next);
    // Only dedicated group conversations (with a shared `title`, e.g. "The Three Crows") pull all
    // speakers into the shot and header up front; in a regular 1-on-1 chat, guest speakers join
    // only while they speak.
    let participants: string[] | undefined;
    if (conversation.title !== undefined) {
      const speakers = new Set<string>([conversation.character]);
      for (const n of Object.values(conversation.nodes)) {
        if (n.type === 'line' && n.speaker !== 'player' && Object.hasOwn(content.characters, n.speaker)) {
          speakers.add(n.speaker);
        }
      }
      if (speakers.size > 1) participants = [...speakers];
    }
    events.push({
      type: 'chatStarted',
      character: conversation.character,
      ...(participants && { participants }),
      ...(conversation.title !== undefined && { title: conversation.title }),
    });
    next = talkedTo(content, { ...next, chat: conversation.character }, conversation.character);
  } else if (!panel && node.type !== 'improv' && next.chat === conversation.character) {
    // Back in the room after a choice: the lines go over the speakers again.
    next = endChat(next, events);
  }
  const on = (to: string | null): Effect[] =>
    to === null ? [] : [{ converse: conversation.id, at: to, play: mode }];
  switch (node.type) {
    case 'line': {
      // In the room, the last line is not held: the player has the room back as it is said.
      const held = mode !== 'room' || node.next !== null;
      return {
        state: next,
        effects: [
          {
            say: node.text,
            ...(node.speaker !== 'player' && { by: node.speaker }),
            ...(node.gesture !== undefined && { gesture: node.gesture }),
            ...(node.mood !== undefined && { mood: node.mood }),
          },
          ...(held ? [{ wait: speechMs(node.text) }] : []),
          ...on(node.next),
        ],
      };
    }
    case 'action': {
      // One that closes the chat (`closeChat`) ends it there: going on to a choice, as a character's
      // written chat does after every answer, would open the drawer again with the same options.
      const closes = node.effects.some((e) => 'closeChat' in e);
      const onward = closes && node.next !== null && conversation.nodes[node.next]?.type === 'choice' ? null : node.next;
      return { state: next, effects: [...node.effects, ...on(onward)] };
    }
    case 'branch':
      return { state: next, effects: on(allHold(content, next, node.if) ? node.then : node.else) };
    case 'improv':
      // Its outcomes are the character's triggers while it plays (`triggersOf`); `runEffects` opens
      // the talk, keeping the effects after the conversation in `improv.after`.
      return { state: next, improv: { conversation: conversation.id, node: node.id } };
    case 'choice': {
      const options = offeredChoiceOptions(content, next, conversation.id, node);
      if (options.length === 0) return { state: next, effects: [] };
      // An option that goes nowhere leaves, unless what waits for the conversation talks on.
      const leaves =
        talksTo(content, after) === undefined ? options.flatMap((o, i) => (o.next === null ? [i] : [])) : [];
      events.push({
        type: 'choiceOffered',
        character: conversation.character,
        options: options.map((o) => withBandName(o.text, state.bandName)),
        ...(leaves.length > 0 && { leaves }),
      });
      // An item shown to open the chat has no part in written replies: it isn't kept for the next talk.
      const { showing: _, ...offered } = next;
      return { state: offered, choice: node.id, play: mode };
    }
    default:
      return node satisfies never;
  }
}

/**
 * The player picks an option of the choice offered, numbered as offered: they say it, the
 * conversation goes on to its next node, and the effects that waited for the conversation run once it ends.
 */
function choose(content: Content, state: GameState, option: number, events: GameEvent[]): GameState {
  const choosing = state.choosing;
  if (!choosing || state.cue) return state;
  const conversation = content.conversations[choosing.conversation];
  const node = conversation?.nodes[choosing.node];
  if (!conversation || node?.type !== 'choice') return state;
  const picked = offeredChoiceOptions(content, state, conversation.id, node)[option];
  if (!picked) return state;
  events.push({ type: 'chosen', option });
  const { choosing: _, ...withoutChoosing } = state;
  const onceKey = picked.once ? choiceOnceKey(conversation.id, node.id, picked.text) : null;
  const rest: GameState =
    onceKey && !withoutChoosing.fired.includes(onceKey)
      ? { ...withoutChoosing, fired: [...withoutChoosing.fired, onceKey] }
      : withoutChoosing;
  const on = choosing.hotspot === null ? null : (roomOf(content, state.room).hotspots.find((h) => h.id === choosing.hotspot) ?? null);
  const after: Effect[] = [
    { say: picked.text },
    { wait: speechMs(picked.text) },
    ...(picked.next === null ? [] : [{ converse: conversation.id, at: picked.next, ...(choosing.play !== undefined && { play: choosing.play }) }]),
    ...choosing.effects,
  ];
  return runEffects(content, rest, after, on, events, 0, 0, state);
}

/** A `wait` counting down; once it is over, the rest of its effects run. */
function countDown(
  content: Content,
  state: GameState,
  { ms, effects, hotspot, line }: NonNullable<GameState['cue']>,
  dtMs: number,
  events: GameEvent[],
): GameState {
  if (ms > dtMs) return { ...state, cue: { ms: ms - dtMs, effects, hotspot, ...(line ? { line } : {}) } };
  const on = hotspot === null ? null : (roomOf(content, state.room).hotspots.find((h) => h.id === hotspot) ?? null);
  return runEffects(content, { ...state, cue: null }, effects, on, events);
}

/** What a walk under way keeps of the player running: that he does, where he set off running from, and whether he has run far enough already. */
function runningOn(walk: NonNullable<GameState['walk']>): Pick<NonNullable<GameState['walk']>, 'run' | 'from' | 'ran'> {
  return {
    ...(walk.run && { run: true as const, ...(walk.from && { from: walk.from }) }),
    ...(walk.ran && { ran: true as const }),
  };
}

/** How far the player must have run for `ran` to hold, in metres, straight from where he set off: more than a step or two. */
export const RAN_M = 1;

/** Whether the player has run far enough for `ran` on the way he is on, now that he is at `at`. */
function hasRun(walk: GameState['walk'], at: FloorPoint): boolean {
  if (!walk) return false;
  return walk.ran === true || (walk.run === true && walk.from !== undefined && Math.hypot(at.x - walk.from.x, at.y - walk.from.y) >= RAN_M);
}

/**
 * `state` where the player's own run (`walk`, wherever it was to) ends: `ran` holds, for this
 * command only, when he ran far enough (schema 1.105).
 */
function afterRun(content: Content, state: GameState, walk: NonNullable<GameState['walk']>): GameState {
  return roomOf(content, state.room).units === 'metres' && hasRun(walk, state.at) ? { ...state, ran: state.room } : state;
}

/** Whether a watch that plays once was waiting for the run that has just ended (`ran`, from `before`). */
function runAwaited(content: Content, before: GameState, ran: GameState): boolean {
  return (
    ran !== before &&
    content.watches.some(
      ({ id, when, repeat }) => !repeat && !ran.watched?.includes(id) && !allHold(content, before, when) && allHold(content, ran, when),
    )
  );
}

function finishWalk(
  content: Content,
  state: GameState,
  walk: NonNullable<GameState['walk']>,
  at: FloorPoint,
  events: GameEvent[],
): GameState {
  events.push({ type: 'moved', at }, { type: 'arrived' });
  const arrived = { ...state, at, walk: null };
  const ran = afterRun(content, arrived, walk);
  // What a run sets off comes before what he ran to: he can use that again, and it may be a way out.
  if (!walk.then || runAwaited(content, arrived, ran)) return ran;
  const hotspot = presentHotspot(content, arrived, walk.then.hotspot);
  if (!hotspot) return arrived;
  events.push({ type: 'turned', hotspot: hotspot.id });
  return interact(content, arrived, hotspot, walk.then.item, events);
}

function walkOn(
  content: Content,
  state: GameState,
  walk: NonNullable<GameState['walk']>,
  dtMs: number,
  events: GameEvent[],
  others?: readonly OtherWalker[],
): GameState {
  // Round the floor's dents and what stands on it: straight to each corner of the way in turn, as
  // far as this tick goes. The way is found afresh each tick, round where things stand now.
  // The way is found in the room's walk space; how far a tick goes is measured on its floor, at the
  // player's pace there (m/s in a room in metres, #492). When moving characters are present (#521),
  // steer locally round them while staying on the floor and outside static footprints, never
  // cancelling the walk.
  const { floor, space, units } = walkingIn(content, state.room);
  const ground = units === 'metres' ? space : walkSpace('metres');
  const target = space.to(walk.target);
  const startAt = space.to(state.at);
  let at = startAt;
  const pace = paceIn(units, 'player') * (walk.run ? RUN_SCALE : 1);
  const around = obstacles(content, state);
  const eased = units === 'metres';
  const moving: Neighbor[] = (others ?? [])
    .filter((o) => isMoving(otherVelocity(o)))
    .map((o) => ({ at: space.to(otherAt(o)), velocity: otherVelocity(o), rightOfWay: 'mine' }));
  let remainMs = Math.max(0, dtMs);

  if (moving.length > 0 && !walk.yielded) {
    let left = remainMs;
    let curSpeed = walk.speed ?? 0;
    let velocity: FloorPoint = walk.velocity ?? { x: 0, y: 0 };
    let waited = walk.waited ?? 0;
    let bestDist = walk.bestDist ?? Infinity;
    let detour = walk.detour ? [...walk.detour] : null;
    let yielded = false;
    const maxGuards = Math.ceil(left / MAX_STEER_MS) * 4 + 16;

    for (let guard = 0; left > 1e-6 && guard < maxGuards; guard++) {
      const chunk = Math.min(left, MAX_STEER_MS);
      let path: FloorPoint[];
      if (detour && detour.length > 0) {
        const goal = detour.at(-1)!;
        const blocking = around.filter((o) => !insideObstacle(at, o) && !insideObstacle(goal, o));
        while (detour.length > 1 && segmentFree(at, detour[1]!, floor, blocking)) {
          const dHere = Math.hypot(at.x - detour[0]!.x, at.y - detour[0]!.y);
          const dAfter = Math.hypot(at.x - detour[1]!.x, at.y - detour[1]!.y);
          const dSeg = Math.hypot(detour[0]!.x - detour[1]!.x, detour[0]!.y - detour[1]!.y);
          if (dAfter < dSeg || dHere < 15) detour.shift();
          else break;
        }
        if (!segmentFree(at, detour[0]!, floor, blocking)) {
          detour = null;
          const corners = walkPath(at, target, floor, around);
          path = eased ? smoothPath(at, corners, floor, around, ROUND_RADIUS, space) : corners;
        } else {
          path = detour;
        }
      } else {
        const corners = walkPath(at, target, floor, around);
        path = eased ? smoothPath(at, corners, floor, around, ROUND_RADIUS, space) : corners;
      }
      // `smoothPath` starts an arc at `at` when the first leg is shorter than ROUND_RADIUS: skip
      // zero-length leading waypoints so we always step toward the next real corner.
      while (path.length > 1 && Math.hypot(path[0]!.x - at.x, path[0]!.y - at.y) < 1e-6) path.shift();
      const goal = path.at(-1);
      if (!goal || Math.hypot(goal.x - at.x, goal.y - at.y) < 1e-6) {
        const finalAt =
          goal === undefined || Math.hypot(goal.x - target.x, goal.y - target.y) < 1e-6 ? { ...walk.target } : space.from(goal);
        return finishWalk(content, state, walk, finalAt, events);
      }

      const paceNow = eased ? easedSpeed(curSpeed, pace, groundLength(at, path, space), chunk) : pace;
      const res = steerStep({
        at,
        target: path[0]!,
        goal,
        speed: paceNow,
        dtMs: chunk,
        velocity,
        others: moving,
        floor,
        obstacles: around,
        space,
        ground,
      });

      const check = checkSteerProgress(at, path, res, chunk, { waited, bestDist }, ground);
      waited = check.waited;
      bestDist = check.bestDist;

      if (check.action === 'wait') {
        const moved = space.from(at);
        if (at.x !== startAt.x || at.y !== startAt.y) events.push({ type: 'moved', at: moved });
        return {
          ...state,
          at: moved,
          walk: {
            target: walk.target,
            then: walk.then,
            ...runningOn(walk),
            ...(eased ? { speed: 0 } : {}),
            velocity: { x: 0, y: 0 },
            waited,
            bestDist,
            ...(detour && detour.length > 0 ? { detour } : {}),
          },
        };
      }
      if (check.action === 'giveUp') {
        if (!detour) {
          const round = moving.map((m) => clearanceFrom(at, m.at)).filter((z): z is FloorPoint[] => z !== null);
          if (round.length > 0) {
            const detourCorners = walkPath(at, target, floor, [...around, ...round]);
            const detourEnd = detourCorners.at(-1);
            if (detourEnd && Math.hypot(detourEnd.x - target.x, detourEnd.y - target.y) <= 1e-3) {
              detour = eased
                ? smoothPath(at, detourCorners, floor, [...around, ...round], ROUND_RADIUS, space)
                : detourCorners;
              const moved = space.from(at);
              if (at.x !== startAt.x || at.y !== startAt.y) events.push({ type: 'moved', at: moved });
              return {
                ...state,
                at: moved,
                walk: {
                  target: walk.target,
                  then: walk.then,
                  ...runningOn(walk),
                  ...(eased ? { speed: 0 } : {}),
                  velocity: { x: 0, y: 0 },
                  detour,
                },
              };
            }
          }
        }
        // No way round on the floor after waiting GIVE_WAY_MS: yield so the walk never cancels or deadlocks.
        yielded = true;
        waited = GIVE_WAY_MS;
        detour = null;
        break;
      }

      at = res.at;
      velocity = res.velocity;
      curSpeed = paceNow;
      if (res.there) {
        if (detour) detour.shift();
        if (path.length === 1) {
          const finalAt = Math.hypot(goal.x - target.x, goal.y - target.y) < 1e-6 ? { ...walk.target } : space.from(goal);
          return finishWalk(content, state, walk, finalAt, events);
        }
        left -= paceNow > 0 ? Math.min(chunk, (res.used / paceNow) * 1000) : chunk;
      } else {
        left -= chunk;
      }
    }

    if (!yielded) {
      const moved = space.from(at);
      if (at.x !== startAt.x || at.y !== startAt.y) events.push({ type: 'moved', at: moved });
      return {
        ...state,
        at: moved,
        walk: {
          target: walk.target,
          then: walk.then,
          ...runningOn(walk),
          ...(eased ? { speed: curSpeed } : {}),
          velocity,
          ...(waited > 0 ? { waited } : {}),
          ...(Number.isFinite(bestDist) ? { bestDist } : {}),
          ...(detour && detour.length > 0 ? { detour } : {}),
        },
      };
    }
    remainMs = left;
    walk = {
      target: walk.target,
      then: walk.then,
      ...runningOn(walk),
      ...(eased ? { speed: curSpeed } : {}),
      yielded: true as const,
    };
  }

  const corners = walkPath(at, target, floor, around);
  // In a room in metres the way's bends are rounded, and the walk eases in and out (#494); a room
  // in scene pixels walks as it always did.
  const path = eased ? smoothPath(at, corners, floor, around, ROUND_RADIUS, space) : corners;
  const speed = eased ? easedSpeed(walk.speed ?? 0, pace, groundLength(at, path, space), remainMs) : pace;
  let step = (speed * remainMs) / 1000;
  for (const corner of path) {
    const toward = stepToward(at, corner, step, space);
    if (!toward.there) {
      const moved = space.from(toward.at);
      events.push({ type: 'moved', at: moved });
      const stepMs = speed > 0 ? (toward.used / speed) * 1000 : remainMs;
      const dtS = stepMs / 1000;
      const aM = ground.from(at);
      const bM = ground.from(toward.at);
      const velocity: FloorPoint = dtS > 1e-9 ? { x: (bM.x - aM.x) / dtS, y: (bM.y - aM.y) / dtS } : { x: 0, y: 0 };
      const nextWalk =
        eased ||
        walk.velocity !== undefined ||
        walk.yielded ||
        walk.waited !== undefined ||
        walk.bestDist !== undefined ||
        walk.detour !== undefined
          ? {
              target: walk.target,
              then: walk.then,
              ...runningOn(walk),
              ...(eased ? { speed } : {}),
              ...(walk.yielded ? { yielded: true as const } : {}),
              velocity,
            }
          : walk;
      return {
        ...state,
        at: moved,
        ...(nextWalk !== walk ? { walk: nextWalk } : {}),
      };
    }
    at = corner;
    step -= toward.used;
  }
  // Where the way ends: the target, or as near as the player can get to it.
  const end = path.at(-1);
  const finalAt = end === undefined || Math.hypot(end.x - target.x, end.y - target.y) < 1e-6 ? { ...walk.target } : space.from(end);
  return finishWalk(content, state, walk, finalAt, events);
}

/** Whether `interaction` may run now: its `when` holds and it is not a blocked `endDay` action. */
function interactionAvailable(content: Content, state: GameState, interaction: Interaction): boolean {
  return allHold(content, state, interaction.when) && !(dayActionBlocked(content, state) && hasEndDay(content, interaction.effects));
}

/**
 * Whether the player is about to take something off the character of `hotspot` (a pickpocket):
 * activating it now, with nothing selected, runs a `pickup`. Its character doesn't notice him
 * coming, so it neither turns to him nor glances at him (app/patrol.ts, app/notice.ts).
 */
export function stealsFrom(content: Content, state: GameState, hotspot: string): boolean {
  if (state.selected !== null) return false;
  const h = roomOf(content, state.room).hotspots.find((x) => x.id === hotspot);
  if (!h || !('entity' in h.target)) return false;
  const interaction = h.interactions.find((i) => i.item === undefined && interactionAvailable(content, state, i));
  return interaction?.verb === 'pickup';
}

/**
 * Whether activating `hotspot` with no item selected exits the room right away (`go` verb whose
 * first matching interaction transitions via `goTo` or `goBack`): double-clicking or double-tapping
 * such an exit transitions immediately instead of walking across the room first.
 */
function isFastExit(content: Content, state: GameState, hotspot: Hotspot): boolean {
  const interaction = hotspot.interactions.find((i) => i.item === undefined && interactionAvailable(content, state, i));
  return interaction?.verb === 'go' && interaction.effects.some((e) => 'goTo' in e || 'goBack' in e);
}

/** The hotspot's own interaction that activating it runs, with `item` in hand or none. */
function interactionFor(content: Content, state: GameState, hotspot: Hotspot, item: string | null): Interaction | undefined {
  return hotspot.interactions.find(
    (interaction) =>
      (item === null ? interaction.item === undefined : interaction.verb === 'use' && interaction.item === item) &&
      interactionAvailable(content, state, interaction),
  );
}

/** The trigger that `item` fires on the hotspot's character without the AI, if any. */
function itemTrigger(content: Content, state: GameState, character: string, item: string) {
  return triggersOf(content, state, character).find((t) => t.useItem === item && triggerOf(content, state, character, t.id));
}

/**
 * The `talk` a character's chat opens with when shown an item nothing else takes: one with a
 * `talk`, or a conversation (`converse`) that comes to one.
 */
function talkShownTo(content: Content, state: GameState, hotspot: Hotspot, item: string): Interaction | undefined {
  if (!('entity' in hotspot.target)) return undefined;
  const character = hotspot.target.entity;
  if (itemTrigger(content, state, character, item) || readyShowDeal(content, state, character, item)) return undefined;
  const talk = hotspot.interactions.find(
    (i) => i.verb === 'talk' && i.item === undefined && interactionAvailable(content, state, i),
  );
  return talk?.effects.some((e) => 'talk' in e || 'converse' in e) ? talk : undefined;
}

/**
 * Whether activating the hotspot sits the player down before anything else: a chat across a table.
 * They walk to its `walkTo`, by their seat, not to a talking distance from whom they talk to.
 */
function sitsPlayerFirst(content: Content, state: GameState, hotspot: Hotspot, item: string | null): boolean {
  const runs = interactionFor(content, state, hotspot, item) ?? (item === null ? undefined : talkShownTo(content, state, hotspot, item));
  const first = runs?.effects[0];
  return first !== undefined && 'sit' in first && first.by === undefined;
}

/**
 * Activating a hotspot, once the player has walked to it: its first interaction without an
 * item whose conditions hold, or with `item`, its first `use` of that item whose conditions
 * hold, else the item's refusal.
 */
/** A look's post subject, as the `interacted` event's `post`, when it has one, and whether it carries a message. */
function lookSubject(content: Content, hotspot: Hotspot, interaction: Interaction): { post?: PostSubject; message?: true } {
  const post = postSubject(content, hotspot, interaction);
  return { ...(post && { post }), ...(postMessage(interaction) && { message: true as const }) };
}

function interact(
  content: Content,
  state: GameState,
  hotspot: Hotspot,
  item: string | null,
  events: GameEvent[],
): GameState {
  const interaction = interactionFor(content, state, hotspot, item);
  if (!interaction && item !== null && 'entity' in hotspot.target) {
    // Without the AI, the item a character's trigger or ready engine-judged deal names fires it.
    const character = hotspot.target.entity;
    const trigger = itemTrigger(content, state, character, item);
    if (trigger) {
      events.push({ type: 'used', item, hotspot: hotspot.id });
      return fire(content, advanceStep(state), character, trigger, true, events, [], state);
    }
    const deal = readyShowDeal(content, state, character, item);
    if (deal) {
      events.push({ type: 'used', item, hotspot: hotspot.id });
      return giveDeal(content, state, character, deal, true, events);
    }
  }
  if (!interaction && item !== null) {
    // Nothing else takes the item: the character's chat opens with it shown (docs/CONVERSATIONS.md,
    // dialogue spec "Showing a character an item"), as talking to it would, if talking opens one.
    const talk = talkShownTo(content, state, hotspot, item);
    if (talk) {
      events.push({ type: 'used', item, hotspot: hotspot.id });
      return runEffects(content, advanceStep({ ...state, showing: item }), exchange(talk.effects), hotspot, events, 0, 0, state);
    }
  }
  if (item === null && hotspot.board !== undefined) {
    // A ranking board: its own look, if it has one, then its chart. Looking at charts does not count as a week action.
    const chart: Effect = { showRanking: hotspot.board, ...(hotspot.size !== undefined && { size: hotspot.size }) };
    return runEffects(content, state, [...(interaction ? exchange(interaction.effects) : []), chart], hotspot, events, 0, 0, state);
  }
  if (!interaction) {
    const noUse = item === null ? undefined : content.items[item]?.noUse;
    return noUse === undefined ? state : say(content, state, noUse, 'player', events);
  }
  const talks = talksTo(content, interaction.effects);
  events.push({
    type: 'interacted',
    hotspot: hotspot.id,
    verb: interaction.verb,
    ...(interaction.clip !== undefined && { clip: interaction.clip }),
    ...(talks !== undefined && { talks }),
    ...(interaction.verb === 'look' && lookSubject(content, hotspot, interaction)),
  });
  if (item !== null) events.push({ type: 'used', item, hotspot: hotspot.id });
  const isShowSpot =
    weeksActive(content, state) &&
    content.weeks !== undefined &&
    content.weeks.show.room === state.room &&
    content.weeks.show.hotspot === hotspot.id;
  const next = countsAsAction(interaction, item, isShowSpot) ? advanceStep(state) : state;
  const hasClose = interaction.effects.some((e) => 'closeWeek' in e);
  const effects = isShowSpot && !hasClose ? [...exchange(interaction.effects), { closeWeek: true as const }] : exchange(interaction.effects);
  return runEffects(content, next, effects, hotspot, events, 0, 0, state);
}

/**
 * What the player can still do with `character` when the AI can't answer (dialogue spec, "Never
 * silent while a character holds what you need"), the same as without a conversation: show it each
 * carried item it reacts to now with more than words (a present hotspot of it with a `use` of the
 * item whose conditions hold and that does more than `say`, or a trigger of its that may fire with the item as its `useItem`), and ask for the item a
 * trigger of its gives, when that trigger has no `useItem` or `ask` and may fire now (a trigger
 * with `ask` is offered in those words).
 */
/** The player's question to a musician with a band deal (choose: plays), while it is not ready to give (#608). */
export const JOIN_QUESTION = 'Will you join my band?';
/** The question of a deal not told yet, that no band is joined by. */
export const REVEAL_QUESTION = 'What would it take?';

export function offers(content: Content, state: GameState, character: string): Offer[] {
  const hotspots = roomOf(content, state.room).hotspots.filter(
    (h) => 'entity' in h.target && h.target.entity === character && isPresent(content, state, h),
  );
  const triggers = triggersOf(content, state, character);
  const deals = dealsOf(content, character);
  const nameOf = (item: string) => (Object.hasOwn(content.items, item) ? content.items[item]!.name : item);
  // Showing an item: a hotspot `use`, a trigger's `useItem`, or a ready engine-judged deal's `show`.
  const shown: Offer[] = state.inventory.carried
    .filter(
      (item) =>
        (hotspots.length > 0 &&
          (hotspots.some((h) =>
            h.interactions.some(
              // Only a use that does more than talk: what moves the story on, not a reminder.
              (i) => i.verb === 'use' && i.item === item && i.effects.some((e) => !('say' in e || 'talk' in e)) && interactionAvailable(content, state, i),
            ),
          ) ||
            triggers.some((t) => t.useItem === item && triggerOf(content, state, character, t.id)))) ||
        readyShowDeal(content, state, character, item) !== undefined,
    )
    .map((item) => ({ kind: 'show', item, name: nameOf(item) }));
  const asked: Offer[] = triggers.flatMap((t) => {
    // Triggers with `useItem` are offered via `shown` while the player carries `useItem`,
    // and fall back to `asked` when the trigger is still valid without carrying `useItem`
    // (e.g., paying 20 Punds in wages instead of Gordon's ingredient money).
    // A trigger with the player's own words (`ask`, schema 1.90) is offered as those words (`said`
    // below), never as "Ask for: <item>": the item may not be what the player asks for at all (the
    // beet cop's keys come from posing for a photo, so "Ask for: the beet cop's keys" played the
    // photo shoot as his answer to being asked for his keys).
    if (t.ask !== undefined) return [];
    if ((t.useItem !== undefined && state.inventory.carried.includes(t.useItem)) || !triggerOf(content, state, character, t.id)) return [];
    const fired = { ...state, fired: [...state.fired, firedKey(character, t.id)] };
    const reaction = t.onFire.find(({ when }) => allHold(content, fired, when));
    const given = reaction?.effects.find((e): e is Extract<Effect, { give: string }> => 'give' in e);
    return given && !state.inventory.carried.includes(given.give)
      ? [{ kind: 'ask', trigger: t.id, item: given.give, name: nameOf(given.give) } as const]
      : [];
  });
  const ownIds = new Set((Object.hasOwn(content.characters, character) ? content.characters[character]?.triggers : undefined)?.map((t) => t.id) ?? []);
  const said: Offer[] = triggers.flatMap((t) => {
    // An answer is asked for by its question, and an authored trigger with `ask` (schema 1.90)
    // is offered offline unless already covered by `asked` or by carrying its `useItem` (`shown`).
    if (asked.some((a) => a.kind === 'ask' && a.trigger === t.id)) return [];
    if (ownIds.has(t.id)) {
      if (t.ask === undefined) return [];
    } else if (t.useItem !== undefined && t.ask === undefined) {
      return [];
    }
    if (!triggerOf(content, state, character, t.id)) return [];
    return [{ kind: 'say', trigger: t.id, text: t.ask ?? t.line ?? t.condition } as const];
  });
  // Deal offline faces (#546, #552): Ask while unrevealed, Say when model-judged ready,
  // "Ask to join: on <instrument>" for band-joining deals (both choose:plays and fixed-instrument
  // join deals like Jimi Hen-dricks), and Ask/Say for requires-only engine deals.
  let joinAskAdded = false;
  const dealOffers: Offer[] = deals.flatMap((deal): Offer[] => {
    const ds = dealState(content, state, character, deal);
    const joins = isJoinDeal(deal) && !deal.show?.length;
    if (ds === 'unrevealed') {
      if (joins) {
        if (joinAskAdded) return [];
        joinAskAdded = true;
        return [{ kind: 'deal', deal: deal.id, action: 'reveal', text: JOIN_QUESTION, joins: true as const }];
      }
      return [{ kind: 'deal', deal: deal.id, action: 'reveal', text: REVEAL_QUESTION }];
    }
    // A band deal not ready yet is still asked (#608): the character says what it still wants.
    if (ds === 'stated' && joins) {
      if (joinAskAdded) return [];
      joinAskAdded = true;
      return [{ kind: 'deal', deal: deal.id, action: 'ask', text: JOIN_QUESTION, joins: true }];
    }
    if (ds !== 'ready') return [];
    const endsDay = hasEndDay(content, deal.gives.effects) ? (true as const) : undefined;
    if (deal.choose?.from === 'plays') {
      const current = state.band.find((m) => m.character === character);
      const plays = (Object.hasOwn(content.characters, character) ? (content.characters[character]!.plays ?? []) : [])
        .filter(({ instrument }) => !current || instrument !== current.instrument);
      return plays.map(({ instrument }): Offer => {
        const label = Object.hasOwn(content.instruments, instrument) ? content.instruments[instrument]!.name : instrument;
        const text = current
          ? `Ask to switch: to ${label.toLowerCase()}`
          : `Ask to join: on ${label.toLowerCase()}`;
        return { kind: 'deal', deal: deal.id, action: 'give', choice: instrument, text, joins: true, ...(endsDay && { endsDay }) };
      });
    }
    if (joins) {
      const joined = deal.gives.effects.find((e): e is Extract<Effect, { join: string }> => 'join' in e);
      const instrument = joined?.as;
      const label =
        instrument && Object.hasOwn(content.instruments, instrument) ? content.instruments[instrument]!.name : instrument;
      return [
        {
          kind: 'deal',
          deal: deal.id,
          action: 'give',
          text: label ? `Ask to join: on ${label.toLowerCase()}` : deal.say ?? `Ask: ${deal.asks}`,
          joins: true,
          ...(endsDay && { endsDay }),
        },
      ];
    }
    if (deal.judge === 'model' && deal.say !== undefined) {
      return [{ kind: 'deal', deal: deal.id, action: 'give', text: deal.say, ...(endsDay && { endsDay }) }];
    }
    if (deal.judge === 'engine' && !deal.show?.length) {
      return [{ kind: 'deal', deal: deal.id, action: 'give', text: deal.say ?? `Ask: ${deal.asks}`, ...(endsDay && { endsDay }) }];
    }
    return [];
  });
  const answeredBySaid = new Set<string>();
  for (const offer of said) {
    if (offer.kind !== 'say') continue;
    const kid = offer.trigger.startsWith(ANSWER_PREFIX)
      ? offer.trigger.slice(ANSWER_PREFIX.length)
      : offer.trigger.startsWith(REFER_PREFIX)
        ? offer.trigger.slice(REFER_PREFIX.length)
        : undefined;
    if (kid && Object.hasOwn(content.knowledge, kid)) {
      for (const target of content.knowledge[kid]!.answers) answeredBySaid.add(target);
    }
  }
  const hintOffers: Offer[] = unlockedHints(content, state, character)
    .filter((h) => !answeredBySaid.has(h.id))
    .map((h) => ({
      kind: 'hint',
      target: h.id,
      text: hintAskPrompt(h.label),
    }));
  return [...shown, ...asked, ...said, ...dealOffers, ...hintOffers];
}

/**
 * The player shows a carried item to the character they are talking to (dialogue spec, "Showing a
 * character an item"): counts as a week action / story step (show/give, #538, #570), and every
 * matching `useItem` trigger, knowledge answer, or ready engine-judged `show` deal of the
 * character fires deterministically in order without waiting for the AI's judgement. Each match's
 * line is not said in the room (`say: false`): the AI voices the reaction, or the dialogue panel
 * plays `itemShown.line` offline.
 */
function show(content: Content, state: GameState, character: string, item: string, events: GameEvent[]): GameState {
  if (state.talking !== character || state.cue || !state.inventory.carried.includes(item)) return state;
  let next = state;
  let stepped = false;
  const fired: ShowMatch[] = [];
  const lines: string[] = [];
  for (const trigger of triggersOf(content, state, character)) {
    if (trigger.useItem !== item || !triggerOf(content, next, character, trigger.id)) continue;
    const isAnswer = trigger.id.startsWith(ANSWER_PREFIX);
    fired.push({
      kind: isAnswer ? 'answer' : 'trigger',
      id: isAnswer ? trigger.id.slice(ANSWER_PREFIX.length) : trigger.id,
    });
    if (trigger.line !== undefined) lines.push(trigger.line);
    const before = stepped ? next : state;
    if (!stepped) {
      next = advanceStep(next);
      stepped = true;
    }
    next = fire(content, next, character, trigger, false, events, [], before);
    // Stop matching further reactions if one ended the conversation or started a cutscene cue.
    if (next.talking !== character || next.cue) break;
  }
  if (next.talking === character && !next.cue) {
    for (const deal of dealsOf(content, character)) {
      if (deal.judge !== 'engine' || !(deal.show ?? []).includes(item as never)) continue;
      if (!next.inventory.carried.includes(item)) break;
      if (dealState(content, next, character, deal) !== 'ready') continue;
      fired.push({ kind: 'deal', id: deal.id });
      lines.push(deal.gives.line);
      const before = stepped ? next : state;
      if (!stepped) {
        next = advanceStep(next);
        stepped = true;
      }
      next = giveDeal(content, next, character, deal, false, events, undefined, [], before, false);
      if (next.talking !== character || next.cue) break;
    }
  }
  if (!stepped) next = advanceStep(next);
  const line = lines.length > 0 ? withBandName(lines.join(' '), next.bandName) : undefined;
  events.push({
    type: 'itemShown',
    character,
    item,
    fired,
    ...(line !== undefined && { line }),
  });
  return next;
}

/**
 * The player picks one of `offers` in the conversation panel: the conversation ends, and the item
 * is used on the character, or the trigger or deal face fires with its line said, as without a conversation.
 * A hint is the exception: it is said and the conversation goes on.
 */
function offer(content: Content, state: GameState, command: Extract<Command, { type: 'offer' }>, events: GameEvent[]): GameState {
  // Not while a cutscene's wait runs, such as a goal's `onReach` that may yet take the player away.
  if (state.talking !== command.character || state.cue) return state;
  const picked = offers(content, state, command.character).find((o) => {
    if (o.kind === 'show') return command.item !== undefined && o.item === command.item;
    if (o.kind === 'deal') {
      return command.deal !== undefined && o.deal === command.deal && o.action === command.action && o.choice === command.choice;
    }
    if (o.kind === 'hint') return command.hint !== undefined && o.target === command.hint;
    return command.trigger !== undefined && o.trigger === command.trigger;
  });
  if (!picked) return state;
  // An improv node's outcomes are looked up while the conversation is still open; what waited for
  // it runs after the outcome.
  const tail = state.improv?.after ?? [];
  const after = endTalk(state);
  if (picked.kind === 'hint') {
    // A hint is only advice: it is said and the conversation goes on, so what the player came for stays in reach.
    const bumped = bumpHintAsk(state, picked.target);
    const unlocked = unlockedHints(content, bumped, command.character).find((h) => h.id === picked.target);
    if (!unlocked) return state;
    const line: Effect[] = [{ say: unlocked.text, by: command.character as CharacterId }];
    return runEffects(content, bumped, line, null, events, 0, 0, state);
  }
  if (picked.kind === 'deal') {
    const deal = dealsOf(content, command.character).find((d) => d.id === picked.deal);
    if (!deal) return after;
    if (picked.action === 'ask') {
      // Not ready yet: the character says what it still wants, its first holding notYet (#608).
      const text = dealNotYet(content, state, deal) ?? deal.asks;
      const line: Effect[] = [{ say: text, by: command.character as CharacterId }];
      return runEffects(content, talkedTo(content, after, command.character), exchange([...line, ...tail]), null, events, 0, 0, state);
    }
    return picked.action === 'reveal'
      ? revealDeal(content, after, command.character, deal, true, events, tail, state)
      : giveDeal(content, after, command.character, deal, true, events, picked.choice, tail, state);
  }
  if (picked.kind === 'ask' || picked.kind === 'say') {
    const trigger = triggerOf(content, state, command.character, picked.trigger);
    return trigger ? fire(content, after, command.character, trigger, true, events, tail, state) : after;
  }
  const hotspot = roomOf(content, state.room).hotspots.find(
    (h) => 'entity' in h.target && h.target.entity === command.character && isPresent(content, state, h),
  );
  const takes = hotspot?.interactions.some(
    (i) => i.verb === 'use' && i.item === picked.item && interactionAvailable(content, state, i),
  );
  const outcome = triggersOf(content, state, command.character).find(
    (t) => t.useItem === picked.item && triggerOf(content, state, command.character, t.id),
  );
  if (!takes && outcome) {
    events.push({ type: 'used', item: picked.item, hotspot: hotspot?.id ?? command.character });
    return fire(content, advanceStep(after), command.character, outcome, true, events, tail, state);
  }
  const deal = !takes ? readyShowDeal(content, state, command.character, picked.item) : undefined;
  if (deal) {
    events.push({ type: 'used', item: picked.item, hotspot: hotspot?.id ?? command.character });
    return giveDeal(content, after, command.character, deal, true, events, undefined, tail, state);
  }
  return hotspot ? interact(content, after, hotspot, picked.item, events) : after;
}

/** Increments the hint-ask count for `target` in `state.hintAsks` (schema 1.55, #553). */
function bumpHintAsk(state: GameState, target: string): GameState {
  const prev = state.hintAsks ?? {};
  const count = Object.hasOwn(prev, target) ? prev[target]! : 0;
  return { ...state, hintAsks: { ...prev, [target]: count + 1 } };
}

/**
 * Records a question about a goal ("How do I <goal>?") put to a hint-giver during a conversation (#553).
 * Ignored for characters without `givesHints: true` or when not talking to that character.
 */
function askHint(
  content: Content,
  state: GameState,
  character: string,
  target: string,
  events: GameEvent[],
): GameState {
  if (state.talking !== character || state.cue || !target.trim()) return state;
  if (!Object.hasOwn(content.characters, character) || content.characters[character]?.givesHints !== true) {
    return state;
  }
  events.push({ type: 'saved' });
  return bumpHintAsk(state, target);
}

/** Whether firing `trigger` now would run an `endDay` effect. */
function triggerEndsDay(content: Content, state: GameState, character: string, trigger: Trigger): boolean {
  const fired = talkedTo(content, { ...state, fired: [...state.fired, firedKey(character, trigger.id)] }, character);
  const reaction = trigger.onFire.find(({ when }) => allHold(content, fired, when));
  return hasEndDay(content, reaction?.effects);
}

/**
 * The character's trigger, if it may fire now: it is the character's, all its conditions hold,
 * it has not fired before in this game, and it is not a blocked `endDay` action.
 */
export function triggerOf(content: Content, state: GameState, character: string, id: string): Trigger | undefined {
  const trigger = triggersOf(content, state, character).find((t) => t.id === id);
  if (!trigger || state.fired.includes(firedKey(character, id))) return undefined;
  if (!allHold(content, state, trigger.when)) return undefined;
  if (dayActionBlocked(content, state) && triggerEndsDay(content, state, character, trigger)) return undefined;
  return trigger;
}

/**
 * The improv node playing falls back, the AI not answering (docs/CONVERSATIONS.md): once a
 * conversation, its character says the fallback's line, its effects run, and the conversation goes
 * on at its next node, taking along what waited for it; without one, the improvisation stays open.
 */
function fallBack(content: Content, state: GameState, character: string, events: GameEvent[]): GameState {
  const at = state.improv;
  if (state.talking !== character || !at || at.fellBack || state.cue) return state;
  const node = Object.hasOwn(content.conversations, at.conversation) ? content.conversations[at.conversation]?.nodes[at.node] : undefined;
  const fallback = node?.type === 'improv' ? node.fallback : undefined;
  if (!fallback) return state;
  events.push({
    type: 'fellBack',
    character,
    ...(fallback.line !== undefined && { line: withBandName(fallback.line, state.bandName) }),
  });
  const said: Effect[] = fallback.line !== undefined ? [{ say: fallback.line, by: character as CharacterId }] : [];
  const effects = [...said, ...(fallback.effects ?? [])];
  if (fallback.next === undefined || fallback.next === null) {
    return runEffects(content, { ...state, improv: { ...at, fellBack: true } }, effects, null, events);
  }
  // The line is held up before the conversation goes on.
  const onward: Effect[] = [...paced(said), ...(fallback.effects ?? []), { converse: at.conversation as ConversationId, at: fallback.next }, ...at.after];
  return runEffects(content, endTalk(state), onward, null, events);
}

/** Whether `id` is an outcome of the improv node playing that goes on to another node. */
function isOutcomeOnward(content: Content, at: { conversation: string; node: string }, id: string): boolean {
  const node = Object.hasOwn(content.conversations, at.conversation) ? content.conversations[at.conversation]?.nodes[at.node] : undefined;
  return node?.type === 'improv' && (node.outcomes ?? []).some((o) => o.id === id && o.next !== null);
}

/** The character a conversation is with. */
function contentCharacter(content: Content, conversation: string): CharacterId {
  return content.conversations[conversation]!.character;
}

/**
 * The character's triggers now: its own, and while a conversation's improv node with it plays,
 * that node's outcomes (docs/CONVERSATIONS.md).
 */
export function triggersOf(content: Content, state: GameState, character: string): Trigger[] {
  const own = (Object.hasOwn(content.characters, character) ? content.characters[character]?.triggers : undefined) ?? [];
  const at = state.improv;
  const conversation = at && Object.hasOwn(content.conversations, at.conversation) ? content.conversations[at.conversation] : undefined;
  const node = conversation?.character === character ? conversation.nodes[at!.node] : undefined;
  const outcomes = node?.type === 'improv' ? (node.outcomes ?? []).map((o) => outcomeTrigger(conversation!.id, o)) : [];
  return [...own, ...outcomes, ...answers(content, state, character), ...referrals(content, state, character)];
}

/**
 * The player's open questions, in priority order (docs/CONVERSATIONS.md, "Knowledge and the
 * player's open questions"): opened by their `opensWhen` or an `ask`, and neither answered (a known
 * item answers them) nor closed by their `closesWhen`.
 */
export function openQuestions(content: Content, state: GameState): Question[] {
  const asked = state.asked ?? [];
  const closed = new Set(closedQuestions(content, state).map((q) => q.id));
  return content.questions.filter(
    (q) => !closed.has(q.id) && (asked.includes(q.id) || (q.opensWhen !== undefined && allHold(content, state, q.opensWhen))),
  );
}

/** The questions closed for good: answered (a known item answers them) or closed by their `closesWhen`. */
export function closedQuestions(content: Content, state: GameState): Question[] {
  const known = state.known ?? [];
  const answered = new Set(known.flatMap((k) => (Object.hasOwn(content.knowledge, k) ? content.knowledge[k]!.answers : [])));
  return content.questions.filter(
    (q) => answered.has(q.id) || (q.closesWhen !== undefined && q.closesWhen.length > 0 && allHold(content, state, q.closesWhen)),
  );
}

/**
 * Whether the character can give the knowledge item: it knows it, or it is common (and active in
 * `act`, when act-limited and `act` is given) and the character is not a stranger to it, or, in a
 * game (`state`), the item is spread and this game made the character one of its holders (schema 1.58).
 */
export function canGive(content: Content, character: string, knowledge: Knowledge, act?: string, state?: GameState): boolean {
  const c = Object.hasOwn(content.characters, character) ? content.characters[character] : undefined;
  if (!c) return false;
  if (c.knows?.includes(knowledge.id)) return true;
  if (state && knowledge.spread && spreadOf(knowledge, gameSeed(state)).holders.includes(character as CharacterId)) return true;
  if (!isCommonKnowledge(knowledge)) return false;
  if ((c.doesNotKnow ?? []).includes(knowledge.id)) return false;
  const acts = commonActs(knowledge);
  if (acts !== undefined && act !== undefined && !(acts as readonly string[]).includes(act)) return false;
  return true;
}

/** The game's seed, for who holds spread knowledge: 1 for a game saved before it had one, as the week director does. */
export function gameSeed(state: GameState): number {
  return state.weekSeed ?? 1;
}

/**
 * Who the character would send the player to for the knowledge item, in this game (schema 1.58):
 * the holder it names when the game made it one of the item's pointers and it can't give the item
 * itself; otherwise none.
 */
export function pointsTo(content: Content, state: GameState, character: string, knowledge: Knowledge): CharacterId | undefined {
  if (!knowledge.spread || canGive(content, character, knowledge, state.act, state)) return undefined;
  return spreadOf(knowledge, gameSeed(state)).pointers[character];
}

/** Where a character is to be found, in words for a pointer's line (domain/whereabouts.ts, #733). */
export { whereIs };

/** A pointer's line for the knowledge item: its spread's `refer`, or DEFAULT_REFER, naming who knows and where. */
function referLine(content: Content, state: GameState, knowledge: Knowledge, holder: CharacterId): string {
  const name = Object.hasOwn(content.characters, holder) ? content.characters[holder]!.name : holder;
  return (knowledge.spread?.refer ?? DEFAULT_REFER).replaceAll(REFER_NAME, name).replaceAll(REFER_WHERE, whereIs(content, state, holder));
}

/**
 * The goals the player can ask characters about (docs/CONVERSATIONS.md, "Knowledge and the
 * player's open questions"; schema 1.31): the current act's goals that are shown and not reached,
 * at any depth, in the act's order, unless their `ask` is `false`. One closes once it, or a goal
 * above it, is reached.
 */
export function openGoals(content: Content, state: GameState): Goal[] {
  const act = content.acts.find((a) => a.id === state.act);
  if (!act) return [];
  return goalTree(act)
    .filter((placed) => placed.goal.ask !== false && isGoalOpen(state, placed))
    .map(({ goal }) => goal);
}

/**
 * What the player can ask any character about now: the open questions, then the open goals, each
 * with the words the model is told it was asked by and the player's words for it in an offer.
 */
function openTopics(content: Content, state: GameState): { id: string; asked: string; ask: string }[] {
  return [
    ...openQuestions(content, state).map((q) => ({ id: q.id, asked: `"${q.text}"`, ask: q.text })),
    ...openGoals(content, state).map((g) => ({ id: g.id, asked: `about "${g.name}"`, ask: goalAsk(g) })),
  ];
}

/**
 * The topics of `open` that ask for the knowledge item. One with questions of its own waits for one
 * of them to be open: a goal it answers too never brings it up before the player can ask for it, nor
 * once they are all closed (play-test 2026-12-27: Bob's herbs told to a cat who hadn't met Gordon,
 * and "How do I get a job?" asked around town with a trial already under way).
 */
function askedFor<T extends { id: string }>(content: Content, open: readonly T[], k: Knowledge): T[] {
  const asked = open.filter((topic) => (k.answers as readonly string[]).includes(topic.id));
  const own = content.questions.filter((q) => k.answers.includes(q.id));
  return own.length === 0 || own.some((q) => asked.some((topic) => topic.id === q.id)) ? asked : [];
}

/**
 * The open goals the character can help with (schema 1.31): a trigger of its that may fire now, or
 * one of its own triggers or interactions of the act being played, whatever else it waits for
 * (an improv node's outcome, or an answer: a knowledge item it can give that answers the goal,
 * included) reaches, adds or answers the goal or one under it, by its effects or by what the
 * knowledge it gives answers and does.
 */
export function helpsWith(content: Content, state: GameState, character: string): GoalId[] {
  const open = openGoals(content, state);
  if (open.length === 0) return [];
  return openUnder(content, state, open, reachedBy(content, state, character));
}

/**
 * The open goals something in the room the player is in can help with, deepest only: what a
 * character placed here can help with, or what an interaction on any of the room's hotspots of
 * the act being played reaches, adds or answers. A chat there asks about them whoever it is with
 * (Alex 2026-12-12: "I'm in the Co-op, and I need the egg, but Paws does not ask about the egg").
 * Of a goal and one under it, only the one under it: the egg, not the omelette it is for.
 */
export function helpsHere(content: Content, state: GameState): GoalId[] {
  const open = openGoals(content, state);
  if (open.length === 0 || !Object.hasOwn(content.rooms, state.room)) return [];
  const room = content.rooms[state.room]!;
  const reached = new Set<string>();
  const characters = new Set<string>();
  for (const hotspot of room.hotspots) {
    if ('entity' in hotspot.target && Object.hasOwn(content.characters, hotspot.target.entity)) {
      characters.add(hotspot.target.entity);
    }
  }
  for (const character of characters) for (const id of reachedBy(content, state, character)) reached.add(id);
  const thisAct = (when: readonly Condition[] | undefined) => allHold(content, state, (when ?? []).filter(isActCondition));
  const walk = effectsWalker(content, reached);
  for (const hotspot of room.hotspots) {
    for (const interaction of hotspot.interactions) if (thisAct(interaction.when)) walk(interaction.effects);
  }
  const helped = new Set(openUnder(content, state, open, reached));
  const tree = goalTree(actOf(content, state.act));
  const below = (id: string, goal: string) => tree.find((p) => p.goal.id === id)?.above.some((g) => g.id === goal) ?? false;
  return [...helped].filter((goal) => ![...helped].some((other) => other !== goal && below(other, goal)));
}

/** Walks effects, adding to `reached` what they reach, add or answer (through what they `learn`). */
function effectsWalker(content: Content, reached: Set<string>): (effects: readonly Effect[]) => void {
  const seen = new Set<string>();
  const walk = (effects: readonly Effect[]) => {
    for (const effect of effects) {
      if ('reachGoal' in effect) reached.add(effect.reachGoal);
      else if ('addGoal' in effect) reached.add(effect.addGoal);
      else if ('learn' in effect && !seen.has(effect.learn) && Object.hasOwn(content.knowledge, effect.learn)) {
        seen.add(effect.learn);
        const k = content.knowledge[effect.learn]!;
        // A goal the item answers, the item helps with.
        for (const answer of k.answers) reached.add(answer);
        walk(k.effects ?? []);
      }
    }
  };
  return walk;
}

/** The goals of `open` that one of `reached` is, or is under. */
function openUnder(content: Content, state: GameState, open: readonly Goal[], reached: ReadonlySet<string>): GoalId[] {
  const tree = goalTree(actOf(content, state.act));
  const under = (id: string, goal: Goal) => id === goal.id || (tree.find((p) => p.goal.id === id)?.above.some((g) => g.id === goal.id) ?? false);
  return open.filter((goal) => [...reached].some((id) => under(id, goal))).map((goal) => goal.id);
}

/** What the character's triggers, interactions and deals reach, add or answer (see `helpsWith`). */
function reachedBy(content: Content, state: GameState, character: string): Set<string> {
  // What the character can set off now, and its own triggers and interactions of this act that will
  // be its to give later (a play-test, 2026-12-09: Mr P. Ano was told he can't help mend the guitar
  // before the cat had the string, so the model shrugged at the one who mends it).
  const thisAct = (when: readonly Condition[] | undefined) => allHold(content, state, (when ?? []).filter(isActCondition));
  const own = (Object.hasOwn(content.characters, character) ? content.characters[character]?.triggers : undefined) ?? [];
  const triggers = [
    ...triggersOf(content, state, character).filter((t) => triggerOf(content, state, character, t.id)),
    ...own.filter((t) => !state.fired.includes(firedKey(character, t.id)) && thisAct(t.when)),
  ];
  const reached = new Set<string>();
  const walk = effectsWalker(content, reached);
  for (const t of triggers) for (const reaction of t.onFire) walk(reaction.effects);
  for (const room of Object.values(content.rooms)) {
    for (const hotspot of room.hotspots) {
      if (!('entity' in hotspot.target) || hotspot.target.entity !== character) continue;
      for (const interaction of hotspot.interactions) if (thisAct(interaction.when)) walk(interaction.effects);
    }
  }
  for (const deal of dealsOf(content, character)) {
    const ds = dealState(content, state, character, deal);
    if (ds === 'hidden' || ds === 'done') continue;
    if (deal.reaches !== undefined) reached.add(deal.reaches);
    if (deal.reveal) walk(deal.reveal.effects);
    walk(deal.gives.effects);
  }
  return reached;
}

/**
 * The character's answers now, as triggers (`answer-<knowledge>`): one for each item it can give
 * that is not known yet and answers an open question or goal. Firing one gives the item (`learn`). The
 * model is offered them like any trigger; without the AI, the player asks by the question or goal, or uses
 * one of the item's `useItems` (the first carried) on a character with the item in its own `knows`.
 */
export function answers(content: Content, state: GameState, character: string): Trigger[] {
  const open = openTopics(content, state);
  if (open.length === 0) return [];
  const known = state.known ?? [];
  return Object.values(content.knowledge).flatMap((k): Trigger[] => {
    if (known.includes(k.id) || !canGive(content, character, k, state.act, state)) return [];
    const asked = askedFor(content, open, k);
    if (asked.length === 0) return [];
    const questions = asked.map((topic) => topic.asked).join(' or ');
    // Only a character who holds the item in its own `knows` takes it by an item: common knowledge
    // is asked for, or the map handed to anyone would mark the pub.
    const own = Object.hasOwn(content.characters, character) && (content.characters[character]!.knows ?? []).includes(k.id);
    const items = own ? (k.useItems ?? []) : [];
    const useItem = items.find((item) => state.inventory.carried.includes(item)) ?? items[0];
    return [
      {
        id: `${ANSWER_PREFIX}${k.id}`,
        condition: `the cat has asked you ${questions}, or as good as, and you have told him: ${k.fact}`,
        onFire: [{ effects: [{ learn: k.id }] }],
        line: k.line,
        ...(useItem !== undefined && { useItem }),
        ask: asked[0]!.ask,
      },
    ];
  });
}

/**
 * Who the player was told knows the answer to `topic`, a question or goal, by name (schema 1.58):
 * the holder each referral taken for an item answering it named, while that item isn't known. The
 * goals panel lists them by the question, "Try Dolly Partridge".
 */
export function referredTo(content: Content, state: GameState, topic: string): string[] {
  const known = state.known ?? [];
  const names = new Set<string>();
  for (const k of Object.values(content.knowledge)) {
    if (!k.spread || known.includes(k.id) || !k.answers.includes(topic as GoalId)) continue;
    const { pointers } = spreadOf(k, gameSeed(state));
    for (const [pointer, holder] of Object.entries(pointers)) {
      if (!state.fired.includes(firedKey(pointer, `${REFER_PREFIX}${k.id}`))) continue;
      names.add(Object.hasOwn(content.characters, holder) ? content.characters[holder]!.name : holder);
    }
  }
  return [...names];
}

/**
 * The character's referrals now, as triggers (`refer-<knowledge>`, schema 1.58): one for each spread
 * item not known yet that it can't give but whose holder it knows, while the item answers one of the
 * player's open questions or goals. Taken, the character names who knows and where (its line, or
 * the model's words); nothing else happens, and each is taken once a game, as any trigger.
 */
export function referrals(content: Content, state: GameState, character: string): Trigger[] {
  const open = openTopics(content, state);
  if (open.length === 0) return [];
  const known = state.known ?? [];
  return Object.values(content.knowledge).flatMap((k): Trigger[] => {
    if (known.includes(k.id)) return [];
    const holder = pointsTo(content, state, character, k);
    if (holder === undefined) return [];
    const asked = askedFor(content, open, k);
    if (asked.length === 0) return [];
    const questions = asked.map((topic) => topic.asked).join(' or ');
    const line = referLine(content, state, k, holder);
    const name = Object.hasOwn(content.characters, holder) ? content.characters[holder]!.name : holder;
    return [
      {
        id: `${REFER_PREFIX}${k.id}`,
        condition: `the cat has asked you ${questions}, or as good as; you don't know that yourself, but you know ${name} does and have told him to ask ${name}, found at ${whereIs(content, state, holder)}`,
        onFire: [{ effects: [] }],
        line,
        ask: asked[0]!.ask,
      },
    ];
  });
}

/**
 * A trigger fires: it is kept as fired, and the effects of its first reaction whose conditions
 * hold run. `say` when it fires without a conversation, the character saying its line first; in
 * one, the model has said it already.
 */
function fire(
  content: Content,
  state: GameState,
  character: string,
  trigger: Trigger,
  say: boolean,
  events: GameEvent[],
  tail: readonly Effect[] = [],
  before: GameState = state,
): GameState {
  events.push({ type: 'triggerFired', character, trigger: trigger.id });
  // An improv node's outcome that goes on to the rest of its conversation takes along what waited for it.
  if (tail.length === 0 && state.improv && isOutcomeOnward(content, state.improv, trigger.id)) tail = state.improv.after;
  const fired = talkedTo(content, { ...state, fired: [...state.fired, firedKey(character, trigger.id)] }, character);
  const reaction = trigger.onFire.find(({ when }) => allHold(content, fired, when));
  const line: Effect[] = say && trigger.line !== undefined ? [{ say: trigger.line, by: character as CharacterId }] : [];
  return runEffects(content, fired, exchange([...line, ...(reaction?.effects ?? []), ...tail]), null, events, 0, 0, before);
}

/** A character's authored deals, or empty when it has none. */
function dealsOf(content: Content, character: string): readonly Deal[] {
  return (Object.hasOwn(content.characters, character) ? content.characters[character]?.deals : undefined) ?? [];
}

/** The character's first ready engine-judged deal whose `show` accepts `item`, if any. */
function readyShowDeal(content: Content, state: GameState, character: string, item: string): Deal | undefined {
  return dealsOf(content, character).find(
    (d) => d.judge === 'engine' && (d.show ?? []).includes(item as never) && dealState(content, state, character, d) === 'ready',
  );
}

/** The deal `key` (firedKey) is stated: the character has told what it wants. */
function stateDeal(content: Content, state: GameState, key: string): GameState {
  const before = state.stated ?? [];
  if (before.includes(key)) return state;
  const stamps = withStamp(state.stamps, 'stated', key, stampNow(content, state));
  return { ...state, stated: [...before, key], ...(stamps !== undefined && { stamps }) };
}

/** A deal is revealed (stated): kept in `state.stated`, and its reveal effects run. */
function revealDeal(
  content: Content,
  state: GameState,
  character: string,
  deal: Deal,
  say: boolean,
  events: GameEvent[],
  tail: readonly Effect[] = [],
  before: GameState = state,
): GameState {
  events.push({ type: 'dealRevealed', character, deal: deal.id });
  const next = talkedTo(content, stateDeal(content, state, firedKey(character, deal.id)), character);
  const effects = deal.reveal?.effects ?? [];
  const revealLine = deal.reveal?.line ?? (effects.some((e) => 'say' in e) ? undefined : deal.asks);
  const line: Effect[] = say && revealLine !== undefined ? [{ say: revealLine, by: character as CharacterId }] : [];
  return runEffects(content, next, exchange([...line, ...effects, ...tail]), null, events, 0, 0, before);
}

/**
 * A deal is given: counts as a week action / story step (#538, #570, unless the caller already
 * stepped for this command), kept in `state.fired` (unless `repeat`), `$choice` substituted, and
 * `gives.effects` run.
 */
function giveDeal(
  content: Content,
  state: GameState,
  character: string,
  deal: Deal,
  say: boolean,
  events: GameEvent[],
  choice?: string,
  tail: readonly Effect[] = [],
  before: GameState = state,
  step = true,
): GameState {
  events.push({ type: 'dealGiven', character, deal: deal.id, ...(choice !== undefined && { choice }) });
  const key = firedKey(character, deal.id);
  const fired = !deal.repeat && !state.fired.includes(key) ? [...state.fired, key] : state.fired;
  // A deal that can be given again was stated by being given: asked again before it is ready, the
  // character says why not yet, not what it first wanted.
  const given = deal.repeat && deal.reveal ? stateDeal(content, { ...state, fired }, key) : { ...state, fired };
  const stepped = step ? advanceStep(given) : given;
  const next = talkedTo(content, stepped, character);
  const resolved: Effect[] = deal.gives.effects.map((effect) =>
    'join' in effect && effect.as === CHOICE_TOKEN && choice !== undefined
      ? { join: effect.join, as: choice as InstrumentId }
      : effect,
  );
  const line: Effect[] = say ? [{ say: deal.gives.line, by: character as CharacterId }] : [];
  return runEffects(content, next, exchange([...line, ...resolved, ...tail]), null, events, 0, 0, before);
}

/**
 * A carried item used on its own: its first `onUse` reaction that holds, whatever is held (it is
 * put away), or else it is selected, or put away if it was the one held.
 */
function useItem(content: Content, state: GameState, item: string, events: GameEvent[]): GameState {
  if (!state.inventory.carried.includes(item)) return state;
  const world = roomOf(content, state.room).world;
  const onUse = Object.hasOwn(content.items, item) ? content.items[item]?.onUse : undefined;
  // What opened this room (the map) closes it again: back to where it was opened.
  if (state.back && state.back.room !== state.room && onUse?.some((r) => r.effects.some((e) => 'goTo' in e && e.goTo === state.room))) {
    return runEffects(content, hush(select(state, null, events), events), [{ goBack: true }], null, events);
  }
  const reaction = onUse?.find(
    (r) => allHold(content, state, r.when, world) && !(dayActionBlocked(content, state) && hasEndDay(content, r.effects)),
  );
  if (!reaction) return select(state, state.selected === item ? null : item, events);
  const next = hush(select(state, null, events), events);
  const stepped = hasActionEffect(reaction.effects) ? advanceStep(next) : next;
  return runEffects(content, stepped, exchange(reaction.effects), null, events, 0, 0, state);
}

/** Using one carried item on another: the first use either has for the other whose conditions hold. */
function combine(content: Content, state: GameState, item: string, on: string, events: GameEvent[]): GameState {
  const { carried } = state.inventory;
  const usesOf = (id: string, other: string) =>
    (Object.hasOwn(content.items, id) ? content.items[id]?.uses : undefined)?.filter((use) => use.item === other) ?? [];
  const use =
    item !== on && carried.includes(item) && carried.includes(on)
      ? [...usesOf(on, item), ...usesOf(item, on)].find(
          (r) => allHold(content, state, r.when) && !(dayActionBlocked(content, state) && hasEndDay(content, r.effects)),
        )
      : undefined;
  if (!use) return select(state, on, events);
  const cleared = hush(select(state, null, events), events);
  const stepped = hasActionEffect(use.effects) ? advanceStep(cleared) : cleared;
  return runEffects(content, stepped, exchange(use.effects), null, events, 0, 0, state);
}

/**
 * The effects in order, of an interaction with `hotspot` or, with none, of a reaction, up to a
 * `wait`, which leaves the rest to `cue`; then the room's hotspots that came or went, unless the
 * player left the room, the worlds that unlocked, and a save.
 */
function runEffects(
  content: Content,
  state: GameState,
  effects: readonly Effect[],
  hotspot: Hotspot | null,
  events: GameEvent[],
  entered = 0,
  walked = 0,
  before: GameState = state,
): GameState {
  const room = roomOf(content, state.room);
  let next = state;
  effects = singing(beats(effects), state);
  for (const [i, effect] of effects.entries()) {
    if ('goTo' in effect && hotspot?.door && Math.hypot(next.at.x - hotspot.walkTo.x, next.at.y - hotspot.walkTo.y) < 1e-3) {
      // Out by a door (schema 1.40): the player, at it, opens it and walks through first (not on a
      // double-click's way out at once).
      events.push({ type: 'wentThrough', who: 'player', door: hotspot.id, way: 'out', front: { ...hotspot.walkTo } });
      next = { ...next, cue: { ms: DOOR_MS, effects: effects.slice(i), hotspot: null } };
      return settle(content, before, next, events, room);
    }
    if ('enter' in effect || 'exit' in effect) {
      const through = byDoor(content, next, effect, events);
      next = through.state;
      if (through.ms > 0) {
        next = { ...next, cue: { ms: through.ms, effects: effects.slice(i + 1), hotspot: hotspot?.id ?? null } };
        break;
      }
      continue;
    }
    if (('goTo' in effect || 'goBack' in effect || 'enterWorld' in effect) && entered < MAX_ENTERED) {
      // Entering a room plays its cutscene, after the rest of these effects.
      const gone = run(content, next, effect, hotspot, events);
      const cutscene = gone.room === next.room ? undefined : beginning(content, gone);
      const after = effects.slice(i + 1);
      const rest = gone.room !== next.room && next.chat !== undefined ? withoutChat(content, after, next.chat) : after;
      if (cutscene || rest.length < after.length) {
        return runEffects(content, settle(content, before, gone, events, room), [...rest, ...paced(cutscene?.effects ?? [])], null, events, entered + 1);
      }
      next = gone;
      continue;
    }
    if ('wait' in effect) {
      // A wait right after a line holds that line up: "." may cut it short, as it may a beat's pause.
      const line = effect.beat || (i > 0 && 'say' in effects[i - 1]!) ? { line: true as const } : {};
      next = { ...next, cue: { ms: effect.wait, effects: effects.slice(i + 1), hotspot: hotspot?.id ?? null, ...line } };
      break;
    }
    if ('caption' in effect) {
      // A title card: the rest waits until it is gone (schema 1.62).
      const ms = effect.ms ?? CAPTION_MS;
      events.push({ type: 'captioned', text: withBandName(effect.caption, next.bandName), ms });
      next = { ...next, cue: { ms, effects: effects.slice(i + 1), hotspot: hotspot?.id ?? null } };
      break;
    }
    if ('snap' in effect) {
      // A photo: the rest waits until its print is put away (schema 1.106).
      const ms = effect.ms ?? PRINT_MS;
      events.push({ type: 'snapped', text: withBandName(effect.snap, next.bandName), ms });
      next = { ...next, cue: { ms, effects: effects.slice(i + 1), hotspot: hotspot?.id ?? null } };
      break;
    }
    if ('fade' in effect) {
      next = fade(next, effect, events);
      next = { ...next, cue: { ms: effect.ms ?? FADE_MS, effects: effects.slice(i + 1), hotspot: hotspot?.id ?? null } };
      break;
    }
    if ('smoke' in effect) {
      // The rest runs once the cloud hides what it covers, and it clears by itself (schema 1.107).
      const ms = effect.ms ?? SMOKE_MS;
      events.push({ type: 'smoked', hotspots: effect.smoke, ms });
      next = { ...next, cue: { ms, effects: effects.slice(i + 1), hotspot: hotspot?.id ?? null } };
      break;
    }
    if ('compose' in effect) {
      // The effects after it wait for the song, unless there is nothing to pick.
      const started = compose(content, next, effect, effects.slice(i + 1), hotspot, events);
      next = started.state;
      if (started.stop) break;
      continue;
    }
    if ('move' in effect) {
      const moved = move(content, next, effect, events);
      next = moved.state;
      if (moved.ms > 0) {
        next = { ...next, cue: { ms: moved.ms, effects: effects.slice(i + 1), hotspot: hotspot?.id ?? null } };
        break;
      }
      continue;
    }
    // `singing` said every `sing` already.
    if ('sing' in effect) continue;
    if ('reachGoal' in effect) {
      // What reaching the goal, and each goal above it that it completes, does (their `onReach`)
      // runs now, before the rest of these effects.
      // An act it begins plays its onStart after the rest of them (schema 1.35).
      const onReach: Effect[] = [];
      const opening: Effect[] = [];
      next = reachGoal(content, next, effect.reachGoal, events, onReach, opening);
      if (onReach.length === 0 && opening.length === 0) continue;
      const follow = [...paced(onReach), ...effects.slice(i + 1)];
      // The last line before the act's onStart is held up, unless something already holds it.
      const lead = follow.length > 0 ? held([...effects.slice(0, i), ...follow], opening) : null;
      const rest = [...follow, ...(lead !== null ? [{ wait: lead }] : []), ...paced(opening)];
      const hold = held(effects.slice(0, i), onReach.length > 0 ? onReach : follow.length === 0 ? opening : []);
      if (hold !== null) {
        // The line just said is held up first, as a wait after it would.
        next = { ...next, cue: { ms: hold, effects: rest, hotspot: hotspot?.id ?? null, line: true } };
        return settle(content, before, next, events, room);
      }
      return runEffects(content, settle(content, before, next, events, room), rest, hotspot, events, entered);
    }
    if ('learn' in effect) {
      // A knowledge item given: its questions close, and what learning it does runs now, before the rest.
      const k = Object.hasOwn(content.knowledge, effect.learn) ? content.knowledge[effect.learn] : undefined;
      if (!k || (next.known ?? []).includes(k.id)) continue;
      const closed = openQuestions(content, next).filter((q) => k.answers.includes(q.id));
      next = { ...next, known: [...(next.known ?? []), k.id] };
      events.push({ type: 'learned', knowledge: k.id, questions: closed.map((q) => q.id) });
      if (!k.effects || k.effects.length === 0) continue;
      // Its lines and the line just said are one exchange, paced as a cutscene, as a goal's `onReach` is.
      const hold = held(effects.slice(0, i), k.effects);
      const lines = hold !== null ? paced(k.effects) : exchange(k.effects);
      const rest = [...lines, ...effects.slice(i + 1)];
      if (hold !== null) {
        next = { ...next, cue: { ms: hold, effects: rest, hotspot: hotspot?.id ?? null, line: true } };
        return settle(content, before, next, events, room);
      }
      return runEffects(content, settle(content, before, next, events, room), rest, hotspot, events, entered, walked);
    }
    if ('showRanking' in effect) {
      // The chart opens, placed as things stand now, and the rest waits until it closes.
      const ranking = Object.hasOwn(content.rankings, effect.showRanking) ? content.rankings[effect.showRanking]! : undefined;
      if (!ranking) continue;
      // The top of it, and the player's own line below that wherever they are.
      const all = rankOf(content, next, ranking);
      const top = all.slice(0, effect.size ?? BOARD_SIZE);
      const own = all.find(({ entry }) => entry.player);
      const prev = next.lastPlaces?.[ranking.id];
      const canRecruit = (characterId: string | undefined): boolean => {
        if (!characterId || next.band.some((m) => m.character === characterId)) return false;
        const char = Object.hasOwn(content.characters, characterId) ? content.characters[characterId] : undefined;
        return (char?.deals ?? []).some((d) => isJoinDeal(d));
      };
      const places = [...top, ...(own && !top.includes(own) ? [own] : [])].map(({ entry, name, place }) => {
        const delta = prev && Object.hasOwn(prev, entry.id) ? prev[entry.id]! - place : 0;
        return {
          place,
          name: withBandName(name, next.bandName),
          ...(entry.player && { player: true as const }),
          ...(delta !== 0 && { delta }),
          ...(!entry.player && canRecruit(entry.character) && { recruitable: true as const }),
        };
      });
      let subtitle: string | undefined;
      if (own) {
        if (own.place === 1) {
          subtitle = withBandName('Top of the charts — everyone is chasing {band}!', next.bandName);
        } else {
          const ownIndex = all.indexOf(own);
          const above = ownIndex > 0 ? all[ownIndex - 1] : undefined;
          if (above) subtitle = `Next act to catch: ${withBandName(above.name, next.bandName)}`;
        }
      }
      const board = {
        ranking: ranking.id,
        name: withBandName(ranking.name, next.bandName),
        ...(subtitle !== undefined && { subtitle }),
        places,
        effects: effects.slice(i + 1),
        hotspot: hotspot?.id ?? null,
      };
      events.push({ type: 'boardShown', ranking: ranking.id });
      return settle(content, before, { ...next, board }, events, room);
    }
    if ('closeChat' in effect) {
      // The chat closes mid-cutscene (schema 1.91): the drawer goes and the rest plays in the room,
      // what waited for the conversation after it.
      const tail = next.improv?.after ?? next.afterTalk ?? [];
      next = closeChat(next, events);
      if (tail.length === 0) continue;
      return runEffects(content, settle(content, before, next, events, room), [...effects.slice(i + 1), ...tail], hotspot, events, entered, walked);
    }
    if (offlineMode && 'talk' in effect) {
      const offlineConv = offlineConversationId(content, effect.talk);
      if (offlineConv !== null) {
        const rest: Effect[] = [{ converse: offlineConv }, ...effects.slice(i + 1)];
        return runEffects(content, settle(content, before, next, events, room), rest, hotspot, events, entered, walked + 1);
      }
    }
    if ('talk' in effect && effects.slice(i + 1).some((e) => 'exit' in e)) {
      // Plain `talk` followed by a character exit (e.g. Act 4 party farewells): wait until the player leaves.
      const afterTalk = effects.slice(i + 1);
      next = run(content, { ...next, afterTalk }, effect, hotspot, events);
      return settle(content, before, next, events, room);
    }
    if ('converse' in effect) {
      // A conversation's node: what it does goes before the rest of these effects, until a choice
      // waits for the player.
      if (walked >= MAX_WALKED) continue;
      const step = converse(content, next, effect, effects.slice(i + 1), events);
      if (step === null) continue;
      if ('choice' in step) {
        const choosing = {
          conversation: effect.converse,
          node: step.choice,
          effects: effects.slice(i + 1),
          hotspot: hotspot?.id ?? null,
          play: step.play,
        };
        return settle(content, before, { ...step.state, choosing }, events, room);
      }
      if ('improv' in step) {
        // In offline mode, route improv nodes to the character's offline tree when present.
        const fallbackTree = offlineMode ? offlineConversationId(content, contentCharacter(content, effect.converse)) : null;
        if (fallbackTree !== null) {
          const rest: Effect[] = [{ converse: fallbackTree }, ...effects.slice(i + 1)];
          return runEffects(content, settle(content, before, step.state, events, room), rest, hotspot, events, entered, walked + 1);
        }
        // An improv node: the improvisation opens, and what comes after the conversation waits
        // for it to end (leaving it, or an outcome going on to the rest of the conversation).
        const improv = { ...step.improv, after: effects.slice(i + 1), ...(effect.stay && { stay: true as const }) };
        next = run(content, { ...step.state, improv }, { talk: contentCharacter(content, effect.converse) }, hotspot, events);
        return settle(content, before, next, events, room);
      }
      const rest = [...step.effects, ...effects.slice(i + 1)];
      return runEffects(content, settle(content, before, step.state, events, room), rest, hotspot, events, entered, walked + 1);
    }
    if ('closeWeek' in effect) {
      // Closing the week (#570, #571): ask the week director (if configured) or finalize immediately.
      if (!weeksActive(content, next) || next.weekClosing !== undefined) continue;
      const closingWeek = next.week && next.week > 0 ? next.week : 1;
      if ((next.weekResults ?? []).some((r) => r.week === closingWeek)) continue;
      const after = effects.slice(i + 1);
      if (content.weeks?.director) {
        const input = gatherDirectorInput(content, next, closingWeek);
        const asking: GameState = {
          ...next,
          week: closingWeek,
          weekClosing: { week: closingWeek, status: 'asking', input, after },
        };
        events.push({ type: 'weekDirectorRequested', week: closingWeek, input });
        return settle(content, before, asking, events, room);
      }
      return finalizeWeekClose(content, { ...next, week: closingWeek }, closingWeek, null, after, events);
    }
    if ('connect' in effect) {
      // The string board opens, nothing tied, and the rest waits until it closes.
      // A deduction board's pins whose `when` doesn't hold are missing (schema 1.95): empty
      // slots, and each adds its hunt goal.
      const absent = effect.cards ? effect.connect.filter((pin) => pin.when && !allHold(content, next, pin.when)) : [];
      for (const pin of absent) if (pin.hunt) next = addGoal(content, next, pin.hunt, events);
      const present = effect.connect.filter((pin) => !absent.includes(pin));
      const presentIds = new Set(present.map((p) => p.id));
      const savedKey = stringsKey(next.room, effect.connect);
      const restored =
        effect.cards && next.savedStrings && Object.hasOwn(next.savedStrings, savedKey)
          ? next.savedStrings[savedKey]!.filter(([a, b]) => presentIds.has(a) && presentIds.has(b))
          : [];
      const connecting = {
        pins: withSocketShapes(present, effect.shuffle === true, next.weekSeed),
        ...(absent.length > 0 && {
          missing: absent.map(({ id, name, missing }) => ({ id, name, ...(missing !== undefined && { missing }) })),
        }),
        links: effect.links,
        tied: [],
        ...(effect.check === 'end' && { check: 'end' as const, strung: [] }),
        ...(effect.cards && { cards: effect.cards, strung: restored }),
        ...(effect.story && { story: effect.story }),
        ...(effect.middle && { middle: effect.middle }),
        ...(effect.look && { look: effect.look }),
        ...(effect.onWrong && { onWrong: effect.onWrong }),
        ...(effect.onRight && { onRight: effect.onRight }),
        ...(effect.chart && { chart: true as const }),
        onSolved: effect.onSolved ?? [],
        effects: effects.slice(i + 1),
        hotspot: hotspot?.id ?? null,
      };
      events.push({ type: 'stringsShown' });
      return settle(content, before, { ...next, walk: null, connecting }, events, room);
    }
    if ('prompt' in effect) {
      // The question opens with the options that hold now; with none, it is skipped.
      const options = effect.options
        .filter(({ when }) => allHold(content, next, when))
        .map(({ text, effects: picked }) => ({ text: withBandName(text, next.bandName), effects: picked }));
      if (options.length === 0) continue;
      // With only one option written, there is nothing to ask: the cat says it, and a click goes on.
      const spoken = effect.options.length === 1 && { spoken: true as const };
      if (spoken) next = say(content, next, effect.prompt, 'player', events, { stays: true });
      const text = spoken ? filledIn(content, next, effect.prompt) : withBandName(effect.prompt, next.bandName);
      const prompting = { text, options, effects: effects.slice(i + 1), hotspot: hotspot?.id ?? null, ...spoken };
      events.push({ type: 'prompted', text, options: options.map((o) => o.text), ...spoken });
      return settle(content, before, { ...next, walk: null, prompting }, events, room);
    }
    if ('nameBand' in effect) {
      const namingBand = { effects: effects.slice(i + 1), hotspot: hotspot?.id ?? null };
      events.push({ type: 'bandNamePrompted' });
      return settle(content, before, { ...next, namingBand }, events, room);
    }
    if ('showArticle' in effect) {
      const article = { effects: effects.slice(i + 1), hotspot: hotspot?.id ?? null };
      events.push({ type: 'articleShown' });
      return settle(content, before, { ...next, walk: null, article }, events, room);
    }
    if ('arrangeComplaints' in effect) {
      const complaintsBoard = { effects: effects.slice(i + 1), hotspot: hotspot?.id ?? null };
      events.push({ type: 'complaintsBoardShown' });
      return settle(content, before, { ...next, walk: null, complaintsBoard }, events, room);
    }
    if ('lookout' in effect) {
      const lookout = createLookout(next.steps, effects.slice(i + 1), hotspot?.id ?? null);
      events.push({ type: 'lookoutStarted' });
      return settle(content, before, { ...next, walk: null, lookout }, events, room);
    }
    next = run(content, next, effect, hotspot, events);
  }
  // The chat ends with the cutscene, and a view it left faded fades back in.
  if (next.cue === null) next = fadeIn(endChat(next, events), events);
  return settle(content, before, next, events, room);
}

/** After effects ran: the hotspots shown or hidden in the room they started in, worlds unlocked, and a save. */
function settle(content: Content, state: GameState, next: GameState, events: GameEvent[], room: Room): GameState {
  if (next.room === state.room) {
    for (const h of room.hotspots) {
      const was = isPresent(content, state, h);
      const is = isPresent(content, next, h);
      if (was !== is) events.push({ type: was ? 'hotspotHidden' : 'hotspotShown', hotspot: h.id });
    }
  }
  for (const world of content.worlds) {
    if (!isUnlocked(content, state, world) && isUnlocked(content, next, world)) {
      events.push({ type: 'worldUnlocked', world: world.id });
    }
  }
  events.push({ type: 'saved' });
  return next;
}

/** One effect of an interaction with `hotspot`, or of a reaction; `runEffects` takes the waits. */
function run(
  content: Content,
  state: GameState,
  effect: Exclude<
    Effect,
    { wait: number } | { caption: string } | { snap: string } | { fade: string } | { smoke: string[] } | { move: string } | { compose: number } | { sing: string } | { converse: string } | { learn: string } | { enter: string } | { exit: string } | { closeWeek: true } | { nameBand: true } | { showArticle: true } | { arrangeComplaints: true } | { lookout: true } | { connect: unknown } | { prompt: string }
  >,
  hotspot: Hotspot | null,
  events: GameEvent[],
): GameState {
  if ('zoom' in effect) {
    events.push({ type: 'zoomed', hotspot: effect.zoom });
    return state;
  }
  if ('recruitCard' in effect) {
    events.push({ type: 'recruitCardOpened', character: effect.recruitCard });
    return state;
  }
  if ('dollyZoom' in effect) {
    events.push({ type: 'zoomed', hotspot: effect.dollyZoom, dolly: effect.ms ?? DOLLY_MS });
    return state;
  }
  if ('pullBack' in effect) {
    events.push({ type: 'pulledBack', shot: effect.pullBack, ms: effect.ms ?? PULL_BACK_MS });
    return state;
  }
  if ('zoomOut' in effect) {
    events.push({ type: 'zoomed', hotspot: null });
    return state;
  }
  if ('enterWorld' in effect) return intoWorld(content, state, effect.enterWorld, events);
  if ('announce' in effect) {
    events.push({ type: 'announced', text: withBandName(effect.announce, state.bandName), at: effect.at });
    return state;
  }
  if ('sound' in effect) {
    events.push({ type: 'sounded', sound: effect.sound });
    return state;
  }
  if ('music' in effect) {
    events.push({ type: 'musicChanged', music: effect.music, ms: effect.ms ?? MUSIC_FADE_MS });
    return state;
  }
  if ('ask' in effect) {
    const asked = state.asked ?? [];
    if (asked.includes(effect.ask)) return state;
    events.push({ type: 'questionAsked', question: effect.ask });
    return { ...state, asked: [...asked, effect.ask] };
  }
  if ('startDay' in effect) {
    if (!weeksActive(content, state) || (state.day ?? 0) > 0 || state.dayPending !== undefined) return state;
    return { ...state, dayPending: 'start' };
  }
  if ('endDay' in effect) {
    if (!weeksActive(content, state) || state.dayPending !== undefined || isShowNight(content, state)) return state;
    return { ...state, dayPending: 'end' };
  }
  if ('sleep' in effect) {
    return state.dayPending === 'eve' ? { ...state, dayPending: 'sleep' } : state;
  }
  if ('expression' in effect) {
    const who = holder(content, state, effect.by);
    if (who !== null) events.push({ type: 'expressed', who, expression: effect.expression });
    return state;
  }
  // A `say` may carry a gesture of its own (schema 1.42): it is a line, not a gesture effect.
  if ('gesture' in effect && !('say' in effect)) {
    const who = holder(content, state, effect.by);
    if (who !== null) events.push({ type: 'gestured', who, gesture: effect.gesture });
    return state;
  }
  if ('perform' in effect) {
    // A part of the scene that sings along (the stadium's crowd, schema 1.92) performs as well as a character.
    const who = holder(content, state, effect.by) ?? sceneSinger(content, state, effect.by);
    if (who !== null) events.push({ type: 'performed', who, perform: effect.perform });
    return state;
  }
  if ('face' in effect) {
    const who = holder(content, state, effect.by);
    if (who !== null) events.push({ type: 'faced', who, toward: effect.face });
    return state;
  }
  if ('hold' in effect || 'putAway' in effect) {
    const who = holder(content, state, effect.by);
    if (who === null) return state;
    const object = 'hold' in effect ? content.objects[effect.hold] : undefined;
    events.push({
      type: 'held',
      who,
      model: object ? object.model : null,
      ...('hold' in effect && object && { object: effect.hold }),
      ...('hold' in effect && effect.state !== undefined && { state: effect.state }),
    });
    return state;
  }
  if ('hide' in effect) {
    if (state.hidden) return state;
    const standing = standUp(state, events);
    events.push({ type: 'playerHidden' });
    return { ...standing, hidden: true, walk: null };
  }
  if ('sit' in effect && effect.by !== undefined) {
    const who = holder(content, state, effect.by);
    const taken =
      state.seated === effect.sit ||
      roomOf(content, state.room).hotspots.some(
        (h) => h.id !== who && 'entity' in h.target && h.target.seat === effect.sit && isPresent(content, state, h),
      );
    if (who !== null && !taken) events.push({ type: 'sat', seat: effect.sit, who });
    return state;
  }
  if ('stand' in effect && effect.by !== undefined) {
    const who = holder(content, state, effect.by);
    if (who !== null) events.push({ type: 'stood', who });
    return state;
  }
  if ('sit' in effect) return sitDown(content, state, effect.sit, events);
  if ('lie' in effect) return sitDown(content, state, effect.lie, events, { stay: effect.stay, allow: effect.allow ?? [] });
  if ('stand' in effect) return standUp(state, events);
  if ('propState' in effect) {
    events.push({ type: 'propStateChanged', at: effect.at, state: effect.propState });
    return state;
  }
  if ('show' in effect) {
    let next = state;
    if (effect.at) {
      const { floor, space } = walkingIn(content, state.room);
      const at = space.from(nearestWalkable(space.to(effect.at), floor));
      events.push({ type: 'moved', at });
      next = { ...next, at };
    }
    if (next.hidden) {
      events.push({ type: 'playerShown' });
      next = { ...next, hidden: false };
    }
    // Put there, not walking there: they stand once they are.
    if (effect.at) events.push({ type: 'arrived' });
    return next;
  }
  if ('say' in effect) {
    return say(content, state, effect.say, effect.by ?? 'player', events, effect);
  }
  if ('goTo' in effect) {
    // In through a door of the room arrived in (schema 1.40): to `at`, or the door's `walkTo`; onto a map, by the pin of the place left.
    const door = effect.via !== undefined ? content.rooms[effect.goTo]?.hotspots.find((h) => h.id === effect.via && h.door) : undefined;
    const at = effect.at ?? door?.walkTo ?? pinOf(content, effect.goTo, state.room)?.walkTo;
    const gone = go(content, state, at ? { room: effect.goTo, at } : { room: effect.goTo }, events);
    if (door && gone.room === effect.goTo) events.push({ type: 'wentThrough', who: 'player', door: door.id, way: 'in', front: { ...door.walkTo } });
    return gone;
  }
  if ('goBack' in effect) {
    const world = worldOf(content, state.room);
    // "Put phone away" on the phone's own screen leaves Online, even when it was opened from a
    // room there; the phone button (no hotspot) goes back to that room instead.
    if ((hotspot || !state.back || state.back.room === state.room) && worldMapOf(content, world) === state.room && world.id !== 'street') {
      return intoWorld(content, state, 'street', events);
    }
    return go(content, state, state.back ?? { room: world.start }, events);
  }
  // The content validators keep `pickUp` in hotspots' interactions.
  if ('pickUp' in effect) return hotspot ? pickUp(state, effect.pickUp, hotspot, events) : state;
  if ('give' in effect) return give(state, effect.give, events);
  if ('take' in effect) return take(state, effect.take, events);
  if ('wear' in effect) return wear(state, effect.wear, events);
  if ('takeOff' in effect) return takeOff(state, effect.takeOff, events);
  if ('gather' in effect) return gather(state, effect.gather, events);
  if ('set' in effect) {
    return {
      ...state,
      flags: { ...state.flags, [effect.set]: effect.to },
      stamps: withStamp(state.stamps, 'flags', effect.set, stampNow(content, state)),
    };
  }
  if ('changeStat' in effect) return changeStat(content, state, effect.changeStat, changeStatAmount(content, state, effect.by), events);
  if ('join' in effect) return join(content, state, effect.join, effect.as, events);
  if ('leave' in effect) return leaveBand(content, state, effect.leave, events);
  if ('reachGoal' in effect) return reachGoal(content, state, effect.reachGoal, events, []);
  if ('addGoal' in effect) return addGoal(content, state, effect.addGoal, events);
  if ('chat' in effect) {
    events.push({ type: 'chatStarted', character: effect.chat });
    return talkedTo(content, { ...state, chat: effect.chat }, effect.chat);
  }
  // A chart only opens from runEffects, which waits on it.
  if ('showRanking' in effect) return state;
  if ('closeChat' in effect) return closeChat(state, events);
  const { showing, ...talking } = endChat(state, events);
  events.push({ type: 'conversationStarted', character: effect.talk, ...(showing !== undefined && { item: showing }) });
  return talkedTo(content, { ...talking, talking: effect.talk }, effect.talk);
}

/**
 * A `sing`: the song's verses, or with no song composed, the effect's own line, each said by the
 * player and held up while it is. Those after a `compose` wait for its song.
 */
function singing(effects: readonly Effect[], state: GameState): readonly Effect[] {
  if (!effects.some((e) => 'sing' in e)) return effects;
  let composing = false;
  return effects.flatMap((effect): Effect[] => {
    composing ||= 'compose' in effect;
    if (!('sing' in effect) || composing) return [effect];
    const latest = state.songs?.at(-1) ?? state.song;
    const duet = effect.with;
    if (duet !== undefined) {
      // A duet (schema 1.82): a line each in turn, the player first, both singing throughout.
      const lines = latest ? latest.lines.map((line) => `"${line}"`) : [effect.sing];
      return [
        { perform: 'sing' },
        { perform: 'sing', by: duet },
        ...lines.flatMap((line, i): Effect[] => [i % 2 === 1 ? { say: line, by: duet } : { say: line }, { wait: speechMs(line) }]),
        { perform: null },
        { perform: null, by: duet },
      ];
    }
    const all = latest ? verses(latest.lines) : [effect.sing];
    // A chorus (schema 1.92) is the song's last verse only.
    const lines = effect.chorus ? all.slice(-1) : all;
    const along = effect.along;
    // Sung along (schema 1.92): the crowd, or whoever `along` is, sings with the player, and keeps
    // singing after the lines, until a `perform` of null for it or the room changes; a chorus it
    // sings back, its lines its own, while the player sings on.
    const by = along !== undefined && effect.chorus ? { by: along } : {};
    return [
      { perform: 'sing' },
      ...(along === undefined ? [] : [{ perform: 'sing', by: along } as const]),
      ...lines.flatMap((line): Effect[] => [{ say: line, ...by }, { wait: speechMs(line) }]),
      { perform: null },
    ];
  });
}

/**
 * A `compose` begins: the song's candidates come into the room at its spots, and the effects
 * after it wait in `composing` until the song is composed.
 */
function compose(
  content: Content,
  state: GameState,
  effect: Compose,
  rest: readonly Effect[],
  hotspot: Hotspot | null,
  events: GameEvent[],
): { state: GameState; stop: boolean } {
  const room = roomOf(content, state.room);
  const candidates = effect.memories
    ? memoryCandidates(content, state, state.room, effect)
    : (() => {
        // Who already stands in the room, by a hotspot of its own, isn't drawn twice.
        const standing = new Set(
          room.hotspots.filter((h) => h.memory === undefined && isPresent(content, state, h)).flatMap((h) => {
            const entity = memorable(h);
            return entity === undefined ? [] : [entity];
          }),
        );
        return songCandidates(content, state, state.room, effect, standing);
      })();
  if (effect.memories && candidates.length < effect.compose) {
    const line = withBandName(effect.needMore ?? DEFAULT_NEED_MORE, state.bandName);
    const hushed = hush(state, events);
    events.push({ type: 'said', line, by: 'player' });
    const said: GameState = { ...hushed, saying: { line, by: 'player' } };
    // Skip any `sing` belonging to this skipped compose (up to a later compose), and hold the line
    // up before remaining effects run so a trailing `goBack` or `goTo` never hushes it unseen.
    const after: Effect[] = [];
    let another = false;
    for (const next of rest) {
      if ('compose' in next) another = true;
      if (!another && 'sing' in next) continue;
      after.push(next);
    }
    if (after.length > 0) {
      return {
        state: {
          ...said,
          cue: { ms: speechMs(line), effects: after, hotspot: hotspot?.id ?? null, line: true },
        },
        stop: true,
      };
    }
    return { state: said, stop: false };
  }
  // Nothing to pick (every essential already stands in the room): no song, and the effects go on.
  if (candidates.length === 0) return { state, stop: false };
  const spots = candidateSpots(effect, candidates);
  const poses = candidatePoses(content, effect, candidates);
  const placed = { ...state.placed };
  for (const id of candidates) {
    const at = spots[id]!;
    placed[`${state.room}/${memoryHotspot(id)}`] = at;
    events.push({ type: 'entityMoved', hotspot: memoryHotspot(id), from: { ...at }, to: { ...at }, ms: 0 });
  }
  return {
    state: {
      ...hush(state, events),
      placed,
      composing: {
        need: Math.min(effect.compose, candidates.length),
        candidates,
        picks: [],
        effects: [...rest],
        hotspot: hotspot?.id ?? null,
        ...(effect.memories && { memories: true as const }),
        ...(effect.quality !== undefined && { quality: effect.quality }),
        ...(effect.onWritten !== undefined && { onWritten: [...effect.onWritten] }),
        ...(Object.keys(poses).length > 0 && { poses }),
      },
    },
    stop: true,
  };
}

/** Clicking a memory in the dream makes the player reminisce and focuses it for "Add to the song". */
function reminisce(content: Content, state: GameState, hotspot: Hotspot, events: GameEvent[]): GameState {
  const composing = state.composing!;
  const id = hotspot.memory!;
  const k = Object.hasOwn(content.knowledge, id) ? content.knowledge[id] : undefined;
  if (!k?.memory) return state;
  const hushed = hush(state, events);
  const line = withBandName(k.memory.reminisce, state.bandName);
  events.push({ type: 'said', line, by: 'player' });
  return {
    ...hushed,
    saying: { line, by: 'player' },
    composing: { ...composing, focused: id },
  };
}

/** Adds or removes a memory in a memories `compose`; once all 3 are added, asks for the song. */
function pickMemory(content: Content, state: GameState, memory: string, events: GameEvent[]): GameState {
  const composing = state.composing;
  if (!composing?.memories || composing.asked || !composing.candidates.includes(memory)) return state;
  const picked = !composing.picks.includes(memory);
  const picks = picked ? [...composing.picks, memory] : composing.picks.filter((id) => id !== memory);
  events.push({ type: 'songPicked', hotspot: memoryHotspot(memory), entity: memory, picked });
  if (picks.length < composing.need) return { ...state, composing: { ...composing, picks } };
  events.push({ type: 'songRequested', picks: [], memories: memorySongPicks(content, picks) });
  return { ...hush(state, events), composing: { ...composing, picks, asked: true } };
}

/** A candidate picked for the song, or picked again to put it back; once the picks are in, the song is asked for. */
function pick(content: Content, state: GameState, hotspot: Hotspot, events: GameEvent[]): GameState {
  const composing = state.composing!;
  const entity = hotspot.memory!;
  const picked = !composing.picks.includes(entity);
  const picks = picked ? [...composing.picks, entity] : composing.picks.filter((id) => id !== entity);
  events.push({ type: 'songPicked', hotspot: hotspot.id, entity, picked });
  if (picks.length < composing.need) return { ...state, composing: { ...composing, picks } };
  events.push({ type: 'songRequested', picks: songPicks(content, state, picks) });
  return { ...state, composing: { ...composing, picks, asked: true } };
}

/** The longest song kept, in lines, and the longest line, in characters. */
const SONG_LINES = 12;
const SONG_LINE_CHARS = 120;

/**
 * The song asked for is composed: from `lines` (and `score` for memories), or without them from
 * the picks by the game itself. The candidates leave, the song is kept (appended to `songs[]`),
 * its quality stat is raised unless it repeats an earlier song's exact three memories, and the
 * effects that waited for it run.
 */
function composed(
  content: Content,
  state: GameState,
  lines: string[] | null,
  score: number | null | undefined,
  reason: string | null | undefined,
  events: GameEvent[],
): GameState {
  const composing = state.composing;
  if (!composing?.asked) return state;
  const given = (lines ?? [])
    .map((line) => line.trim().slice(0, SONG_LINE_CHARS))
    .filter((line) => line.length > 0)
    .slice(0, SONG_LINES);
  const { composing: _, ...rest } = state;
  const on =
    composing.hotspot === null ? null : (roomOf(content, state.room).hotspots.find((h) => h.id === composing.hotspot) ?? null);
  for (const id of composing.candidates) events.push({ type: 'hotspotHidden', hotspot: memoryHotspot(id) });
  // A `compose` started from a room's `onStart` (such as a `write` exit into the dream) has not
  // gone through `countsAsAction` yet; a hotspot interaction with `compose` already stepped.
  const base = composing.hotspot === null ? advanceStep(rest) : rest;

  const onWritten = composing.onWritten ?? [];
  const written =
    onWritten.length === 0
      ? []
      : composing.effects.length > 0 || composing.hotspot === null
        ? paced(onWritten)
        : exchange(onWritten);
  const follow = [...written, ...composing.effects];

  if (composing.memories) {
    const modelOk = given.length > 0 && isValidSongScore(score);
    const pickedMemories = composing.picks.flatMap((id) =>
      Object.hasOwn(content.knowledge, id) && content.knowledge[id]!.memory ? [content.knowledge[id]!.memory!] : [],
    );
    const finalLines = modelOk ? given : fallbackMemorySong(content, composing.picks);
    // By what the player can see of the memories (schema 1.109), not what the model makes of them.
    const fit = songFit(content, composing.picks);
    const finalScore = fit?.score ?? (modelOk ? score : memoryTagScore(pickedMemories));
    const source: SongSource = modelOk ? 'model' : 'fallback';
    const cleanReason =
      typeof reason === 'string' && reason.trim() && !/\d/.test(reason) ? reason.trim().slice(0, 240) : undefined;
    const finalReason =
      (modelOk && !fit ? cleanReason : undefined) ??
      fallbackSongReason(content, state.known, composing.picks, finalScore);
    const previous = state.songs ?? (state.song ? [state.song] : []);
    const repeat = previous.some((s) => s.memories !== undefined && sameMemories(s.memories, composing.picks));
    const song: Song = {
      picks: [...composing.picks],
      memories: [...composing.picks],
      lines: finalLines,
      score: finalScore,
      source,
      ...(finalReason !== undefined && { reason: finalReason }),
    };
    events.push({ type: 'songComposed', lines: finalLines, score: finalScore, source });
    let next: GameState = { ...base, song, songs: [...previous, song], songsWritten: state.songsWritten + 1 };
    if (composing.quality !== undefined && !repeat) {
      next = changeStat(content, next, composing.quality, finalScore * SONG_QUALITY_FACTOR, events);
    }
    return runEffects(content, next, follow, on, events);
  }

  const song = given.length > 0 ? given : fallbackSong(songPicks(content, state, composing.picks));
  events.push({ type: 'songComposed', lines: song });
  const entry: Song = { picks: [...composing.picks], lines: song };
  const next: GameState = {
    ...base,
    song: entry,
    ...(state.songs !== undefined && { songs: [...state.songs, entry] }),
    songsWritten: state.songsWritten + 1,
  };
  return runEffects(content, next, follow, on, events);
}

/** Who holds or puts away: "player", or the present hotspot of the room that places the character `by`; null for one not there. */
function holder(content: Content, state: GameState, by: CharacterId | undefined): string | null {
  if (by === undefined) return 'player';
  const hotspot = roomOf(content, state.room).hotspots.find(
    (h) => 'entity' in h.target && h.target.entity === by && isPresent(content, state, h),
  );
  return hotspot?.id ?? null;
}

/**
 * A part of the room's scene that performs as `by` does (schema 1.92): a present hotspot on the
 * scene node named after that character, such as the stadium's crowd, which sings along.
 */
function sceneSinger(content: Content, state: GameState, by: CharacterId | undefined): string | null {
  if (by === undefined) return null;
  const hotspot = roomOf(content, state.room).hotspots.find(
    (h) => 'node' in h.target && h.target.node === by && isPresent(content, state, h),
  );
  return hotspot?.id ?? null;
}

/** The conversation is over: the player's input goes to the room again. */
function endTalk(state: GameState): GameState {
  if (state.talking === undefined && state.improv === undefined && state.afterTalk === undefined) return state;
  const { talking, improv: __, afterTalk: ___, ...rest } = state;
  return parted(rest, talking);
}

/** A `closeChat` (schema 1.91): the conversation ends, whatever it was, and its drawer goes; nothing when none is up. */
function closeChat(state: GameState, events: GameEvent[]): GameState {
  if (state.talking === undefined && state.chat === undefined && state.improv === undefined) return state;
  const closed = endChat(endTalk(state), events);
  events.push({ type: 'chatClosed' });
  return closed;
}

/** The player has met `character` (Met.parted): a conversation with it is over. */
function parted(state: GameState, character: string | undefined): GameState {
  if (character === undefined || !Object.hasOwn(state.met, character)) return state;
  const was = state.met[character]!;
  if (was.parted || was.how !== 'talked') return state;
  return { ...state, met: { ...state.met, [character]: { ...was, parted: true } } };
}

/** A `fade`: the view fades out to its colour, kept until it fades in, or fades back in from it. */
function fade(state: GameState, effect: Extract<Effect, { fade: string }>, events: GameEvent[]): GameState {
  const ms = effect.ms ?? FADE_MS;
  if (effect.fade === 'out') {
    const colour = effect.colour ?? 'black';
    events.push({ type: 'faded', fade: 'out', colour, ms });
    return { ...state, fade: colour };
  }
  const { fade: colour = effect.colour ?? 'black', ...rest } = state;
  events.push({ type: 'faded', fade: 'in', colour, ms });
  return rest;
}

/** A view left faded fades back in, as the cutscene that faded it ends. */
function fadeIn(state: GameState, events: GameEvent[]): GameState {
  return state.fade === undefined ? state : fade(state, { fade: 'in' }, events);
}

/** A cutscene's chat is over. */
/**
 * The character an interaction's effects go on to talk or chat with (a `talk`, a `chat`, or a
 * `converse` of a conversation played in the panel), if any: the lines before it lead into that
 * chat, so the UI shows them in its drawer rather than over the speakers. One that closes the chat
 * on the way (a `closeChat` before the talk) leads into none: what comes before the talk plays in
 * the room, where the drawer would hide it, and the chat opens when the talk comes (the cat
 * carrying the glasses back to the bar before the bartender's chat).
 */
function talksTo(content: Content, effects: readonly Effect[]): CharacterId | undefined {
  for (const effect of effects) {
    if ('closeChat' in effect) return undefined;
    if ('talk' in effect) return effect.talk;
    if ('chat' in effect) return effect.chat;
    if ('converse' in effect) {
      const conversation = Object.hasOwn(content.conversations, effect.converse) ? content.conversations[effect.converse] : undefined;
      if (conversation && (effect.play ?? conversation.play ?? 'chat') === 'chat') return conversation.character;
    }
  }
  return undefined;
}

function endChat(state: GameState, events: GameEvent[]): GameState {
  if (state.chat === undefined && state.choosing === undefined && state.saidInChat === undefined) return state;
  if (state.chat !== undefined) events.push({ type: 'chatEnded' });
  // A choice offered and lines spoken in this chat go with the chat.
  const { chat, choosing: __, saidInChat: ___, ...rest } = state;
  return parted(rest, chat);
}

/**
 * A `move`: the player walks (the walk carries them; the cue waits as long), and a placed entity
 * is put where it ends up at once, the renderer showing the trip over `ms`. A hotspot the current
 * room doesn't have moves nothing.
 */
function move(
  content: Content,
  state: GameState,
  effect: Extract<Effect, { move: string }>,
  events: GameEvent[],
): { state: GameState; ms: number } {
  if (effect.move === 'player') {
    const { floor, space, units } = walkingIn(content, state.room);
    let next = standUp(state, events);
    if (effect.from) {
      const at = space.from(nearestWalkable(space.to(effect.from), floor));
      events.push({ type: 'moved', at });
      next = { ...next, at };
    }
    const target = nearestWalkable(space.to(effect.to), floor);
    const around = obstacles(content, next);
    const start = space.to(next.at);
    const corners = walkPath(start, target, floor, around);
    // As long as the walk takes: in a room in metres round its bends, eased in and out (#494).
    const way = units === 'metres' ? smoothPath(start, corners, floor, around, ROUND_RADIUS, space) : corners;
    const length = groundLength(start, way, space);
    // Running (schema 1.63) at the pace a double click runs at (ticks walk with `walk.run`).
    const pace = paceIn(units, 'player') * (effect.run ? RUN_SCALE : 1);
    const ms = units === 'metres' ? easedMs(length, pace) : (length / pace) * 1000;
    return { state: { ...next, walk: { target: space.from(target), then: null, ...(effect.run && { run: true as const }) } }, ms };
  }
  const room = roomOf(content, state.room);
  const hotspot = room.hotspots.find((h) => h.id === effect.move);
  if (!hotspot || !('entity' in hotspot.target)) return { state, ms: 0 };
  const key = `${state.room}/${hotspot.id}`;
  const from = effect.from ?? state.placed[key] ?? hotspot.target.at;
  const walks = Object.hasOwn(content.characters, hotspot.target.entity);
  const space = walkSpace(room.units);
  const [a, b] = [space.to(from), space.to(effect.to)];
  if (!walks) {
    // An object glides straight, as far as it goes on screen, in the room's walk space.
    const ms = (Math.hypot(b.x - a.x, b.y - a.y) / GLIDE_SPEED) * 1000;
    events.push({ type: 'entityMoved', hotspot: hotspot.id, from: { ...from }, to: { ...effect.to }, ms });
    return { state: { ...state, placed: { ...state.placed, [key]: { ...effect.to } } }, ms };
  }
  // A character walks a way on the floor (#494), round its dents and what stands on it (the player
  // too), at its pace measured on the floor (#492); its legs off the floor (in or out of the frame)
  // go straight. The way's ends are as written.
  const metres = room.units === 'metres';
  const way = characterWay(content, state, hotspot.id, a, b);
  const length = groundLength(a, way, space);
  // Running (schema 1.86) as the player runs: RUN_SCALE times the pace.
  const pace = (metres ? NPC_PACE : WALK_SPEED) * (effect.run ? RUN_SCALE : 1);
  const ms = metres ? easedMs(length, pace) : (length / pace) * 1000;
  const via = way.slice(0, -1).map((p) => space.from(p));
  events.push({
    type: 'entityMoved',
    hotspot: hotspot.id,
    from: { ...from },
    to: { ...effect.to },
    ms,
    ...(via.length > 0 ? { via } : {}),
    ...(effect.run ? { run: true as const } : {}),
  });
  return { state: { ...state, placed: { ...state.placed, [key]: { ...effect.to } } }, ms };
}

/**
 * An `enter` or `exit` (schema 1.40): a character of the room walks in through a door, from
 * behind it to its `walkTo` (DOOR_MS) and on to where it goes, or walks to the door's `walkTo` and
 * out through it (DOOR_MS), away for the rest of the visit. How long it takes; 0 for one that
 * isn't there to come or go (its `presentWhen` not holding), or a door that isn't one.
 */
function byDoor(
  content: Content,
  state: GameState,
  effect: Extract<Effect, { enter: string } | { exit: string }>,
  events: GameEvent[],
): { state: GameState; ms: number } {
  const room = roomOf(content, state.room);
  const id = 'enter' in effect ? effect.enter : effect.exit;
  const hotspot = room.hotspots.find((h) => h.id === id);
  const door = room.hotspots.find((h) => h.id === effect.via && h.door);
  if (!hotspot || !('entity' in hotspot.target) || !door) return { state, ms: 0 };
  const key = `${state.room}/${hotspot.id}`;
  const away = state.away ?? [];
  const front = { ...door.walkTo };
  if ('enter' in effect) {
    const rest = away.filter((h) => h !== id);
    const { away: _, ...without } = state;
    const here: GameState = rest.length > 0 ? { ...without, away: rest } : without;
    if (!isPresent(content, here, hotspot)) return { state, ms: 0 };
    events.push({ type: 'wentThrough', who: id, door: door.id, way: 'in', front });
    const moved = move(content, here, { move: id, to: effect.to ?? hotspot.target.at, from: front }, events);
    return { state: moved.state, ms: DOOR_MS + moved.ms };
  }
  if (!isPresent(content, state, hotspot)) return { state, ms: 0 };
  const moved = move(content, state, { move: id, to: front }, events);
  events.push({ type: 'wentThrough', who: id, door: door.id, way: 'out', front });
  // Away for the visit; back where it is placed next time.
  const { [key]: _, ...placed } = moved.state.placed;
  return { state: { ...moved.state, placed, away: [...away, id] }, ms: DOOR_MS + moved.ms };
}

/**
 * The way a character a `move` sends from `a` to `b` (walk space) walks, as corners after `a`, the
 * last `b`: on the floor round its dents and the footprints of the player and everything else that
 * stands there; a leg to or from a point off the floor straight to or from the floor's nearest
 * point; in a room in metres with its bends rounded.
 */
function characterWay(content: Content, state: GameState, hotspot: string, a: FloorPoint, b: FloorPoint): FloorPoint[] {
  const { floor, space, units } = walkingIn(content, state.room);
  if (floor.length < 3) return [{ ...b }];
  const room = roomOf(content, state.room);
  const around = room.hotspots
    .filter((h) => h.id !== hotspot && 'entity' in h.target && !onRounds(state, state.room, h) && !isVisitingHotspot(room, h) && !isFollowing(content, state, h.id) && isPresent(content, state, h))
    .map((h) => standingOn(state, h, space));
  if (!state.hidden) around.push(footprint(space.to(state.at)));
  const onA = insidePolygon(a, floor);
  const onB = insidePolygon(b, floor);
  let way: FloorPoint[];
  if (onA && onB) {
    way = walkPath(a, b, floor, around);
    const last = way.at(-1);
    if (!last || Math.hypot(last.x - b.x, last.y - b.y) > 1e-6) way.push({ ...b });
  } else if (onA || onB) {
    // Out to (or in from) the floor's edge nearest the point off it; straight if nothing is in the way.
    const edge = nearestWalkable(onA ? b : a, floor);
    const inside = onA ? walkPath(a, edge, floor, around) : walkPath(edge, b, floor, around);
    if (inside.length <= 1) way = [{ ...b }];
    else way = onA ? [...inside, { ...b }] : [{ ...edge }, ...inside];
  } else {
    way = [{ ...b }];
  }
  return units === 'metres' ? smoothPath(a, way, floor, around, ROUND_RADIUS, space) : way;
}

/**
 * The player leaves this world where they stand, and comes back to the same spot; its start the
 * first time. A world that is locked, or the one they are in, leaves the state as it is.
 */
function intoWorld(content: Content, state: GameState, id: string, events: GameEvent[]): GameState {
  const world = content.worlds.find((w) => w.id === id);
  const current = roomOf(content, state.room).world;
  if (!world || !isUnlocked(content, state, world) || world.id === current) return state;
  const left = { ...state.journey.left, [current]: { room: state.room, at: { ...state.at } } };
  const place = left[world.id] ?? { room: world.start };
  return arrive(content, { ...state, journey: { ...state.journey, left } }, place, events);
}

/** Why the player can't leave where they are yet, and who says so; null when they can. */
function exitGate(state: GameState): { line: string; by: Parameters<typeof say>[3] } | null {
  if (state.room === 'cookie-bridge' && !state.flags['cookies-accepted']) {
    return {
      line: "Whoa there! You haven't picked a cookie yet — this bridge won't even work without one Strictly Necessary crumb!",
      by: 'cookie-badger',
    };
  }
  if (state.room === 'timeline' && state.act === '3' && !state.goals.includes('find-out')) {
    return { line: 'I should read some more.', by: 'player' };
  }
  return null;
}

/**
 * Opens (or closes when already on it) the current world's map/home screen (e.g. the Phone screen
 * when Online), respecting story locks such as the Cookie-Bridge and Act 3 doomscrolling.
 */
function openWorldMap(content: Content, state: GameState, events: GameEvent[]): GameState {
  const world = worldOf(content, state.room);
  const mapRoom = worldMapOf(content, world);
  if (!mapRoom) return state;
  const cleared = hush(select(state, null, events), events);
  const gate = exitGate(state);
  if (gate) return say(content, cleared, gate.line, gate.by, events);
  if (state.room === mapRoom) {
    return runEffects(content, cleared, [{ goBack: true }], null, events);
  }
  return runEffects(content, cleared, [{ goTo: mapRoom }], null, events);
}

/**
 * The world switcher's button: its first `press` reaction that holds runs instead (schema 1.63),
 * else into the world, whose room then plays its cutscene.
 */
function enterWorld(content: Content, state: GameState, id: string, events: GameEvent[]): GameState {
  if (id !== worldOf(content, state.room).id) {
    const gate = exitGate(state);
    if (gate) {
      const cleared = hush(select(state, null, events), events);
      return say(content, cleared, gate.line, gate.by, events);
    }
  }
  const world = content.worlds.find((w) => w.id === id);
  const press = world && isUnlocked(content, state, world) ? world.press?.find((r) => allHold(content, state, r.when)) : undefined;
  if (press) return runEffects(content, hush(select(state, null, events), events), exchange(press.effects), null, events, 0, 0, state);
  const next = intoWorld(content, state, id, events);
  if (next === state) return state;
  const cutscene = beginning(content, next);
  if (cutscene) return runEffects(content, next, paced(cutscene.effects), null, events, 1);
  events.push({ type: 'saved' });
  return next;
}

/**
 * The pin in `room` that marks the room the player is in, `from`: a hotspot placing an entity (a
 * map pin) that goes to it. Arriving with no `at`, the player stands by it, next to where they are.
 */
function pinOf(content: Content, room: string, from: string): Hotspot | undefined {
  const isWorldMap = worldMapOf(content, worldOf(content, room)) === room;
  return content.rooms[room]?.hotspots.find((h) => (isPin(h) || isWorldMap) && goesTo(h, from));
}

/** Whether a hotspot is a pin on a map: it places an entity, and going to it takes the player to another room. */
function isPin(hotspot: Hotspot): boolean {
  return 'entity' in hotspot.target && hotspot.interactions.some((i) => i.verb === 'go' && i.effects.some((e) => 'goTo' in e));
}

function goesTo(hotspot: Hotspot, room: string): boolean {
  return hotspot.interactions.some((i) => i.verb === 'go' && i.effects.some((e) => 'goTo' in e && e.goTo === room));
}

/**
 * Whether activating `hotspot` (no item selected) just closes what is open, as the map's Close
 * did: its interaction is a `goBack` and nothing else, which happens at once, with no walk first.
 */
function isClose(content: Content, state: GameState, hotspot: Hotspot): boolean {
  const interaction = hotspot.interactions.find((i) => i.item === undefined && interactionAvailable(content, state, i));
  return interaction?.effects.length === 1 && 'goBack' in interaction.effects[0]!;
}

/** Into a room by an exit, the room left becoming where `goBack` returns to. */
function go(content: Content, state: GameState, place: Place, events: GameEvent[]): GameState {
  const movedRoom = place.room !== state.room;
  const back = movedRoom ? { room: state.room, at: { ...state.at } } : state.back;
  const clocked = travelTownClock(state, movedRoom);
  return arrive(content, { ...clocked, back }, place, events);
}

/** Into another room: at `place.at`, or the room's start. Walking, the selection and speech end. */
function arrive(content: Content, state: GameState, place: Place, events: GameEvent[]): GameState {
  const room = roomOf(content, place.room);
  const at = { ...(place.at ?? room.start) };
  const from = roomOf(content, state.room).world;
  const next = hush(select(state, null, events), events);
  events.push({ type: 'roomChanged', room: place.room, at });
  if (room.world !== from) events.push({ type: 'worldChanged', world: room.world });
  const visited = next.visited.includes(place.room) ? next.visited : [...next.visited, place.room];
  const { away: _, seated: __, lying: ___, ...entered } = endTalk(endChat(next, events));
  return { ...entered, room: place.room, at, walk: null, visited, placed: backOnRounds(state.placed, place.room, room) };
}

/**
 * Where the entities a `move` left stand, as the room `id` is come into: a character with rounds
 * (`patrol`) there is back on them, since a move ends them for that visit only.
 */
function backOnRounds(placed: GameState['placed'], id: string, room: Room): GameState['placed'] {
  const keys = new Set(room.hotspots.filter((h) => 'entity' in h.target && h.target.patrol).map((h) => `${id}/${h.id}`));
  if (!Object.keys(placed).some((key) => keys.has(key))) return placed;
  return Object.fromEntries(Object.entries(placed).filter(([key]) => !keys.has(key)));
}

/** The item goes into the inventory, and counts as picked up for good. */
function pickUp(state: GameState, item: string, hotspot: Hotspot, events: GameEvent[]): GameState {
  const { carried, pickedUp } = state.inventory;
  events.push({ type: 'pickedUp', item, hotspot: hotspot.id });
  return {
    ...state,
    inventory: {
      carried: carried.includes(item) ? carried : [...carried, item],
      pickedUp: pickedUp.includes(item) ? pickedUp : [...pickedUp, item],
    },
  };
}

function give(state: GameState, item: string, events: GameEvent[]): GameState {
  if (state.inventory.carried.includes(item)) return state;
  events.push({ type: 'itemAdded', item });
  return { ...state, inventory: { ...state.inventory, carried: [...state.inventory.carried, item] } };
}

/** The item goes out of the inventory: dropped or given away, it comes off first if it was worn. */
function take(state: GameState, item: string, events: GameEvent[]): GameState {
  if (!state.inventory.carried.includes(item)) return state;
  const off = takeOff(state, item, events);
  events.push({ type: 'itemRemoved', item });
  return { ...off, inventory: { ...off.inventory, carried: off.inventory.carried.filter((id) => id !== item) } };
}

/** The player puts on a carried item (schema 1.36); one not carried, or worn already, is left as it is. */
function wear(state: GameState, item: string, events: GameEvent[]): GameState {
  const worn = state.worn ?? [];
  if (!state.inventory.carried.includes(item) || worn.includes(item)) return state;
  const now = [...worn, item];
  events.push({ type: 'wore', item, worn: [...now] });
  return { ...state, worn: now };
}

/** The player takes off an item they wear; with nothing left on, `worn` is left out. */
function takeOff(state: GameState, item: string, events: GameEvent[]): GameState {
  if (!(state.worn ?? []).includes(item)) return state;
  const { worn, ...rest } = state;
  const left = worn!.filter((id) => id !== item);
  events.push({ type: 'tookOff', item, worn: [...left] });
  return left.length > 0 ? { ...rest, worn: left } : rest;
}

/** Dream material, for the dream's hotspots that are there once it is gathered. */
function gather(state: GameState, material: string, events: GameEvent[]): GameState {
  if (state.journey.gathered.includes(material)) return state;
  events.push({ type: 'gathered', material });
  return { ...state, journey: { ...state.journey, gathered: [...state.journey.gathered, material] } };
}

/** Keeps the `musicians` stat equal to band size and emits `statChanged` when it moves (#606). */
function syncMusicians(content: Content, state: GameState, events: GameEvent[]): GameState {
  if (!hasMusiciansStat(content)) return state;
  const value = state.band.length;
  const prev = state.stats[MUSICIANS_STAT] ?? 0;
  if (prev === value) return state;
  let next: GameState = { ...state, stats: { ...state.stats, [MUSICIANS_STAT]: value } };
  events.push({ type: 'statChanged', stat: MUSICIANS_STAT, value });
  const sums = sumsOf(content, MUSICIANS_STAT);
  for (const sum of sums) events.push({ type: 'statChanged', stat: sum, value: statValue(content, next, sum) });
  if (value > prev) {
    const at = stampNow(content, next);
    let stamps = withStamp(next.stamps, 'stats', MUSICIANS_STAT, at);
    for (const sum of sums) stamps = withStamp(stamps, 'stats', sum, at);
    next = { ...next, stamps };
  }
  return next;
}

/** The stat changed by `by`, and a `statChanged` for it and for each stat that adds it up. */
function changeStat(content: Content, state: GameState, stat: string, by: number, events: GameEvent[]): GameState {
  // `musicians` is derived from band size (#606): manual changeStat effects cannot drift it.
  if (stat === MUSICIANS_STAT && hasMusiciansStat(content)) return syncMusicians(content, state, events);
  const value = (state.stats[stat] ?? 0) + by;
  let next: GameState = { ...state, stats: { ...state.stats, [stat]: value } };
  // A stat with `plusCarried` (schema 1.93) reads as its own value plus what is carried.
  events.push({ type: 'statChanged', stat, value: statValue(content, next, stat) });
  const sums = sumsOf(content, stat);
  for (const sum of sums) events.push({ type: 'statChanged', stat: sum, value: statValue(content, next, sum) });
  if (by > 0) {
    const at = stampNow(content, next);
    let stamps = withStamp(next.stamps, 'stats', stat, at);
    for (const sum of sums) stamps = withStamp(stamps, 'stats', sum, at);
    // Rehearsing together softens neglect: every bandmate present feels checked in with.
    if (stat === 'practice') {
      for (const member of next.band) stamps = withStamp(stamps, 'talked', member.character, at);
    }
    next = { ...next, stamps };
  }
  return next;
}

/**
 * The character joins the band on the instrument, which the content validators make sure they
 * play, and what they raise playing it is added to the stats; one in the band on another
 * instrument leaves first, taking back what that raised.
 */
function join(content: Content, state: GameState, character: string, instrument: string, events: GameEvent[]): GameState {
  const member = state.band.find((m) => m.character === character);
  if (!playsOf(content, character, instrument) || member?.instrument === instrument) return state;
  const joined = { character, instrument };
  let next = member ? raise(content, state, member, -1, events) : state;
  next = raise(content, next, joined, 1, events);
  events.push({ type: 'joinedBand', character, instrument });
  next = { ...next, band: member ? next.band.map((m) => (m === member ? joined : m)) : [...next.band, joined] };
  // A new member settles in from now (#608); switching instruments keeps their old stamp.
  if (!member) next = { ...next, stamps: withStamp(next.stamps, 'joined', character, stampNow(content, next)) };
  // The band shows its members by name, so a stranger who joins is named (schema 1.70, `named`).
  if (!isNamed(content, next, character)) {
    next = { ...next, named: [...(next.named ?? []), character] };
    events.push({ type: 'named', character });
  }
  return syncMusicians(content, next, events);
}

/** The character leaves the band, if they are in it, and what they raised is taken back. */
function leaveBand(content: Content, state: GameState, character: string, events: GameEvent[]): GameState {
  const member = state.band.find((m) => m.character === character);
  if (!member) return state;
  let next = raise(content, state, member, -1, events);
  events.push({ type: 'leftBand', character });
  const band = next.band.filter((m) => m !== member);
  let bandPositions = next.bandPositions;
  if (bandPositions && Object.hasOwn(bandPositions, character)) {
    const { [character]: _, ...remaining } = bandPositions;
    bandPositions = Object.keys(remaining).length > 0 ? remaining : undefined;
  }
  const { bandPositions: _prevPos, ...withoutPos } = next;
  next = { ...withoutPos, band, ...(bandPositions ? { bandPositions } : {}) };
  next = { ...next, stamps: withStamp(next.stamps, 'left', character, stampNow(content, next)) };
  return syncMusicians(content, next, events);
}

/** What a band member raises playing their instrument, added to the stats (`sign` 1) or taken back (-1). */
function raise(content: Content, state: GameState, member: BandMember, sign: 1 | -1, events: GameEvent[]): GameState {
  const raises = playsOf(content, member.character, member.instrument)?.raises ?? [];
  return raises.reduce((next, { stat, by }) => changeStat(content, next, stat, sign * by, events), state);
}

/**
 * A goal of the current act, added first if it was hidden; a goal of another act, or one already
 * reached, does nothing. Each parent whose children are now all reached is reached too, child
 * first, upward. The goals each of them `opens` are then added, and the effects of each one's
 * first `onReach` reaction whose conditions hold, chosen now, go into `onReach`, in the order they
 * were reached, for the caller to run. Once that settles, reaching the act's last top-level goal
 * starts the first next act whose conditions hold: its goals are kept in `pastGoals`, and the new
 * act's `onStart` goes into `opening`, for the caller to run after the rest of its effects.
 */
function reachGoal(
  content: Content,
  state: GameState,
  goal: string,
  events: GameEvent[],
  onReach: Effect[],
  opening: Effect[] = [],
): GameState {
  const placed = placedGoal(content, state, goal);
  if (!placed || state.goals.includes(goal)) return state;
  const goals = [...state.goals, goal];
  events.push({ type: 'goalReached', goal });
  let child = placed.goal;
  for (const parent of [...placed.above].reverse()) {
    if (goals.includes(parent.id) || !parent.goals?.every((g) => goals.includes(g.id))) break;
    goals.push(parent.id);
    events.push({ type: 'goalReached', goal: parent.id, completedBy: child.id });
    child = parent;
  }
  let reached: GameState = stampShownGoals(
    content,
    state,
    { ...state, goals, addedGoals: [...state.addedGoals, ...unadded(state, placed)] },
  );
  // What the goals just reached open, each added as an addGoal would, in the order they were reached.
  const tree = goalTree(actOf(content, state.act));
  const just = goals.slice(state.goals.length).flatMap((id) => tree.find((p) => p.goal.id === id)?.goal ?? []);
  for (const { opens } of just) {
    for (const open of opens ?? []) reached = addGoal(content, reached, open, events);
  }
  for (const { onReach: reactions } of just) {
    const reaction = reactions?.find(({ when }) => allHold(content, reached, when));
    if (reaction) onReach.push(...reaction.effects);
  }
  const act = actOf(content, state.act);
  if (!act.goals.every((g) => goals.includes(g.id))) return reached;
  const next = act.next?.find(({ when }) => allHold(content, reached, when));
  if (!next) return reached;
  events.push({ type: 'actStarted', act: next.act });
  opening.push(...(actOf(content, next.act).onStart ?? []));
  // The goals of the act that is over still count (#479); stamp the new act's initially shown goals (#538).
  const switched: GameState = {
    ...reached,
    act: next.act,
    goals: [],
    addedGoals: [],
    pastGoals: [...(state.pastGoals ?? []), ...goals],
  };
  return stampActShown(content, unseenBefore(content, switched, reached));
}

/**
 * A hidden goal of the current act is shown, with the hidden goals above it; a goal already
 * shown, or of another act, does nothing.
 */
function addGoal(content: Content, state: GameState, goal: string, events: GameEvent[]): GameState {
  const placed = placedGoal(content, state, goal);
  if (!placed || isGoalShown(state, placed)) return state;
  events.push({ type: 'goalAdded', goal });
  return stampShownGoals(content, state, { ...state, addedGoals: [...state.addedGoals, ...unadded(state, placed)] });
}

/** Stamp any goals of the current act that just became shown between `before` and `after` (#538). */
function stampShownGoals(content: Content, before: GameState, after: GameState): GameState {
  const act = content.acts.find((a) => a.id === after.act);
  if (!act) return after;
  const at = stampNow(content, after);
  let stamps = after.stamps;
  for (const placed of goalTree(act)) {
    if (!isGoalShown(before, placed) && isGoalShown(after, placed)) {
      stamps = withStamp(stamps, 'shown', placed.goal.id, at);
    }
  }
  return stamps === after.stamps || stamps === undefined ? after : { ...after, stamps };
}

/** Stamp all initially visible goals of `state.act` when an act starts (#538). */
function stampActShown(content: Content, state: GameState): GameState {
  const act = content.acts.find((a) => a.id === state.act);
  if (!act) return state;
  const at = stampNow(content, state);
  let stamps = state.stamps;
  for (const placed of goalTree(act)) {
    if (isGoalShown(state, placed)) stamps = withStamp(stamps, 'shown', placed.goal.id, at);
  }
  return stamps === state.stamps || stamps === undefined ? state : { ...state, stamps };
}

/**
 * Finalize closing `week` (#570, #571): validate the director proposal (falling back to the seeded
 * fallback if null/malformed), raise `week` and stamp it, apply the ordered results hook effects
 * (`onClose` reactions + validated director moves) ONCE, save the result before showing the news
 * screen, and emit `weekClosed` + `saved`.
 */
function finalizeWeekClose(
  content: Content,
  state: GameState,
  week: number,
  proposal: WeekDirectorProposal | null,
  after: Effect[],
  events: GameEvent[],
): GameState {
  // Guard: never apply the same week twice (reload-safe).
  if ((state.weekResults ?? []).some((r) => r.week === week)) {
    const { weekClosing: _, ...rest } = state;
    return rest;
  }
  const { moves, news, source } = decideWeek(content, state, week, proposal);
  const result: WeekResult = {
    week,
    moves,
    news: news.map((line) => withBandName(line, state.bandName)),
    source,
    seen: false,
  };

  // Collect ordered results-hook effects: content `onClose` reactions whose `when` holds, then director moves.
  const onCloseEffects: Effect[] = (content.weeks?.onClose ?? [])
    .filter(({ when }) => allHold(content, state, when))
    .flatMap((r) => r.effects);
  const moveEffects = directorEffects(moves, state.stats);

  // Raise week and stamp it, record the saved result BEFORE showing the news screen.
  const { weekClosing: _, ...withoutClosing } = state;
  const days = content.weeks?.unit === 'days';
  const raised: GameState = {
    ...withoutClosing,
    week: week + 1,
    weekStartStep: state.steps,
    // Counting days, the show is the last day's evening: that day ends once the news is dismissed, and
    // the next week starts the following morning with all its days (#604). Not counting days, as before.
    weekStartDay: days ? (state.day ?? 0) + 1 : (state.day ?? 0),
    ...(days && { dayPending: 'end' as const }),
    weekResults: [...(state.weekResults ?? []), result],
  };

  // Apply hook effects once; any non-immediate trailing effects wait in `after` until dismissed.
  // Settle against `state` (before the week advanced) so `showNight`-gated hotspots update cleanly.
  const hookEffects = [...onCloseEffects, ...moveEffects];
  const applied =
    hookEffects.length > 0
      ? runEffects(content, raised, hookEffects, null, events, 0, 0, state)
      : settle(content, state, raised, events, roomOf(content, state.room));

  // What the crowd saw is the band as it played, before the week's effects; the climb is what they did to the chart.
  const recap = showNightRecap({
    freshSongLine: state.flags['new-song-fresh'] === true ? featuredSongLine(state.song) : null,
    streetBuzz: state.stats['street-buzz'] ?? 0,
    looks: state.stats['looks'] ?? 0,
    bandSize: state.band.length,
    climbed: climbedChart(content, state, applied),
  });
  const finalResult: WeekResult =
    recap.length > 0
      ? { ...result, recap: recap.map((line) => withBandName(line, applied.bandName)) }
      : result;
  const finalResults = (applied.weekResults ?? []).map((r) => (r.week === week ? finalResult : r));

  const shown: GameState = {
    ...applied,
    weekResults: finalResults,
    weekClosing: { week, status: 'showing', result: finalResult, after },
  };
  events.push({ type: 'weekClosed', week, result: finalResult }, { type: 'saved' });
  return shown;
}

/**
 * Runs a pending `startDay` or `endDay` once the current reaction, cutscene, conversation,
 * compose, board, walk, or week-close finishes (#604).
 *
 * While `dayPending === 'end'` (`dayOver`) or `weekActionsLeft === 0` (`showNight`), triggers,
 * deals and interactions whose effects include `endDay` are unavailable so at most one big day
 * action can run per day and none can burn extra days on show night.
 */
function runPendingDay(content: Content, state: GameState, events: GameEvent[]): GameState {
  const pending = state.dayPending;
  // The eve before show night waits for a `sleep` effect, however long the player plays it.
  if (!pending || pending === 'eve' || playing(state)) return state;
  const { dayPending: _, ...withoutPending } = state;
  const weeks = content.weeks;
  if (!weeks || !weeksActive(content, withoutPending)) {
    return withoutPending;
  }
  const dayConfig = weeks.day;
  const filterSafe = (effects: readonly Effect[]): Effect[] =>
    effects.filter((e) => !('endDay' in e) && !('startDay' in e));

  if (pending === 'start') {
    if ((withoutPending.day ?? 0) > 0) return withoutPending;
    const beforeStart = withoutPending;
    const week = beforeStart.week && beforeStart.week > 0 ? beforeStart.week : 1;
    const startWithEffects = filterSafe(
      (dayConfig?.startWith ?? []).filter(({ when }) => allHold(content, beforeStart, when)).flatMap((r) => r.effects),
    );
    const { townClockMs: _, waking: __, ...cleanStart } = beforeStart;
    const afterStart: GameState = {
      ...cleanStart,
      week,
      day: 1,
      weekStartDay: 1,
      townMinute: TOWN_MORNING_MINUTE,
      ...(dayConfig?.sleep !== undefined && { waking: true as const }),
    };
    const onMorningEffects = filterSafe(
      (dayConfig?.onMorning ?? []).filter(({ when }) => allHold(content, afterStart, when)).flatMap((r) => r.effects),
    );
    events.push({ type: 'dayStarted', day: 1 });
    if (!dayConfig) {
      return settle(content, state, afterStart, events, roomOf(content, afterStart.room));
    }
    const sequence = buildDaySequence(content, dayConfig, startWithEffects, onMorningEffects, false);
    return startDaySequence(content, state, afterStart, sequence, events);
  }

  if (isShowNight(content, withoutPending)) {
    return withoutPending;
  }
  const beforeEnd = withoutPending;
  const week = beforeEnd.week && beforeEnd.week > 0 ? beforeEnd.week : 1;
  const onEndEffects = filterSafe(
    (dayConfig?.onEnd ?? []).filter(({ when }) => allHold(content, beforeEnd, when)).flatMap((r) => r.effects),
  );
  const nextDay = (beforeEnd.day ?? 0) + 1;
  const eve = dayConfig?.eve;
  if (eve && pending === 'end' && isShowNight(content, { ...beforeEnd, day: nextDay })) {
    // The day that brings show night ends on the eve, played where it is (1.72), not in sleep.
    const atEve: GameState = { ...beforeEnd, dayPending: 'eve' };
    const onArrive = filterSafe(
      (eve.onArrive ?? []).filter(({ when }) => allHold(content, beforeEnd, when)).flatMap((r) => r.effects),
    );
    events.push({ type: 'eveStarted', day: beforeEnd.day ?? 0 });
    return startDaySequence(content, state, atEve, buildEveSequence(dayConfig, eve, onArrive), events);
  }
  const { townClockMs: _endClockMs, waking: _endWaking, ...cleanEnd } = beforeEnd;
  const afterEnd: GameState = {
    ...cleanEnd,
    week,
    day: nextDay,
    townMinute: TOWN_MORNING_MINUTE,
    ...(dayConfig?.sleep !== undefined && { waking: true as const }),
  };
  const onMorningEffects = filterSafe(
    (dayConfig?.onMorning ?? []).filter(({ when }) => allHold(content, afterEnd, when)).flatMap((r) => r.effects),
  );
  events.push({ type: 'dayEnded', day: nextDay });
  if (!dayConfig) {
    return settle(content, state, afterEnd, events, roomOf(content, afterEnd.room));
  }
  const sequence = buildDaySequence(content, dayConfig, onEndEffects, onMorningEffects, pending === 'end');
  return startDaySequence(content, state, afterEnd, sequence, events);
}

/** The eve's evening (1.72): the end line, a fade to the eve's room, and its `onArrive` there. */
function buildEveSequence(day: WeekDayConfig, eve: WeekDayEve, onArrive: readonly Effect[]): Effect[] {
  const fadeOpts = day.fadeMs !== undefined ? { ms: day.fadeMs } : {};
  return [
    ...paced(day.endLine !== undefined ? [{ say: day.endLine }] : []),
    { fade: 'out', ...fadeOpts },
    { goTo: eve.room, ...(eve.at !== undefined && { at: eve.at }) },
    { fade: 'in', ...fadeOpts },
    ...exchange(onArrive),
  ];
}

/** How long the protagonist lies in bed after the view fades in on a morning, before getting up (schema 1.96). */
export const WAKE_MS = 1500;
/** How long they take to stand up from it (`stand_up` runs 0.75 s), before they walk to where the day starts. */
export const GET_UP_MS = 900;

function buildDaySequence(
  content: Content,
  day: WeekDayConfig,
  beforeSleepEffects: readonly Effect[],
  onMorningEffects: readonly Effect[],
  includeEndLine: boolean,
): Effect[] {
  const evening: Effect[] = [
    ...(includeEndLine && day.endLine !== undefined ? [{ say: day.endLine }] : []),
    ...beforeSleepEffects,
  ];
  const fadeOpts = day.fadeMs !== undefined ? { ms: day.fadeMs } : {};
  // Asleep on the seat `lie` (schema 1.96): the view fades in on the protagonist lying there, and they get up.
  const lie = day.sleep?.lie;
  const at = day.sleep?.at;
  // Beside the bed: where its hotspot is walked to, so they get up there and walk from it to `at`.
  const bedside =
    day.sleep !== undefined && lie !== undefined
      ? content.rooms[day.sleep.room]?.hotspots.find((h) => 'node' in h.target && h.target.node === lie)?.walkTo
      : undefined;
  const wakeAt = bedside ?? at;
  const sleep: Effect[] = [
    { fade: 'out', ...fadeOpts },
    ...(day.sleep !== undefined ? [{ goTo: day.sleep.room, ...(wakeAt !== undefined && { at: wakeAt }) }] : []),
    ...(lie !== undefined ? [{ lie }] : []),
    { fade: 'in', ...fadeOpts },
  ];
  const morning: Effect[] = [
    // Up out of bed, and a walk to where the day starts (the sleep spot's `at`).
    ...(lie !== undefined
      ? [
          { wait: WAKE_MS },
          { stand: true as const },
          { wait: GET_UP_MS },
          ...(at !== undefined ? [{ move: 'player' as const, to: at }] : []),
        ]
      : []),
    ...(day.morningLine !== undefined ? [{ say: day.morningLine }] : []),
    ...onMorningEffects,
  ];
  return [...paced(evening), ...sleep, ...exchange(morning)];
}

function startDaySequence(
  content: Content,
  before: GameState,
  next: GameState,
  sequence: readonly Effect[],
  events: GameEvent[],
): GameState {
  if (sequence.length === 0) {
    return settle(content, before, next, events, roomOf(content, next.room));
  }
  if (next.saying !== null && events.some((e) => e.type === 'said')) {
    return settle(
      content,
      before,
      { ...next, cue: { ms: speechMs(next.saying.line), effects: [...sequence], hotspot: null, line: true } },
      events,
      roomOf(content, next.room),
    );
  }
  return runEffects(content, next, sequence, null, events, 0, 0, before);
}

/** The hidden goals, the goal and those above it, that aren't added yet. */
function unadded(state: GameState, { goal, above }: PlacedGoal): string[] {
  return [...above, goal].filter((g) => g.hidden && !state.addedGoals.includes(g.id)).map((g) => g.id);
}

/** The goal in the current act's tree. */
function placedGoal(content: Content, state: GameState, goal: string): PlacedGoal | undefined {
  return goalTree(actOf(content, state.act)).find((placed) => placed.goal.id === goal);
}

/**
 * What the player walks round in the current room: the footprint of each character and prop a
 * present hotspot places, where it stands now (a `move` may have taken it elsewhere), in the
 * room's walk space.
 */
function obstacles(content: Content, state: GameState): FloorPoint[][] {
  const room = roomOf(content, state.room);
  const space = walkSpace(room.units);
  return room.hotspots
    // A character on its rounds, serving, or coming and going is not where its hotspot stands it: the player walks past it.
    .filter((h) => 'entity' in h.target && !onRounds(state, state.room, h) && !h.target.serves && !isVisitingHotspot(room, h) && !isFollowing(content, state, h.id) && isPresent(content, state, h))
    .map((h) => standingOn(state, h, space));
}

/**
 * The floor a placed entity of the current room stands on, in the walk space: its footprint where
 * it stands now, a seated character's bigger, over its knees and the seat's front (#495).
 */
function standingOn(state: GameState, h: Hotspot, space: WalkSpace): FloorPoint[] {
  const target = h.target as { at: FloorPoint; pose?: string; seat?: string };
  const seated = (isSeatedPose(target.pose) || target.seat !== undefined) && !Object.hasOwn(state.placed, `${state.room}/${h.id}`);
  return footprint(space.to(placedAt(state, state.room, h.id, target.at)), seated ? SEATED_FOOTPRINT : 1);
}

/**
 * How far from a character the player stops to talk with it or deal with it, at the least: in
 * metres, or scene pixels. Owner (2026-12-09): "keep distance between the characters when they are
 * chatting"; many rooms' `walkTo`s are under half a metre from the character.
 */
export const CHAT_DISTANCE = { metres: 1.0, scene: 125 } as const;
/**
 * Picks the optimal spot for the player to stand when talking to or dealing with a character
 * hotspot: stays put if already within talking distance and unobstructed, else prefers `beside`
 * (for a moving character) or `apartFrom(walkTo)` (for a static one) when clear, and otherwise
 * searches the walkable floor around the character for the closest unobstructed sightline clear of
 * static and dynamic bystanders.
 */
function talkingSpot(
  content: Content,
  state: GameState,
  hotspot: Hotspot,
  near: FloorPoint | undefined,
  bystanders?: readonly FloorPoint[],
): FloorPoint {
  const room = roomOf(content, state.room);
  const { floor, space, units } = walkingIn(content, state.room);
  const targetAt = near ?? placedAt(state, state.room, hotspot.id, (hotspot.target as { at: FloorPoint }).at);
  const preferred =
    near !== undefined
      ? beside(content, state, near)
      : apartFrom(content, state, hotspot, clearOfCharacters(content, state, hotspot.walkTo));
  const around = obstacles(content, state).filter((o) => !insideObstacle(space.to(state.at), o));
  const blockers: FloorPoint[] = [];
  for (const h of room.hotspots) {
    if (h.id === hotspot.id || !('entity' in h.target) || !content.characters[h.target.entity]) continue;
    if (onRounds(state, state.room, h) || h.target.serves || isVisitingHotspot(room, h) || isFollowing(content, state, h.id) || !isPresent(content, state, h)) continue;
    blockers.push(placedAt(state, state.room, h.id, h.target.at));
  }
  if (bystanders) blockers.push(...bystanders);
  return optimizeTalkSpot({
    playerAt: state.at,
    targetAt,
    preferred,
    gap: CHAT_DISTANCE[units],
    floor,
    around,
    space,
    blockers,
    allowStay: true,
  }).at;
}

/** How far from a character on its rounds the player stops to deal with it. */
const BESIDE = CHAT_DISTANCE;

/**
 * Where the player stops to deal with the character of `hotspot`, where its `walkTo` is `to` (room
 * units): there, if that is CHAT_DISTANCE from where the character stands now; else as far out on
 * the same side (or the player's side, `to` being on it), at the nearest point of the floor that
 * nothing stands on. Any other hotspot's `to` as it is.
 */
function apartFrom(content: Content, state: GameState, hotspot: Hotspot, to: FloorPoint): FloorPoint {
  if (!('entity' in hotspot.target) || !content.characters[hotspot.target.entity]) return to;
  const { floor, space, units } = walkingIn(content, state.room);
  const at = placedAt(state, state.room, hotspot.id, hotspot.target.at);
  const gap = CHAT_DISTANCE[units];
  const away = (p: FloorPoint) => Math.hypot(p.x - at.x, p.y - at.y);
  if (away(to) >= gap - 1e-6) return to;
  const around = obstacles(content, state).filter((o) => !insideObstacle(space.to(state.at), o));
  const out = (from: FloorPoint): FloorPoint | null => {
    const d = away(from);
    if (d < 1e-6) return null;
    const spot = { x: at.x + ((from.x - at.x) / d) * gap, y: at.y + ((from.y - at.y) / d) * gap };
    return space.from(nearestFree(space.to(spot), floor, around));
  };
  // Out along the way its walkTo lies, else towards the player, else the one furthest from it.
  const tries = [out(to), out(state.at), to].filter((p): p is FloorPoint => p !== null);
  return tries.find((p) => away(p) >= 0.95 * gap) ?? tries.reduce((best, p) => (away(p) > away(best) + 1e-6 ? p : best));
}

/**
 * Where the player stops to deal with a character on its rounds that stands at `near` (room
 * units): BESIDE it, on the player's side, at the nearest point of the floor that nothing stands on.
 */
function beside(content: Content, state: GameState, near: FloorPoint): FloorPoint {
  const { floor, space } = walkingIn(content, state.room);
  const units = roomOf(content, state.room).units;
  const dx = state.at.x - near.x;
  const dy = state.at.y - near.y;
  const apart = Math.hypot(dx, dy);
  // Standing on it already: from the front, the camera's side (+y in either units).
  const [ux, uy] = apart > 1e-6 ? [dx / apart, dy / apart] : [0, 1];
  const gap = BESIDE[units];
  const spot = { x: near.x + ux * gap, y: near.y + uy * gap };
  const around = obstacles(content, state).filter((o) => !insideObstacle(space.to(state.at), o));
  return space.from(nearestFree(space.to(spot), floor, around));
}

/**
 * A walk-to point pushed out of any character's footprint it lies in (#495), to the nearest point
 * of the floor clear of them all, so the player doesn't stand in a seated character's lap; any
 * other point as it is.
 */
function clearOfCharacters(content: Content, state: GameState, point: FloorPoint): FloorPoint {
  const { floor, space } = walkingIn(content, state.room);
  const at = space.to(point);
  const room = roomOf(content, state.room);
  const characters = room.hotspots
    .filter((h) => 'entity' in h.target && Boolean(content.characters[h.target.entity]))
    .filter((h) => !onRounds(state, state.room, h) && !(h.target as { serves?: unknown }).serves && !isVisitingHotspot(room, h) && !isFollowing(content, state, h.id) && isPresent(content, state, h))
    .map((h) => standingOn(state, h, space));
  if (!characters.some((o) => insideObstacle(at, o))) return point;
  const around = obstacles(content, state).filter((o) => !insideObstacle(space.to(state.at), o));
  return space.from(nearestFree(at, floor, around));
}

/** A room's floor where the rules walk it, and that walk space (domain/walkspace.ts, #233). */
function walkingIn(content: Content, room: string): { floor: FloorPoint[]; space: WalkSpace; units: FloorUnits } {
  const { walkable, units } = roomOf(content, room);
  const space = walkSpace(units);
  return { floor: walkable.map((p) => space.to(p)), space, units };
}

/**
 * The arrow keys (`walkToward`): the player walks the way `toward` points in the room's walk space
 * (as the camera sees the floor: x right, y down the screen), to the farthest point straight that
 * way that stays on the floor and clear of what stands on it. A diagonal blocked at once slides
 * along whichever of its two ways is open. No way at all, or `{0, 0}`: a walk of the player's own
 * stops where they are; one to a hotspot goes on.
 */
function walkToward(content: Content, state: GameState, toward: FloorPoint, events: GameEvent[], run?: boolean): GameState {
  const stop = () => {
    if (!state.walk || state.walk.then !== null) return state;
    // The run ends here, so what is left of the walk no longer counts as one.
    const { run: _run, from: _from, ran: _ran, ...walk } = state.walk;
    return walkTo({ ...afterRun(content, state, state.walk), walk }, state.at, null, events);
  };
  const length = Math.hypot(toward.x, toward.y);
  if (length < 1e-9) return stop();
  const { floor, space } = walkingIn(content, state.room);
  if (floor.length < 3) return stop();
  const from = space.to(state.at);
  const around = obstacles(content, state).filter((o) => !insideObstacle(from, o));
  // As far as the floor reaches: no further than across its bounds.
  const xs = floor.map((p) => p.x);
  const ys = floor.map((p) => p.y);
  const span = Math.hypot(Math.max(...xs) - Math.min(...xs), Math.max(...ys) - Math.min(...ys)) + 1;
  const farthest = (dx: number, dy: number): { at: FloorPoint; far: number } => {
    const along = (d: number) => ({ x: from.x + dx * d, y: from.y + dy * d });
    // A straight way out of a point is blocked from some distance on, and stays blocked: halve it.
    let [near, far] = [0, span];
    if (segmentFree(from, along(far), floor, around)) near = far;
    else for (let i = 0; i < 24 && far - near > 0.5; i++) {
      const mid = (near + far) / 2;
      if (segmentFree(from, along(mid), floor, around)) near = mid;
      else far = mid;
    }
    return { at: along(near), far: near };
  };
  const unit = (dx: number, dy: number) => farthest(dx / Math.hypot(dx, dy), dy / Math.hypot(dx, dy));
  let best = unit(toward.x, toward.y);
  /** Less than this far (in walk space) is no way at all. */
  const MIN_STEP = 2;
  if (best.far < MIN_STEP && toward.x !== 0 && toward.y !== 0) {
    const across = unit(toward.x, 0);
    const down = unit(0, toward.y);
    best = across.far >= down.far ? across : down;
  }
  if (best.far < MIN_STEP) return stop();
  return walkTo(select(state, null, events), space.from(best.at), null, events, run);
}

function walkTo(
  state: GameState,
  target: FloorPoint,
  then: NonNullable<GameState['walk']>['then'],
  events: GameEvent[],
  run?: boolean,
): GameState {
  // Already on the way somewhere, the player goes on at the pace they had (#494), not from a standstill.
  const speed = state.walk?.speed;
  const velocity = state.walk?.velocity;
  // Running on, another way or further, it is still the one run, and slowing to a walk doesn't undo it.
  const from = state.walk?.from ?? state.at;
  const ran = hasRun(state.walk, state.at);
  // Seated, they stand up first (schema 1.39).
  const standing = standUp(state, events);
  return {
    // What he overhears goes on as he walks by (`givingWay`, when it doesn't).
    ...(standing.saying?.overheard === undefined ? hush(standing, events) : standing),
    walk: {
      target: { ...target },
      then,
      ...(run ? { run: true as const, from: { ...from } } : {}),
      ...(ran ? { ran: true as const } : {}),
      ...(speed ? { speed } : {}),
      ...(velocity ? { velocity } : {}),
    },
  };
}

/**
 * A click while the player lies (a `lie` effect, schema 1.63): a hotspot it allows runs its
 * interaction where they lie, and anything else keeps them there, saying its `stay` line. A
 * `walkToward` with no way to go (the keys let go) does nothing.
 */
function whileLying(
  content: Content,
  state: GameState,
  command: Extract<Command, { type: 'walk' | 'walkToward' | 'activate' }>,
  events: GameEvent[],
): GameState {
  const lying = state.lying;
  if (!lying) return state;
  if (command.type === 'walkToward' && Math.hypot(command.toward.x, command.toward.y) < 1e-9) return state;
  if (command.type === 'activate') {
    const hotspot = presentHotspot(content, state, command.hotspot);
    if (!hotspot) return state;
    if (lying.allow.includes(hotspot.id)) {
      const item = state.selected;
      return interact(content, { ...hush(select(state, null, events), events), walk: null }, hotspot, item, events);
    }
  }
  if (lying.stay === undefined) return state;
  return runEffects(content, hush(select(state, null, events), events), [{ say: lying.stay }], null, events);
}

/** The player stands up from the seat they sit on, if they sit (schema 1.39). */
function standUp(state: GameState, events: GameEvent[]): GameState {
  if (state.seated === undefined) return state;
  events.push({ type: 'stood' });
  const { seated: _, lying: __, ...standing } = state;
  return standing;
}

/**
 * The player sits on a seat of the room (a `sit` effect, schema 1.39), unless they are out of the
 * scene, already sit there, or a character placed in the room sits on it.
 */
function sitDown(
  content: Content,
  state: GameState,
  seat: string,
  events: GameEvent[],
  lying?: { stay: string | undefined; allow: string[] },
): GameState {
  if (state.hidden || (state.seated === seat && Boolean(state.lying) === Boolean(lying))) return state;
  const taken = roomOf(content, state.room).hotspots.some(
    (h) => 'entity' in h.target && h.target.seat === seat && isPresent(content, state, h),
  );
  if (taken) return state;
  const standing = standUp(state, events);
  if (!lying) {
    events.push({ type: 'sat', seat });
    return { ...standing, seated: seat, walk: null };
  }
  events.push({ type: 'sat', seat, lying: true });
  const { stay, allow } = lying;
  return { ...standing, seated: seat, lying: { ...(stay !== undefined && { stay }), allow }, walk: null };
}

function select(state: GameState, item: string | null, events: GameEvent[]): GameState {
  if (state.selected === item) return state;
  events.push({ type: 'selected', item });
  return { ...state, selected: item };
}

/** A line as it is said now: its `{band}`, stats and the like filled in. */
function filledIn(content: Content, state: GameState, line: string): string {
  return withBandCritique(
    content,
    state,
    withSongText(
      content,
      state,
      withSockets(content, state, withLineup(content, state, withWhereabouts(content, state, withStats(content, state, withBandName(line, state.bandName))))),
    ),
    (id) => memberMoodOf(content, state, id),
  );
}

function say(
  content: Content,
  state: GameState,
  line: string,
  by: Speaker,
  events: GameEvent[],
  body: { gesture?: Gesture; mood?: Mood; to?: CharacterId; stays?: true } = {},
): GameState {
  const text = filledIn(content, state, line);
  events.push({
    type: 'said',
    line: text,
    by,
    ...(body.gesture !== undefined && { gesture: body.gesture }),
    ...(body.mood !== undefined && { mood: body.mood }),
    ...(by === 'player' && body.to !== undefined && { to: body.to }),
    ...(body.stays && { stays: true as const }),
  });
  const norm = by === 'player' && body.to !== undefined ? normalizeChoiceLine(text) : '';
  const saidInChat = norm ? [...(state.saidInChat ?? []), norm] : state.saidInChat;
  return heardFrom(content, { ...state, saying: { line: text, by }, ...(saidInChat !== undefined && { saidInChat }) }, by);
}

/** Hearing a character's line counts as talking with them. */
function heardFrom(content: Content, state: GameState, by: Speaker): GameState {
  return by !== 'player' && Object.hasOwn(content.characters, by) ? talkedTo(content, state, by) : state;
}

/**
 * The cat thinks of the goal to work on now (progress spec, "Thinking of what to do next"): a
 * line over his head, a thought, only while nothing else goes on.
 */
function think(content: Content, state: GameState, n: number, events: GameEvent[]): GameState {
  if (state.walk !== null || occupied(state)) return state;
  const thought = thoughtOf(content, state, n);
  if (thought === undefined) return state;
  const line = withBandName(thought, state.bandName);
  events.push({ type: 'said', line, by: 'player', thought: true });
  return { ...state, saying: { line, by: 'player' } };
}

/**
 * A voice calls from a part of the room (scenes spec, "Voices calling from a part of the room"):
 * the `n`th line in turn of the room's call numbered `index`, while its conditions hold.
 */
function call(content: Content, state: GameState, index: number, n: number, events: GameEvent[]): GameState {
  const voice = content.rooms[state.room]?.calls?.[index];
  if (!voice || occupied(state) || !(voice.when ?? []).every((c) => holds(content, state, c))) return state;
  const line = withBandName(voice.say[n % voice.say.length]!, state.bandName);
  events.push({ type: 'said', line, by: voice.by, call: true });
  return heardFrom(content, { ...state, saying: { line, by: voice.by } }, voice.by);
}

/**
 * Whether the player may overhear the chatter of his room now, as far as the rules know: its
 * conditions hold, all who take part are there, and nothing else has him, nor is he on his way to one of them.
 */
export function canOverhear(content: Content, state: GameState, chatter: RoomChatter): boolean {
  const room = roomOf(content, state.room);
  return (
    !occupied(state) &&
    !setsOffTo(content, state, chatter) &&
    chatterHolds(content, state, chatter) &&
    chatter.between.every((character) =>
      room.hotspots.some((h) => 'entity' in h.target && h.target.entity === character && isPresent(content, state, h)),
    )
  );
}

/**
 * A line the room's characters say to each other (scenes spec, "Overheard chatter"). The player
 * only hears it: it is no talk with them (`heardFrom`). A `once` chatter is spent with its last line.
 */
function overhear(content: Content, state: GameState, id: string, index: number, events: GameEvent[]): GameState {
  const chatter = roomOf(content, state.room).chatter?.find((c) => c.id === id);
  const line = chatter?.lines[index];
  if (!chatter || !line || !canOverhear(content, state, chatter)) return state;
  const text = filledIn(content, state, line.say);
  events.push({ type: 'said', line: text, by: line.by, overheard: true });
  const heard: GameState = { ...state, saying: { line: text, by: line.by, overheard: id } };
  if (!chatter.once || index < chatter.lines.length - 1) return heard;
  events.push({ type: 'saved' });
  return { ...heard, fired: [...heard.fired, chatterKey(state.room, id)] };
}

/** Whether a cutscene, a conversation or a panel has the player: no thought, call or chatter comes in on it. */
function occupied(state: GameState): boolean {
  return (
    state.cue !== null ||
    state.hidden ||
    state.talking !== undefined ||
    state.chat !== undefined ||
    state.improv !== undefined ||
    state.choosing !== undefined ||
    state.board !== undefined ||
    state.article !== undefined ||
    state.complaintsBoard !== undefined ||
    state.lookout !== undefined ||
    state.namingBand !== undefined ||
    state.arrangingBand !== undefined ||
    state.prompting !== undefined ||
    state.connecting !== undefined ||
    state.composing !== undefined ||
    state.weekClosing !== undefined
  );
}

function hush(state: GameState, events: GameEvent[]): GameState {
  if (state.saying === null) return state;
  events.push({ type: 'hushed' });
  return { ...state, saying: null };
}

function presentHotspot(content: Content, state: GameState, id: string): Hotspot | undefined {
  const hotspot = roomOf(content, state.room).hotspots.find((h) => h.id === id);
  return hotspot && isPresent(content, state, hotspot) ? hotspot : undefined;
}

function actOf(content: Content, id: string): Act {
  const act = content.acts.find((a) => a.id === id);
  if (!act) throw new Error(`act "${id}" is not in the content`);
  return act;
}

function worldOf(content: Content, room: string): World {
  const id = roomOf(content, room).world;
  const world = content.worlds.find((w) => w.id === id);
  if (!world) throw new Error(`world "${id}" is not in the content`);
  return world;
}

function roomOf(content: Content, id: string): Room {
  const room = Object.hasOwn(content.rooms, id) ? content.rooms[id] : undefined;
  if (!room) throw new Error(`room "${id}" is not in the content`);
  return room;
}
