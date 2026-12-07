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
  it('picks a hotspot where the room will stand still, when what is drawn there now is none', async () => {
    const r = await room();
    const settled = r.hotspotBounds('door')!;
    const door = { x: settled.x + settled.width / 2, y: settled.y + settled.height / 2 };
    expect(r.hotspotNear(door, 0)).toBe('door');
    r.setCloseUp('cop');
    r.animate(CUT_MS);
    r.setCloseUp(null);
    r.animate(CUT_MS / 4);
    // Still cutting back: the door isn't drawn where it will be yet.
    const now = r.hotspotBounds('door');
    expect(now === null || Math.abs(now.x - settled.x) > settled.width).toBe(true);
    expect(r.hotspotNear(door, 0)).toBe(null);
    expect(r.settledHotspotNear(door, 0)).toBe('door');
    // Once the view is back, there is nothing to settle.
    r.animate(CUT_MS);
    expect(r.settledHotspotNear(door, 0)).toBe(null);
  });

  it('reports panned while cutting into and back from a close-up, then false once settled', async () => {
    const r = await room();
    r.animate(16);
    expect(r.panned).toBe(false);
    // Cutting into the close-up moves the view, so DOM hotspot buttons must be re-laid out.
    r.setCloseUp('cop');
    r.animate(CUT_MS / 4);
    expect(r.panned).toBe(true);
    r.animate(CUT_MS);
    // Cutting back to the room's view moves it again until the cut completes.
    r.setCloseUp(null);
    r.animate(CUT_MS / 4);
    expect(r.panned).toBe(true);
    // On the frame the cut settles, panned is still true so buttons snap to their final spots.
    r.animate(CUT_MS);
    expect(r.panned).toBe(true);
    // On the next frame at rest, panned is false again.
    r.animate(16);
    expect(r.panned).toBe(false);
  });
});
