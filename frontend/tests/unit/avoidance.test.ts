import { afterEach, describe, expect, it, vi } from 'vitest';
import { playGame } from '../../src/app/game';
import { GameSession } from '../../src/app/session';
import { loadContent } from '../../src/content';
import {
  type FloorPoint,
  footprint,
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
  steerStep,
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
});
