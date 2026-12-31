import { describe, expect, it } from 'vitest';
import { type ContentFiles, loadContent, readContent, SHEET_FILE, validateContent } from '../../../src/content';
import { contentFiles as files } from './files';

// Content is checked as it loads (architecture spec, "Validated content"): each problem names
// the file and the field it is in.

type Json = Record<string, any>;

/**
 * The real content files, with `edit` applied to a copy of the one at `path`. Without the character
 * sheets, which an edited character no longer matches (sheets.test.ts checks that they do).
 */
function broken(path: string, edit: (file: Json) => void): ContentFiles {
  const copy = structuredClone(Object.fromEntries(Object.entries(files).filter(([file]) => !SHEET_FILE.test(file))));
  edit(copy[path] as Json);
  return copy;
}

const WORLDS = 'content/worlds.json';
const ITEMS = 'content/items.json';
const OPENING = 'content/rooms/opening.json';
const COACH_STATION = 'content/rooms/coach-station.json';
const MAP = 'content/rooms/map.json';
const PUB = 'content/rooms/pub.json';
const CO_OP = 'content/rooms/co-op.json';
const CHARACTERS = 'content/characters.json';
const OBJECTS = 'content/objects.json';
const STATS = 'content/stats.json';
const ACTS = 'content/acts.json';
const hotspot = (room: Json, id: string): Json => room.hotspots.find((h: Json) => h.id === id);
/**
 * A point written as `room`'s floor is: `pixels` in a room in scene pixels, or `metres` in one in
 * metres (#233), by default 60 m behind the floor's front, off any floor.
 */
const written = (room: Json, pixels: { x: number; y: number }, metres = { x: 0, z: -60 }) =>
  'z' in room.start ? metres : pixels;
const roomFile = (path: string): Json => files[path] as Json;
/** The map's first use of its own that names a world as its first condition; the story adds uses ahead of it. */
const MAP_IN_STREET = (files[ITEMS] as Json).items.map.onUse.findIndex((use: Json) => use.when?.[0]?.world !== undefined);
/**
 * Gives the first character a trigger with two `onFire` reactions and returns them, for testing
 * reaction effect validation.
 */
const onFire = (file: Json): [Json, Json] => {
  const effects = () => [{ set: 'kitchen-job', to: true }, { changeStat: 'followers', by: 10 }, { say: 'Fine.', by: 'third-crow' }, { reachGoal: 'lives-here' }];
  const reactions: [Json, Json] = [{ effects: effects() }, { effects: effects() }];
  file.characters[0].triggers = [{ id: 'test-trigger', condition: 'something happens', onFire: reactions }];
  return reactions;
};

describe('content validation', () => {
  it('passes today’s content', () => {
    expect(validateContent(files)).toEqual([]);
    expect(loadContent().start).toEqual({ room: 'coach-station', items: ['broken-guitar'] });
  });

  it('reads {protagonist} in a line or a hint as his name', () => {
    const { rooms, acts, protagonist } = loadContent();
    // Lines of the acts (acts.json) that name him, and the map's hint.
    const written = JSON.stringify((files['content/acts.json'] as Json).acts);
    const hint = (files['content/rooms/map.json'] as Json).hint as string;
    expect(written).toContain('{protagonist}');
    expect(hint).toContain('{protagonist}');
    const story = JSON.stringify(acts);
    expect(story).not.toContain('{protagonist}');
    expect(story.split(protagonist!.name).length).toBeGreaterThanOrEqual(written.split('{protagonist}').length);
    expect(rooms.map?.hint).toBe(hint.replaceAll('{protagonist}', protagonist!.name));
  });

  it('ignores a stray legacy onGoal on a character with a warning so old bundles still load', () => {
    const copy = structuredClone(files);
    (copy[CHARACTERS] as Json).characters[0].onGoal = [{ effects: [{ say: 'Old goal.' }] }];
    const result = readContent(copy);
    expect(result.issues).toEqual([]);
    expect(result.content).not.toBeNull();
    expect(result.warnings).toContainEqual(
      expect.objectContaining({
        file: CHARACTERS,
        field: 'characters[0].onGoal',
        message: expect.stringMatching(/ignored/i),
      }),
    );
  });

  it('warns when two hotspots could draw the same character twice in a room', () => {
    const doubled = (copy: ContentFiles) =>
      readContent(copy).warnings.filter(({ message }) => message.includes('draws it twice'));
    const studio = 'content/rooms/studio.json';
    // The Encore and the studio have one hotspot per character now: nothing in them is drawn twice.
    expect(doubled(files).filter(({ file }) => file === studio || file === 'content/rooms/pub-closed.json')).toEqual([]);

    const copy = structuredClone(files);
    const hotspots = (copy[studio] as Json).hotspots;
    const colonel = hotspots.find((h: Json) => h.id === 'colonel');
    hotspots.push({ ...structuredClone(colonel), id: 'colonel-again' });
    expect(doubled(copy)).toContainEqual(expect.objectContaining({ file: studio, message: expect.stringContaining('"colonel"') }));

    // Conditions that can't both hold, such as two acts, are fine.
    colonel.presentWhen = [{ act: '4-studio' }];
    hotspots.at(-1).presentWhen = [{ not: { act: '4-studio' } }];
    expect(doubled(copy).filter(({ file }) => file === studio)).toEqual([]);
    hotspots.at(-1).presentWhen = [{ stat: 'bond', atLeast: 4 }];
    colonel.presentWhen = [{ not: { stat: 'bond', atLeast: 2 } }];
    expect(doubled(copy).filter(({ file }) => file === studio)).toEqual([]);
  });

  it('has a backend sheet for every character the player can talk to', () => {
    // A character's id names its sheet in the backend (domain/content.ts, CharacterId): without one, talking 404s.
    const sheets = Object.keys(import.meta.glob('../../../../backend/src/punland_api/content/characters/*.json')).map(
      (path) => path.replace(/^.*\/(.+)\.json$/, '$1'),
    );
    const talked = Object.values(loadContent().rooms).flatMap(({ hotspots }) =>
      hotspots.flatMap(({ interactions }) =>
        interactions.flatMap(({ effects }) => effects.flatMap((effect) => ('talk' in effect ? [effect.talk] : []))),
      ),
    );
    expect(talked).toEqual(expect.arrayContaining(['bartender', 'cop', 'sheryl-caw', 'second-crow', 'third-crow']));
    expect(sheets).toEqual(expect.arrayContaining(talked));
  });

  it('lets a room cutscene end by leaving the room', () => {
    const files = broken(COACH_STATION, (room) => room.onStart[0].effects.push({ goTo: 'opening' }, { goBack: true }));
    expect(validateContent(files)).toEqual([]);
  });

  it('lets a character stand where the player cannot walk, such as behind a counter', () => {
    const files = broken(COACH_STATION, (room) => (hotspot(room, 'cop').target.at = written(room, { x: 1040, y: 480 }, { x: 2.6, z: -2.4 })));
    expect(validateContent(files)).toEqual([]);
  });

  // Scenes spec, "Characters walk their rounds".
  it("reads a character's rounds: points on the room's floor and a pause", () => {
    const files = broken(COACH_STATION, (room) => {
      hotspot(room, 'cop').target.patrol = { path: [written(room, { x: 700, y: 560 }, { x: 1, z: -1 }), written(room, { x: 300, y: 560 }, { x: -1, z: -2 })], pauseMs: 2000, clip: 'use' };
    });
    expect(validateContent(files)).toEqual([]);
    const cop = loadContent(files).rooms['coach-station']!.hotspots.find((h) => h.id === 'cop')!;
    expect('entity' in cop.target && cop.target.patrol?.path).toHaveLength(2);
  });

  it("reads a character's stops: a clip of its own, and an object it picks up or puts down", () => {
    const files = broken(COACH_STATION, (room) => {
      hotspot(room, 'cop').target.patrol = {
        path: [
          { at: written(room, { x: 700, y: 560 }, { x: 1, z: -1 }), clip: 'pickup', hold: 'guitar' },
          written(room, { x: 500, y: 560 }, { x: 0, z: -1 }),
          { at: written(room, { x: 300, y: 560 }, { x: -1, z: -2 }), putAway: true },
        ],
        clip: 'use',
      };
    });
    expect(validateContent(files)).toEqual([]);
    const cop = loadContent(files).rooms['coach-station']!.hotspots.find((h) => h.id === 'cop')!;
    const path = 'entity' in cop.target ? cop.target.patrol?.path : undefined;
    expect(path?.[0]).toMatchObject({ clip: 'pickup', hold: 'guitar' });
    expect(path?.[1]).not.toHaveProperty('at');
    expect(path?.[2]).toMatchObject({ putAway: true });
  });

  it("reads a stop's way to face and its gesture or loop (schema 1.38), and refuses a way that is neither a point nor \"camera\"", () => {
    const files = broken(COACH_STATION, (room) => {
      hotspot(room, 'cop').target.patrol = {
        path: [
          { at: written(room, { x: 700, y: 560 }, { x: 1, z: -1 }), clip: 'lean', faces: written(room, { x: 640, y: 560 }, { x: -0.5, z: -1.5 }) },
          { at: written(room, { x: 300, y: 560 }, { x: -1, z: -2 }), clip: 'nod', faces: 'camera' },
        ],
        clip: 'bored',
      };
    });
    expect(validateContent(files)).toEqual([]);
    const cop = loadContent(files).rooms['coach-station']!.hotspots.find((h) => h.id === 'cop')!;
    const path = 'entity' in cop.target ? cop.target.patrol?.path : undefined;
    expect(path?.[0]).toMatchObject({ clip: 'lean', faces: expect.any(Object) });
    expect(path?.[1]).toMatchObject({ clip: 'nod', faces: 'camera' });
    const wrong = broken(COACH_STATION, (room) => {
      hotspot(room, 'cop').target.patrol = { path: [{ at: written(room, { x: 700, y: 560 }, { x: 1, z: -1 }), faces: 'up' }] };
    });
    expect(validateContent(wrong)).toEqual([
      { file: COACH_STATION, field: expect.stringMatching(/target\.patrol\.path\[0\]\.faces$/), message: expect.stringMatching(/a floor point or "camera"/) },
    ]);
  });

  it('reads the gesture and perform effects (schema 1.38), a perform of null too', () => {
    const files = broken(PUB, (room) =>
      hotspot(room, 'door').interactions[0].effects.unshift({ gesture: 'clap' }, { perform: 'strum' }, { perform: null }),
    );
    expect(validateContent(files)).toEqual([]);
    const door = loadContent(files).rooms.pub!.hotspots.find((h) => h.id === 'door')!;
    expect(door.interactions[0]!.effects.slice(0, 3)).toEqual([{ gesture: 'clap' }, { perform: 'strum' }, { perform: null }]);
  });

  it("reads a say's gesture and mood (schema 1.42, #499): a say said with them, not a gesture effect", () => {
    const files = broken(PUB, (room) => hotspot(room, 'door').interactions[0].effects.unshift({ say: 'Well.', gesture: 'shrug', mood: 'bored' }));
    expect(validateContent(files)).toEqual([]);
    const door = loadContent(files).rooms.pub!.hotspots.find((h) => h.id === 'door')!;
    expect(door.interactions[0]!.effects[0]).toEqual({ say: 'Well.', gesture: 'shrug', mood: 'bored' });
  });

  it("reads who the player says a line to (schema 1.89), and refuses a character it doesn't know or a line by someone else", () => {
    const files = broken(PUB, (room) => hotspot(room, 'door').interactions[0].effects.unshift({ say: 'Hi!', to: 'bartender' }));
    expect(validateContent(files)).toEqual([]);
    const door = loadContent(files).rooms.pub!.hotspots.find((h) => h.id === 'door')!;
    expect(door.interactions[0]!.effects[0]).toEqual({ say: 'Hi!', to: 'bartender' });
    expect(validateContent(broken(PUB, (room) => hotspot(room, 'door').interactions[0].effects.unshift({ say: 'Hi!', to: 'nobody' })))).toEqual([
      { file: PUB, field: expect.stringMatching(/\.to$/), message: expect.any(String) },
    ]);
    expect(
      validateContent(broken(PUB, (room) => hotspot(room, 'door').interactions[0].effects.unshift({ say: 'Hi!', by: 'bartender', to: 'bartender' }))),
    ).toEqual([{ file: PUB, field: expect.stringMatching(/\.to$/), message: expect.stringMatching(/player's own lines/) }]);
  });

  it('reads a `closeChat` (schema 1.91), which must be true', () => {
    const files = broken(PUB, (room) => hotspot(room, 'door').interactions[0].effects.unshift({ closeChat: true }));
    expect(validateContent(files)).toEqual([]);
    const door = loadContent(files).rooms.pub!.hotspots.find((h) => h.id === 'door')!;
    expect(door.interactions[0]!.effects[0]).toEqual({ closeChat: true });
    expect(validateContent(broken(PUB, (room) => hotspot(room, 'door').interactions[0].effects.unshift({ closeChat: false })))).toEqual([
      { file: PUB, field: expect.stringMatching(/\.closeChat$/), message: 'must be true' },
    ]);
  });

  // Scenes spec, "Sitting and poses".
  it('reads the poses of 1.38: leaning on a counter and the stage loops', () => {
    for (const pose of ['lean', 'strum', 'sing', 'drum', 'keys', 'trumpet', 'bass', 'tambourine', 'bongos', 'dance', 'disco', 'twist']) {
      expect(validateContent(broken(COACH_STATION, (room) => (hotspot(room, 'cop').target.pose = pose)))).toEqual([]);
    }
  });

  it("reads a character's pose, and refuses one it doesn't know or one on an object", () => {
    expect(validateContent(broken(COACH_STATION, (room) => (hotspot(room, 'cop').target.pose = 'sit')))).toEqual([]);
    expect(validateContent(broken(COACH_STATION, (room) => (hotspot(room, 'cop').target.pose = 'wobble')))).toEqual([
      { file: COACH_STATION, field: expect.stringMatching(/target\.pose$/), message: expect.stringMatching(/must be sit/) },
    ]);
    expect(validateContent(broken(COACH_STATION, (room) => (hotspot(room, 'coach').target.pose = 'sit')))).toEqual([
      { file: COACH_STATION, field: expect.stringMatching(/target\.pose$/), message: expect.stringMatching(/only a hotspot that places a character/) },
    ]);
  });

  // Scenes spec, "Characters face a point" (#452).
  it("reads where a character looks, and refuses it on an object or as anything but a point or \"camera\"", () => {
    const stage = (room: Json) => written(room, { x: 640, y: 560 }, { x: -0.5, z: -1.5 });
    const files = broken(COACH_STATION, (room) => (hotspot(room, 'cop').target.faces = stage(room)));
    expect(validateContent(files)).toEqual([]);
    const cop = loadContent(files).rooms['coach-station']!.hotspots.find((h) => h.id === 'cop')!;
    expect('entity' in cop.target && cop.target.faces).toEqual({ x: -0.5, y: -1.5 });
    expect(validateContent(broken(COACH_STATION, (room) => (hotspot(room, 'cop').target.faces = 'camera')))).toEqual([]);
    expect(validateContent(broken(COACH_STATION, (room) => (hotspot(room, 'coach').target.faces = stage(room))))).toEqual([
      { file: COACH_STATION, field: expect.stringMatching(/target\.faces$/), message: expect.stringMatching(/only a hotspot that places a character/) },
    ]);
    expect(validateContent(broken(COACH_STATION, (room) => (hotspot(room, 'cop').target.faces = 'stage')))).toEqual([
      { file: COACH_STATION, field: expect.stringMatching(/target\.faces$/), message: expect.stringMatching(/a floor point or "camera"/) },
    ]);
  });

  it('reads the face effect, and refuses it without a character or toward anything else', () => {
    const effects = (room: Json) => [
      { face: written(room, { x: 640, y: 560 }, { x: -0.5, z: -1.5 }), by: 'cop' },
      { face: 'player', by: 'cop' },
      { face: 'camera', by: 'cop' },
    ];
    const files = broken(COACH_STATION, (room) => room.onStart[0].effects.push(...effects(room)));
    expect(validateContent(files)).toEqual([]);
    expect(loadContent(files).rooms['coach-station']!.onStart![0]!.effects.slice(-3)).toEqual([
      { face: { x: -0.5, y: -1.5 }, by: 'cop' },
      { face: 'player', by: 'cop' },
      { face: 'camera', by: 'cop' },
    ]);
    const fields = (effect: Json) =>
      validateContent(broken(COACH_STATION, (room) => room.onStart[0].effects.push(effect))).map((issue) => issue.field);
    expect(fields({ face: 'stage', by: 'cop' })).toEqual([expect.stringMatching(/\.face$/)]);
    expect(fields({ face: 'player' })).toEqual([expect.stringMatching(/\.by$/)]);
    expect(fields({ face: 'player', by: 'nobody' })).toEqual([expect.stringMatching(/\.by$/)]);
  });

  it.each<{ problem: string; patrol: (room: Json) => Json; field: string; message: RegExp }>([
    { problem: 'no points', patrol: () => ({ path: [] }), field: 'target.patrol.path', message: /at least one point/ },
    {
      problem: 'a clip it cannot busy itself with',
      patrol: (room) => ({ path: [written(room, { x: 700, y: 560 }, { x: 1, z: -1 })], clip: 'dance' }),
      field: 'target.patrol.clip',
      message: /must be use or pickup/,
    },
    {
      problem: "a stop's clip it cannot busy itself with",
      patrol: (room) => ({ path: [{ at: written(room, { x: 700, y: 560 }, { x: 1, z: -1 }), clip: 'dance' }] }),
      field: 'target.patrol.path[0].clip',
      message: /must be use or pickup/,
    },
    {
      problem: 'a stop that holds what is not an object',
      patrol: (room) => ({ path: [{ at: written(room, { x: 700, y: 560 }, { x: 1, z: -1 }), hold: 'kazoo-crate' }] }),
      field: 'target.patrol.path[0].hold',
      message: /"kazoo-crate" is not a known object/,
    },
    {
      problem: 'a stop that both holds and puts away',
      patrol: (room) => ({ path: [{ at: written(room, { x: 700, y: 560 }, { x: 1, z: -1 }), hold: 'guitar', putAway: true }] }),
      field: 'target.patrol.path[0].putAway',
      message: /not at a stop that holds something/,
    },
    {
      problem: 'a stop that puts away other than true',
      patrol: (room) => ({ path: [{ at: written(room, { x: 700, y: 560 }, { x: 1, z: -1 }), putAway: 'yes' }] }),
      field: 'target.patrol.path[0].putAway',
      message: /must be true/,
    },
    {
      problem: 'a pause below 0',
      patrol: (room) => ({ path: [written(room, { x: 700, y: 560 }, { x: 1, z: -1 })], pauseMs: -5 }),
      field: 'target.patrol.pauseMs',
      message: /less than 0/,
    },
  ])("reports a character's rounds with $problem", ({ patrol, field, message }) => {
    const files = broken(COACH_STATION, (room) => (hotspot(room, 'cop').target.patrol = patrol(room)));
    expect(validateContent(files)).toEqual([
      { file: COACH_STATION, field: expect.stringMatching(new RegExp(`${field.replace(/[[\].]/g, '\\$&')}$`)), message: expect.stringMatching(message) },
    ]);
  });

  it('reports rounds on a hotspot that places an object', () => {
    const files = broken(COACH_STATION, (room) => {
      hotspot(room, 'coach').target.patrol = { path: [written(room, { x: 700, y: 560 }, { x: 1, z: -1 })] };
    });
    expect(validateContent(files)).toEqual([
      { file: COACH_STATION, field: expect.stringMatching(/target\.patrol$/), message: expect.stringMatching(/only a hotspot that places a character/) },
    ]);
  });

  // Scenes spec, "Townsfolk come and go".
  it("reads a character's coming and going, and refuses one on an object or with a time below 0", () => {
    const from = (room: Json) => written(room, { x: 300, y: 560 }, { x: -1, z: -1 });
    const files = broken(COACH_STATION, (room) => (hotspot(room, 'cop').target.visit = { from: from(room), stayMs: 20000, awayMs: 10000 }));
    expect(validateContent(files)).toEqual([]);
    const cop = loadContent(files).rooms['coach-station']!.hotspots.find((h) => h.id === 'cop')!;
    expect('entity' in cop.target && cop.target.visit?.stayMs).toBe(20000);
    expect(validateContent(broken(COACH_STATION, (room) => (hotspot(room, 'coach').target.visit = { from: from(room) })))).toEqual([
      { file: COACH_STATION, field: expect.stringMatching(/target\.visit$/), message: expect.stringMatching(/only a hotspot that places a character/) },
    ]);
    expect(validateContent(broken(COACH_STATION, (room) => (hotspot(room, 'cop').target.visit = { from: from(room), awayMs: -1 })))).toEqual([
      { file: COACH_STATION, field: expect.stringMatching(/target\.visit\.awayMs$/), message: expect.stringMatching(/less than 0/) },
    ]);
  });

  it('reads goals nested at any depth and hidden, and the effect and condition that name them', () => {
    const files = broken(ACTS, (file) => {
      file.acts[3].goals[0].goals = [
        { id: 'tour', name: 'Tour', hidden: true, goals: [{ id: 'van', name: 'Get a van', hidden: false }] },
      ];
      file.acts[6].next[0].when.push({ shown: 'van' }, { not: { shown: 'tour' } });
    });
    (files[PUB] as Json).hotspots[0].interactions[0].effects.push({ addGoal: 'van' }, { reachGoal: 'van' });
    expect(validateContent(files)).toEqual([]);
    const star = loadContent(files).acts[3]!;
    expect(star.goals[0]?.goals).toEqual([
      { id: 'tour', name: 'Tour', hidden: true, goals: [{ id: 'van', name: 'Get a van', hidden: false }] },
    ]);
  });

  it('needs an act to start a new game in', () => {
    const content = broken(ACTS, (file) => (file.acts = []));
    expect(validateContent(content)).toContainEqual({ file: ACTS, field: 'acts', message: 'must list at least one act' });
  });

  it.each<{ problem: string; file: string; edit: (file: Json) => void; field: string; message: RegExp; elsewhere?: boolean }>([
    {
      problem: 'an unknown room in an exit',
      file: OPENING,
      edit: (room) => (hotspot(room, 'door').interactions[0].effects[0].goTo = 'cellar'),
      field: 'hotspots[0].interactions[0].effects[0].goTo',
      message: /"cellar" is not a known room/,
    },
    {
      problem: 'a missing name',
      file: PUB,
      edit: (room) => delete hotspot(room, 'bartender').name,
      field: 'hotspots[1].name',
      message: /is missing/,
    },
    {
      problem: 'an unknown item to use',
      file: PUB,
      edit: (room) => (hotspot(room, 'sheryl-caw').interactions[4].item = 'kazoo'),
      field: 'hotspots[2].interactions[4].item',
      message: /"kazoo" is not a known item/,
    },
    {
      problem: 'a duplicate hotspot id',
      file: OPENING,
      edit: (room) => (hotspot(room, 'board').id = 'door'),
      field: 'hotspots[1].id',
      message: /another hotspot/,
    },
    {
      problem: 'a missing hotspot id',
      file: OPENING,
      edit: (room) => delete hotspot(room, 'board').id,
      field: 'hotspots[1].id',
      message: /is missing/,
    },
    {
      problem: 'an unknown item in a pickup',
      file: CO_OP,
      edit: (room) => (hotspot(room, 'lesson-flyer').interactions[0].effects[2].pickUp = 'kazoo'),
      field: 'hotspots[22].interactions[0].effects[2].pickUp',
      message: /"kazoo" is not a known item/,
    },
    {
      problem: 'a walkTo off the floor',
      file: OPENING,
      edit: (room) => (hotspot(room, 'board').walkTo = written(room, { x: 100, y: 100 })),
      field: 'hotspots[1].walkTo',
      message: /floor/,
    },
    {
      problem: 'a start off the floor',
      file: OPENING,
      edit: (room) => (room.start = written(room, { x: 0, y: 0 })),
      field: 'start',
      message: /floor/,
    },
    {
      problem: 'an exit onto no floor',
      file: PUB,
      edit: (room) => (hotspot(room, 'door').interactions[5].effects[1].at = written(roomFile(OPENING), { x: 0, y: 0 })),
      field: 'hotspots[0].interactions[5].effects[1].at',
      message: /floor of "opening"/,
    },
    {
      problem: "a move of another room's hotspot",
      file: PUB,
      edit: (room) => hotspot(room, 'door').interactions[3].effects.push({ move: 'coach', to: written(room, { x: 300, y: 541 }) }),
      field: 'hotspots[0].interactions[3].effects[1].move',
      message: /must be "player" or a hotspot that places a character or object/,
    },
    {
      problem: 'a move of the player off the floor',
      file: PUB,
      edit: (room) => hotspot(room, 'door').interactions[0].effects.push({ move: 'player', to: written(room, { x: 0, y: 0 }) }),
      field: 'hotspots[0].interactions[0].effects[1].to',
      message: /is not on the room's floor/,
    },
    {
      problem: 'a player hidden and never shown again',
      file: PUB,
      edit: (room) => hotspot(room, 'door').interactions[0].effects.unshift({ hide: 'player' }),
      field: 'hotspots[0].interactions[0].effects',
      message: /hides the player with no `show` after it/,
    },
    {
      problem: 'a zoom never zoomed out of',
      file: PUB,
      edit: (room) => hotspot(room, 'door').interactions[0].effects.unshift({ zoom: 'door' }),
      field: 'hotspots[0].interactions[0].effects',
      message: /zooms in with no `zoomOut` after it/,
    },
    {
      problem: 'a hold of an object the game lacks',
      file: PUB,
      edit: (room) => hotspot(room, 'door').interactions[0].effects.unshift({ hold: 'banjo' }),
      field: 'hotspots[0].interactions[0].effects[0].hold',
      message: /banjo/,
    },
    {
      problem: 'a hold by a character the game lacks',
      file: PUB,
      edit: (room) => hotspot(room, 'door').interactions[0].effects.unshift({ hold: 'lesson-flyer', by: 'nobody' }),
      field: 'hotspots[0].interactions[0].effects[0].by',
      message: /nobody/,
    },
    {
      problem: 'a putAway that is not true',
      file: PUB,
      edit: (room) => hotspot(room, 'door').interactions[0].effects.unshift({ putAway: 'flyer' }),
      field: 'hotspots[0].interactions[0].effects[0].putAway',
      message: /must be true/,
    },
    {
      problem: 'a zoom on a hotspot the room lacks',
      file: PUB,
      edit: (room) => hotspot(room, 'door').interactions[0].effects.unshift({ zoom: 'nowhere' }, { zoomOut: true }),
      field: 'hotspots[0].interactions[0].effects[0].zoom',
      message: /is not a hotspot of this room or "player"/,
    },
    {
      problem: 'a dolly zoom never zoomed out of',
      file: PUB,
      edit: (room) => hotspot(room, 'door').interactions[0].effects.unshift({ dollyZoom: 'player' }),
      field: 'hotspots[0].interactions[0].effects',
      message: /zooms in with no `zoomOut` after it/,
    },
    {
      problem: 'a dolly zoom on a hotspot the room lacks',
      file: PUB,
      edit: (room) => hotspot(room, 'door').interactions[0].effects.unshift({ dollyZoom: 'nowhere' }, { zoomOut: true }),
      field: 'hotspots[0].interactions[0].effects[0].dollyZoom',
      message: /is not a hotspot of this room or "player"/,
    },
    {
      problem: 'a dolly zoom that takes no time',
      file: PUB,
      edit: (room) => hotspot(room, 'door').interactions[0].effects.unshift({ dollyZoom: 'player', ms: 0 }, { zoomOut: true }),
      field: 'hotspots[0].interactions[0].effects[0].ms',
      message: /must be more than 0/,
    },
    // scenes spec, "Pulling the camera back": Scenario: A pull back the engine can't play
    {
      problem: 'a pull back never zoomed out of',
      file: PUB,
      edit: (room) => hotspot(room, 'door').interactions[0].effects.unshift({ pullBack: 'wide' }),
      field: 'hotspots[0].interactions[0].effects',
      message: /zooms in with no `zoomOut` after it/,
    },
    {
      problem: 'a pull back to a camera no scene could name',
      file: PUB,
      edit: (room) => hotspot(room, 'door').interactions[0].effects.unshift({ pullBack: 'Wide Shot' }, { zoomOut: true }),
      field: 'hotspots[0].interactions[0].effects[0].pullBack',
      message: /must be lowercase letters, digits and dashes/,
    },
    {
      problem: 'a pull back that takes no time',
      file: PUB,
      edit: (room) => hotspot(room, 'door').interactions[0].effects.unshift({ pullBack: 'wide', ms: 0 }, { zoomOut: true }),
      field: 'hotspots[0].interactions[0].effects[0].ms',
      message: /must be more than 0/,
    },
    // scenes spec, "A cloud of smoke": Scenario: A cloud the engine can't play
    {
      problem: 'a cloud of smoke over something the room has not',
      file: PUB,
      edit: (room) => hotspot(room, 'door').interactions[0].effects.unshift({ smoke: ['door', 'nowhere'] }),
      field: 'hotspots[0].interactions[0].effects[0].smoke[1]',
      message: /is not a hotspot of this room/,
    },
    {
      problem: 'a cloud of smoke over nothing',
      file: PUB,
      edit: (room) => hotspot(room, 'door').interactions[0].effects.unshift({ smoke: [] }),
      field: 'hotspots[0].interactions[0].effects[0].smoke',
      message: /must name at least one hotspot/,
    },
    {
      problem: 'a cloud of smoke that takes no time',
      file: PUB,
      edit: (room) => hotspot(room, 'door').interactions[0].effects.unshift({ smoke: ['door'], ms: 0 }),
      field: 'hotspots[0].interactions[0].effects[0].ms',
      message: /must be more than 0/,
    },
    // scenes spec, "Fading the view": Scenario: A fade the engine can't play
    {
      problem: 'a fade neither out nor in',
      file: PUB,
      edit: (room) => hotspot(room, 'door').interactions[0].effects.unshift({ fade: 'up' }),
      field: 'hotspots[0].interactions[0].effects[0].fade',
      message: /must be "out" or "in"/,
    },
    {
      problem: 'a fade to a colour it has not',
      file: PUB,
      edit: (room) => hotspot(room, 'door').interactions[0].effects.unshift({ fade: 'out', colour: 'red' }),
      field: 'hotspots[0].interactions[0].effects[0].colour',
      message: /must be "black" or "white"/,
    },
    {
      problem: 'a fade that takes less than no time',
      file: PUB,
      edit: (room) => hotspot(room, 'door').interactions[0].effects.unshift({ fade: 'in', ms: -1 }),
      field: 'hotspots[0].interactions[0].effects[0].ms',
      message: /must be 0 or more/,
    },
    // scenes spec, "A title card": Scenario: A title card the engine can't play
    {
      problem: 'a title card that says nothing',
      file: PUB,
      edit: (room) => hotspot(room, 'door').interactions[0].effects.unshift({ caption: ' ' }),
      field: 'hotspots[0].interactions[0].effects[0].caption',
      message: /is empty/,
    },
    {
      problem: 'a title card that takes no time',
      file: PUB,
      edit: (room) => hotspot(room, 'door').interactions[0].effects.unshift({ caption: 'Later.', ms: 0 }),
      field: 'hotspots[0].interactions[0].effects[0].ms',
      message: /must be more than 0/,
    },
    // scenes spec, "A photo taken in a cutscene": Scenario: A photo the engine can't take
    {
      problem: 'a print with nothing written under it',
      file: PUB,
      edit: (room) => hotspot(room, 'door').interactions[0].effects.unshift({ snap: ' ' }),
      field: 'hotspots[0].interactions[0].effects[0].snap',
      message: /is empty/,
    },
    {
      problem: 'a print that is up for no time',
      file: PUB,
      edit: (room) => hotspot(room, 'door').interactions[0].effects.unshift({ snap: 'Us', ms: 0 }),
      field: 'hotspots[0].interactions[0].effects[0].ms',
      message: /must be more than 0/,
    },
    // worlds spec, "Into a world by an effect"
    {
      problem: 'a way into a world there is not',
      file: PUB,
      edit: (room) => hotspot(room, 'door').interactions[0].effects.unshift({ enterWorld: 'moon' }),
      field: 'hotspots[0].interactions[0].effects[0].enterWorld',
      message: /"moon" is not a known world/,
    },
    {
      problem: 'a call-out on a button there is not',
      file: PUB,
      edit: (room) => hotspot(room, 'door').interactions[0].effects.unshift({ announce: 'Now you can fly!', at: 'sky' }),
      field: 'hotspots[0].interactions[0].effects[0].at',
      message: /must be "bag", "goals" or a world's id/,
    },
    {
      problem: 'a call-out that says nothing',
      file: PUB,
      edit: (room) => hotspot(room, 'door').interactions[0].effects.unshift({ announce: ' ', at: 'bag' }),
      field: 'hotspots[0].interactions[0].effects[0].announce',
      message: /is empty/,
    },
    {
      problem: 'an expression the faces do not have',
      file: PUB,
      edit: (room) => hotspot(room, 'door').interactions[0].effects.unshift({ expression: 'smug' }),
      field: 'hotspots[0].interactions[0].effects[0].expression',
      message: /must be one of "neutral", "surprised"/,
    },
    {
      problem: 'a gesture the clips do not have (schema 1.38)',
      file: PUB,
      edit: (room) => hotspot(room, 'door').interactions[0].effects.unshift({ gesture: 'dance' }),
      field: 'hotspots[0].interactions[0].effects[0].gesture',
      message: /must be one of "nod", "headshake", .*"take"/,
    },
    {
      problem: "a say's mood the clips do not have (schema 1.42)",
      file: PUB,
      edit: (room) => hotspot(room, 'door').interactions[0].effects.unshift({ say: 'Grr.', mood: 'angry' }),
      field: 'hotspots[0].interactions[0].effects[0].mood',
      message: /must be one of "neutral", "bored", .*"surprised"/,
    },
    {
      problem: "a say's gesture the clips do not have (schema 1.42)",
      file: PUB,
      edit: (room) => hotspot(room, 'door').interactions[0].effects.unshift({ say: 'Ta-da.', gesture: 'dance' }),
      field: 'hotspots[0].interactions[0].effects[0].gesture',
      message: /must be one of "nod", .*"take"/,
    },
    {
      problem: 'a gesture by someone who is not a character',
      file: PUB,
      edit: (room) => hotspot(room, 'door').interactions[0].effects.unshift({ gesture: 'nod', by: 'nobody' }),
      field: 'hotspots[0].interactions[0].effects[0].by',
      message: /./,
    },
    {
      problem: 'a performance that is not a stage loop (schema 1.38)',
      file: PUB,
      edit: (room) => hotspot(room, 'door').interactions[0].effects.unshift({ perform: 'juggle' }),
      field: 'hotspots[0].interactions[0].effects[0].perform',
      message: /must be null or one of "strum", "sing", .*"bongos"/,
    },
    {
      problem: 'a performance by someone who is not a character',
      file: PUB,
      edit: (room) => hotspot(room, 'door').interactions[0].effects.unshift({ perform: 'strum', by: 'nobody' }),
      field: 'hotspots[0].interactions[0].effects[0].by',
      message: /./,
    },
    {
      problem: 'an expression on someone who is not a character',
      file: PUB,
      edit: (room) => hotspot(room, 'door').interactions[0].effects.unshift({ expression: 'surprised', by: 'nobody' }),
      field: 'hotspots[0].interactions[0].effects[0].by',
      message: /./,
    },
    {
      problem: 'a show of the player off the floor',
      file: PUB,
      edit: (room) =>
        hotspot(room, 'door').interactions[0].effects.unshift({ hide: 'player' }, { show: 'player', at: written(room, { x: 0, y: 0 }) }),
      field: 'hotspots[0].interactions[0].effects[1].at',
      message: /is not on the room's floor/,
    },
    {
      problem: 'a hide of something other than the player',
      file: PUB,
      edit: (room) => hotspot(room, 'door').interactions[0].effects.unshift({ hide: 'bartender' }, { show: 'player' }),
      field: 'hotspots[0].interactions[0].effects[0].hide',
      message: /must be "player"/,
    },
    {
      problem: 'a floor whose edges cross',
      file: OPENING,
      edit: (room) => room.walkable.splice(1, 2, room.walkable[2], room.walkable[1]),
      field: 'walkable',
      message: /edges do not cross/,
    },
    {
      problem: 'a room without a model',
      file: OPENING,
      edit: (room) => delete room.model,
      field: 'model',
      message: /is missing/,
    },
    {
      problem: 'an unknown effect',
      file: OPENING,
      edit: (room) => (hotspot(room, 'board').interactions[0].effects[0] = { dance: 'now' }),
      field: 'hotspots[1].interactions[0].effects[0]',
      message: /must have exactly one of say, goTo/,
    },
    {
      problem: 'an effect with two kinds',
      file: OPENING,
      edit: (room) => (hotspot(room, 'board').interactions[0].effects[0] = { say: 'Hm.', goTo: 'pub' }),
      field: 'hotspots[1].interactions[0].effects[0]',
      message: /must have exactly one of say, goTo/,
    },
    {
      problem: 'an unknown verb',
      file: OPENING,
      edit: (room) => (hotspot(room, 'board').interactions[0].verb = 'dance'),
      field: 'hotspots[1].interactions[0].verb',
      message: /must be look, use/,
    },
    {
      problem: 'an item with a verb other than use',
      file: OPENING,
      edit: (room) => (hotspot(room, 'board').interactions[0].item = 'guitar'),
      field: 'hotspots[1].interactions[0].item',
      message: /only with the use verb/,
    },
    {
      problem: 'a use without an item',
      file: OPENING,
      edit: (room) => (hotspot(room, 'board').interactions[0].verb = 'use'),
      field: 'hotspots[1].interactions[0].item',
      message: /is missing/,
    },
    {
      problem: 'a talk with an unknown character',
      file: PUB,
      edit: (room) => (hotspot(room, 'bartender').interactions[2].effects[0].talk = 'bouncer'),
      field: 'hotspots[1].interactions[2].effects[0].talk',
      message: /"bouncer" is not a known character/,
    },
    {
      problem: 'an unknown entity',
      file: COACH_STATION,
      edit: (room) => (hotspot(room, 'cop').target.entity = 'kazoo'),
      field: 'hotspots[1].target.entity',
      message: /"kazoo" is not a known character or object/,
    },
    {
      problem: 'an unknown item in a condition',
      file: CO_OP,
      edit: (room) => (hotspot(room, 'lesson-flyer').presentWhen[0].not.pickedUp = 'kazoo'),
      field: 'hotspots[22].presentWhen[0].not.pickedUp',
      message: /"kazoo" is not a known item/,
    },
    {
      problem: 'an unknown room visited',
      file: MAP,
      edit: (room) => (hotspot(room, 'high-street').presentWhen[0] = { visited: 'moon' }),
      field: 'hotspots[2].presentWhen[0].visited',
      message: /"moon" is not a known room/,
    },
    {
      problem: 'a world condition outside an item’s onUse',
      file: MAP,
      edit: (room) => (hotspot(room, 'high-street').presentWhen[0] = { world: 'street' }),
      field: 'hotspots[2].presentWhen[0].world',
      message: /only in an item's onUse/,
    },
    {
      problem: 'an unknown world to use an item in',
      file: ITEMS,
      edit: (file) => (file.items.map.onUse[MAP_IN_STREET].when[0].world = 'moon'),
      field: `items.map.onUse[${MAP_IN_STREET}].when[0].world`,
      message: /"moon" is not a known world/,
    },
    {
      problem: 'wearing an item the game hasn\'t (schema 1.36)',
      file: ITEMS,
      edit: (file) => (file.items.map.onUse[0].effects[0] = { wear: 'kazoo' }),
      field: 'items.map.onUse[0].effects[0].wear',
      message: /"kazoo" is not a known item/,
    },
    {
      problem: 'taking off an item the game hasn\'t',
      file: ITEMS,
      edit: (file) => (file.items.map.onUse[0].effects[0] = { takeOff: 'kazoo' }),
      field: 'items.map.onUse[0].effects[0].takeOff',
      message: /"kazoo" is not a known item/,
    },
    {
      problem: 'a condition on wearing an item the game hasn\'t',
      file: ITEMS,
      edit: (file) => (file.items.map.onUse[0].when[0] = { wearing: 'kazoo' }),
      field: 'items.map.onUse[0].when[0].wearing',
      message: /"kazoo" is not a known item/,
    },
    {
      problem: 'a pick-up when an item is used on its own',
      file: ITEMS,
      edit: (file) => (file.items.map.onUse[0].effects[0] = { pickUp: 'map' }),
      field: 'items.map.onUse[0].effects[0]',
      message: /only in a hotspot's interactions/,
    },
    {
      problem: 'a chat with an unknown character',
      file: COACH_STATION,
      edit: (room) => (room.onStart[0].effects[1] = { chat: 'ghost' }),
      field: 'onStart[0].effects[1].chat',
      message: /"ghost"/,
    },
    {
      problem: 'a pick-up in a cutscene',
      file: COACH_STATION,
      edit: (room) => (room.onStart[0].effects[1] = { pickUp: 'map' }),
      field: 'onStart[0].effects[1]',
      message: /only in a hotspot's interactions/,
    },
    {
      problem: 'a wait of no time',
      file: COACH_STATION,
      edit: (room) => (room.onStart[0].effects[2].wait = 0),
      field: 'onStart[0].effects[2].wait',
      message: /more than 0/,
    },
    {
      problem: 'a go-back that is not true',
      file: 'content/rooms/phone-map.json',
      edit: (room) => (hotspot(room, 'close').interactions[0].effects[0].goBack = false),
      field: 'hotspots[7].interactions[0].effects[0].goBack',
      message: /must be true/,
    },
    {
      problem: 'a line said by an unknown character',
      file: OPENING,
      edit: (room) => (hotspot(room, 'board').interactions[0].effects[0].by = 'bouncer'),
      field: 'hotspots[1].interactions[0].effects[0].by',
      message: /"bouncer" is not a known character/,
    },
    {
      problem: 'a character without a name',
      file: CHARACTERS,
      edit: (file) => delete file.characters[0].name,
      field: 'characters[0].name',
      message: /is missing/,
    },
    {
      problem: 'an object without a model',
      file: OBJECTS,
      edit: (file) => delete file.objects[0].model,
      field: 'objects[0].model',
      message: /is missing/,
    },
    {
      problem: 'an exit into another world',
      file: OPENING,
      edit: (room) => {
        const exit = hotspot(room, 'door').interactions[0].effects[0];
        exit.goTo = 'feed';
        delete exit.via;
      },
      field: 'hotspots[0].interactions[0].effects[0].goTo',
      message: /another world/,
    },
    {
      problem: 'an unknown world',
      file: OPENING,
      edit: (room) => (room.world = 'moon'),
      field: 'world',
      message: /"moon" is not a known world/,
    },
    {
      problem: 'a world starting in another world',
      file: WORLDS,
      edit: (file) => (file.worlds[1].start = 'pub'),
      field: 'worlds[1].start',
      message: /another world/,
    },
    {
      problem: 'an unknown item to start with',
      file: ITEMS,
      edit: (file) => (file.start = ['kazoo']),
      field: 'start[0]',
      message: /"kazoo" is not a known item/,
    },
    {
      problem: 'an item without a line',
      file: ITEMS,
      edit: (file) => (file.items.guitar.noUse = ' '),
      field: 'items.guitar.noUse',
      message: /is empty/,
    },
    {
      problem: 'an unknown item to use on an item',
      file: ITEMS,
      edit: (file) => (file.items['broken-guitar'].uses[0].item = 'kazoo'),
      field: 'items.broken-guitar.uses[0].item',
      message: /"kazoo" is not a known item/,
    },
    {
      problem: 'an exit when an item is used on another',
      file: ITEMS,
      edit: (file) => (file.items['broken-guitar'].uses[0].effects[0] = { goTo: 'pub' }),
      field: 'items.broken-guitar.uses[0].effects[0]',
      message: /goes only in a hotspot's interactions/,
    },
    {
      problem: 'a way into a world when an item is used on another',
      file: ITEMS,
      edit: (file) => (file.items['broken-guitar'].uses[0].effects[0] = { enterWorld: 'dream' }),
      field: 'items.broken-guitar.uses[0].effects[0]',
      message: /goes only in a hotspot's interactions/,
    },
    {
      problem: 'an unknown item in what unlocks a world',
      file: WORLDS,
      edit: (file) => (file.worlds[2].unlockWhen[0] = { has: 'kazoo' }),
      field: 'worlds[2].unlockWhen[0].has',
      message: /"kazoo" is not a known item/,
    },
    {
      problem: 'unlock conditions on a world that is not locked',
      file: WORLDS,
      edit: (file) => delete file.worlds[2].locked,
      field: 'worlds[2].unlockWhen',
      message: /only with locked/,
    },
    {
      problem: 'an unknown goal to reach',
      file: CHARACTERS,
      edit: (file) => (onFire(file)[1].effects[3].reachGoal = 'encore'),
      field: 'characters[0].triggers[0].onFire[1].effects[3].reachGoal',
      message: /"encore" is not a known goal/,
    },
    {
      problem: 'an unknown goal to add',
      file: CHARACTERS,
      edit: (file) => (onFire(file)[1].effects[3] = { addGoal: 'encore' }),
      field: 'characters[0].triggers[0].onFire[1].effects[3].addGoal',
      message: /"encore" is not a known goal/,
    },
    {
      problem: 'a move of something no hotspot places',
      file: CHARACTERS,
      edit: (file) => (onFire(file)[1].effects[3] = { move: 'bandstand', to: { x: 1, y: 2 } }),
      field: 'characters[0].triggers[0].onFire[1].effects[3].move',
      message: /must be "player" or a hotspot that places a character or object/,
    },
    {
      problem: 'a move with no point to go to',
      file: CHARACTERS,
      edit: (file) => (onFire(file)[1].effects[3] = { move: 'player' }),
      field: 'characters[0].triggers[0].onFire[1].effects[3].to',
      message: /./,
    },
    {
      problem: 'an unknown stat to change',
      file: CHARACTERS,
      edit: (file) => (onFire(file)[0].effects[1].changeStat = 'fame'),
      field: 'characters[0].triggers[0].onFire[0].effects[1].changeStat',
      message: /"fame" is not a known stat/,
    },
    {
      problem: 'a pickup in a trigger reaction',
      file: CHARACTERS,
      edit: (file) => (onFire(file)[0].effects[0] = { pickUp: 'guitar' }),
      field: 'characters[0].triggers[0].onFire[0].effects[0]',
      message: /goes only in a hotspot's interactions/,
    },
    // scenes spec, "A look over an ending"
    {
      problem: 'a look over an act the engine has not got',
      file: ACTS,
      edit: (file) => (file.acts[0].filter = 'vhs'),
      field: 'acts[0].filter',
      message: /must be "glitter" or "sepia"/,
    },
    {
      problem: 'an unknown act to start next',
      file: ACTS,
      edit: (file) => (file.acts[0].next[0].act = '5'),
      field: 'acts[0].next[0].act',
      message: /"5" is not a known act/,
    },
    {
      problem: 'an unknown stat to choose the next act by',
      file: ACTS,
      edit: (file) => (file.acts[6].next[0].when = [{ stat: 'fame', atLeast: 1 }]),
      field: 'acts[6].next[0].when[0].stat',
      message: /"fame" is not a known stat/,
    },
    {
      problem: 'a next act that may not start',
      file: ACTS,
      edit: (file) => (file.acts[6].next[4].when = [{ stat: 'practice', atLeast: 1 }]),
      field: 'acts[6].next[4].when',
      message: /left out of the last entry/,
    },
    {
      problem: 'an unknown item an act starts with',
      file: ACTS,
      edit: (file) => (file.acts[1].startWith = [{ has: 'lute' }]),
      field: 'acts[1].startWith[0].has',
      message: /"lute" is not a known item/,
    },
    {
      problem: 'a goal an act starts with',
      file: ACTS,
      edit: (file) => (file.acts[1].startWith = [{ flag: 'arrived' }, { not: { goal: 'working-guitar' } }]),
      field: 'acts[1].startWith[1].not.goal',
      message: /can't be in an act's startWith/,
    },
    {
      problem: 'an act that starts in a room the game hasn\'t',
      file: ACTS,
      edit: (file) => (file.acts[1].start = { room: 'nowhere' }),
      field: 'acts[1].start.room',
      message: /"nowhere" is not a known room/,
    },
    {
      problem: 'an act that starts at no point',
      file: ACTS,
      edit: (file) => (file.acts[1].start = { room: 'pub', at: 'the bar' }),
      field: 'acts[1].start.at',
      message: /./,
    },
    {
      problem: "an act's opening picking something up (schema 1.35)",
      file: ACTS,
      edit: (file) => (file.acts[1].onStart = [{ say: 'Act two.' }, { pickUp: 'guitar' }]),
      field: 'acts[1].onStart[1]',
      message: /only in a hotspot's interactions/,
    },
    {
      problem: "an act's opening talking to a character",
      file: ACTS,
      edit: (file) => (file.acts[1].onStart = [{ talk: 'bartender' }]),
      field: 'acts[1].onStart[0]',
      message: /only in a hotspot's interactions/,
    },
    {
      problem: "an act's opening that isn't a list of effects",
      file: ACTS,
      edit: (file) => (file.acts[1].onStart = { say: 'Act two.' }),
      field: 'acts[1].onStart',
      message: /./,
    },
    {
      problem: 'a goal id in two acts',
      file: ACTS,
      edit: (file) => file.acts[8].goals.push({ id: 'working-guitar', name: 'Again' }),
      field: 'acts[8].goals[1].id',
      message: /another goal/,
    },
    {
      problem: 'a nested goal id used by another goal',
      file: ACTS,
      edit: (file) => (file.acts[3].goals[0].goals = [{ id: 'working-guitar', name: 'Again' }]),
      field: 'acts[3].goals[1].goals[1].goals[1].goals[1].id',
      message: /another goal/,
    },
    {
      problem: 'a goal that opens an unknown goal',
      file: ACTS,
      edit: (file) => (file.acts[3].goals[0].opens = ['encore']),
      field: 'acts[3].goals[0].opens[0]',
      message: /goal/,
    },
    {
      problem: 'a goal that opens a goal of another act',
      file: ACTS,
      edit: (file) => (file.acts[3].goals[0].opens = ['star-act2']),
      field: 'acts[3].goals[0].opens[0]',
      message: /another act/,
    },
    {
      problem: 'what reaching a goal does picking something up',
      file: ACTS,
      edit: (file) => (file.acts[3].goals[0].onReach = [{ effects: [{ pickUp: 'guitar' }] }]),
      field: 'acts[3].goals[0].onReach[0].effects[0]',
      message: /only in a hotspot's interactions/,
    },
    {
      problem: 'what reaching a goal does adding an unknown goal',
      file: ACTS,
      edit: (file) => (file.acts[3].goals[0].onReach = [{ effects: [{ addGoal: 'encore' }] }]),
      field: 'acts[3].goals[0].onReach[0].effects[0].addGoal',
      message: /goal/,
    },
    {
      problem: 'a hidden that is not true or false',
      file: ACTS,
      edit: (file) => (file.acts[3].goals[0].hidden = 'yes'),
      field: 'acts[3].goals[0].hidden',
      message: /true or false/,
    },
    {
      problem: 'an unknown goal shown',
      file: ACTS,
      edit: (file) => (file.acts[6].next[0].when[0] = { shown: 'encore' }),
      field: 'acts[6].next[0].when[0].shown',
      message: /"encore" is not a known goal/,
    },
    {
      problem: 'an act without goals',
      file: ACTS,
      edit: (file) => (file.acts[8].goals = []),
      field: 'acts[8].goals',
      message: /at least one goal/,
      // Every act's goals are named by some room, which then names an unknown goal too.
      elsewhere: true,
    },
    {
      problem: 'a duplicate stat id',
      file: STATS,
      edit: (file) => file.stats.unshift({ ...file.stats[1] }),
      field: 'stats[2].id',
      message: /another stat/,
    },
    {
      problem: 'an item model that is empty',
      file: ITEMS,
      edit: (file) => (file.items['broken-guitar'].model = '   '),
      field: 'items.broken-guitar.model',
      message: /is empty/,
    },
    {
      problem: 'an item model that is not a string',
      file: ITEMS,
      edit: (file) => (file.items['broken-guitar'].model = 42),
      field: 'items.broken-guitar.model',
      message: /must be a string/,
    },
  ])('reports $problem with its file and field', ({ file, edit, field, message, elsewhere }) => {
    const problems = validateContent(broken(file, edit)).filter((p) => !elsewhere || p.file === file);
    expect(problems).toEqual([{ file, field, message: expect.stringMatching(message) }]);
  });

  // A changed world id also leaves the rooms that were in that world in an unknown one. The dream is
  // changed, as the online world's own press goes into it by its id.
  it.each<{ problem: string; edit: (file: Json) => void; message: RegExp }>([
    { problem: 'a duplicate world id', edit: (file) => (file.worlds[2].id = file.worlds[0].id), message: /another world/ },
    { problem: 'a world id that is not a string', edit: (file) => (file.worlds[2].id = 7), message: /must be a string/ },
  ])('reports $problem once, in worlds.json', ({ edit, message }) => {
    const issues = validateContent(broken(WORLDS, edit)).filter((issue) => issue.file === WORLDS);
    expect(issues).toEqual([{ file: WORLDS, field: 'worlds[2].id', message: expect.stringMatching(message) }]);
  });

  it('reports a missing file', () => {
    const { [ITEMS]: _, ...rest } = files;
    expect(validateContent(rest)).toContainEqual({ file: ITEMS, field: '', message: 'is missing' });
  });

  it('fails to load broken content, listing every problem', () => {
    const content = broken(OPENING, (r) => {
      delete r.label;
      hotspot(r, 'door').interactions[0].effects[0].goTo = 'cellar';
    });
    expect(() => loadContent(content)).toThrow(
      [
        "The content doesn't hold together:",
        '  content/rooms/opening.json label: is missing',
        '  content/rooms/opening.json hotspots[0].interactions[0].effects[0].goTo: "cellar" is not a known room',
      ].join('\n'),
    );
  });
});
