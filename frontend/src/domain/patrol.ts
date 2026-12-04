import type { Patrol } from './content';
import { type FloorPoint, insidePolygon, walkPath } from './geometry';

/**
 * How fast a character walks its rounds, in the walk space's scene pixels a second
 * (domain/walkspace.ts): an amble, well under the player's 320.
 */
export const PATROL_PACE = 110;

/** How long a character on its rounds stands at each point, when its patrol doesn't say. */
export const PATROL_PAUSE_MS = 2500;

/**
 * A character on its rounds (scenes spec, "Characters walk their rounds"), in a room's walk space:
 * the loop it walks, as the corners of its legs, and where it is on it.
 */
export interface Patroller {
  /** The loop's corners in order, each leg routed round the floor's dents and what stands still. */
  readonly route: readonly FloorPoint[];
  /** Whether the corner of the same index is a point of the patrol, where it stands a while. */
  readonly stops: readonly boolean[];
  readonly pauseMs: number;
  /** Where it is now. */
  readonly at: FloorPoint;
  /** The corner it is walking to, or will walk to once its pause is over. */
  readonly next: number;
  /** How long it still stands where it is, in ms. */
  readonly pauseLeft: number;
}

/** A step of the rounds: where the character is afterwards, and whether it is walking. */
export interface PatrolStep {
  patroller: Patroller;
  walking: boolean;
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
): Patroller {
  const points = [at, ...patrol.path];
  const route: FloorPoint[] = [];
  const stops: boolean[] = [];
  points.forEach((from, i) => {
    const to = points[(i + 1) % points.length]!;
    // On the walkable floor, round its dents; to or from a point off it (behind a counter, where
    // the player can't go), straight there.
    const walkable = floor.length >= 3 && insidePolygon(from, floor) && insidePolygon(to, floor);
    const leg = walkable ? walkPath(from, to, floor, obstacles) : [{ ...to }];
    leg.forEach((corner, j) => {
      route.push(corner);
      stops.push(j === leg.length - 1);
    });
  });
  const pauseMs = Math.max(0, patrol.pauseMs ?? PATROL_PAUSE_MS);
  return { route, stops, pauseMs, at: { ...at }, next: 0, pauseLeft: pauseMs };
}

/** How long the whole loop is: nothing to walk when it is (about) nothing. */
function loopLength(route: readonly FloorPoint[]): number {
  return route.reduce((sum, corner, i) => sum + distance(corner, route[(i + 1) % route.length]!), 0);
}

/**
 * The rounds `dtMs` later: it walks on at PATROL_PACE towards its next corner, and at each point
 * of the patrol stands for its pause. A loop with nothing to walk stands still.
 */
export function patrolStep(p: Patroller, dtMs: number): PatrolStep {
  if (p.route.length === 0 || loopLength(p.route) < 1e-6) return { patroller: p, walking: false };
  let { at, next, pauseLeft } = p;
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
    const gap = distance(at, target);
    const reach = (PATROL_PACE * left) / 1000;
    if (gap > reach) {
      const t = reach / gap;
      at = { x: at.x + (target.x - at.x) * t, y: at.y + (target.y - at.y) * t };
      left = 0;
      break;
    }
    left -= (gap / PATROL_PACE) * 1000;
    at = { ...target };
    if (p.stops[next]) pauseLeft = p.pauseMs;
    next = (next + 1) % p.route.length;
  }
  return { patroller: { ...p, at, next, pauseLeft }, walking: pauseLeft <= 0 };
}
