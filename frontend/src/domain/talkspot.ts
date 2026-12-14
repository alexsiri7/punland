import {
  type FloorPoint,
  insideObstacle,
  insidePolygon,
  nearestFree,
  segmentFree,
  walkPath,
} from './geometry';
import type { WalkSpace } from './walkspace';

/**
 * Sightline clearance radius as a fraction of `CHAT_DISTANCE` (`0.42 m` in metres, ~`53 px` in
 * scene pixels, just above `FOOTPRINT_RADIUS = 0.40 m`). Any bystander whose centre falls within
 * this corridor along the segment between two talking characters is visibly standing between them.
 */
export const TALK_CORRIDOR_RATIO = 0.42;

/** Comfortable clearance (in `CHAT_DISTANCE` multiples) below which a movable speaker prefers stepping to a wider gap. */
const COMFORT_CLEARANCE_RATIO = 0.75;

/**
 * Minimum comfortable separation from a bystander's centre as a fraction of `CHAT_DISTANCE`
 * (`0.72 m` in metres, `90 px` in scene pixels) so the player avoids standing jammed shoulder-to-
 * shoulder against a third character when an open spot is available.
 */
export const TALK_CROWD_RATIO = 0.72;

/** Maximum distance (in `CHAT_DISTANCE` multiples) for staying put without walking closer. */
export const TALK_STAY_MAX_RATIO = 1.5;

/** Minimum distance (in `CHAT_DISTANCE` multiples) for staying put without stepping back. */
export const TALK_STAY_MIN_RATIO = 0.6;

/** Comfortable upper bound (in `CHAT_DISTANCE` multiples) for a chosen conversation spot. */
const COMFORT_RATIO = 1.6;

/** How many angles around a character to probe when searching for an unobstructed talk spot. */
const RING_ANGLES = 16;

/** Radii (in `CHAT_DISTANCE` multiples) probed around a character when searching for a clear spot. */
const RING_RADII = [1.0, 1.4, 1.9] as const;

export interface Sightline {
  /** Number of bystanders intruding into the sightline corridor between `from` and `to`. */
  readonly blocked: number;
  /** Whether any bystander stands uncomfortably close to `from` itself. */
  readonly crowded: boolean;
  /** Perpendicular distance from the nearest in-corridor bystander to segment `from -> to` (`Infinity` if none). */
  readonly clearance: number;
}

export interface TalkSpotInput {
  /** Where the player stands now (room units). */
  readonly playerAt: FloorPoint;
  /** Where the character being talked to stands (room units). */
  readonly targetAt: FloorPoint;
  /** Default spot when unobstructed (e.g. `apartFrom(walkTo)` or `beside(near)`, room units). */
  readonly preferred: FloorPoint;
  /** Talking distance in room units (`CHAT_DISTANCE[units]`). */
  readonly gap: number;
  /** Room's walkable polygon in walk space. */
  readonly floor: readonly FloorPoint[];
  /** Static obstacle footprints in walk space (excluding any the player is already inside). */
  readonly around: readonly (readonly FloorPoint[])[];
  /** Mapping between room units and walk space. */
  readonly space: WalkSpace;
  /** All other present characters in the room (static + moving, excluding player and target), room units. */
  readonly blockers: readonly FloorPoint[];
  /** Whether staying at `playerAt` is permitted when already within `[0.6, 1.5] * gap` and unobstructed. */
  readonly allowStay: boolean;
}

export interface TalkSpotResult {
  /** Chosen spot for the player (room units). */
  readonly at: FloorPoint;
  /** Number of bystanders obstructing `at -> targetAt`. */
  readonly blocked: number;
  /** Whether a bystander stands uncomfortably close to `at`. */
  readonly crowded: boolean;
  /** Nearest bystander distance to the sightline (room units, `Infinity` if none). */
  readonly clearance: number;
  /** Distance from `at` to `targetAt` (room units). */
  readonly distance: number;
}

export interface MeetingPairInput extends Omit<TalkSpotInput, 'preferred'> {
  /** Candidate positions (room units) the target character can itself walk to (e.g. behind-the-bar rail or nearby floor). */
  readonly targetCandidates: readonly FloorPoint[];
  /** Preferred player spot for a given candidate target position (room units). */
  readonly preferredFor: (targetAt: FloorPoint) => FloorPoint;
}

export interface MeetingPairResult {
  /** Chosen spot for the player (room units). */
  readonly player: FloorPoint;
  /** Chosen spot for the target character (room units). */
  readonly target: FloorPoint;
  /** True when the target character should walk from `targetAt` to `target` to clear an obstruction. */
  readonly moved: boolean;
  /** Sightline quality of the chosen pair. */
  readonly sight: Sightline;
}

const dist = (a: FloorPoint, b: FloorPoint): number => Math.hypot(a.x - b.x, a.y - b.y);

/**
 * Evaluates whether any bystander in `blockers` intrudes on the conversation line `from -> to`
 * or crowds `from`. Bystanders sitting past `to` (projection `t > 0.95`, e.g. a neighbour seated
 * directly beside the speaker) do not count as standing between the two speakers.
 */
export function talkSightline(
  from: FloorPoint,
  to: FloorPoint,
  blockers: readonly FloorPoint[],
  gap: number,
): Sightline {
  const corridor = TALK_CORRIDOR_RATIO * gap;
  const crowd = TALK_CROWD_RATIO * gap;
  const dx = to.x - from.x;
  const dy = to.y - from.y;
  const len2 = dx * dx + dy * dy;
  let blocked = 0;
  let crowded = false;
  let clearance = Infinity;

  for (const b of blockers) {
    const df = dist(b, from);
    if (df < crowd) crowded = true;
    if (len2 < 1e-9) continue;
    const t = ((b.x - from.x) * dx + (b.y - from.y) * dy) / len2;
    if (t < 0 || t > 0.95) continue;
    const px = from.x + t * dx;
    const py = from.y + t * dy;
    const d = Math.hypot(b.x - px, b.y - py);
    if (d < clearance) clearance = d;
    // Scale corridor down slightly for tablemates seated right next to the speaker so a neighbour
    // 0.5 m from `to` requires a natural ~33° sidestep rather than a 55° cross-room detour.
    const effectiveCorridor = Math.min(corridor, 0.55 * dist(b, to));
    if (d < effectiveCorridor) blocked++;
  }
  return { blocked, crowded, clearance };
}

function isReachable(
  fromWalk: FloorPoint,
  toWalk: FloorPoint,
  floor: readonly FloorPoint[],
  around: readonly (readonly FloorPoint[])[],
): boolean {
  if (floor.length < 3 || !insidePolygon(fromWalk, floor)) return true;
  if (segmentFree(fromWalk, toWalk, floor, around)) return true;
  const path = walkPath(fromWalk, toWalk, floor, around);
  const end = path[path.length - 1];
  return end !== undefined && dist(end, toWalk) <= 1e-1;
}

/**
 * Picks the optimal reachable spot on `floor` for the player to talk to a character at `targetAt`,
 * avoiding bystanders standing in the line of sight or crowding the player while keeping at least
 * `0.9 * gap` talking distance.
 *
 * When `playerAt` (within stay range) or `preferred` is already unobstructed and uncrowded, it is
 * returned immediately so unobstructed interactions keep their exact authored staging.
 */
export function optimizeTalkSpot(input: TalkSpotInput): TalkSpotResult {
  const { playerAt, targetAt, preferred, gap, floor, around, space, blockers, allowStay } = input;
  const playerWalk = space.to(playerAt);

  // Fast path 1: already within talking distance and nobody is in the way.
  if (allowStay) {
    const apartNow = dist(playerAt, targetAt);
    if (apartNow >= TALK_STAY_MIN_RATIO * gap && apartNow <= TALK_STAY_MAX_RATIO * gap) {
      const sight = talkSightline(playerAt, targetAt, blockers, gap);
      if (sight.blocked === 0 && !sight.crowded) {
        return { at: { ...playerAt }, ...sight, distance: apartNow };
      }
    }
  }

  // Fast path 2: the default spot is already clear, reachable, and within comfortable chat range.
  const prefWalk = space.to(preferred);
  const prefDist = dist(preferred, targetAt);
  const prefSight = talkSightline(preferred, targetAt, blockers, gap);
  const prefFree =
    (floor.length < 3 || insidePolygon(prefWalk, floor)) &&
    !around.some((o) => insideObstacle(prefWalk, o));
  if (
    prefFree &&
    prefSight.blocked === 0 &&
    !prefSight.crowded &&
    prefDist >= 0.9 * gap - 1e-6 &&
    prefDist <= 1.75 * gap
  ) {
    return { at: { ...preferred }, ...prefSight, distance: prefDist };
  }

  // Otherwise search candidate spots around `targetAt` on the walkable floor.
  const candidates: FloorPoint[] = [];
  const pushUnique = (raw: FloorPoint) => {
    const rawWalk = space.to(raw);
    const snapped =
      floor.length >= 3
        ? insidePolygon(rawWalk, floor) && !around.some((o) => insideObstacle(rawWalk, o))
          ? { ...raw }
          : space.from(nearestFree(rawWalk, floor, around))
        : { ...raw };
    for (const existing of candidates) {
      if (dist(existing, snapped) < 0.06 * gap) return;
    }
    candidates.push(snapped);
  };

  pushUnique(preferred);
  if (allowStay && dist(playerAt, targetAt) >= 0.9 * gap) pushUnique(playerAt);
  for (const mult of RING_RADII) {
    const r = mult * gap;
    for (let i = 0; i < RING_ANGLES; i++) {
      const a = (i / RING_ANGLES) * Math.PI * 2;
      pushUnique({ x: targetAt.x + Math.cos(a) * r, y: targetAt.y + Math.sin(a) * r });
    }
  }

  const scoreOf = (spot: FloorPoint, sight: Sightline, dTarget: number): number => {
    const excess = Math.max(0, dTarget - COMFORT_RATIO * gap);
    const walkCost = dist(spot, playerAt) * 0.5 + dist(spot, preferred) * 0.5;
    const clearBonus = Math.min(sight.clearance, 1.2 * gap) * 0.5;
    return excess * 4 + walkCost - clearBonus;
  };

  const scored: { result: TalkSpotResult; score: number }[] = [];
  for (const spot of candidates) {
    const dTarget = dist(spot, targetAt);
    if (dTarget < 0.9 * gap - 1e-6) continue;
    const sight = talkSightline(spot, targetAt, blockers, gap);
    const result: TalkSpotResult = { at: spot, ...sight, distance: dTarget };
    scored.push({ result, score: scoreOf(spot, sight, dTarget) });
  }
  scored.sort((a, b) => {
    if (a.result.blocked !== b.result.blocked) return a.result.blocked - b.result.blocked;
    if (a.result.crowded !== b.result.crowded) return Number(a.result.crowded) - Number(b.result.crowded);
    return a.score - b.score;
  });
  for (const entry of scored) {
    if (isReachable(playerWalk, space.to(entry.result.at), floor, around)) return entry.result;
  }
  return { at: { ...preferred }, ...prefSight, distance: prefDist };
}

/**
 * Jointly optimizes where the player and a movable character (such as a bartender behind a bar or a
 * floor walker boxed in by patrons) meet to talk so nobody stands between them.
 *
 * When the character can already be talked to unobstructed and within comfortable range right where
 * it stands, it stays put (`moved: false`). Only when bystanders obstruct or force a distant chat
 * does the character step to the nearest clear meeting spot in `targetCandidates`.
 */
export function optimizeMeetingPair(input: MeetingPairInput): MeetingPairResult {
  const { playerAt, targetAt, targetCandidates, preferredFor, gap, floor, around, space, blockers, allowStay } = input;
  const stay = optimizeTalkSpot({
    playerAt,
    targetAt,
    preferred: preferredFor(targetAt),
    gap,
    floor,
    around,
    space,
    blockers,
    allowStay,
  });

  // Already generously clear and close where the character stands: keep it still.
  if (
    stay.blocked === 0 &&
    !stay.crowded &&
    stay.clearance >= COMFORT_CLEARANCE_RATIO * gap &&
    stay.distance <= 1.65 * gap
  ) {
    return {
      player: stay.at,
      target: { ...targetAt },
      moved: false,
      sight: { blocked: stay.blocked, crowded: stay.crowded, clearance: stay.clearance },
    };
  }

  const pairScore = (candTarget: FloorPoint, res: TalkSpotResult): number => {
    const excess = Math.max(0, res.distance - 1.65 * gap);
    const targetMove = dist(candTarget, targetAt);
    const playerMove = dist(res.at, playerAt);
    const clearBonus = Math.min(res.clearance, gap) * 1.5;
    return res.distance * 1.2 + excess * 4 + targetMove * 0.45 + playerMove * 0.25 - clearBonus;
  };
  const stayScore = pairScore(targetAt, stay);

  let best: { target: FloorPoint; res: TalkSpotResult; score: number } | null = null;
  for (const cand of targetCandidates) {
    // Do not move the character onto a bystander.
    if (blockers.some((b) => dist(b, cand) < 0.65 * gap)) continue;
    const res = optimizeTalkSpot({
      playerAt,
      targetAt: cand,
      preferred: preferredFor(cand),
      gap,
      floor,
      around,
      space,
      blockers,
      allowStay,
    });
    const score = pairScore(cand, res);
    if (
      !best ||
      res.blocked < best.res.blocked ||
      (res.blocked === best.res.blocked && Number(res.crowded) < Number(best.res.crowded)) ||
      (res.blocked === best.res.blocked && res.crowded === best.res.crowded && score < best.score - 1e-6)
    ) {
      best = { target: cand, res, score };
    }
  }

  if (best) {
    const clearlyBetter =
      best.res.blocked < stay.blocked ||
      (best.res.blocked === stay.blocked && !best.res.crowded && stay.crowded) ||
      (best.res.blocked === stay.blocked &&
        best.res.crowded === stay.crowded &&
        best.score < stayScore - 0.1 * gap &&
        (best.res.clearance - stay.clearance >= 0.15 * gap || stay.distance - best.res.distance >= 0.15 * gap));
    if (clearlyBetter && dist(best.target, targetAt) > 0.08 * gap) {
      return {
        player: best.res.at,
        target: { ...best.target },
        moved: true,
        sight: { blocked: best.res.blocked, crowded: best.res.crowded, clearance: best.res.clearance },
      };
    }
  }

  return {
    player: stay.at,
    target: { ...targetAt },
    moved: false,
    sight: { blocked: stay.blocked, crowded: stay.crowded, clearance: stay.clearance },
  };
}

/**
 * Samples evenly spaced candidate points along a sequence of stops (e.g. a behind-the-bar server's
 * rail connecting its service stops), deduplicated within `step * 0.4`.
 */
export function sampleRailStops(stops: readonly FloorPoint[], step: number): FloorPoint[] {
  const out: FloorPoint[] = [];
  const pushUnique = (p: FloorPoint) => {
    for (const existing of out) {
      if (dist(existing, p) < step * 0.4) return;
    }
    out.push({ ...p });
  };
  for (const s of stops) pushUnique(s);
  if (stops.length < 2 || step <= 0) return out;
  // Sort by x so behind-the-bar stops sample cleanly along the counter without zigzagging.
  const ordered = [...stops].sort((a, b) => a.x - b.x || a.y - b.y);
  for (let i = 0; i + 1 < ordered.length; i++) {
    const a = ordered[i]!;
    const b = ordered[i + 1]!;
    const segLen = dist(a, b);
    const n = Math.max(1, Math.ceil(segLen / step));
    for (let k = 1; k < n; k++) {
      const t = k / n;
      pushUnique({ x: a.x + (b.x - a.x) * t, y: a.y + (b.y - a.y) * t });
    }
  }
  return out;
}
