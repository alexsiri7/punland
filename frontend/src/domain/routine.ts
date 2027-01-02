import {
  advanceTownClock,
  clampTownMinute,
  formatTownTime,
  parseTownTime,
  TIMES_OF_DAY,
  type TimeOfDay,
  timeOfDayOf,
  TOWN_AFTERNOON_MINUTE,
  TOWN_EVENING_MINUTE,
  TOWN_MAX_MINUTE,
  TOWN_MINUTES_PER_DAY,
  TOWN_MORNING_MINUTE,
  TOWN_MS_PER_MINUTE,
  TOWN_TRAVEL_MINUTES,
} from './clock';
import { allHold } from './conditions';
import type { CharacterId, Content, HotspotId, RoomId, RoutineSlot } from './content';
import type { GameState } from './state';
import { mulberry32 } from './weeks';

export {
  advanceTownClock,
  clampTownMinute,
  formatTownTime,
  parseTownTime,
  TIMES_OF_DAY,
  type TimeOfDay,
  timeOfDayOf,
  TOWN_AFTERNOON_MINUTE,
  TOWN_EVENING_MINUTE,
  TOWN_MAX_MINUTE,
  TOWN_MINUTES_PER_DAY,
  TOWN_MORNING_MINUTE,
  TOWN_MS_PER_MINUTE,
  TOWN_TRAVEL_MINUTES,
};

/**
 * Pure daily routine resolver (Living Town plan step 7, schema 1.61, #684): maps `(content, state,
 * characterId)` to where the character is right now, which door they use, which errand they run,
 * their `[0, 1)` progress through the slot, and a deterministic 32-bit seed from
 * `(weekSeed, day, character, slotId)` with no `Math.random()`.
 */

/** Resolved routine assignment for one character at the current `GameState.townMinute`. */
export interface RoutineNow {
  /** Room the character is scheduled in right now. */
  room: RoomId;
  /** Stable slot identifier (`slot.id` when authored, else `slot-<index>`). */
  slotId: string;
  /** Optional errand id the character runs in `room`. */
  errand?: string;
  /** Optional door hotspot (`door: true`) of `room` used to enter/exit for this slot. */
  door?: HotspotId;
  /** Progress through the active slot in `[0, 1)`: `(townMinute - from) / (to - from)`. */
  progress: number;
  /** Effective start minute of the active slot (`0..1439`). */
  from: number;
  /** Effective end minute of the active slot (`1..1440`). */
  to: number;
  /** Deterministic 32-bit seed derived from `(weekSeed, day, character, slotId)` (no `Math.random`). */
  seed: number;
}

/** Whether any character in `content` has a daily routine, so a new game needs a `weekSeed`. */
export function hasRoutines(content: Pick<Content, 'routines'>): boolean {
  return content.routines !== undefined && Object.keys(content.routines).length > 0;
}

/**
 * Whether the town clock is paused right now (schema 1.61, #684): frozen in dialogue/chat,
 * conversation choices, cutscenes (`cue` / `hidden`), song composing, ranking boards, band-name
 * prompt, and week-close screens. Walking in a room does not pause the clock.
 */
export function isTownClockPaused(
  state: Pick<
    GameState,
    'talking' | 'chat' | 'choosing' | 'cue' | 'hidden' | 'composing' | 'board' | 'article' | 'complaintsBoard' | 'lookout' | 'namingBand' | 'arrangingBand' | 'weekClosing' | 'connecting' | 'prompting'
  >,
): boolean {
  return (
    state.talking !== undefined ||
    state.chat !== undefined ||
    state.choosing !== undefined ||
    state.cue !== null ||
    state.hidden ||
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

/**
 * Deterministic 32-bit FNV-1a seed from `(weekSeed, day, character, slotId?)`.
 * Identical inputs always yield the same seed across sessions and platforms.
 */
export function routineSeed(weekSeed: number, day: number, character: string, slotId?: string): number {
  let h = 0x811c9dc5 ^ (weekSeed >>> 0);
  const mixByte = (b: number) => {
    h ^= b & 0xff;
    h = Math.imul(h, 0x01000193);
  };
  const mixInt = (n: number) => {
    const u = n >>> 0;
    mixByte(u);
    mixByte(u >>> 8);
    mixByte(u >>> 16);
    mixByte(u >>> 24);
  };
  mixInt(day);
  mixByte(0xff);
  for (let i = 0; i < character.length; i++) mixByte(character.charCodeAt(i));
  if (slotId !== undefined) {
    mixByte(0xfe);
    for (let i = 0; i < slotId.length; i++) mixByte(slotId.charCodeAt(i));
  }
  return h >>> 0;
}

/**
 * Effective `[from, to)` minute window for a routine slot, applying any deterministic `±jitter`
 * seeded by `seed` (`mulberry32`, no `Math.random`) while preserving slot duration within `[0, 1440]`.
 */
export function slotWindow(slot: Pick<RoutineSlot, 'from' | 'to' | 'jitter'>, seed: number): { from: number; to: number } {
  const duration = Math.max(1, slot.to - slot.from);
  const jitter = slot.jitter ?? 0;
  if (jitter <= 0 || !Number.isFinite(jitter)) return { from: slot.from, to: slot.to };
  const bound = Math.floor(jitter);
  const rng = mulberry32(seed);
  const offset = Math.floor(rng() * (bound * 2 + 1)) - bound;
  const maxFrom = Math.max(0, TOWN_MINUTES_PER_DAY - duration);
  const from = Math.max(0, Math.min(maxFrom, slot.from + offset));
  return { from, to: Math.min(TOWN_MINUTES_PER_DAY, from + duration) };
}

/**
 * Resolve where character `id` is right now according to `content.routines` and `state`.
 * Evaluates slots in listed order, picking the first slot whose `when` conditions all hold and
 * whose effective `[from, to)` window contains `state.townMinute`. Returns `null` when the
 * character has no routine or is currently off-screen (between slots / at home).
 */
export function routineAt(content: Content, state: GameState, id: string): RoutineNow | null {
  const routine = content.routines && Object.hasOwn(content.routines, id) ? content.routines[id] : undefined;
  if (!routine) return null;
  const minute = clampTownMinute(state.townMinute);
  const weekSeed = state.weekSeed ?? 0;
  const day = state.day ?? 0;
  for (let i = 0; i < routine.slots.length; i++) {
    const slot = routine.slots[i]!;
    if (!allHold(content, state, slot.when)) continue;
    const slotId = slot.id ?? `slot-${i}`;
    const seed = routineSeed(weekSeed, day, routine.character, slotId);
    const { from, to } = slotWindow(slot, seed);
    if (minute < from || minute >= to) continue;
    const duration = to - from;
    const progress = duration > 0 ? Math.max(0, Math.min(1, (minute - from) / duration)) : 0;
    return {
      room: slot.room,
      slotId,
      ...(slot.errand !== undefined && { errand: slot.errand }),
      ...(slot.door !== undefined && { door: slot.door }),
      progress,
      from,
      to,
      seed,
    };
  }
  return null;
}

/** Every character whose active routine slot places them in `room` right now, in routine order. */
export function routinesInRoom(
  content: Content,
  state: GameState,
  room: string,
): ({ character: CharacterId } & RoutineNow)[] {
  if (!content.routines) return [];
  const here: ({ character: CharacterId } & RoutineNow)[] = [];
  for (const routine of Object.values(content.routines)) {
    const now = routineAt(content, state, routine.character);
    if (now && now.room === room) here.push({ character: routine.character, ...now });
  }
  return here;
}
