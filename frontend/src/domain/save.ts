import { type BandMember, isStageSlot, isValidBandName, playsOf, PROTAGONIST_STAGE_ID, type StageSlot } from './band';
import { clampTownMinute, cloneStamp, type Stamp, type Stamps, TOWN_MINUTES_PER_DAY, TOWN_MORNING_MINUTE } from './clock';
import { MUSICIANS_STAT } from './stats';
import { type Act, type Content, type Effect, type FlagValue, goalsBefore, goalTree } from './content';
import type { FloorPoint, FloorUnits } from './geometry';
import type { InventoryState } from './inventory';
import { type Encounter, isValidSongScore, type Met, memorable, type Song, type SongSource } from './song';
import { newGame, type GameState } from './state';
import { DAY_PENDING, type DayPending, type DirectorMove, type SavedWeekClosing, type WeekDirectorInput, type WeekResult } from './weeks';

/**
 * A floor point as a save writes it: as its room's content does, `{x, z}` in a room in metres and
 * `{x, y}` in one in scene pixels (FloorPoint). A point in the other form than its room's (the
 * room moved to metres since the save) is not resumed: the room's start, or where content puts it.
 */
export type SavedPoint = FloorPoint | { x: number; z: number };

/** A room and a point in it, as a save writes it. */
export interface SavedPlace {
  room: string;
  at?: SavedPoint;
}

/** A journey as a save writes it. */
export interface SavedJourney {
  left: Record<string, SavedPlace>;
  gathered: string[];
}

/** Everything needed to resume a game. Stays `version: 1` and only grows by optional fields, so old saves load. */
export interface SaveGame {
  version: 1;
  /** Room id the player was in, from the content data. */
  room: string;
  /** Where the player stood; absent in saves from before #28: the room's start. */
  at?: SavedPoint;
  /** ISO timestamp of the save. */
  savedAt: string;
  /** Absent in saves from before #10: the starting inventory. */
  inventory?: InventoryState;
  /** Absent in saves from before #10: a fresh journey. */
  journey?: SavedJourney;
  /** Puzzle state set by `set` effects; absent in saves from before #33: none set. */
  flags?: Record<string, FlagValue>;
  /** The act being played; absent in saves from before #11: the first act. */
  act?: string;
  /** The reached goals of `act`; absent in saves from before #11: none. */
  goals?: string[];
  /** The hidden goals of `act` that were added; absent in saves from before #188, and when none were: none. */
  addedGoals?: string[];
  /**
   * The goals reached in the acts that are over (#479); absent in older saves: every goal of the
   * acts before `act` on its path, as a game started in that act has them.
   */
  pastGoals?: string[];
  /** The carried items the player wears (schema 1.36); absent in older saves, and when none are: none. */
  worn?: string[];
  /** Career stats by stat id; absent in saves from before #11: each stat's start. */
  stats?: Record<string, number>;
  /** The rooms the player has been in; absent in saves from before #116: the save's room. */
  visited?: string[];
  /** Where a `goBack` returns to; absent in saves from before #116, and when there is nowhere: none. */
  back?: SavedPlace;
  /** Where `move` effects left placed entities, by `<room>/<hotspot>`; absent in older saves: none moved. */
  placed?: Record<string, SavedPoint>;
  /** The characters' triggers (and once-deals) that have fired, as `<character>/<id>`, and the `once` chatter heard, as `chatter:<room>/<id>`; absent in older saves, and when none have: none. */
  fired?: string[];
  /** The characters' deals that have been stated (revealed), as `<character>/<deal>` (schema 1.47); absent in older saves, and when none have: none. */
  stated?: string[];
  /** The knowledge items given and the questions an `ask` opened (docs/CONVERSATIONS.md); absent in older saves, and when none: none. */
  known?: string[];
  asked?: string[];
  /** The strangers whose names the player has heard (schema 1.65); absent in older saves, where everyone talked to counts. */
  named?: string[];
  /** Who is in the band and what each plays; absent in older saves, and when none are: none. Their raises are in `stats`. */
  band?: BandMember[];
  /** Stage positions of `'player'` and band members on the Band Page lineup plot; absent in older saves. */
  bandPositions?: Record<string, StageSlot>;
  /** The player's chosen name for the band (schema 1.50, #602); absent while unnamed. */
  bandName?: string;
  /** The watches that fired once, and what waits to run once nothing is playing (progress spec, "Watches"); none when absent. */
  watched?: string[];
  due?: string[];
  /** The game the save was made for; absent in saves from before #143: the game being played. */
  gameId?: string;
  /**
   * What the player came across, by id: how and where first (worlds spec, "A song from the dream");
   * absent in older saves: worked out from the rooms visited, the items held and the triggers fired.
   */
  met?: Record<string, Met>;
  /** The latest song composed in the dream; absent when none was. */
  song?: Song;
  /** Story steps taken so far (#538); absent in older saves: 0. */
  steps?: number;
  /** Clock stamps for flags set, goals shown, deals stated, and stats raised (#538, #553); absent in older saves: none. */
  stamps?: Stamps;
  /** The online world's hotspots tried, and what each offered then (rules `news`); absent in older saves: none. */
  checked?: Record<string, number[]>;
  /** Count of asks to any hint-giver per goal/deal target id (schema 1.55, #553); absent in older saves: 0. */
  hintAsks?: Record<string, number>;
  /** Current week number (0 before weeks begin, 1+ while active; #570). */
  week?: number;
  /** Story step when the current week began (#570). */
  weekStartStep?: number;
  /** Cumulative day number (0 before days begin, 1+ once days run; #604). */
  day?: number;
  /** Cumulative day count when the current week began, for `weeks.unit === "days"` (#604). */
  weekStartDay?: number;
  /** Pending day transition waiting for an open conversation to finish (#604). */
  dayPending?: DayPending;
  /** Deterministic seed for the offline week director fallback (#571). */
  weekSeed?: number;
  /** Saved results of closed weeks (#570, #571). */
  weekResults?: WeekResult[];
  /** Pending week-close state (asking director or trailing `after` effects) so reloads resume cleanly (#570, #571). */
  weekClosing?: SavedWeekClosing;
  /** Every song composed in this game, oldest first (schema 1.48); absent in older saves and when empty. */
  songs?: Song[];
  /** Number of songs actually written in this game (schema 1.50, #602); absent in older saves or when 0. */
  songsWritten?: number;
  /** Town clock minute of the day (0–1439, schema 1.61, #684); absent in older saves or at morning (540). */
  townMinute?: number;
  /** Last-seen chart places per ranking, for chart movement indicators without raw scores. */
  lastPlaces?: Record<string, Record<string, number>>;
  /** Strings tied on deduction boards not yet solved, by room and photos; absent when there are none. */
  savedStrings?: Record<string, [string, string][]>;
}

/** A save without its timestamp, which the rules can't read: whoever writes the save stamps it. */
export type UnstampedSave = Omit<SaveGame, 'savedAt'>;

type Fields = Record<string, unknown>;

const isObject = (value: unknown): value is Fields => typeof value === 'object' && value !== null;
const isStrings = (value: unknown): value is string[] =>
  Array.isArray(value) && value.every((v) => typeof v === 'string');

function isInventory(value: unknown): value is InventoryState {
  return isObject(value) && isStrings(value.items) && isStrings(value.pickedUp);
}

const isPoint = (value: unknown): boolean =>
  isObject(value) && typeof value.x === 'number' && (typeof value.y === 'number') !== (typeof value.z === 'number');

function isPlace(value: unknown): boolean {
  return isObject(value) && typeof value.room === 'string' && (value.at === undefined || isPoint(value.at));
}

function isJourney(value: unknown): value is SavedJourney {
  return (
    isObject(value) && isStrings(value.gathered) && isObject(value.left) && Object.values(value.left).every(isPlace)
  );
}

const isFlag = (value: unknown): boolean => ['boolean', 'number', 'string'].includes(typeof value);
const cloneChecked = (checked: Record<string, number[]>): Record<string, number[]> =>
  Object.fromEntries(Object.entries(checked).map(([key, seen]) => [key, [...seen]]));
const isRecordOf = (value: unknown, ok: (v: unknown) => boolean): boolean =>
  isObject(value) && !Array.isArray(value) && Object.values(value).every(ok);
const isPairs = (value: unknown): boolean =>
  Array.isArray(value) && value.every((pair) => isStrings(pair) && pair.length === 2);
const isFlags = (value: unknown): boolean => isRecordOf(value, isFlag);
const isStats = (value: unknown): boolean => isRecordOf(value, (v) => typeof v === 'number' && Number.isFinite(v));
const ENCOUNTERS: readonly unknown[] = ['seen', 'held', 'talked'] satisfies Encounter[];
const isNonNegInt = (v: unknown): v is number => typeof v === 'number' && Number.isInteger(v) && v >= 0;
const isTownMinute = (v: unknown): v is number => isNonNegInt(v) && v < TOWN_MINUTES_PER_DAY;
const isStamp = (v: unknown): v is Stamp =>
  isObject(v) &&
  !Array.isArray(v) &&
  isNonNegInt(v.step) &&
  (v.week === undefined || isNonNegInt(v.week)) &&
  (v.day === undefined || isNonNegInt(v.day)) &&
  (v.stats === undefined || isStats(v.stats));
const isStamps = (v: unknown): v is Stamps =>
  isObject(v) &&
  !Array.isArray(v) &&
  (v.flags === undefined || isRecordOf(v.flags, isStamp)) &&
  (v.talked === undefined || isRecordOf(v.talked, isStamp)) &&
  (v.shown === undefined || isRecordOf(v.shown, isStamp)) &&
  (v.stated === undefined || isRecordOf(v.stated, isStamp)) &&
  (v.stats === undefined || isRecordOf(v.stats, isStamp)) &&
  (v.joined === undefined || isRecordOf(v.joined, isStamp)) &&
  (v.left === undefined || isRecordOf(v.left, isStamp));
const isDirectorMove = (v: unknown): v is DirectorMove => {
  if (!isObject(v) || Array.isArray(v)) return false;
  if (v.reason !== undefined && typeof v.reason !== 'string') return false;
  if (v.kind === 'leave' || v.kind === 'poach') return typeof v.character === 'string';
  if (v.kind === 'join') return typeof v.character === 'string' && typeof v.instrument === 'string';
  if (v.kind === 'swing') return typeof v.stat === 'string' && typeof v.by === 'number' && Number.isFinite(v.by);
  return false;
};
const isWeekResult = (v: unknown): v is WeekResult =>
  isObject(v) &&
  !Array.isArray(v) &&
  isNonNegInt(v.week) &&
  Array.isArray(v.moves) &&
  v.moves.every(isDirectorMove) &&
  isStrings(v.news) &&
  (v.recap === undefined || isStrings(v.recap)) &&
  (v.source === 'ai' || v.source === 'fallback' || v.source === 'content') &&
  (v.seen === undefined || typeof v.seen === 'boolean');
const isEffectArray = (v: unknown): v is Effect[] =>
  Array.isArray(v) && v.every((e) => isObject(e) && !Array.isArray(e));
const isWeekDirectorInput = (v: unknown): v is WeekDirectorInput =>
  isObject(v) &&
  !Array.isArray(v) &&
  isNonNegInt(v.week) &&
  isNonNegInt(v.bandSize) &&
  Array.isArray(v.members) &&
  typeof v.rivalStanding === 'string' &&
  Array.isArray(v.scores) &&
  isObject(v.legalMoves) &&
  !Array.isArray(v.legalMoves) &&
  isObject(v.bounds) &&
  !Array.isArray(v.bounds) &&
  isNonNegInt(v.seed);
const isSavedWeekClosing = (v: unknown): v is SavedWeekClosing => {
  if (!isObject(v) || Array.isArray(v) || !isNonNegInt(v.week)) return false;
  if (v.after !== undefined && !isEffectArray(v.after)) return false;
  if (v.status === 'showing') return true;
  if (v.status === 'asking') return isWeekDirectorInput(v.input);
  return false;
};
const isMet = (value: unknown): boolean =>
  isRecordOf(
    value,
    (v) => isObject(v) && ENCOUNTERS.includes(v.how) && typeof v.room === 'string' && (v.parted === undefined || v.parted === true),
  );
const SONG_SOURCES: readonly unknown[] = ['model', 'fallback'] satisfies SongSource[];
const isSong = (value: unknown): boolean =>
  isObject(value) &&
  isStrings(value.picks) &&
  isStrings(value.lines) &&
  (value.memories === undefined || isStrings(value.memories)) &&
  (value.score === undefined || isValidSongScore(value.score)) &&
  (value.source === undefined || SONG_SOURCES.includes(value.source)) &&
  (value.reason === undefined || typeof value.reason === 'string');

function cloneSong(song: Song): Song {
  return {
    picks: [...song.picks],
    lines: [...song.lines],
    ...(song.memories !== undefined && { memories: [...song.memories] }),
    ...(song.score !== undefined && { score: song.score }),
    ...(song.source !== undefined && { source: song.source }),
    ...(song.reason !== undefined && { reason: song.reason }),
  };
}
const isBand = (value: unknown): boolean =>
  Array.isArray(value) &&
  value.every((m) => isObject(m) && typeof m.character === 'string' && typeof m.instrument === 'string');

/** A save this game can resume. Fields it doesn't know (from a newer game) are ignored. */
export function isSaveGame(value: unknown): value is SaveGame {
  if (!isObject(value)) return false;
  return (
    value.version === 1 &&
    typeof value.room === 'string' &&
    typeof value.savedAt === 'string' &&
    (value.at === undefined || isPoint(value.at)) &&
    (value.inventory === undefined || isInventory(value.inventory)) &&
    (value.journey === undefined || isJourney(value.journey)) &&
    (value.flags === undefined || isFlags(value.flags)) &&
    (value.act === undefined || typeof value.act === 'string') &&
    (value.goals === undefined || isStrings(value.goals)) &&
    (value.addedGoals === undefined || isStrings(value.addedGoals)) &&
    (value.pastGoals === undefined || isStrings(value.pastGoals)) &&
    (value.worn === undefined || isStrings(value.worn)) &&
    (value.stats === undefined || isStats(value.stats)) &&
    (value.visited === undefined || isStrings(value.visited)) &&
    (value.back === undefined || isPlace(value.back)) &&
    (value.placed === undefined || isRecordOf(value.placed, isPoint)) &&
    (value.fired === undefined || isStrings(value.fired)) &&
    (value.stated === undefined || isStrings(value.stated)) &&
    (value.known === undefined || isStrings(value.known)) &&
    (value.named === undefined || isStrings(value.named)) &&
    (value.asked === undefined || isStrings(value.asked)) &&
    (value.band === undefined || isBand(value.band)) &&
    (value.bandPositions === undefined || isRecordOf(value.bandPositions, isStageSlot)) &&
    (value.bandName === undefined || typeof value.bandName === 'string') &&
    (value.watched === undefined || isStrings(value.watched)) &&
    (value.due === undefined || isStrings(value.due)) &&
    (value.gameId === undefined || typeof value.gameId === 'string') &&
    (value.met === undefined || isMet(value.met)) &&
    (value.song === undefined || isSong(value.song)) &&
    (value.steps === undefined || isNonNegInt(value.steps)) &&
    (value.stamps === undefined || isStamps(value.stamps)) &&
    (value.hintAsks === undefined || isRecordOf(value.hintAsks, isNonNegInt)) &&
    (value.checked === undefined || isRecordOf(value.checked, (v) => Array.isArray(v) && v.every(isNonNegInt))) &&
    (value.week === undefined || isNonNegInt(value.week)) &&
    (value.weekStartStep === undefined || isNonNegInt(value.weekStartStep)) &&
    (value.day === undefined || isNonNegInt(value.day)) &&
    (value.weekStartDay === undefined || isNonNegInt(value.weekStartDay)) &&
    (value.dayPending === undefined || DAY_PENDING.includes(value.dayPending as DayPending)) &&
    (value.weekSeed === undefined || isNonNegInt(value.weekSeed)) &&
    (value.weekResults === undefined || (Array.isArray(value.weekResults) && value.weekResults.every(isWeekResult))) &&
    (value.weekClosing === undefined || isSavedWeekClosing(value.weekClosing)) &&
    (value.songs === undefined || (Array.isArray(value.songs) && value.songs.every(isSong))) &&
    (value.songsWritten === undefined || isNonNegInt(value.songsWritten)) &&
    (value.townMinute === undefined || isTownMinute(value.townMinute)) &&
    (value.lastPlaces === undefined || isRecordOf(value.lastPlaces, (r) => isRecordOf(r, isNonNegInt))) &&
    (value.savedStrings === undefined || isRecordOf(value.savedStrings, isPairs))
  );
}

/** Whether `save` belongs to `game`: a save that names no game belongs to the one being played. */
export function isSaveFor(save: Pick<SaveGame, 'gameId'>, game: string): boolean {
  return save.gameId === undefined || save.gameId === game;
}

/** A point as a save writes it, in the form of its room's content (scene pixels when it is not known). */
function written(at: FloorPoint, units: FloorUnits | undefined): SavedPoint {
  return units === 'metres' ? { x: at.x, z: at.y } : { x: at.x, y: at.y };
}

/** A saved point, if it is in its room's form now. */
function resumed(at: SavedPoint | undefined, units: FloorUnits): FloorPoint | undefined {
  if (at === undefined) return undefined;
  const metres = 'z' in at;
  if (metres !== (units === 'metres')) return undefined;
  return metres ? { x: at.x, y: at.z } : { x: at.x, y: at.y };
}

const unitsIn = (content: Content | undefined, room: string): FloorUnits | undefined =>
  content && Object.hasOwn(content.rooms, room) ? content.rooms[room]!.units : undefined;

/** The save of `state`, its points written as `content`'s rooms write them. */
export function toSave(state: GameState, content?: Content): UnstampedSave {
  const place = ({ room, at }: { room: string; at?: FloorPoint }): SavedPlace => ({
    room,
    ...(at && { at: written(at, unitsIn(content, room)) }),
  });
  return {
    version: 1,
    room: state.room,
    at: written(state.at, unitsIn(content, state.room)),
    inventory: { items: [...state.inventory.carried], pickedUp: [...state.inventory.pickedUp] },
    ...((state.worn ?? []).length > 0 && { worn: [...state.worn!] }),
    journey: {
      left: Object.fromEntries(Object.entries(state.journey.left).map(([world, left]) => [world, place(left)])),
      gathered: [...state.journey.gathered],
    },
    flags: { ...state.flags },
    act: state.act,
    goals: [...state.goals],
    ...(state.addedGoals.length > 0 && { addedGoals: [...state.addedGoals] }),
    ...((state.pastGoals ?? []).length > 0 && { pastGoals: [...state.pastGoals!] }),
    stats: { ...state.stats },
    visited: [...state.visited],
    ...(state.fired.length > 0 && { fired: [...state.fired] }),
    ...((state.stated ?? []).length > 0 && { stated: [...state.stated!] }),
    ...((state.known ?? []).length > 0 && { known: [...state.known!] }),
    ...((state.asked ?? []).length > 0 && { asked: [...state.asked!] }),
    ...(state.named !== undefined && { named: [...state.named] }),
    ...(state.band.length > 0 && { band: state.band.map((member) => ({ ...member })) }),
    ...(state.bandPositions && Object.keys(state.bandPositions).length > 0 && { bandPositions: { ...state.bandPositions } }),
    ...(state.bandName !== undefined && { bandName: state.bandName }),
    ...((state.watched ?? []).length > 0 && { watched: [...state.watched!] }),
    ...((state.due ?? []).length > 0 && { due: [...state.due!] }),
    ...(state.back && { back: place(state.back) }),
    ...(Object.keys(state.met).length > 0 && {
      met: Object.fromEntries(Object.entries(state.met).map(([id, met]) => [id, { ...met }])),
    }),
    ...(state.song && { song: cloneSong(state.song) }),
    ...((state.songs ?? []).length > 0 && { songs: state.songs!.map(cloneSong) }),
    ...(state.songsWritten > 0 && { songsWritten: state.songsWritten }),
    ...(state.steps > 0 && { steps: state.steps }),
    ...(state.townMinute !== TOWN_MORNING_MINUTE && { townMinute: clampTownMinute(state.townMinute) }),
    ...(cloneStamps(state.stamps) && { stamps: cloneStamps(state.stamps)! }),
    ...(cloneHintAsks(state.hintAsks) && { hintAsks: cloneHintAsks(state.hintAsks)! }),
    ...(state.checked && Object.keys(state.checked).length > 0 && { checked: cloneChecked(state.checked) }),
    ...(state.week !== undefined && state.week > 0 && { week: state.week }),
    ...(state.weekStartStep !== undefined && state.weekStartStep > 0 && { weekStartStep: state.weekStartStep }),
    ...(state.day !== undefined && state.day > 0 && { day: state.day }),
    ...(state.weekStartDay !== undefined && state.weekStartDay > 0 && { weekStartDay: state.weekStartDay }),
    ...(state.dayPending !== undefined && { dayPending: state.dayPending }),
    ...(state.weekSeed !== undefined && { weekSeed: state.weekSeed }),
    ...((state.weekResults ?? []).length > 0 && {
      weekResults: state.weekResults!.map((r) => ({
        week: r.week,
        moves: r.moves.map((m) => ({ ...m })),
        news: [...r.news],
        ...(r.recap && r.recap.length > 0 && { recap: [...r.recap] }),
        source: r.source,
        ...(r.seen !== undefined && { seen: r.seen }),
      })),
    }),
    ...(savedWeekClosing(state.weekClosing) && { weekClosing: savedWeekClosing(state.weekClosing)! }),
    ...(state.savedStrings && Object.keys(state.savedStrings).length > 0 && {
      savedStrings: Object.fromEntries(
        Object.entries(state.savedStrings).map(([board, pairs]) => [board, pairs.map(([a, b]): [string, string] => [a, b])]),
      ),
    }),
    ...(state.lastPlaces && Object.keys(state.lastPlaces).length > 0 && {
      lastPlaces: Object.fromEntries(
        Object.entries(state.lastPlaces).map(([rankingId, places]) => [rankingId, { ...places }]),
      ),
    }),
    ...(Object.keys(state.placed).length > 0 && {
      placed: Object.fromEntries(
        Object.entries(state.placed).map(([key, at]) => [key, written(at, unitsIn(content, key.split('/')[0] ?? ''))]),
      ),
    }),
  };
}

/**
 * The game a save resumes. A save can name items, rooms, acts, goals (nested ones too), stats and
 * band members (a character on an instrument) the content no longer has (content changed since):
 * they are dropped, an unknown room resumes at the start of a new game, and an unknown act at the
 * first act. A stat the save lacks starts at its start, and a save without visited rooms has
 * visited the room it resumes in.
 */
export function fromSave(save: UnstampedSave, content: Content): GameState {
  const game = newGame(content);
  const room = Object.hasOwn(content.rooms, save.room) ? content.rooms[save.room] : undefined;
  const at = room ? (resumed(save.at, room.units) ?? room.start) : game.at;
  // A place in a room the content has, its point only while it is in that room's form.
  const place = ({ room, at }: SavedPlace) => {
    const point = resumed(at, content.rooms[room]!.units);
    return { room, ...(point && { at: point }) };
  };
  const act = content.acts.find((a) => a.id === save.act);
  const saved = (stat: string) => (save.stats && Object.hasOwn(save.stats, stat) ? save.stats[stat] : undefined);
  const inventory = save.inventory
    ? {
        carried: save.inventory.items.filter((id) => Object.hasOwn(content.items, id)),
        pickedUp: [...save.inventory.pickedUp],
      }
    : game.inventory;
  // Only what is still carried stays on.
  const worn = (save.worn ?? []).filter((id) => inventory.carried.includes(id));
  const band = (save.band ?? [])
    .filter(({ character, instrument }) => playsOf(content, character, instrument))
    .map(({ character, instrument }) => ({ character, instrument }));
  const bandPositions = restoreBandPositions(save.bandPositions, band);
  const met: Record<string, Met> = save.met
    ? Object.fromEntries(Object.entries(save.met).map(([id, m]) => [id, { ...m }]))
    : metBefore(save, content);
  return {
    ...game,
    room: room ? save.room : game.room,
    at: { ...at },
    inventory,
    ...(worn.length > 0 && { worn }),
    journey: save.journey
      ? {
          left: Object.fromEntries(
            Object.entries(save.journey.left)
              .filter(([, left]) => Object.hasOwn(content.rooms, left.room))
              .map(([world, left]) => [world, place(left)]),
          ),
          gathered: [...save.journey.gathered],
        }
      : game.journey,
    flags: { ...save.flags },
    // A stat that adds others up is never saved: it follows its parts. `musicians` always equals band size (#606).
    stats: Object.fromEntries(
      content.stats.flatMap((stat) =>
        stat.sumOf ? [] : [[stat.id, stat.id === MUSICIANS_STAT ? band.length : (saved(stat.id) ?? stat.start)]],
      ),
    ),
    act: act ? act.id : game.act,
    goals: act ? inAct(act, save.goals) : game.goals,
    addedGoals: act ? inAct(act, save.addedGoals) : game.addedGoals,
    ...pastOf(save, content, act),
    visited: save.visited ? [...save.visited] : [room ? save.room : game.room],
    fired: save.fired ? [...save.fired] : [],
    ...(save.stated && { stated: [...save.stated] }),
    ...(save.known && { known: [...save.known] }),
    ...(save.asked && { asked: [...save.asked] }),
    // A save from before names were heard (schema 1.65) knows the name of everyone it talked to.
    ...(save.named
      ? { named: [...save.named] }
      : game.named && {
          named: Object.entries(met).flatMap(([id, m]) => (m.how === 'talked' && Object.hasOwn(content.characters, id) ? [id] : [])),
        }),
    band,
    ...(bandPositions && { bandPositions }),
    ...(save.bandName !== undefined && isValidBandName(save.bandName) && { bandName: save.bandName.trim() }),
    ...(save.watched && { watched: [...save.watched] }),
    ...(save.due && { due: [...save.due] }),
    back: save.back && Object.hasOwn(content.rooms, save.back.room) ? place(save.back) : null,
    placed: Object.fromEntries(
      Object.entries(save.placed ?? {}).flatMap(([key, saved]) => {
        const [room = '', hotspot = ''] = key.split('/');
        const there = Object.hasOwn(content.rooms, room) ? content.rooms[room] : undefined;
        const at = there?.hotspots.some((h) => h.id === hotspot) ? resumed(saved, there.units) : undefined;
        return at ? [[key, at]] : [];
      }),
    ),
    met,
    song: save.song ? cloneSong(save.song) : (save.songs?.at(-1) ? cloneSong(save.songs.at(-1)!) : null),
    ...((save.songs ?? []).length > 0 && { songs: save.songs!.map(cloneSong) }),
    songsWritten: save.songsWritten ?? (save.songs ? save.songs.length : save.song ? 1 : 0),
    steps: save.steps ?? 0,
    townMinute: save.townMinute !== undefined ? clampTownMinute(save.townMinute) : TOWN_MORNING_MINUTE,
    ...(cloneStamps(save.stamps)
      ? { stamps: cloneStamps(save.stamps)! }
      : game.stamps !== undefined
        ? { stamps: game.stamps }
        : {}),
    ...(cloneHintAsks(save.hintAsks) && { hintAsks: cloneHintAsks(save.hintAsks)! }),
    ...(save.checked && Object.keys(save.checked).length > 0 && { checked: cloneChecked(save.checked) }),
    ...(save.week !== undefined ? { week: save.week } : game.week !== undefined ? { week: game.week } : {}),
    ...(save.weekStartStep !== undefined
      ? { weekStartStep: save.weekStartStep }
      : game.weekStartStep !== undefined
        ? { weekStartStep: game.weekStartStep }
        : {}),
    ...(save.day !== undefined ? { day: save.day } : game.day !== undefined ? { day: game.day } : {}),
    ...(save.weekStartDay !== undefined
      ? { weekStartDay: save.weekStartDay }
      : game.weekStartDay !== undefined
        ? { weekStartDay: game.weekStartDay }
        : {}),
    ...(save.dayPending !== undefined && { dayPending: save.dayPending }),
    ...(save.weekSeed !== undefined
      ? { weekSeed: save.weekSeed }
      : game.weekSeed !== undefined
        ? { weekSeed: game.weekSeed }
        : {}),
    ...restoredWeeks(save.weekResults, save.weekClosing),
    ...(save.savedStrings && Object.keys(save.savedStrings).length > 0 && {
      savedStrings: Object.fromEntries(
        Object.entries(save.savedStrings).map(([board, pairs]) => [board, pairs.map(([a, b]): [string, string] => [a, b])]),
      ),
    }),
    ...(save.lastPlaces && Object.keys(save.lastPlaces).length > 0 && {
      lastPlaces: Object.fromEntries(
        Object.entries(save.lastPlaces).map(([rankingId, places]) => [rankingId, { ...places }]),
      ),
    }),
  };
}

function restoreBandPositions(
  saved: Readonly<Record<string, StageSlot>> | undefined,
  band: readonly BandMember[],
): Record<string, StageSlot> | undefined {
  if (!saved) return undefined;
  const members = new Set([PROTAGONIST_STAGE_ID, ...band.map((m) => m.character)]);
  const taken = new Set<StageSlot>();
  const restored: Record<string, StageSlot> = {};
  for (const [id, slot] of Object.entries(saved)) {
    if (!members.has(id) || !isStageSlot(slot) || taken.has(slot)) continue;
    restored[id] = slot;
    taken.add(slot);
  }
  return Object.keys(restored).length > 0 ? restored : undefined;
}

function cloneStamps(stamps: Stamps | undefined): Stamps | undefined {
  if (!stamps) return undefined;
  const copy = (record: Record<string, Stamp> | undefined) =>
    record && Object.keys(record).length > 0
      ? Object.fromEntries(Object.entries(record).map(([k, s]) => [k, cloneStamp(s)]))
      : undefined;
  const flags = copy(stamps.flags);
  const talked = copy(stamps.talked);
  const shown = copy(stamps.shown);
  const stated = copy(stamps.stated);
  const stats = copy(stamps.stats);
  const joined = copy(stamps.joined);
  const left = copy(stamps.left);
  if (!flags && !talked && !shown && !stated && !stats && !joined && !left) return undefined;
  return {
    ...(flags && { flags }),
    ...(talked && { talked }),
    ...(shown && { shown }),
    ...(stated && { stated }),
    ...(stats && { stats }),
    ...(joined && { joined }),
    ...(left && { left }),
  };
}

function cloneHintAsks(asks: Record<string, number> | undefined): Record<string, number> | undefined {
  if (!asks) return undefined;
  const entries = Object.entries(asks).filter(([, n]) => isNonNegInt(n) && n > 0);
  return entries.length > 0 ? Object.fromEntries(entries) : undefined;
}

function savedWeekClosing(closing: GameState['weekClosing']): SavedWeekClosing | undefined {
  if (!closing) return undefined;
  const after = closing.after.length > 0 ? structuredClone(closing.after) : undefined;
  if (closing.status === 'asking') {
    return {
      week: closing.week,
      status: 'asking',
      input: structuredClone(closing.input),
      ...(after && { after }),
    };
  }
  return after ? { week: closing.week, status: 'showing', after } : undefined;
}

/**
 * Restore saved week results and pending week-close state:
 * - if the latest closed week's news was not dismissed yet (`seen === false`), reopen the results
 *   screen from the saved result along with any saved trailing `after` effects, without re-running
 *   show or week-close effects;
 * - if the game saved while waiting on the week director (`status === 'asking'`) and that week has
 *   not closed yet, restore the asking state so reload resumes the director/fallback cleanly.
 */
function restoredWeeks(
  saved: readonly WeekResult[] | undefined,
  closing: SavedWeekClosing | undefined,
): Pick<GameState, 'weekResults' | 'weekClosing'> {
  const weekResults: WeekResult[] = (saved ?? []).map((r) => ({
    week: r.week,
    moves: r.moves.map((m) => ({ ...m })),
    news: [...r.news],
    ...(r.recap && r.recap.length > 0 && { recap: [...r.recap] }),
    source: r.source,
    ...(r.seen !== undefined && { seen: r.seen }),
  }));
  const latest = weekResults.at(-1);
  let weekClosing: GameState['weekClosing'];
  if (latest && latest.seen === false) {
    const after =
      closing?.status === 'showing' && closing.week === latest.week && closing.after
        ? structuredClone(closing.after)
        : [];
    weekClosing = { week: latest.week, status: 'showing', result: latest, after };
  } else if (closing?.status === 'asking' && !weekResults.some((r) => r.week === closing.week)) {
    weekClosing = {
      week: closing.week,
      status: 'asking',
      input: structuredClone(closing.input),
      after: closing.after ? structuredClone(closing.after) : [],
    };
  }
  return {
    ...(weekResults.length > 0 && { weekResults }),
    ...(weekClosing !== undefined && { weekClosing }),
  };
}

/**
 * What a save from before `met` came across, as near as it can be told: the characters whose
 * triggers fired (talked), the items carried or picked up (held), and the characters and objects
 * that are in the rooms visited now (seen).
 */
function metBefore(save: UnstampedSave, content: Content): Record<string, Met> {
  const met: Record<string, Met> = {};
  const room = save.room;
  for (const key of save.fired ?? []) {
    const character = key.split('/')[0] ?? '';
    if (Object.hasOwn(content.characters, character)) met[character] = { how: 'talked', room };
  }
  for (const item of [...(save.inventory?.items ?? []), ...(save.inventory?.pickedUp ?? [])]) {
    if (!Object.hasOwn(met, item)) met[item] = { how: 'held', room };
  }
  for (const visited of save.visited ?? [room]) {
    for (const hotspot of Object.hasOwn(content.rooms, visited) ? content.rooms[visited]!.hotspots : []) {
      const entity = memorable(hotspot);
      if (entity !== undefined && !Object.hasOwn(met, entity)) met[entity] = { how: 'seen', room: visited };
    }
  }
  return met;
}

/**
 * The goals of finished acts a save resumes with: those it names that the content still has, or,
 * in a save from before they were kept (#479), every goal of the acts before its act on that act's
 * path. None in the first act, or an act the content no longer has.
 */
function pastOf(save: UnstampedSave, content: Content, act: Act | undefined): Pick<GameState, 'pastGoals'> {
  if (!act) return {};
  const past = save.pastGoals
    ? save.pastGoals.filter((id) => content.acts.some((a) => goalTree(a).some(({ goal }) => goal.id === id)))
    : goalsBefore(content, act.id);
  return past.length > 0 ? { pastGoals: past } : {};
}

/** The goals of `act`'s tree that `goals` names. */
function inAct(act: Act, goals: readonly string[] = []): string[] {
  const tree = goalTree(act);
  return goals.filter((id) => tree.some(({ goal }) => goal.id === id));
}
