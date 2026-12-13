import { BoxGeometry, Group, Mesh, Object3D, PerspectiveCamera, PlaneGeometry } from 'three';
import { describe, expect, it } from 'vitest';
import type { ModelId } from '../../src/domain';
import type { SceneView } from '../../src/presentation/renderer';
import type { Models } from '../../src/presentation/three3d/models';
import { CUT_MS, Room } from '../../src/presentation/three3d/room';

// The first click as a close-up ends (QA 2026-12-04, item 13): while the view cuts back to the
// room, a click where a hotspot stands in the room's own view still picks it.

function sceneModel(): Group {
  const scene = new Group();
  const camera = new PerspectiveCamera(30);
  camera.name = 'cam_main';
  camera.position.set(0, 1.5, 8);
  camera.lookAt(0, 0.8, 0);
  const floor = new Mesh(new PlaneGeometry(20, 20));
  floor.name = 'floor';
  floor.rotation.x = -Math.PI / 2;
  // A narrow way out, far to the left, away from the close-up's line of sight.
  const door = new Mesh(new BoxGeometry(0.5, 2, 0.1));
  door.name = 'hit_door';
  door.position.set(-2.6, 1, -1);
  scene.add(camera, floor, door);
  return scene;
}

function character(): Group {
  const body = new Group();
  const mesh = new Mesh(new BoxGeometry(0.4, 1, 0.3));
  mesh.position.y = 0.5;
  const head = new Object3D();
  head.name = 'anchor_head';
  head.position.y = 1;
  body.add(mesh, head);
  return body;
}

const fakeModels = (models: Record<string, () => Group>) =>
  ({ instance: async (id: ModelId) => models[id]?.() ?? null }) as unknown as Models;

function room(): Promise<Room> {
  return Room.build(
    {
      room: 'street',
      model: 'scene/street',
      units: 'scene',
      entities: [
        { hotspot: 'door', node: 'door', visible: true },
        { hotspot: 'cop', model: 'character/cop', at: { x: 900, y: 560 }, visible: true },
      ],
      player: { model: 'character/protagonist', at: { x: 600, y: 560 }, visible: true },
    } as SceneView,
    fakeModels({ 'scene/street': sceneModel, 'character/protagonist': character, 'character/cop': character }),
  );
}

describe('the 3D renderer, the cut back from a close-up', () => {
  // A close-up is cut to and from, not moved into (owner 2026-12-13).
  it('cuts straight back: the room is where it stands still on the first frame after the close-up', async () => {
    const r = await room();
    const settled = r.hotspotBounds('door')!;
    const door = { x: settled.x + settled.width / 2, y: settled.y + settled.height / 2 };
    expect(r.hotspotNear(door, 0)).toBe('door');
    r.setCloseUp('cop');
    r.animate(16);
    expect(r.hotspotNear(door, 0)).not.toBe('door');
    r.setCloseUp(null);
    r.animate(16);
    expect(r.hotspotNear(door, 0)).toBe('door');
    expect(r.settledHotspotNear(door, 0)).toBe(null);
  });

  it('reports panned on the frame of each cut, then false', async () => {
    const r = await room();
    r.animate(16);
    expect(r.panned).toBe(false);
    // The cut into the close-up moves the view, so DOM hotspot buttons must be re-laid out.
    r.setCloseUp('cop');
    r.animate(16);
    expect(r.panned).toBe(true);
    r.animate(CUT_MS);
    r.animate(16);
    expect(r.panned).toBe(false);
    r.setCloseUp(null);
    r.animate(16);
    expect(r.panned).toBe(true);
    r.animate(16);
    expect(r.panned).toBe(false);
  });
});
