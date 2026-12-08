import { Group, Mesh, Object3D, PerspectiveCamera, PlaneGeometry } from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { playGame } from '../../src/app/game';
import { LINGER_MS, patrols } from '../../src/app/patrol';
import { GameSession } from '../../src/app/session';
import { validateAssets } from '../../src/assets/validate';
import { type ContentFiles, loadContent, SUPPORTED_SCHEMA, validateContent } from '../../src/content';
import {
  claimGroupSeats,
  claimSeat,
  createGroupChat,
  createQueueWalker,
  DEFAULT_QUEUE_SPACING_M,
  emptyQueues,
  emptySeatClaims,
  errandSeed,
  type FloorPoint,
  halfTurnYaw,
  isVisitingHotspot,
  joinQueue,
  KEEP_APART_M,
  leaveQueue,
  newGame,
  nextHeldState,
  NPC_PACE,
  type PatrolEntry,
  patroller,
  patrolStep,
  queueDefOf,
  queueIndex,
  queueSlotPoint,
  releaseSeats,
  resolvePatrolPath,
  setQueuePaused,
  stepGroupChat,
  stepQueueWalker,
  unblockQueues,
  visitGroupLeader,
  visitGroupMembers,
  walkSpace,
} from '../../src/domain';
import type { SceneView } from '../../src/presentation/renderer';
import type { Models } from '../../src/presentation/three3d/models';
import { Room } from '../../src/presentation/three3d/room';
import { CHARACTER, glb, type Model, scene } from '../fixtures/models/glb';
import { FakeRenderer } from './fakes/renderer';

// Scenes spec, "Errands, queues and groups" (#583, schema 1.60):
// - One-shot errands (`patrol.once: true`) with seeded `{ pick, from }` pools and `heldState`
//   progression (`empty` -> `some` -> `full`), walking once per visit then leaving.
// - Single-occupancy queues (`queue: true | QueueConfig`), spaced by >= `KEEP_APART_M`, facing the
//   front, cashier responder (`take`), and queue unblocking when talking to someone ahead.
// - Group visits (`visit.with`) that arrive and leave together, claim adjacent seats (`seatGroups`
//   or explicit seats), face each other (or half-turn when leaning at the bar), play idle chatter
//   (`chat`, talk gestures, `laugh`) without AI calls, and hold together when one member is talked to.

const METRE_SPACE = walkSpace('metres');
const METRE_GAIT = { space: METRE_SPACE, pace: NPC_PACE, ease: true };
const TEST_FLOOR: FloorPoint[] = [
  { x: -4, y: -3 },
  { x: 4, y: -3 },
  { x: 4, y: 1 },
  { x: -4, y: 1 },
].map((p) => METRE_SPACE.to(p));

describe('schema 1.60 version', () => {
  it('bumps SUPPORTED_SCHEMA for errands, queues and groups', () => {
    expect(SUPPORTED_SCHEMA.major).toBe(1);
    expect(SUPPORTED_SCHEMA.minor).toBeGreaterThanOrEqual(60);
  });
});

describe('errands (domain)', () => {
  it('seeds deterministically without Math.random and varies across visits/characters', () => {
    const a1 = errandSeed(42, 'shopper-1', 0, 1000);
    const a2 = errandSeed(42, 'shopper-1', 0, 1000);
    const b = errandSeed(42, 'shopper-1', 1, 5000);
    const c = errandSeed(42, 'shopper-2', 0, 1000);
    expect(a1).toBe(a2);
    expect(a1).not.toBe(b);
    expect(a1).not.toBe(c);
  });

  it('expands { pick, from } stop pools deterministically without duplicates and applies heldStates', () => {
    const pool: PatrolEntry[] = [
      { at: { x: -3, y: 0 }, hold: { object: 'basket' as never, state: 'empty' } },
      {
        pick: 2,
        from: [
          { at: { x: -2, y: -2 }, clip: 'pickup' },
          { at: { x: -1, y: -2 }, clip: 'pickup' },
          { at: { x: 0, y: -2 }, clip: 'pickup' },
          { at: { x: 1, y: -2 }, clip: 'pickup' },
          { at: { x: 2, y: -2 }, clip: 'pickup' },
        ],
        heldStates: ['some', 'full'],
      },
      { at: { x: -2.5, y: -1 }, queue: true, clip: 'give', putAway: true },
    ];
    const seed = errandSeed(7, 'alice', 0, 1200);
    const first = resolvePatrolPath(pool, seed);
    const repeat = resolvePatrolPath(pool, seed);
    expect(first).toEqual(repeat);
    expect(first).toHaveLength(4);
    // Two distinct shelf stops picked from the 5 candidates, with heldStates applied in order.
    expect(first[1]!.at).not.toEqual(first[2]!.at);
    expect(first[1]!.heldState).toBe('some');
    expect(first[2]!.heldState).toBe('full');

    // Across multiple visits/seeds, different shelf subsets are picked.
    const combos = new Set<string>();
    for (let v = 0; v < 12; v++) {
      const picked = resolvePatrolPath(pool, errandSeed(7, 'alice', v, v * 1000));
      combos.add(`${picked[1]!.at.x},${picked[2]!.at.x}`);
    }
    expect(combos.size).toBeGreaterThan(2);
  });

  it('steps heldState: next through ordered model states and clamps at the final state', () => {
    const states = ['empty', 'some', 'full'];
    expect(nextHeldState('empty', states)).toBe('some');
    expect(nextHeldState('some', states)).toBe('full');
    expect(nextHeldState('full', states)).toBe('full');
    expect(nextHeldState(undefined, states)).toBe('some');
    expect(nextHeldState('empty', null)).toBeNull();
  });

  it('walks a once: true errand through every stop once with per-stop pauses and ends done without looping', () => {
    const start = METRE_SPACE.to({ x: -3, y: 0 });
    const stop1 = METRE_SPACE.to({ x: -1, y: 0 });
    const stop2 = METRE_SPACE.to({ x: 1, y: 0 });
    let p = patroller(
      start,
      {
        once: true,
        pauseMs: 500,
        path: [
          { at: stop1, pauseMs: 200 },
          { at: stop2, pauseMs: 300 },
        ],
      },
      TEST_FLOOR,
      [],
      METRE_GAIT,
    );
    const reached: number[] = [];
    let done = false;
    for (let i = 0; i < 200; i++) {
      const step = patrolStep(p, 100);
      p = step.patroller;
      reached.push(...step.arrived);
      if (step.done) {
        done = true;
        break;
      }
    }
    expect(done).toBe(true);
    expect(reached).toEqual([1, 2]);
    // Stays done at stop 2, never loops back to start.
    const after = patrolStep(p, 5000);
    expect(after.done).toBe(true);
    expect(after.walking).toBe(false);
    expect(METRE_SPACE.from(after.patroller.at).x).toBeCloseTo(1, 2);
  });
});

describe('queues (domain)', () => {
  it('assigns FIFO queue slots spaced >= KEEP_APART_M behind the front and shifts on leave', () => {
    const front = METRE_SPACE.to({ x: -2, y: -2 });
    const def = queueDefOf(front, { x: -2, y: -2.8 }, true, METRE_SPACE, METRE_SPACE);
    expect(def.dirM.x).toBeCloseTo(0, 4);
    expect(def.dirM.y).toBeCloseTo(1, 4);
    expect(def.spacingM).toBeGreaterThanOrEqual(KEEP_APART_M);

    let q = emptyQueues();
    const j1 = joinQueue(q, def, 's1', 0);
    q = j1.queues;
    const j2 = joinQueue(q, def, 's2', 100);
    q = j2.queues;
    const j3 = joinQueue(q, def, 's3', 200);
    q = j3.queues;

    expect(j1.index).toBe(0);
    expect(j2.index).toBe(1);
    expect(j3.index).toBe(2);

    const line = q[def.key]!;
    const p0 = METRE_SPACE.from(queueSlotPoint(line, 0, TEST_FLOOR, [], METRE_SPACE));
    const p1 = METRE_SPACE.from(queueSlotPoint(line, 1, TEST_FLOOR, [], METRE_SPACE));
    const p2 = METRE_SPACE.from(queueSlotPoint(line, 2, TEST_FLOOR, [], METRE_SPACE));
    expect(Math.hypot(p1.x - p0.x, p1.y - p0.y)).toBeGreaterThanOrEqual(KEEP_APART_M);
    expect(Math.hypot(p2.x - p1.x, p2.y - p1.y)).toBeGreaterThanOrEqual(KEEP_APART_M);
    expect(Math.hypot(p1.x - p0.x, p1.y - p0.y)).toBeCloseTo(DEFAULT_QUEUE_SPACING_M, 3);

    // Leaving front promotes s2 -> 0 and s3 -> 1.
    q = leaveQueue(q, 's1', def.key);
    expect(queueIndex(q, def.key, 's1')).toBe(-1);
    expect(queueIndex(q, def.key, 's2')).toBe(0);
    expect(queueIndex(q, def.key, 's3')).toBe(1);
  });

  it('bends queue slots inside the walkable floor when the straight line hits a wall', () => {
    const front = METRE_SPACE.to({ x: 0, y: 0.8 });
    // Line wants to extend toward +y (past y=1 wall).
    const def = queueDefOf(front, { x: 0, y: -1 }, true, METRE_SPACE, METRE_SPACE);
    const { queues } = joinQueue(emptyQueues(), def, 's1', 0);
    const line = queues[def.key]!;
    const s0 = METRE_SPACE.from(queueSlotPoint(line, 0, TEST_FLOOR, [], METRE_SPACE));
    const s1 = METRE_SPACE.from(queueSlotPoint(line, 1, TEST_FLOOR, [], METRE_SPACE));
    expect(s1.y).toBeLessThanOrEqual(1);
    expect(Math.hypot(s1.x - s0.x, s1.y - s0.y)).toBeGreaterThanOrEqual(KEEP_APART_M);
  });

  it('unblocks queued shoppers behind someone paused for talk after LINGER_MS', () => {
    const front = METRE_SPACE.to({ x: -2, y: -2 });
    const def = queueDefOf(front, undefined, true, METRE_SPACE, METRE_SPACE);
    let q = emptyQueues();
    q = joinQueue(q, def, 's1', 0).queues;
    q = joinQueue(q, def, 's2', 100).queues;

    q = setQueuePaused(q, def.key, 's1', true, 1000);
    // Before LINGER_MS: s1 stays at front.
    q = unblockQueues(q, 1000 + LINGER_MS - 100, LINGER_MS);
    expect(queueIndex(q, def.key, 's1')).toBe(0);

    // At LINGER_MS: s2 steps ahead of paused s1 so the till never deadlocks.
    q = unblockQueues(q, 1000 + LINGER_MS, LINGER_MS);
    expect(queueIndex(q, def.key, 's2')).toBe(0);
    expect(queueIndex(q, def.key, 's1')).toBe(1);
  });

  it('walks smoothly into a queue slot while keeping clear of the shopper ahead', () => {
    const front = METRE_SPACE.to({ x: -2, y: -2 });
    const def = queueDefOf(front, { x: -2, y: -2.8 }, true, METRE_SPACE, METRE_SPACE);
    const { queues } = joinQueue(emptyQueues(), def, 's1', 0);
    const slot1 = queueSlotPoint(queues[def.key]!, 1, TEST_FLOOR, [], METRE_SPACE);

    let w = createQueueWalker(METRE_SPACE.to({ x: 2, y: -1 }), slot1, TEST_FLOOR, [], METRE_GAIT);
    let minGap = Infinity;
    let arrived = false;
    for (let i = 0; i < 200; i++) {
      const step = stepQueueWalker(w, 50, [{ at: front }]);
      w = step.walker;
      const pM = METRE_SPACE.from(w.at);
      const fM = METRE_SPACE.from(front);
      minGap = Math.min(minGap, Math.hypot(pM.x - fM.x, pM.y - fM.y));
      if (step.arrived) {
        arrived = true;
        break;
      }
    }
    expect(arrived).toBe(true);
    expect(minGap).toBeGreaterThanOrEqual(KEEP_APART_M - 0.02);
  });
});

describe('groups and seats (domain)', () => {
  it('claims adjacent seats for a group from seatGroups without overlapping existing claims', () => {
    const seatGroups = [
      ['booth_1', 'booth_2', 'booth_3', 'booth_4'],
      ['bar-1', 'bar-2'],
    ];
    let claims = emptySeatClaims();
    // Solo patron claims booth_1.
    const solo = claimSeat(claims, ['booth_1'], 'solo', 1);
    claims = solo.claims;
    expect(solo.seat).toBe('booth_1');

    // Group of 3 must claim the remaining 3 contiguous seats: booth_2, booth_3, booth_4.
    const grp = claimGroupSeats(claims, ['a', 'b', 'c'], seatGroups, undefined, 2);
    claims = grp.claims;
    expect(grp.seats).toEqual({ a: 'booth_2', b: 'booth_3', c: 'booth_4' });

    // Releasing the group frees those seats again.
    claims = releaseSeats(claims, ['a', 'b', 'c']);
    expect(Object.keys(claims)).toEqual(['solo' === 'solo' ? 'booth_1' : '']);
  });

  it('computes a half-turn yaw for bar leaners between facing the bar and facing their neighbour', () => {
    const alice = METRE_SPACE.to({ x: -1, y: -1.5 });
    const bob = METRE_SPACE.to({ x: 0, y: -1.5 });
    // Bar is behind them at (-1, -2.5), so baseYaw = pi; Bob is at +x (pi/2). Halfway = 3*pi/4.
    const yawAlice = halfTurnYaw(alice, bob, { x: -1, y: -2.5 }, METRE_SPACE, METRE_SPACE);
    expect(yawAlice).toBeCloseTo((3 * Math.PI) / 4, 3);
    // For Bob facing the bar (pi) with Alice to his left (-pi/2): halfway is 5*pi/4 (or -3*pi/4).
    const yawBob = halfTurnYaw(bob, alice, { x: 0, y: -2.5 }, METRE_SPACE, METRE_SPACE);
    expect(Math.cos(yawBob - (5 * Math.PI) / 4)).toBeCloseTo(1, 3);
  });

  it('drives deterministic idle chatter with facing, chat, talk gestures, and laughs without AI calls', () => {
    let chat = createGroupChat(['alice', 'bob', 'carol'], 12345);
    const clips: string[] = [];
    const gestures: string[] = [];
    const faced = new Set<string>();
    for (let i = 0; i < 40; i++) {
      const step = stepGroupChat(chat, 1000);
      chat = step.chat;
      for (const a of step.actions) {
        if (a.type === 'face') faced.add(`${a.hotspot}->${a.toward}`);
        if (a.type === 'clip') clips.push(a.clip);
        if (a.type === 'gesture') gestures.push(a.clip);
      }
    }
    expect(clips).toContain('chat');
    expect(clips).toContain('laugh');
    expect(gestures.length).toBeGreaterThan(0);
    // Members face each other (never themselves).
    expect(faced.size).toBeGreaterThanOrEqual(3);
    for (const pair of faced) {
      const [from, to] = pair.split('->');
      expect(from).not.toBe(to);
    }
  });
});

// ---------------------------------------------------------------------------
// Content & asset validation tests (schema 1.60)
// ---------------------------------------------------------------------------

function makeTestFiles(roomOverride: Record<string, unknown> = {}): ContentFiles {
  return {
    'content/worlds.json': { worlds: [{ id: 'town', name: 'Town', start: 'shop' }] },
    'content/items.json': { start: [], items: {} },
    'content/characters.json': {
      protagonist: { model: 'character/protagonist' },
      characters: [
        { id: 'cashier', name: 'Cluck Berry', model: 'character/cashier' },
        { id: 'shopper-1', name: 'Tina', model: 'character/shopper-1' },
        { id: 'shopper-2', name: 'Milo', model: 'character/shopper-2' },
        { id: 'alice', name: 'Alice', model: 'character/alice' },
        { id: 'bob', name: 'Bob', model: 'character/bob' },
        { id: 'carol', name: 'Carol', model: 'character/carol' },
      ],
    },
    'content/objects.json': {
      objects: [{ id: 'basket', name: 'Basket', model: 'object/basket' }],
    },
    'content/stats.json': { stats: [{ id: 'followers', name: 'Followers', start: 0 }] },
    'content/acts.json': {
      acts: [{ id: 'act-1', name: 'Act 1', goals: [{ id: 'g1', name: 'Start' }] }],
    },
    'content/rooms/shop.json': {
      world: 'town',
      model: 'scene/shop',
      label: 'SHOP',
      place: { verb: 'Look at', name: 'the shop' },
      hint: 'Shop around.',
      start: { x: 0, z: -0.2 },
      walkable: [
        { x: -4, z: -3 },
        { x: 4, z: -3 },
        { x: 4, z: -0.1 },
        { x: -4, z: -0.1 },
      ],
      seatGroups: [['booth_1', 'booth_2', 'booth_3']],
      hotspots: [
        {
          id: 'door',
          name: 'Door',
          verb: 'Leave',
          door: true,
          target: { node: 'door' },
          walkTo: { x: 3.4, z: -0.3 },
          interactions: [{ verb: 'look', effects: [{ say: 'The door.' }] }],
        },
        {
          id: 'cashier',
          name: 'Cluck Berry',
          verb: 'Talk to',
          target: { entity: 'cashier', at: { x: -2.2, z: -2.6 }, seat: 'till-stool' },
          walkTo: { x: -2.2, z: -1.6 },
          interactions: [{ verb: 'talk', effects: [{ say: 'Welcome!' }] }],
        },
        {
          id: 'shopper-1',
          name: 'Tina',
          verb: 'Talk to',
          target: {
            entity: 'shopper-1',
            at: { x: 3.0, z: -0.3 },
            visit: { via: 'door', stayMs: 60000, awayMs: 500 },
            patrol: {
              once: true,
              pauseMs: 400,
              path: [
                { at: { x: 2.6, z: -0.4 }, hold: { object: 'basket', state: 'empty' }, clip: 'pickup', pauseMs: 200 },
                {
                  pick: 2,
                  from: [
                    { at: { x: 1.5, z: -2.2 }, clip: 'pickup', faces: { x: 1.5, z: -2.9 } },
                    { at: { x: 0.2, z: -2.2 }, clip: 'pickup', faces: { x: 0.2, z: -2.9 } },
                    { at: { x: -0.9, z: -2.2 }, clip: 'pickup', faces: { x: -0.9, z: -2.9 } },
                  ],
                  heldStates: ['some', 'full'],
                },
                {
                  at: { x: -2.2, z: -1.8 },
                  faces: { x: -2.2, z: -2.6 },
                  queue: { id: 'till', cashier: 'cashier', cashierClip: 'take' },
                  clip: 'give',
                  putDown: { object: 'basket', at: 'till' },
                  pauseMs: 600,
                },
              ],
            },
          },
          walkTo: { x: 2.8, z: -0.3 },
          interactions: [{ verb: 'talk', effects: [{ say: 'Just grabbing milk.' }] }],
        },
      ],
      ...roomOverride,
    },
  };
}

function makeModelBundle(
  extraSceneNodes: string[] = [],
  basketStates: string[] = ['state_empty', 'state_some', 'state_full'],
) {
  const registry = {
    models: [
      { id: 'scene/shop', kind: 'scene', model3d: { file: 'models/scenes/shop.glb', placeholder: true } },
      { id: 'character/protagonist', kind: 'character', model3d: { file: 'models/characters/protagonist.glb', placeholder: true } },
      { id: 'character/cashier', kind: 'character', model3d: { file: 'models/characters/cashier.glb', placeholder: true } },
      { id: 'character/shopper-1', kind: 'character', model3d: { file: 'models/characters/shopper-1.glb', placeholder: true } },
      { id: 'character/shopper-2', kind: 'character', model3d: { file: 'models/characters/shopper-2.glb', placeholder: true } },
      { id: 'character/alice', kind: 'character', model3d: { file: 'models/characters/alice.glb', placeholder: true } },
      { id: 'character/bob', kind: 'character', model3d: { file: 'models/characters/bob.glb', placeholder: true } },
      { id: 'character/carol', kind: 'character', model3d: { file: 'models/characters/carol.glb', placeholder: true } },
      { id: 'object/basket', kind: 'object', model3d: { file: 'models/objects/basket.glb', placeholder: true } },
    ],
  };
  const shopScene: Model = {
    ...scene(),
    empties: [
      { name: 'leaf_door', at: [3.2, 0, -0.3], parent: 'hit_door' },
      { name: 'spawn_door', at: [3.8, 0, -0.3] },
      { name: 'place_till', at: [-2.2, 0.8, -2.3] },
      { name: 'seat_till-stool', at: [-2.2, 0.6, -2.6] },
      { name: 'seat_booth_1', at: [-3.0, 0.45, -0.5] },
      { name: 'seat_booth_2', at: [-2.2, 0.45, -0.5] },
      { name: 'seat_booth_3', at: [-1.4, 0.45, -0.5] },
      ...extraSceneNodes.map((name) => ({ name, at: [0, 0.5, -1] as [number, number, number] })),
    ],
  };
  const basketModel: Model = {
    boxes: basketStates.map((name) => ({
      name,
      from: [-0.15, 0, -0.12] as [number, number, number],
      size: [0.3, 0.2, 0.24] as [number, number, number],
      color: '#4F7A4A',
      material: 'coop-green',
    })),
    empties: [{ name: 'anchor_grip', at: [0, 0.2, 0] }],
  };
  const files: Record<string, Uint8Array> = {
    'models/scenes/shop.glb': glb(shopScene),
    'models/characters/protagonist.glb': glb(CHARACTER),
    'models/characters/cashier.glb': glb(CHARACTER),
    'models/characters/shopper-1.glb': glb(CHARACTER),
    'models/characters/shopper-2.glb': glb(CHARACTER),
    'models/characters/alice.glb': glb(CHARACTER),
    'models/characters/bob.glb': glb(CHARACTER),
    'models/characters/carol.glb': glb(CHARACTER),
    'models/objects/basket.glb': glb(basketModel),
  };
  return { registry, files };
}

describe('validation (content & assets, schema 1.60)', () => {
  it('accepts valid errands, stop pools, heldState, queues, seatGroups, and visit.with groups', () => {
    const files = makeTestFiles({
      hotspots: [
        ...(makeTestFiles()['content/rooms/shop.json'] as { hotspots: unknown[] }).hotspots,
        {
          id: 'alice',
          name: 'Alice',
          verb: 'Talk to',
          target: {
            entity: 'alice',
            at: { x: -3.0, z: -0.5 },
            visit: { via: 'door', stayMs: 10000, awayMs: 5000, with: ['bob', 'carol'] },
          },
          walkTo: { x: -3.0, z: -0.2 },
          interactions: [{ verb: 'talk', effects: [{ say: 'Hi!' }] }],
        },
        {
          id: 'bob',
          name: 'Bob',
          verb: 'Talk to',
          target: { entity: 'bob', at: { x: -2.2, z: -0.5 } },
          walkTo: { x: -2.2, z: -0.2 },
          interactions: [{ verb: 'talk', effects: [{ say: 'Hey!' }] }],
        },
        {
          id: 'carol',
          name: 'Carol',
          verb: 'Talk to',
          target: { entity: 'carol', at: { x: -1.4, z: -0.5 } },
          walkTo: { x: -1.4, z: -0.2 },
          interactions: [{ verb: 'talk', effects: [{ say: 'Cheers!' }] }],
        },
      ],
    });
    expect(validateContent(files)).toEqual([]);
    const content = loadContent(files);
    const { registry, files: models } = makeModelBundle();
    expect(validateAssets(registry, content, models)).toEqual([]);

    const room = content.rooms['shop']!;
    expect(visitGroupMembers(room, 'alice')).toEqual(['alice', 'bob', 'carol']);
    expect(visitGroupLeader(room, room.hotspots.find((h) => h.id === 'bob')!)?.id).toBe('alice');
    expect(isVisitingHotspot(room, room.hotspots.find((h) => h.id === 'carol')!)).toBe(true);
  });

  it('rejects invalid pool pick counts, conflicting heldState/queue/seat fields, and invalid visit.with', () => {
    const base = makeTestFiles();
    const room = base['content/rooms/shop.json'] as Record<string, unknown>;
    room.hotspots = [
      {
        id: 'door',
        name: 'Door',
        verb: 'Leave',
        door: true,
        target: { node: 'door' },
        walkTo: { x: 3.4, z: 0.2 },
        interactions: [{ verb: 'look', effects: [{ say: 'Door.' }] }],
      },
      {
        id: 'bad-errand',
        name: 'Tina',
        verb: 'Talk to',
        target: {
          entity: 'shopper-1',
          at: { x: 0, z: 0 },
          visit: { via: 'door', with: ['shopper-1', 'bob'] }, // self + unplaced bob
          patrol: {
            once: false,
            path: [
              { pick: 3, from: [{ x: 0, z: 0 }, { x: 1, z: 0 }] }, // pick > from.length
              { at: { x: 0, z: 0 }, putAway: true, heldState: 'full', queue: { cashierClip: 'take' }, seat: 'booth_1' },
            ],
          },
        },
        walkTo: { x: 0, z: 0 },
        interactions: [{ verb: 'talk', effects: [{ say: 'Hi.' }] }],
      },
    ];
    const issues = validateContent(base);
    const fields = issues.map((i) => i.field);
    expect(fields.some((f) => f.includes('visit.with[0]'))).toBe(true);
    expect(fields.some((f) => f.includes('visit.with[1]'))).toBe(true);
    expect(fields.some((f) => f.includes('patrol.once'))).toBe(true);
    expect(fields.some((f) => f.includes('patrol.path[0].pick'))).toBe(true);
    expect(fields.some((f) => f.includes('heldState'))).toBe(true);
    expect(fields.some((f) => f.includes('queue'))).toBe(true);
  });

  it('validates seats in seatGroups, heldStates on held object GLB, and pool floor points in assets', () => {
    const files = makeTestFiles({
      seatGroups: [['booth_1', 'missing-seat']],
    });
    const room = files['content/rooms/shop.json'] as {
      hotspots: Array<{ id: string; target: { patrol?: { path: Array<Record<string, unknown>> } } }>;
    };
    const shopper = room.hotspots.find((h) => h.id === 'shopper-1')!;
    shopper.target.patrol!.path[1]!.heldStates = ['some', 'bogus-state'];

    expect(validateContent(files)).toEqual([]);
    const content = loadContent(files);
    const { registry, files: models } = makeModelBundle();
    const assetIssues = validateAssets(registry, content, models);
    expect(assetIssues.some((i) => i.field.includes('seatGroups[0][1]'))).toBe(true);
    expect(assetIssues.some((i) => i.field.includes('heldStates[1]'))).toBe(true);
  });
});

// ---------------------------------------------------------------------------
// App tests with FakeRenderer (Issue #583 Acceptance Criteria)
// ---------------------------------------------------------------------------

const NOOP_STORE = { save: async () => {} };

describe('errands, queues, and groups (app with FakeRenderer)', () => {
  afterEach(() => {
    document.body.innerHTML = '';
    vi.restoreAllMocks();
  });

  it('Acceptance 1: shopper runs basket -> 2 seeded shelves (empty -> some -> full) -> till queue (give + cashier take) -> door out', async () => {
    const files = makeTestFiles();
    const content = loadContent(files);
    const state = { ...newGame(content), weekSeed: 99 };
    const session = new GameSession(content, state, NOOP_STORE);
    const renderer = new FakeRenderer(
      {},
      { 'object/basket': ['empty', 'some', 'full'] },
      { till: { x: -2.2, y: -2.3 } },
    );

    const p = patrols(session, renderer, () => 0.995); // shopper starts away (stay 60000 / away 500 -> away for ~200 ms), enters via door
    p.shown();
    expect(session.state.away).toContain('shopper-1');

    // Step through entrance, basket pickup, 2 shelf stops, till queue & payment, and exit through door.
    let sawAwayAfterExit = false;
    let enteredOnce = false;
    for (let i = 0; i < 600; i++) {
      p.frame(50);
      const isAway = session.state.away?.includes('shopper-1') ?? false;
      if (!isAway) enteredOnce = true;
      if (enteredOnce && isAway) {
        sawAwayAfterExit = true;
        break;
      }
    }

    expect(enteredOnce).toBe(true);
    expect(sawAwayAfterExit).toBe(true);

    // Basket progressed empty -> some -> full, then putDown at till (releasing hold).
    const holdStates = renderer.calls
      .filter((c) => c.method === 'hold' && c.who === 'shopper-1' && c.model === 'object/basket')
      .map((c) => (c.method === 'hold' ? c.state : undefined));
    expect(holdStates).toEqual(['empty', 'some', 'full']);

    // Basket placed on `place_till` with `state: 'full'`.
    const placedAtTill = renderer.calls.find((c) => c.method === 'placeProp' && c.at === 'till');
    expect(placedAtTill).toEqual({ method: 'placeProp', at: 'till', model: 'object/basket', state: 'full' });

    // Shopper played `pickup` at shelves and `give` at till; cashier faced shopper and played `take`.
    expect(renderer.calls.some((c) => c.method === 'play' && c.who === 'shopper-1' && c.clip === 'pickup')).toBe(true);
    expect(renderer.calls.some((c) => c.method === 'gesture' && c.who === 'shopper-1' && c.clip === 'give')).toBe(true);
    expect(renderer.calls.some((c) => c.method === 'face' && c.hotspot === 'cashier' && c.toward === 'shopper-1')).toBe(true);
    expect(renderer.calls.some((c) => c.method === 'gesture' && c.who === 'cashier' && c.clip === 'take')).toBe(true);

    // Shopper came in and went out through the door.
    expect(renderer.calls.some((c) => c.method === 'through' && c.who === 'shopper-1' && c.door === 'door' && c.way === 'in')).toBe(true);
    expect(renderer.calls.some((c) => c.method === 'through' && c.who === 'shopper-1' && c.door === 'door' && c.way === 'out')).toBe(true);
  });

  it('supports heldState: next stepping via FakeRenderer.heldStates and preserves held basket across player talk', () => {
    const files = makeTestFiles({
      hotspots: [
        {
          id: 'door',
          name: 'Door',
          verb: 'Leave',
          door: true,
          target: { node: 'door' },
          walkTo: { x: 3.4, z: -0.3 },
          interactions: [{ verb: 'look', effects: [{ say: 'Door.' }] }],
        },
        {
          id: 'shopper-1',
          name: 'Tina',
          verb: 'Talk to',
          target: {
            entity: 'shopper-1',
            at: { x: 2.6, z: -0.3 },
            visit: { via: 'door', stayMs: 60000, awayMs: 1000 },
            patrol: {
              once: true,
              pauseMs: 200,
              path: [
                { at: { x: 2.0, z: -0.3 }, hold: { object: 'basket', state: 'empty' } },
                { at: { x: 0.5, z: -0.3 }, clip: 'pickup', heldState: 'next' },
                { at: { x: -1.0, z: -0.3 }, clip: 'pickup', heldState: 'next' },
              ],
            },
          },
          walkTo: { x: 2.0, z: -0.3 },
          interactions: [{ verb: 'talk', effects: [{ say: 'Hello!' }] }],
        },
      ],
    });
    const content = loadContent(files);
    const session = new GameSession(content, newGame(content), NOOP_STORE);
    const renderer = new FakeRenderer({}, { 'object/basket': ['empty', 'some', 'full'] });
    const p = patrols(session, renderer, () => 0); // starts here
    p.shown();

    // Advance until basket hits `some`, hover (interrupt) for 1 second, release, and finish the visit.
    let interrupted = false;
    for (let i = 0; i < 400; i++) {
      const statesSoFar = renderer.calls
        .filter((c) => c.method === 'hold' && c.who === 'shopper-1' && c.model === 'object/basket')
        .map((c) => (c.method === 'hold' ? c.state : undefined));
      if (!interrupted && statesSoFar.includes('some')) {
        interrupted = true;
        p.hovered('shopper-1');
        for (let k = 0; k < 20; k++) p.frame(50);
        p.hovered(null);
      }
      p.frame(50);
      if (session.state.away?.includes('shopper-1')) break;
    }

    const finalStates = renderer.calls
      .filter((c) => c.method === 'hold' && c.who === 'shopper-1' && c.model === 'object/basket')
      .map((c) => (c.method === 'hold' ? c.state : undefined));
    expect(finalStates).toEqual(['empty', 'some', 'full']);
    // Never dropped the basket during the interruption (only put away on leaving the room).
    expect(renderer.calls.some((c) => c.method === 'face' && c.hotspot === 'shopper-1' && c.toward === 'player')).toBe(true);
  });

  it('Acceptance 2: two shoppers queue at the till without overlapping and serve one at a time', () => {
    const tillStop = {
      at: { x: -2.0, z: -2.0 },
      faces: { x: -2.0, z: -2.8 },
      queue: { id: 'till', cashier: 'cashier', cashierClip: 'take' },
      clip: 'give',
      putAway: true,
      pauseMs: 2600,
    };
    const files = makeTestFiles({
      hotspots: [
        {
          id: 'door',
          name: 'Door',
          verb: 'Leave',
          door: true,
          target: { node: 'door' },
          walkTo: { x: 3.4, z: -0.3 },
          interactions: [{ verb: 'look', effects: [{ say: 'Door.' }] }],
        },
        {
          id: 'cashier',
          name: 'Cluck Berry',
          verb: 'Talk to',
          target: { entity: 'cashier', at: { x: -2.0, z: -2.6 }, seat: 'till-stool' },
          walkTo: { x: -2.0, z: -1.4 },
          interactions: [{ verb: 'talk', effects: [{ say: 'Next please!' }] }],
        },
        {
          id: 'shopper-1',
          name: 'Tina',
          verb: 'Talk to',
          target: {
            entity: 'shopper-1',
            at: { x: -0.5, z: -2.0 },
            visit: { from: { x: 3.2, z: -0.3 }, stayMs: 60000, awayMs: 5000 },
            patrol: { once: true, pauseMs: 200, path: [tillStop] },
          },
          walkTo: { x: -0.5, z: -1.5 },
          interactions: [{ verb: 'talk', effects: [{ say: 'Paying.' }] }],
        },
        {
          id: 'shopper-2',
          name: 'Milo',
          verb: 'Talk to',
          target: {
            entity: 'shopper-2',
            at: { x: 1.0, z: -1.5 },
            visit: { from: { x: 3.2, z: -0.3 }, stayMs: 60000, awayMs: 5000 },
            patrol: { once: true, pauseMs: 200, path: [tillStop] },
          },
          walkTo: { x: 1.0, z: -1.0 },
          interactions: [{ verb: 'talk', effects: [{ say: 'Waiting.' }] }],
        },
      ],
    });
    const content = loadContent(files);
    const session = new GameSession(content, newGame(content), NOOP_STORE);
    const renderer = new FakeRenderer();
    const p = patrols(session, renderer, () => 0); // both start here
    p.shown();

    let minApart = Infinity;
    let sawQueuedWait = false;
    let bothLeft = false;

    for (let i = 0; i < 600; i++) {
      p.frame(50);
      const a1 = !(session.state.away?.includes('shopper-1') ?? false);
      const a2 = !(session.state.away?.includes('shopper-2') ?? false);
      if (a1 && a2) {
        const p1 = p.where('shopper-1');
        const p2 = p.where('shopper-2');
        if (p1 && p2) {
          const gap = Math.hypot(p1.x - p2.x, p1.y - p2.y);
          minApart = Math.min(minApart, gap);
          // Shopper 1 at till (-2, -2), Shopper 2 waiting behind at >= KEEP_APART_M.
          if (Math.hypot(p1.x - -2, p1.y - -2) < 0.05 && Math.hypot(p2.x - -2, p2.y - -2) >= KEEP_APART_M) {
            sawQueuedWait = true;
          }
        }
      }
      if (!a1 && !a2) {
        bothLeft = true;
        break;
      }
    }

    expect(sawQueuedWait).toBe(true);
    expect(bothLeft).toBe(true);
    expect(minApart).toBeGreaterThanOrEqual(KEEP_APART_M - 0.05);

    // Cashier served shopper-1 FIRST, then shopper-2 SECOND.
    const served = renderer.calls
      .filter((c) => c.method === 'face' && c.hotspot === 'cashier')
      .map((c) => (c.method === 'face' ? c.toward : ''));
    expect(served).toEqual(['shopper-1', 'shopper-2']);

    // While waiting in line, shopper-2 faced the till.
    expect(
      renderer.calls.some(
        (c) =>
          c.method === 'turnToward' &&
          c.hotspot === 'shopper-2' &&
          c.toward !== 'camera' &&
          Math.hypot(c.toward.x - -2, c.toward.y - -2) < 0.05,
      ),
    ).toBe(true);
  });

  it('unblocks the till queue when the player holds the front shopper in conversation', () => {
    const tillStop = {
      at: { x: -2.0, z: -2.0 },
      faces: { x: -2.0, z: -2.8 },
      queue: { id: 'till', cashier: 'cashier', cashierClip: 'take' },
      clip: 'give',
      pauseMs: 800,
    };
    const files = makeTestFiles({
      hotspots: [
        {
          id: 'door',
          name: 'Door',
          verb: 'Leave',
          door: true,
          target: { node: 'door' },
          walkTo: { x: 3.4, z: -0.3 },
          interactions: [{ verb: 'look', effects: [{ say: 'Door.' }] }],
        },
        {
          id: 'cashier',
          name: 'Cluck Berry',
          verb: 'Talk to',
          target: { entity: 'cashier', at: { x: -2.0, z: -2.6 }, seat: 'till-stool' },
          walkTo: { x: -2.0, z: -1.4 },
          interactions: [{ verb: 'talk', effects: [{ say: 'Next!' }] }],
        },
        {
          id: 'shopper-1',
          name: 'Tina',
          verb: 'Talk to',
          target: {
            entity: 'shopper-1',
            at: { x: -1.5, z: -2.0 },
            visit: { from: { x: 3.2, z: -0.3 }, stayMs: 60000, awayMs: 5000 },
            patrol: { once: true, pauseMs: 200, path: [tillStop] },
          },
          walkTo: { x: -1.5, z: -1.5 },
          interactions: [{ verb: 'talk', effects: [{ say: 'Chatting.' }] }],
        },
        {
          id: 'shopper-2',
          name: 'Milo',
          verb: 'Talk to',
          target: {
            entity: 'shopper-2',
            at: { x: 0.5, z: -1.2 },
            visit: { from: { x: 3.2, z: -0.3 }, stayMs: 60000, awayMs: 5000 },
            patrol: { once: true, pauseMs: 200, path: [tillStop] },
          },
          walkTo: { x: 0.5, z: -1.0 },
          interactions: [{ verb: 'talk', effects: [{ say: 'Passing.' }] }],
        },
      ],
    });
    const content = loadContent(files);
    const session = new GameSession(content, newGame(content), NOOP_STORE);
    const renderer = new FakeRenderer();
    const p = patrols(session, renderer, () => 0);
    p.shown();

    // Hold shopper-1 right away (before reaching till) while shopper-2 queues behind.
    p.frame(50);
    p.hovered('shopper-1');
    let shopper2Left = false;
    for (let i = 0; i < 360; i++) {
      p.frame(50);
      if (session.state.away?.includes('shopper-2')) {
        shopper2Left = true;
        break;
      }
    }

    // Shopper-2 stepped past paused shopper-1, reached the till, was served by cashier, and left!
    expect(renderer.calls.some((c) => c.method === 'face' && c.hotspot === 'cashier' && c.toward === 'shopper-2')).toBe(true);
    expect(shopper2Left).toBe(true);
    // Release shopper-1: they finish paying and leave too.
    p.hovered(null);
    let shopper1Left = false;
    for (let i = 0; i < 360; i++) {
      p.frame(50);
      if (session.state.away?.includes('shopper-1')) {
        shopper1Left = true;
        break;
      }
    }
    expect(shopper1Left).toBe(true);
  });

  it('Acceptance 3: a group of three arrives together, sits at one table facing each other with idle chatter, holds on talk, and leaves together', async () => {
    const files = makeTestFiles({
      hotspots: [
        {
          id: 'door',
          name: 'Door',
          verb: 'Leave',
          door: true,
          target: { node: 'door' },
          walkTo: { x: 3.4, z: -0.3 },
          interactions: [{ verb: 'look', effects: [{ say: 'Door.' }] }],
        },
        {
          id: 'alice',
          name: 'Alice',
          verb: 'Talk to',
          target: {
            entity: 'alice',
            at: { x: -3.0, z: -0.5 },
            visit: { via: 'door', stayMs: 12000, awayMs: 5000, with: ['bob', 'carol'] },
          },
          walkTo: { x: -3.0, z: -0.2 },
          interactions: [{ verb: 'talk', effects: [{ say: 'Having a pint.' }] }],
        },
        {
          id: 'bob',
          name: 'Bob',
          verb: 'Talk to',
          target: { entity: 'bob', at: { x: -2.2, z: -0.5 } },
          walkTo: { x: -2.2, z: -0.2 },
          interactions: [{ verb: 'talk', effects: [{ say: 'Lovely evening.' }] }],
        },
        {
          id: 'carol',
          name: 'Carol',
          verb: 'Talk to',
          target: { entity: 'carol', at: { x: -1.4, z: -0.5 } },
          walkTo: { x: -1.4, z: -0.2 },
          interactions: [{ verb: 'talk', effects: [{ say: 'Cheers!' }] }],
        },
      ],
    });
    const content = loadContent(files);
    const session = new GameSession(content, newGame(content), NOOP_STORE);
    const renderer = new FakeRenderer(
      {},
      {},
      {},
      {
        booth_1: { x: -3.0, y: -0.5 },
        booth_2: { x: -2.2, y: -0.5 },
        booth_3: { x: -1.4, y: -0.5 },
      },
    );
    const p = patrols(session, renderer, () => 0.99); // group starts away
    p.shown();

    // All three start away together (awayMs = 5000, roll 0.99 -> away for ~170ms).
    expect(new Set(session.state.away)).toEqual(new Set(['alice', 'bob', 'carol']));

    // Advance until all three enter, sit at booth_1/2/3, and chat/laugh for a while.
    for (let i = 0; i < 420; i++) p.frame(50);

    // All three entered through the door and sat on the three adjacent seats of the table!
    for (const id of ['alice', 'bob', 'carol']) {
      expect(renderer.calls.some((c) => c.method === 'through' && c.who === id && c.way === 'in')).toBe(true);
    }
    const satSeats = new Set(
      renderer.calls
        .filter((c) => c.method === 'sit' && c.seat !== null && ['alice', 'bob', 'carol'].includes(c.who))
        .map((c) => (c.method === 'sit' ? c.seat : '')),
    );
    expect(satSeats).toEqual(new Set(['booth_1', 'booth_2', 'booth_3']));

    // They faced each other (never the camera) and played chat, talk gestures, and laugh.
    const memberSet = new Set(['alice', 'bob', 'carol']);
    const peerFaces = renderer.calls.filter(
      (c) => c.method === 'face' && memberSet.has(c.hotspot) && memberSet.has(c.toward) && c.hotspot !== c.toward,
    );
    expect(peerFaces.length).toBeGreaterThanOrEqual(3);
    expect(renderer.calls.some((c) => c.method === 'play' && memberSet.has(c.who) && c.clip === 'chat')).toBe(true);
    expect(renderer.calls.some((c) => c.method === 'play' && memberSet.has(c.who) && c.clip === 'laugh')).toBe(true);
    expect(renderer.calls.some((c) => c.method === 'gesture' && memberSet.has(c.who))).toBe(true);

    // Talk hold: hovering Bob holds the whole group from leaving!
    p.hovered('bob');
    for (let i = 0; i < 120; i++) p.frame(50); // 6s while held
    expect(session.state.away ?? []).toEqual([]);
    p.hovered(null);

    // After release + remaining stay, all three stand up and leave together through the door.
    for (let i = 0; i < 500; i++) {
      p.frame(50);
      if ((session.state.away?.length ?? 0) === 3) break;
    }
    for (const id of ['alice', 'bob', 'carol']) {
      expect(renderer.calls.some((c) => c.method === 'sit' && c.who === id && c.seat === null)).toBe(true);
      expect(renderer.calls.some((c) => c.method === 'through' && c.who === id && c.way === 'out')).toBe(true);
    }
    expect(new Set(session.state.away)).toEqual(new Set(['alice', 'bob', 'carol']));
  });

  it('turns bar-leaning group companions half toward each other', () => {
    const files = makeTestFiles({
      hotspots: [
        {
          id: 'door',
          name: 'Door',
          verb: 'Leave',
          door: true,
          target: { node: 'door' },
          walkTo: { x: 3.4, z: -0.3 },
          interactions: [{ verb: 'look', effects: [{ say: 'Door.' }] }],
        },
        {
          id: 'alice',
          name: 'Alice',
          verb: 'Talk to',
          target: {
            entity: 'alice',
            at: { x: -1.0, z: -1.8 },
            pose: 'lean',
            faces: { x: -1.0, z: -2.8 },
            visit: { from: { x: 3.2, z: -0.3 }, stayMs: 10000, awayMs: 2000, with: ['bob'] },
          },
          walkTo: { x: -1.0, z: -1.2 },
          interactions: [{ verb: 'talk', effects: [{ say: 'At the bar.' }] }],
        },
        {
          id: 'bob',
          name: 'Bob',
          verb: 'Talk to',
          target: {
            entity: 'bob',
            at: { x: 0.0, z: -1.8 },
            pose: 'lean',
            faces: { x: 0.0, z: -2.8 },
          },
          walkTo: { x: 0.0, z: -1.2 },
          interactions: [{ verb: 'talk', effects: [{ say: 'Same.' }] }],
        },
      ],
    });
    const content = loadContent(files);
    const session = new GameSession(content, newGame(content), NOOP_STORE);
    const renderer = new FakeRenderer();
    const p = patrols(session, renderer, () => 0); // start here leaning at the bar
    p.shown();
    p.frame(50);

    // Both leaned and turned half toward each other (not facing camera 0, and not straight bar pi).
    const aliceTurn = renderer.calls.find((c) => c.method === 'turn' && c.hotspot === 'alice');
    const bobTurn = renderer.calls.find((c) => c.method === 'turn' && c.hotspot === 'bob');
    expect(aliceTurn?.method).toBe('turn');
    expect(bobTurn?.method).toBe('turn');
    if (aliceTurn?.method === 'turn') expect(aliceTurn.yaw).toBeCloseTo((3 * Math.PI) / 4, 2);
    if (bobTurn?.method === 'turn') expect(Math.cos(bobTurn.yaw - (5 * Math.PI) / 4)).toBeCloseTo(1, 2);
  });

  it('wires errands cleanly through full playGame with FakeRenderer', async () => {
    const files = makeTestFiles();
    const content = loadContent(files);
    const session = new GameSession(content, newGame(content), NOOP_STORE);
    const renderer = new FakeRenderer({}, { 'object/basket': ['empty', 'some', 'full'] });
    const container = document.createElement('div');
    container.id = 'game';
    document.body.append(container);

    const dialogue = { turn: vi.fn() };
    await playGame(container, session, renderer, dialogue);
    for (let i = 0; i < 40; i++) renderer.step(50);
    // Zero AI calls made during ambient errands/groups.
    expect(dialogue.turn).not.toHaveBeenCalled();
  });
});

// ---------------------------------------------------------------------------
// 3D Room helper tests (seatPoint, heldStates)
// ---------------------------------------------------------------------------

describe('Three3d Room helpers (seatPoint and heldStates)', () => {
  it('exposes seatPoint for seat_<id> nodes and heldStates for multi-state held props', async () => {
    const loader = new GLTFLoader();
    const parse = async (bytes: Uint8Array) => {
      const copy = new Uint8Array(bytes.byteLength);
      copy.set(bytes);
      const result = await loader.parseAsync(copy.buffer, '');
      return { scene: result.scene, clips: result.animations };
    };
    const { files } = makeModelBundle();
    const cache = new Map<string, Promise<{ scene: Group; clips: typeof Array.prototype }>>();
    const instanceOf = async (id: string) => {
      const key = id === 'scene/shop'
        ? 'models/scenes/shop.glb'
        : id === 'object/basket'
          ? 'models/objects/basket.glb'
          : 'models/characters/protagonist.glb';
      let p = cache.get(key);
      if (!p) {
        p = parse(files[key]!);
        cache.set(key, p);
      }
      const loaded = await p;
      return loaded.scene.clone(true);
    };
    const models = { instance: instanceOf } as unknown as Models;

    // Build a minimal Room directly with our scene containing `seat_booth_1` and `object/basket`.
    const sceneObj = new Group();
    const cam = new PerspectiveCamera(45, 2, 0.1, 100);
    cam.name = 'cam_main';
    cam.position.set(0, 3, 5);
    cam.lookAt(0, 0, -1);
    sceneObj.add(cam);
    const floor = new Mesh(new PlaneGeometry(10, 10));
    floor.name = 'floor';
    floor.rotation.x = -Math.PI / 2;
    sceneObj.add(floor);
    const seatNode = new Object3D();
    seatNode.name = 'seat_booth_1';
    seatNode.position.set(-3.0, 0.45, -0.5);
    sceneObj.add(seatNode);

    const mockModels = {
      async instance(id: string) {
        if (id === 'scene/shop') return sceneObj;
        return models.instance(id);
      },
    } as unknown as Models;

    const view: SceneView = {
      room: 'shop',
      model: 'scene/shop',
      units: 'metres',
      entities: [{ hotspot: 'shopper-1', model: 'character/shopper-1', at: { x: 0, y: 0 }, visible: true }],
      player: { model: 'character/protagonist', at: { x: 0, y: 0.4 }, visible: true },
    };
    const room = await Room.build(view, mockModels);
    const pt = room.seatPoint('booth_1');
    expect(pt).not.toBeNull();
    expect(pt!.x).toBeCloseTo(-3.0, 2);
    expect(pt!.y).toBeCloseTo(-0.5, 2);
    expect(room.seatPoint('no-such-seat')).toBeNull();

    expect(room.heldStates('shopper-1')).toBeNull();
    const basket = await models.instance('object/basket');
    room.hold('shopper-1', basket, 'object/basket', 'empty');
    expect(room.heldStates('shopper-1')).toEqual(['empty', 'some', 'full']);
  });
});
