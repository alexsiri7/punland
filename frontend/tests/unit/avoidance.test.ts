import { afterEach, describe, expect, it, vi } from 'vitest';
import { playGame } from '../../src/app/game';
import { LINGER_MS, patrols } from '../../src/app/patrol';
import { GameSession } from '../../src/app/session';
import { loadContent } from '../../src/content';
import {
  checkSteerProgress,
  type FloorPoint,
  footprint,
  GIVE_WAY_MS,
  insideObstacle,
  insidePolygon,
  KEEP_APART_M,
  type Neighbor,
  newGame,
  NPC_PACE,
  patroller,
  type Patroller,
  patrolStep,
  SCENE_GAIT,
  someonePassing,
  steerStep,
  visitor,
  visitStep,
  walkSpace,
} from '../../src/domain';
import { apply } from '../../src/rules';
import { FakeRenderer } from './fakes/renderer';
import { files as fixtureFiles } from './fixtures/content';

// Scenes spec, "Local avoidance" (#521): every walker, player included, steers smoothly round
// other moving characters to stay KEEP_APART_M (0.8 m) apart while staying on the floor and
// outside static footprints, falling back to wait-and-re-plan only when steering cannot find a way.

const space = walkSpace('metres');
const gait = { space, pace: NPC_PACE, ease: true };
const openFloor = [
  { x: -4, y: 0 },
  { x: 4, y: 0 },
  { x: 4, y: -5 },
  { x: -4, y: -5 },
].map((p) => space.to(p));

const distM = (a: FloorPoint, b: FloorPoint) => {
  const [p, q] = [space.from(a), space.from(b)];
  return Math.hypot(p.x - q.x, p.y - q.y);
};

/** A seeded random number generator, so a random evening is the same every run. */
const mulberry32 = (seed: number) => () => {
  seed = (seed + 0x6d2b79f5) | 0;
  let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
  t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
  return ((t ^ (t >>> 14)) >>> 0) / 2 ** 32;
};

const onFloor = (p: FloorPoint, poly: readonly FloorPoint[]) =>
  insidePolygon(p, poly) || poly.some((c) => Math.hypot(c.x - p.x, c.y - p.y) < 1e-6);

function makePatroller(
  start: FloorPoint,
  goal: FloorPoint,
  floor: readonly FloorPoint[] = openFloor,
  obstacles: readonly (readonly FloorPoint[])[] = [],
): Patroller {
  const p = patroller(space.to(start), { path: [space.to(goal)], pauseMs: 60_000 }, floor, obstacles, gait);
  return { ...p, pauseLeft: 0 };
}

/** Builds a minimal metres-room Content fixture for player-vs-patroller tests. */
function metresRoomContent(edit?: (room: Record<string, any>) => void) {
  const copy = structuredClone(fixtureFiles);
  copy['content/rooms/street.json'] = {
    world: 'street',
    model: 'scene/street',
    label: 'ARENA',
    place: { verb: 'In', name: 'the arena' },
    hint: '',
    start: { x: -3, z: -2.5 },
    walkable: [
      { x: -4, z: 0 },
      { x: 4, z: 0 },
      { x: 4, z: -5 },
      { x: -4, z: -5 },
    ],
    hotspots: [
      {
        id: 'door',
        name: 'Door',
        verb: 'Go in',
        target: { node: 'door' },
        walkTo: { x: 3, z: -2.5 },
        interactions: [{ verb: 'go', effects: [{ goTo: 'pub' }] }],
      },
    ],
  };
  // Remove the scene-pixel exit target from pub back to street so the content validator is happy.
  delete copy['content/rooms/pub.json'].hotspots[0].interactions[0].effects[0].at;
  if (edit) edit(copy['content/rooms/street.json']);
  return loadContent(copy);
}

describe('steerStep (pure domain)', () => {
  it('is deterministic and walks straight when no one is in the way', () => {
    const opts = {
      at: space.to({ x: -2, y: -2.5 }),
      target: space.to({ x: 2, y: -2.5 }),
      goal: space.to({ x: 2, y: -2.5 }),
      speed: NPC_PACE,
      dtMs: 33,
      others: [{ at: space.to({ x: 0, y: -4.5 }), velocity: { x: 0, y: 0 } }],
      floor: openFloor,
      obstacles: [],
      space,
    };
    const first = steerStep(opts);
    const second = steerStep(opts);
    expect(first).toEqual(second);
    expect(first.steered).toBe(false);
    expect(first.blocked).toBe(false);
    expect(space.from(first.at).y).toBeCloseTo(-2.5, 6);
  });

  it('prefers a side-step over stopping when someone stands directly ahead in open space', () => {
    const res = steerStep({
      at: space.to({ x: -1.5, y: -2.5 }),
      target: space.to({ x: 3, y: -2.5 }),
      goal: space.to({ x: 3, y: -2.5 }),
      speed: NPC_PACE,
      dtMs: 33,
      velocity: { x: NPC_PACE, y: 0 },
      others: [{ at: space.to({ x: 0, y: -2.5 }), velocity: { x: 0, y: 0 } }],
      floor: openFloor,
      obstacles: [],
      space,
    });
    expect(res.blocked).toBe(false);
    expect(res.steered).toBe(true);
    expect(Math.hypot(res.velocity.x, res.velocity.y)).toBeGreaterThan(0.5 * NPC_PACE);
    expect(Math.abs(res.velocity.y)).toBeGreaterThan(0.1);
    expect(onFloor(res.at, openFloor)).toBe(true);
  });

  it('never leaves the floor or enters a static footprint when squeezed near a wall', () => {
    const post = footprint(space.to({ x: 0, y: -1.2 }));
    const res = steerStep({
      at: space.to({ x: -0.9, y: -0.05 }),
      target: space.to({ x: 2, y: -0.05 }),
      goal: space.to({ x: 2, y: -0.05 }),
      speed: NPC_PACE,
      dtMs: 33,
      velocity: { x: NPC_PACE, y: 0 },
      others: [{ at: space.to({ x: 0, y: -0.2 }), velocity: { x: -NPC_PACE, y: 0 } }],
      floor: openFloor,
      obstacles: [post],
      space,
    });
    expect(onFloor(res.at, openFloor)).toBe(true);
    expect(insideObstacle(res.at, post)).toBe(false);
  });

  it('checkSteerProgress tracks remaining route length so bending away from the goal still counts as progress', () => {
    // Route bends east (+x) around a long obstacle before turning south and west to (-2, -4).
    const ahead = [
      space.to({ x: 2, y: -1 }),
      space.to({ x: 2, y: -4 }),
      space.to({ x: -2, y: -4 }),
    ];
    let at = space.to({ x: -2, y: -1 });
    let progress = { waited: 0, bestDist: Infinity };
    for (let i = 0; i < 60; i++) {
      // Stepping east while steered: straight-line distance to (-2, -4) increases every step!
      const nextAt = space.to({ x: space.from(at).x + 0.04, y: -1 });
      const check = checkSteerProgress(
        at,
        ahead,
        { at: nextAt, velocity: { x: 1.2, y: 0 }, used: 0.04, there: false, steered: true, blocked: false, stalled: false },
        33,
        progress,
        space,
      );
      expect(check.action).toBe('move');
      expect(check.waited).toBe(0);
      progress = { waited: check.waited, bestDist: check.bestDist };
      at = nextAt;
    }
    expect(space.from(at).x).toBeGreaterThan(0);
  });

  it('checkSteerProgress accumulates small sub-threshold steps across frames without falsely giving up', () => {
    const ahead = [space.to({ x: 3, y: -2.5 })];
    let at = space.to({ x: -2, y: -2.5 });
    let progress = { waited: 0, bestDist: Infinity };
    // 8 ms frames moving 0.003 m (< 0.005 m per step) for 2 seconds while steered.
    for (let t = 0; t < 2000; t += 8) {
      const nextAt = space.to({ x: space.from(at).x + 0.003, y: -2.5 });
      const check = checkSteerProgress(
        at,
        ahead,
        { at: nextAt, velocity: { x: 0.375, y: 0 }, used: 0.003, there: false, steered: true, blocked: false, stalled: false },
        8,
        progress,
        space,
      );
      expect(check.action).toBe('move');
      expect(check.waited).toBeLessThan(100);
      progress = { waited: check.waited, bestDist: check.bestDist };
      at = nextAt;
    }
  });

  it('checkSteerProgress returns wait while blocked under GIVE_WAY_MS and giveUp at GIVE_WAY_MS', () => {
    const at = space.to({ x: 0, y: -2.5 });
    const ahead = [space.to({ x: 3, y: -2.5 })];
    const blockedRes = { at, velocity: { x: 0, y: 0 }, used: 0, there: false, steered: true, blocked: true, stalled: true };
    const first = checkSteerProgress(at, ahead, blockedRes, 500, { waited: 0, bestDist: Infinity }, space);
    expect(first.action).toBe('wait');
    expect(first.waited).toBe(500);
    const expired = checkSteerProgress(at, ahead, blockedRes, GIVE_WAY_MS - 500, first, space);
    expect(expired.action).toBe('giveUp');
    expect(expired.waited).toBe(GIVE_WAY_MS);
  });
});

describe('local avoidance scenarios (domain)', () => {
  it('two walkers crossing steer smoothly past each other at >= 0.8 m, without stopping, staying on the floor', () => {
    let a = makePatroller({ x: -3, y: -2.5 }, { x: 3, y: -2.5 });
    let b = makePatroller({ x: 0, y: -0.5 }, { x: 0, y: -4.5 });
    let nearest = Infinity;
    let waited = false;
    let bentA = 0;
    for (let t = 0; t < 15_000; t += 33) {
      const nA: Neighbor = { at: a.at, ...(a.velocity ? { velocity: a.velocity } : {}) };
      const nB: Neighbor = { at: b.at, ...(b.velocity ? { velocity: b.velocity } : {}) };
      const stepA = patrolStep(a, 33, [nB]);
      const stepB = patrolStep(b, 33, [nA]);
      if (stepA.waiting || stepB.waiting) waited = true;
      a = stepA.patroller;
      b = stepB.patroller;
      expect(onFloor(a.at, openFloor)).toBe(true);
      expect(onFloor(b.at, openFloor)).toBe(true);
      bentA = Math.max(bentA, Math.abs(space.from(a.at).y - -2.5));
      nearest = Math.min(nearest, distM(a.at, b.at));
    }
    expect(waited).toBe(false);
    expect(bentA).toBeGreaterThan(0.1);
    expect(nearest).toBeGreaterThanOrEqual(KEEP_APART_M);
    expect(distM(a.at, space.to({ x: 3, y: -2.5 }))).toBeLessThan(0.05);
    expect(distM(b.at, space.to({ x: 0, y: -4.5 }))).toBeLessThan(0.05);
  });

  it('head-on in a passable corridor (1.2 m wide): walkers break symmetry, pass at >= 0.8 m, stay on floor', () => {
    const corridor = [
      { x: -4, y: -1.9 },
      { x: 4, y: -1.9 },
      { x: 4, y: -3.1 },
      { x: -4, y: -3.1 },
    ].map((p) => space.to(p));
    let a = makePatroller({ x: -3, y: -2.5 }, { x: 3, y: -2.5 }, corridor);
    let b = makePatroller({ x: 3, y: -2.5 }, { x: -3, y: -2.5 }, corridor);
    let nearest = Infinity;
    let waited = false;
    for (let t = 0; t < 15_000; t += 33) {
      const nA: Neighbor = { at: a.at, ...(a.velocity ? { velocity: a.velocity } : {}) };
      const nB: Neighbor = { at: b.at, ...(b.velocity ? { velocity: b.velocity } : {}) };
      const stepA = patrolStep(a, 33, [nB]);
      const stepB = patrolStep(b, 33, [nA]);
      if (stepA.waiting || stepB.waiting) waited = true;
      a = stepA.patroller;
      b = stepB.patroller;
      expect(onFloor(a.at, corridor)).toBe(true);
      expect(onFloor(b.at, corridor)).toBe(true);
      nearest = Math.min(nearest, distM(a.at, b.at));
    }
    expect(waited).toBe(false);
    expect(nearest).toBeGreaterThanOrEqual(KEEP_APART_M);
    expect(distM(a.at, space.to({ x: 3, y: -2.5 }))).toBeLessThan(0.05);
    expect(distM(b.at, space.to({ x: -3, y: -2.5 }))).toBeLessThan(0.05);
  });

  it('head-on in a narrow corridor (0.6 m wide, blocked): falls back to wait, both reach goals, stay on floor', () => {
    const narrow = [
      { x: -4, y: -2.2 },
      { x: 4, y: -2.2 },
      { x: 4, y: -2.8 },
      { x: -4, y: -2.8 },
    ].map((p) => space.to(p));
    let a = makePatroller({ x: -3, y: -2.5 }, { x: 3, y: -2.5 }, narrow);
    let b = makePatroller({ x: 3, y: -2.5 }, { x: -3, y: -2.5 }, narrow);
    let waitedMsA = 0;
    let waitedMsB = 0;
    for (let t = 0; t < 20_000; t += 33) {
      const nA: Neighbor = { at: a.at, ...(a.velocity ? { velocity: a.velocity } : {}) };
      const nB: Neighbor = { at: b.at, ...(b.velocity ? { velocity: b.velocity } : {}) };
      const stepA = patrolStep(a, 33, [nB]);
      const stepB = patrolStep(b, 33, [nA]);
      if (stepA.waiting) waitedMsA += 33;
      if (stepB.waiting) waitedMsB += 33;
      a = stepA.patroller;
      b = stepB.patroller;
      expect(onFloor(a.at, narrow)).toBe(true);
      expect(onFloor(b.at, narrow)).toBe(true);
    }
    // Walkers stall and wait before yielding so they never deadlock in an impassable corridor.
    expect(Math.max(waitedMsA, waitedMsB)).toBeGreaterThan(500);
    expect(distM(a.at, space.to({ x: 3, y: -2.5 }))).toBeLessThan(0.05);
    expect(distM(b.at, space.to({ x: -3, y: -2.5 }))).toBeLessThan(0.05);
  });

  it('narrow corridor with a bypass aisle: waits GIVE_WAY_MS then re-plans round the other at >= 0.8 m', () => {
    // A U-shaped floor: narrow 0.6 m front corridor (y -2.2..-2.8) plus a rear bypass alcove (y -3.8..-4.6)
    // joined on left and right, with a stationary blocker standing in the front corridor.
    const uFloor = [
      { x: -3.5, y: -2.2 },
      { x: 3.5, y: -2.2 },
      { x: 3.5, y: -4.6 },
      { x: -3.5, y: -4.6 },
    ].map((p) => space.to(p));
    // Two static footprints wall off the middle of the front corridor from the rear, leaving a narrow front slot.
    const pillarL = footprint(space.to({ x: -1.0, y: -3.3 }), 1.2);
    const pillarR = footprint(space.to({ x: 1.0, y: -3.3 }), 1.2);
    const pillarM = footprint(space.to({ x: 0, y: -3.3 }), 1.2);
    const obs = [pillarL, pillarM, pillarR];
    let a = makePatroller({ x: -3, y: -2.5 }, { x: 3, y: -2.5 }, uFloor, obs);
    const blocker = space.to({ x: 0, y: -2.5 });
    let nearest = Infinity;
    for (let t = 0; t < 25_000; t += 33) {
      const step = patrolStep(a, 33, [blocker]);
      a = step.patroller;
      expect(onFloor(a.at, uFloor)).toBe(true);
      for (const o of obs) expect(insideObstacle(a.at, o)).toBe(false);
      nearest = Math.min(nearest, distM(a.at, blocker));
    }
    expect(nearest).toBeGreaterThanOrEqual(KEEP_APART_M);
    expect(distM(a.at, space.to({ x: 3, y: -2.5 }))).toBeLessThan(0.05);
  });

  it('crowd of 4 walkers crossing from N/S/E/W: all stay >= 0.8 m apart, reach goals, stay on floor', () => {
    const goals: FloorPoint[] = [
      { x: 3, y: -2.5 },
      { x: -3, y: -2.5 },
      { x: 0, y: -4.5 },
      { x: 0, y: -0.5 },
    ];
    let walkers = [
      makePatroller({ x: -3, y: -2.5 }, goals[0]!),
      makePatroller({ x: 3, y: -2.5 }, goals[1]!),
      makePatroller({ x: 0, y: -0.5 }, goals[2]!),
      makePatroller({ x: 0, y: -4.5 }, goals[3]!),
    ];
    let nearest = Infinity;
    for (let t = 0; t < 20_000; t += 33) {
      const snap: Neighbor[] = walkers.map((w) => ({ at: w.at, ...(w.velocity ? { velocity: w.velocity } : {}) }));
      walkers = walkers.map((w, i) => patrolStep(w, 33, snap.filter((_, j) => j !== i)).patroller);
      for (let i = 0; i < walkers.length; i++) {
        expect(onFloor(walkers[i]!.at, openFloor)).toBe(true);
        for (let j = i + 1; j < walkers.length; j++) {
          nearest = Math.min(nearest, distM(walkers[i]!.at, walkers[j]!.at));
        }
      }
    }
    expect(nearest).toBeGreaterThanOrEqual(KEEP_APART_M);
    walkers.forEach((w, i) => expect(distM(w.at, space.to(goals[i]!))).toBeLessThan(0.05));
  });

  it('crowd of 6 walkers swapping antipodal spots on a circle: all stay >= 0.8 m apart, reach goals, stay on floor', () => {
    const cx = 0;
    const cy = -2.5;
    const r = 2.1;
    const goals: FloorPoint[] = [];
    let walkers: Patroller[] = [];
    for (let k = 0; k < 6; k++) {
      const a = (k * Math.PI * 2) / 6;
      const start = { x: cx + r * Math.cos(a), y: cy + r * Math.sin(a) };
      const goal = { x: cx - r * Math.cos(a), y: cy - r * Math.sin(a) };
      goals.push(goal);
      walkers.push(makePatroller(start, goal));
    }
    let nearest = Infinity;
    for (let t = 0; t < 25_000; t += 33) {
      const snap: Neighbor[] = walkers.map((w) => ({ at: w.at, ...(w.velocity ? { velocity: w.velocity } : {}) }));
      walkers = walkers.map((w, i) => patrolStep(w, 33, snap.filter((_, j) => j !== i)).patroller);
      for (let i = 0; i < walkers.length; i++) {
        expect(onFloor(walkers[i]!.at, openFloor)).toBe(true);
        for (let j = i + 1; j < walkers.length; j++) {
          nearest = Math.min(nearest, distM(walkers[i]!.at, walkers[j]!.at));
        }
      }
    }
    expect(nearest).toBeGreaterThanOrEqual(KEEP_APART_M);
    walkers.forEach((w, i) => expect(distM(w.at, space.to(goals[i]!))).toBeLessThan(0.05));
  });

  it('works in rooms in scene pixels as well as rooms in metres', () => {
    const sceneFloor = [
      { x: 100, y: 500 },
      { x: 900, y: 500 },
      { x: 900, y: 600 },
      { x: 100, y: 600 },
    ];
    let a = patroller({ x: 200, y: 550 }, { path: [{ x: 800, y: 550 }], pauseMs: 60_000 }, sceneFloor, [], SCENE_GAIT);
    let b = patroller({ x: 800, y: 550 }, { path: [{ x: 200, y: 550 }], pauseMs: 60_000 }, sceneFloor, [], SCENE_GAIT);
    a = { ...a, pauseLeft: 0 };
    b = { ...b, pauseLeft: 0 };
    let nearest = Infinity;
    for (let t = 0; t < 15_000; t += 33) {
      const nA: Neighbor = { at: a.at, ...(a.velocity ? { velocity: a.velocity } : {}) };
      const nB: Neighbor = { at: b.at, ...(b.velocity ? { velocity: b.velocity } : {}) };
      a = patrolStep(a, 33, [nB]).patroller;
      b = patrolStep(b, 33, [nA]).patroller;
      expect(onFloor(a.at, sceneFloor)).toBe(true);
      expect(onFloor(b.at, sceneFloor)).toBe(true);
      nearest = Math.min(nearest, distM(a.at, b.at));
    }
    expect(nearest).toBeGreaterThanOrEqual(KEEP_APART_M);
    expect(Math.hypot(a.at.x - 800, a.at.y - 550)).toBeLessThan(2);
    expect(Math.hypot(b.at.x - 200, b.at.y - 550)).toBeLessThan(2);
  });

  it('walker steering round a long floor dent with a neighbour does not yield even when moving away from the goal for > 1.5 s', () => {
    // Deep U-shaped dent: a 4.5 m horizontal wall cuts across y = -2.0..-3.0 from x = -3 to x = 1.5,
    // so walking from (-2.5, -1.2) to (-2.5, -3.8) must travel ~4 m east (away from the goal in
    // straight-line distance for > 3 s) before rounding the end and heading back west.
    const uDentFloor = [
      { x: -3, y: -0.2 },
      { x: 3, y: -0.2 },
      { x: 3, y: -4.8 },
      { x: -3, y: -4.8 },
      { x: -3, y: -3.0 },
      { x: 1.5, y: -3.0 },
      { x: 1.5, y: -2.0 },
      { x: -3, y: -2.0 },
    ].map((p) => space.to(p));
    let walker = makePatroller({ x: -2.5, y: -1.2 }, { x: -2.5, y: -3.8 }, uDentFloor);
    // Neighbour walking slowly in the upper corridor forces sustained steering while moving away from goal.
    let neighbour = makePatroller({ x: -1.2, y: -1.0 }, { x: 2.4, y: -1.0 }, uDentFloor);
    let everYielded = false;
    let everReplanned = false;
    let nearest = Infinity;
    let maxStraightDist = 0;
    const goalPt = space.to({ x: -2.5, y: -3.8 });
    const startStraightDist = distM(walker.at, goalPt);

    for (let t = 0; t < 25_000; t += 33) {
      const nW: Neighbor = { at: walker.at, ...(walker.velocity ? { velocity: walker.velocity } : {}) };
      const nN: Neighbor = { at: neighbour.at, ...(neighbour.velocity ? { velocity: neighbour.velocity } : {}) };
      walker = patrolStep(walker, 33, [nN]).patroller;
      neighbour = patrolStep(neighbour, 33, [nW]).patroller;
      if (walker.yielded) everYielded = true;
      if (walker.replanned) everReplanned = true;
      expect(onFloor(walker.at, uDentFloor)).toBe(true);
      nearest = Math.min(nearest, distM(walker.at, neighbour.at));
      maxStraightDist = Math.max(maxStraightDist, distM(walker.at, goalPt));
    }
    // Sanity check: the route genuinely bent well away from the goal in straight-line distance.
    expect(maxStraightDist).toBeGreaterThan(startStraightDist + 1.5);
    expect(everYielded).toBe(false);
    expect(everReplanned).toBe(false);
    expect(nearest).toBeGreaterThanOrEqual(KEEP_APART_M);
    expect(distM(walker.at, goalPt)).toBeLessThan(0.05);

    // Same invariant holds for a visitor using the shared checkSteerProgress helper.
    let vis = visitor(
      space.to({ x: -2.5, y: -3.8 }),
      space.to({ x: -2.5, y: -1.2 }),
      { from: { x: -2.5, y: -1.2 }, stayMs: 60_000, awayMs: 10 },
      0.9999,
      uDentFloor,
      [],
      gait,
    );
    vis = visitStep(vis, 20);
    expect(vis.phase).toBe('coming');
    let visYielded = false;
    const stillNeighbour = space.to({ x: 0, y: -1.2 });
    let visNearest = Infinity;
    for (let t = 0; t < 25_000 && vis.phase === 'coming'; t += 33) {
      vis = visitStep(vis, 33, [stillNeighbour]);
      if (vis.yielded) visYielded = true;
      expect(onFloor(vis.at, uDentFloor)).toBe(true);
      visNearest = Math.min(visNearest, distM(vis.at, stillNeighbour));
    }
    expect(visYielded).toBe(false);
    expect(visNearest).toBeGreaterThanOrEqual(KEEP_APART_M);
    expect(vis.phase).toBe('here');
  });
});

describe('player crossing a patroller loop (rules + domain)', () => {
  const content = metresRoomContent();

  it('bends the player route round a crossing patroller without cancelling the walk, staying >= 0.8 m apart and on the floor', () => {
    let state = { ...newGame(content), room: 'street', at: { x: -3, y: -2.5 } };
    state = apply(content, state, { type: 'walk', to: { x: 3, y: -2.5 } }).state;
    let npc = makePatroller({ x: 0, y: -0.5 }, { x: 0, y: -4.5 });
    let nearest = Infinity;
    let playerBent = 0;
    for (let t = 0; t < 15_000; t += 33) {
      const npcRoom: Neighbor = { at: space.from(npc.at), ...(npc.velocity ? { velocity: npc.velocity } : {}) };
      const playerWalk: Neighbor = { at: space.to(state.at), ...(state.walk?.velocity ? { velocity: state.walk.velocity } : {}) };
      if (state.walk) {
        state = apply(content, state, { type: 'tick', dtMs: 33, others: [npcRoom] }).state;
      }
      npc = patrolStep(npc, 33, [playerWalk]).patroller;
      expect(onFloor(space.to(state.at), openFloor)).toBe(true);
      expect(onFloor(npc.at, openFloor)).toBe(true);
      playerBent = Math.max(playerBent, Math.abs(state.at.y - -2.5));
      nearest = Math.min(nearest, distM(space.to(state.at), npc.at));
    }
    expect(state.walk).toBeNull();
    expect(Math.hypot(state.at.x - 3, state.at.y - -2.5)).toBeLessThan(0.05);
    expect(distM(npc.at, space.to({ x: 0, y: -4.5 }))).toBeLessThan(0.05);
    expect(playerBent).toBeGreaterThan(0.05);
    expect(nearest).toBeGreaterThanOrEqual(KEEP_APART_M);
  });

  it('keeps the player clear even when running across a patroller loop', () => {
    let state = { ...newGame(content), room: 'street', at: { x: -3, y: -2.5 } };
    state = apply(content, state, { type: 'walk', to: { x: 3, y: -2.5 }, run: true }).state;
    let npc = makePatroller({ x: -1, y: -0.5 }, { x: -1, y: -4.5 });
    let nearest = Infinity;
    for (let t = 0; t < 15_000; t += 33) {
      const npcRoom: Neighbor = { at: space.from(npc.at), ...(npc.velocity ? { velocity: npc.velocity } : {}) };
      const playerWalk: Neighbor = { at: space.to(state.at), ...(state.walk?.velocity ? { velocity: state.walk.velocity } : {}) };
      if (state.walk) {
        state = apply(content, state, { type: 'tick', dtMs: 33, others: [npcRoom] }).state;
      }
      npc = patrolStep(npc, 33, [playerWalk]).patroller;
      expect(onFloor(space.to(state.at), openFloor)).toBe(true);
      nearest = Math.min(nearest, distM(space.to(state.at), npc.at));
    }
    expect(state.walk).toBeNull();
    expect(Math.hypot(state.at.x - 3, state.at.y - -2.5)).toBeLessThan(0.05);
    expect(nearest).toBeGreaterThanOrEqual(KEEP_APART_M);
  });

  it('keeps clear of both a static footprint and a moving patroller while walking to the clicked spot', () => {
    const withPost = metresRoomContent((room) => {
      room.hotspots.push({
        id: 'bartender',
        name: 'Bartender',
        verb: 'Look at',
        target: { entity: 'bartender', at: { x: -1, z: -2.5 } },
        walkTo: { x: -1, z: -1.8 },
        interactions: [{ verb: 'look', effects: [{ say: 'Hello.' }] }],
      });
    });
    const post = footprint(space.to({ x: -1, y: -2.5 }));
    let state = { ...newGame(withPost), room: 'street', at: { x: -3, y: -2.5 } };
    state = apply(withPost, state, { type: 'walk', to: { x: 3, y: -2.5 } }).state;
    let npc = makePatroller({ x: 1, y: -0.5 }, { x: 1, y: -4.5 }, openFloor, [post]);
    let nearest = Infinity;
    for (let t = 0; t < 15_000; t += 33) {
      const npcRoom: Neighbor = { at: space.from(npc.at), ...(npc.velocity ? { velocity: npc.velocity } : {}) };
      const playerWalk: Neighbor = { at: space.to(state.at), ...(state.walk?.velocity ? { velocity: state.walk.velocity } : {}) };
      if (state.walk) {
        state = apply(withPost, state, { type: 'tick', dtMs: 33, others: [npcRoom] }).state;
      }
      npc = patrolStep(npc, 33, [playerWalk]).patroller;
      expect(onFloor(space.to(state.at), openFloor)).toBe(true);
      expect(insideObstacle(space.to(state.at), post)).toBe(false);
      expect(insideObstacle(npc.at, post)).toBe(false);
      nearest = Math.min(nearest, distM(space.to(state.at), npc.at));
    }
    expect(state.walk).toBeNull();
    expect(Math.hypot(state.at.x - 3, state.at.y - -2.5)).toBeLessThan(0.05);
    expect(nearest).toBeGreaterThanOrEqual(KEEP_APART_M);
  });

  it('never cancels the player walk when meeting a patroller head-on in a corridor, reaching the clicked spot', () => {
    const corridorRoom = metresRoomContent((room) => {
      room.walkable = [
        { x: -4, z: -1.9 },
        { x: 4, z: -1.9 },
        { x: 4, z: -3.1 },
        { x: -4, z: -3.1 },
      ];
      room.start = { x: -3, z: -2.5 };
      room.hotspots[0].walkTo = { x: 3, z: -2.5 };
    });
    const corridor = corridorRoom.rooms.street!.walkable.map((p) => space.to(p));
    let state = { ...newGame(corridorRoom), room: 'street', at: { x: -3, y: -2.5 } };
    state = apply(corridorRoom, state, { type: 'walk', to: { x: 3, y: -2.5 } }).state;
    let npc = makePatroller({ x: 3, y: -2.5 }, { x: -3, y: -2.5 }, corridor);
    let nearest = Infinity;
    for (let t = 0; t < 15_000; t += 33) {
      const npcRoom: Neighbor = { at: space.from(npc.at), ...(npc.velocity ? { velocity: npc.velocity } : {}) };
      const playerWalk: Neighbor = { at: space.to(state.at), ...(state.walk?.velocity ? { velocity: state.walk.velocity } : {}) };
      if (state.walk) {
        state = apply(corridorRoom, state, { type: 'tick', dtMs: 33, others: [npcRoom] }).state;
      }
      npc = patrolStep(npc, 33, [playerWalk]).patroller;
      expect(onFloor(space.to(state.at), corridor)).toBe(true);
      expect(onFloor(npc.at, corridor)).toBe(true);
      nearest = Math.min(nearest, distM(space.to(state.at), npc.at));
    }
    expect(state.walk).toBeNull();
    expect(Math.hypot(state.at.x - 3, state.at.y - -2.5)).toBeLessThan(0.05);
    expect(distM(npc.at, space.to({ x: -3, y: -2.5 }))).toBeLessThan(0.05);
    expect(nearest).toBeGreaterThanOrEqual(KEEP_APART_M);
  });

  it('player walk to a target beside a still character arrives in unobstructed time with no waiting', () => {
    const walkTime = (others: Neighbor[]) => {
      let state = { ...newGame(content), room: 'street', at: { x: -3, y: -2.5 } };
      state = apply(content, state, { type: 'walk', to: { x: 3, y: -2.5 } }).state;
      let elapsed = 0;
      let everWaited = false;
      let everYielded = false;
      for (let t = 0; t < 15_000 && state.walk; t += 33) {
        state = apply(content, state, { type: 'tick', dtMs: 33, others }).state;
        elapsed += 33;
        if ((state.walk?.waited ?? 0) > 0) everWaited = true;
        if (state.walk?.yielded) everYielded = true;
      }
      return { state, elapsed, everWaited, everYielded };
    };

    const baseline = walkTime([]);
    expect(baseline.state.walk).toBeNull();

    for (const stillAt of [
      { x: 2.7, y: -2.5 }, // 0.3 m in front of target
      { x: 3.3, y: -2.5 }, // 0.3 m beyond target
      { x: 2.1, y: -2.5 }, // 0.9 m in front of target
      { x: 3.9, y: -2.5 }, // 0.9 m beyond target
    ]) {
      const res = walkTime([{ at: stillAt, velocity: { x: 0, y: 0 } }]);
      expect(res.state.walk).toBeNull();
      expect(Math.hypot(res.state.at.x - 3, res.state.at.y - -2.5)).toBeLessThan(0.01);
      expect(res.everWaited).toBe(false);
      expect(res.everYielded).toBe(false);
      expect(res.elapsed).toBeLessThanOrEqual(baseline.elapsed + 100);
    }
  });

  it('refreshes walk.velocity after other characters leave and after the walk yields', () => {
    // 1. After other moving characters leave, walk.velocity reflects the real current heading, not the stale side-step.
    let state = { ...newGame(content), room: 'street', at: { x: -3, y: -2.5 } };
    state = apply(content, state, { type: 'walk', to: { x: 3, y: -2.5 } }).state;
    // Steer round an oncoming moving NPC so walk.velocity picks up a lateral y component.
    let npcX = 0.5;
    for (let t = 0; t < 3000 && state.walk; t += 33) {
      state = apply(content, state, {
        type: 'tick',
        dtMs: 33,
        others: [{ at: { x: npcX, y: -2.5 }, velocity: { x: -1.1, y: 0 } }],
      }).state;
      npcX -= 1.1 * 0.033;
      if (state.walk?.velocity && Math.abs(state.walk.velocity.y) > 0.2) break;
    }
    expect(Math.abs(state.walk?.velocity?.y ?? 0)).toBeGreaterThan(0.2);

    // Other character leaves and player clicks north: walk.velocity must immediately reflect heading north.
    state = apply(content, state, { type: 'walk', to: { x: state.at.x, y: -4.5 } }).state;
    const beforeLeave = state.at;
    state = apply(content, state, { type: 'tick', dtMs: 33 }).state;
    expect(state.walk?.velocity).toBeDefined();
    expect(state.walk!.velocity!.y).toBeCloseTo((state.at.y - beforeLeave.y) / 0.033, 3);
    expect(Math.abs(state.walk!.velocity!.x)).toBeLessThan(0.05);

    // 2. After yielding in an impassable narrow corridor, walk.velocity reflects real motion (not stuck at zero).
    const narrowRoom = metresRoomContent((room) => {
      room.walkable = [
        { x: -4, z: -2.2 },
        { x: 4, z: -2.2 },
        { x: 4, z: -2.8 },
        { x: -4, z: -2.8 },
      ];
      room.start = { x: -3, z: -2.5 };
      room.hotspots[0].walkTo = { x: 3, z: -2.5 };
    });
    let s = { ...newGame(narrowRoom), room: 'street', at: { x: -3, y: -2.5 } };
    s = apply(narrowRoom, s, { type: 'walk', to: { x: 3, y: -2.5 } }).state;
    for (let t = 0; t < 10_000 && s.walk && !s.walk.yielded; t += 33) {
      s = apply(narrowRoom, s, {
        type: 'tick',
        dtMs: 33,
        others: [{ at: { x: s.at.x + 0.5, y: -2.5 }, velocity: { x: -1.1, y: 0 } }],
      }).state;
    }
    expect(s.walk?.yielded).toBe(true);
    const beforeYieldTick = s.at;
    s = apply(narrowRoom, s, {
      type: 'tick',
      dtMs: 33,
      others: [{ at: { x: s.at.x + 0.5, y: -2.5 }, velocity: { x: -1.1, y: 0 } }],
    }).state;
    expect(s.walk?.velocity).toBeDefined();
    expect(s.walk!.velocity!.x).toBeGreaterThan(0.1);
    expect(s.walk!.velocity!.x).toBeCloseTo((s.at.x - beforeYieldTick.x) / 0.033, 3);
  });
});

describe('player avoids patroller (app integration)', () => {
  let container: HTMLElement;

  afterEach(() => {
    container?.remove();
    vi.useRealTimers();
    vi.restoreAllMocks();
  });

  it('feeds live patroller positions and velocities into player ticks so Paws bends round a crossing patroller', async () => {
    vi.useFakeTimers();
    const content = metresRoomContent((room) => {
      room.hotspots.push({
        id: 'busker',
        name: 'Busker',
        verb: 'Talk to',
        target: {
          entity: 'busker',
          at: { x: 0, z: -0.5 },
          patrol: { path: [{ x: 0, z: -4.5 }], pauseMs: 0 },
        },
        walkTo: { x: 0, z: -1 },
        interactions: [{ verb: 'talk', effects: [{ talk: 'busker' }] }],
      });
    });
    container = document.createElement('div');
    document.body.append(container);
    const renderer = new FakeRenderer();
    const session = new GameSession(content, { ...newGame(content), room: 'street', at: { x: -3, y: -2.5 } }, { save: async () => {} });
    await playGame(container, session, renderer, { turn: () => new Promise(() => {}) });
    session.dispatch({ type: 'walk', to: { x: 3, y: -2.5 } });

    let nearest = Infinity;
    let bent = 0;
    for (let t = 0; t < 15_000; t += 33) {
      renderer.step(33);
      await vi.advanceTimersByTimeAsync(0);
      const busker = session.locate('busker');
      if (busker) nearest = Math.min(nearest, Math.hypot(session.state.at.x - busker.x, session.state.at.y - busker.y));
      bent = Math.max(bent, Math.abs(session.state.at.y - -2.5));
      if (!session.state.walk && t > 6000) break;
    }
    expect(session.state.walk).toBeNull();
    expect(Math.hypot(session.state.at.x - 3, session.state.at.y - -2.5)).toBeLessThan(0.05);
    expect(bent).toBeGreaterThan(0.05);
    expect(nearest).toBeGreaterThanOrEqual(KEEP_APART_M);
  });

  it('does not stall or wait when walking to a target beside a paused patrolling character', async () => {
    vi.useFakeTimers();
    const runWalk = async (withPausedBusker: boolean) => {
      const content = metresRoomContent((room) => {
        if (withPausedBusker) {
          room.hotspots.push({
            id: 'busker',
            name: 'Busker',
            verb: 'Talk to',
            target: {
              entity: 'busker',
              at: { x: 2.7, z: -2.5 }, // 0.3 m from the player's target (3, -2.5)
              patrol: { path: [{ x: 2.7, z: -4.5 }], pauseMs: 60_000 },
            },
            walkTo: { x: 2.0, z: -2.5 },
            interactions: [{ verb: 'talk', effects: [{ talk: 'busker' }] }],
          });
        }
      });
      container?.remove();
      container = document.createElement('div');
      document.body.append(container);
      const renderer = new FakeRenderer();
      const session = new GameSession(content, { ...newGame(content), room: 'street', at: { x: -3, y: -2.5 } }, { save: async () => {} });
      await playGame(container, session, renderer, { turn: () => new Promise(() => {}) });
      session.dispatch({ type: 'walk', to: { x: 3, y: -2.5 } });

      let elapsed = 0;
      let everWaited = false;
      for (let t = 0; t < 15_000 && session.state.walk; t += 33) {
        renderer.step(33);
        await vi.advanceTimersByTimeAsync(0);
        elapsed += 33;
        if ((session.state.walk?.waited ?? 0) > 0) everWaited = true;
      }
      return { session, elapsed, everWaited };
    };

    const unobstructed = await runWalk(false);
    const besideStill = await runWalk(true);
    expect(besideStill.session.state.walk).toBeNull();
    expect(Math.hypot(besideStill.session.state.at.x - 3, besideStill.session.state.at.y - -2.5)).toBeLessThan(0.05);
    expect(besideStill.everWaited).toBe(false);
    expect(besideStill.elapsed).toBeLessThanOrEqual(unobstructed.elapsed + 100);
  });

  it('walkers() omits paused, hovered, and lingering rounds characters and includes them once walking', () => {
    const content = metresRoomContent((room) => {
      room.hotspots.push({
        id: 'busker',
        name: 'Busker',
        verb: 'Talk to',
        target: {
          entity: 'busker',
          at: { x: 0, z: -0.5 },
          patrol: { path: [{ x: 0, z: -4.5 }], pauseMs: 1000 },
        },
        walkTo: { x: 0, z: -1 },
        interactions: [{ verb: 'talk', effects: [{ talk: 'busker' }] }],
      });
    });
    const renderer = new FakeRenderer();
    const session = new GameSession(content, { ...newGame(content), room: 'street', at: { x: -3, y: -2.5 } }, { save: async () => {} });
    const rounds = patrols(session, renderer);
    rounds.shown();

    // Paused at stop -> omitted.
    rounds.frame(500);
    expect(rounds.walkers()).toEqual([]);

    // Walking -> included with non-zero velocity.
    rounds.frame(600);
    expect(rounds.walkers()).toHaveLength(1);
    expect(Math.hypot(rounds.walkers()[0]!.velocity!.x, rounds.walkers()[0]!.velocity!.y)).toBeGreaterThan(0.05);

    // Held by hover -> omitted.
    rounds.hovered('busker');
    rounds.frame(33);
    expect(rounds.walkers()).toEqual([]);

    // Unhovered, still lingering -> omitted until LINGER_MS passes.
    rounds.hovered(null);
    rounds.frame(LINGER_MS - 100);
    expect(rounds.walkers()).toEqual([]);

    // Past linger -> walking again -> included.
    rounds.frame(200);
    expect(rounds.walkers()).toHaveLength(1);
  });

  it('walking to the bartender in the real pub arrives promptly even when Russell Caw wakes up mid-walk', () => {
    // Russell Caw alone, so any pause is his doing: walks that meet Dolly Partridge on her serving
    // rounds are the next test's.
    const loaded = loadContent();
    const pubAll = loaded.rooms.pub!;
    const pub = { ...pubAll, hotspots: pubAll.hotspots.filter((h) => h.id !== 'dolly-partridge') };
    const content = { ...loaded, rooms: { ...loaded.rooms, pub } };
    // The pub's other visitors come and go at random times: seed them, so every run is the same.
    const seeded = () => {
      let s = 2654435761;
      return () => {
        s = (Math.imul(s, 1664525) + 1013904223) >>> 0;
        return s / 2 ** 32;
      };
    };
    const runPubWalk = (delayMs: number, dt = 33) => {
      const state = {
        ...newGame(content),
        room: 'pub',
        act: '1',
        at: { ...pub.start },
        flags: { 'talked-third-crow': true },
      };
      const renderer = new FakeRenderer();
      const session = new GameSession(content, state, { save: async () => {} });
      const rounds = patrols(session, renderer, seeded());
      session.locate = (h) => rounds.where(h);
      rounds.shown();

      // `delayMs` counts from when Russell Caw is back home and stands for his pause: walked in on,
      // characters on rounds set off within moments (#723), so his first pause is not a whole one.
      const home = pub.hotspots.find((h) => h.id === 'third-crow')!.target as { at: { x: number; y: number } };
      const away = (limit: number) => {
        const p = rounds.where('third-crow');
        return p !== null && Math.hypot(p.x - home.at.x, p.y - home.at.y) > limit;
      };
      for (let t = 0; t < 60_000 && !away(0.5); t += dt) rounds.frame(dt);
      for (let t = 0; t < 60_000 && away(0.01); t += dt) rounds.frame(dt);
      for (let t = 0; t < delayMs; t += dt) rounds.frame(dt);
      session.dispatch({ type: 'activate', hotspot: 'bartender' });

      let walkMs = 0;
      let maxWaited = 0;
      for (let t = 0; t < 10_000 && session.state.walk; t += dt) {
        const others = rounds.walkers(session.state.walk.then?.hotspot);
        session.dispatch({ type: 'tick', dtMs: dt, ...(others.length > 0 ? { others } : {}) });
        rounds.frame(dt);
        walkMs += dt;
        if (session.state.walk?.waited) maxWaited = Math.max(maxWaited, session.state.walk.waited);
      }
      return { session, walkMs, maxWaited };
    };

    const unobstructed = runPubWalk(0);
    expect(unobstructed.session.state.talking).toBe('bartender');

    // Critical window (1200..2600 ms): Russell Caw's 4.2 s pause ends right as Paws passes near
    // (1.92, -1.78) on the way to the bartender at (2.7, -1.85). Paws must arrive promptly without
    // recoiling or stalling in a multi-second waltz.
    for (const delayMs of [1200, 1300, 1400, 1500, 1600, 1700, 1800, 1900, 2000, 2200, 2400, 2600]) {
      const res = runPubWalk(delayMs);
      expect(res.session.state.walk).toBeNull();
      expect(res.session.state.talking).toBe('bartender');
      expect(res.walkMs, `after ${delayMs} ms`).toBeLessThanOrEqual(unobstructed.walkMs + 700);
      // At most a single frame's pause to let him by.
      expect(res.maxWaited, `after ${delayMs} ms`).toBeLessThanOrEqual(33);
    }

    // Also holds across the rest of Russell Caw's patrol loop.
    for (const delayMs of [4500, 7000, 9250, 12_000, 18_000]) {
      const res = runPubWalk(delayMs);
      expect(res.session.state.walk).toBeNull();
      expect(res.session.state.talking).toBe('bartender');
      expect(res.walkMs).toBeLessThanOrEqual(4500);
    }
    // Eighteen simulated walks through the whole pub: about 5 s of CPU on CI, over vitest's default timeout.
  }, 30_000);

  // Scenes spec, scenario "Meeting a character head-on along the bar" (#725). One seeded evening in
  // the real pub, Paws walking to the bar and back all the while, so the walks meet Dolly Partridge
  // at every phase of her rounds.
  it.each([303, 606])('meeting Dolly Partridge head-on along the bar, Paws is not held up (seed %i)', (seed) => {
    const content = loadContent();
    const pub = content.rooms.pub!;
    const state = { ...newGame(content), room: 'pub', act: '1', at: { ...pub.start }, flags: { 'talked-third-crow': true } };
    const session = new GameSession(content, state, { save: async () => {} });
    const random = mulberry32(seed);
    const rounds = patrols(session, new FakeRenderer(), random);
    session.locate = (h) => rounds.where(h);
    rounds.shown();

    const walkTimes: number[] = [];
    let maxWaited = 0;
    let metDolly = 0;
    for (let i = 0; i < 24; i++) {
      const pauseMs = 300 + random() * 1500;
      for (let t = 0; t < pauseMs; t += 100) rounds.frame(100);
      session.dispatch({ type: 'walk', to: i % 2 === 0 ? { x: 2.7, y: -1.85 } : { ...pub.start } });
      let walkMs = 0;
      let nearDolly = false;
      for (; walkMs < 10_000 && session.state.walk; walkMs += 33) {
        session.dispatch({ type: 'tick', dtMs: 33, others: rounds.walkers() });
        rounds.frame(33);
        const dolly = rounds.where('dolly-partridge');
        if (dolly && distM(space.to(dolly), space.to(session.state.at)) < 1.5) nearDolly = true;
        maxWaited = Math.max(maxWaited, session.state.walk?.waited ?? 0);
      }
      if (nearDolly) metDolly++;
      walkTimes.push(walkMs);
    }

    expect(metDolly).toBeGreaterThanOrEqual(6);
    expect(Math.max(...walkTimes)).toBeLessThanOrEqual(Math.min(...walkTimes) + 700);
    expect(maxWaited).toBeLessThan(600);
  }, 30_000);

  it('a paused patroller waits briefly at its stop when a moving walker is passing by, then sets off once clear', () => {
    const start = patroller(space.to({ x: 1.9, y: -1.8 }), { path: [space.to({ x: 1.2, y: -0.6 })], pauseMs: 100 }, openFloor, [], gait);
    const ready = patrolStep(start, 100).patroller;
    expect(ready.pauseLeft).toBe(0);

    // Moving walker 0.4 m away: patroller holds still rather than stepping out into overlap.
    const passer: Neighbor = { at: space.to({ x: 1.5, y: -1.6 }), velocity: { x: 1.5, y: -0.3 } };
    expect(someonePassing(ready.at, [passer], space)).toBe(true);
    const held = patrolStep(ready, 33, [passer]);
    expect(held.walking).toBe(false);
    expect(held.waiting).toBe(true);
    expect(held.patroller.at).toEqual(ready.at);

    // Stationary walker at the same distance does not hold the patroller back.
    const still: Neighbor = { at: space.to({ x: 1.5, y: -1.6 }), velocity: { x: 0, y: 0 } };
    expect(someonePassing(ready.at, [still], space)).toBe(false);

    // Once the passer has moved past and stopped at the bartender, the patroller walks off cleanly.
    const gone: Neighbor = { at: space.to({ x: 2.7, y: -1.85 }), velocity: { x: 0, y: 0 } };
    const resumed = patrolStep(held.patroller, 100, [gone]);
    expect(resumed.walking).toBe(true);
    expect(resumed.waiting).toBeUndefined();
    expect(distM(resumed.patroller.at, ready.at)).toBeGreaterThan(0.01);
  });
});
