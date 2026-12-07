import type { Visit } from './content';
import { clearance, GIVE_WAY_MS, inTheWay } from './giveway';
import { type FloorPoint, insideObstacle, insidePolygon, smoothPath, walkPath } from './geometry';
import { easedSpeed, groundLength, ROUND_RADIUS, stepToward } from './pace';
import { type Gait, SCENE_GAIT } from './patrol';

/** How long a character that comes and goes stays in the room, when its visit doesn't say. */
export const VISIT_STAY_MS = 45_000;

/** How long it stays away between visits, when its visit doesn't say. */
export const VISIT_AWAY_MS = 30_000;

/**
 * Where a character that comes and goes is in its visits (scenes spec, "Townsfolk come and go"):
 * away, coming in from its visit's `from`, here, or going back out to it.
 */
export type VisitPhase = 'away' | 'coming' | 'here' | 'going';

/** A character's visits to its room, in the room's walk space (domain/walkspace.ts). */
export interface Visitor {
  readonly phase: VisitPhase;
  /** Away or here: how long it still stays so, in ms. */
  readonly left: number;
  /** Coming or going: where it is now. */
  readonly at: FloorPoint;
  /** Coming or going: the corners it still walks to. */
  readonly route: readonly FloorPoint[];
  /** Where it comes in and goes out (its visit's `from`). */
  readonly door: FloorPoint;
  /** Where it stands while it is here (its hotspot's `at`). */
  readonly spot: FloorPoint;
  readonly stayMs: number;
  readonly awayMs: number;
  /** The room's walkable floor, and the footprints of what stands still: its way in and out goes round them. */
  readonly floor: readonly FloorPoint[];
  readonly obstacles: readonly (readonly FloorPoint[])[];
  /** How it walks: its pace, measured on the room's floor. */
  readonly gait: Gait;
  /** Coming or going: how fast it is going now, easing in and out (its gait's `ease`). */
  readonly speed?: number;
  /** Coming or going: how long it has waited for someone in its way, in ms (#495). */
  readonly waited?: number;
}

/** The way from one point to another: round the floor's dents when both are on it, else straight. */
function way(v: Pick<Visitor, 'floor' | 'obstacles' | 'gait'>, from: FloorPoint, to: FloorPoint): FloorPoint[] {
  const walkable = v.floor.length >= 3 && insidePolygon(from, v.floor) && insidePolygon(to, v.floor);
  if (!walkable) return [{ ...to }];
  const corners = walkPath(from, to, v.floor, v.obstacles);
  // In a room in metres, its bends rounded (#494).
  return v.gait.ease ? smoothPath(from, corners, v.floor, v.obstacles, ROUND_RADIUS, v.gait.space) : corners;
}

/**
 * A character's visits as a room is shown, rolled from `roll` in [0, 1): somewhere in its round of
 * staying and being away, so it is here as often as its visit has it stay (stay / (stay + away)),
 * with what is left of that.
 */
export function visitor(
  spot: FloorPoint,
  door: FloorPoint,
  visit: Visit,
  roll: number,
  floor: readonly FloorPoint[] = [],
  obstacles: readonly (readonly FloorPoint[])[] = [],
  gait: Gait = SCENE_GAIT,
): Visitor {
  const stayMs = Math.max(0, visit.stayMs ?? VISIT_STAY_MS);
  const awayMs = Math.max(0, visit.awayMs ?? VISIT_AWAY_MS);
  const t = Math.min(Math.max(roll, 0), 1) * (stayMs + awayMs);
  const here = t < stayMs || awayMs === 0;
  return {
    phase: here ? 'here' : 'away',
    left: here ? stayMs - t : stayMs + awayMs - t,
    at: { ...spot },
    route: [],
    door: { ...door },
    spot: { ...spot },
    stayMs,
    awayMs,
    floor,
    obstacles,
    gait,
  };
}

/** It sets off out from `at`, where it is now, whatever is left of its stay. */
export function leave(v: Visitor, at: FloorPoint): Visitor {
  return { ...v, phase: 'going', left: 0, at: { ...at }, route: way(v, at, v.door), speed: 0, waited: 0 };
}

/**
 * Its visits `dtMs` later: away, it comes in from its door once its time away is over; coming, it
 * walks in at its gait's pace to its spot and is here; here, it sets off out once its stay is over
 * (from its spot: one on its rounds is set off from where it is by `leave`); going, it walks out
 * to its door and is away.
 */
export function visitStep(v: Visitor, dtMs: number, others: readonly FloorPoint[] = []): Visitor {
  const dt = Math.max(0, dtMs);
  switch (v.phase) {
    case 'away':
      if (v.left > dt) return { ...v, left: v.left - dt };
      return { ...v, phase: 'coming', left: 0, at: { ...v.door }, route: way(v, v.door, v.spot), speed: 0, waited: 0 };
    case 'here':
      if (v.left > dt) return { ...v, left: v.left - dt };
      return leave(v, v.spot);
    case 'coming':
    case 'going': {
      // Someone in its way (#495), in a room in metres: it waits for them, up to GIVE_WAY_MS, then
      // finds a way round them; with none on the floor it walks on.
      if (v.gait.ease && others.length > 0 && (v.waited ?? 0) < GIVE_WAY_MS && inTheWay(v.at, v.route, others, v.gait.space)) {
        const waited = (v.waited ?? 0) + dt;
        if (waited < GIVE_WAY_MS) return { ...v, waited, speed: 0 };
        const end = v.route.at(-1)!;
        const round = others.map(clearance).filter((zone) => !insideObstacle(v.at, zone));
        const walkable = v.floor.length >= 3 && insidePolygon(v.at, v.floor) && insidePolygon(end, v.floor);
        // Round them once: it gives way no more until it is in or out, so it never waits on and on.
        return walkable ? { ...v, route: way({ ...v, obstacles: [...v.obstacles, ...round] }, v.at, end), waited, speed: 0 } : { ...v, waited };
      }
      const speed = v.gait.ease ? easedSpeed(v.speed ?? 0, v.gait.pace, groundLength(v.at, v.route, v.gait.space), dt) : v.gait.pace;
      const { at, route } = walkAlong(v.at, v.route, (speed * dt) / 1000, v.gait);
      if (route.length > 0) return { ...v, at, route, speed, waited: (v.waited ?? 0) >= GIVE_WAY_MS ? GIVE_WAY_MS : 0 };
      return v.phase === 'coming'
        ? { ...v, phase: 'here', left: v.stayMs, at, route }
        : { ...v, phase: 'away', left: v.awayMs, at, route };
    }
  }
}

/** Walks `reach` (the room's floor units) along the corners of `route` from `at`: where it is, and the corners still ahead. */
function walkAlong(
  at: FloorPoint,
  route: readonly FloorPoint[],
  reach: number,
  gait: Gait,
): { at: FloorPoint; route: FloorPoint[] } {
  let here = at;
  const ahead = [...route];
  while (ahead.length > 0) {
    const step = stepToward(here, ahead[0]!, reach, gait.space);
    here = step.at;
    if (!step.there) return { at: here, route: ahead };
    reach -= step.used;
    ahead.shift();
  }
  return { at: here, route: ahead };
}
