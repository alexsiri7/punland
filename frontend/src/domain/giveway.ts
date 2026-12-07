import { type FloorPoint, FOOTPRINT_RADIUS, footprint, insideObstacle } from './geometry';
import { stepToward } from './pace';
import type { WalkSpace } from './walkspace';

/**
 * Walkers giving way to each other (#495): how far ahead on the floor, in metres, a walker looks
 * for someone in its way, and how long it waits for them before it finds a way round.
 */
export const LOOK_AHEAD_M = 0.6;
export const GIVE_WAY_MS = 1500;

/** How far apart two walkers keep: their footprints' radii twice over, and to spare for the octagon's flat sides (cos 22.5°) and the ellipse it is on. */
const CLEARANCE = 2.4;

/** The floor round someone that another walker keeps out of, in the walk space: their footprint, CLEARANCE times as big. */
export function clearance(at: FloorPoint): FloorPoint[] {
  return footprint(at, CLEARANCE);
}

/** How far walkers keep apart, in metres on the floor. */
export const KEEP_APART_M = 2 * FOOTPRINT_RADIUS;

/** How finely the way ahead is looked along, in metres. */
const SAMPLE_M = 0.1;

/**
 * Who of `others` (where they stand, in the walk space) a walker at `at` would come too close to
 * along `ahead` (the corners it walks through) within its next LOOK_AHEAD_M on the floor, if anyone:
 * a point of its way inside their clearance, nearer them than it is now (someone it is already
 * walking away from isn't in its way).
 */
export function inTheWay(
  at: FloorPoint,
  ahead: readonly FloorPoint[],
  others: readonly FloorPoint[],
  space: WalkSpace,
): FloorPoint | null {
  if (others.length === 0 || ahead.length === 0) return null;
  const zones = others.map((other) => ({ other, zone: clearance(other) }));
  const apart = (a: FloorPoint, b: FloorPoint) => Math.hypot(a.x - b.x, a.y - b.y);
  let here = at;
  let corner = 0;
  for (let looked = 0; looked < LOOK_AHEAD_M - 1e-9 && corner < ahead.length; ) {
    const step = stepToward(here, ahead[corner]!, Math.min(SAMPLE_M, LOOK_AHEAD_M - looked), space);
    here = step.at;
    looked += step.used;
    if (step.there) corner++;
    if (step.used <= 1e-9 && !step.there) break;
    for (const { other, zone } of zones) {
      if (insideObstacle(here, zone) && apart(here, other) < apart(at, other) - 1e-9) return other;
    }
  }
  return null;
}
