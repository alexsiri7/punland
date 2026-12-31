import { describe, expect, it } from 'vitest';
import { readGlb } from '../../../src/assets/glb';
import { validateAssets } from '../../../src/assets/validate';
import { loadContent } from '../../../src/content';
import type { RoomId } from '../../../src/domain';
import registryFile from '../../../src/assets/models.json';
import { modelFiles } from '../support/files';

// The model registry (docs/ARCHITECTURE.md, section 6) checked against the content and the model
// files: each problem names the file and the field it is in.

const content = loadContent();
type Content = typeof content;

function hotspotIn(rooms: Content['rooms'], room: string, id: string) {
  return rooms[room]!.hotspots.find((h) => h.id === id)!;
}

type Json = Record<string, any>;

/** models.json, with `edit` applied to a copy of the entry `id`. */
/** Where a model sits in the registry: Annie's export decides the order. */
const indexOf = (id: string) => registryFile.models.findIndex((model) => model.id === id);

function broken(id: string, edit: (model: Json) => void): Json {
  const copy = structuredClone(registryFile) as Json;
  edit(copy.models.find((model: Json) => model.id === id));
  return copy;
}

describe('the model registry', () => {
  it('passes today’s models, content and model files', () => {
    expect(validateAssets(registryFile, content, modelFiles)).toEqual([]);
  });

  it('exports state_full first on every object model that has a full state', () => {
    const objectFiles = Object.entries(modelFiles).filter(([file]) => file.startsWith('models/objects/'));
    let checkedWithFull = 0;
    for (const [file, bytes] of objectFiles) {
      const glb = readGlb(bytes);
      const states: string[] = [];
      const walk = (index: number) => {
        const node = glb.nodes[index];
        if (!node) return;
        if (node.name.startsWith('state_') && node.name.length > 'state_'.length) {
          states.push(node.name);
          return;
        }
        for (const child of node.children) walk(child);
      };
      for (const root of glb.roots) walk(root);
      if (states.includes('state_full')) {
        checkedWithFull++;
        expect(states[0], `${file}: state_* nodes are [${states.join(', ')}]`).toBe('state_full');
      }
    }
    expect(checkedWithFull).toBeGreaterThan(0);
  });

  it.each<{
    problem: string;
    registry: Json;
    files?: Record<string, Uint8Array>;
    file: string;
    field: string;
    message: RegExp;
  }>([
    {
      problem: 'a duplicate id',
      registry: broken('object/flyer', (model) => (model.id = 'character/bartender')),
      file: 'assets/models.json',
      field: `models[${indexOf('object/flyer')}].id`,
      message: /another model/,
    },
    {
      problem: 'an unknown kind',
      registry: broken('object/flyer', (model) => (model.kind = 'prop')),
      file: 'assets/models.json',
      field: `models[${indexOf('object/flyer')}].kind`,
      message: /must be scene, character or object/,
    },
    {
      problem: 'a missing model',
      registry: broken('object/flyer', (model) => (model.id = 'object/poster')),
      file: 'content/objects.json',
      field: 'objects[id=lesson-flyer].model',
      message: /"object\/flyer" is not in the model registry/,
    },
    {
      problem: 'a model of the wrong kind',
      registry: broken('character/bartender', (model) => (model.kind = 'object')),
      file: 'content/characters.json',
      field: 'characters[id=bartender].model',
      message: /is a object, not a character/,
    },
    {
      problem: 'a room model that is not a scene',
      registry: broken('scene/pub', (model) => (model.kind = 'object')),
      file: 'content/rooms/pub.json',
      field: 'model',
      message: /is a object, not a scene/,
    },
    {
      problem: 'a model with no model file',
      registry: broken('object/broken-guitar', (model) => delete model.model3d),
      file: 'assets/models.json',
      field: `models[${indexOf('object/broken-guitar')}].model3d`,
      message: /must be an object/,
    },
    {
      problem: 'a model file not named after its id',
      registry: broken('object/flyer', (model) => (model.model3d.file = 'models/objects/Flyer.glb')),
      file: 'assets/models.json',
      field: 'models[id=object/flyer].model3d.file',
      message: /must be "models\/objects\/flyer.glb"/,
    },
    {
      problem: 'a finished model on the shared stand-in',
      registry: broken('object/flyer', (model) => {
        model.model3d.file = 'models/objects/placeholder.glb';
        model.model3d.placeholder = false;
      }),
      file: 'assets/models.json',
      field: 'models[id=object/flyer].model3d.file',
      message: /must be "models\/objects\/flyer.glb", after the model id$/,
    },
    {
      problem: 'a missing model file',
      registry: registryFile,
      files: Object.fromEntries(Object.entries(modelFiles).filter(([path]) => !path.endsWith('broken-guitar.glb'))),
      file: 'assets/models.json',
      field: 'models[id=object/broken-guitar].model3d.file',
      message: /"models\/objects\/broken-guitar.glb" is not under public/,
    },
    {
      problem: 'a model file that breaks the asset contract',
      registry: registryFile,
      files: { ...modelFiles, 'models/characters/bartender.glb': modelFiles['models/objects/flyer.glb']! },
      file: 'public/models/characters/bartender.glb',
      field: 'nodes: anchor_head',
      message: /has no node "anchor_head"/,
    },
    {
      problem: "a character far from the registry's height",
      registry: broken('character/protagonist', (model) => (model.model3d.height = 2.5)),
      file: 'public/models/characters/protagonist.glb',
      field: 'origin: height',
      message: /the registry says about 2.5 m/,
    },
  ])('reports $problem by file and field', ({ registry, files = modelFiles, file, field, message }) => {
    expect(validateAssets(registry, content, files)).toContainEqual({
      file,
      field,
      message: expect.stringMatching(message),
    });
  });

  it('lets a placeholder model use its kind’s shared stand-in, the crate', () => {
    // models spec, "A model asked for before it is made"
    const registry = broken('object/flyer', (model) => {
      model.model3d.file = 'models/objects/placeholder.glb';
      model.model3d.placeholder = true;
    });
    expect(validateAssets(registry, content, modelFiles)).toEqual([]);
  });

  it("reports a scene file without the hit node of one of its room's parts", () => {
    const files = { ...modelFiles, 'models/scenes/opening.glb': modelFiles['models/scenes/pub.glb']! };
    expect(validateAssets(registryFile, content, files)).toContainEqual({
      file: 'public/models/scenes/opening.glb',
      field: 'nodes: hit_board',
      message: expect.stringMatching(/no node "hit_board" for the hotspot "board" of content\/rooms\/opening.json/),
    });
  });

  /**
   * A point well off the floor of `room`, in its units: in scene pixels (x, y), up in the sky
   * where its camera sees no floor, or in metres 60 m behind the floor's front, past its set.
   */
  const off = (rooms: Content['rooms'], room: string, x: number, y: number) =>
    rooms[room]!.units === 'metres' ? { x: 0, y: -60 } : { x, y };

  it.each<{ point: string; edit: (rooms: Content['rooms']) => void; file: string; field: string }>([
    { point: 'a start', edit: (rooms) => (rooms.feed!.start = off(rooms, 'feed', 640, 200)), file: 'feed', field: 'start' },
    {
      point: 'a corner of the floor',
      edit: (rooms) => (rooms.dream!.walkable[1] = off(rooms, 'dream', 1170, 300)),
      file: 'dream',
      field: 'walkable[1]',
    },
    {
      point: 'where an entity stands',
      edit: (rooms) => Object.assign(hotspotIn(rooms, 'pub', 'bartender').target, { at: off(rooms, 'pub', 1010, 100) }),
      file: 'pub',
      field: 'hotspots[id=bartender].target.at',
    },
    {
      point: "a stop on a character's rounds",
      edit: (rooms) => {
        const crow = hotspotIn(rooms, 'pub', 'third-crow').target as Record<string, unknown>;
        delete crow.seat;
        delete crow.pose;
        crow.patrol = {
          path: [{ x: 1.2, y: -0.6 }, { at: off(rooms, 'pub', 1010, 100), clip: 'use' }],
          pauseMs: 4200,
        };
      },
      file: 'pub',
      field: 'hotspots[id=third-crow].target.patrol.path[1].at',
    },
    {
      point: 'where a character looks (#452)',
      edit: (rooms) => Object.assign(hotspotIn(rooms, 'holding-pen', 'bartender').target, { faces: off(rooms, 'holding-pen', 640, 100) }),
      file: 'holding-pen',
      field: 'hotspots[id=bartender].target.faces',
    },
    {
      point: 'an exit into the room',
      edit: (rooms) =>
        Object.assign(hotspotIn(rooms, 'pub', 'door').interactions[5]!.effects[1]!, { at: off(rooms, 'opening', 705, 150) }),
      file: 'pub',
      field: 'hotspots[id=door].interactions[5].effects[1].at',
    },
  ])("reports $point that misses the floor of the room's scene file", ({ edit, file, field }) => {
    const given = structuredClone(content) as Content;
    edit(given.rooms);
    // Seen from cam_main in scene pixels, straight down in metres.
    const misses = /(does not land on|is not on) the "floor" of public\/models\/scenes\//;
    expect(validateAssets(registryFile, given, modelFiles)).toEqual([
      { file: `content/rooms/${file}.json`, field, message: expect.stringMatching(misses) },
    ]);
  });

  it('refuses an item model that is missing or not an object, and allows an item without one', () => {
    const missing = structuredClone(content) as Content;
    missing.items['broken-guitar']!.model = 'object/not-in-registry';
    expect(validateAssets(registryFile, missing, modelFiles)).toEqual([
      {
        file: 'content/items.json',
        field: 'items.broken-guitar.model',
        message: '"object/not-in-registry" is not in the model registry',
      },
    ]);

    const wrongKind = structuredClone(content) as Content;
    wrongKind.items['broken-guitar']!.model = 'character/bartender';
    expect(validateAssets(registryFile, wrongKind, modelFiles)).toEqual([
      {
        file: 'content/items.json',
        field: 'items.broken-guitar.model',
        message: '"character/bartender" is a character, not a object',
      },
    ]);

    const fallbackOnly = structuredClone(content) as Content;
    (fallbackOnly.items as Record<string, Content['items'][string]>)['svg-only-item'] = {
      name: 'SVG only',
      noUse: 'Nothing.',
    };
    expect(validateAssets(registryFile, fallbackOnly, modelFiles)).toEqual([]);
  });

  it("reports where an act starts that misses the floor of its room's scene file (schema 1.34)", () => {
    const given = structuredClone(content) as Content;
    const act = given.acts[1]!;
    act.start = { room: 'opening' as RoomId, at: off(given.rooms, 'opening', 705, 150) };
    expect(validateAssets(registryFile, given, modelFiles)).toEqual([
      { file: 'content/acts.json', field: `acts[id=${act.id}].start.at`, message: expect.stringMatching(/the "floor" of public\/models\/scenes\/opening/) },
    ]);
    act.start = { room: 'opening' as RoomId };
    expect(validateAssets(registryFile, given, modelFiles)).toEqual([]);
  });
});
