import type { Facing, QueueConfig } from './content';
import {
  type FloorPoint,
  insideObstacle,
  insidePolygon,
  nearestFree,
  segmentFree,
  smoothPath,
  walkPath,
} from './geometry';
import {
  checkSteerProgress,
  clearanceFrom,
  GIVE_WAY_MS,
  KEEP_APART_M,
  MAX_STEER_MS,
  mustLetPass,
  otherAt,
  type OtherWalker,
  someonePassing,
  steerStep,
} from './giveway';
import { easedSpeed, groundLength, ROUND_RADIUS, stepToward } from './pace';
import { type Gait, groundSpaceOf } from './patrol';
import type { WalkSpace } from './walkspace';

/**
 * Pure single-occupancy queues for patrol/errand stops such as a shop till (schema 1.60, #583):
 * one character is served at slot 0 while others line up behind it spaced by at least
 * `KEEP_APART_M` and facing it, reusing #521's local avoidance. Talking to a queued character
 * unblocks those behind them after `unblockAfterMs` so the till never deadlocks.
 */

/** Default centre-to-centre queue spacing in ground metres (strictly above `KEEP_APART_M` and `HARD_APART_M`). */
export const DEFAULT_QUEUE_SPACING_M = KEEP_APART_M + 0.05;

/** Minimum enforced queue spacing in ground metres so queued characters never overlap or trigger avoidance stall. */
const MIN_QUEUE_SPACING_M = KEEP_APART_M + 0.02;

/** One character currently waiting in or being served at a queue. */
export interface QueueEntry {
  readonly id: string;
  readonly joinedAt: number;
  /** Clock ms when this character became paused (e.g. player talking to them), or null when active. */
  readonly pausedAt: number | null;
}

/** One queue line anchored at `front` in walk space, extending behind along unit `dirM` (ground metres). */
export interface QueueLine {
  readonly key: string;
  readonly front: FloorPoint;
  readonly dirM: FloorPoint;
  readonly spacingM: number;
  readonly max?: number;
  readonly entries: readonly QueueEntry[];
}

/** All active queues in the current room, by queue key. */
export type QueueTable = Readonly<Record<string, QueueLine>>;

/** Definition needed to create or look up a queue line. */
export interface QueueDef {
  readonly key: string;
  readonly front: FloorPoint;
  readonly dirM: FloorPoint;
  readonly spacingM: number;
  readonly max?: number;
}

/** An empty queue table (on room entry). */
export function emptyQueues(): QueueTable {
  return {};
}

/** Canonical queue key for a stop: explicit `queue.id` or rounded walk-space coordinates. */
export function queueKey(front: FloorPoint, queue: true | QueueConfig): string {
  if (typeof queue === 'object' && queue.id !== undefined) return queue.id;
  return `at:${Math.round(front.x * 100)},${Math.round(front.y * 100)}`;
}

/**
 * Unit direction vector in ground metres pointing *behind* the front of the queue:
 * explicit `behind`, else opposite the stop's `faces` direction, else toward the camera (`+Z`).
 */
export function queueDirection(
  front: FloorPoint,
  faces: Facing | undefined,
  behind: FloorPoint | undefined,
  ground: WalkSpace,
  walk: WalkSpace,
): FloorPoint {
  if (behind !== undefined) {
    const a = ground.from(walk.to({ x: 0, y: 0 }));
    const b = ground.from(walk.to(behind));
    const dx = b.x - a.x;
    const dy = b.y - a.y;
    const len = Math.hypot(dx, dy);
    if (len > 1e-6) return { x: dx / len, y: dy / len };
  }
  if (faces === 'camera') return { x: 0, y: -1 };
  if (faces !== undefined) {
    const f = ground.from(front);
    const look = ground.from(walk.to(faces));
    const dx = f.x - look.x;
    const dy = f.y - look.y;
    const len = Math.hypot(dx, dy);
    if (len > 1e-6) return { x: dx / len, y: dy / len };
  }
  // Default: facing the back of the room (-Z), so the line forms toward the camera (+Z).
  return { x: 0, y: 1 };
}

/** Resolves a stop's `queue` config into a `QueueDef`. */
export function queueDefOf(
  front: FloorPoint,
  faces: Facing | undefined,
  queue: true | QueueConfig,
  ground: WalkSpace,
  walk: WalkSpace,
): QueueDef {
  const cfg = typeof queue === 'object' ? queue : {};
  const spacingM = Math.max(cfg.spacing ?? DEFAULT_QUEUE_SPACING_M, MIN_QUEUE_SPACING_M);
  return {
    key: queueKey(front, queue),
    front: { ...front },
    dirM: queueDirection(front, faces, cfg.behind, ground, walk),
    spacingM,
    ...(cfg.max !== undefined && { max: cfg.max }),
  };
}

/**
 * Adds `id` to the back of the queue `def.key` (or returns their existing index).
 * Returns `index: -1` if the queue is already at `max`.
 */
export function joinQueue(
  queues: QueueTable,
  def: QueueDef,
  id: string,
  clockMs: number,
): { queues: QueueTable; index: number } {
  const existing = Object.hasOwn(queues, def.key) ? queues[def.key] : undefined;
  if (existing) {
    const idx = existing.entries.findIndex((e) => e.id === id);
    if (idx >= 0) return { queues, index: idx };
    if (existing.max !== undefined && existing.entries.length >= existing.max) {
      return { queues, index: -1 };
    }
    const entries = [...existing.entries, { id, joinedAt: clockMs, pausedAt: null }];
    return {
      queues: { ...queues, [def.key]: { ...existing, entries } },
      index: entries.length - 1,
    };
  }
  const line: QueueLine = {
    key: def.key,
    front: { ...def.front },
    dirM: { ...def.dirM },
    spacingM: def.spacingM,
    ...(def.max !== undefined && { max: def.max }),
    entries: [{ id, joinedAt: clockMs, pausedAt: null }],
  };
  return { queues: { ...queues, [def.key]: line }, index: 0 };
}

/** Removes `id` from queue `key` (or from every queue when `key` is omitted). */
export function leaveQueue(queues: QueueTable, id: string, key?: string): QueueTable {
  if (key !== undefined) {
    const line = Object.hasOwn(queues, key) ? queues[key] : undefined;
    if (!line || !line.entries.some((e) => e.id === id)) return queues;
    const entries = line.entries.filter((e) => e.id !== id);
    if (entries.length === 0) {
      const next: Record<string, QueueLine> = { ...queues };
      delete next[key];
      return next;
    }
    return { ...queues, [key]: { ...line, entries } };
  }
  let next: Record<string, QueueLine> | null = null;
  for (const [k, line] of Object.entries(queues)) {
    if (!line.entries.some((e) => e.id === id)) continue;
    if (!next) next = { ...queues };
    const entries = line.entries.filter((e) => e.id !== id);
    if (entries.length === 0) delete next[k];
    else next[k] = { ...line, entries };
  }
  return next ?? queues;
}

/** Returns `id`'s 0-based position in queue `key` (`0` = front), or `-1` if not queued. */
export function queueIndex(queues: QueueTable, key: string, id: string): number {
  const line = Object.hasOwn(queues, key) ? queues[key] : undefined;
  return line ? line.entries.findIndex((e) => e.id === id) : -1;
}

/** Marks a queued character as paused (e.g. while talking to the player) or active again. */
export function setQueuePaused(
  queues: QueueTable,
  key: string,
  id: string,
  paused: boolean,
  clockMs: number,
): QueueTable {
  const line = Object.hasOwn(queues, key) ? queues[key] : undefined;
  if (!line) return queues;
  const idx = line.entries.findIndex((e) => e.id === id);
  if (idx < 0) return queues;
  const entry = line.entries[idx]!;
  if (paused && entry.pausedAt !== null) return queues;
  if (!paused && entry.pausedAt === null) return queues;
  const entries = line.entries.map((e, i) => (i === idx ? { ...e, pausedAt: paused ? clockMs : null } : e));
  return { ...queues, [key]: { ...line, entries } };
}

/**
 * Unblocks queues when a character ahead has been paused (talking to the player) for at least
 * `unblockAfterMs`: moves them behind active waiters so the till never deadlocks.
 */
export function unblockQueues(queues: QueueTable, clockMs: number, unblockAfterMs: number): QueueTable {
  let next: Record<string, QueueLine> | null = null;
  for (const [k, line] of Object.entries(queues)) {
    if (line.entries.length < 2) continue;
    const active: QueueEntry[] = [];
    const stalled: QueueEntry[] = [];
    for (const entry of line.entries) {
      if (entry.pausedAt !== null && clockMs - entry.pausedAt >= unblockAfterMs) stalled.push(entry);
      else active.push(entry);
    }
    if (stalled.length === 0 || active.length === 0) continue;
    const reordered = [...active, ...stalled];
    const changed = reordered.some((e, i) => e.id !== line.entries[i]!.id);
    if (!changed) continue;
    if (!next) next = { ...queues };
    next[k] = { ...line, entries: reordered };
  }
  return next ?? queues;
}

const BEND_ANGLES = [0, 30, -30, 60, -60, 90, -90, 120, -120, 150, -150].map((deg) => {
  const rad = (deg * Math.PI) / 180;
  return { cos: Math.cos(rad), sin: Math.sin(rad) };
});

/**
 * Computes the walk-space position of slot `index` (`0` = front) in `line`, keeping every slot
 * at least `line.spacingM` apart in ground metres and inside `floor` / clear of `obstacles` when
 * a floor polygon is given.
 */
export function queueSlotPoint(
  line: QueueLine,
  index: number,
  floor: readonly FloorPoint[],
  obstacles: readonly (readonly FloorPoint[])[],
  ground: WalkSpace,
): FloorPoint {
  if (index <= 0) return { ...line.front };
  const slotsM: FloorPoint[] = [ground.from(line.front)];
  const hasFloor = floor.length >= 3;
  const clearOf = (ptM: FloorPoint, prevM: readonly FloorPoint[]): boolean => {
    for (const q of prevM) {
      if (Math.hypot(ptM.x - q.x, ptM.y - q.y) < line.spacingM - 1e-4) return false;
    }
    if (!hasFloor) return true;
    const walkPt = ground.to(ptM);
    return insidePolygon(walkPt, floor) && !obstacles.some((o) => insideObstacle(walkPt, o));
  };

  for (let k = 1; k <= index; k++) {
    const prev = slotsM[k - 1]!;
    let placed: FloorPoint | null = null;
    for (const { cos, sin } of BEND_ANGLES) {
      const dx = line.dirM.x * cos - line.dirM.y * sin;
      const dy = line.dirM.x * sin + line.dirM.y * cos;
      const cand: FloorPoint = { x: prev.x + dx * line.spacingM, y: prev.y + dy * line.spacingM };
      if (clearOf(cand, slotsM)) {
        placed = cand;
        break;
      }
    }
    if (!placed) {
      const raw: FloorPoint = {
        x: prev.x + line.dirM.x * line.spacingM,
        y: prev.y + line.dirM.y * line.spacingM,
      };
      placed = hasFloor ? ground.from(nearestFree(ground.to(raw), floor, obstacles)) : raw;
    }
    slotsM.push(placed);
  }
  return ground.to(slotsM[index]!);
}

/** Pure point-to-point walker used to step smoothly into and forward along queue slots (#521 avoidance). */
export interface QueueWalker {
  readonly at: FloorPoint;
  readonly target: FloorPoint;
  readonly route: readonly FloorPoint[];
  readonly floor: readonly FloorPoint[];
  readonly obstacles: readonly (readonly FloorPoint[])[];
  readonly gait: Gait;
  readonly speed: number;
  readonly velocity: FloorPoint;
  readonly waited: number;
  readonly bestDist: number;
  readonly replanned: boolean;
  readonly yielded: boolean;
}

export interface QueueWalkStep {
  readonly walker: QueueWalker;
  readonly walking: boolean;
  readonly arrived: boolean;
  readonly waiting: boolean;
}

const ZERO: FloorPoint = { x: 0, y: 0 };
const dist = (a: FloorPoint, b: FloorPoint) => Math.hypot(a.x - b.x, a.y - b.y);

function routeTo(
  from: FloorPoint,
  to: FloorPoint,
  floor: readonly FloorPoint[],
  obstacles: readonly (readonly FloorPoint[])[],
  gait: Gait,
): FloorPoint[] {
  if (dist(from, to) < 1e-6) return [];
  const walkable = floor.length >= 3 && insidePolygon(from, floor) && insidePolygon(to, floor);
  if (!walkable) return [{ ...to }];
  const corners = walkPath(from, to, floor, obstacles);
  return gait.ease ? smoothPath(from, corners, floor, obstacles, ROUND_RADIUS, gait.space) : corners;
}

/** Creates a walker heading from `at` to queue slot `target` on `floor`. */
export function createQueueWalker(
  at: FloorPoint,
  target: FloorPoint,
  floor: readonly FloorPoint[],
  obstacles: readonly (readonly FloorPoint[])[],
  gait: Gait,
): QueueWalker {
  return {
    at: { ...at },
    target: { ...target },
    route: routeTo(at, target, floor, obstacles, gait),
    floor,
    obstacles,
    gait,
    speed: 0,
    velocity: ZERO,
    waited: 0,
    bestDist: Infinity,
    replanned: false,
    yielded: false,
  };
}

/** Steps a queue walker by `dtMs` using #521 local avoidance. */
export function stepQueueWalker(
  w: QueueWalker,
  dtMs: number,
  others: readonly OtherWalker[] = [],
): QueueWalkStep {
  if (w.route.length === 0) {
    return { walker: { ...w, speed: 0, velocity: ZERO }, walking: false, arrived: true, waiting: false };
  }
  const dt = Math.max(0, dtMs);
  if (dt <= 1e-9) {
    return { walker: w, walking: true, arrived: false, waiting: false };
  }
  const ground = groundSpaceOf(w.gait);
  let at = w.at;
  let route = [...w.route];
  let speed = w.speed;
  let velocity = w.velocity;
  let waited = w.waited;
  let bestDist = w.bestDist;
  let replanned = w.replanned;
  let yielded = w.yielded;
  let left = dt;

  if (yielded && mustLetPass(at, others, ground)) {
    return { walker: { ...w, speed: 0, velocity: ZERO }, walking: false, arrived: false, waiting: true };
  }
  if (others.length > 0 && !yielded) {
    const maxGuards = Math.max(4 * route.length + 8, Math.ceil(left / MAX_STEER_MS) * 4 + 16);
    for (let guard = 0; left > 1e-6 && route.length > 0 && guard < maxGuards; guard++) {
      const chunk = Math.min(left, MAX_STEER_MS);
      if (speed === 0 && waited < GIVE_WAY_MS && someonePassing(at, others, ground)) {
        waited += chunk;
        return {
          walker: { ...w, at, route, speed: 0, velocity: ZERO, waited, bestDist, replanned, yielded },
          walking: false,
          arrived: false,
          waiting: true,
        };
      }
      const end = route.at(-1)!;
      const onFloor = w.floor.length >= 3 && insidePolygon(at, w.floor);
      const blocking = w.obstacles.filter((o) => !insideObstacle(at, o) && !insideObstacle(end, o));
      if (onFloor) {
        while (route.length > 1) {
          if (!segmentFree(at, route[1]!, w.floor, blocking)) break;
          const dHere = dist(at, route[0]!);
          const dAfter = dist(at, route[1]!);
          const dSeg = dist(route[0]!, route[1]!);
          if (dAfter < dSeg || dHere < 15) route.shift();
          else break;
        }
        if (!segmentFree(at, route[0]!, w.floor, blocking) && insidePolygon(end, w.floor)) {
          route = routeTo(at, end, w.floor, w.obstacles, w.gait);
          if (route.length === 0) break;
        }
      }
      while (route.length > 1 && dist(at, route[0]!) < 1e-6) route.shift();

      const pace = w.gait.ease ? easedSpeed(speed, w.gait.pace, groundLength(at, route, w.gait.space), chunk) : w.gait.pace;
      const res = steerStep({
        at,
        target: route[0]!,
        goal: end,
        speed: pace,
        dtMs: chunk,
        velocity,
        others,
        floor: w.floor,
        obstacles: w.obstacles,
        space: w.gait.space,
        ground,
      });

      const check = checkSteerProgress(at, route, res, chunk, { waited, bestDist }, ground);
      waited = check.waited;
      bestDist = check.bestDist;

      if (check.action === 'wait') {
        return {
          walker: { ...w, at, route, speed: 0, velocity: ZERO, waited, bestDist, replanned, yielded },
          walking: false,
          arrived: false,
          waiting: true,
        };
      }
      if (check.action === 'giveUp') {
        if (!replanned) {
          const walkable = w.floor.length >= 3 && insidePolygon(at, w.floor) && insidePolygon(end, w.floor);
          if (walkable) {
            const round = others.map((o) => clearanceFrom(at, otherAt(o))).filter((z): z is FloorPoint[] => z !== null);
            if (round.length > 0) {
              const detour = routeTo(at, end, w.floor, [...w.obstacles, ...round], w.gait);
              const detourEnd = detour.at(-1);
              if (detourEnd && dist(detourEnd, end) <= 1e-3) {
                return {
                  walker: { ...w, at, route: detour, speed: 0, velocity: ZERO, waited: 0, bestDist: Infinity, replanned: true, yielded: false },
                  walking: false,
                  arrived: false,
                  waiting: true,
                };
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
      return {
        walker: { ...w, at, route, speed: 0, velocity: ZERO, waited: 0, bestDist: Infinity, replanned: false, yielded: false },
        walking: false,
        arrived: true,
        waiting: false,
      };
    }
    if (!yielded) {
      return {
        walker: { ...w, at, route, speed, velocity, waited, bestDist, replanned, yielded },
        walking: true,
        arrived: false,
        waiting: false,
      };
    }
  }

  // Unobstructed or yielded fallback.
  const pace = w.gait.ease ? easedSpeed(speed, w.gait.pace, groundLength(at, route, w.gait.space), left) : w.gait.pace;
  let reach = (pace * left) / 1000;
  let prev = at;
  while (route.length > 0) {
    const step = stepToward(at, route[0]!, reach, w.gait.space);
    prev = at;
    at = step.at;
    if (!step.there) {
      const sec = left / 1000;
      const a = ground.from(prev);
      const b = ground.from(at);
      velocity = sec > 1e-9 ? { x: (b.x - a.x) / sec, y: (b.y - a.y) / sec } : ZERO;
      return {
        walker: { ...w, at, route, speed: pace, velocity, waited, bestDist, replanned, yielded },
        walking: true,
        arrived: false,
        waiting: false,
      };
    }
    reach -= step.used;
    route.shift();
  }
  return {
    walker: { ...w, at, route, speed: 0, velocity: ZERO, waited: 0, bestDist: Infinity, replanned: false, yielded: false },
    walking: false,
    arrived: true,
    waiting: false,
  };
}
