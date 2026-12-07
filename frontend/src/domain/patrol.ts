import type { Patrol, PatrolPoint, PatrolStop } from './content';
import { type FloorPoint, insideObstacle, insidePolygon, smoothPath, walkPath } from './geometry';
import { clearance, GIVE_WAY_MS, inTheWay } from './giveway';
import { easedSpeed, groundLength, ROUND_RADIUS, SAME_SPACE, stepToward } from './pace';
import type { WalkSpace } from './walkspace';

/**
 * How fast a character walks its rounds in a room in scene pixels, in pixels a second: an amble,
 * well under the player's 320. A room in metres is walked at a pace in m/s on its floor
 * (domain/pace.ts NPC_PACE, #492).
 */
export const PATROL_PACE = 110;

/**
 * How a character's rounds are measured: the room's walk space, mapped to its floor's own units
 * (where paces are), and its pace in those units a second. By default a room in scene pixels at
 * PATROL_PACE.
 */
export interface Gait {
  readonly space: WalkSpace;
  readonly pace: number;
  /** In a room in metres: its way's bends rounded, and easing in and out of each stop (#494). */
  readonly ease?: boolean;
}

export const SCENE_GAIT: Gait = { space: SAME_SPACE, pace: PATROL_PACE };

/** How long a character on its rounds stands at each point, when its patrol doesn't say. */
export const PATROL_PAUSE_MS = 2500;

/**
 * A character on its rounds (scenes spec, "Characters walk their rounds"), in a room's walk space:
 * the loop it walks, as the corners of its legs, and where it is on it.
 */
export interface Patroller {
  /** The loop's corners in order, each leg routed round the floor's dents and what stands still. */
  readonly route: readonly FloorPoint[];
  /**
   * Which point of the patrol the corner of the same index is, where it stands a while: 0 for
   * where it stands (`at`), i for the patrol's `path[i - 1]`; null for a corner on the way.
   */
  readonly stops: readonly (number | null)[];
  readonly pauseMs: number;
  /** Where it is now. */
  readonly at: FloorPoint;
  /** The corner it is walking to, or will walk to once its pause is over. */
  readonly next: number;
  /** How long it still stands where it is, in ms. */
  readonly pauseLeft: number;
  /** The point of the patrol it last reached, as in `stops`. */
  readonly point: number;
  /** How it walks: its pace, measured on the room's floor. */
  readonly gait: Gait;
  /** How fast it is going now, easing in and out (its gait's `ease`). */
  readonly speed?: number;
  /** The room's walkable floor and the footprints of what stands still, to find a way round someone in its way (#495). */
  readonly floor?: readonly FloorPoint[];
  readonly obstacles?: readonly (readonly FloorPoint[])[];
  /** How long it has waited for someone in its way, in ms (#495). */
  readonly waited?: number;
}

/**
 * A step of the rounds: where the character is afterwards, whether it is walking, and the points
 * of the patrol it reached on the way, in order (as in `stops`).
 */
export interface PatrolStep {
  patroller: Patroller;
  walking: boolean;
  arrived: readonly number[];
  /** Whether it stands waiting for someone in its way (#495), not at a point of its patrol. */
  waiting?: boolean;
}

/** A point of a patrol as a stop: a bare floor point is a stop that does nothing of its own. */
export function patrolStop(point: PatrolPoint): PatrolStop {
  return isPatrolStop(point) ? point : { at: point };
}

export function isPatrolStop(point: PatrolPoint): point is PatrolStop {
  return 'at' in point;
}

const distance = (a: FloorPoint, b: FloorPoint) => Math.hypot(a.x - b.x, a.y - b.y);

/**
 * A character's rounds from `at` through the patrol's points and back to `at`, all in the walk
 * space (`at`, the patrol's points and the floor given in it): a leg between two points on the room's walkable `floor` goes round its dents and the
 * `obstacles` (the footprints of what stands still); a leg to or from a point off it (behind a
 * counter) goes straight. It starts at `at`, standing for one pause before it sets off.
 */
export function patroller(
  at: FloorPoint,
  patrol: Patrol,
  floor: readonly FloorPoint[],
  obstacles: readonly (readonly FloorPoint[])[] = [],
  gait: Gait = SCENE_GAIT,
): Patroller {
  const points = [at, ...patrol.path.map((point) => patrolStop(point).at)];
  const route: FloorPoint[] = [];
  const stops: (number | null)[] = [];
  points.forEach((from, i) => {
    const point = (i + 1) % points.length;
    const to = points[point]!;
    const leg = legOf(from, to, floor, obstacles, gait);
    leg.forEach((corner, j) => {
      route.push(corner);
      stops.push(j === leg.length - 1 ? point : null);
    });
  });
  const pauseMs = Math.max(0, patrol.pauseMs ?? PATROL_PAUSE_MS);
  return { route, stops, pauseMs, at: { ...at }, next: 0, pauseLeft: pauseMs, point: 0, gait, floor, obstacles };
}

/**
 * The corners of a leg from one point to another: on the walkable floor, round its dents and the
 * `obstacles` (rounded in a room in metres); to or from a point off it (behind a counter, where
 * the player can't go), straight there.
 */
function legOf(
  from: FloorPoint,
  to: FloorPoint,
  floor: readonly FloorPoint[],
  obstacles: readonly (readonly FloorPoint[])[],
  gait: Gait,
): FloorPoint[] {
  const walkable = floor.length >= 3 && insidePolygon(from, floor) && insidePolygon(to, floor);
  const corners = walkable ? walkPath(from, to, floor, obstacles) : [{ ...to }];
  return walkable && gait.ease ? smoothPath(from, corners, floor, obstacles, ROUND_RADIUS, gait.space) : corners;
}

/**
 * Its rounds with the way from `at` to its next point found afresh round `others`' clearance as
 * well as what stands still (#495); null if there is no way round them on the floor.
 */
function wayRound(p: Patroller, at: FloorPoint, next: number, others: readonly FloorPoint[]): Patroller | null {
  const floor = p.floor ?? [];
  let stop = next;
  for (let n = 0; n < p.route.length && p.stops[stop] === null; n++) stop = (stop + 1) % p.route.length;
  const to = p.route[stop]!;
  if (floor.length < 3 || !insidePolygon(at, floor) || !insidePolygon(to, floor)) return null;
  // Round those it isn't already too near to (it walks away from those, as it is).
  const round = others.map(clearance).filter((zone) => !insideObstacle(at, zone));
  const leg = legOf(at, to, floor, [...(p.obstacles ?? []), ...round], p.gait);
  // The loop from here: the new leg to that point, then the rest of it round to here again.
  const route: FloorPoint[] = [];
  const stops: (number | null)[] = [];
  leg.forEach((corner, j) => {
    route.push(corner);
    stops.push(j === leg.length - 1 ? p.stops[stop]! : null);
  });
  for (let i = (stop + 1) % p.route.length; i !== next; i = (i + 1) % p.route.length) {
    route.push(p.route[i]!);
    stops.push(p.stops[i]!);
  }
  // Round them once: it gives way no more until its next point, so it never waits on and on.
  return { ...p, route, stops, next: 0, waited: GIVE_WAY_MS };
}

/** How long the whole loop is: nothing to walk when it is (about) nothing. */
function loopLength(route: readonly FloorPoint[]): number {
  return route.reduce((sum, corner, i) => sum + distance(corner, route[(i + 1) % route.length]!), 0);
}

/**
 * The rounds `dtMs` later: it walks on at its gait's pace, measured on the room's floor, towards its next corner, and at each point
 * of the patrol stands for its pause. A loop with nothing to walk stands still.
 */
export function patrolStep(p: Patroller, dtMs: number, others: readonly FloorPoint[] = []): PatrolStep {
  if (p.route.length === 0 || loopLength(p.route) < 1e-6) return { patroller: p, walking: false, arrived: [] };
  // Someone in its way (#495), in a room in metres: it waits for them, up to GIVE_WAY_MS, then
  // finds a way round them, or with none on the floor walks on; either way it gives way once a leg.
  if (p.gait.ease && p.pauseLeft <= 0 && others.length > 0 && (p.waited ?? 0) < GIVE_WAY_MS) {
    if (inTheWay(p.at, ahead(p), others, p.gait.space)) {
      const waited = (p.waited ?? 0) + Math.max(0, dtMs);
      if (waited < GIVE_WAY_MS) return { patroller: { ...p, waited, speed: 0 }, walking: false, arrived: [], waiting: true };
      const round = wayRound(p, p.at, p.next, others);
      return { patroller: round ?? { ...p, waited }, walking: false, arrived: [], waiting: true };
    }
    if (p.waited) p = { ...p, waited: 0 };
  }
  let { at, next, pauseLeft, point } = p;
  let speed = p.speed ?? 0;
  const arrived: number[] = [];
  let left = Math.max(0, dtMs);
  // Every corner reached uses up time or ends a pause, so this ends; the bound is a backstop.
  for (let guard = 0; left > 0 && guard < 4 * p.route.length + 8; guard++) {
    if (pauseLeft > 0) {
      const spent = Math.min(pauseLeft, left);
      pauseLeft -= spent;
      left -= spent;
      continue;
    }
    const target = p.route[next]!;
    const pace = p.gait.ease ? easedSpeed(speed, p.gait.pace, toStop(p, at, next), left) : p.gait.pace;
    speed = pace;
    const step = stepToward(at, target, (pace * left) / 1000, p.gait.space);
    at = step.at;
    if (!step.there) {
      left = 0;
      break;
    }
    left -= (step.used / pace) * 1000;
    const stop = p.stops[next] ?? null;
    if (stop !== null) {
      speed = 0;
      p = { ...p, waited: 0 };
      pauseLeft = p.pauseMs;
      point = stop;
      arrived.push(stop);
    }
    next = (next + 1) % p.route.length;
  }
  return { patroller: { ...p, at, next, pauseLeft, point, speed }, walking: pauseLeft <= 0, arrived };
}

/** The corners it walks through from where it is to its next point. */
function ahead(p: Patroller): FloorPoint[] {
  const corners: FloorPoint[] = [];
  for (let i = p.next, n = 0; n < p.route.length; i = (i + 1) % p.route.length, n++) {
    corners.push(p.route[i]!);
    if (p.stops[i] !== null) break;
  }
  return corners;
}

/** How far it still walks from `at` to the next point of its patrol, through the corners from `next`, on the floor. */
function toStop(p: Patroller, at: FloorPoint, next: number): number {
  const corners: FloorPoint[] = [];
  for (let i = next, n = 0; n < p.route.length; i = (i + 1) % p.route.length, n++) {
    corners.push(p.route[i]!);
    if (p.stops[i] !== null) break;
  }
  return groundLength(at, corners, p.gait.space);
}
