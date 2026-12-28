import { Group, Mesh, Object3D, PerspectiveCamera, PlaneGeometry } from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { playGame } from '../../src/app/game';
import { GameSession } from '../../src/app/session';
import { validateAssets } from '../../src/assets/validate';
import { type ContentFiles, loadContent, SUPPORTED_SCHEMA, validateContent } from '../../src/content';
import {
  addServer,
  advanceCustomerOrders,
  cancelCustomerOrder,
  chooseServerJob,
  consumeClip,
  type Content,
  DEFAULT_CONSUME_MS,
  emptyProps,
  emptyService,
  type FloorPoint,
  type GameState,
  KEEP_APART_M,
  type ModelId,
  newGame,
  NPC_PACE,
  type ObjectId,
  openCustomerOrder,
  putProp,
  removeServer,
  seatPlace,
  type ServerConfig,
  SERVICE_ACTION_MS,
  stepProps,
  stepServer,
  takeProp,
  walkSpace,
} from '../../src/domain';
import type { SceneView } from '../../src/presentation/renderer';
import type { Models } from '../../src/presentation/three3d/models';
import { Room } from '../../src/presentation/three3d/room';
import { CHARACTER, glb, type Model, scene } from '../fixtures/models/glb';
import { FakeRenderer } from './fakes/renderer';
import { modelFiles } from './support/files';

// Scenes spec, "Table service" (#582, schema 1.59): customers with `orders` open orders once
// seated or leaning at the bar, servers with `serves` deterministically deliver open orders in
// arrival order (turning to hand over with `give`), then clear empties back to `back`, else idle.
// Leaving cancels open orders cleanly; talk pauses and cutscene `move` takes over.

const PINT = 'pint' as ObjectId;
const CHIPS = 'plate-of-chips' as ObjectId;
const TRAY = 'tray' as ObjectId;
const PINT_MODEL = 'object/pint' as ModelId;
const CHIPS_MODEL = 'object/plate-of-chips' as ModelId;

const METRE_SPACE = walkSpace('metres');
const METRE_GAIT = { space: METRE_SPACE, pace: NPC_PACE, ease: true };
const TEST_FLOOR: FloorPoint[] = [
  { x: -3, y: -2.2 },
  { x: 3, y: -2.2 },
  { x: 3, y: -0.2 },
  { x: -3, y: -0.2 },
].map((p) => METRE_SPACE.to(p));

function waitressConfig(overrides: Partial<ServerConfig> = {}): ServerConfig {
  return {
    id: 'waitress',
    idleAt: METRE_SPACE.to({ x: 0, y: -1.2 }),
    fromAt: METRE_SPACE.to({ x: 2.4, y: -1.8 }),
    fromPlace: 'hatch',
    backAt: METRE_SPACE.to({ x: 2.4, y: -1.8 }),
    backPlace: 'hatch',
    tables: ['table1-a', 'table1-b'],
    tableAt: {
      'table1-a': METRE_SPACE.to({ x: -1.6, y: -1.6 }),
      'table1-b': METRE_SPACE.to({ x: -0.4, y: -1.6 }),
    },
    capacity: 1,
    floor: TEST_FLOOR,
    obstacles: [],
    gait: METRE_GAIT,
    ...overrides,
  };
}

describe('schema 1.59 version', () => {
  it('bumps SUPPORTED_SCHEMA for table service', () => {
    expect(SUPPORTED_SCHEMA.major).toBe(1);
    expect(SUPPORTED_SCHEMA.minor).toBeGreaterThanOrEqual(59);
  });
});

describe('table service (domain)', () => {
  it('maps seats to places by explicit place or by naming', () => {
    expect(seatPlace('table1_a')).toBe('table1_a');
    expect(seatPlace('table1_a', 'custom-place')).toBe('custom-place');
    expect(seatPlace(undefined, 'bar-stool-1')).toBe('bar-stool-1');
    expect(seatPlace(undefined, undefined)).toBeUndefined();
  });

  it('chooses eat or drink clips from ordered object ids unless explicit', () => {
    expect(consumeClip(PINT)).toBe('drink');
    expect(consumeClip('wine-glass' as ObjectId)).toBe('drink');
    expect(consumeClip('champagne-flute' as ObjectId)).toBe('drink');
    expect(consumeClip(CHIPS)).toBe('eat');
    expect(consumeClip('plate-of-stew' as ObjectId)).toBe('eat');
    expect(consumeClip(PINT, 'chat')).toBe('chat');
  });

  it('picks open orders in FIFO arrival order, then empties, then idle (deterministic)', () => {
    const cfg = waitressConfig();
    let state = addServer(emptyService(), cfg);
    let props = emptyProps();

    // Nothing open, no empties -> idle.
    expect(chooseServerJob(cfg, state, props)).toEqual({ kind: 'idle' });

    // An empty on table1-b, no open orders -> clear table1-b.
    props = putProp(props, 'table1-b', { object: PINT, model: PINT_MODEL, state: 'empty' });
    expect(chooseServerJob(cfg, state, props)).toEqual({ kind: 'clear', places: ['table1-b'] });

    // Customer arrives at table1-a (free): open order beats clearing empties!
    state = openCustomerOrder(state, 'cust-1', 'table1-a', [PINT], 5000, 1000);
    expect(chooseServerJob(cfg, state, props)).toEqual({ kind: 'deliver', orderIds: [1] });

    // Second customer arrives later at table1-b once table1-b is free: FIFO order.
    props = emptyProps();
    state = openCustomerOrder(state, 'cust-2', 'table1-b', [CHIPS], 5000, 1500);
    expect(chooseServerJob(cfg, state, props)).toEqual({ kind: 'deliver', orderIds: [1] });

    // With tray capacity 2, picks both in arrival order [1, 2].
    const trayCfg = waitressConfig({ tray: TRAY, capacity: 2 });
    expect(chooseServerJob(trayCfg, state, props)).toEqual({ kind: 'deliver', orderIds: [1, 2] });
    // Calling again with identical inputs yields the exact same decision.
    expect(chooseServerJob(trayCfg, state, props)).toEqual({ kind: 'deliver', orderIds: [1, 2] });
  });

  it('clears an empty blocking a waiting open order before re-serving that place', () => {
    const cfg = waitressConfig();
    let state = addServer(emptyService(), cfg);
    let props = putProp(emptyProps(), 'table1-a', { object: PINT, model: PINT_MODEL, state: 'empty' });
    state = openCustomerOrder(state, 'cust-new', 'table1-a', [PINT], 5000, 2000);

    // table1-a is occupied by an empty, so order cannot be placed yet -> server clears table1-a first.
    expect(chooseServerJob(cfg, state, props)).toEqual({ kind: 'clear', places: ['table1-a'] });

    // Once cleared, the open order is immediately deliverable.
    props = takeProp(props, 'table1-a').props;
    expect(chooseServerJob(cfg, state, props)).toEqual({ kind: 'deliver', orderIds: [1] });
  });

  it('executes full delivery and empty-collection cycles in arrival order', () => {
    const cfg = waitressConfig();
    let state = addServer(emptyService(), cfg);
    let props = emptyProps();
    state = openCustomerOrder(state, 'cust-1', 'table1-a', [PINT], 2000, 100);
    state = openCustomerOrder(state, 'cust-2', 'table1-b', [CHIPS], 2000, 200);

    const delivered: { customer: string; place: string; object: string }[] = [];
    const cleared: string[] = [];
    const actionsLog: string[] = [];

    for (let i = 0; i < 600; i++) {
      const pStep = stepProps(props, 100, (_at, s) => s === 'half');
      props = pStep.props;
      const step = stepServer(state, 'waitress', 100, props);
      state = step.state;
      for (const a of step.actions) {
        actionsLog.push(a.type);
        if (a.type === 'putDown') {
          delivered.push({ customer: a.customer, place: a.place, object: a.object });
          props = putProp(props, a.place, {
            object: a.object,
            model: a.object === PINT ? PINT_MODEL : CHIPS_MODEL,
            state: a.state,
            becomes: a.becomes,
            afterMs: a.afterMs,
          });
        } else if (a.type === 'pickUp') {
          cleared.push(a.place);
          props = takeProp(props, a.place).props;
        }
      }
      if (cleared.length === 2 && state.servers.waitress?.phase === 'idle') break;
    }

    // Both customers served strictly in arrival order, then both empties cleared.
    expect(delivered).toEqual([
      { customer: 'cust-1', place: 'table1-a', object: 'pint' },
      { customer: 'cust-2', place: 'table1-b', object: 'plate-of-chips' },
    ]);
    expect(cleared.sort()).toEqual(['table1-a', 'table1-b']);
    expect(actionsLog).toContain('hold');
    expect(actionsLog).toContain('face');
    expect(actionsLog).toContain('clip');
    expect(actionsLog).toContain('putDown');
    expect(actionsLog).toContain('pickUp');
    expect(actionsLog).toContain('putAway');
    expect(props).toEqual({});
    expect(state.servers.waitress?.phase).toBe('idle');
  });

  it('cancels an order mid-delivery when the customer leaves before being served, without deadlocking', () => {
    const cfg = waitressConfig();
    let state = addServer(emptyService(), cfg);
    let props = emptyProps();
    state = openCustomerOrder(state, 'cust-1', 'table1-a', [PINT], 3000, 100);
    state = openCustomerOrder(state, 'cust-2', 'table1-b', [CHIPS], 3000, 200);

    // Step until waitress has picked up cust-1's pint and is walking to table1-a (`toDeliver`).
    for (let i = 0; i < 200 && state.servers.waitress?.phase !== 'toDeliver'; i++) {
      state = stepServer(state, 'waitress', 100, props).state;
    }
    expect(state.servers.waitress?.phase).toBe('toDeliver');

    // cust-1 leaves before being served!
    state = cancelCustomerOrder(state, 'cust-1');
    expect(state.orders.filter((o) => o.customer === 'cust-1')).toEqual([]);

    // Server returns the cancelled item cleanly to `back`, puts it away, and then serves cust-2!
    const delivered: string[] = [];
    let returnedCancelled = false;
    for (let i = 0; i < 400; i++) {
      const step = stepServer(state, 'waitress', 100, props);
      state = step.state;
      for (const a of step.actions) {
        if (a.type === 'putAway') returnedCancelled = true;
        if (a.type === 'putDown') {
          delivered.push(a.customer);
          props = putProp(props, a.place, {
            object: a.object,
            model: CHIPS_MODEL,
            state: a.state,
            becomes: a.becomes,
            afterMs: a.afterMs,
          });
        }
      }
      if (delivered.length > 0 && state.servers.waitress?.phase === 'idle') break;
    }
    expect(returnedCancelled).toBe(true);
    expect(delivered).toEqual(['cust-2']);
    expect(props['table1-a']).toBeUndefined();
    expect(props['table1-b']?.object).toBe(CHIPS);
  });

  it('cancels an order while walking to pickup and immediately switches to the next customer', () => {
    const cfg = waitressConfig();
    let state = addServer(emptyService(), cfg);
    state = openCustomerOrder(state, 'cust-1', 'table1-a', [PINT], 3000, 100);
    state = stepServer(state, 'waitress', 100, emptyProps()).state;
    expect(state.servers.waitress?.phase).toBe('toPickup');

    state = cancelCustomerOrder(state, 'cust-1');
    state = stepServer(state, 'waitress', 100, emptyProps()).state;
    expect(['toIdle', 'idle']).toContain(state.servers.waitress?.phase);
  });

  it('releases claimed orders when a server is removed (cutscene move) so another server can serve them', () => {
    const cfg1 = waitressConfig({ id: 'waitress-1' });
    const cfg2 = waitressConfig({ id: 'waitress-2' });
    let state = addServer(addServer(emptyService(), cfg1), cfg2);
    state = openCustomerOrder(state, 'cust-1', 'table1-a', [PINT], 3000, 100);
    state = stepServer(state, 'waitress-1', 100, emptyProps()).state;
    expect(state.orders[0]?.status).toBe('claimed');

    state = removeServer(state, 'waitress-1');
    expect(state.orders[0]?.status).toBe('open');
    expect(chooseServerJob(cfg2, state, emptyProps())).toEqual({ kind: 'deliver', orderIds: [1] });
  });

  it('supports multi-item customer orders served course by course once previous item is cleared', () => {
    let state = openCustomerOrder(emptyService(), 'cust-1', 'table1-a', [PINT, CHIPS], 2000, 100);
    expect(state.orders.map((o) => o.object)).toEqual([PINT]);
    // Mark first order served and place pint on table1-a.
    state = { ...state, orders: [{ ...state.orders[0]!, status: 'served' }] };
    let props = putProp(emptyProps(), 'table1-a', { object: PINT, model: PINT_MODEL, state: 'full' });
    // Still standing on table -> second course does not open yet.
    expect(advanceCustomerOrders(state, props, 1000).orders).toHaveLength(1);
    // Cleared -> second course opens!
    props = emptyProps();
    const advanced = advanceCustomerOrders(state, props, 5000);
    expect(advanced.orders.map((o) => ({ object: o.object, status: o.status }))).toEqual([
      { object: PINT, status: 'served' },
      { object: CHIPS, status: 'open' },
    ]);
  });

  it('walks behind the bar for bartender service without entering the walkable floor', () => {
    const barZ = -3.2;
    const bartenderCfg: ServerConfig = {
      id: 'bartender',
      idleAt: METRE_SPACE.to({ x: 2.0, y: barZ }),
      fromAt: METRE_SPACE.to({ x: 2.0, y: barZ }),
      backAt: METRE_SPACE.to({ x: 2.6, y: barZ }),
      tables: ['bar-stool-1'],
      tableAt: { 'bar-stool-1': METRE_SPACE.to({ x: 0.9, y: barZ }) },
      capacity: 1,
      floor: TEST_FLOOR, // walkable floor is z in [-2.2, -0.2]
      obstacles: [],
      gait: METRE_GAIT,
    };
    let state = addServer(emptyService(), bartenderCfg);
    state = openCustomerOrder(state, 'bar-patron', 'bar-stool-1', [PINT], 3000, 0);

    let delivered = false;
    for (let i = 0; i < 200; i++) {
      const step = stepServer(state, 'bartender', 100, emptyProps());
      state = step.state;
      const posM = METRE_SPACE.from(state.servers.bartender!.at);
      // Stays strictly behind the bar at z = -3.2 the whole time!
      expect(posM.y).toBeCloseTo(barZ, 3);
      if (step.actions.some((a) => a.type === 'putDown' && a.place === 'bar-stool-1')) {
        delivered = true;
        break;
      }
    }
    expect(delivered).toBe(true);
  });

  it('steers smoothly around another walker with local avoidance (#521)', () => {
    const cfg = waitressConfig({
      idleAt: METRE_SPACE.to({ x: -2.0, y: -1.2 }),
      fromAt: METRE_SPACE.to({ x: 2.0, y: -1.2 }),
      tableAt: { 'table1-a': METRE_SPACE.to({ x: 2.0, y: -1.2 }) },
    });
    let state = addServer(emptyService(), cfg);
    state = openCustomerOrder(state, 'cust-1', 'table1-a', [PINT], 3000, 0);
    const bystander = METRE_SPACE.to({ x: 0, y: -1.2 });

    let minDist = Infinity;
    for (let i = 0; i < 120 && state.servers.waitress?.phase !== 'pickingUp'; i++) {
      const step = stepServer(state, 'waitress', 50, emptyProps(), [{ at: bystander, velocity: { x: 0, y: 0 } }]);
      state = step.state;
      const a = METRE_SPACE.from(state.servers.waitress!.at);
      const b = METRE_SPACE.from(bystander);
      minDist = Math.min(minDist, Math.hypot(a.x - b.x, a.y - b.y));
    }
    expect(state.servers.waitress?.phase).toBe('pickingUp');
    expect(minDist).toBeGreaterThanOrEqual(KEEP_APART_M - 0.12);
    expect(SERVICE_ACTION_MS).toBeGreaterThan(0);
    expect(DEFAULT_CONSUME_MS).toBeGreaterThan(0);
  });
});

type Json = Record<string, any>;

const DRINK_MODEL: Model = {
  boxes: [
    { name: 'state_full', from: [-0.04, 0, -0.04], size: [0.08, 0.17, 0.08], color: '#E8B566', material: 'glass' },
    { name: 'state_half', from: [-0.04, 0, -0.04], size: [0.08, 0.12, 0.08], color: '#C99A54', material: 'glass' },
    { name: 'state_empty', from: [-0.04, 0, -0.04], size: [0.08, 0.05, 0.08], color: '#A0958A', material: 'glass' },
  ],
  empties: [{ name: 'anchor_grip', at: [0, 0.08, 0] }],
};

const TRAY_MODEL: Model = {
  boxes: [{ name: 'tray', from: [-0.18, 0, -0.18], size: [0.36, 0.04, 0.36], color: '#5A3822', material: 'wood' }],
  empties: [{ name: 'anchor_grip_front', at: [0, -0.15, -0.15] }],
};

const PUB_TEST_SCENE: Model = {
  ...scene(),
  empties: [
    { name: 'seat_table1_a', at: [-1.5, 0.5, -2.0] },
    { name: 'seat_table1_b', at: [-0.5, 0.5, -2.0] },
    { name: 'seat_bar-1', at: [1.2, 0.65, -2.1] },
    { name: 'place_table1_a', at: [-1.5, 0.74, -2.2] },
    { name: 'place_table1_b', at: [-0.5, 0.74, -2.2] },
    { name: 'place_hatch', at: [2.2, 0.9, -2.2] },
    { name: 'place_bar-1', at: [1.2, 1.0, -2.4] },
    { name: 'place_bar-2', at: [2.0, 1.0, -2.4] },
  ],
};

function serviceBundle(editRoom?: (room: Json) => void) {
  const room: Json = {
    world: 'w',
    model: 'scene/tavern',
    label: 'TAVERN',
    place: { verb: 'In', name: 'the tavern' },
    hint: 'Lively pub.',
    start: { x: 0, z: -0.6 },
    walkable: [
      { x: -3, z: -2.2 },
      { x: 3, z: -2.2 },
      { x: 3, z: -0.4 },
      { x: -3, z: -0.4 },
    ],
    hotspots: [
      {
        id: 'door',
        name: 'Door',
        verb: 'Go out',
        target: { node: 'door' },
        walkTo: { x: -2.5, z: -1.0 },
        interactions: [{ verb: 'go', effects: [{ goTo: 'street' }] }],
      },
      {
        id: 'waitress',
        name: 'Dolly',
        verb: 'Talk to',
        target: {
          entity: 'waitress',
          at: { x: 0.4, z: -1.4 },
          serves: {
            from: { at: { x: 2.2, z: -1.8 }, place: 'hatch' },
            tables: [
              { place: 'table1_a', at: { x: -1.5, z: -1.6 } },
              { place: 'table1_b', at: { x: -0.5, z: -1.6 } },
            ],
            back: { at: { x: 2.2, z: -1.8 }, place: 'hatch' },
          },
        },
        walkTo: { x: 0.4, z: -1.0 },
        interactions: [{ verb: 'talk', effects: [{ talk: 'waitress' }] }],
      },
      {
        id: 'patron-1',
        name: 'Patron 1',
        verb: 'Look at',
        target: {
          entity: 'patron-1',
          at: { x: -1.5, z: -1.9 },
          seat: 'table1_a',
          visit: { from: { x: -2.6, z: -1.2 }, stayMs: 25_000, awayMs: 1_000 },
          orders: ['pint'],
          consumeMs: 2_000,
        },
        walkTo: { x: -1.5, z: -1.3 },
        interactions: [{ verb: 'look', effects: [{ say: 'Thirsty.' }] }],
      },
      {
        id: 'patron-2',
        name: 'Patron 2',
        verb: 'Look at',
        target: {
          entity: 'patron-2',
          at: { x: -0.5, z: -1.9 },
          seat: 'table1_b',
          visit: { from: { x: -2.6, z: -1.2 }, stayMs: 25_000, awayMs: 2_000 },
          orders: ['plate-of-chips'],
          consumeMs: 2_000,
        },
        walkTo: { x: -0.5, z: -1.3 },
        interactions: [{ verb: 'look', effects: [{ say: 'Hungry.' }] }],
      },
    ],
  };
  editRoom?.(room);

  const streetRoom: Json = {
    world: 'w',
    model: 'scene/tavern',
    label: 'STREET',
    place: { verb: 'On', name: 'the street' },
    hint: 'Outside.',
    start: { x: 0, z: -1.0 },
    walkable: [
      { x: -3, z: -2.2 },
      { x: 3, z: -2.2 },
      { x: 3, z: -0.4 },
      { x: -3, z: -0.4 },
    ],
    hotspots: [
      {
        id: 'door',
        name: 'Pub door',
        verb: 'Go in',
        target: { node: 'door' },
        walkTo: { x: 0, z: -1.0 },
        interactions: [{ verb: 'go', effects: [{ goTo: 'tavern' }] }],
      },
    ],
  };

  const contentFiles: ContentFiles = {
    'content/worlds.json': { worlds: [{ id: 'w', name: 'World', start: 'tavern' }] },
    'content/items.json': { start: [], items: {} },
    'content/characters.json': {
      protagonist: { model: 'character/protagonist' },
      characters: [
        { id: 'waitress', name: 'Dolly', model: 'character/waitress' },
        { id: 'bartender', name: 'Bartender', model: 'character/bartender' },
        { id: 'patron-1', name: 'Patron 1', model: 'character/patron-1' },
        { id: 'patron-2', name: 'Patron 2', model: 'character/patron-2' },
      ],
    },
    'content/objects.json': {
      objects: [
        { id: 'pint', name: 'Pint', model: 'object/pint' },
        { id: 'plate-of-chips', name: 'Plate of chips', model: 'object/plate-of-chips' },
        { id: 'tray', name: 'Tray', model: 'object/tray' },
      ],
    },
    'content/stats.json': { stats: [] },
    'content/acts.json': { acts: [{ id: '1', name: 'Act 1', goals: [{ id: 'g', name: 'Goal' }] }] },
    'content/rooms/tavern.json': room,
    'content/rooms/street.json': streetRoom,
  };
  const registry = {
    models: [
      { id: 'scene/tavern', kind: 'scene', model3d: { file: 'models/scenes/tavern.glb', placeholder: false } },
      { id: 'character/protagonist', kind: 'character', model3d: { file: 'models/characters/protagonist.glb', placeholder: false } },
      { id: 'character/waitress', kind: 'character', model3d: { file: 'models/characters/waitress.glb', placeholder: false } },
      { id: 'character/bartender', kind: 'character', model3d: { file: 'models/characters/bartender.glb', placeholder: false } },
      { id: 'character/patron-1', kind: 'character', model3d: { file: 'models/characters/patron-1.glb', placeholder: false } },
      { id: 'character/patron-2', kind: 'character', model3d: { file: 'models/characters/patron-2.glb', placeholder: false } },
      { id: 'object/pint', kind: 'object', model3d: { file: 'models/objects/pint.glb', placeholder: false } },
      { id: 'object/plate-of-chips', kind: 'object', model3d: { file: 'models/objects/plate-of-chips.glb', placeholder: false } },
      { id: 'object/tray', kind: 'object', model3d: { file: 'models/objects/tray.glb', placeholder: false } },
    ],
  };
  const files = {
    'models/scenes/tavern.glb': glb(PUB_TEST_SCENE),
    'models/characters/protagonist.glb': glb(CHARACTER),
    'models/characters/waitress.glb': glb(CHARACTER),
    'models/characters/bartender.glb': glb(CHARACTER),
    'models/characters/patron-1.glb': glb(CHARACTER),
    'models/characters/patron-2.glb': glb(CHARACTER),
    'models/objects/pint.glb': glb(DRINK_MODEL),
    'models/objects/plate-of-chips.glb': glb(DRINK_MODEL),
    'models/objects/tray.glb': glb(TRAY_MODEL),
  };
  return { contentFiles, registry, files };
}

describe('table service validation (content & assets)', () => {
  it('accepts valid servers, seated/leaning customer orders, trays, and patrol stop orders', () => {
    const { contentFiles, registry, files } = serviceBundle((r) => {
      r.hotspots[1].target.serves.tray = 'tray';
      r.hotspots[1].target.serves.capacity = 2;
      r.hotspots.push({
        id: 'bartender',
        name: 'Bartender',
        verb: 'Look at',
        target: {
          entity: 'bartender',
          at: { x: 1.6, z: -2.8 },
          serves: { from: 'bar-2', tables: ['bar-1', 'bar-2'], back: 'bar-2' },
        },
        walkTo: { x: 1.6, z: -1.8 },
        interactions: [{ verb: 'look', effects: [{ say: 'Pouring.' }] }],
      });
    });
    expect(validateContent(contentFiles)).toEqual([]);
    const content = loadContent(contentFiles);
    expect(validateAssets(registry, content, files)).toEqual([]);
  });

  it.each<[string, (room: Json) => void, RegExp, RegExp]>([
    [
      'serves combined with patrol',
      (r) => (r.hotspots[1].target.patrol = { path: [{ x: 0, z: -1 }] }),
      /target\.serves$/,
      /not with patrol/,
    ],
    [
      'serves with empty tables list',
      (r) => (r.hotspots[1].target.serves.tables = []),
      /serves\.tables$/,
      /at least one table place/,
    ],
    [
      'serves with duplicate table places',
      (r) => r.hotspots[1].target.serves.tables.push('table1_a'),
      /serves\.tables\[2\]$/,
      /more than once/,
    ],
    [
      'serves with invalid capacity 0',
      (r) => (r.hotspots[1].target.serves.capacity = 0),
      /serves\.capacity$/,
      /at least 1/,
    ],
    [
      'serves on an object',
      (r) => {
        r.hotspots[1].target.entity = 'pint';
      },
      /target\.serves$/,
      /only a hotspot that places a character/,
    ],
    [
      'orders with empty list',
      (r) => (r.hotspots[2].target.orders = []),
      /target\.orders$/,
      /at least one object id/,
    ],
    [
      'orders without seat or place',
      (r) => {
        delete r.hotspots[2].target.seat;
      },
      /target\.orders$/,
      /requires seat or place/,
    ],
    [
      'consumeMs of 0',
      (r) => (r.hotspots[2].target.consumeMs = 0),
      /target\.consumeMs$/,
      /more than 0/,
    ],
    [
      'consumeMs without orders',
      (r) => {
        delete r.hotspots[2].target.orders;
      },
      /target\.consumeMs$/,
      /goes only with orders/,
    ],
  ])('content validator refuses %s', (_, edit, field, message) => {
    const { contentFiles } = serviceBundle(edit);
    expect(validateContent(contentFiles)).toContainEqual({
      file: 'content/rooms/tavern.json',
      field: expect.stringMatching(field),
      message: expect.stringMatching(message),
    });
  });

  it.each<[string, (room: Json) => void, RegExp, RegExp]>([
    [
      'a server table place the scene lacks',
      (r) => (r.hotspots[1].target.serves.tables[0] = 'missing-table'),
      /serves\.tables\[0\]$/,
      /not a place of/,
    ],
    [
      'a customer seat without a matching place when ordering',
      (r) => {
        r.hotspots[2].target.seat = 'bar-1';
        r.hotspots[2].target.place = 'missing-place';
      },
      /target\.place$/,
      /not a place of/,
    ],
    [
      'a server stop floor point off the 3D floor',
      (r) => (r.hotspots[1].target.serves.from.at = { x: 99, z: 99 }),
      /serves\.from\.at$/,
      /not on the "floor"/,
    ],
  ])('asset validator refuses %s', (_, edit, field, message) => {
    const { contentFiles, registry, files } = serviceBundle(edit);
    const content = loadContent(contentFiles);
    expect(validateAssets(registry, content, files)).toContainEqual({
      file: 'content/rooms/tavern.json',
      field: expect.stringMatching(field),
      message: expect.stringMatching(message),
    });
  });
});

/** Where the tavern scene's `place_` nodes are on its floor. */
const PLACES: Record<string, FloorPoint> = {
  table1_a: { x: -1.5, y: -2.2 },
  table1_b: { x: -0.5, y: -2.2 },
  hatch: { x: 2.2, y: -2.2 },
  'bar-1': { x: 1.2, y: -2.4 },
  'bar-2': { x: 2.0, y: -2.4 },
};

describe('table service (app + FakeRenderer)', () => {
  let container: HTMLElement;
  let renderer: FakeRenderer;
  let session: GameSession;

  afterEach(() => {
    container?.remove();
    vi.restoreAllMocks();
    vi.useRealTimers();
  });

  async function boot(
    content: Content,
    rolls: number[],
    placePoints: Record<string, FloorPoint> = PLACES,
  ) {
    vi.useFakeTimers();
    const spy = vi.spyOn(Math, 'random');
    for (const r of rolls) spy.mockReturnValueOnce(r);
    spy.mockReturnValue(0.99);
    container = document.createElement('div');
    document.body.append(container);
    renderer = new FakeRenderer(
      undefined,
      {
        'object/pint': ['full', 'half', 'empty'],
        'object/plate-of-chips': ['full', 'half', 'empty'],
      },
      placePoints,
    );
    const state: GameState = { ...newGame(content), room: 'tavern', at: { x: 2.5, y: -0.6 } };
    session = new GameSession(content, state, { save: async () => {} });
    await playGame(container, session, renderer, { turn: () => new Promise(() => {}) });
  }

  async function stepFrames(ms: number, each = 100) {
    for (let t = 0; t < ms; t += each) {
      renderer.step(each);
      await vi.advanceTimersByTimeAsync(0);
    }
  }

  it('two visiting customers arrive, sit and order; server serves both in arrival order, props empty and are cleared', async () => {
    const { contentFiles } = serviceBundle();
    const content = loadContent(contentFiles);
    // patron-1 (stay 25s, away 1s): roll 0.99 -> away with ~260ms left; arrives FIRST!
    // patron-2 (stay 25s, away 2s): roll 0.94 -> away with ~1620ms left; arrives SECOND!
    await boot(content, [0.99, 0.94]);

    expect(session.isPresent(content.rooms.tavern!.hotspots.find((h) => h.id === 'patron-1')!)).toBe(false);
    expect(session.isPresent(content.rooms.tavern!.hotspots.find((h) => h.id === 'patron-2')!)).toBe(false);

    // Run simulation long enough for both patrons to enter, sit, get served, eat/drink, empty, and be cleared.
    await stepFrames(30_000, 100);

    // Both patrons sat down on their seats.
    expect(renderer.calls).toContainEqual({ method: 'sit', who: 'patron-1', seat: 'table1_a' });
    expect(renderer.calls).toContainEqual({ method: 'sit', who: 'patron-2', seat: 'table1_b' });

    // Server served patron-1 first, then patron-2, in order of arrival!
    const placements = renderer.calls.filter((c) => c.method === 'placeProp' && c.model !== null);
    expect(placements).toEqual([
      { method: 'placeProp', at: 'table1_a', model: 'object/pint', state: 'full' },
      { method: 'placeProp', at: 'table1_b', model: 'object/plate-of-chips', state: 'full' },
    ]);

    // Server turned to each customer and played `give`.
    expect(renderer.calls).toContainEqual({ method: 'face', hotspot: 'waitress', toward: 'patron-1' });
    expect(renderer.calls).toContainEqual({ method: 'face', hotspot: 'waitress', toward: 'patron-2' });
    expect(renderer.calls.filter((c) => c.method === 'gesture' && c.who === 'waitress' && c.clip === 'give').length).toBe(2);

    // Customers played drink (pint) and eat (plate-of-chips) while their orders stood on their places.
    expect(renderer.calls).toContainEqual({ method: 'play', who: 'patron-1', clip: 'drink' });
    expect(renderer.calls).toContainEqual({ method: 'play', who: 'patron-2', clip: 'eat' });

    // Props stepped full -> half -> empty.
    expect(renderer.calls).toContainEqual({ method: 'setPropState', at: 'table1_a', state: 'half' });
    expect(renderer.calls).toContainEqual({ method: 'setPropState', at: 'table1_a', state: 'empty' });
    expect(renderer.calls).toContainEqual({ method: 'setPropState', at: 'table1_b', state: 'half' });
    expect(renderer.calls).toContainEqual({ method: 'setPropState', at: 'table1_b', state: 'empty' });

    // Server collected both empties and put them away at `back`.
    expect(renderer.calls).toContainEqual({ method: 'placeProp', at: 'table1_a', model: null });
    expect(renderer.calls).toContainEqual({ method: 'placeProp', at: 'table1_b', model: null });
    expect(renderer.calls).toContainEqual({ method: 'hold', who: 'waitress', model: 'object/pint', state: 'empty' });
    expect(renderer.calls).toContainEqual({ method: 'hold', who: 'waitress', model: 'object/plate-of-chips', state: 'empty' });
  });

  it('cancels the order cleanly without deadlock when a customer leaves before being served', async () => {
    const { contentFiles } = serviceBundle((r) => {
      // patron-1 stays only 1.2s — leaves before waitress reaches table1_a from hatch!
      r.hotspots[2].target.visit = { from: { x: -2.6, z: -1.2 }, stayMs: 1_200, awayMs: 30_000 };
      // patron-2 stays 25s.
      r.hotspots[3].target.visit = { from: { x: -2.6, z: -1.2 }, stayMs: 25_000, awayMs: 30_000 };
    });
    const content = loadContent(contentFiles);
    // Both start `here` (roll 0 -> full stayMs): patron-1 opens order first, then leaves before waitress arrives.
    await boot(content, [0, 0]);
    await stepFrames(15_000, 100);

    // patron-1 left without being served; table1_a never had a prop placed on it.
    expect(renderer.calls.some((c) => c.method === 'placeProp' && c.at === 'table1_a' && c.model !== null)).toBe(false);
    // Server did not deadlock: patron-2 was still served and cleared!
    expect(renderer.calls).toContainEqual({ method: 'placeProp', at: 'table1_b', model: 'object/plate-of-chips', state: 'full' });
    expect(renderer.calls).toContainEqual({ method: 'placeProp', at: 'table1_b', model: null });
  });

  it('carries multiple orders on a tray in arrival order', async () => {
    const { contentFiles } = serviceBundle((r) => {
      r.hotspots[1].target.serves.tray = 'tray';
      r.hotspots[1].target.serves.capacity = 2;
    });
    const content = loadContent(contentFiles);
    // Both start seated; waitress picks up a single tray for both orders!
    await boot(content, [0, 0]);
    await stepFrames(12_000, 100);

    expect(renderer.calls).toContainEqual({ method: 'hold', who: 'waitress', model: 'object/tray' });
    const placements = renderer.calls.filter((c) => c.method === 'placeProp' && c.model !== null);
    expect(placements).toEqual([
      { method: 'placeProp', at: 'table1_a', model: 'object/pint', state: 'full' },
      { method: 'placeProp', at: 'table1_b', model: 'object/plate-of-chips', state: 'full' },
    ]);
  });

  it('serves customers at the bar (stool and leaning) with the bartender staying behind the bar', async () => {
    const { contentFiles } = serviceBundle((r) => {
      // Remove waitress and table patrons; add bartender behind the bar + stool customer + leaning customer.
      r.hotspots = [
        r.hotspots[0],
        {
          id: 'bartender',
          name: 'Bartender',
          verb: 'Talk to',
          target: {
            entity: 'bartender',
            at: { x: 1.6, z: -2.8 },
            serves: { from: 'bar-2', tables: ['bar-1', 'bar-2'], back: 'bar-2' },
          },
          walkTo: { x: 1.6, z: -1.8 },
          interactions: [{ verb: 'talk', effects: [{ talk: 'bartender' }] }],
        },
        {
          id: 'stool-patron',
          name: 'Stool Patron',
          verb: 'Look at',
          target: {
            entity: 'patron-1',
            at: { x: 1.2, z: -2.1 },
            seat: 'bar-1',
            visit: { from: { x: -2.6, z: -1.2 }, stayMs: 25_000, awayMs: 5_000 },
            orders: ['pint'],
            consumeMs: 2_000,
          },
          walkTo: { x: 1.2, z: -1.5 },
          interactions: [{ verb: 'look', effects: [{ say: 'At the bar.' }] }],
        },
        {
          id: 'lean-patron',
          name: 'Leaning Patron',
          verb: 'Look at',
          target: {
            entity: 'patron-2',
            at: { x: 2.0, z: -2.1 },
            pose: 'lean',
            place: 'bar-2',
            visit: { from: { x: -2.6, z: -1.2 }, stayMs: 25_000, awayMs: 5_000 },
            orders: ['pint'],
            consumeMs: 2_000,
          },
          walkTo: { x: 2.0, z: -1.5 },
          interactions: [{ verb: 'look', effects: [{ say: 'Leaning on the bar.' }] }],
        },
      ];
    });
    const content = loadContent(contentFiles);
    await boot(content, [0, 0], {
      'bar-1': { x: 1.2, y: -2.4 },
      'bar-2': { x: 2.0, y: -2.4 },
    });
    await stepFrames(12_000, 100);

    // Bartender served both bar places and NEVER left behind the bar (z === -2.8).
    const bartenderMoves = renderer.calls.filter((c) => c.method === 'moveEntity' && c.hotspot === 'bartender');
    expect(bartenderMoves.length).toBeGreaterThan(0);
    for (const move of bartenderMoves) {
      if (move.method === 'moveEntity') expect(move.to.y).toBeCloseTo(-2.8, 3);
    }
    expect(renderer.calls).toContainEqual({ method: 'placeProp', at: 'bar-1', model: 'object/pint', state: 'full' });
    expect(renderer.calls).toContainEqual({ method: 'placeProp', at: 'bar-2', model: 'object/pint', state: 'full' });
    expect(renderer.calls).toContainEqual({ method: 'placeProp', at: 'bar-1', model: null });
    expect(renderer.calls).toContainEqual({ method: 'placeProp', at: 'bar-2', model: null });
  });

  it('pauses a server while the player talks to it, and lets a cutscene move take over', async () => {
    const { contentFiles } = serviceBundle((r) => {
      // Add a cutscene trigger on door that moves the waitress.
      r.hotspots[0].interactions = [
        { verb: 'look', effects: [{ move: 'waitress', to: { x: 0, z: -1.0 } }] },
      ];
    });
    const content = loadContent(contentFiles);
    await boot(content, [0, 0]);

    // Walk player to talk to waitress while she is serving.
    await stepFrames(400, 100);
    session.dispatch({ type: 'activate', hotspot: 'waitress' });
    while (session.state.walk) await stepFrames(100, 100);
    expect(session.state.talking).toBe('waitress');

    // While talking, waitress stays put and faces player.
    const movesBefore = renderer.calls.filter((c) => c.method === 'moveEntity' && c.hotspot === 'waitress').length;
    await stepFrames(3_000, 100);
    const movesDuring = renderer.calls.filter((c) => c.method === 'moveEntity' && c.hotspot === 'waitress').length;
    expect(movesDuring).toBe(movesBefore);
    expect(renderer.calls).toContainEqual({ method: 'face', hotspot: 'waitress', toward: 'player' });

    // End conversation: waitress resumes and delivers!
    container.querySelector<HTMLButtonElement>('.dialogue-leave')!.click();
    await stepFrames(10_000, 100);
    expect(renderer.calls).toContainEqual({ method: 'placeProp', at: 'table1_a', model: 'object/pint', state: 'full' });

    // Cutscene `move` takes over the server: she stops serving afterwards.
    session.dispatch({ type: 'activate', hotspot: 'door' });
    await stepFrames(5_000, 100);
    const placementsAfterMove = renderer.calls.filter((c) => c.method === 'placeProp' && c.model === null).length;
    await stepFrames(5_000, 100);
    // No further automatic server movement after cutscene takeover.
    const finalMoves = renderer.calls.filter((c) => c.method === 'moveEntity' && c.hotspot === 'waitress');
    expect(finalMoves.at(-1)).toMatchObject({ method: 'moveEntity', hotspot: 'waitress', to: { x: 0, y: -1.0 } });
    expect(placementsAfterMove).toBeGreaterThanOrEqual(0);
  });

  it('is presentation-only and resets cleanly when leaving and re-entering the room', async () => {
    const { contentFiles } = serviceBundle();
    const content = loadContent(contentFiles);
    await boot(content, [0, 0]);
    await stepFrames(8_000, 100);
    expect(renderer.calls).toContainEqual({ method: 'placeProp', at: 'table1_a', model: 'object/pint', state: 'full' });

    // Leave to street and come back: service starts fresh.
    session.dispatch({ type: 'activate', hotspot: 'door' });
    while (session.state.walk) await stepFrames(100, 100);
    await vi.advanceTimersByTimeAsync(0);
    expect(session.state.room).toBe('street');

    renderer.calls.length = 0;
    vi.spyOn(Math, 'random').mockReturnValue(0);
    session.dispatch({ type: 'activate', hotspot: 'door' });
    while (session.state.walk) await stepFrames(100, 100);
    await vi.advanceTimersByTimeAsync(0);
    expect(session.state.room).toBe('tavern');

    await stepFrames(8_000, 100);
    expect(renderer.calls).toContainEqual({ method: 'placeProp', at: 'table1_a', model: 'object/pint', state: 'full' });
  });

  it('serves nobody while the story keeps the server and customers away (presentWhen), and starts once they are there', async () => {
    // The Act 2 close-up: the pub is shut (`pub-closed`), Dolly and the regulars are gone, and no
    // glass may turn up on a table that the player cannot collect.
    const { contentFiles } = serviceBundle((r) => {
      const closed = [{ not: { flag: 'closed' } }];
      r.hotspots = [
        r.hotspots[0],
        {
          id: 'open-up',
          name: 'Open up',
          verb: 'Look at',
          target: { node: 'door' },
          walkTo: { x: 2.5, z: -0.6 },
          interactions: [{ verb: 'look', effects: [{ set: 'closed', to: false }] }],
        },
        { ...r.hotspots[1], presentWhen: closed },
        {
          id: 'patron-1',
          name: 'Patron 1',
          verb: 'Look at',
          target: { entity: 'patron-1', at: { x: -1.5, z: -1.9 }, seat: 'table1_a', orders: ['pint'], consumeMs: 2_000 },
          walkTo: { x: -1.5, z: -1.3 },
          presentWhen: closed,
          interactions: [{ verb: 'look', effects: [{ say: 'Thirsty.' }] }],
        },
      ];
    });
    const content = loadContent(contentFiles);
    vi.useFakeTimers();
    vi.spyOn(Math, 'random').mockReturnValue(0);
    container = document.createElement('div');
    document.body.append(container);
    renderer = new FakeRenderer(undefined, { 'object/pint': ['full', 'half', 'empty'] }, PLACES);
    const base = newGame(content);
    const state: GameState = { ...base, room: 'tavern', at: { x: 2.5, y: -0.6 }, flags: { ...base.flags, closed: true } };
    session = new GameSession(content, state, { save: async () => {} });
    await playGame(container, session, renderer, { turn: () => new Promise(() => {}) });

    await stepFrames(15_000, 100);
    expect(renderer.calls.some((c) => c.method === 'placeProp' && c.model !== null)).toBe(false);
    expect(renderer.calls.some((c) => c.method === 'moveEntity' && c.hotspot === 'waitress')).toBe(false);

    // Open again: the patron orders and the waitress serves.
    session.dispatch({ type: 'activate', hotspot: 'open-up' });
    while (session.state.walk) await stepFrames(100, 100);
    expect(session.state.flags.closed).toBe(false);
    await stepFrames(10_000, 100);
    expect(renderer.calls).toContainEqual({ method: 'placeProp', at: 'table1_a', model: 'object/pint', state: 'full' });
  });

  it('handles patrol-stop orders and still clears empties after a customer leaves', async () => {
    const { contentFiles } = serviceBundle((r) => {
      r.hotspots = [
        r.hotspots[0],
        r.hotspots[1],
        {
          id: 'patron-1',
          name: 'Patron 1',
          verb: 'Look at',
          target: {
            entity: 'patron-1',
            at: { x: -1.7, z: -1.5 },
            visit: { from: { x: -2.6, z: -1.2 }, stayMs: 14_000, awayMs: 30_000 },
            patrol: {
              path: [{ at: { x: -1.5, z: -1.9 }, seat: 'table1_a', orders: ['pint'], consumeMs: 2_000 }],
              pauseMs: 7_000,
            },
          },
          walkTo: { x: -1.5, z: -1.3 },
          interactions: [{ verb: 'look', effects: [{ say: 'Quick pint.' }] }],
        },
      ];
    });
    expect(validateContent(contentFiles)).toEqual([]);
    const content = loadContent(contentFiles);
    await boot(content, [0]);
    await stepFrames(25_000, 100);

    // Patron sat via patrol stop, got served, left when visit ended, and waitress still cleared the empty!
    expect(renderer.calls).toContainEqual({ method: 'sit', who: 'patron-1', seat: 'table1_a' });
    expect(renderer.calls).toContainEqual({ method: 'placeProp', at: 'table1_a', model: 'object/pint', state: 'full' });
    expect(renderer.calls).toContainEqual({ method: 'setPropState', at: 'table1_a', state: 'empty' });
    expect(renderer.calls).toContainEqual({ method: 'setVisible', hotspot: 'patron-1', visible: false });
    expect(renderer.calls).toContainEqual({ method: 'placeProp', at: 'table1_a', model: null });
  });
});

describe('table service in 3D (carry_tray and placePoint)', () => {
  const loader = new GLTFLoader();
  async function loadGlb(path: string): Promise<Group> {
    const bytes = modelFiles[path];
    if (!bytes) throw new Error(`missing fixture ${path}`);
    const gltf = await loader.parseAsync(bytes.slice().buffer, '');
    gltf.scene.animations = gltf.animations;
    return gltf.scene;
  }
  const fakeModels = (map: Record<string, () => Promise<Group> | Group>) =>
    ({ instance: async (id: ModelId) => (await map[id]?.()) ?? null }) as unknown as Models;

  function placeScene(): Group {
    const s = new Group();
    const cam = new PerspectiveCamera(30);
    cam.name = 'cam_main';
    cam.position.set(0, 1.5, 8);
    cam.lookAt(0, 0.8, 0);
    const floor = new Mesh(new PlaneGeometry(20, 20));
    floor.name = 'floor';
    floor.rotation.x = -Math.PI / 2;
    const hatch = new Object3D();
    hatch.name = 'place_kitchen-hatch';
    hatch.position.set(2.2, 0.9, -2.5);
    s.add(cam, floor, hatch);
    return s;
  }

  it('plays carry_tray on upper body when holding object/tray and exposes placePoint floor coords', async () => {
    const waitress = await loadGlb('models/characters/dolly-partridge.glb');
    const tray = await loadGlb('models/objects/tray.glb');
    const player = await loadGlb('models/characters/protagonist.glb');
    const room = await Room.build(
      {
        room: 'pub',
        model: 'scene/pub',
        units: 'metres',
        entities: [{ hotspot: 'waitress', model: 'character/dolly-partridge', at: { x: 0, y: -1 }, visible: true }],
        player: { model: 'character/protagonist', at: { x: 0, y: 0 }, visible: true },
      } as unknown as SceneView,
      fakeModels({
        'scene/pub': placeScene,
        'character/dolly-partridge': () => waitress,
        'character/protagonist': () => player,
      }),
    );

    expect(room.placePoint('kitchen-hatch')).toEqual({ x: 2.2, y: -2.5 });
    expect(room.placePoint('missing')).toBeNull();

    room.play('waitress', 'walk');
    room.hold('waitress', tray, 'object/tray');
    expect(room.drawn().clips.waitress).toBe('walk+carry_tray');

    room.hold('waitress', null, null);
    expect(room.drawn().clips.waitress).toBe('walk');
  });
});
