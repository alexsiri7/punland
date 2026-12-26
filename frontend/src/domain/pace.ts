import type { FloorPoint, FloorUnits } from './geometry';
import type { WalkSpace } from './walkspace';

/**
 * How fast the player walks, in metres a second on the floor (#492): a brisk young adult. The walk clip
 * is played at the rate its feet keep to it (three3d/actor.ts), so they don't skate.
 */
export const WALK_PACE = 1.5;

/** How fast the room's characters walk (their rounds, their comings and goings, a cutscene's `move`), in m/s. */
export const NPC_PACE = 1.1;

/** How much faster a run (a double click) is than a walk. */
export const RUN_SCALE = 2;

/**
 * The paces of a room in scene pixels (none ship now), as they always were: across the walk space's
 * pixels a second, the player's 320 and an amble of 110 for the characters.
 */
const SCENE_PACE = { player: 320, npc: 110 } as const;

/**
 * How fast `who` walks a room in `units`, in those units a second: `mps` (its own pace in m/s, or
 * the default) in a room in metres; in scene pixels, the old pace, scaled as `mps` is to the default.
 */
export function paceIn(units: FloorUnits, who: 'player' | 'npc', mps?: number): number {
  const base = who === 'player' ? WALK_PACE : NPC_PACE;
  const own = mps !== undefined && Number.isFinite(mps) && mps > 0 ? mps : base;
  return units === 'metres' ? own : SCENE_PACE[who] * (own / base);
}

/** The same point both ways: the walk space of a room in scene pixels. */
export const SAME_SPACE: WalkSpace = { to: (p) => ({ ...p }), from: (p) => ({ ...p }) };

/**
 * A step from `at` towards `target` (both in the walk space), `reach` long as measured on the
 * room's floor (its units, through `space`): where it gets to, still in the walk space, how much of
 * `reach` the step used, and whether it got there. The walk space is a projective map of the
 * floor, so the point stays on the straight line between the two.
 */
export function stepToward(
  at: FloorPoint,
  target: FloorPoint,
  reach: number,
  space: WalkSpace = SAME_SPACE,
): { at: FloorPoint; used: number; there: boolean } {
  const a = space.from(at);
  const b = space.from(target);
  const gap = Math.hypot(b.x - a.x, b.y - a.y);
  if (gap <= reach) return { at: { ...target }, used: gap, there: true };
  const t = reach / gap;
  return { at: space.to({ x: a.x + (b.x - a.x) * t, y: a.y + (b.y - a.y) * t }), used: reach, there: false };
}

/** How long the way through `path`'s corners from `from` (walk space) is on the room's floor, in its units. */
export function groundLength(from: FloorPoint, path: readonly FloorPoint[], space: WalkSpace = SAME_SPACE): number {
  let sum = 0;
  let prev = space.from(from);
  for (const corner of path) {
    const next = space.from(corner);
    sum += Math.hypot(next.x - prev.x, next.y - prev.y);
    prev = next;
  }
  return sum;
}

/** How long a walker takes to get up to its pace from standing, in seconds (#494). */
export const EASE_IN_S = 0.25;
/** How far before where it stops a walker starts slowing down, in metres (#494). */
export const EASE_OUT_M = 0.3;
/** The slowest a walker still on its way goes, in m/s, so the last few centimetres don't take for ever. */
const CREEP = 0.15;
/** How round a walker takes the bends of its way, in metres at most either side of each corner (#494). */
export const ROUND_RADIUS = 0.35;

/**
 * How fast a walker goes now (in the floor's units a second, for a room in metres), easing in and
 * out (#494): from `speed`, up to `pace` over EASE_IN_S, and slowing evenly over the last EASE_OUT_M
 * of the `left` it has still to walk to where it stops, to a standstill there.
 */
export function easedSpeed(speed: number, pace: number, left: number, dtMs: number): number {
  const up = Math.min(pace, Math.max(0, speed) + (pace / EASE_IN_S) * (dtMs / 1000));
  // An even slow-down that stops just there: v² = 2 a d, with a the one that takes pace to 0 over EASE_OUT_M.
  const down = Math.sqrt(Math.max(0, left) * (pace * pace) / EASE_OUT_M);
  return Math.max(Math.min(up, down, pace), Math.min(CREEP, pace));
}

/** How long a walk of `length` (metres) takes from standing to standing at `pace`, eased in and out. */
export function easedMs(length: number, pace: number): number {
  if (!(length > 0) || !(pace > 0)) return 0;
  const dt = 10;
  let speed = 0;
  let left = length;
  let ms = 0;
  for (let guard = 0; left > 1e-9 && guard < 100_000; guard++) {
    speed = easedSpeed(speed, pace, left, dt);
    left -= (speed * dt) / 1000;
    ms += dt;
  }
  return ms;
}

/** How often `meetingPoint` looks where the thing is, and how far ahead it looks, in ms. */
const MEET_STEP_MS = 50;
const MEET_AHEAD_MS = 10_000;

/**
 * Where a walker standing at `from` meets something that is at `at` now and moves on at `velocity`
 * (metres a second), walking straight to it at `pace`: the first place it is once the walker has had
 * the time to get there. One it can't catch up with is where it will be MEET_AHEAD_MS from now.
 */
export function meetingPoint(at: FloorPoint, velocity: FloorPoint, from: FloorPoint, pace: number): FloorPoint {
  let spot = { ...at };
  for (let ms = 0; ms <= MEET_AHEAD_MS; ms += MEET_STEP_MS) {
    spot = { x: at.x + (velocity.x * ms) / 1000, y: at.y + (velocity.y * ms) / 1000 };
    if (easedMs(Math.hypot(spot.x - from.x, spot.y - from.y), pace) <= ms) break;
  }
  return spot;
}
