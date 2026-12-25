import { afterEach, describe, expect, it, vi } from 'vitest';
import { playGame } from '../../src/app/game';
import { GameSession } from '../../src/app/session';
import { validateAssets } from '../../src/assets/validate';
import { type ContentFiles, loadContent, readContent, validateContent } from '../../src/content';
import {
  type Content,
  emptyProps,
  type GameState,
  type ModelId,
  newGame,
  type ObjectId,
  placeFills,
  type PlaceId,
  putProp,
  setPropState,
  stepProps,
  takeProp,
} from '../../src/domain';
import { apply } from '../../src/rules';
import { CHARACTER, glb, type Model, scene } from '../fixtures/models/glb';
import { FakeRenderer } from './fakes/renderer';
import { edited, editedRoom } from './fixtures/content';

// Scenes spec, "Props on places and states" (#581, schema 1.45): props placed on `place_<id>`
// nodes stay where they are put, change `state_<name>` variants explicitly or after `afterMs`
// (passing through `half` halfway if the model has it), and reset on room re-entry.

const PLATE = 'plate' as ObjectId;
const PLATE_MODEL = 'object/plate' as ModelId;

describe('placed props and states (domain)', () => {
  it('puts, takes and replaces props immutably', () => {
    const empty = emptyProps();
    expect(takeProp(empty, 'hatch')).toEqual({ props: empty, taken: null });

    const one = putProp(empty, 'hatch', { object: PLATE, model: PLATE_MODEL, state: 'full' });
    expect(empty).toEqual({});
    expect(one.hatch).toEqual({ object: PLATE, model: PLATE_MODEL, state: 'full', elapsedMs: 0 });

    const taken = takeProp(one, 'hatch');
    expect(taken.taken).toEqual(one.hatch);
    expect(taken.props).toEqual({});
  });

  it('transitions deterministically from full to half to empty when the model has half', () => {
    let table = putProp(emptyProps(), 'table-1', {
      object: PLATE,
      model: PLATE_MODEL,
      state: 'full',
      becomes: 'empty',
      afterMs: 40_000,
    });
    const hasHalf = (model: ModelId, state: string) => model === PLATE_MODEL && state === 'half';

    // Before halfway: no change.
    let step = stepProps(table, 19_999, hasHalf);
    table = step.props;
    expect(step.changes).toEqual([]);
    expect(table['table-1']?.state).toBe('full');

    // At halfway (20 s): transitions to half.
    step = stepProps(table, 1, hasHalf);
    table = step.props;
    expect(step.changes).toEqual([{ at: 'table-1', state: 'half' }]);
    expect(table['table-1']?.state).toBe('half');

    // Between half and full duration: stays half without re-emitting.
    step = stepProps(table, 10_000, hasHalf);
    table = step.props;
    expect(step.changes).toEqual([]);
    expect(table['table-1']?.state).toBe('half');

    // At 40 s: transitions to empty and stops ticking.
    step = stepProps(table, 10_000, hasHalf);
    table = step.props;
    expect(step.changes).toEqual([{ at: 'table-1', state: 'empty' }]);
    expect(table['table-1']?.state).toBe('empty');
    expect(table['table-1']?.becomes).toBeUndefined();

    // Further time produces no changes.
    step = stepProps(table, 60_000, hasHalf);
    expect(step.changes).toEqual([]);
  });

  it('skips half when the model has no state_half', () => {
    let table = putProp(emptyProps(), 'table-1', {
      object: PLATE,
      model: PLATE_MODEL,
      becomes: 'empty',
      afterMs: 10_000,
    });
    const noHalf = () => false;

    let step = stepProps(table, 6_000, noHalf);
    table = step.props;
    expect(step.changes).toEqual([]);

    step = stepProps(table, 4_000, noHalf);
    table = step.props;
    expect(step.changes).toEqual([{ at: 'table-1', state: 'empty' }]);
  });

  it('explicit setPropState cancels any pending becomes timer', () => {
    const start = putProp(emptyProps(), 'table-1', {
      object: PLATE,
      model: PLATE_MODEL,
      state: 'full',
      becomes: 'empty',
      afterMs: 10_000,
    });
    const set = setPropState(start, 'table-1', 'empty');
    expect(set.changed).toBe(true);
    expect(set.props['table-1']?.state).toBe('empty');
    expect(set.props['table-1']?.becomes).toBeUndefined();
    // Advancing past halfway does not revert to half.
    expect(stepProps(set.props, 5_000, () => true).changes).toEqual([]);
    // Setting the same state again reports unchanged.
    expect(setPropState(set.props, 'table-1', 'empty').changed).toBe(false);
    // Setting a state on an empty place reports unchanged.
    expect(setPropState(emptyProps(), 'table-1', 'empty').changed).toBe(false);
  });

  it('jumps directly to target state if a single step exceeds afterMs', () => {
    const start = putProp(emptyProps(), 'table-1', {
      object: PLATE,
      model: PLATE_MODEL,
      state: 'full',
      becomes: 'empty',
      afterMs: 10_000,
    });
    const step = stepProps(start, 25_000, () => true);
    expect(step.changes).toEqual([{ at: 'table-1', state: 'empty' }]);
    expect(step.props['table-1']?.state).toBe('empty');
  });
});

/** Minimal self-contained game + GLBs for content and asset validation tests. */
const PLATE_GLB_MODEL: Model = {
  boxes: [
    { name: 'state_full', from: [-0.15, 0, -0.15], size: [0.3, 0.1, 0.3], color: '#F2E3C6', material: 'ceramic' },
    { name: 'state_half', from: [-0.15, 0, -0.15], size: [0.3, 0.06, 0.3], color: '#E8A87C', material: 'ceramic' },
    { name: 'state_empty', from: [-0.15, 0, -0.15], size: [0.3, 0.03, 0.3], color: '#A0958A', material: 'ceramic' },
  ],
  empties: [{ name: 'anchor_grip', at: [0, 0.05, 0] }],
};

const SCENE_WITH_PLACES: Model = {
  ...scene(),
  empties: [
    { name: 'place_hatch', at: [-1, 0.9, -2] },
    { name: 'place_table-1', at: [1, 0.8, -2] },
    { name: 'place_shelf', at: [2, 0.8, -2] },
  ],
};

type Json = Record<string, any>;

function testBundle(editRoom?: (room: Json) => void) {
  const room: Json = {
    world: 'w',
    model: 'scene/cafe',
    label: 'CAFE',
    place: { verb: 'In', name: 'the cafe' },
    hint: 'Test room.',
    start: { x: 0, z: -1 },
    walkable: [
      { x: -3, z: -3 },
      { x: 3, z: -3 },
      { x: 3, z: -0.5 },
      { x: -3, z: -0.5 },
    ],
    props: [{ object: 'plate', at: 'hatch', state: 'full' }],
    hotspots: [
      {
        id: 'door',
        name: 'Door',
        verb: 'Look at',
        target: { node: 'door' },
        walkTo: { x: 0, z: -2 },
        interactions: [{ verb: 'look', effects: [{ propState: 'empty', at: 'table-1' }] }],
      },
      {
        id: 'waitress',
        name: 'Waitress',
        verb: 'Talk to',
        target: {
          entity: 'waitress',
          at: { x: -2, z: -2 },
          patrol: {
            path: [
              { at: { x: -1, z: -2 }, pickUp: 'hatch' },
              { at: { x: 1, z: -2 }, putDown: { object: 'plate', at: 'table-1', becomes: 'empty', afterMs: 40_000 } },
              { at: { x: 1.5, z: -2 }, propState: { state: 'half', at: 'table-1' } },
            ],
            pauseMs: 500,
          },
        },
        walkTo: { x: -1.5, z: -1.5 },
        interactions: [{ verb: 'look', effects: [{ say: 'Busy.' }] }],
      },
    ],
  };
  editRoom?.(room);
  const contentFiles: ContentFiles = {
    'content/worlds.json': { worlds: [{ id: 'w', name: 'World', start: 'cafe' }] },
    'content/items.json': { start: [], items: {} },
    'content/characters.json': {
      protagonist: { model: 'character/protagonist' },
      characters: [{ id: 'waitress', name: 'Waitress', model: 'character/waitress' }],
    },
    'content/objects.json': {
      objects: [
        { id: 'plate', name: 'Plate', model: 'object/plate' },
        { id: 'cup', name: 'Cup', model: 'object/cup' },
      ],
    },
    'content/stats.json': { stats: [] },
    'content/acts.json': { acts: [{ id: '1', name: 'Act 1', goals: [{ id: 'g', name: 'Goal' }] }] },
    'content/rooms/cafe.json': room,
  };
  const registry = {
    models: [
      { id: 'scene/cafe', kind: 'scene', model3d: { file: 'models/scenes/cafe.glb', placeholder: false } },
      { id: 'character/protagonist', kind: 'character', model3d: { file: 'models/characters/protagonist.glb', placeholder: false } },
      { id: 'character/waitress', kind: 'character', model3d: { file: 'models/characters/waitress.glb', placeholder: false } },
      { id: 'object/plate', kind: 'object', model3d: { file: 'models/objects/plate.glb', placeholder: false } },
      { id: 'object/cup', kind: 'object', model3d: { file: 'models/objects/cup.glb', placeholder: false } },
    ],
  };
  const files = {
    'models/scenes/cafe.glb': glb(SCENE_WITH_PLACES),
    'models/characters/protagonist.glb': glb(CHARACTER),
    'models/characters/waitress.glb': glb(CHARACTER),
    'models/objects/plate.glb': glb(PLATE_GLB_MODEL),
    'models/objects/cup.glb': glb(PLATE_GLB_MODEL),
  };
  return { contentFiles, registry, files };
}

/** A plate to pick up, standing on a table of the scene (schema 1.71). */
function plateOnTable(target: Json = {}): Json {
  return {
    id: 'plate-on-table',
    name: 'Plate',
    verb: 'Pick up',
    target: { entity: 'plate', at: { x: 1, z: -1 }, place: 'table-1', state: 'empty', ...target },
    walkTo: { x: 1, z: -0.5 },
    interactions: [{ verb: 'pickup', effects: [{ say: 'Mine.' }] }],
  };
}

describe('places and prop states (content & asset validation)', () => {
  it('accepts an object hotspot standing on a place in a state (schema 1.71)', () => {
    const { contentFiles, registry, files } = testBundle((r) => r.hotspots.push(plateOnTable()));
    expect(validateContent(contentFiles)).toEqual([]);
    const loaded = loadContent(contentFiles);
    expect(loaded.rooms['cafe']!.hotspots.find((h) => h.id === 'plate-on-table')!.target).toMatchObject({ place: 'table-1', state: 'empty' });
    expect(validateAssets(registry, loaded, files)).toEqual([]);
  });

  it('refuses a state on a hotspot that places a character (schema 1.71)', () => {
    const { contentFiles } = testBundle((r) => (r.hotspots[1].target.state = 'empty'));
    expect(validateContent(contentFiles)).toContainEqual({
      file: 'content/rooms/cafe.json',
      field: expect.stringMatching(/target\.state$/),
      message: expect.stringMatching(/only a hotspot that places an object/),
    });
  });

  it('accepts valid room props, patrol pickUp/putDown/propState, and propState effects', () => {
    const { contentFiles, registry, files } = testBundle();
    expect(validateContent(contentFiles)).toEqual([]);
    const loaded = loadContent(contentFiles);
    expect(validateAssets(registry, loaded, files)).toEqual([]);
  });

  it.each<[string, (room: Json) => void, RegExp, RegExp]>([
    ['a duplicate place in room props', (r) => r.props.push({ object: 'plate', at: 'hatch' }), /props\[1\]\.at$/, /already has a prop/],
    ['becomes without afterMs', (r) => (r.props[0].becomes = 'empty'), /props\[0\]\.afterMs$/, /required with becomes/],
    ['afterMs without becomes', (r) => (r.props[0].afterMs = 1000), /props\[0\]\.afterMs$/, /only with becomes/],
    ['afterMs of 0', (r) => Object.assign(r.props[0], { becomes: 'empty', afterMs: 0 }), /props\[0\]\.afterMs$/, /more than 0/],
    ['a putDown at a stop that also holds', (r) => (r.hotspots[1].target.patrol.path[1].hold = 'plate'), /path\[1\]\.putDown$/, /also holds/],
    ['a pickUp at a stop that also puts away', (r) => (r.hotspots[1].target.patrol.path[0].putAway = true), /path\[0\]\.pickUp$/, /also holds or puts away/],
    ['a bad place id with spaces', (r) => (r.hotspots[1].target.patrol.path[0].pickUp = 'table 1'), /path\[0\]\.pickUp$/, /place_<id>/],
    ['a putDown of something other than it holds', (r) => (r.hotspots[1].target.patrol.path[0] = { at: { x: -1, z: -2 }, hold: 'cup' }), /path\[1\]\.putDown\.object$/, /holding "cup"/],
    ['a putDown of something other than it picked up', (r) => (r.props[0].object = 'cup'), /path\[1\]\.putDown\.object$/, /holding "cup"/],
    ['a putDown of something other than the lap before left in its hands', (r) => (r.hotspots[1].target.patrol.path = [r.hotspots[1].target.patrol.path[1], { at: { x: -1, z: -2 }, hold: 'cup' }]), /path\[0\]\.putDown\.object$/, /holding "cup"/],
    ['a putDown in a pool of something another of its stops holds', (r) => (r.hotspots[1].target.patrol.path = [{ pick: 2, from: [{ at: { x: -1, z: -2 }, hold: 'cup' }, r.hotspots[1].target.patrol.path[1]] }]), /path\[0\]\.from\[1\]\.putDown\.object$/, /holding "cup"/],
    ['a putDown of what it may not have found to pick up, holding something else', (r) => r.hotspots[1].target.patrol.path.unshift({ at: { x: -2, z: -2 }, hold: 'cup' }), /path\[2\]\.putDown\.object$/, /holding "cup"/],
    ['a bad state name with spaces', (r) => (r.hotspots[0].interactions[0].effects[0].propState = 'all gone'), /effects\[0\]\.propState$/, /state_<name>/],
  ])('content validator refuses %s', (_, edit, field, message) => {
    const { contentFiles } = testBundle(edit);
    expect(validateContent(contentFiles)).toContainEqual({
      file: 'content/rooms/cafe.json',
      field: expect.stringMatching(field),
      message: expect.stringMatching(message),
    });
  });

  it.each<[string, (room: Json) => void, RegExp, RegExp]>([
    ['a room prop place the scene lacks', (r) => (r.props[0].at = 'nowhere'), /^props\[0\]\.at$/, /not a place of/],
    ['a patrol pickUp place the scene lacks', (r) => (r.hotspots[1].target.patrol.path[0].pickUp = 'shelf-9'), /path\[0\]\.pickUp$/, /not a place of/],
    ['a patrol putDown place the scene lacks', (r) => (r.hotspots[1].target.patrol.path[1].putDown.at = 'table-9'), /path\[1\]\.putDown\.at$/, /not a place of/],
    ['an effect propState place the scene lacks', (r) => (r.hotspots[0].interactions[0].effects[0].at = 'bar-top'), /effects\[0\]\.at$/, /not a place of/],
    ['a room prop state the object model lacks', (r) => (r.props[0].state = 'broken'), /^props\[0\]\.state$/, /not a state of/],
    ['a putDown becomes state the object model lacks', (r) => (r.hotspots[1].target.patrol.path[1].putDown.becomes = 'cracked'), /path\[1\]\.putDown\.becomes$/, /not a state of/],
    ['a stop propState the object model lacks', (r) => (r.hotspots[1].target.patrol.path[2].propState.state = 'melted'), /path\[2\]\.propState\.state$/, /not a state of/],
    ['an effect propState the object model lacks', (r) => (r.hotspots[0].interactions[0].effects[0].propState = 'melted'), /effects\[0\]\.propState$/, /not a state of/],
    ['a propState on a place nothing is put on', (r) => (r.hotspots[0].interactions[0].effects[0].at = 'shelf'), /effects\[0\]\.propState$/, /nothing is ever put on "shelf"/],
    ["a propState in a song's onWritten", (r) => (r.onStart = [{ effects: [{ compose: 1, essentials: ['plate'], spots: [{ x: 0, z: -2 }], onWritten: [{ propState: 'melted', at: 'table-1' }] }] }]), /onStart\[0\]\.effects\[0\]\.onWritten\[0\]\.propState$/, /not a state of/],
    ['an object hotspot place the scene lacks (schema 1.71)', (r) => r.hotspots.push(plateOnTable({ place: 'shelf-9' })), /plate-on-table\]\.target\.place$/, /not a place of/],
    ['an object hotspot state the model lacks (schema 1.71)', (r) => r.hotspots.push(plateOnTable({ state: 'melted' })), /plate-on-table\]\.target\.state$/, /not a state of/],
  ])('asset validator refuses %s', (_, edit, field, message) => {
    const { contentFiles, registry, files } = testBundle(edit);
    const loaded = loadContent(contentFiles);
    expect(validateAssets(registry, loaded, files)).toContainEqual({
      file: 'content/rooms/cafe.json',
      field: expect.stringMatching(field),
      message: expect.stringMatching(message),
    });
  });
});

describe("a patroller's hands (content validation)", () => {
  const warningsOf = (edit?: (room: Json) => void) => {
    const { issues, warnings } = readContent(testBundle(edit).contentFiles);
    expect(issues).toEqual([]);
    return warnings.filter(({ field }) => field.includes('.patrol.'));
  };

  it('has nothing to say of a plate picked up and put down', () => {
    expect(warningsOf()).toEqual([]);
  });

  it('has nothing to say of a pool that picks up once and puts down after it', () => {
    expect(
      warningsOf((r) => {
        const [pickUp, putDown, rest] = r.hotspots[1].target.patrol.path;
        r.hotspots[1].target.patrol.path = [{ pick: 2, from: [pickUp, { at: { x: 0, z: -2 } }] }, putDown, rest];
      }),
    ).toEqual([]);
  });

  it('warns of a putDown with empty hands', () => {
    expect(warningsOf((r) => delete r.hotspots[1].target.patrol.path[0].pickUp)).toEqual([
      { file: 'content/rooms/cafe.json', field: expect.stringMatching(/path\[1\]\.putDown$/), message: expect.any(String) },
    ]);
  });

  it('warns of a pickUp with something still in its hands', () => {
    expect(warningsOf((r) => r.hotspots[1].target.patrol.path.unshift({ at: { x: -2, z: -2 }, hold: 'plate' }))).toEqual([
      { file: 'content/rooms/cafe.json', field: expect.stringMatching(/path\[1\]\.pickUp$/), message: expect.stringMatching(/"plate"/) },
    ]);
  });
});

describe('the hands of a patroller who walks its stops once (content validation)', () => {
  /** The waitress's errand, which ends holding a cup, and the characters' routines, if any. */
  const errand = (routines: Json[] = [], edit?: (room: Json) => void) => {
    const bundle = testBundle((r) => {
      const { patrol } = r.hotspots[1].target;
      patrol.once = true;
      patrol.path.push({ at: { x: -2, z: -2 }, hold: 'cup' });
      edit?.(r);
    });
    const contentFiles: Json = bundle.contentFiles;
    contentFiles['content/characters.json'].characters.push({ id: 'cook', name: 'Cook', model: 'character/waitress' });
    if (routines.length > 0) contentFiles['content/routines.json'] = { routines };
    const { issues, warnings } = readContent(contentFiles);
    return { issues, warnings: warnings.filter(({ field }) => field.includes('.patrol.')) };
  };
  const slot = { from: '00:00', to: '24:00', room: 'cafe' };

  it('has nothing to say of what it holds only after the putDown', () => {
    expect(errand()).toEqual({ issues: [], warnings: [] });
  });

  it.each<[string, Json, ((room: Json) => void)?]>([
    ['whose slot names no errand', { character: 'cook', slots: [slot] }],
    [
      'whose character has its own hotspot there',
      { character: 'cook', slots: [{ ...slot, errand: 'waitress' }] },
      (r) => r.hotspots.push({ ...structuredClone(r.hotspots[1]), id: 'cook', name: 'Cook', target: { entity: 'cook', at: { x: 2, z: -2 } } }),
    ],
    [
      'whose first slot there names no errand',
      { character: 'cook', slots: [{ ...slot, to: '12:00' }, { ...slot, from: '12:00', errand: 'waitress' }] },
    ],
  ])('has nothing to say of it beside a routine %s', (_, routine, edit) => {
    expect(errand([routine], edit)).toEqual({ issues: [], warnings: [] });
  });

  it.each<[string, Json]>([
    ['an errand a routine walks round', { character: 'cook', slots: [{ ...slot, errand: 'waitress' }] }],
    ["the rounds of a routine's own character, who may join part way", { character: 'waitress', slots: [slot] }],
  ])('refuses it in %s', (_, routine) => {
    expect(errand([routine]).issues).toEqual([
      { file: 'content/rooms/cafe.json', field: expect.stringMatching(/path\[1\]\.putDown\.object$/), message: expect.stringMatching(/holding "cup"/) },
    ]);
  });
});

describe('what can stand on a place (domain)', () => {
  it.each<[string, (room: Json) => void]>([
    ["a customer's seat", (r) => Object.assign(r.hotspots[1].target, { seat: 'stool', orders: ['cup'] })],
    ["a customer's pool of seats", (r) => Object.assign(r.hotspots[1].target, { seats: ['bench', 'stool'], orders: ['cup'] })],
    ["a patrol stop's seat", (r) => (r.hotspots[1].target.patrol = { path: [{ at: { x: 1, z: -2 }, seat: 'stool', orders: ['cup'] }] })],
    ["a patrol stop's pool of seats", (r) => (r.hotspots[1].target.patrol = { path: [{ at: { x: 1, z: -2 }, seats: ['bench', 'stool'], orders: ['cup'] }] })],
  ])('has what is ordered at %s', (_, edit) => {
    const { contentFiles } = testBundle((r) => {
      delete r.hotspots[1].target.patrol;
      edit(r);
    });
    expect([...(placeFills(loadContent(contentFiles).rooms['cafe']!).get('stool' as PlaceId) ?? [])]).toEqual(['cup']);
  });

  it("has what a visiting group's leader and companion order at any seat of the room's groups", () => {
    const { contentFiles } = testBundle((r) => {
      r.hotspots[0].door = true;
      r.seatGroups = [['bench', 'stool']];
      const [, waitress] = r.hotspots;
      delete waitress.target.patrol;
      r.hotspots.push({ ...structuredClone(waitress), id: 'cook', name: 'Cook', target: { entity: 'cook', at: { x: 0, z: -2 }, seat: 'nook', orders: ['plate'] } });
      Object.assign(waitress.target, { seat: 'corner', orders: ['cup'], visit: { from: { x: 0, z: -2 }, with: ['cook'] } });
    });
    (contentFiles['content/characters.json'] as Json).characters.push({ id: 'cook', name: 'Cook', model: 'character/waitress' });
    const fills = placeFills(loadContent(contentFiles).rooms['cafe']!);
    expect(fills.get('stool' as PlaceId)).toEqual(new Set(['cup', 'plate']));
  });
});

describe('a propState on a place only orders fill (asset validation)', () => {
  const ordering = (state: string) =>
    testBundle((r) => {
      delete r.hotspots[1].target.patrol;
      Object.assign(r.hotspots[1].target, { orders: ['cup'], place: 'shelf', pose: 'lean' });
      r.hotspots[0].interactions[0].effects = [{ propState: state, at: 'shelf' }];
    });

  it('takes the states of what is ordered there', () => {
    const { contentFiles, registry, files } = ordering('half');
    expect(validateAssets(registry, loadContent(contentFiles), files)).toEqual([]);
  });

  it('refuses a state what is ordered there lacks', () => {
    const { contentFiles, registry, files } = ordering('melted');
    expect(validateAssets(registry, loadContent(contentFiles), files)).toContainEqual({
      file: 'content/rooms/cafe.json',
      field: 'hotspots[id=door].interactions[0].effects[0].propState',
      message: expect.stringMatching(/not a state of/),
    });
  });
});

describe('propState effects outside the rooms (asset validation)', () => {
  /** Where an effect can be written outside a room file: its file, its field, and the edit that puts it there. */
  const improv = (f: Json, node: Json) => {
    f['content/conversations/check.json'] = { character: 'waitress', entry: 'chat', nodes: [{ id: 'chat', type: 'improv', ...node }] };
  };
  const deal = (f: Json, edit: Json) => {
    f['content/characters.json'].characters[0].deals = [
      { id: 'swap', asks: 'a kind word', judge: 'model', say: 'Please?', gives: { effects: [], line: 'Oh, go on.' }, ...edit },
    ];
  };
  const weeks = (f: Json, edit: Json) => {
    f['content/weeks.json'] = { actions: 3, unit: 'days', show: { room: 'cafe', hotspot: 'door' }, from: { act: '1' }, ...edit };
  };
  const PLACES: [string, string, string, (files: Json, effect: Json) => void][] = [
    ["an improv node's outcome", 'content/conversations/check.json', 'nodes[id=chat].outcomes[0].effects[0]', (f, e) =>
      improv(f, { outcomes: [{ id: 'agreed', when: 'the cat has asked', effects: [e], next: null }] })],
    ["an improv node's fallback", 'content/conversations/check.json', 'nodes[id=chat].fallback.effects[0]', (f, e) =>
      improv(f, { fallback: { line: 'Busy.', effects: [e], next: null } })],
    ["an item's onUse", 'content/items.json', 'items.rag.onUse[0].effects[0]', (f, e) => {
      f['content/items.json'].items = { rag: { name: 'Rag', noUse: 'No.', onUse: [{ effects: [e] }] } };
    }],
    ["a deal's reveal", 'content/characters.json', 'characters[id=waitress].deals[id=swap].reveal.effects[0]', (f, e) =>
      deal(f, { reveal: { effects: [e] } })],
    ['what a deal gives', 'content/characters.json', 'characters[id=waitress].deals[id=swap].gives.effects[0]', (f, e) =>
      deal(f, { gives: { effects: [e], line: 'Oh, go on.' } })],
    ['knowledge', 'content/knowledge.json', 'knowledge[id=menu].effects[0]', (f, e) => {
      f['content/knowledge.json'] = {
        questions: [{ id: 'food', text: 'What is there to eat?', opensWhen: [{ act: '1' }], closesWhen: [{ goal: 'g' }] }],
        knowledge: [{ id: 'menu', answers: ['food'], fact: 'There is a plate.', line: 'A plate.', effects: [e] }],
      };
    }],
    ["a world's press", 'content/worlds.json', 'worlds[id=w].press[0].effects[0]', (f, e) => {
      f['content/worlds.json'].worlds[0].press = [{ effects: [e] }];
    }],
    ['a watch', 'content/watches.json', 'watches[id=full].effects[0]', (f, e) => {
      f['content/watches.json'] = { watches: [{ id: 'full', when: [{ goal: 'g' }], effects: [e] }] };
    }],
    ["an act's onStart", 'content/acts.json', 'acts[id=1].onStart[0]', (f, e) => {
      f['content/acts.json'].acts[0].onStart = [e];
    }],
    ["the week's onClose", 'content/weeks.json', 'onClose[0].effects[0]', (f, e) => weeks(f, { onClose: [{ effects: [e] }] })],
    ...['onEnd', 'onMorning', 'startWith'].map((key): (typeof PLACES)[number] => [
      `the day's ${key}`, 'content/weeks.json', `day.${key}[0].effects[0]`, (f, e) => weeks(f, { day: { [key]: [{ effects: [e] }] } }),
    ]),
    ["the eve's onArrive", 'content/weeks.json', 'day.eve.onArrive[0].effects[0]', (f, e) =>
      weeks(f, { day: { eve: { room: 'cafe', at: { x: 0, z: -1 }, onArrive: [{ effects: [e] }] } } })],
    ["an item's use", 'content/items.json', 'items.rag.uses[0].effects[0]', (f, e) => {
      f['content/items.json'].items = { rag: { name: 'Rag', noUse: 'No.', uses: [{ item: 'soap', effects: [e] }] }, soap: { name: 'Soap', noUse: 'No.' } };
    }],
    ["a trigger's onFire", 'content/characters.json', 'characters[id=waitress].triggers[id=asked].onFire[0].effects[0]', (f, e) => {
      f['content/characters.json'].characters[0].triggers = [{ id: 'asked', condition: 'the cat has asked', onFire: [{ effects: [e] }] }];
    }],
    ["a nested goal's onReach", 'content/acts.json', 'acts[id=1].goals[id=inner].onReach[0].effects[0]', (f, e) => {
      f['content/acts.json'].acts[0].goals[0].goals = [{ id: 'inner', name: 'Inner', onReach: [{ effects: [e] }] }];
    }],
    ["a character's onQuit", 'content/characters.json', 'characters[id=waitress].onQuit[0]', (f, e) => {
      f['content/characters.json'].characters[0].onQuit = [e];
    }],
    ["a conversation's action", 'content/conversations/check.json', 'nodes[id=act].effects[0]', (f, e) => {
      f['content/conversations/check.json'] = { character: 'waitress', entry: 'act', nodes: [{ id: 'act', type: 'action', effects: [e], next: null }] };
    }],
  ];
  const issuesWith = (put: (files: Json, effect: Json) => void, effect: Json) => {
    const { contentFiles, registry, files } = testBundle();
    put(contentFiles, effect);
    return validateAssets(registry, loadContent(contentFiles), files);
  };

  it.each(PLACES)('refuses a state no room could show, and accepts one that a room could, in %s', (_, file, field, put) => {
    expect(issuesWith(put, { propState: 'melted', at: 'table-1' })).toEqual([
      { file, field: `${field}.propState`, message: expect.stringMatching(/not a state of/) },
    ]);
    expect(issuesWith(put, { propState: 'empty', at: 'table-1' })).toEqual([]);
  });

  it('refuses a place no scene has, and one nothing is put on', () => {
    const [, file, field, put] = PLACES[0]!;
    expect(issuesWith(put, { propState: 'empty', at: 'nowhere' })).toEqual([
      { file, field: `${field}.at`, message: expect.stringMatching(/not a place of any room/) },
    ]);
    expect(issuesWith(put, { propState: 'empty', at: 'shelf' })).toEqual([
      { file, field: `${field}.propState`, message: expect.stringMatching(/nothing is ever put on "shelf"/) },
    ]);
  });
});

describe('propState effect (rules)', () => {
  it('emits propStateChanged without altering GameState', () => {
    const given = edited({
      'rooms/pub': (room) => {
        room.hotspots.find((h: { id: string }) => h.id === 'bar').interactions.unshift({
          verb: 'look',
          effects: [{ propState: 'empty', at: 'table-1' }],
        });
      },
    });
    const state: GameState = { ...newGame(given), room: 'pub', at: { x: 800, y: 550 } };
    let step = apply(given, state, { type: 'activate', hotspot: 'bar' });
    let events = step.events;
    for (let i = 0; i < 200 && step.state.walk; i++) {
      step = apply(given, step.state, { type: 'tick', dtMs: 100 });
      events = [...events, ...step.events];
    }
    expect(events).toContainEqual({ type: 'propStateChanged', at: 'table-1', state: 'empty' });
  });
});

describe('props on places and states (app + FakeRenderer)', () => {
  let container: HTMLElement;
  let renderer: FakeRenderer;
  let game: GameSession;

  afterEach(() => {
    container.remove();
    vi.useRealTimers();
  });

  async function start(given: Content, modelStates: Record<string, readonly string[]> = {}) {
    vi.useFakeTimers();
    container = document.createElement('div');
    document.body.append(container);
    renderer = new FakeRenderer(undefined, modelStates, { hatch: { x: 500, y: 520 }, 'table-1': { x: 600, y: 520 } });
    const state: GameState = { ...newGame(given), room: 'pub', at: { x: 250, y: 550 } };
    game = new GameSession(given, state, { save: async () => {} });
    await playGame(container, game, renderer, { turn: () => new Promise(() => {}) });
  }

  async function frames(ms: number, each = 100) {
    for (let t = 0; t < ms; t += each) {
      renderer.step(each);
      await vi.advanceTimersByTimeAsync(0);
    }
  }

  const propCalls = () =>
    renderer.calls.filter((c) => c.method === 'placeProp' || c.method === 'setPropState');

  it('picks up a plate at one place, puts it down at another with becomes, empties it, and a second patroller clears it', async () => {
    const given = editedRoom('pub', (room) => {
      room.props = [{ object: 'flyer', at: 'hatch', state: 'full' }];
      // Patroller 1 (busker): starts at (400, 520), picks up from hatch at (500, 520), puts down at table-1 at (600, 520).
      const busker = room.hotspots.find((h: { id: string }) => h.id === 'busker');
      busker.target.patrol = {
        path: [
          { at: { x: 500, y: 520 }, pickUp: 'hatch' },
          { at: { x: 600, y: 520 }, putDown: { object: 'flyer', at: 'table-1', becomes: 'empty', afterMs: 2000 } },
        ],
        pauseMs: 200,
      };
      // Patroller 2 (bartender): starts at (800, 480), pauses long enough for the plate to become empty, picks it up at table-1, then puts it away.
      const bartender = room.hotspots.find((h: { id: string }) => h.id === 'bartender');
      bartender.target.patrol = {
        path: [
          { at: { x: 750, y: 480 } },
          { at: { x: 650, y: 480 }, pickUp: 'table-1' },
          { at: { x: 800, y: 480 }, putAway: true },
        ],
        pauseMs: 3000,
      };
    });

    await start(given, { 'object/flyer': ['full', 'half', 'empty'] });

    // Initial prop placed at hatch on room entry.
    expect(propCalls()).toEqual([{ method: 'placeProp', at: 'hatch', model: 'object/flyer', state: 'full' }]);

    // Step until busker picks up from hatch and puts down at table-1.
    while (!propCalls().some((c) => c.method === 'placeProp' && c.at === 'table-1')) await frames(100);
    expect(propCalls()).toEqual([
      { method: 'placeProp', at: 'hatch', model: 'object/flyer', state: 'full' },
      { method: 'placeProp', at: 'hatch', model: null },
      { method: 'placeProp', at: 'table-1', model: 'object/flyer', state: 'full' },
    ]);
    expect(renderer.calls).toContainEqual({ method: 'hold', who: 'busker', model: 'object/flyer', state: 'full' });
    expect(renderer.calls).toContainEqual({ method: 'hold', who: 'busker', model: null });

    // Busker walks back on while plate stays at table-1 and transitions full -> half -> empty.
    await frames(1100);
    expect(propCalls().at(-1)).toEqual({ method: 'setPropState', at: 'table-1', state: 'half' });
    await frames(1000);
    expect(propCalls().at(-1)).toEqual({ method: 'setPropState', at: 'table-1', state: 'empty' });

    // Second patroller (bartender) picks it up from table-1 (carrying it empty) and puts it away.
    while (!propCalls().some((c) => c.method === 'placeProp' && c.at === 'table-1' && c.model === null)) {
      await frames(100);
    }
    expect(renderer.calls).toContainEqual({ method: 'hold', who: 'bartender', model: 'object/flyer', state: 'empty' });
    while (
      !renderer.calls.some(
        (c, idx) =>
          c.method === 'hold' &&
          c.who === 'bartender' &&
          c.model === null &&
          idx > renderer.calls.findIndex((x) => x.method === 'hold' && x.who === 'bartender' && x.model === 'object/flyer'),
      )
    ) {
      await frames(100);
    }
    // Plate is gone from table-1 and stays gone even as busker loops past empty hatch.
    await frames(2000);
    const tablePlaces = propCalls().filter((c) => c.method === 'placeProp' && c.at === 'table-1');
    expect(tablePlaces).toEqual([
      { method: 'placeProp', at: 'table-1', model: 'object/flyer', state: 'full' },
      { method: 'placeProp', at: 'table-1', model: null },
    ]);
  });

  it('advances becomes without half when the model lacks state_half, even with no patrollers', async () => {
    const given = editedRoom('pub', (room) => {
      room.props = [{ object: 'flyer', at: 'table-1', state: 'full', becomes: 'empty', afterMs: 1000 }];
    });
    await start(given, { 'object/flyer': ['full', 'empty'] });
    await frames(600);
    expect(propCalls().filter((c) => c.method === 'setPropState')).toEqual([]);
    await frames(500);
    expect(propCalls().filter((c) => c.method === 'setPropState')).toEqual([
      { method: 'setPropState', at: 'table-1', state: 'empty' },
    ]);
  });

  it('stands nothing on a place the scene lacks', async () => {
    const given = editedRoom('pub', (room) => {
      room.props = [
        { object: 'flyer', at: 'nowhere', state: 'full', becomes: 'empty', afterMs: 1000 },
        { object: 'flyer', at: 'table-1', state: 'full' },
      ];
    });
    await start(given, { 'object/flyer': ['full', 'empty'] });
    await frames(1500);
    expect(propCalls()).toEqual([{ method: 'placeProp', at: 'table-1', model: 'object/flyer', state: 'full' }]);
  });

  it('forwards propState effects to the renderer and resets placed props on re-entering the room', async () => {
    const given = editedRoom('pub', (room) => {
      room.props = [{ object: 'flyer', at: 'table-1', state: 'full' }];
      room.hotspots.find((h: { id: string }) => h.id === 'bar').interactions.unshift({
        verb: 'look',
        effects: [{ propState: 'empty', at: 'table-1' }],
      });
    });
    await start(given, { 'object/flyer': ['full', 'empty'] });
    game.dispatch({ type: 'activate', hotspot: 'bar' });
    while (game.state.walk) await frames(100);
    expect(propCalls()).toContainEqual({ method: 'setPropState', at: 'table-1', state: 'empty' });

    // Leave the pub and return: initial room props are placed fresh again.
    game.dispatch({ type: 'activate', hotspot: 'door' });
    while (game.state.walk) await frames(100);
    await vi.advanceTimersByTimeAsync(0);
    expect(game.state.room).toBe('street');

    const countBefore = propCalls().length;
    game.dispatch({ type: 'activate', hotspot: 'door' });
    while (game.state.walk) await frames(100);
    await vi.advanceTimersByTimeAsync(0);
    expect(game.state.room).toBe('pub');
    expect(propCalls().slice(countBefore)).toEqual([
      { method: 'placeProp', at: 'table-1', model: 'object/flyer', state: 'full' },
    ]);
  });
});
