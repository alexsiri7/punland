import { heldOf, isPatrolPool, type ObjectId, type Patrol, type PatrolStop, type PlaceId, type Room, type SeatId } from './content';
import { eachPatrolStop } from './errand';
import { visitGroupLeader } from './group';
import { patrolStop } from './patrol';

/**
 * What can stand on a room's places, and what a patroller can be holding as it comes to each stop
 * (#590): what the content and asset checks need to refuse a `putDown` of something it isn't
 * holding and a `propState` nothing can take.
 */

/** By place, the objects that can come to stand there: a room prop, a `putDown`, or a customer's order. */
export type PlaceFills = ReadonlyMap<PlaceId, ReadonlySet<ObjectId>>;

/** What a patroller may be holding: each object it can be, and null when its hands can be empty. */
export type Hands = ReadonlySet<ObjectId | null>;

export function placeFills(room: Room): PlaceFills {
  const fills = new Map<PlaceId, Set<ObjectId>>();
  const add = (place: PlaceId, object: ObjectId) => {
    const objects = fills.get(place) ?? new Set<ObjectId>();
    objects.add(object);
    fills.set(place, objects);
  };
  const serve = (customer: { place?: PlaceId; orders?: ObjectId[] }, seats: readonly SeatId[]) => {
    const places = customer.place !== undefined ? [customer.place] : seats;
    for (const object of customer.orders ?? []) for (const place of places) add(place, object);
  };

  room.props?.forEach((prop) => add(prop.at, prop.object));
  for (const hotspot of room.hotspots) {
    const { target } = hotspot;
    if (!('entity' in target)) continue;
    serve(target, [...seatsOf(target), ...groupSeats(room, hotspot)]);
    if (!target.patrol) continue;
    eachPatrolStop(target.patrol, (stop) => {
      if (stop.putDown) add(stop.putDown.at, stop.putDown.object);
      serve(stop, seatsOf(stop));
    });
  }
  return fills;
}

function seatsOf(at: { seat?: SeatId; seats?: SeatId[] }): SeatId[] {
  return at.seat !== undefined ? [at.seat] : (at.seats ?? []);
}

/** The seats someone visiting with a group may be given instead of its own (`claimGroupSeats`). */
function groupSeats(room: Room, hotspot: Room['hotspots'][number]): SeatId[] {
  if (!('entity' in hotspot.target)) return [];
  const leader = hotspot.target.visit?.with ? hotspot : visitGroupLeader(room, hotspot);
  if (!leader || !('entity' in leader.target)) return [];
  return [...(room.seatGroups?.flat() ?? []), ...(leader.target.seats ?? [])];
}

/**
 * Calls `fn` with each stop of the patrol, what it may be holding on arriving there (on any lap,
 * unless the patrol is walked `once`), and where the stop is in `path`: its entry, and its place
 * in the entry's `from` if it is a pool.
 */
export function eachCarryingStop(
  patrol: Patrol,
  fills: PlaceFills,
  fn: (stop: PatrolStop, held: Hands, entry: number, from?: number) => void,
): void {
  const lap = (start: Hands, visit: typeof fn): Hands =>
    patrol.path.reduce<Hands>((held, entry, i) => {
      if (!isPatrolPool(entry)) {
        const stop = patrolStop(entry);
        visit(stop, held, i);
        return leaving(stop, held, fills);
      }
      const stops = entry.from.map(patrolStop);
      const picks = Math.min(entry.pick, stops.length);
      stops.forEach((stop, j) => {
        const others = stops.filter((_, k) => k !== j);
        visit(stop, union(afterPicks(others, held, picks - 1, fills)), i, j);
      });
      return afterPicks(stops, held, picks, fills).at(-1) ?? held;
    }, start);

  const empty: Hands = new Set([null]);
  // Unless it walks them once, it goes round again with whatever the lap before left in its hands.
  const start = patrol.once ? empty : union([empty, lap(empty, () => {})]);
  lap(start, fn);
}

/** What it may hold after none of a pool's stops, after one of them, and so on up to `picks`. */
function afterPicks(stops: readonly PatrolStop[], held: Hands, picks: number, fills: PlaceFills): Hands[] {
  const after = [held];
  for (let k = 0; k < picks; k++) {
    const now = after[k]!;
    after.push(union(stops.map((stop) => leaving(stop, now, fills))));
  }
  return after;
}

/** What it may hold on leaving `stop`. A `pickUp` finds nothing if the place is empty, so it may still hold what it did. */
function leaving(stop: PatrolStop, held: Hands, fills: PlaceFills): Hands {
  const taken = heldOf(stop);
  if (taken) return new Set([taken.object]);
  if (stop.putAway || stop.putDown) return new Set([null]);
  if (stop.pickUp !== undefined) return union([held, fills.get(stop.pickUp) ?? new Set()]);
  return held;
}

function union(all: readonly Hands[]): Hands {
  return new Set(all.flatMap((hands) => [...hands]));
}
