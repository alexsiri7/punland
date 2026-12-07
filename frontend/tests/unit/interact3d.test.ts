import { BoxGeometry, Group, Mesh, PerspectiveCamera } from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { describe, expect, it } from 'vitest';
import type { ModelId } from '../../src/domain';
import type { SceneView } from '../../src/presentation/renderer';
import type { Models } from '../../src/presentation/three3d/models';
import { Room } from '../../src/presentation/three3d/room';
import { modelFiles } from './support/files';

// Models spec, "Interactions fit what they reach" (#500): the player reaches for a hotspot by how
// high it is, and a clip's length and its hand's contact come from the model.

const loader = new GLTFLoader();
async function glb(path: string): Promise<Group> {
  const gltf = await loader.parseAsync(modelFiles[path]!.slice().buffer, '');
  gltf.scene.animations = gltf.animations;
  return gltf.scene;
}

async function coachStation(): Promise<Room> {
  const [scene, player] = [await glb('models/scenes/coach-station.glb'), await glb('models/characters/protagonist.glb')];
  return Room.build(
    {
      room: 'coach-station',
      model: 'scene/coach-station',
      units: 'metres',
      entities: [
        { hotspot: 'map-stand', node: 'map-stand', visible: true },
        { hotspot: 'bench', node: 'bench', visible: true },
      ],
      player: { model: 'character/protagonist', at: { x: -1.15, y: -1.75 }, visible: true },
    } as unknown as SceneView,
    { instance: async (id: ModelId) => (id === 'scene/coach-station' ? scene : player) } as unknown as Models,
  );
}

/** A scene with a low box, a mid one and a high one, each a part of the scene. */
async function shelves(): Promise<Room> {
  const scene = new Group();
  const camera = new PerspectiveCamera(30);
  camera.name = 'cam_main';
  camera.position.set(0, 1.5, 8);
  const box = (name: string, top: number) => {
    const mesh = new Mesh(new BoxGeometry(0.4, 0.2, 0.4));
    mesh.name = `hit_${name}`;
    mesh.position.set(0, top - 0.1, -1);
    return mesh;
  };
  scene.add(camera, box('low', 0.3), box('mid', 1), box('high', 1.6));
  const player = await glb('models/characters/protagonist.glb');
  return Room.build(
    {
      room: 'shop',
      model: 'scene/shop',
      units: 'metres',
      entities: ['low', 'mid', 'high'].map((node) => ({ hotspot: node, node, visible: true })),
      player: { model: 'character/protagonist', at: { x: 0, y: 0 }, visible: true },
    } as unknown as SceneView,
    { instance: async (id: ModelId) => (id === 'scene/shop' ? scene : player) } as unknown as Models,
  );
}

describe('the 3D renderer, interactions', () => {
  it('reaches low, at mid height or high by the top of what it reaches for against the player', async () => {
    const r = await shelves();
    expect(['low', 'mid', 'high'].map((h) => r.reach(h))).toEqual(['pickup', 'reach_mid', 'reach_high']);
  });

  it("reaches for the coach station's map at mid height", async () => {
    const r = await coachStation();
    expect(r.reach('map-stand')).toBe('reach_mid');
    expect(r.reach('nothing')).toBeNull();
  });

  it("times a clip by the model's own: its length, and when the hand meets what it reaches", async () => {
    const r = await coachStation();
    const reach = r.clipTiming('player', 'reach_mid')!;
    expect(reach.ms).toBeGreaterThan(300);
    expect(reach.contactMs).toBeGreaterThan(0);
    expect(reach.contactMs).toBeLessThan(reach.ms);
    expect(r.clipTiming('player', 'look')?.contactMs).toBeNull();
    expect(r.clipTiming('nobody', 'look')).toBeNull();
  });
});
