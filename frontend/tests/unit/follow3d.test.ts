import { BoxGeometry, DirectionalLight, Group, Mesh, Object3D, PerspectiveCamera, PlaneGeometry, Vector3 } from 'three';
import { describe, expect, it } from 'vitest';
import type { FloorPoint, ModelId, RoomCamera } from '../../src/domain';
import type { SceneView } from '../../src/presentation/renderer';
import type { Models } from '../../src/presentation/three3d/models';
import { CUT_MS, FOLLOW_MS, Room } from '../../src/presentation/three3d/room';
import { SCENE_HEIGHT, SCENE_WIDTH } from '../../src/presentation/theme';

// Rooms in metres and rooms bigger than one view (issue #233; scenes spec, "A room bigger than
// the view"): floor points stand where they say on the ground, whatever the camera, and a
// following camera pans after the player within its bounds, keeping cam_main's height and tilt.

function sceneModel(): Group {
  const scene = new Group();
  const camera = new PerspectiveCamera(25);
  camera.name = 'cam_main';
  camera.position.set(0, 2.5, 8);
  camera.lookAt(0, 1.2, 0);
  const floor = new Mesh(new PlaneGeometry(40, 16));
  floor.name = 'floor';
  floor.rotation.x = -Math.PI / 2;
  floor.position.z = -2;
  scene.add(camera, floor);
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

const builders: Record<string, () => Group> = { 'scene/long': sceneModel, 'character/protagonist': character, 'character/cop': character };
const models = { instance: async (id: ModelId) => builders[id]?.() ?? null } as unknown as Models;

/** A long street in metres, 30 m across, the player at `at`; the camera follows with `camera`. */
function street(at: FloorPoint, camera?: RoomCamera): Promise<Room> {
  const view: SceneView = {
    room: 'long',
    model: 'scene/long' as ModelId,
    units: 'metres',
    ...(camera && { camera }),
    walkable: [
      { x: -15, y: -3 },
      { x: 15, y: -3 },
      { x: 15, y: 0 },
      { x: -15, y: 0 },
    ],
    entities: [{ hotspot: 'cop', model: 'character/cop' as ModelId, at: { x: 12, y: -2 }, visible: true }],
    player: { model: 'character/protagonist' as ModelId, at, visible: true },
  };
  return Room.build(view, models);
}

const position = (room: Room) => room.view.getWorldPosition(new Vector3());

describe('a room in metres', () => {
  it('stands each model where its floor point says, on the ground', async () => {
    const r = await street({ x: 1, y: -1 });
    const cop = r.scene.children.find((o) => o.getObjectByName('anchor_head') && o.position.x > 5)!;
    expect(cop.position.x).toBeCloseTo(12);
    expect(cop.position.z).toBeCloseTo(-2);
    expect(cop.position.y).toBeCloseTo(0);
  });

  it('picks the floor in metres, from where the view is', async () => {
    const r = await street({ x: 0, y: -1 });
    const head = r.anchor('player', 'head')!;
    const below = r.floorAt({ x: head.x, y: SCENE_HEIGHT * 0.95 })!;
    // Under the player's head, nearer the camera than they stand.
    expect(Math.abs(below.x)).toBeLessThan(0.3);
    expect(below.y).toBeGreaterThan(-1);
  });
});

describe('a camera that follows the player', () => {
  it('stays on cam_main with the player in the middle of the frame', async () => {
    const r = await street({ x: 0.5, y: -1 }, { follow: true, bounds: { minX: -10, maxX: 10 } });
    expect(position(r).x).toBeCloseTo(0);
    r.placePlayer({ x: 0.8, y: -1 });
    r.animate(FOLLOW_MS * 10);
    expect(position(r).x).toBeCloseTo(0);
    expect(r.panned).toBe(false);
  });

  it('starts on a player far along the street, with no pan', async () => {
    const r = await street({ x: 9, y: -1 }, { follow: true, bounds: { minX: -10, maxX: 10 } });
    const head = r.anchor('player', 'head')!;
    expect(head.x).toBeGreaterThan(0);
    expect(head.x).toBeLessThan(SCENE_WIDTH);
    expect(position(r).x).toBeGreaterThan(5);
  });

  it('pans after the player as they walk, easing, and keeps its height and tilt', async () => {
    const r = await street({ x: 0, y: -1 }, { follow: true, bounds: { minX: -10, maxX: 10 } });
    const home = position(r);
    const tilt = r.view.quaternion.clone();
    r.placePlayer({ x: 6, y: -1 });
    r.animate(FOLLOW_MS / 10);
    expect(r.panned).toBe(true);
    const early = position(r).x;
    r.animate(FOLLOW_MS * 10);
    const settled = position(r).x;
    expect(early).toBeGreaterThan(0);
    expect(settled).toBeGreaterThan(early);
    expect(position(r).y).toBeCloseTo(home.y);
    expect(position(r).z).toBeCloseTo(home.z);
    expect(r.view.quaternion.angleTo(tilt)).toBeCloseTo(0);
    const head = r.anchor('player', 'head')!;
    // In the frame, at the edge of the middle 40%.
    expect(head.x).toBeGreaterThan(SCENE_WIDTH / 2);
    expect(head.x).toBeLessThan(SCENE_WIDTH * 0.75);
  });

  it('takes the key light and its shadows along with it', async () => {
    const r = await street({ x: 0, y: -1 }, { follow: true, bounds: { minX: -10, maxX: 10 } });
    const key = r.scene.children.find((o): o is DirectionalLight => o instanceof DirectionalLight)!;
    const home = key.position.clone();
    const aim = key.target.getWorldPosition(new Vector3());
    r.placePlayer({ x: 14, y: -1 });
    r.animate(FOLLOW_MS * 20);
    const moved = position(r).x;
    expect(moved).toBeGreaterThan(5);
    // The light keeps its direction, moved along with the view, so its shadow map covers what it sees.
    expect(key.position.x - home.x).toBeCloseTo(moved);
    expect(key.position.y).toBeCloseTo(home.y);
    expect(key.target.getWorldPosition(new Vector3()).x - aim.x).toBeCloseTo(moved);
  });

  it('stops at its bounds', async () => {
    const r = await street({ x: 0, y: -1 }, { follow: true, bounds: { minX: -2, maxX: 3 } });
    r.placePlayer({ x: 14, y: -1 });
    r.animate(FOLLOW_MS * 20);
    expect(position(r).x).toBeCloseTo(3);
    r.placePlayer({ x: -14, y: -1 });
    r.animate(FOLLOW_MS * 20);
    expect(position(r).x).toBeCloseTo(-2);
  });

  it("follows within the floor's width when the room gives no bounds", async () => {
    const r = await street({ x: 0, y: -1 }, { follow: true });
    r.placePlayer({ x: 14.9, y: -1 });
    r.animate(FOLLOW_MS * 20);
    expect(position(r).x).toBeGreaterThan(5);
    expect(position(r).x).toBeLessThanOrEqual(15);
  });

  it('frames a conversation from wherever it is, and comes back to the player', async () => {
    const r = await street({ x: 11, y: -1 }, { follow: true, bounds: { minX: -10, maxX: 10 } });
    r.setCloseUp('cop');
    r.animate(CUT_MS);
    const cop = r.anchor('cop', 'head')!;
    expect(cop.x).toBeGreaterThan(0);
    expect(cop.x).toBeLessThan(SCENE_WIDTH);
    r.setCloseUp(null);
    r.animate(CUT_MS);
    expect(position(r).x).toBeGreaterThan(5);
  });

  it('does not follow in a room in scene pixels', async () => {
    const view: SceneView = {
      room: 'long',
      model: 'scene/long' as ModelId,
      units: 'scene',
      camera: { follow: true },
      entities: [],
      player: { model: 'character/protagonist' as ModelId, at: { x: 1200, y: 600 }, visible: true },
    };
    const r = await Room.build(view, models);
    r.animate(FOLLOW_MS * 10);
    expect(position(r).x).toBeCloseTo(0);
  });
});
