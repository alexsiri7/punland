import { BoxGeometry, Group, Mesh, PerspectiveCamera, PlaneGeometry, Vector3 } from 'three';
import { describe, expect, it } from 'vitest';
import type { ModelId } from '../../src/domain';
import type { SceneView } from '../../src/presentation/renderer';
import type { Models } from '../../src/presentation/three3d/models';
import { CUT_MS, Room } from '../../src/presentation/three3d/room';

// scenes spec, "Pulling the camera back": a `pullBack` eases the camera from where it is to one of
// the scene's own cameras, `cam_<name>`, holds it there, and a `zoomOut` takes it back to the room's view.

/** A stage in metres, cam_main close in front of it and cam_wide far back and high over a stadium. */
function sceneModel(): Group {
  const scene = new Group();
  const main = new PerspectiveCamera(25);
  main.name = 'cam_main';
  main.position.set(0, 2.5, 8);
  main.lookAt(0, 1, 0);
  const wide = new PerspectiveCamera(40);
  wide.name = 'cam_wide';
  wide.position.set(0, 60, 160);
  wide.lookAt(0, 0, 40);
  const floor = new Mesh(new PlaneGeometry(10, 4));
  floor.name = 'floor';
  floor.rotation.x = -Math.PI / 2;
  floor.position.z = -2;
  scene.add(main, wide, floor);
  return scene;
}

const models = {
  instance: async (id: ModelId) => {
    if (id === 'scene/bowl') return sceneModel();
    if (id === 'character/protagonist') return new Group().add(new Mesh(new BoxGeometry(0.4, 1, 0.3)));
    return null;
  },
} as unknown as Models;

function bowl(): Promise<Room> {
  const view: SceneView = {
    room: 'bowl',
    model: 'scene/bowl' as ModelId,
    units: 'metres',
    walkable: [
      { x: -4, y: -3 },
      { x: 4, y: -3 },
      { x: 4, y: 0 },
      { x: -4, y: 0 },
    ],
    entities: [],
    player: { model: 'character/protagonist' as ModelId, at: { x: 0, y: -2 }, visible: true },
  };
  return Room.build(view, models);
}

describe('pulling the camera back', () => {
  it('eases from the room view to the scene camera it names, holds there, and zooms back out', async () => {
    const r = await bowl();
    r.animate(CUT_MS);
    const room = r.camera.getWorldPosition(new Vector3());
    const wide = new Vector3(0, 60, 160);
    r.setPullBack('wide', 8000);
    expect(r.pulledBack).toBe(0);
    expect(r.view.position.distanceTo(room)).toBeLessThan(1e-6);
    // Slow at first, then on its way, eased: a crane out, never a cut.
    r.animate(800);
    const early = r.view.position.distanceTo(room) / wide.distanceTo(room);
    expect(early).toBeGreaterThan(0);
    expect(early).toBeLessThan(0.05);
    r.animate(3200);
    expect(r.view.position.distanceTo(room) / wide.distanceTo(room)).toBeCloseTo(0.5, 6);
    r.animate(4000);
    expect(r.pulledBack).toBe(1);
    expect(r.view.position.distanceTo(wide)).toBeLessThan(1e-6);
    expect(r.view.fov).toBeCloseTo(40, 6);
    // Held there.
    r.animate(5000);
    expect(r.view.position.distanceTo(wide)).toBeLessThan(1e-6);
    r.setZoom(null);
    expect(r.pulledBack).toBeNull();
    r.animate(CUT_MS);
    expect(r.view.position.distanceTo(room)).toBeLessThan(1e-6);
  });

  it('keeps the view where the scene has no such camera', async () => {
    const r = await bowl();
    r.animate(CUT_MS);
    const before = r.view.position.clone();
    r.setPullBack('aerial', 8000);
    expect(r.pulledBack).toBeNull();
    r.animate(4000);
    expect(r.view.position.distanceTo(before)).toBeLessThan(1e-6);
  });
});
