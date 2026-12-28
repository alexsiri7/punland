import { allHold } from './conditions';
import type { Content } from './content';
import { routineAt } from './routine';
import type { GameState } from './state';

/**
 * Where people are, in words (#733): `whereIs` names the room a character is to be found in right
 * now, and `{where:<character-id>}` in a line, a hint or a pointer's `refer` reads as that.
 */

/** `{where:<character-id>}` in content text: where that character is right now. */
export const WHERE_PLACEHOLDER = /\{where:([^{}\s]+)\}/g;

/** What `whereIs` says for a character no room has, or one at home between its routine's slots. */
export const AROUND_TOWN = 'around town';
export const AT_HOME = 'home';

const placeName = (name: string): string => name.replace(/^The /, 'the ');

/**
 * Where a character is to be found, in words: the place name of the room its routine has it in
 * right now ("home" between slots, "around town" while the room's own conditions keep it out); else of the first room with a hotspot on it (present now,
 * if one is), "The" made "the" ("the High Street"); "around town" when no room has it.
 */
export function whereIs(content: Content, state: GameState, character: string): string {
  if (content.routines && Object.hasOwn(content.routines, character)) {
    const now = routineAt(content, state, character);
    if (now && Object.hasOwn(content.rooms, now.room)) {
      const room = content.rooms[now.room]!;
      const own = room.hotspots.filter((h) => 'entity' in h.target && h.target.entity === character);
      // Kept out of that room for now by the room's own conditions: nobody would find it there.
      if (own.length > 0 && !own.some((h) => allHold(content, state, h.presentWhen))) return AROUND_TOWN;
      return placeName(room.place.name);
    }
    if (!now) return AT_HOME;
  }
  const rooms = Object.values(content.rooms).filter((room) =>
    room.hotspots.some((h) => 'entity' in h.target && h.target.entity === character),
  );
  const present = rooms.find((room) =>
    room.hotspots.some((h) => 'entity' in h.target && h.target.entity === character && allHold(content, state, h.presentWhen)),
  );
  const room = present ?? rooms[0];
  return room ? placeName(room.place.name) : AROUND_TOWN;
}

/** `text` with each `{where:<character-id>}` replaced by where that character is right now. */
export function withWhereabouts(content: Content, state: GameState, text: string): string {
  if (!text.includes('{where:')) return text;
  return text.replace(WHERE_PLACEHOLDER, (_, id: string) => whereIs(content, state, id));
}

/** The character ids a text's `{where:<id>}` placeholders name. */
export function whereaboutsNamed(text: string): string[] {
  return [...text.matchAll(WHERE_PLACEHOLDER)].map((m) => m[1]!);
}
