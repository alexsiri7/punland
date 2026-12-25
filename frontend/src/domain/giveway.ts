import {
  type FloorPoint,
  FOOTPRINT_RADIUS,
  footprint,
  insideObstacle,
  insidePolygon,
  nearestWalkable,
  segmentFree,
} from './geometry';
import { groundLength, stepToward } from './pace';
import type { WalkSpace } from './walkspace';

/**
 * Walkers avoiding each other (#495, #521): how far ahead on the floor, in metres, a walker looks
 * for someone in its way, and how long it waits when steering cannot find a way before re-planning.
 */
export const LOOK_AHEAD_M = 0.6;
export const GIVE_WAY_MS = 1500;

/** How far apart two walkers keep: their footprints' radii twice over, and to spare for the octagon's flat sides (cos 22.5°) and the ellipse it is on. */
const CLEARANCE = 2.4;

/** The floor round someone that another walker keeps out of, in the walk space: their footprint, CLEARANCE times as big. */
export function clearance(at: FloorPoint): FloorPoint[] {
  return footprint(at, CLEARANCE);
}

/**
 * A clearance polygon round `other` that `at` is outside of: full `clearance` when `at` is clear
 * of it, else a tighter `1.9 × footprint` ring so a walker standing just outside `KEEP_APART_M`
 * still re-plans round `other` instead of ignoring it; null if `at` is already inside both.
 */
export function clearanceFrom(at: FloorPoint, other: FloorPoint): FloorPoint[] | null {
  const full = clearance(other);
  if (!insideObstacle(at, full)) return full;
  const tight = footprint(other, 2.2);
  return insideObstacle(at, tight) ? null : tight;
}

/** How far walkers keep apart, in metres on the floor. */
export const KEEP_APART_M = 2 * FOOTPRINT_RADIUS;

/** Another walker to steer clear of: its position (in the caller's space) and optional ground velocity (m/s). */
export interface Neighbor {
  readonly at: FloorPoint;
  readonly velocity?: FloorPoint;
  /**
   * Who keeps to its way when the two meet (#725): `mine`, the walker steering; `theirs`, this
   * neighbor. Absent, each does its share. The player has the right of way over the characters.
   */
  readonly rightOfWay?: 'mine' | 'theirs' | undefined;
}

/** Another walker given either as a bare point (assumed standing still) or with its velocity. */
export type OtherWalker = FloorPoint | Neighbor;

const ZERO: FloorPoint = { x: 0, y: 0 };

/** The position of another walker (whether given as a bare point or a Neighbor). */
export function otherAt(other: OtherWalker): FloorPoint {
  return 'at' in other ? other.at : other;
}

/** The ground velocity (m/s) of another walker, or zero when standing still / unknown. */
export function otherVelocity(other: OtherWalker): FloorPoint {
  return 'at' in other && other.velocity !== undefined ? other.velocity : ZERO;
}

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
  others: readonly OtherWalker[],
  space: WalkSpace,
): FloorPoint | null {
  if (others.length === 0 || ahead.length === 0) return null;
  const zones = others.map((o) => {
    const other = otherAt(o);
    return { other, zone: clearance(other) };
  });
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

/** Maximum sub-step duration (ms) when steering locally so curves stay smooth and never tunnel. */
export const MAX_STEER_MS = 50;

/** Immediate next-step minimum separation (m): slightly above KEEP_APART_M to cover discrete frames. */
const HARD_APART_M = KEEP_APART_M + 0.01;
/** Steering cone radius (m): gives a gentle buffer for smooth arcs and simultaneous steps. */
const STEER_APART_M = KEEP_APART_M + 0.06;
/** Time horizon (s) for velocity-obstacle collision look-ahead. */
const HORIZON_S = 2.5;
/** Ignore neighbors farther than this (m). */
const LOOK_FAR_M = 6.0;
/** Weight of 1 / ttc collision avoidance penalty. */
const TTC_WEIGHT = 2.0;
/** A walker with the right of way leans aside this much (of TTC_WEIGHT) for one it would meet within LEAN_HORIZON_S (#725). */
const LEAN_WEIGHT = 0.35;
const LEAN_HORIZON_S = 2;
/** How far off its way (cos 45°) a lean goes at most: past it, turning away earns nothing. */
const LEAN_COS = 0.7;
/** Weight of frame-to-frame velocity smoothness. */
const SMOOTH_WEIGHT = 0.15;
/** Extra cost for standing still, so walkers prefer a side-step and slight slowdown over stopping. */
const STOP_PENALTY = 0.5;
/** Soft penalty for heading toward a floor edge or static obstacle within WALL_PROBE_S. */
const WALL_PENALTY = 0.6;
const WALL_PROBE_S = 0.25;
/** Slight right-hand-rule tie-breaker (penalises steering left) to break head-on symmetry cleanly. */
const LEFT_BIAS = 0.05;
/** Minimum speed (m/s) for a neighbor to be considered moving (for reciprocal VO blending and player avoidance). */
export const MOVING_EPS = 0.05;

/** Whether a ground velocity (m/s) represents a moving walker. */
export function isMoving(velocity: FloorPoint): boolean {
  return Math.hypot(velocity.x, velocity.y) > MOVING_EPS;
}

/** Progress state for local-avoidance stuck detection (#521). */
export interface SteerProgress {
  /** How long the walker has waited while blocked or making no net route progress, in ms. */
  readonly waited: number;
  /** Shortest remaining route length (m) reached on this leg/walk so far. */
  readonly bestDist: number;
}

/** Outcome of evaluating one `steerStep` against remaining route progress (#521). */
export interface ProgressCheck {
  /** Whether to apply `res.at` (`move`), stand still while under `GIVE_WAY_MS` (`wait`), or re-plan / yield (`giveUp`). */
  readonly action: 'move' | 'wait' | 'giveUp';
  readonly waited: number;
  readonly bestDist: number;
}

/**
 * Evaluates whether a `steerStep` made net progress along the remaining corners `ahead` (measured
 * as total path length in ground metres, so curving legitimately round a long obstacle or floor
 * dent still counts as progress), updating the wait timer and deciding whether to move, wait, or
 * re-plan / yield after `GIVE_WAY_MS` (#521).
 */
export function checkSteerProgress(
  at: FloorPoint,
  ahead: readonly FloorPoint[],
  res: SteerResult,
  dtMs: number,
  progress: SteerProgress,
  ground: WalkSpace,
): ProgressCheck {
  const beforeM = groundLength(at, ahead, ground);
  const bestDist = Number.isFinite(progress.bestDist) ? progress.bestDist : beforeM;

  if (res.blocked) {
    const waited = progress.waited + dtMs;
    return { action: waited < GIVE_WAY_MS ? 'wait' : 'giveUp', waited, bestDist };
  }

  const afterM = groundLength(res.at, ahead, ground);
  if (afterM < bestDist - 0.005) {
    return { action: 'move', waited: 0, bestDist: afterM };
  }

  if (res.stalled || res.steered || afterM > bestDist + 0.005) {
    const waited = progress.waited + dtMs;
    return { action: waited >= GIVE_WAY_MS ? 'giveUp' : 'move', waited, bestDist };
  }

  return { action: 'move', waited: 0, bestDist: Math.min(bestDist, afterM) };
}

/** Precomputed unit-circle rotations for candidate steering angles (radians), right-hand first. */
const SAMPLE_ANGLES = [0, -10, 10, -20, 20, -30, 30, -45, 45, -60, 60, -75, 75, -90, 90, -115, 115, -145, 145, 180].map(
  (deg) => {
    const rad = (deg * Math.PI) / 180;
    return { cos: Math.cos(rad), sin: Math.sin(rad) };
  },
);
const SPEED_SCALES = [1, 0.7, 0.35] as const;

export interface SteerOptions {
  /** Where the walker is now, in the walk space. */
  readonly at: FloorPoint;
  /** The next waypoint to walk toward, in the walk space. */
  readonly target: FloorPoint;
  /** Final destination of this leg/walk, in the walk space (obstacles containing it are ignored). */
  readonly goal: FloorPoint;
  /** Desired scalar speed in room floor units per second. */
  readonly speed: number;
  /** Step duration in milliseconds. */
  readonly dtMs: number;
  /** Previous ground velocity in m/s, if already walking. */
  readonly velocity?: FloorPoint;
  /** Other walkers to avoid (walk-space positions, optional ground velocities in m/s). */
  readonly others: readonly OtherWalker[];
  /** Walkable floor polygon in walk space (empty if unconstrained / off walkable floor). */
  readonly floor: readonly FloorPoint[];
  /** Static footprints in walk space. */
  readonly obstacles: readonly (readonly FloorPoint[])[];
  /** Maps room floor units <-> walk space. */
  readonly space: WalkSpace;
  /** Maps ground metres <-> walk space (defaults to `space`). */
  readonly ground?: WalkSpace;
}

export interface SteerResult {
  /** Next position in the walk space. */
  readonly at: FloorPoint;
  /** Ground velocity taken during this step, in m/s. */
  readonly velocity: FloorPoint;
  /** Distance covered in room floor units. */
  readonly used: number;
  /** True if the walker reached `target` cleanly. */
  readonly there: boolean;
  /** True if steering adjusted velocity away from the straight preferred step. */
  readonly steered: boolean;
  /** True if no valid non-colliding velocity could make progress (stop and wait). */
  readonly blocked: boolean;
  /** True if steering is pinned to sideways/slow progress (< 25% forward), counting toward re-plan. */
  readonly stalled: boolean;
}

interface GroundNeighbor {
  readonly p: FloorPoint;
  readonly v: FloorPoint;
  readonly relX: number;
  readonly relY: number;
  readonly dist: number;
  readonly moving: boolean;
  readonly rightOfWay: 'mine' | 'theirs' | undefined;
}

/** Smallest t >= 0 where |rel - vRel * t| = radius, or Infinity if the ray misses the disk. */
function timeToCollision(relX: number, relY: number, vx: number, vy: number, radius: number): number {
  const c = relX * relX + relY * relY - radius * radius;
  const b = relX * vx + relY * vy;
  if (c <= 0) return b > 0 ? 0 : Infinity;
  if (b <= 0) return Infinity;
  const a = vx * vx + vy * vy;
  if (a < 1e-12) return Infinity;
  const disc = b * b - a * c;
  if (disc < 0) return Infinity;
  return (b - Math.sqrt(disc)) / a;
}

/** Horizon (s) for a standing walker to hold at its stop when a moving walker is about to pass right through it. */
const PASSING_HOLD_S = 0.65;

/**
 * Whether a moving walker in `others` is already inside `HARD_APART_M` of `at` or about to pass
 * within `STEER_APART_M` of `at` within `PASSING_HOLD_S`: a paused patroller holds briefly at its
 * stop so it does not step out right in front of someone already passing by.
 */
export function someonePassing(at: FloorPoint, others: readonly OtherWalker[], ground: WalkSpace): boolean {
  if (others.length === 0) return false;
  const p = ground.from(at);
  for (const o of others) {
    const v = otherVelocity(o);
    if (!isMoving(v)) continue;
    const q = ground.from(otherAt(o));
    const relX = p.x - q.x;
    const relY = p.y - q.y;
    if (Math.hypot(relX, relY) < HARD_APART_M) return true;
    if (timeToCollision(relX, relY, v.x, v.y, STEER_APART_M) < PASSING_HOLD_S) return true;
  }
  return false;
}

/**
 * Whether someone with the right of way is passing right by `at`: even a walker that has yielded,
 * walking on through whoever is about, stands still for them (#725).
 */
export function mustLetPass(at: FloorPoint, others: readonly OtherWalker[], ground: WalkSpace): boolean {
  return someonePassing(at, others.filter((o) => 'at' in o && o.rightOfWay === 'theirs'), ground);
}

/**
 * Takes one smooth local-avoidance step (RVO-style velocity sampling) for a walker (#521).
 * Prefers a gentle side-step and slight slowdown over stopping, never leaves `floor` or enters a
 * static footprint, and reports `blocked: true` only when no valid velocity can make progress.
 */
export function steerStep(opts: SteerOptions): SteerResult {
  const { at, target, goal, speed, dtMs, others, floor, obstacles, space } = opts;
  const ground = opts.ground ?? space;
  const dt = Math.max(0, dtMs) / 1000;
  if (dt <= 1e-9 || speed <= 0) {
    return { at: { ...at }, velocity: ZERO, used: 0, there: false, steered: false, blocked: false, stalled: false };
  }
  const reach = speed * dt;
  const prefStep = stepToward(at, target, reach, space);
  const p = ground.from(at);
  const pPref = ground.from(prefStep.at);
  const dxM = pPref.x - p.x;
  const dyM = pPref.y - p.y;
  const distM = Math.hypot(dxM, dyM);
  if (distM <= 1e-9) {
    return { at: prefStep.at, velocity: ZERO, used: prefStep.used, there: prefStep.there, steered: false, blocked: false, stalled: false };
  }
  const usedDt = prefStep.there && speed > 0 ? Math.max(prefStep.used / speed, 1e-6) : dt;
  const vPref: FloorPoint = { x: dxM / usedDt, y: dyM / usedDt };
  const prefSpeed = distM / usedDt;

  // No other walkers: take the exact preferred step directly.
  if (others.length === 0) {
    return { at: prefStep.at, velocity: vPref, used: prefStep.used, there: prefStep.there, steered: false, blocked: false, stalled: false };
  }

  // Convert nearby neighbors to ground metres once.
  const nearby: GroundNeighbor[] = [];
  let minDist = Infinity;
  for (const o of others) {
    const q = ground.from(otherAt(o));
    const relX = q.x - p.x;
    const relY = q.y - p.y;
    const dist = Math.hypot(relX, relY);
    if (dist > LOOK_FAR_M) continue;
    const v = otherVelocity(o);
    const moving = isMoving(v);
    nearby.push({ p: q, v, relX, relY, dist, moving, rightOfWay: 'at' in o ? o.rightOfWay : undefined });
    if (dist < minDist) minDist = dist;
  }
  if (nearby.length === 0) {
    return { at: prefStep.at, velocity: vPref, used: prefStep.used, there: prefStep.there, steered: false, blocked: false, stalled: false };
  }

  const prefDir: FloorPoint = { x: dxM / distM, y: dyM / distM };
  const goalM = ground.from(goal);
  const distToGoalM = Math.hypot(goalM.x - p.x, goalM.y - p.y);
  const vPrev = opts.velocity;
  const hasPrev = vPrev !== undefined && Math.hypot(vPrev.x, vPrev.y) > MOVING_EPS;
  const onFloor = floor.length >= 3 && insidePolygon(at, floor);
  const blocking = obstacles.filter((o) => !insideObstacle(at, o) && !insideObstacle(goal, o));

  // If the final destination itself is legitimately >= KEEP_APART_M from a stationary neighbor
  // (e.g. 0.815 m away), tighten the steering buffer near the goal so we still land cleanly on it.
  const goalOccupied = nearby.some((n) => !n.moving && Math.hypot(n.p.x - goalM.x, n.p.y - goalM.y) < HARD_APART_M);

  // Score a candidate ground velocity `v` (lower is better).
  const scoreVelocity = (v: FloorPoint, isStop: boolean): number => {
    const invSpeed = 1 / Math.max(prefSpeed, 0.1);
    let cost = Math.hypot(v.x - vPref.x, v.y - vPref.y) * invSpeed;
    if (isStop) {
      cost += STOP_PENALTY;
    } else {
      const mag = Math.hypot(v.x, v.y);
      const s = Math.min(mag * invSpeed, 1);
      // Penalise speed loss on forward/lateral velocities so brisk side-steps (<= 90 deg) beat
      // crawling at 0.35x speed, while backward angles (> 90 deg) still lose to stopping.
      if (v.x * prefDir.x + v.y * prefDir.y >= -1e-6) cost += 0.6 * (1 - s);
    }
    if (hasPrev) cost += SMOOTH_WEIGHT * Math.hypot(v.x - vPrev!.x, v.y - vPrev!.y) * invSpeed;
    // Right-hand-rule tie-breaker: slightly prefer steering right (cross < 0) over left (cross > 0).
    const side = prefDir.x * v.y - prefDir.y * v.x;
    if (side > 1e-6) cost += LEFT_BIAS;

    // If `v` aims straight at `goalM`, the walker will stop on arrival at `tGoal`, so a stationary
    // neighbor beyond the goal is not a future collision.
    const vSq = v.x * v.x + v.y * v.y;
    let tStop = HORIZON_S;
    if (vSq > 1e-12) {
      const toGoalX = goalM.x - p.x;
      const toGoalY = goalM.y - p.y;
      const tProj = (toGoalX * v.x + toGoalY * v.y) / vSq;
      if (tProj > 0 && tProj < HORIZON_S) {
        const miss = Math.hypot(toGoalX - v.x * tProj, toGoalY - v.y * tProj);
        if (miss < 0.05) tStop = tProj;
      }
    }

    const pNextX = p.x + v.x * dt;
    const pNextY = p.y + v.y * dt;
    let minTtc = Infinity;
    let leanTtc = Infinity;
    for (const n of nearby) {
      const qNextX = n.p.x + n.v.x * dt;
      const qNextY = n.p.y + n.v.y * dt;
      const dNext = Math.hypot(qNextX - pNextX, qNextY - pNextY);
      const dToNow = Math.hypot(n.p.x - pNextX, n.p.y - pNextY);
      const goalGap = Math.hypot(n.p.x - goalM.x, n.p.y - goalM.y);
      const steerR = !n.moving && goalGap >= KEEP_APART_M && goalGap < STEER_APART_M ? KEEP_APART_M + 0.002 : STEER_APART_M;
      const hardR = Math.min(HARD_APART_M, steerR);
      if (n.dist >= hardR) {
        if (dNext < hardR || (!n.moving && dToNow < hardR) || (n.moving && dToNow < KEEP_APART_M)) {
          cost += 1000 + (hardR - Math.min(dNext, dToNow)) * 100;
        }
      } else {
        // Already inside hardR: forbid moving closer, favour stepping clear without violent backpedaling.
        if (dNext < n.dist - 1e-6 || (!n.moving && dToNow < n.dist - 1e-6)) {
          cost += 1000 + (hardR - Math.min(dNext, dToNow)) * 100;
        } else {
          cost += (hardR - dNext) * 5;
        }
      }

      const directVx = v.x - n.v.x;
      const directVy = v.y - n.v.y;
      // Gentle RVO blend when both walkers are moving; full VO against stationary walkers, and
      // against one with the right of way.
      const useRvo = n.moving && hasPrev && n.rightOfWay === undefined;
      const rvoVx = useRvo ? 1.5 * v.x - 0.5 * vPrev!.x - n.v.x : directVx;
      const rvoVy = useRvo ? 1.5 * v.y - 0.5 * vPrev!.y - n.v.y : directVy;

      if (n.dist < hardR) {
        if (n.relX * rvoVx + n.relY * rvoVy > 0 || n.relX * directVx + n.relY * directVy > 0) {
          minTtc = 0;
        } else if (dNext < steerR) {
          cost += (steerR - dNext) * 2;
        }
      } else {
        const coneR = n.dist < steerR ? hardR : steerR;
        const ttcDirect = timeToCollision(n.relX, n.relY, directVx, directVy, coneR);
        const holdsWay = n.moving && n.rightOfWay === 'mine';
        if (holdsWay) {
          // Lean aside at full pace: slowing, stopping or turning back gains nothing over keeping on.
          const mag = Math.hypot(v.x, v.y);
          const leans = mag >= 0.99 * prefSpeed && v.x * prefDir.x + v.y * prefDir.y >= LEAN_COS * mag;
          const ttcKeepOn = leans ? Infinity : timeToCollision(n.relX, n.relY, vPref.x - n.v.x, vPref.y - n.v.y, coneR);
          leanTtc = Math.min(leanTtc, ttcDirect, ttcKeepOn);
        }
        const ttcRvo = holdsWay ? Infinity : useRvo ? timeToCollision(n.relX, n.relY, rvoVx, rvoVy, coneR) : ttcDirect;
        let ttc = Math.min(ttcRvo, ttcDirect < 0.4 ? ttcDirect : Infinity);
        if (!n.moving && ttc > tStop) ttc = Infinity;
        if (ttc < minTtc) minTtc = ttc;
        if (n.dist < steerR && dNext < steerR) {
          cost += (steerR - dNext) * 4;
        }
      }
    }
    if (minTtc < HORIZON_S) cost += TTC_WEIGHT / Math.max(minTtc, 0.05);
    else if (leanTtc < LEAN_HORIZON_S) cost += (LEAN_WEIGHT * TTC_WEIGHT) / Math.max(leanTtc, 0.05);
    return cost;
  };

  // Fast path: if `vPref` is completely collision-free within HORIZON_S and respects separation,
  // take `prefStep.at` directly without deviating.
  const prefScore = scoreVelocity(vPref, false);
  const prefBaseline = hasPrev ? SMOOTH_WEIGHT * Math.hypot(vPref.x - vPrev!.x, vPref.y - vPrev!.y) / Math.max(prefSpeed, 0.1) : 0;
  if (prefScore <= prefBaseline + 1e-9) {
    return { at: prefStep.at, velocity: vPref, used: prefStep.used, there: prefStep.there, steered: false, blocked: false, stalled: false };
  }

  // Build candidate velocities: preferred, previous (clamped to prefSpeed), sampled fan, and stop.
  const candidates: { v: FloorPoint; score: number; isPref: boolean; isStop: boolean }[] = [
    { v: vPref, score: prefScore, isPref: true, isStop: false },
    { v: ZERO, score: scoreVelocity(ZERO, true), isPref: false, isStop: true },
  ];
  if (hasPrev) {
    const prevMag = Math.hypot(vPrev!.x, vPrev!.y);
    if (prevMag >= 0.35 * prefSpeed) {
      const scale = prevMag > prefSpeed ? prefSpeed / prevMag : 1;
      const clamped: FloorPoint = { x: vPrev!.x * scale, y: vPrev!.y * scale };
      candidates.push({ v: clamped, score: scoreVelocity(clamped, false), isPref: false, isStop: false });
    }
  }
  for (const scale of SPEED_SCALES) {
    const mag = prefSpeed * scale;
    for (const { cos, sin } of SAMPLE_ANGLES) {
      if (scale === 1 && cos === 1 && sin === 0) continue; // already added vPref
      const v: FloorPoint = {
        x: (prefDir.x * cos - prefDir.y * sin) * mag,
        y: (prefDir.x * sin + prefDir.y * cos) * mag,
      };
      candidates.push({ v, score: scoreVelocity(v, false), isPref: false, isStop: false });
    }
  }
  candidates.sort((a, b) => a.score - b.score);

  const distToTargetM = Math.hypot(ground.from(target).x - p.x, ground.from(target).y - p.y);

  // Pick the lowest-cost candidate that stays on the floor and clear of static footprints.
  // Also allow smooth sliding along a floor edge when a candidate nudges slightly past the wall.
  let bestAt: FloorPoint = { ...at };
  let bestV: FloorPoint = ZERO;
  let bestScore = Infinity;
  let bestIsPref = false;

  for (const cand of candidates) {
    if (cand.score >= bestScore) break;
    if (cand.isStop) {
      if (cand.score < bestScore) {
        bestScore = cand.score;
        bestAt = { ...at };
        bestV = ZERO;
        bestIsPref = false;
      }
      continue;
    }
    const rawNext = cand.isPref ? prefStep.at : ground.to({ x: p.x + cand.v.x * dt, y: p.y + cand.v.y * dt });
    if (!onFloor || cand.isPref || segmentFree(at, rawNext, floor, blocking)) {
      let total = cand.score;
      // Soft wall look-ahead penalty so walkers turn into open floor before hitting a wall.
      if (onFloor && !cand.isPref) {
        const vMag = Math.hypot(cand.v.x, cand.v.y);
        const probeT = Math.min(WALL_PROBE_S, distToTargetM / Math.max(vMag, 0.1));
        if (probeT > dt) {
          const probe = ground.to({ x: p.x + cand.v.x * probeT, y: p.y + cand.v.y * probeT });
          if (!segmentFree(at, probe, floor, blocking)) total += WALL_PENALTY;
        }
      }
      if (total < bestScore) {
        bestScore = total;
        bestAt = rawNext;
        bestV = cand.v;
        bestIsPref = cand.isPref;
      }
    } else if (onFloor && floor.length >= 3 && !insidePolygon(rawNext, floor)) {
      // Wall-sliding projection: clamp onto the floor edge and pull slightly toward `at` so
      // projective round-trips stay strictly inside the floor (never 1e-12 past the edge).
      const edge = nearestWalkable(rawNext, floor);
      const slid: FloorPoint = { x: edge.x + (at.x - edge.x) * 1e-4, y: edge.y + (at.y - edge.y) * 1e-4 };
      if (insidePolygon(slid, floor) && segmentFree(at, slid, floor, blocking)) {
        const slidM = ground.from(slid);
        const slideV: FloorPoint = { x: (slidM.x - p.x) / dt, y: (slidM.y - p.y) / dt };
        const slideMag = Math.hypot(slideV.x, slideV.y);
        if (slideMag > MOVING_EPS) {
          const slideScore = scoreVelocity(slideV, false);
          if (slideScore < bestScore) {
            bestScore = slideScore;
            bestAt = slid;
            bestV = slideV;
            bestIsPref = false;
          }
        }
      }
    }
  }

  const bestMag = Math.hypot(bestV.x, bestV.y);
  const forward = bestV.x * prefDir.x + bestV.y * prefDir.y;
  // Blocked when steering cannot make progress without violating separation or leaving the floor,
  // or when a stationary walker stands right on the goal and we would only orbit it.
  const blocked =
    bestMag < 0.15 * prefSpeed ||
    (forward < -0.2 * prefSpeed && minDist >= HARD_APART_M) ||
    (goalOccupied && distToGoalM < 1.2 && forward < 0.15 * prefSpeed);

  if (blocked) {
    return { at: { ...at }, velocity: ZERO, used: 0, there: false, steered: true, blocked: true, stalled: true };
  }

  const fromRoom = space.from(at);
  const toRoom = space.from(bestAt);
  const used = Math.hypot(toRoom.x - fromRoom.x, toRoom.y - fromRoom.y);
  const there = bestIsPref ? prefStep.there : Math.hypot(bestAt.x - target.x, bestAt.y - target.y) < 1e-6;
  const stalled = !bestIsPref && forward < 0.25 * prefSpeed;
  return {
    at: bestAt,
    velocity: bestV,
    used,
    there,
    steered: !bestIsPref,
    blocked: false,
    stalled,
  };
}
