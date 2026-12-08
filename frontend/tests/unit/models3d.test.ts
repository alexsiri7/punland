import { AnimationClip, BoxGeometry, Group, Mesh, MeshStandardMaterial, MeshToonMaterial } from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { models as registry } from '../../src/assets/registry';
import { Models } from '../../src/presentation/three3d/models';

// A model whose file fails to load is left out of the room rather than taking the room down.

describe('the 3D renderer, loading models', () => {
  afterEach(() => vi.restoreAllMocks());

  it('gives no model for a file that fails to load, and tries again next time', async () => {
    vi.spyOn(console, 'warn').mockImplementation(() => {});
    const load = vi
      .spyOn(GLTFLoader.prototype, 'loadAsync')
      .mockRejectedValueOnce(new Error('404'))
      .mockResolvedValueOnce({ scene: new Group(), animations: [] } as never);
    const models = new Models(registry);

    await expect(models.instance('character/protagonist')).resolves.toBeNull();
    await expect(models.instance('character/protagonist')).resolves.toBeInstanceOf(Group);
    expect(load).toHaveBeenCalledTimes(2);
  });

  it("gives each copy the file's clips", async () => {
    const walk = new AnimationClip('walk', 1, []);
    vi.spyOn(GLTFLoader.prototype, 'loadAsync').mockResolvedValue({ scene: new Group(), animations: [walk] } as never);
    const models = new Models(registry);

    const copies = await Promise.all([models.instance('character/protagonist'), models.instance('character/protagonist')]);
    expect(copies[0]).not.toBe(copies[1]);
    for (const copy of copies) expect(AnimationClip.findByName(copy!.animations, 'walk')).toBe(walk);
  });

  it('keeps alpha-blended transparency on toon materials and turns off shadow casting for glass', async () => {
    const scene = new Group();
    const glass = new Mesh(
      new BoxGeometry(0.2, 0.2, 0.2),
      new MeshStandardMaterial({ name: 'cloche-glass', color: 0xc8e0df, transparent: true, opacity: 0.25 }),
    );
    glass.name = 'cloche-glass';
    const solid = new Mesh(
      new BoxGeometry(0.1, 0.1, 0.1),
      new MeshStandardMaterial({ name: 'cheese', color: 0xe8b566 }),
    );
    solid.name = 'cheese';
    scene.add(glass, solid);
    vi.spyOn(GLTFLoader.prototype, 'loadAsync').mockResolvedValue({ scene, animations: [] } as never);
    const models = new Models(registry);

    const copy = await models.instance('object/flyer');
    const loadedGlass = copy?.getObjectByName('cloche-glass') as Mesh;
    const loadedSolid = copy?.getObjectByName('cheese') as Mesh;
    expect(loadedGlass.material).toBeInstanceOf(MeshToonMaterial);
    expect((loadedGlass.material as MeshToonMaterial).transparent).toBe(true);
    expect((loadedGlass.material as MeshToonMaterial).opacity).toBeCloseTo(0.25);
    expect((loadedGlass.material as MeshToonMaterial).depthWrite).toBe(false);
    expect(loadedGlass.castShadow).toBe(false);
    expect((loadedSolid.material as MeshToonMaterial).transparent).toBe(false);
    expect(loadedSolid.castShadow).toBe(true);
  });
});
