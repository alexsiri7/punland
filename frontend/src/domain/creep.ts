import { type FloorPoint, footprint, insideObstacle, insidePolygon, nearestFree, walkPath } from './geometry';
import { stepToward } from './pace';
import { walkSpace } from './walkspace';

/**
 * A character creeping up behind the one the player talks to (`Room.creeps`, scenes spec "Creeping
 * up during a chat"), as pure geometry on the floor of a room in metres: where from, how close, and
 * the way there. app/creep.ts times it.
 */

/** How fast it creeps, in m/s: a third of a walk. */
export const CREEP_PACE = 0.35;
/** How close behind the other it gets before that one turns round, in metres. */
export const CREEP_NEAR_M = 0.85;
/** How far from there it sets off, at least and as a rule, in metres. */
const RUN_UP_M = { least: 0.8, usual: 2.2 } as const;

export interface CreepWay {
  /** Right behind the one crept up on. */
  near: FloorPoint;
  /** Where it sets off from and strolls on to, one either side behind the other; both the same where the floor has only one. */
  ends: readonly [FloorPoint, FloorPoint];
}

const gap = (a: FloorPoint, b: FloorPoint) => Math.hypot(a.x - b.x, a.y - b.y);

/** The footprints of who and what stands at `standing` (metres), in the walk space. */
function footprints(standing: readonly FloorPoint[]): FloorPoint[][] {
  const space = walkSpace('metres');
  return standing.map((at) => footprint(space.to(at)));
}

/**
 * The way to creep up behind the character at `upOn`, whose back is to where the player at `player`
 * isn't, on `floor` clear of those at `standing` (all in metres); null where there is no room for it.
 */
export function creepWay(
  upOn: FloorPoint,
  player: FloorPoint,
  floor: readonly FloorPoint[],
  standing: readonly FloorPoint[],
): CreepWay | null {
  const apart = gap(upOn, player);
  if (apart < 1e-6) return null;
  const space = walkSpace('metres');
  const back = { x: (upOn.x - player.x) / apart, y: (upOn.y - player.y) / apart };
  const poly = floor.map((p) => space.to(p));
  const others = footprints(standing);
  /** The point `behind` the other and `aside` of its back, if someone can stand there. */
  const spot = (behind: number, aside: number): FloorPoint | null => {
    const at = { x: upOn.x + back.x * behind - back.y * aside, y: upOn.y + back.y * behind + back.x * aside };
    const p = space.to(at);
    return insidePolygon(p, poly) && !others.some((o) => insideObstacle(p, o)) ? at : null;
  };
  // Straight behind, unless the floor ends or someone stands there: then the nearest that is free,
  // if that is still behind.
  const wanted = { x: upOn.x + back.x * CREEP_NEAR_M, y: upOn.y + back.y * CREEP_NEAR_M };
  const near = space.from(nearestFree(space.to(wanted), poly, [...others, ...footprints([upOn, player])]));
  if ((near.x - upOn.x) * back.x + (near.y - upOn.y) * back.y <= 0 || gap(near, upOn) > 2 * CREEP_NEAR_M) return null;
  const end = (side: 1 | -1): FloorPoint | null => {
    let best: { at: FloorPoint; worth: number } | null = null;
    for (const behind of [0.2, 0.5, 0.8, 1.1, 1.4, 1.7, 2, 2.3])
      for (const aside of [0.5, 0.75, 1, 1.25, 1.5, 1.75, 2, 2.25, 2.5]) {
        const at = spot(behind, side * aside);
        if (!at) continue;
        const run = gap(at, near);
        // As long a run-up as there is, up to the usual; of those as long, the one nearest to it.
        const worth = -Math.abs(run - RUN_UP_M.usual);
        if (run >= RUN_UP_M.least && (!best || worth > best.worth)) best = { at, worth };
      }
    return best?.at ?? null;
  };
  const [left, right] = [end(-1), end(1)];
  if (!left && !right) return null;
  return { near, ends: [(left ?? right)!, (right ?? left)!] };
}

/** The way from `from` to `to` on `floor`, round those at `standing` (all in metres): its corners, `to` last. */
export function creepPath(from: FloorPoint, to: FloorPoint, floor: readonly FloorPoint[], standing: readonly FloorPoint[]): FloorPoint[] {
  const space = walkSpace('metres');
  return walkPath(space.to(from), space.to(to), floor.map((p) => space.to(p)), footprints(standing)).map((p) => space.from(p));
}

/** `reach` metres on along `path` from `at`: where that gets to, and what is left of the way. */
export function alongPath(at: FloorPoint, path: readonly FloorPoint[], reach: number): { at: FloorPoint; path: FloorPoint[] } {
  let now = at;
  const left = [...path];
  while (left.length > 0 && reach > 0) {
    const step = stepToward(now, left[0]!, reach);
    now = step.at;
    reach -= step.used;
    if (!step.there) break;
    left.shift();
  }
  return { at: now, path: left };
}
