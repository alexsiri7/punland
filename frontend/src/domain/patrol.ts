import type { Patrol, PatrolPoint, PatrolStop } from './content';
import { type FloorPoint, insideObstacle, insidePolygon, segmentFree, smoothPath, walkPath } from './geometry';
import {
  checkSteerProgress,
  clearanceFrom,
  GIVE_WAY_MS,
  MAX_STEER_MS,
  otherAt,
  type OtherWalker,
  someonePassing,
  steerStep,
} from './giveway';
import { easedSpeed, groundLength, ROUND_RADIUS, SAME_SPACE, stepToward } from './pace';
import { type WalkSpace, walkSpace } from './walkspace';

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
  /** Ground velocity (m/s) from the previous step, for smooth local avoidance (#521). */
  readonly velocity?: FloorPoint;
  /** The room's walkable floor and the footprints of what stands still, to steer and find a way round someone (#495, #521). */
  readonly floor?: readonly FloorPoint[];
  readonly obstacles?: readonly (readonly FloorPoint[])[];
  /** How long it has waited while blocked or making no net progress toward its next stop, in ms (#495, #521). */
  readonly waited?: number;
  /** Shortest remaining route length (m) reached on this leg, to detect pinch-point ping-pong. */
  readonly bestDist?: number;
  /** Whether this leg has already re-planned round someone after waiting GIVE_WAY_MS. */
  readonly replanned?: boolean;
  /** Whether this leg found no way round after waiting GIVE_WAY_MS, so it yields and walks on without deadlocking. */
  readonly yielded?: boolean;
}

/**
 * A step of the rounds: where the character is afterwards, whether it is walking, and the points
 * of the patrol it reached on the way, in order (as in `stops`).
 */
export interface PatrolStep {
  patroller: Patroller;
  walking: boolean;
  arrived: readonly number[];
  /** Whether it stands waiting for someone blocking its way (#495, #521), not at a point of its patrol. */
  waiting?: boolean;
}

/** A point of a patrol as a stop: a bare floor point is a stop that does nothing of its own. */
export function patrolStop(point: PatrolPoint): PatrolStop {
  return isPatrolStop(point) ? point : { at: point };
}

export function isPatrolStop(point: PatrolPoint): point is PatrolStop {
  return 'at' in point;
}

const ZERO: FloorPoint = { x: 0, y: 0 };
const distance = (a: FloorPoint, b: FloorPoint) => Math.hypot(a.x - b.x, a.y - b.y);

/** Walk space <-> ground metres for local avoidance: `space` in a metres room, else the standard camera lens. */
export function groundSpaceOf(gait: Gait): WalkSpace {
  return gait.ease ? gait.space : walkSpace('metres');
}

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

/** Index of the next stop in `p.route` starting from `next`. */
function stopIndex(p: Patroller, next: number): number {
  let stop = next;
  for (let n = 0; n < p.route.length && p.stops[stop] === null; n++) stop = (stop + 1) % p.route.length;
  return stop;
}

/** Replaces the current leg (from the previous stop to `stop`) with `leg`, preserving the rest of the loop. */
function spliceLeg(p: Patroller, next: number, stop: number, leg: readonly FloorPoint[]): Pick<Patroller, 'route' | 'stops' | 'next'> {
  const route: FloorPoint[] = [];
  const stops: (number | null)[] = [];
  leg.forEach((corner, j) => {
    route.push(corner);
    stops.push(j === leg.length - 1 ? p.stops[stop]! : null);
  });
  // Find the first corner of the current leg (right after the previous stop), so skipped corners
  // of this leg are never copied onto the end of the loop.
  let legStart = next;
  for (let n = 0; n < p.route.length; n++) {
    const prev = (legStart + p.route.length - 1) % p.route.length;
    if (p.stops[prev] !== null) break;
    legStart = prev;
  }
  for (let i = (stop + 1) % p.route.length; i !== legStart; i = (i + 1) % p.route.length) {
    route.push(p.route[i]!);
    stops.push(p.stops[i]!);
  }
  return { route, stops, next: 0 };
}

/**
 * Its rounds with the way from `at` to its next point found afresh round `others`' clearance as
 * well as what stands still (#495, #521); null if there is no way round them to that point on the floor.
 */
function wayRound(p: Patroller, at: FloorPoint, next: number, others: readonly OtherWalker[]): Patroller | null {
  const floor = p.floor ?? [];
  const stop = stopIndex(p, next);
  const to = p.route[stop]!;
  if (floor.length < 3 || !insidePolygon(at, floor) || !insidePolygon(to, floor)) return null;
  // Round those it isn't already inside (falling back to a tighter ring when standing just outside KEEP_APART_M).
  const round = others.map((o) => clearanceFrom(at, otherAt(o))).filter((z): z is FloorPoint[] => z !== null);
  if (round.length === 0) return null;
  const leg = legOf(at, to, floor, [...(p.obstacles ?? []), ...round], p.gait);
  const end = leg.at(-1);
  // No way round them on the floor: walkPath stopped short of `to`.
  if (!end || distance(end, to) > 1e-3) return null;
  return { ...p, ...spliceLeg(p, next, stop, leg), waited: 0, bestDist: Infinity, replanned: true };
}

/** How long the whole loop is: nothing to walk when it is (about) nothing. */
function loopLength(route: readonly FloorPoint[]): number {
  return route.reduce((sum, corner, i) => sum + distance(corner, route[(i + 1) % route.length]!), 0);
}

/**
 * The rounds `dtMs` later: it walks on at its gait's pace, measured on the room's floor, towards its next corner, and at each point
 * of the patrol stands for its pause. When other walkers are nearby, it smoothly steers to stay
 * KEEP_APART_M apart on the floor, falling back to waiting up to GIVE_WAY_MS and re-planning only
 * when steering cannot find a way (#521). A loop with nothing to walk stands still.
 */
export function patrolStep(p: Patroller, dtMs: number, others: readonly OtherWalker[] = []): PatrolStep {
  if (p.route.length === 0 || loopLength(p.route) < 1e-6) return { patroller: p, walking: false, arrived: [] };
  let cur = p;
  let { at, next, pauseLeft, point } = cur;
  let speed = cur.speed ?? 0;
  let velocity = cur.velocity ?? ZERO;
  let waited = cur.waited ?? 0;
  let bestDist = cur.bestDist ?? Infinity;
  let replanned = cur.replanned ?? false;
  let yielded = cur.yielded ?? false;
  const floor = cur.floor ?? [];
  const obstacles = cur.obstacles ?? [];
  const ground = groundSpaceOf(cur.gait);
  const arrived: number[] = [];
  let left = Math.max(0, dtMs);
  const maxGuards = Math.max(4 * cur.route.length + 8, Math.ceil(left / MAX_STEER_MS) * 4 + 16);

  for (let guard = 0; left > 1e-6 && guard < maxGuards; guard++) {
    if (pauseLeft > 0) {
      const spent = Math.min(pauseLeft, left);
      pauseLeft -= spent;
      left -= spent;
      speed = 0;
      velocity = ZERO;
      continue;
    }

    if (others.length > 0 && !yielded) {
      const chunk = Math.min(left, MAX_STEER_MS);
      // Standing still at a stop, wait politely rather than stepping out into a moving walker
      // who is already passing right by (avoiding sudden overlap recoil or cutting across their nose).
      if (speed === 0 && waited < GIVE_WAY_MS && someonePassing(at, others, ground)) {
        waited += chunk;
        return {
          patroller: { ...cur, at, next, pauseLeft, point, speed: 0, velocity: ZERO, waited, bestDist, replanned, yielded },
          walking: false,
          arrived,
          waiting: true,
        };
      }
      const onFloor = floor.length >= 3 && insidePolygon(at, floor);
      let stop = stopIndex(cur, next);
      const goal = cur.route[stop]!;
      const blocking = obstacles.filter((o) => !insideObstacle(at, o) && !insideObstacle(goal, o));

      // Skip intermediate corners that steering already carried us past, and re-route around
      // static corners if steering nudged us behind a dent in the floor.
      if (onFloor) {
        while (cur.stops[next] === null) {
          const after = (next + 1) % cur.route.length;
          if (!segmentFree(at, cur.route[after]!, floor, blocking)) break;
          const dHere = distance(at, cur.route[next]!);
          const dAfter = distance(at, cur.route[after]!);
          const dSeg = distance(cur.route[next]!, cur.route[after]!);
          if (dAfter < dSeg || dHere < 15) next = after;
          else break;
        }
        if (!segmentFree(at, cur.route[next]!, floor, blocking) && insidePolygon(goal, floor)) {
          const leg = legOf(at, goal, floor, obstacles, cur.gait);
          cur = { ...cur, ...spliceLeg(cur, next, stop, leg) };
          next = cur.next;
          stop = stopIndex(cur, next);
        }
      }
      while (cur.stops[next] === null && distance(at, cur.route[next]!) < 1e-6) {
        next = (next + 1) % cur.route.length;
      }

      const ahead = legCorners(cur, next);
      const target = ahead[0]!;
      const goalNow = ahead.at(-1)!;
      const pace = cur.gait.ease ? easedSpeed(speed, cur.gait.pace, groundLength(at, ahead, cur.gait.space), chunk) : cur.gait.pace;
      const res = steerStep({
        at,
        target,
        goal: goalNow,
        speed: pace,
        dtMs: chunk,
        velocity,
        others,
        floor,
        obstacles,
        space: cur.gait.space,
        ground,
      });

      const check = checkSteerProgress(at, ahead, res, chunk, { waited, bestDist }, ground);
      waited = check.waited;
      bestDist = check.bestDist;

      if (check.action === 'wait') {
        return {
          patroller: { ...cur, at, next, pauseLeft, point, speed: 0, velocity: ZERO, waited, bestDist, replanned, yielded },
          walking: false,
          arrived,
          waiting: true,
        };
      }
      if (check.action === 'giveUp') {
        if (!replanned) {
          const round = wayRound(cur, at, next, others);
          if (round) {
            return {
              patroller: { ...round, at, speed: 0, velocity: ZERO, waited: 0, bestDist: Infinity, replanned: true, yielded: false },
              walking: false,
              arrived,
              waiting: true,
            };
          }
        }
        // No way round on the floor after waiting GIVE_WAY_MS: yield for this leg so we never deadlock.
        yielded = true;
        waited = GIVE_WAY_MS;
        continue;
      }

      at = res.at;
      velocity = res.velocity;
      speed = pace;
      if (!res.there) {
        left -= chunk;
        continue;
      }
      left -= pace > 0 ? Math.min(chunk, (res.used / pace) * 1000) : chunk;
      const reachedStop = cur.stops[next] ?? null;
      if (reachedStop !== null) {
        speed = 0;
        velocity = ZERO;
        waited = 0;
        bestDist = Infinity;
        replanned = false;
        yielded = false;
        pauseLeft = cur.pauseMs;
        point = reachedStop;
        arrived.push(reachedStop);
      }
      next = (next + 1) % cur.route.length;
      continue;
    }

    const target = cur.route[next]!;
    const pace = cur.gait.ease ? easedSpeed(speed, cur.gait.pace, toStop(cur, at, next), left) : cur.gait.pace;
    speed = pace;
    const step = stepToward(at, target, (pace * left) / 1000, cur.gait.space);
    const prev = at;
    at = step.at;
    if (!step.there) {
      const dt = left / 1000;
      if (dt > 1e-9) {
        const a = ground.from(prev);
        const b = ground.from(at);
        velocity = { x: (b.x - a.x) / dt, y: (b.y - a.y) / dt };
      }
      left = 0;
      break;
    }
    const spentMs = (step.used / pace) * 1000;
    if (spentMs > 1e-6) {
      const a = ground.from(prev);
      const b = ground.from(at);
      velocity = { x: (b.x - a.x) / (spentMs / 1000), y: (b.y - a.y) / (spentMs / 1000) };
    }
    left -= spentMs;
    const stop = cur.stops[next] ?? null;
    if (stop !== null) {
      speed = 0;
      velocity = ZERO;
      waited = 0;
      bestDist = Infinity;
      replanned = false;
      yielded = false;
      pauseLeft = cur.pauseMs;
      point = stop;
      arrived.push(stop);
    }
    next = (next + 1) % cur.route.length;
  }
  return {
    patroller: { ...cur, at, next, pauseLeft, point, speed, velocity, waited, bestDist, replanned, yielded },
    walking: pauseLeft <= 0,
    arrived,
  };
}

/** The corners of the current leg from `next` through the next stop (inclusive). */
function legCorners(p: Patroller, next: number): FloorPoint[] {
  const corners: FloorPoint[] = [];
  for (let i = next, n = 0; n < p.route.length; i = (i + 1) % p.route.length, n++) {
    corners.push(p.route[i]!);
    if (p.stops[i] !== null) break;
  }
  return corners;
}

/** How far it still walks from `at` to the next point of its patrol, through the corners from `next`, on the floor. */
function toStop(p: Patroller, at: FloorPoint, next: number): number {
  return groundLength(at, legCorners(p, next), p.gait.space);
}
