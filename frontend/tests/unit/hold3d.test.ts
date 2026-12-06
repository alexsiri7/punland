import { Object3D } from 'three';
import { describe, expect, it } from 'vitest';
import type { Registry } from '../../src/assets/registry';
import type { ModelId } from '../../src/domain';
import { Three3dRenderer } from '../../src/presentation/three3d/renderer';

// Carrying something on the rounds (scenes spec, "Stops on the rounds"): a stop that puts a prop
// away, or holds another, wins over an earlier hold whose model is still loading.

/** A renderer drawing a room that records what each holder is given, with model loads the test resolves. */
function rendererWithLoads() {
  const renderer = new Three3dRenderer({} as unknown as Registry);
  const held = new Map<string, ModelId | null>();
  const loads = new Map<ModelId, (object: Object3D) => void>();
  const internals = renderer as unknown as { room: unknown; models: unknown };
  internals.room = { hold: (who: string, _object: Object3D | null, model: ModelId | null) => held.set(who, model) };
  internals.models = { instance: (id: ModelId) => new Promise<Object3D>((resolve) => loads.set(id, resolve)) };
  const load = async (id: ModelId) => {
    loads.get(id)!(new Object3D());
    await Promise.resolve();
  };
  return { renderer, held, load };
}

describe('the 3D renderer, holding', () => {
  it('A put-away while the held model is still loading: the model, once loaded, is not put in their hands', async () => {
    const { renderer, held, load } = rendererWithLoads();
    renderer.hold('waitress', 'object/plate' as ModelId);
    renderer.hold('waitress', null);
    await load('object/plate' as ModelId);
    expect(held.get('waitress')).toBeNull();
  });

  it('Two holds, the earlier model loading last: the later one stays in their hands', async () => {
    const { renderer, held, load } = rendererWithLoads();
    renderer.hold('waitress', 'object/plate' as ModelId);
    renderer.hold('waitress', 'object/tray' as ModelId);
    await load('object/tray' as ModelId);
    await load('object/plate' as ModelId);
    expect(held.get('waitress')).toBe('object/tray');
  });

  it("A hold for one holder does not drop another's loading model", async () => {
    const { renderer, held, load } = rendererWithLoads();
    renderer.hold('waitress', 'object/plate' as ModelId);
    renderer.hold('cook', null);
    await load('object/plate' as ModelId);
    expect(held.get('waitress')).toBe('object/plate');
  });
});
