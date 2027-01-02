import type { Effect } from './content';
import type { FloorPoint } from './geometry';

/**
 * Baa-nksy / Beet Cop map-view lookout puzzle (Act 2 — "Create a big image for yourself").
 *
 * Played on `scene/map` (`units: 'metres'`), where `FloorPoint.y` is glTF `z`.
 * Routes strictly follow `art/blender/map.py`'s street grid (`z = -0.68` Station Rd,
 * `z = -2.06` High St, `x = -1.24`, `x = 0.68`, `x = 2.55`) into the miniature Back Alley
 * directly beside the Music Shop (`x: 1.48..1.74, z: -2.96..-2.18`).
 */

export const LOOKOUT_PAWS_AT: FloorPoint = { x: 1.58, y: -2.26 };
export const LOOKOUT_PAWS_FACES: FloorPoint = { x: 1.58, y: -1.6 };
export const LOOKOUT_BAA_START: FloorPoint = { x: 1.62, y: -2.68 };
export const LOOKOUT_BAA_FACES: FloorPoint = { x: 2.1, y: -2.68 };
export const LOOKOUT_ALLEY_MOUTH: FloorPoint = { x: 1.58, y: -2.06 };
export const LOOKOUT_ALLEY_ENTRY_Z = -2.14;
export const LOOKOUT_ALLEY_INSPECT: FloorPoint = { x: 1.58, y: -2.55 };
export const LOOKOUT_ALLEY_EXIT: FloorPoint = { x: 0.95, y: -2.06 };

/** Sweet-spot distance (metres) from the alley mouth while on the committed approach leg. */
export const LOOKOUT_NEAR_M = 0.85;

export const LOOKOUT_COP_PATROL_SPEED = 0.68;
export const LOOKOUT_COP_APPROACH_SPEED = 0.55;
export const LOOKOUT_BAA_RUN_SPEED = 2.2;

export const LOOKOUT_BAA_ESCAPE: readonly FloorPoint[] = [
  { x: 1.58, y: -3.12 },
  { x: 0.95, y: -3.18 },
];

const INSPECT_PAUSE_MS = 900;
const EARLY_RESOLVE_MS = 1800;
const EARLY_CALLOUT_FLIP_MS = 900;
const CAUGHT_RESOLVE_MS = 1800;

export interface LookoutWaypoint {
  readonly to: FloorPoint;
  readonly pauseMs?: number;
  readonly speed?: number;
}

export interface LookoutRoute {
  readonly start: FloorPoint;
  /** Index of the final High Street leg heading straight into `LOOKOUT_ALLEY_MOUTH`. */
  readonly approachLeg: number;
  readonly legs: readonly LookoutWaypoint[];
}

export const LOOKOUT_ROUTES: readonly LookoutRoute[] = [
  // Route 0: East approach along Station Rd -> up east avenue -> west along High St.
  {
    start: { x: -0.4, y: -0.68 },
    approachLeg: 3,
    legs: [
      { to: { x: 0.68, y: -0.68 } },
      { to: { x: 2.55, y: -0.68 } },
      { to: { x: 2.55, y: -2.06 }, pauseMs: 500 },
      { to: LOOKOUT_ALLEY_MOUTH, speed: LOOKOUT_COP_APPROACH_SPEED },
      { to: LOOKOUT_ALLEY_INSPECT, speed: LOOKOUT_COP_APPROACH_SPEED },
    ],
  },
  // Route 1: West approach via Station Rd -> central avenue -> east along High St.
  {
    start: { x: -1.24, y: -2.06 },
    approachLeg: 3,
    legs: [
      { to: { x: -1.24, y: -0.68 } },
      { to: { x: 0.68, y: -0.68 } },
      { to: { x: 0.68, y: -2.06 }, pauseMs: 500 },
      { to: LOOKOUT_ALLEY_MOUTH, speed: LOOKOUT_COP_APPROACH_SPEED },
      { to: LOOKOUT_ALLEY_INSPECT, speed: LOOKOUT_COP_APPROACH_SPEED },
    ],
  },
  // Route 2: Bridge feint north past the roundabout, then back onto High St toward the alley.
  {
    start: { x: -1.24, y: -2.06 },
    approachLeg: 3,
    legs: [
      { to: { x: 0.68, y: -2.06 }, pauseMs: 450 },
      { to: { x: 0.68, y: -2.95 }, pauseMs: 400 },
      { to: { x: 0.68, y: -2.06 }, pauseMs: 250 },
      { to: LOOKOUT_ALLEY_MOUTH, speed: LOOKOUT_COP_APPROACH_SPEED },
      { to: LOOKOUT_ALLEY_INSPECT, speed: LOOKOUT_COP_APPROACH_SPEED },
    ],
  },
];

export type LookoutPhase = 'watching' | 'alerted' | 'caught';
export type LookoutOutcome = 'success' | 'too-early' | 'too-late';
export type LookoutCopStep = 'patrol' | 'inspecting' | 'leaving' | 'strolling';

export interface LookoutCallout {
  readonly by: 'player' | 'cop' | 'baa-nksy';
  readonly text: string;
}

export interface LookoutState {
  phase: LookoutPhase;
  outcome: LookoutOutcome | null;
  routeIndex: number;
  cop: {
    at: FloorPoint;
    faces: FloorPoint;
    leg: number;
    pauseMs: number;
    moving: boolean;
    step: LookoutCopStep;
  };
  baa: {
    at: FloorPoint;
    faces: FloorPoint;
    visible: boolean;
    running: boolean;
    escapeLeg: number;
  };
  paws: {
    at: FloorPoint;
    faces: FloorPoint;
  };
  callout: LookoutCallout | null;
  phaseMs: number;
  effects: Effect[];
  hotspot: string | null;
}

export interface LookoutStepResult {
  lookout: LookoutState;
  sound?: string;
  finished?: LookoutOutcome;
}

/** Creates a fresh lookout state picking one of the 3 patrol routes deterministically. */
export function createLookout(attempt: number, effects: Effect[] = [], hotspot: string | null = null): LookoutState {
  const routeIndex = ((Math.trunc(attempt) % LOOKOUT_ROUTES.length) + LOOKOUT_ROUTES.length) % LOOKOUT_ROUTES.length;
  const route = LOOKOUT_ROUTES[routeIndex]!;
  const firstLeg = route.legs[0]!;
  return {
    phase: 'watching',
    outcome: null,
    routeIndex,
    cop: {
      at: { ...route.start },
      faces: { ...firstLeg.to },
      leg: 0,
      pauseMs: 0,
      moving: true,
      step: 'patrol',
    },
    baa: {
      at: { ...LOOKOUT_BAA_START },
      faces: { ...LOOKOUT_BAA_FACES },
      visible: true,
      running: false,
      escapeLeg: 0,
    },
    paws: {
      at: { ...LOOKOUT_PAWS_AT },
      faces: { ...LOOKOUT_PAWS_FACES },
    },
    callout: null,
    phaseMs: 0,
    effects,
    hotspot,
  };
}

/**
 * True iff the player is still watching, the beet cop is on the committed High Street approach
 * heading straight to the alley mouth (or just turning in before crossing the threshold), and is
 * within `LOOKOUT_NEAR_M` metres of the alley mouth.
 */
export function isCopInWindow(lookout: LookoutState): boolean {
  if (lookout.phase !== 'watching') return false;
  const route = LOOKOUT_ROUTES[lookout.routeIndex] ?? LOOKOUT_ROUTES[0]!;
  if (lookout.cop.leg < route.approachLeg) return false;
  if (lookout.cop.at.y <= LOOKOUT_ALLEY_ENTRY_Z) return false;
  const dist = Math.hypot(
    lookout.cop.at.x - LOOKOUT_ALLEY_MOUTH.x,
    lookout.cop.at.y - LOOKOUT_ALLEY_MOUTH.y,
  );
  return dist <= LOOKOUT_NEAR_M;
}

/** Pressing the Big Red Button warns Baa-nksy immediately and locks in `'success'` or `'too-early'`. */
export function triggerLookoutAlert(lookout: LookoutState): LookoutState {
  if (lookout.phase !== 'watching') return lookout;
  const outcome: 'success' | 'too-early' = isCopInWindow(lookout) ? 'success' : 'too-early';
  const escapeTarget = LOOKOUT_BAA_ESCAPE[0]!;
  return {
    ...lookout,
    phase: 'alerted',
    outcome,
    phaseMs: 0,
    callout: { by: 'player', text: 'Psst! Cop!' },
    cop: {
      ...lookout.cop,
      pauseMs: 0,
      step: outcome === 'success' ? 'inspecting' : 'strolling',
    },
    baa: {
      ...lookout.baa,
      running: true,
      faces: { ...escapeTarget },
      escapeLeg: 0,
    },
  };
}

/** Moves `from` toward `to` by at most `maxDist`, returning the new point and whether `to` was reached. */
function stepToward(from: FloorPoint, to: FloorPoint, maxDist: number): { at: FloorPoint; reached: boolean } {
  const dx = to.x - from.x;
  const dy = to.y - from.y;
  const dist = Math.hypot(dx, dy);
  if (dist <= maxDist || dist < 1e-6) return { at: { ...to }, reached: true };
  return {
    at: { x: from.x + (dx / dist) * maxDist, y: from.y + (dy / dist) * maxDist },
    reached: false,
  };
}

/** Advances Baa-nksy's escape sprint along `LOOKOUT_BAA_ESCAPE`, hiding him when he clears the alley. */
function stepBaaEscape(baa: LookoutState['baa'], dtSec: number): LookoutState['baa'] {
  if (!baa.running || !baa.visible) return baa;
  const target = LOOKOUT_BAA_ESCAPE[baa.escapeLeg];
  if (!target) return { ...baa, visible: false, running: false };
  const moved = stepToward(baa.at, target, LOOKOUT_BAA_RUN_SPEED * dtSec);
  if (!moved.reached) {
    return { ...baa, at: moved.at, faces: { ...target } };
  }
  const nextLeg = baa.escapeLeg + 1;
  if (nextLeg >= LOOKOUT_BAA_ESCAPE.length) {
    return { ...baa, at: moved.at, visible: false, running: false, escapeLeg: nextLeg };
  }
  return { ...baa, at: moved.at, faces: { ...LOOKOUT_BAA_ESCAPE[nextLeg]! }, escapeLeg: nextLeg };
}

/** Advances the cop leisurely along patrol waypoints while ignoring the alley (used for `'too-early'`). */
function stepCopStroll(
  cop: LookoutState['cop'],
  route: LookoutRoute,
  dtMs: number,
): LookoutState['cop'] {
  const dtSec = dtMs / 1000;
  // Stop short of entering the alley on a false alarm.
  const legIndex = Math.min(cop.leg, route.approachLeg);
  const leg = route.legs[legIndex];
  if (!leg) return { ...cop, moving: false };
  if (cop.pauseMs > 0) {
    return { ...cop, pauseMs: Math.max(0, cop.pauseMs - dtMs), moving: false };
  }
  const distToMouth = Math.hypot(cop.at.x - LOOKOUT_ALLEY_MOUTH.x, cop.at.y - LOOKOUT_ALLEY_MOUTH.y);
  if (legIndex === route.approachLeg && distToMouth <= 0.65) {
    return { ...cop, moving: false };
  }
  const speed = leg.speed ?? LOOKOUT_COP_PATROL_SPEED;
  const moved = stepToward(cop.at, leg.to, speed * dtSec);
  if (!moved.reached) {
    return { ...cop, at: moved.at, faces: { ...leg.to }, moving: true };
  }
  if (legIndex >= route.approachLeg) {
    return { ...cop, at: moved.at, moving: false };
  }
  const nextLeg = legIndex + 1;
  return {
    ...cop,
    at: moved.at,
    leg: nextLeg,
    pauseMs: leg.pauseMs ?? 0,
    faces: { ...(route.legs[nextLeg]?.to ?? leg.to) },
    moving: (leg.pauseMs ?? 0) <= 0,
  };
}

/** Advances the lookout state by `dtMs` ms. */
export function stepLookout(lookout: LookoutState, dtMs: number): LookoutStepResult {
  if (dtMs <= 0 || !Number.isFinite(dtMs)) return { lookout };
  const route = LOOKOUT_ROUTES[lookout.routeIndex] ?? LOOKOUT_ROUTES[0]!;
  const dtSec = dtMs / 1000;

  if (lookout.phase === 'watching') {
    if (lookout.cop.pauseMs > 0) {
      return {
        lookout: {
          ...lookout,
          cop: {
            ...lookout.cop,
            pauseMs: Math.max(0, lookout.cop.pauseMs - dtMs),
            moving: false,
          },
        },
      };
    }
    const leg = route.legs[lookout.cop.leg];
    if (!leg) return { lookout };
    const speed = leg.speed ?? LOOKOUT_COP_PATROL_SPEED;
    const moved = stepToward(lookout.cop.at, leg.to, speed * dtSec);
    // Crossing into the alley while still watching means Baa-nksy gets busted!
    if (lookout.cop.leg > route.approachLeg && moved.at.y <= LOOKOUT_ALLEY_ENTRY_Z) {
      const escapeTarget = LOOKOUT_BAA_ESCAPE[0]!;
      return {
        sound: 'sfx/whistle',
        lookout: {
          ...lookout,
          phase: 'caught',
          outcome: 'too-late',
          phaseMs: 0,
          callout: { by: 'cop', text: 'Oi! Drop the can!' },
          cop: {
            ...lookout.cop,
            at: moved.at,
            faces: { ...LOOKOUT_ALLEY_INSPECT },
            moving: true,
            step: 'inspecting',
          },
          baa: {
            ...lookout.baa,
            running: true,
            faces: { ...escapeTarget },
            escapeLeg: 0,
          },
        },
      };
    }
    if (!moved.reached) {
      return {
        lookout: {
          ...lookout,
          cop: {
            ...lookout.cop,
            at: moved.at,
            faces: { ...leg.to },
            moving: true,
          },
        },
      };
    }
    const nextLeg = lookout.cop.leg + 1;
    const pauseMs = leg.pauseMs ?? 0;
    return {
      lookout: {
        ...lookout,
        cop: {
          ...lookout.cop,
          at: moved.at,
          leg: nextLeg,
          pauseMs,
          faces: { ...(route.legs[nextLeg]?.to ?? leg.to) },
          moving: pauseMs <= 0 && nextLeg < route.legs.length,
        },
      },
    };
  }

  // Phase is 'alerted' or 'caught': Baa-nksy sprints away while the cop resolves his beat.
  const baa = stepBaaEscape(lookout.baa, dtSec);
  const phaseMs = lookout.phaseMs + dtMs;

  if (lookout.outcome === 'too-late') {
    const moved = stepToward(lookout.cop.at, LOOKOUT_ALLEY_INSPECT, LOOKOUT_COP_APPROACH_SPEED * dtSec);
    const cop = {
      ...lookout.cop,
      at: moved.at,
      faces: { ...LOOKOUT_ALLEY_INSPECT },
      moving: !moved.reached,
    };
    const next: LookoutState = { ...lookout, cop, baa, phaseMs };
    return phaseMs >= CAUGHT_RESOLVE_MS ? { lookout: next, finished: 'too-late' } : { lookout: next };
  }

  if (lookout.outcome === 'too-early') {
    const cop = stepCopStroll(lookout.cop, route, dtMs);
    const callout: LookoutCallout =
      phaseMs >= EARLY_CALLOUT_FLIP_MS
        ? { by: 'player', text: "Uh... he wasn't even close." }
        : { by: 'player', text: 'Psst! Cop!' };
    const next: LookoutState = { ...lookout, cop, baa, phaseMs, callout };
    return phaseMs >= EARLY_RESOLVE_MS ? { lookout: next, finished: 'too-early' } : { lookout: next };
  }

  // Outcome is 'success': cop checks the empty alley, pauses, and leaves along High Street.
  if (lookout.cop.step === 'inspecting') {
    if (lookout.cop.pauseMs > 0) {
      const pauseMs = Math.max(0, lookout.cop.pauseMs - dtMs);
      const next: LookoutState = {
        ...lookout,
        baa,
        phaseMs,
        callout: { by: 'cop', text: 'Hmm. Thought I heard a rattle.' },
        cop: {
          ...lookout.cop,
          pauseMs,
          moving: false,
          ...(pauseMs === 0 && { step: 'leaving', leg: 0 }),
        },
      };
      return { lookout: next };
    }
    // Walk to alley mouth first if still on High Street, then into the alley to inspect.
    const needsMouth = Math.abs(lookout.cop.at.x - LOOKOUT_ALLEY_MOUTH.x) > 0.03;
    const target = needsMouth ? LOOKOUT_ALLEY_MOUTH : LOOKOUT_ALLEY_INSPECT;
    const moved = stepToward(lookout.cop.at, target, LOOKOUT_COP_APPROACH_SPEED * dtSec);
    if (!moved.reached || needsMouth) {
      return {
        lookout: {
          ...lookout,
          baa,
          phaseMs,
          cop: { ...lookout.cop, at: moved.at, faces: { ...target }, moving: true },
        },
      };
    }
    return {
      lookout: {
        ...lookout,
        baa,
        phaseMs,
        callout: { by: 'cop', text: 'Hmm. Thought I heard a rattle.' },
        cop: { ...lookout.cop, at: moved.at, moving: false, pauseMs: INSPECT_PAUSE_MS },
      },
    };
  }

  // 'leaving': cop walks back out to the alley mouth and then down High Street.
  const leaveTargets: readonly FloorPoint[] = [LOOKOUT_ALLEY_MOUTH, LOOKOUT_ALLEY_EXIT];
  const leaveLeg = lookout.cop.leg;
  const leaveTarget = leaveTargets[leaveLeg];
  if (!leaveTarget) {
    return { lookout: { ...lookout, baa, phaseMs }, finished: 'success' };
  }
  const moved = stepToward(lookout.cop.at, leaveTarget, LOOKOUT_COP_APPROACH_SPEED * dtSec);
  if (!moved.reached) {
    return {
      lookout: {
        ...lookout,
        baa,
        phaseMs,
        cop: { ...lookout.cop, at: moved.at, faces: { ...leaveTarget }, moving: true },
      },
    };
  }
  const nextLeaveLeg = leaveLeg + 1;
  const next: LookoutState = {
    ...lookout,
    baa,
    phaseMs,
    cop: {
      ...lookout.cop,
      at: moved.at,
      leg: nextLeaveLeg,
      faces: { ...(leaveTargets[nextLeaveLeg] ?? leaveTarget) },
      moving: nextLeaveLeg < leaveTargets.length,
    },
  };
  return nextLeaveLeg >= leaveTargets.length ? { lookout: next, finished: 'success' } : { lookout: next };
}
