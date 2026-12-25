import type { Visit } from './content';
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
import {
  type FloorPoint,
  insideObstacle,
  insidePolygon,
  nearestFree,
  nearestWalkable,
  segmentFree,
  smoothPath,
  walkPath,
} from './geometry';
import { easedSpeed, groundLength, ROUND_RADIUS, stepToward } from './pace';
import { type Gait, groundSpaceOf, SCENE_GAIT } from './patrol';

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
  /** Ground velocity (m/s) from the previous step, for smooth local avoidance (#521). */
  readonly velocity?: FloorPoint;
  /** Coming or going: how long it has waited while blocked or making no net progress, in ms (#495, #521). */
  readonly waited?: number;
  /** Shortest remaining route length (m) reached on this trip, to detect pinch-point ping-pong. */
  readonly bestDist?: number;
  /** Whether this trip has already re-planned round someone after waiting GIVE_WAY_MS. */
  readonly replanned?: boolean;
  /** Whether this trip found no way round after waiting GIVE_WAY_MS, so it yields and walks on without deadlocking. */
  readonly yielded?: boolean;
}

const ZERO: FloorPoint = { x: 0, y: 0 };
const distance = (a: FloorPoint, b: FloorPoint) => Math.hypot(a.x - b.x, a.y - b.y);

/**
 * The way from one point to another: round the floor's dents when on the walkable floor (routing
 * through the nearest walkable entry/exit point when one endpoint is off-floor, and falling back to
 * obstacle-free floor routing if static footprints box in `from` so visitors never vanish mid-room).
 */
function way(v: Pick<Visitor, 'floor' | 'obstacles' | 'gait'>, from: FloorPoint, to: FloorPoint): FloorPoint[] {
  if (v.floor.length < 3) return [{ ...to }];
  const fromIn = insidePolygon(from, v.floor);
  const toIn = insidePolygon(to, v.floor);
  if (!fromIn && !toIn) return [{ ...to }];

  const routeOnFloor = (a: FloorPoint, b: FloorPoint): FloorPoint[] => {
    let corners = walkPath(a, b, v.floor, v.obstacles);
    const end = corners.at(-1);
    if (!end || distance(end, b) > 0.1) {
      const clear = walkPath(a, b, v.floor, []);
      if (clear.length > 0 && distance(clear.at(-1)!, b) < (end ? distance(end, b) : Infinity)) {
        corners = clear;
      }
    }
    if (corners.length === 0 || (corners.length === 1 && distance(corners[0]!, a) < 1e-6 && distance(a, b) > 1e-3)) {
      corners = [{ ...b }];
    }
    return v.gait.ease ? smoothPath(a, corners, v.floor, v.obstacles, ROUND_RADIUS, v.gait.space) : corners;
  };

  if (fromIn && toIn) return routeOnFloor(from, to);

  if (fromIn && !toIn) {
    const exitCandidate = nearestFree(to, v.floor, v.obstacles);
    const exit = insidePolygon(exitCandidate, v.floor) ? exitCandidate : nearestWalkable(to, v.floor);
    const onFloorLeg = distance(from, exit) > 1e-6 ? routeOnFloor(from, exit) : [];
    return [...onFloorLeg, { ...to }];
  }

  // !fromIn && toIn
  const entryCandidate = nearestFree(from, v.floor, v.obstacles);
  const entry = insidePolygon(entryCandidate, v.floor) ? entryCandidate : nearestWalkable(from, v.floor);
  const onFloorLeg = distance(entry, to) > 1e-6 ? routeOnFloor(entry, to) : [{ ...to }];
  return distance(from, entry) > 1e-6 ? [entry, ...onFloorLeg] : onFloorLeg;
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
  return {
    ...v,
    phase: 'going',
    left: 0,
    at: { ...at },
    route: way(v, at, v.door),
    speed: 0,
    velocity: ZERO,
    waited: 0,
    bestDist: Infinity,
    replanned: false,
    yielded: false,
  };
}

/**
 * Its visits `dtMs` later: away, it comes in from its door once its time away is over; coming, it
 * walks in at its gait's pace to its spot and is here; here, it sets off out once its stay is over
 * (from its spot: one on its rounds is set off from where it is by `leave`); going, it walks out
 * to its door and is away. While coming or going, it smoothly steers clear of `others` (#521),
 * falling back to waiting up to GIVE_WAY_MS and re-planning only when steering cannot find a way.
 */
export function visitStep(v: Visitor, dtMs: number, others: readonly OtherWalker[] = []): Visitor {
  const dt = Math.max(0, dtMs);
  switch (v.phase) {
    case 'away':
      if (v.left > dt) return { ...v, left: v.left - dt };
      return {
        ...v,
        phase: 'coming',
        left: 0,
        at: { ...v.door },
        route: way(v, v.door, v.spot),
        speed: 0,
        velocity: ZERO,
        waited: 0,
        bestDist: Infinity,
        replanned: false,
        yielded: false,
      };
    case 'here':
      if (v.left > dt) return { ...v, left: v.left - dt };
      return leave(v, v.spot);
    case 'coming':
    case 'going': {
      const ground = groundSpaceOf(v.gait);
      let at = v.at;
      let route = [...v.route];
      let speed = v.speed ?? 0;
      let velocity = v.velocity ?? ZERO;
      let waited = v.waited ?? 0;
      let bestDist = v.bestDist ?? Infinity;
      let replanned = v.replanned ?? false;
      let yielded = v.yielded ?? false;

      if (yielded && mustLetPass(at, others, ground)) return { ...v, speed: 0, velocity: ZERO };
      let remainMs = dt;
      if (others.length > 0 && !yielded && route.length > 0) {
        let left = dt;
        const maxGuards = Math.max(4 * route.length + 8, Math.ceil(left / MAX_STEER_MS) * 4 + 16);
        for (let guard = 0; left > 1e-6 && route.length > 0 && guard < maxGuards; guard++) {
          const chunk = Math.min(left, MAX_STEER_MS);
          // Standing still at a door or spot, wait briefly rather than stepping out right in front
          // of a moving walker who is already passing by.
          if (speed === 0 && waited < GIVE_WAY_MS && someonePassing(at, others, ground)) {
            waited += chunk;
            return { ...v, at, route, speed: 0, velocity: ZERO, waited, bestDist, replanned, yielded };
          }
          const end = route.at(-1)!;
          const onFloor = v.floor.length >= 3 && insidePolygon(at, v.floor);
          const blocking = v.obstacles.filter((o) => !insideObstacle(at, o) && !insideObstacle(end, o));

          if (onFloor) {
            while (route.length > 1) {
              if (!segmentFree(at, route[1]!, v.floor, blocking)) break;
              const dHere = distance(at, route[0]!);
              const dAfter = distance(at, route[1]!);
              const dSeg = distance(route[0]!, route[1]!);
              if (dAfter < dSeg || dHere < 15) route.shift();
              else break;
            }
            if (!segmentFree(at, route[0]!, v.floor, blocking) && insidePolygon(end, v.floor)) {
              const nearAt = { x: at.x + (route[0]!.x - at.x) * 1e-3, y: at.y + (route[0]!.y - at.y) * 1e-3 };
              if (!insidePolygon(nearAt, v.floor) || !segmentFree(nearAt, route[0]!, v.floor, blocking)) {
                route = way(v, at, end);
              }
            }
          }
          while (route.length > 1 && distance(at, route[0]!) < 1e-6) route.shift();

          const pace = v.gait.ease ? easedSpeed(speed, v.gait.pace, groundLength(at, route, v.gait.space), chunk) : v.gait.pace;
          const targetOnFloor = onFloor && v.floor.length >= 3 && insidePolygon(route[0]!, v.floor);
          const res = steerStep({
            at,
            target: route[0]!,
            goal: end,
            speed: pace,
            dtMs: chunk,
            velocity,
            others,
            floor: targetOnFloor ? v.floor : [],
            obstacles: targetOnFloor ? v.obstacles : [],
            space: v.gait.space,
            ground,
          });

          const check = checkSteerProgress(at, route, res, chunk, { waited, bestDist }, ground);
          waited = check.waited;
          bestDist = check.bestDist;

          if (check.action === 'wait') {
            return { ...v, at, route, speed: 0, velocity: ZERO, waited, bestDist, replanned, yielded };
          }
          if (check.action === 'giveUp') {
            if (!replanned) {
              const walkable = v.floor.length >= 3 && insidePolygon(at, v.floor) && insidePolygon(end, v.floor);
              if (walkable) {
                const round = others.map((o) => clearanceFrom(at, otherAt(o))).filter((z): z is FloorPoint[] => z !== null);
                if (round.length > 0) {
                  const raw = walkPath(at, end, v.floor, [...v.obstacles, ...round]);
                  const detourEnd = raw.at(-1);
                  if (detourEnd && distance(detourEnd, end) <= 1e-3) {
                    const detour = v.gait.ease
                      ? smoothPath(at, raw, v.floor, [...v.obstacles, ...round], ROUND_RADIUS, v.gait.space)
                      : raw;
                    return { ...v, at, route: detour, speed: 0, velocity: ZERO, waited: 0, bestDist: Infinity, replanned: true, yielded: false };
                  }
                }
              }
            }
            yielded = true;
            waited = GIVE_WAY_MS;
            break;
          }

          at = res.at;
          velocity = res.velocity;
          speed = pace;
          if (!res.there) {
            left -= chunk;
            continue;
          }
          left -= pace > 0 ? Math.min(chunk, (res.used / pace) * 1000) : chunk;
          route.shift();
        }
        if (route.length === 0) {
          return v.phase === 'coming'
            ? { ...v, phase: 'here', left: v.stayMs, at, route, speed: 0, velocity: ZERO, waited: 0, bestDist: Infinity, replanned: false, yielded: false }
            : { ...v, phase: 'away', left: v.awayMs, at, route, speed: 0, velocity: ZERO, waited: 0, bestDist: Infinity, replanned: false, yielded: false };
        }
      if (!yielded) return { ...v, at, route, speed, velocity, waited, bestDist, replanned, yielded };
        remainMs = left;
      }

      if (route.length > 0 && v.floor.length >= 3 && insidePolygon(at, v.floor)) {
        const end = route.at(-1)!;
        const blocking = v.obstacles.filter((o) => !insideObstacle(at, o) && !insideObstacle(end, o));
        if (!segmentFree(at, route[0]!, v.floor, blocking) && insidePolygon(end, v.floor)) {
          route = way(v, at, end);
        }
      }

      const nextSpeed = v.gait.ease ? easedSpeed(speed, v.gait.pace, groundLength(at, route, v.gait.space), remainMs) : v.gait.pace;
      const walked = walkAlong(at, route, (nextSpeed * remainMs) / 1000, v.gait, ground, remainMs);
      if (walked.route.length > 0) {
        return {
          ...v,
          at: walked.at,
          route: walked.route,
          speed: nextSpeed,
          velocity: walked.velocity,
          waited,
          replanned,
          yielded,
        };
      }
      return v.phase === 'coming'
        ? { ...v, phase: 'here', left: v.stayMs, at: walked.at, route: walked.route, speed: 0, velocity: ZERO, waited: 0, replanned: false, yielded: false }
        : { ...v, phase: 'away', left: v.awayMs, at: walked.at, route: walked.route, speed: 0, velocity: ZERO, waited: 0, replanned: false, yielded: false };
    }
  }
}

/** Walks `reach` (the room's floor units) along the corners of `route` from `at`: where it is, the corners still ahead, and its ground velocity. */
function walkAlong(
  at: FloorPoint,
  route: readonly FloorPoint[],
  reach: number,
  gait: Gait,
  ground: ReturnType<typeof groundSpaceOf>,
  dtMs: number,
): { at: FloorPoint; route: FloorPoint[]; velocity: FloorPoint } {
  let here = at;
  let prev = at;
  const ahead = [...route];
  while (ahead.length > 0) {
    const step = stepToward(here, ahead[0]!, reach, gait.space);
    prev = here;
    here = step.at;
    if (!step.there) {
      const dt = dtMs / 1000;
      const a = ground.from(prev);
      const b = ground.from(here);
      return {
        at: here,
        route: ahead,
        velocity: dt > 1e-9 ? { x: (b.x - a.x) / dt, y: (b.y - a.y) / dt } : ZERO,
      };
    }
    reach -= step.used;
    ahead.shift();
  }
  return { at: here, route: ahead, velocity: ZERO };
}
