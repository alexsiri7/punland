import type { CharacterId, Content, Hotspot, HotspotId, Patrol, PatrolEntry, Room, RoomId, Routine } from './content';
import type { FloorPoint } from './geometry';

/**
 * Routine visitors (scenes spec, "Characters move between rooms on their routines", schema 1.61,
 * #685). A character with a daily routine is one character wherever it is: it is in a room only
 * while its routine puts it there. Its own hotspots in any room follow its routine, and each room
 * its routine names that has no hotspot for it gets one, made from the character's defaults
 * (its name, "Talk to", a talk), so no hotspot is copied across rooms by hand. A room its routine
 * never names (the online feed, a rehearsal) is not the routine's: its hotspots there keep their own
 * `presentWhen` (#733).
 */

/**
 * The rooms a routine names (#733): only there does the routine say whether its character is in
 * the room. Its hotspots in any other room (the online feed, a rehearsal, the stage) keep their
 * own `presentWhen`, as for a character without a routine.
 */
export function routineRooms(routine: Pick<Routine, 'slots'>): Set<RoomId> {
  return new Set(routine.slots.map((s) => s.room));
}

/** The hotspot id a routine visitor gets in a room that has none of its own. */
export function routineHotspot(character: string): HotspotId {
  return `routine-${character}` as HotspotId;
}

/** The room's door a visitor comes and goes by: the slot's own, or else the room's first door. */
function doorOf(room: Room, door: HotspotId | undefined): Hotspot | undefined {
  if (door !== undefined) {
    const named = room.hotspots.find((h) => h.id === door && h.door);
    if (named) return named;
  }
  return room.hotspots.find((h) => h.door);
}

/**
 * The patrol a visitor walks for a slot's errand: the `patrol` of the room's hotspot the errand
 * names (an errand is written once, on the hotspot of someone who runs it), kept walking round for
 * as long as the slot lasts (its `once` dropped: the routine, not the errand, takes it out).
 */
export function errandPatrol(
  room: Room,
  errand: string | undefined,
): { patrol: Patrol; at: FloorPoint; walkTo: FloorPoint } | undefined {
  if (errand === undefined) return undefined;
  const h = room.hotspots.find((s) => s.id === errand);
  if (!h || !('entity' in h.target) || !h.target.patrol) return undefined;
  const { once: _, ...patrol } = h.target.patrol;
  return { patrol, at: h.target.at, walkTo: h.walkTo };
}

/**
 * The content with each routine character's hotspots in the rooms its routine names following its
 * routine (`routine` set to the hotspot's room; hotspots in other rooms are left as they are, #733), and a made hotspot (`routine-<character>`) in each room of its routine that has
 * none for it: standing where the slot's errand starts (or by the door), walking the errand, coming
 * and going by the slot's door. A content without routines is returned as it is.
 */
export function withRoutineVisitors<C extends Pick<Content, 'rooms' | 'characters' | 'routines'>>(content: C): C {
  const routines = content.routines;
  if (!routines || Object.keys(routines).length === 0) return content;
  const rooms = Object.fromEntries(
    Object.entries(content.rooms).map(([id, room]) => {
      const roomId = id as RoomId;
      let changed = false;
      const hotspots: Hotspot[] = room.hotspots.map((h) => {
        if (!('entity' in h.target) || h.memory !== undefined || !Object.hasOwn(routines, h.target.entity)) return h;
        // A room its routine doesn't name is not the routine's to say (#733): the hotspot keeps its presentWhen.
        if (!routineRooms(routines[h.target.entity]!).has(roomId)) return h;
        changed = true;
        // Placed without a door, it comes and goes by its slot's door here, or the room's first.
        const slot = routines[h.target.entity]!.slots.find((s) => s.room === roomId);
        const door = slot && h.target.via === undefined && !h.target.visit ? doorOf(room, slot.door) : undefined;
        return { ...h, routine: roomId, ...(door && { target: { ...h.target, via: door.id } }) };
      });
      const taken = new Set(hotspots.map((h) => h.id));
      for (const routine of Object.values(routines)) {
        const character: CharacterId = routine.character;
        const slot = routine.slots.find((s) => s.room === roomId);
        if (!slot) continue;
        if (hotspots.some((h) => 'entity' in h.target && h.target.entity === character)) continue;
        const def = Object.hasOwn(content.characters, character) ? content.characters[character] : undefined;
        if (!def) continue;
        const hid = routineHotspot(character);
        if (taken.has(hid)) continue;
        taken.add(hid);
        const door = doorOf(room, slot.door);
        const errand = errandPatrol(room, slot.errand);
        const at: FloorPoint = { ...(errand?.at ?? door?.walkTo ?? room.start) };
        const walkTo: FloorPoint = { ...(errand?.walkTo ?? door?.walkTo ?? room.start) };
        hotspots.push({
          id: hid,
          name: def.name,
          verb: 'Talk to',
          target: {
            entity: character,
            at,
            ...(errand && { patrol: errand.patrol }),
            ...(door && { via: door.id }),
          },
          walkTo,
          interactions: [{ verb: 'talk', effects: [{ talk: character }] }],
          routine: roomId,
        });
        changed = true;
      }
      return [id, changed ? { ...room, hotspots } : room];
    }),
  );
  return { ...content, rooms };
}

/**
 * A patrol's path started part way round, for a visitor found mid-errand (#685): the entry at
 * `progress` (0 to 1) through the path first, the ones before it after, so it walks on from there.
 */
export function pathFrom(path: readonly PatrolEntry[], progress: number): PatrolEntry[] {
  if (path.length < 2 || !(progress > 0)) return [...path];
  const start = Math.min(path.length - 1, Math.floor(Math.min(progress, 0.999999) * path.length));
  return [...path.slice(start), ...path.slice(0, start)];
}
