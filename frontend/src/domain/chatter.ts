import { allHold } from './conditions';
import type { Content, RoomChatter } from './content';
import type { FloorPoint } from './geometry';
import { apart } from './notice';
import type { GameState } from './state';
import { mulberry32 } from './weeks';

/**
 * What characters of a room say to each other for the player to overhear (`Room.chatter`, #732), as
 * pure decisions: which may play now, and which of those does. app/chatter.ts times them and
 * the rules' `overhear` says their lines. Distances are in metres on the floor.
 */

/** Everyone who takes part is within this many metres of each other. */
export const CHATTER_APART_M = 3;
/** The player overhears those within this many metres of him. */
export const CHATTER_HEAR_M = 6;
/** Play from a chatter's end to its next start, unless its `everyMs` says otherwise. */
export const CHATTER_EVERY_MS = 45_000;
/** Play between any two chatters, so that a room with several is quiet now and then. */
export const CHATTER_GAP_MS = 8_000;

const KEY_PREFIX = 'chatter:';

/** How a `once` chatter heard to its end is kept in `GameState.fired`: no character's id has a colon. */
export function chatterKey(room: string, id: string): string {
  return `${KEY_PREFIX}${room}/${id}`;
}

export function isChatterKey(fired: string): boolean {
  return fired.startsWith(KEY_PREFIX);
}

/** Whether those who talk stand near enough to each other, and the player (null while hidden) to all of them. */
export function inEarshot(speakers: readonly FloorPoint[], player: FloorPoint | null): boolean {
  return (
    player !== null &&
    speakers.every(
      (at, i) => apart(at, player) <= CHATTER_HEAR_M && speakers.slice(i + 1).every((other) => apart(at, other) <= CHATTER_APART_M),
    )
  );
}

/** Whether the chatter of the player's room has its conditions met and, if heard only once, was not yet. */
export function chatterHolds(content: Content, state: GameState, chatter: RoomChatter): boolean {
  return !(chatter.once && state.fired.includes(chatterKey(state.room, chatter.id))) && allHold(content, state, chatter.when);
}

/** The most specific of `chatters` (the most `when` conditions), one of them by `seed` when several are; undefined for none. */
export function pickChatter(chatters: readonly RoomChatter[], seed: number): RoomChatter | undefined {
  const conditions = (chatter: RoomChatter) => chatter.when?.length ?? 0;
  const most = Math.max(...chatters.map(conditions));
  const best = chatters.filter((chatter) => conditions(chatter) === most);
  return best[Math.floor(mulberry32(seed)() * best.length)];
}
