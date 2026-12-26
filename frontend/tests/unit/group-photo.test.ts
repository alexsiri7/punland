import { BoxGeometry, Group, Mesh, PerspectiveCamera, PlaneGeometry, Vector3 } from 'three';
import { describe, expect, it } from 'vitest';
import type { ModelId } from '../../src/domain';
import type { SceneEntity, SceneView } from '../../src/presentation/renderer';
import type { Models } from '../../src/presentation/three3d/models';
import { Room } from '../../src/presentation/three3d/room';

// scenes spec, "A photo taken in a cutscene": the camera of a `snap`'s photo holds everyone in the
// room, and no more of the room than it needs.

const models = {
  instance: async (id: ModelId) => {
    if (id !== 'scene/studio') return new Group().add(new Mesh(new BoxGeometry(0.4, 1, 0.3).translate(0, 0.5, 0)));
    const scene = new Group();
    const main = new PerspectiveCamera(25);
    main.name = 'cam_main';
    main.position.set(0, 1.5, 8);
    main.lookAt(0, 1, 0);
    const floor = new Mesh(new PlaneGeometry(10, 4));
    floor.name = 'floor';
    floor.rotation.x = -Math.PI / 2;
    scene.add(main, floor);
    return scene;
  },
} as unknown as Models;

const at = (hotspot: string, model: string, x: number, visible = true): SceneEntity => ({
  hotspot,
  model: model as ModelId,
  at: { x, y: 0 },
  visible,
});

function studio(entities: SceneEntity[], visible = true): Promise<Room> {
  const view: SceneView = {
    room: 'studio',
    model: 'scene/studio' as ModelId,
    units: 'metres',
    walkable: [{ x: -4, y: -1 }, { x: 4, y: -1 }, { x: 4, y: 1 }, { x: -4, y: 1 }],
    entities,
    player: { model: 'character/protagonist' as ModelId, at: { x: 0, y: 0 }, visible },
  };
  return Room.build(view, models);
}

describe("a group photo's camera", () => {
  it('holds the player and every character drawn, closer than the room is seen', async () => {
    const room = await studio([
      at('bob', 'character/bob', 1),
      at('away', 'character/fox', -3, false),
      at('lamp', 'object/lamp', -3),
    ]);
    const camera = room.groupCamera(4 / 3)!;
    expect(camera.fov).toBeLessThan(room.camera.fov);
    for (const x of [-0.2, 1.2])
      for (const y of [0, 1]) {
        const seen = new Vector3(x, y, 0).project(camera);
        expect(Math.abs(seen.x)).toBeLessThan(1);
        expect(Math.abs(seen.y)).toBeLessThan(1);
      }
    // Neither someone out of the scene nor a thing in it widens the shot.
    expect(new Vector3(-3, 0.5, 0).project(camera).x).toBeLessThan(-1);
  });

  it('takes none when no one is there', async () => {
    expect((await studio([], false)).groupCamera(4 / 3)).toBeNull();
  });
});
