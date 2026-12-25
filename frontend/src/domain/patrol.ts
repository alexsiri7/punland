import { isPatrolPool, type Patrol, type PatrolEntry, type PatrolPoint, type PatrolStop } from './content';
import { resolvePatrolPath } from './errand';
import {
  type FloorPoint,
  insideObstacle,
  insidePolygon,
  segmentFree,
  smoothPath,
  walkPath,
} from './geometry';
import {
  checkSteerProgress,
  clearanceFrom,
  GIVE_WAY_MS,
  MAX_STEER_MS,
  mustLetPass,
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
  /** Optional per-stop pause overrides indexed by stop number (`0` = start, `1..n` = path stops). */
  readonly stopPauses?: readonly (number | undefined)[];
  /** Errand mode (schema 1.60, #583): walk each stop once instead of looping, then mark `done`. */
  readonly once?: boolean;
  /** True once a `once: true` errand has finished pausing at its final stop. */
  readonly done?: boolean;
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
  /** True once a `once: true` errand has finished its final stop (schema 1.60, #583). */
  done?: boolean;
}

/** Optional overrides when building a `Patroller` (errand mode, per-stop pauses, initial pause). */
export interface PatrollerOptions {
  /** Override `patrol.once` (walk stops once without looping back to `at`). */
  readonly once?: boolean;
  /** Per-stop pause overrides indexed by stop number (`0` = start, `1..n` = path stops). */
  readonly stopPauses?: readonly (number | undefined)[];
  /** Whether to pause at `at` before walking to the first stop (defaults to `true` for loops, `false` for `once`). */
  readonly startPaused?: boolean;
  /** Seed for resolving any `{ pick, from }` pools in `patrol.path` (defaults to `0`). */
  readonly seed?: number;
}

/** A point of a patrol as a stop: a bare floor point is a stop that does nothing of its own. */
export function patrolStop(point: PatrolPoint): PatrolStop {
  return isPatrolStop(point) ? point : { at: point };
}

export function isPatrolStop(point: PatrolEntry): point is PatrolStop {
  return !isPatrolPool(point) && 'at' in point;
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
  options: PatrollerOptions = {},
): Patroller {
  const once = options.once ?? Boolean(patrol.once);
  const resolved = resolvePatrolPath(patrol.path, options.seed ?? 0);
  const points = [at, ...resolved.map((stop) => stop.at)];
  const route: FloorPoint[] = [];
  const stops: (number | null)[] = [];
  const legCount = once ? points.length - 1 : points.length;
  for (let i = 0; i < legCount; i++) {
    const from = points[i]!;
    const point = (i + 1) % points.length;
    const to = points[point]!;
    const leg = legOf(from, to, floor, obstacles, gait);
    leg.forEach((corner, j) => {
      route.push(corner);
      stops.push(j === leg.length - 1 ? point : null);
    });
  }
  const pauseMs = Math.max(0, patrol.pauseMs ?? PATROL_PAUSE_MS);
  const stopPauses =
    options.stopPauses ??
    (resolved.some((s) => s.pauseMs !== undefined) ? [undefined, ...resolved.map((s) => s.pauseMs)] : undefined);
  const startPaused = options.startPaused ?? !once;
  return {
    route,
    stops,
    pauseMs,
    ...(stopPauses !== undefined && { stopPauses }),
    ...(once && { once: true }),
    at: { ...at },
    next: 0,
    pauseLeft: startPaused ? pauseMs : 0,
    point: 0,
    gait,
    floor,
    obstacles,
  };
}

/** The pause duration (ms) for stop number `stopNum`. */
function pauseFor(p: Patroller, stopNum: number): number {
  const override = p.stopPauses?.[stopNum];
  return override !== undefined ? Math.max(0, override) : p.pauseMs;
}

/** The next corner index after `i`, or `p.route.length` past the end of a `once` errand. */
function advanceIndex(p: Patroller, i: number): number {
  return p.once ? i + 1 : (i + 1) % p.route.length;
}

/**
 * The stop point number (`1..n`, or `0` for loop start) that `p` is currently walking toward
 * (while not paused and not done), or `null` if paused or finished.
 */
export function nextPatrolStop(p: Patroller): number | null {
  if (p.done || p.pauseLeft > 0 || p.route.length === 0 || p.next >= p.route.length) return null;
  const idx = stopIndex(p, p.next);
  return p.stops[idx] ?? null;
}

/**
 * Marks `p` as having arrived at its upcoming stop at `at` (used after queue walking brings a
 * character to slot 0 of a queued stop), setting its stop pause and advancing `next`.
 */
export function arrivePatrolStop(p: Patroller, at: FloorPoint): { patroller: Patroller; arrived: number } | null {
  if (p.done || p.route.length === 0 || p.next >= p.route.length) return null;
  const stop = stopIndex(p, p.next);
  const point = p.stops[stop] ?? null;
  if (point === null) return null;
  return {
    patroller: {
      ...p,
      at: { ...at },
      next: advanceIndex(p, stop),
      pauseLeft: pauseFor(p, point),
      point,
      speed: 0,
      velocity: ZERO,
      waited: 0,
      bestDist: Infinity,
      replanned: false,
      yielded: false,
    },
    arrived: point,
  };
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
  if (!walkable) return [{ ...to }];
  let corners = walkPath(from, to, floor, obstacles);
  const end = corners.at(-1);
  if (!end || distance(end, to) > 0.1) {
    const clear = walkPath(from, to, floor, []);
    if (clear.length > 0 && distance(clear.at(-1)!, to) < (end ? distance(end, to) : Infinity)) {
      corners = clear;
    }
  }
  return gait.ease ? smoothPath(from, corners, floor, obstacles, ROUND_RADIUS, gait.space) : corners;
}

/** Index of the next stop in `p.route` starting from `next`. */
function stopIndex(p: Patroller, next: number): number {
  let stop = next;
  if (p.once) {
    while (stop < p.route.length - 1 && p.stops[stop] === null) stop++;
    return stop;
  }
  for (let n = 0; n < p.route.length && p.stops[stop] === null; n++) stop = (stop + 1) % p.route.length;
  return stop;
}

/** Replaces the current leg (from the previous stop to `stop`) with `leg`, preserving the rest of the route. */
function spliceLeg(p: Patroller, next: number, stop: number, leg: readonly FloorPoint[]): Pick<Patroller, 'route' | 'stops' | 'next'> {
  if (p.once) {
    let legStart = next;
    while (legStart > 0 && p.stops[legStart - 1] === null) legStart--;
    const route: FloorPoint[] = [...p.route.slice(0, legStart)];
    const stops: (number | null)[] = [...p.stops.slice(0, legStart)];
    leg.forEach((corner, j) => {
      route.push(corner);
      stops.push(j === leg.length - 1 ? p.stops[stop]! : null);
    });
    for (let i = stop + 1; i < p.route.length; i++) {
      route.push(p.route[i]!);
      stops.push(p.stops[i]!);
    }
    return { route, stops, next: legStart };
  }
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
  const round = others.map((o) => clearanceFrom(at, otherAt(o))).filter((z): z is FloorPoint[] => z !== null);
  if (round.length === 0) return null;
  const obstacles = [...(p.obstacles ?? []), ...round];
  const raw = walkPath(at, to, floor, obstacles);
  const end = raw.at(-1);
  if (!end || distance(end, to) > 1e-3) return null;
  const leg = p.gait.ease ? smoothPath(at, raw, floor, obstacles, ROUND_RADIUS, p.gait.space) : raw;
  return { ...p, ...spliceLeg(p, next, stop, leg), waited: 0, bestDist: Infinity, replanned: true };
}

/** How long the whole route is: nothing to walk when it is (about) nothing. */
function routeLength(p: Patroller): number {
  if (p.once) {
    let sum = distance(p.at, p.route[0]!);
    for (let i = 0; i < p.route.length - 1; i++) sum += distance(p.route[i]!, p.route[i + 1]!);
    return sum;
  }
  return p.route.reduce((sum, corner, i) => sum + distance(corner, p.route[(i + 1) % p.route.length]!), 0);
}

/**
 * The rounds `dtMs` later: it walks on at its gait's pace, measured on the room's floor, towards its next corner, and at each point
 * of the patrol stands for its pause. When other walkers are nearby, it smoothly steers to stay
 * KEEP_APART_M apart on the floor, falling back to waiting up to GIVE_WAY_MS and re-planning only
 * when steering cannot find a way (#521). A loop with nothing to walk stands still.
 */
export function patrolStep(p: Patroller, dtMs: number, others: readonly OtherWalker[] = []): PatrolStep {
  if (p.done) return { patroller: p, walking: false, arrived: [], done: true };
  if (p.route.length === 0 || (!p.once && routeLength(p) < 1e-6)) {
    return p.once
      ? { patroller: { ...p, done: true }, walking: false, arrived: [], done: true }
      : { patroller: p, walking: false, arrived: [] };
  }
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

    if (cur.once && next >= cur.route.length) {
      return {
        patroller: { ...cur, at, next, pauseLeft: 0, point, speed: 0, velocity: ZERO, waited: 0, bestDist: Infinity, replanned: false, yielded: false, done: true },
        walking: false,
        arrived,
        done: true,
      };
    }

    // Even when no other walkers are nearby or this leg has yielded, if steering previously nudged
    // `at` behind a concave floor corner, re-route on the floor so we never cut across a dent.
    const onFloorNow = floor.length >= 3 && insidePolygon(at, floor);
    if (onFloorNow) {
      const stopNow = stopIndex(cur, next);
      const goalNow0 = cur.route[stopNow]!;
      const blockingNow = obstacles.filter((o) => !insideObstacle(at, o) && !insideObstacle(goalNow0, o));
      if (!segmentFree(at, cur.route[next]!, floor, blockingNow) && insidePolygon(goalNow0, floor)) {
        const leg = legOf(at, goalNow0, floor, obstacles, cur.gait);
        cur = { ...cur, ...spliceLeg(cur, next, stopNow, leg) };
        next = cur.next;
      }
    }

    if (yielded && mustLetPass(at, others, ground)) {
      return {
        patroller: { ...cur, at, next, pauseLeft, point, speed: 0, velocity: ZERO, waited, bestDist, replanned, yielded },
        walking: false,
        arrived,
        waiting: true,
      };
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
          const after = advanceIndex(cur, next);
          if (after >= cur.route.length) break;
          if (!segmentFree(at, cur.route[after]!, floor, blocking)) break;
          const dHere = distance(at, cur.route[next]!);
          const dAfter = distance(at, cur.route[after]!);
          const dSeg = distance(cur.route[next]!, cur.route[after]!);
          if (dAfter < dSeg || dHere < 15) next = after;
          else break;
        }
        if (!segmentFree(at, cur.route[next]!, floor, blocking) && insidePolygon(goal, floor)) {
          const tgt = cur.route[next]!;
          const nearAt = { x: at.x + (tgt.x - at.x) * 1e-3, y: at.y + (tgt.y - at.y) * 1e-3 };
          if (!insidePolygon(nearAt, floor) || !segmentFree(nearAt, tgt, floor, blocking)) {
            const leg = legOf(at, goal, floor, obstacles, cur.gait);
            cur = { ...cur, ...spliceLeg(cur, next, stop, leg) };
            next = cur.next;
            stop = stopIndex(cur, next);
          }
        }
      }
      while (cur.stops[next] === null && distance(at, cur.route[next]!) < 1e-6) {
        const after = advanceIndex(cur, next);
        if (after >= cur.route.length) break;
        next = after;
      }

      const ahead = legCorners(cur, next);
      const target = ahead[0]!;
      const goalNow = ahead.at(-1)!;
      const stepOnFloor = onFloor && floor.length >= 3 && insidePolygon(target, floor);
      const pace = cur.gait.ease ? easedSpeed(speed, cur.gait.pace, groundLength(at, ahead, cur.gait.space), chunk) : cur.gait.pace;
      const res = steerStep({
        at,
        target,
        goal: goalNow,
        speed: pace,
        dtMs: chunk,
        velocity,
        others,
        floor: stepOnFloor ? floor : [],
        obstacles: stepOnFloor ? obstacles : [],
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
        pauseLeft = pauseFor(cur, reachedStop);
        point = reachedStop;
        arrived.push(reachedStop);
      }
      next = advanceIndex(cur, next);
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
      pauseLeft = pauseFor(cur, stop);
      point = stop;
      arrived.push(stop);
    }
    next = advanceIndex(cur, next);
  }
  const done = Boolean(cur.once && next >= cur.route.length && pauseLeft <= 0);
  return {
    patroller: {
      ...cur,
      at,
      next,
      pauseLeft,
      point,
      speed: done ? 0 : speed,
      velocity: done ? ZERO : velocity,
      waited,
      bestDist,
      replanned,
      yielded,
      ...(done && { done: true }),
    },
    walking: !done && pauseLeft <= 0,
    arrived,
    ...(done && { done: true }),
  };
}

/** The corners of the current leg from `next` through the next stop (inclusive). */
function legCorners(p: Patroller, next: number): FloorPoint[] {
  const corners: FloorPoint[] = [];
  if (p.once) {
    for (let i = next; i < p.route.length; i++) {
      corners.push(p.route[i]!);
      if (p.stops[i] !== null) break;
    }
    return corners;
  }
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
