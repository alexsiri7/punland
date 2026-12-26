import { BoxGeometry, Group, Mesh, MeshBasicMaterial, PerspectiveCamera, PlaneGeometry } from 'three';
import { describe, expect, it } from 'vitest';
import type { ModelId } from '../../src/domain';
import type { SceneView } from '../../src/presentation/renderer';
import type { Models } from '../../src/presentation/three3d/models';
import { Room } from '../../src/presentation/three3d/room';

// Worlds spec, "Memories glow with their feelings" (schema 1.109): the 3D renderer draws the light round a
// memory, whether its feeling is known as the room is built or learned later.

function sceneModel(): Group {
  const camera = new PerspectiveCamera(30);
  camera.name = 'cam_main';
  camera.position.set(0, 1.5, 8);
  camera.lookAt(0, 0.8, 0);
  const floor = new Mesh(new PlaneGeometry(20, 20));
  floor.name = 'floor';
  floor.rotation.x = -Math.PI / 2;
  return new Group().add(camera, floor);
}

const box = () => new Group().add(new Mesh(new BoxGeometry(0.4, 0.4, 0.4)));
const models = {
  instance: async (id: ModelId) => (id === 'scene/dream' ? sceneModel() : box()),
} as unknown as Models;

const dream = () =>
  Room.build(
    {
      room: 'dream',
      model: 'scene/dream',
      units: 'metres',
      entities: [
        { hotspot: 'memory:known', model: 'object/a', at: { x: -1, y: 0 }, visible: true, glow: '#ff0000' },
        { hotspot: 'memory:later', model: 'object/b', at: { x: 1, y: 0 }, visible: true },
      ],
      player: { model: 'character/protagonist', at: { x: 0, y: 0 }, visible: true },
    } as unknown as SceneView,
    models,
  );

/** The colours of the light drawn round a hotspot; none without one. */
const lights = (room: Room, hotspot: string) =>
  (room.scene.getObjectByName(`feeling_glow_${hotspot}`)?.children ?? []).map((disc) =>
    ((disc as Mesh).material as MeshBasicMaterial).color.getHexString(),
  );

describe('the 3D renderer, the light round a memory', () => {
  it('draws it as the room is built, and only for a memory with a glow', async () => {
    const room = await dream();
    expect(lights(room, 'memory:known')).toEqual(['ff0000', 'ff0000']);
    expect(lights(room, 'memory:later')).toEqual([]);
  });

  it('draws it once feelings are learned with the room in view, one light a memory', async () => {
    const room = await dream();
    room.setGlow('memory:later', '#00ff00');
    room.setGlow('memory:later', '#0000ff');
    expect(lights(room, 'memory:later')).toEqual(['0000ff', '0000ff']);
    expect(room.scene.getObjectsByProperty('name', 'feeling_glow_memory:later')).toHaveLength(1);
  });
});
