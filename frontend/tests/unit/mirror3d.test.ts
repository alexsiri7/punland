import { BoxGeometry, Group, Mesh, MeshToonMaterial, Object3D, PerspectiveCamera, PlaneGeometry, Raycaster, Vector3 } from 'three';
import { describe, expect, it } from 'vitest';
import type { ModelId } from '../../src/domain';
import type { SceneView } from '../../src/presentation/renderer';
import type { Models } from '../../src/presentation/three3d/models';
import { CUT_MS, PROXY, Room } from '../../src/presentation/three3d/room';

// The mirror in the bathroom (scenes spec, "Zooming the camera", "In the mirror"): a scene's
// `mirror_<name>` glass draws a real reflection, and a zoom on it while the player is drawn is
// filmed over their shoulder, the player and their reflection both in the frame. And the asset
// contract's pick-only proxies (`proxy_<name>`): picked, never drawn.

/** A 1.5 m character facing +z, with a head anchor. */
function cat(): Group {
  const body = new Group();
  const torso = new Mesh(new BoxGeometry(0.4, 1.2, 0.3), new MeshToonMaterial());
  torso.position.y = 0.6;
  const head = new Mesh(new BoxGeometry(0.3, 0.3, 0.3), new MeshToonMaterial());
  head.position.y = 1.35;
  const anchor = new Object3D();
  anchor.name = 'anchor_head';
  anchor.position.y = 1.55;
  body.add(torso, head, anchor);
  return body;
}

/** A bathroom in metres: a floor, a back wall with a mirror on it 3.5 m back, a railing with a proxy, cam_main 8 m in front. */
function bathroom(): Group {
  const scene = new Group();
  const camera = new PerspectiveCamera(30);
  camera.name = 'cam_main';
  camera.position.set(0, 2.5, 8);
  camera.lookAt(0, 1.2, -3.5);
  const floor = new Mesh(new PlaneGeometry(12, 8));
  floor.name = 'floor';
  floor.rotation.x = -Math.PI / 2;
  floor.position.z = -1;
  const wall = new Mesh(new PlaneGeometry(12, 4), new MeshToonMaterial());
  wall.position.set(0, 2, -3.6);
  const hit = new Group();
  hit.name = 'hit_mirror';
  const frame = new Mesh(new BoxGeometry(1.4, 1.8, 0.1), new MeshToonMaterial());
  frame.position.set(0, 1.85, -3.55);
  // The glass, as Blender exports it: its vertices in the scene's own space, the node unmoved.
  const glass = new Mesh(new PlaneGeometry(1.2, 1.5).translate(0, 1.85, -3.49), new MeshToonMaterial());
  glass.name = 'mirror_glass';
  hit.add(frame, glass);
  const railing = new Group();
  railing.name = 'hit_railing';
  const proxy = new Mesh(new BoxGeometry(1, 0.8, 0.5), new MeshToonMaterial());
  proxy.name = `${PROXY}railing`;
  proxy.position.set(3, 0.4, -2);
  railing.add(proxy);
  scene.add(camera, floor, wall, hit, railing);
  return scene;
}

const fakeModels = (models: Record<string, () => Group>) =>
  ({ instance: async (id: ModelId) => models[id]?.() ?? null }) as unknown as Models;

/** The room, with the cat at the mirror, his back to the room. */
async function room(): Promise<Room> {
  const r = await Room.build(
    {
      room: 'bathroom',
      model: 'scene/bathroom',
      units: 'metres',
      walkable: [],
      entities: [
        { hotspot: 'mirror', node: 'mirror', visible: true },
        { hotspot: 'railing', node: 'railing', visible: true },
      ],
      player: { model: 'character/protagonist', at: { x: 0.1, y: -1.8 }, visible: true },
    } as unknown as SceneView,
    fakeModels({ 'scene/bathroom': bathroom, 'character/protagonist': cat }),
  );
  r.placePlayer({ x: 0.1, y: -2.0 });
  return r;
}

const internals = (r: Room) => r as unknown as { scene: Group; view: PerspectiveCamera; player: Group };

/** Where a point is in the view's frame: x and y from -1 to 1 inside it. */
function inView(view: PerspectiveCamera, at: Vector3): Vector3 {
  view.updateMatrixWorld(true);
  return at.clone().project(view);
}

describe('the 3D renderer, mirrors', () => {
  it("A mirror: draws a reflection in a scene's mirror glass, the glass's own mesh hidden", async () => {
    const r = await room();
    const scene = internals(r).scene;
    const glass = scene.getObjectByName('mirror_glass')!;
    const reflection = scene.getObjectByName('mirror_glass-reflection')!;
    expect(glass.visible).toBe(false);
    expect(reflection).toBeDefined();
    // The size and place of the glass, facing the room.
    const centre = reflection.getWorldPosition(new Vector3());
    expect(centre.x).toBeCloseTo(0, 3);
    expect(centre.y).toBeCloseTo(1.85, 3);
    expect(centre.z).toBeCloseTo(-3.49, 3);
    expect(new Vector3(0, 0, 1).transformDirection(reflection.matrixWorld).z).toBeCloseTo(1, 3);
    // Picking and the zoom still go by the hotspot's own node.
    expect(r.hotspotBounds('mirror')).not.toBeNull();
    r.dispose();
  });

  it('In the mirror: films a zoom on the mirror over the cat’s shoulder: the cat and his reflection both in frame, apart', async () => {
    const r = await room();
    r.setZoom('mirror');
    r.animate(CUT_MS + 10);
    const { view, player } = internals(r);
    const head = player.getObjectByName('anchor_head')!.getWorldPosition(new Vector3()).add(new Vector3(0, -0.2, 0));
    const reflected = head.clone().setZ(2 * -3.49 - head.z);
    const own = inView(view, head);
    const image = inView(view, reflected);
    for (const p of [own, image]) {
      expect(Math.abs(p.x)).toBeLessThan(1);
      expect(Math.abs(p.y)).toBeLessThan(1);
      expect(p.z).toBeLessThan(1);
    }
    // Side by side, not one behind the other.
    expect(Math.abs(own.x - image.x)).toBeGreaterThan(0.3);
    // The way to his face in the glass is clear: it meets the glass, not the cat.
    const eye = view.getWorldPosition(new Vector3());
    const ray = new Raycaster(eye, reflected.clone().sub(eye).normalize());
    const scene = internals(r).scene;
    const first = ray.intersectObjects([player, scene.getObjectByName('mirror_glass-reflection')!], true)[0];
    expect(first?.object.name).toBe('mirror_glass-reflection');
    r.setZoom(null);
  });

  it('A pick-only proxy: picked, and never drawn', async () => {
    const r = await room();
    const proxy = internals(r).scene.getObjectByName(`${PROXY}railing`)!;
    expect(proxy.visible).toBe(false);
    const bounds = r.hotspotBounds('railing')!;
    expect(r.hotspotAt({ x: bounds.x + bounds.width / 2, y: bounds.y + bounds.height / 2 })).toBe('railing');
  });
});
