import { BoxGeometry, Group, InstancedMesh, Matrix4, Mesh, MeshToonMaterial, PerspectiveCamera, PlaneGeometry, Vector3 } from 'three';
import { describe, expect, it } from 'vitest';
import { type ModelId, SMOKE_CLEAR_MS } from '../../src/domain';
import type { SceneView } from '../../src/presentation/renderer';
import type { Models } from '../../src/presentation/three3d/models';
import { Room } from '../../src/presentation/three3d/room';

function scene(): Group {
  const camera = new PerspectiveCamera(30);
  camera.name = 'cam_main';
  camera.position.set(0, 1.5, 8);
  const floor = new Mesh(new PlaneGeometry(16, 12), new MeshToonMaterial());
  floor.name = 'floor';
  floor.rotation.x = -Math.PI / 2;
  const mural = new Mesh(new BoxGeometry(1.4, 1.6, 0.02), new MeshToonMaterial());
  mural.name = 'hit_mural';
  mural.position.set(1, 1.6, -2);
  return new Group().add(camera, floor, mural);
}

const build = () =>
  Room.build(
    {
      room: 'alley',
      model: 'scene/alley' as ModelId,
      units: 'metres',
      entities: [{ hotspot: 'mural', node: 'mural', visible: true }],
      player: { model: 'character/protagonist' as ModelId, at: { x: -1, y: -1 }, visible: false },
    } as SceneView,
    { instance: async (id: ModelId) => (id.startsWith('scene/') ? scene() : null) } as unknown as Models,
  );

/** The cloud's discs as drawn: where each is, and how wide. */
function discs(room: Room): { at: Vector3; radius: number }[] {
  const mesh = room.smokeCloud!.group.children[0] as InstancedMesh;
  const matrix = new Matrix4();
  return Array.from({ length: mesh.count }, (_, i) => {
    mesh.getMatrixAt(i, matrix);
    return { at: new Vector3().setFromMatrixPosition(matrix), radius: matrix.getMaxScaleOnAxis() };
  });
}

// Scenes spec, "A cloud of smoke".
describe('a cloud of smoke in the 3D room', () => {
  // Scenario: Something changes in the smoke
  it('hides all of the hotspot within its time, then clears by itself', async () => {
    const room = await build();
    room.smoke(['mural'], 1000);
    expect(discs(room).every((d) => d.radius < 0.01)).toBe(true);
    room.animate(1000);
    const cloud = discs(room);
    for (let x = 0.3; x <= 1.7; x += 0.1) {
      for (let y = 0.8; y <= 2.4; y += 0.1) {
        // Within the flat sides of a fourteen-sided puff, which stands in front of the mural.
        const hidden = cloud.some((d) => d.at.z > -1.99 && Math.hypot(d.at.x - x, d.at.y - y) < d.radius * Math.cos(Math.PI / 14));
        expect(hidden, `${x.toFixed(1)}, ${y.toFixed(1)}`).toBe(true);
      }
    }
    room.animate(SMOKE_CLEAR_MS / 2);
    expect(room.smokeCloud).not.toBeNull();
    room.animate(SMOKE_CLEAR_MS / 2);
    expect(room.smokeCloud).toBeNull();
  });

  it('is over at once when the wait is skipped, and none comes up over what is not there', async () => {
    const room = await build();
    room.smoke(['mural'], 1000);
    room.hurry();
    expect(room.smokeCloud).toBeNull();
    room.smoke(['nobody'], 1000);
    expect(room.smokeCloud).toBeNull();
  });
});
