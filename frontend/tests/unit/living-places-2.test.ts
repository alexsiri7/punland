import { AnimationClip, Group, Mesh, NumberKeyframeTrack, Object3D, PerspectiveCamera, PlaneGeometry } from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { playGame, sceneView } from '../../src/app/game';
import { GameSession } from '../../src/app/session';
import registryFile from '../../src/assets/models.json';
import { validateAssets } from '../../src/assets/validate';
import { type ContentFiles, loadContent, SUPPORTED_SCHEMA, validateContent } from '../../src/content';
import { type Content, type GameState, type ModelId, newGame, type ObjectId, SEATED_CLIPS } from '../../src/domain';
import type { SceneView } from '../../src/presentation/renderer';
import { Actor } from '../../src/presentation/three3d/actor';
import type { Models } from '../../src/presentation/three3d/models';
import { Room, stateNodesOf } from '../../src/presentation/three3d/room';
import { apply } from '../../src/rules';
import { CHARACTER, glb, type Model, scene } from '../fixtures/models/glb';
import { FakeRenderer } from './fakes/renderer';
import { modelFiles } from './support/files';

// Living places round 2 (#598, schema 1.56):
// 1. Room.props accept `presentWhen` conditions (evaluated on room entry and live in-room state changes).
// 2. Seated placements (`pose` or `clip`) and seated patrol stops (`seat` + `clip`) accept `eat`/`drink`/`chat`/`laugh`
//    (using clips from #589, falling back to `idle` / `sit` if missing).
// 3. `hold` effects and patrol stops accept a `state` for the held prop (validated against `state_<name>`).
// 4. Co-op street door hotspot (`door: true`, `target: { node: 'door' }`) works with `scene/co-op`'s `leaf_door`/`spawn_door`.
// 5. Online page sign (`scene/feed`) uses `{band}` substitution (`'the band'` fallback) and live followers.

type Json = Record<string, any>;

const BASKET_MODEL: Model = {
  boxes: [
    { name: 'state_full', from: [-0.15, 0, -0.15], size: [0.3, 0.25, 0.3], color: '#C8483B', material: 'wood' },
    { name: 'state_some', from: [-0.15, 0, -0.15], size: [0.3, 0.2, 0.3], color: '#E8A87C', material: 'wood' },
    { name: 'state_empty', from: [-0.15, 0, -0.15], size: [0.3, 0.15, 0.3], color: '#A0958A', material: 'wood' },
  ],
  empties: [{ name: 'anchor_grip', at: [0, 0.25, 0] }],
};

const PINT_MODEL: Model = {
  boxes: [
    { name: 'state_full', from: [-0.04, 0, -0.04], size: [0.08, 0.17, 0.08], color: '#E8B566', material: 'glass' },
    { name: 'state_half', from: [-0.04, 0, -0.04], size: [0.08, 0.17, 0.08], color: '#C99A54', material: 'glass' },
    { name: 'state_empty', from: [-0.04, 0, -0.04], size: [0.08, 0.17, 0.08], color: '#A0958A', material: 'glass' },
  ],
  empties: [{ name: 'anchor_grip', at: [0, 0.08, 0] }],
};

const LIVING_SCENE: Model = {
  ...scene(),
  empties: [
    { name: 'place_table-1', at: [-1, 0.74, -2] },
    { name: 'place_table-2', at: [1, 0.74, -2] },
    { name: 'place_till', at: [0, 0.85, -2] },
    { name: 'seat_stool-1', at: [-1, 0.5, -1.6] },
    { name: 'seat_stool-2', at: [1, 0.5, -1.6] },
  ],
};

function livingBundle(editRoom?: (room: Json) => void, extraFiles?: ContentFiles) {
  const room: Json = {
    world: 'w',
    model: 'scene/tavern',
    label: 'TAVERN',
    place: { verb: 'In', name: 'the tavern' },
    hint: 'Warm and busy.',
    start: { x: 0, z: -1 },
    walkable: [
      { x: -3, z: -3 },
      { x: 3, z: -3 },
      { x: 3, z: -0.5 },
      { x: -3, z: -0.5 },
    ],
    props: [
      { object: 'pint', at: 'table-1', state: 'full', presentWhen: [{ not: { flag: 'closing' } }] },
      { object: 'pint', at: 'table-1', state: 'empty', presentWhen: [{ flag: 'closing' }] },
      { object: 'pint', at: 'table-2', state: 'full', presentWhen: [{ not: { flag: 'closing' } }] },
    ],
    hotspots: [
      {
        id: 'door',
        name: 'Bell',
        verb: 'Ring',
        target: { node: 'door' },
        walkTo: { x: 0, z: -2 },
        interactions: [
          {
            verb: 'use',
            item: 'bell',
            effects: [{ set: 'closing', to: true }],
          },
          {
            verb: 'look',
            effects: [{ set: 'closing', to: true }],
          },
        ],
      },
      {
        id: 'regular',
        name: 'Regular',
        verb: 'Talk to',
        target: {
          entity: 'regular',
          at: { x: -1, z: -1.6 },
          seat: 'stool-1',
          pose: 'drink',
        },
        walkTo: { x: -1, z: -1 },
        interactions: [
          {
            verb: 'talk',
            effects: [
              { hold: 'basket', state: 'empty' },
              { changeStat: 'followers', by: 5 },
            ],
          },
        ],
      },
      {
        id: 'shopper',
        name: 'Shopper',
        verb: 'Look at',
        target: {
          entity: 'shopper',
          at: { x: 2, z: -2 },
          patrol: {
            path: [
              { at: { x: 1, z: -1.6 }, seat: 'stool-2', clip: 'eat' },
              { at: { x: 0, z: -2 }, hold: 'basket', state: 'empty' },
              { at: { x: 1.5, z: -2 }, hold: { object: 'basket', state: 'some' } },
              { at: { x: 0, z: -2 }, putDown: { object: 'basket', at: 'till' } },
            ],
            pauseMs: 500,
          },
        },
        walkTo: { x: 1.5, z: -1.2 },
        interactions: [{ verb: 'look', effects: [{ say: 'Browsing.' }] }],
      },
    ],
  };
  editRoom?.(room);
  const contentFiles: ContentFiles = {
    'content/worlds.json': { worlds: [{ id: 'w', name: 'World', start: 'tavern' }] },
    'content/items.json': { start: [], items: { bell: { name: 'Bell', noUse: 'Clang.' } } },
    'content/characters.json': {
      protagonist: { model: 'character/protagonist' },
      characters: [
        { id: 'regular', name: 'Regular', model: 'character/regular' },
        { id: 'shopper', name: 'Shopper', model: 'character/shopper' },
      ],
    },
    'content/objects.json': {
      objects: [
        { id: 'pint', name: 'Pint', model: 'object/pint' },
        { id: 'basket', name: 'Basket', model: 'object/basket' },
      ],
    },
    'content/stats.json': { stats: [{ id: 'followers', name: 'Followers', start: 0 }] },
    'content/acts.json': { acts: [{ id: '1', name: 'Act 1', goals: [{ id: 'g', name: 'Goal' }] }] },
    'content/rooms/tavern.json': room,
    ...extraFiles,
  };
  const registry = {
    models: [
      { id: 'scene/tavern', kind: 'scene', model3d: { file: 'models/scenes/tavern.glb', placeholder: false } },
      { id: 'character/protagonist', kind: 'character', model3d: { file: 'models/characters/protagonist.glb', placeholder: false } },
      { id: 'character/regular', kind: 'character', model3d: { file: 'models/characters/regular.glb', placeholder: false } },
      { id: 'character/shopper', kind: 'character', model3d: { file: 'models/characters/shopper.glb', placeholder: false } },
      { id: 'object/pint', kind: 'object', model3d: { file: 'models/objects/pint.glb', placeholder: false } },
      { id: 'object/basket', kind: 'object', model3d: { file: 'models/objects/basket.glb', placeholder: false } },
    ],
  };
  const files = {
    'models/scenes/tavern.glb': glb(LIVING_SCENE),
    'models/characters/protagonist.glb': glb(CHARACTER),
    'models/characters/regular.glb': glb(CHARACTER),
    'models/characters/shopper.glb': glb(CHARACTER),
    'models/objects/pint.glb': glb(PINT_MODEL),
    'models/objects/basket.glb': glb(BASKET_MODEL),
  };
  return { contentFiles, registry, files };
}

describe('schema 1.56 version', () => {
  it('sets SUPPORTED_SCHEMA to 1.56', () => {
    expect(SUPPORTED_SCHEMA.major).toBe(1);
    expect(SUPPORTED_SCHEMA.minor).toBeGreaterThanOrEqual(56);
  });
});

describe('living places round 2 validation (content & assets)', () => {
  it('accepts conditional room props, seated eat/drink/chat/laugh clips, and held prop states', () => {
    const { contentFiles, registry, files } = livingBundle();
    expect(validateContent(contentFiles)).toEqual([]);
    const content = loadContent(contentFiles);
    expect(validateAssets(registry, content, files)).toEqual([]);
  });

  it('accepts seated placements using clip alongside seat or pose: sit', () => {
    for (const clip of SEATED_CLIPS) {
      const { contentFiles } = livingBundle((r) => {
        r.hotspots[1].target = { entity: 'regular', at: { x: -1, z: -1.6 }, seat: 'stool-1', pose: 'sit', clip };
      });
      expect(validateContent(contentFiles)).toEqual([]);

      const { contentFiles: seatOnly } = livingBundle((r) => {
        r.hotspots[1].target = { entity: 'regular', at: { x: -1, z: -1.6 }, seat: 'stool-1', clip };
      });
      expect(validateContent(seatOnly)).toEqual([]);
    }
  });

  it('accepts conditional props followed by an unconditional fallback on the same place', () => {
    const { contentFiles } = livingBundle((r) => {
      r.props = [
        { object: 'pint', at: 'table-1', state: 'empty', presentWhen: [{ flag: 'closing' }] },
        { object: 'pint', at: 'table-1', state: 'full' },
      ];
    });
    expect(validateContent(contentFiles)).toEqual([]);
  });

  it.each<[string, (room: Json) => void, RegExp, RegExp]>([
    [
      'duplicate unconditional props on the same place',
      (r) => {
        r.props = [
          { object: 'pint', at: 'table-1', state: 'full' },
          { object: 'pint', at: 'table-1', state: 'empty' },
        ];
      },
      /props\[1\]\.at$/,
      /already has a prop/,
    ],
    [
      'conditional prop after an unconditional prop on the same place',
      (r) => {
        r.props = [
          { object: 'pint', at: 'table-1', state: 'full' },
          { object: 'pint', at: 'table-1', state: 'empty', presentWhen: [{ flag: 'closing' }] },
        ];
      },
      /props\[1\]\.at$/,
      /already has a prop/,
    ],
    [
      'presentWhen on patrol putDown',
      (r) => {
        r.hotspots[2].target.patrol.path[3].putDown.presentWhen = [{ flag: 'closing' }];
      },
      /putDown\.presentWhen$/,
      /goes only on a room's props/,
    ],
    [
      'non-seated clip on a placement',
      (r) => {
        r.hotspots[1].target = { entity: 'regular', at: { x: -1, z: -1.6 }, seat: 'stool-1', clip: 'use' };
      },
      /target\.clip$/,
      /eat or drink or chat or laugh/,
    ],
    [
      'seated clip on a standing placement without seat or pose sit',
      (r) => {
        r.hotspots[1].target = { entity: 'regular', at: { x: -1, z: -1.6 }, clip: 'drink' };
      },
      /target\.clip$/,
      /only on a seated placement/,
    ],
    [
      'non-seated clip on a seated patrol stop',
      (r) => {
        r.hotspots[2].target.patrol.path[0].clip = 'use';
      },
      /path\[0\]\.seat$/,
      /not at a stop with a clip/,
    ],
    [
      'patrol stop state without hold',
      (r) => {
        r.hotspots[2].target.patrol.path[0].state = 'empty';
      },
      /path\[0\]\.state$/,
      /goes only with hold/,
    ],
    [
      'patrol stop with both hold.state and sibling state',
      (r) => {
        r.hotspots[2].target.patrol.path[2].state = 'full';
      },
      /path\[2\]\.state$/,
      /use either hold\.state or state/,
    ],
    [
      'patrol stop hold object with unknown field',
      (r) => {
        r.hotspots[2].target.patrol.path[2].hold = { object: 'basket', state: 'some', extra: true };
      },
      /path\[2\]\.hold$/,
      /unknown field "extra"/,
    ],
    [
      'hold effect with invalid state name',
      (r) => {
        r.hotspots[1].interactions[0].effects[0].state = 'not valid';
      },
      /effects\[0\]\.state$/,
      /state_<name>/,
    ],
  ])('content validator refuses %s', (_, edit, field, message) => {
    const { contentFiles } = livingBundle(edit);
    expect(validateContent(contentFiles)).toContainEqual({
      file: 'content/rooms/tavern.json',
      field: expect.stringMatching(field),
      message: expect.stringMatching(message),
    });
  });

  it('asset validator refuses unknown held prop state on patrol stops, room effects, and conversations', () => {
    const badPatrol = livingBundle((r) => {
      r.hotspots[2].target.patrol.path[1].state = 'cracked';
    });
    expect(validateAssets(badPatrol.registry, loadContent(badPatrol.contentFiles), badPatrol.files)).toContainEqual({
      file: 'content/rooms/tavern.json',
      field: 'hotspots[id=shopper].target.patrol.path[1].state',
      message: expect.stringMatching(/"cracked" is not a state of public\/models\/objects\/basket\.glb/),
    });

    const badHoldObj = livingBundle((r) => {
      r.hotspots[2].target.patrol.path[2].hold = { object: 'basket', state: 'overflowing' };
    });
    expect(validateAssets(badHoldObj.registry, loadContent(badHoldObj.contentFiles), badHoldObj.files)).toContainEqual({
      file: 'content/rooms/tavern.json',
      field: 'hotspots[id=shopper].target.patrol.path[2].hold.state',
      message: expect.stringMatching(/"overflowing" is not a state/),
    });

    const badEffect = livingBundle((r) => {
      r.hotspots[1].interactions[0].effects[0].state = 'spilled';
    });
    expect(validateAssets(badEffect.registry, loadContent(badEffect.contentFiles), badEffect.files)).toContainEqual({
      file: 'content/rooms/tavern.json',
      field: 'hotspots[id=regular].interactions[0].effects[0].state',
      message: expect.stringMatching(/"spilled" is not a state/),
    });

    const badConv = livingBundle(undefined, {
      'content/conversations/check.json': {
        character: 'regular',
        entry: 'act',
        nodes: [{ id: 'act', type: 'action', effects: [{ hold: 'basket', state: 'torn' }], next: null }],
      },
    });
    expect(validateAssets(badConv.registry, loadContent(badConv.contentFiles), badConv.files)).toContainEqual({
      file: 'content/conversations/check.json',
      field: 'nodes[id=act].effects[0].state',
      message: expect.stringMatching(/"torn" is not a state/),
    });
  });
});

describe('living places round 2 runtime (rules & app)', () => {
  let container: HTMLElement;
  let renderer: FakeRenderer;
  let session: GameSession;

  afterEach(() => {
    container?.remove();
    vi.useRealTimers();
  });

  async function boot(content: Content, state: GameState = newGame(content)) {
    vi.useFakeTimers();
    container = document.createElement('div');
    document.body.append(container);
    renderer = new FakeRenderer(undefined, {}, {
      'table-1': { x: -1, y: -2 },
      'table-2': { x: 1, y: -2 },
      till: { x: 0, y: -2 },
    });
    session = new GameSession(content, state, { save: async () => {} });
    await playGame(container, session, renderer, { turn: () => new Promise(() => {}) });
  }

  async function stepFrames(ms: number, each = 100) {
    for (let t = 0; t < ms; t += each) {
      renderer.step(each);
      await vi.advanceTimersByTimeAsync(0);
    }
  }

  it('places only props whose presentWhen holds on entry, and swaps/removes them live when flags change', async () => {
    const { contentFiles } = livingBundle((r) => {
      // Disable patrol so only room.props act on table-1 / table-2.
      delete r.hotspots[2].target.patrol;
    });
    const content = loadContent(contentFiles);
    await boot(content);

    // Before closing: both table-1 and table-2 have full pints.
    const initial = renderer.calls.filter((c) => c.method === 'placeProp');
    expect(initial).toEqual([
      { method: 'placeProp', at: 'table-1', model: 'object/pint', state: 'full' },
      { method: 'placeProp', at: 'table-2', model: 'object/pint', state: 'full' },
    ]);

    // Trigger closing flag in-room by clicking the bell hotspot.
    renderer.calls.length = 0;
    session.dispatch({ type: 'activate', hotspot: 'door' });
    await stepFrames(3000);

    // table-1 swaps from full to empty; table-2 (no closing fallback) is removed.
    const afterClosing = renderer.calls.filter((c) => c.method === 'placeProp');
    expect(afterClosing).toEqual([
      { method: 'placeProp', at: 'table-1', model: 'object/pint', state: 'empty' },
      { method: 'placeProp', at: 'table-2', model: null },
    ]);

    // Entering the room with `closing: true` already set places only the empty pint at table-1.
    container.remove();
    const closedState: GameState = { ...newGame(content), flags: { closing: true } };
    await boot(content, closedState);
    expect(renderer.calls.filter((c) => c.method === 'placeProp')).toEqual([
      { method: 'placeProp', at: 'table-1', model: 'object/pint', state: 'empty' },
    ]);
  });

  it('emits state on held events and forwards it to renderer.hold and patrol stops', async () => {
    const { contentFiles } = livingBundle();
    const content = loadContent(contentFiles);

    // Rules: hold effect emits `state` on `held` event.
    let step = apply(content, { ...newGame(content), at: { x: -1, y: -1 } }, { type: 'activate', hotspot: 'regular' });
    const ruleEvents = [...step.events];
    for (let i = 0; i < 100 && step.state.walk; i++) {
      step = apply(content, step.state, { type: 'tick', dtMs: 100 });
      ruleEvents.push(...step.events);
    }
    expect(ruleEvents).toContainEqual({
      type: 'held',
      who: 'player',
      model: 'object/basket',
      object: 'basket' as ObjectId,
      state: 'empty',
    });

    // App: forwards held state and live followers update on statChanged.
    await boot(content, { ...newGame(content), at: { x: -1, y: -1 } });
    renderer.calls.length = 0;
    session.dispatch({ type: 'activate', hotspot: 'regular' });
    await stepFrames(2000);
    expect(renderer.calls).toContainEqual({ method: 'hold', who: 'player', model: 'object/basket', state: 'empty' });
    expect(renderer.calls).toContainEqual({
      method: 'setPage',
      page: { followers: 5, posts: 0, likes: 5, faces: ['character/protagonist'], wears: [] },
    });

    // Patrol: seated eat clip plays without turning away, then holds basket empty -> some -> putDown preserving 'some'.
    await stepFrames(15_000);
    const shopperSits = renderer.calls.filter((c) => c.method === 'sit' && c.who === 'shopper');
    const shopperEats = renderer.calls.filter((c) => c.method === 'play' && c.who === 'shopper' && c.clip === 'eat');
    const shopperTurns = renderer.calls.filter((c) => c.method === 'turn' && c.hotspot === 'shopper');
    expect(shopperSits).toContainEqual({ method: 'sit', who: 'shopper', seat: 'stool-2' });
    expect(shopperEats.length).toBeGreaterThan(0);
    // Seated eat clip never turns the seated character away to Math.PI.
    expect(shopperTurns).toEqual([]);

    const shopperHolds = renderer.calls.filter((c) => c.method === 'hold' && c.who === 'shopper');
    expect(shopperHolds).toContainEqual({ method: 'hold', who: 'shopper', model: 'object/basket', state: 'empty' });
    expect(shopperHolds).toContainEqual({ method: 'hold', who: 'shopper', model: 'object/basket', state: 'some' });
    // putDown without explicit state carries forward the held prop's 'some' state!
    expect(renderer.calls).toContainEqual({ method: 'placeProp', at: 'till', model: 'object/basket', state: 'some' });
  });

  it('builds SceneView with seated clip from pose or clip and live followers', () => {
    const { contentFiles } = livingBundle((r) => {
      r.hotspots[1].target = { entity: 'regular', at: { x: -1, z: -1.6 }, seat: 'stool-1', clip: 'chat' };
    });
    const content = loadContent(contentFiles);
    const state: GameState = { ...newGame(content), stats: { followers: 17 } };
    const view = sceneView(new GameSession(content, state, { save: async () => {} }));
    expect(view.page?.followers).toBe(17);
    expect(view.entities.find((e) => e.hotspot === 'regular')).toMatchObject({ seat: 'stool-1', pose: 'chat' });
  });
});

describe('living places round 2 in 3D (seated clips, held basket state, co-op door, feed sign)', () => {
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

  function minimalModel(...clips: string[]): Group {
    const group = new Group();
    const torso = new Group();
    torso.name = 'torso';
    group.add(torso);
    group.animations = clips.map(
      (name) => new AnimationClip(name, 1, [new NumberKeyframeTrack('torso.position[y]', [0, 1], [0, 1])]),
    );
    return group;
  }

  function seatScene(): Group {
    const s = new Group();
    const cam = new PerspectiveCamera(30);
    cam.name = 'cam_main';
    cam.position.set(0, 1.5, 8);
    cam.lookAt(0, 0.8, 0);
    const floor = new Mesh(new PlaneGeometry(20, 20));
    floor.name = 'floor';
    floor.rotation.x = -Math.PI / 2;
    const stool = new Object3D();
    stool.name = 'seat_stool';
    stool.position.set(0, 0.5, -1);
    s.add(cam, floor, stool);
    return s;
  }

  it('plays eat, drink and chat over sit on seated extras, switches to talk and resumes, and falls back to idle if missing', async () => {
    for (const clip of ['eat', 'drink', 'chat'] as const) {
      const extra = await loadGlb('models/characters/extra-leek.glb');
      const player = await loadGlb('models/characters/protagonist.glb');
      const r = await Room.build(
        {
          room: 'pub',
          model: 'scene/pub',
          units: 'metres',
          entities: [{ hotspot: 'regular', model: 'character/extra-leek', at: { x: 0, y: -1 }, seat: 'stool', pose: clip, visible: true }],
          player: { model: 'character/protagonist', at: { x: 0, y: 0 }, visible: true },
        } as unknown as SceneView,
        fakeModels({
          'scene/pub': seatScene,
          'character/extra-leek': () => extra,
          'character/protagonist': () => player,
        }),
      );
      expect(r.drawn().clips.regular).toBe(`sit+${clip}`);
      // Spoken to: stays seated, talks over sit, then returns to sit+<clip>.
      r.play('regular', 'talk');
      expect(r.drawn().clips.regular).toBe('sit+talk');
      r.play('regular', 'idle');
      expect(r.drawn().clips.regular).toBe(`sit+${clip}`);
    }

    // Patrol stop: sitting down then playing `drink` transitions sit_down -> sit+drink.
    const fox = await loadGlb('models/characters/extra-fox.glb');
    const player = await loadGlb('models/characters/protagonist.glb');
    const r = await Room.build(
      {
        room: 'pub',
        model: 'scene/pub',
        units: 'metres',
        entities: [{ hotspot: 'fox', model: 'character/extra-fox', at: { x: 0, y: -1 }, visible: true }],
        player: { model: 'character/protagonist', at: { x: 0, y: 0 }, visible: true },
      } as unknown as SceneView,
      fakeModels({
        'scene/pub': seatScene,
        'character/extra-fox': () => fox,
        'character/protagonist': () => player,
      }),
    );
    r.sit('fox', 'stool');
    r.play('fox', 'drink');
    expect(r.drawn().clips.fox).toBe('sit_down');
    for (let i = 0; i < 30; i++) r.animate(50);
    expect(r.drawn().clips.fox).toBe('sit+drink');

    // Missing clip fallback: model lacking eat/drink/chat/sit falls back cleanly to idle.
    const actor = new Actor(minimalModel('idle', 'walk'), 'drink');
    expect(actor.clip).toBe('idle');
    actor.play('eat');
    expect(actor.clip).toBe('idle');
    actor.play('chat');
    expect(actor.clip).toBe('idle');
  });

  it('shows the requested state on a held basket (empty instead of default full)', async () => {
    const basket = await loadGlb('models/objects/basket.glb');
    const shopper = await loadGlb('models/characters/extra-badger.glb');
    const player = await loadGlb('models/characters/protagonist.glb');
    const r = await Room.build(
      {
        room: 'co-op',
        model: 'scene/co-op',
        units: 'metres',
        entities: [{ hotspot: 'shopper', model: 'character/extra-badger', at: { x: 0, y: -1 }, visible: true }],
        player: { model: 'character/protagonist', at: { x: 0, y: 0 }, visible: true },
      } as unknown as SceneView,
      fakeModels({
        'scene/co-op': seatScene,
        'character/extra-badger': () => shopper,
        'character/protagonist': () => player,
      }),
    );
    r.hold('shopper', basket, 'object/basket', 'empty');
    const states = Object.fromEntries(stateNodesOf(basket).map((v) => [v.name, v.node.visible]));
    expect(states).toEqual({ full: false, some: false, empty: true });
  });

  it('supports co-op street door (door: true) with co-op.glb leaf_door and spawn_door', async () => {
    const contentFiles: ContentFiles = {
      'content/worlds.json': { worlds: [{ id: 'street', name: 'Street', start: 'co-op' }] },
      'content/items.json': { start: [], items: {} },
      'content/characters.json': {
        protagonist: { model: 'character/protagonist' },
        characters: [{ id: 'shopper', name: 'Shopper', model: 'character/extra-badger' }],
      },
      'content/objects.json': { objects: [{ id: 'basket', name: 'Basket', model: 'object/basket' }] },
      'content/stats.json': { stats: [] },
      'content/acts.json': { acts: [{ id: '1', name: 'Act 1', goals: [{ id: 'g', name: 'Goal' }] }] },
      'content/rooms/co-op.json': {
        world: 'street',
        model: 'scene/co-op',
        label: 'THE CO-OP',
        place: { verb: 'Inside', name: 'The Co-op' },
        hint: 'Fresh vegetables.',
        start: { x: 0, z: -1 },
        walkable: [
          { x: -3.4, z: -3.2 },
          { x: 3.4, z: -3.2 },
          { x: 3.4, z: -0.4 },
          { x: -3.4, z: -0.4 },
        ],
        hotspots: [
          {
            id: 'street-door',
            name: 'High Street',
            verb: 'Go out',
            target: { node: 'door' },
            walkTo: { x: -3.1, z: -2.6 },
            door: true,
            interactions: [{ verb: 'go', effects: [{ say: 'Out to the High Street.' }] }],
          },
          {
            id: 'shopper',
            name: 'Shopper',
            verb: 'Look at',
            target: {
              entity: 'shopper',
              at: { x: -1, z: -2 },
              visit: { via: 'street-door', stayMs: 10_000, awayMs: 5_000 },
            },
            walkTo: { x: -1, z: -1.4 },
            interactions: [{ verb: 'look', effects: [{ say: 'Picking up groceries.' }] }],
          },
        ],
      },
    };
    expect(validateContent(contentFiles)).toEqual([]);
    const content = loadContent(contentFiles);
    expect(validateAssets(registryFile, content, modelFiles)).toEqual([]);

    // 3D: shopper enters through co-op.glb's spawn_door and swings leaf_door open.
    const coopScene = await loadGlb('models/scenes/co-op.glb');
    const shopper = await loadGlb('models/characters/extra-badger.glb');
    const player = await loadGlb('models/characters/protagonist.glb');
    const leaf = coopScene.getObjectByName('leaf_door')!;
    const spawn = coopScene.getObjectByName('spawn_door')!;
    expect(leaf).toBeTruthy();
    expect(spawn).toBeTruthy();

    const r = await Room.build(
      {
        room: 'co-op',
        model: 'scene/co-op',
        units: 'metres',
        entities: [
          { hotspot: 'street-door', node: 'door', visible: true },
          { hotspot: 'shopper', model: 'character/extra-badger', at: { x: -1, y: -2 }, visible: false },
        ],
        player: { model: 'character/protagonist', at: { x: 0, y: -1 }, visible: true },
      } as unknown as SceneView,
      fakeModels({
        'scene/co-op': () => coopScene,
        'character/extra-badger': () => shopper,
        'character/protagonist': () => player,
      }),
    );
    expect(r.drawn().doors).toEqual([]);
    r.through('shopper', 'street-door', 'in', [{ x: -3.1, y: -2.6 }], 1500);
    expect(shopper.visible).toBe(true);
    expect(shopper.position.z).toBeCloseTo(spawn.position.z, 3);
    r.animate(400);
    expect(r.drawn().doors).toEqual(['street-door']);
    expect(Math.abs(leaf.rotation.y)).toBeGreaterThan(1.4);
  });

  it('hides static [BAND NAME] and 0 FOLLOWERS · 0 POSTS on feed.glb, showing {band} fallback and live page stats', async () => {
    const feedScene = await loadGlb('models/scenes/feed.glb');
    const player = await loadGlb('models/characters/protagonist.glb');
    const r = await Room.build(
      {
        room: 'feed',
        model: 'scene/feed',
        units: 'metres',
        entities: [{ hotspot: 'page', node: 'page', visible: true }],
        player: { model: 'character/protagonist', at: { x: -2, y: -0.4 }, visible: true },
        page: { followers: 0, posts: 0, faces: ['character/protagonist'] },
      } as unknown as SceneView,
      fakeModels({
        'scene/feed': () => feedScene,
        'character/protagonist': () => player,
      }),
    );

    // Unnamed: uses withBandName fallback ("the band") and hides both static meshes.
    expect(r.feedSign).toEqual({
      band: 'THE BAND',
      sub: '0 FOLLOWERS · 0 POSTS',
      bandNodeVisible: false,
      subNodeVisible: false,
    });
    // The static "0" on the like counter gives way to the page's likes: none yet.
    expect(r.likeCount).toBe('0');

    // Updating band name and page stats updates both lines live.
    r.setBandName('The Alley Cats');
    await r.setPage({ followers: 1, posts: 0 }, []);
    expect(r.feedSign).toEqual({
      band: 'THE ALLEY CATS',
      sub: '1 FOLLOWER · 0 POSTS',
      bandNodeVisible: false,
      subNodeVisible: false,
    });

    await r.setPage({ followers: 250, posts: 3 }, []);
    expect(r.feedSign?.sub).toBe('250 FOLLOWERS · 3 POSTS');
    // The like counter follows the page too: every follower likes the page and each post.
    expect(r.likeCount).toBe('1000');
    await r.setPage({ followers: 4000, posts: 4 }, []);
    expect(r.likeCount).toBe('20.0K');
    await r.setPage({ followers: 250, posts: 3 }, []);

    // Clearing band name reverts to "THE BAND", never the static "[BAND NAME]" mesh.
    r.setBandName(null);
    expect(r.feedSign).toEqual({
      band: 'THE BAND',
      sub: '250 FOLLOWERS · 3 POSTS',
      bandNodeVisible: false,
      subNodeVisible: false,
    });
  });
});
