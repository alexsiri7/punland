import { describe, expect, it } from 'vitest';
import { checkModel } from '../../src/assets/contract';
import type { ModelKind } from '../../src/assets/registry';
import { CHARACTER, fixtures, glb, type Model, scene } from '../fixtures/models/glb';

// The rules of the asset contract (docs/ARCHITECTURE.md, section 8) beyond the ones the models
// spec's acceptance test names (models.acceptance.test.ts): each case breaks one rule.

const OBJECT: Model = {
  boxes: [{ name: 'crate', from: [-0.2, 0, -0.2], size: [0.4, 0.4, 0.4], color: '#8A5A34', material: 'wood' }],
};

/** `model` with every box moved by `by`. */
function moved(model: Model, by: [number, number, number], which = (_: string) => true): Model {
  const boxes = model.boxes.map((box) =>
    which(box.name) ? { ...box, from: box.from.map((v, i) => v + by[i]!) as [number, number, number] } : box,
  );
  return { ...model, boxes };
}

function withoutCamera({ camera: _, ...model }: Model): Model {
  return model;
}

/** The character fixture's bytes with the 32-bit word at `offset` set to `word`. */
function patched(offset: number, word: number): Uint8Array {
  const bytes = fixtures.character();
  new DataView(bytes.buffer).setUint32(offset, word, true);
  return bytes;
}

describe('the asset contract', () => {
  it('counts what a character can wear apart from the character, each piece with a budget of its own', () => {
    // One box is 12 triangles; `bulk` fills the character's own budget to the last triangle.
    const own = CHARACTER.boxes.length * 12;
    const hat = { ...CHARACTER.boxes[0]!, name: 'worn_hat' };
    const full = { ...CHARACTER, bulk: 8_000 - own };
    const breaches = (model: Model) => checkModel(glb(model), 'character', 'models/characters/cat.glb').map((b) => b.rule).filter((rule) => rule === 'budget: triangles');
    expect(breaches(full)).toEqual([]);
    expect(breaches({ ...full, boxes: [...full.boxes, hat] })).toEqual([]);
    expect(breaches({ ...full, boxes: [...full.boxes, { ...hat, name: 'hat' }] })).toEqual(['budget: triangles']);
    // A worn piece over its own budget is refused, however small the rest is.
    expect(breaches({ ...CHARACTER, bulk: 1_000, bulkName: 'worn_hat' })).toEqual([]);
    expect(breaches({ ...CHARACTER, bulk: 1_001, bulkName: 'worn_hat' })).toEqual(['budget: triangles']);
  });

  it.each<{ rule: string; kind: ModelKind; model: Model }>([
    { rule: 'format: glTF 2.0', kind: 'character', model: { ...CHARACTER, version: '1.0' } },
    {
      rule: 'format: extensionsRequired',
      kind: 'character',
      model: { ...CHARACTER, extensionsRequired: ['KHR_materials_unlit'] },
    },
    {
      rule: 'format: EXT_meshopt_compression',
      kind: 'character',
      model: { ...CHARACTER, extensions: ['EXT_meshopt_compression'] },
    },
    { rule: 'format: KHR_texture_basisu', kind: 'object', model: { ...OBJECT, extensions: ['KHR_texture_basisu'] } },
    { rule: 'nodes: floor', kind: 'scene', model: { ...scene(), boxes: scene().boxes.filter((b) => b.name !== 'floor') } },
    { rule: 'nodes: cam_main', kind: 'scene', model: withoutCamera(scene()) },
    {
      rule: 'nodes: cam_main',
      kind: 'scene',
      model: { ...scene(), camera: { name: 'cam_main', at: [0, 1.6, 4], type: 'orthographic' } },
    },
    {
      rule: 'nodes: seat_bench',
      kind: 'scene',
      model: { ...scene(), empties: [{ name: 'seat_bench', at: [1, 0, -2] }] },
    },
    {
      rule: 'nodes: leaf_door',
      kind: 'scene',
      model: { ...scene(), empties: [{ name: 'leaf_door', at: [0.2, 0, -5] }] },
    },
    { rule: 'animations: idle', kind: 'character', model: { ...CHARACTER, clips: ['walk'] } },
    { rule: 'animations: names', kind: 'character', model: { ...CHARACTER, clips: ['idle', 'walk', 'Talk'] } },
    { rule: 'animations: stand_up', kind: 'character', model: { ...CHARACTER, clips: ['idle', 'walk', 'sit', 'sit_down'] } },
    { rule: 'animations: sit', kind: 'character', model: { ...CHARACTER, clips: ['idle', 'walk', 'sit_down', 'stand_up'] } },
    { rule: 'budget: triangles', kind: 'object', model: { ...OBJECT, bulk: 2_001 } },
    { rule: 'budget: joints', kind: 'character', model: { ...CHARACTER, joints: 65 } },
    { rule: 'budget: bytes', kind: 'character', model: { ...CHARACTER, filler: 1_500_001 } },
    { rule: 'budget: bytes', kind: 'object', model: { ...OBJECT, filler: 300_001 } },
    { rule: 'budget: joint influences', kind: 'character', model: { ...CHARACTER, influences: 8 } },
    {
      rule: 'units: scale',
      kind: 'object',
      model: { ...OBJECT, boxes: [{ ...OBJECT.boxes[0]!, size: [0.2, 0.2, 0.2], scale: [2, 2, 2] }] },
    },
    {
      rule: 'units: scale',
      kind: 'object',
      model: { ...OBJECT, boxes: [{ ...OBJECT.boxes[0]!, scale: [-1, 1, 1] }] },
    },
    { rule: 'origin: base', kind: 'character', model: moved(CHARACTER, [0, 0.5, 0]) },
    { rule: 'origin: base', kind: 'object', model: moved(OBJECT, [1, 0, 0]) },
    { rule: 'origin: base', kind: 'object', model: moved(OBJECT, [0, -0.5, 0]) },
    { rule: 'origin: bounds', kind: 'object', model: { ...OBJECT, boxes: [] } },
    { rule: 'origin: floor', kind: 'scene', model: moved(scene(), [0, 0.5, 0], (name) => name === 'floor') },
    { rule: 'origin: scene', kind: 'scene', model: moved(scene(), [0, 0, -1], (name) => name === 'floor') },
  ])('reports a $kind that breaks "$rule"', ({ rule, kind, model }) => {
    expect(checkModel(glb(model), kind, 'models/broken.glb')).toContainEqual({
      file: 'models/broken.glb',
      rule,
      message: expect.any(String),
    });
  });

  it('passes a scene with seats above its floor and a door leaf under its hit node', () => {
    const model: Model = {
      ...scene(),
      empties: [
        { name: 'seat_bench', at: [1, 0.45, -2] },
        { name: 'leaf_door', at: [0, 0, 0], parent: 'hit_door' },
        { name: 'spawn_door', at: [0.65, 0, -5.8] },
      ],
    };
    expect(checkModel(glb(model), 'scene', 'models/scenes/street.glb')).toEqual([]);
  });

  it('passes a character that sits down, sits and stands up again', () => {
    const model = { ...CHARACTER, clips: ['idle', 'walk', 'sit', 'sit_down', 'stand_up'] };
    expect(checkModel(glb(model), 'character', 'models/characters/sitter.glb')).toEqual([]);
  });

  it('passes a valid object', () => {
    expect(checkModel(glb(OBJECT), 'object', 'models/objects/crate.glb')).toEqual([]);
  });

  it('passes an object modelled at shelf height above its floor origin', () => {
    expect(checkModel(glb(moved(OBJECT, [0, 0.9, 0])), 'object', 'models/objects/shelf-prop.glb')).toEqual([]);
  });

  it.each([
    { problem: 'a file too short to be glb', bytes: () => new Uint8Array(12), message: /is not a glb file/ },
    { problem: 'a wrong magic number', bytes: () => patched(0, 0x12345678), message: /is not a glb file/ },
    { problem: 'a glb container version 1', bytes: () => patched(4, 1), message: /container version 1, not 2/ },
    { problem: 'a truncated file', bytes: () => fixtures.character().slice(0, -4), message: /bytes long, but is/ },
    { problem: 'a first chunk that is not JSON', bytes: () => patched(16, 0x004e4942), message: /JSON chunk/ },
    { problem: 'a JSON chunk longer than the file', bytes: () => patched(12, 0xffffff), message: /JSON chunk/ },
    {
      problem: 'a JSON chunk that does not parse',
      bytes: () => {
        const bytes = fixtures.character();
        bytes[20] = 0x7d;
        return bytes;
      },
      message: /not JSON/,
    },
  ])('reports $problem as "format: glb"', ({ bytes, message }) => {
    expect(checkModel(bytes(), 'character', 'models/broken.glb')).toEqual([
      { file: 'models/broken.glb', rule: 'format: glb', message: expect.stringMatching(message) },
    ]);
  });
});
