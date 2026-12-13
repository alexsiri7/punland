import { Box3, BoxGeometry, Group, Mesh, Object3D, PerspectiveCamera, PlaneGeometry, Vector3 } from 'three';
import { describe, expect, it } from 'vitest';
import type { FloorPoint, ModelId } from '../../src/domain';
import type { SceneView } from '../../src/presentation/renderer';
import type { Models } from '../../src/presentation/three3d/models';
import { CUT_MS, HOLD_DROP, Room } from '../../src/presentation/three3d/room';

// A show on a stage in 3D (scenes spec, "Raised floors" and "Holding things"): a character stands
// on a scene's raised floor, holds a guitar in front of them by its anchor_grip, with the one they
// carry on their back hidden meanwhile, and keeps facing the crowd under a zoom.

/** A room in metres with a stage 0.4 m high at the back, x -1..1, z -3..-2: a `floor_stage`. */
function sceneModel(): Group {
  const scene = new Group();
  const camera = new PerspectiveCamera(25);
  camera.name = 'cam_main';
  camera.position.set(0, 2.5, 8);
  camera.lookAt(0, 1, 0);
  const floor = new Mesh(new PlaneGeometry(10, 4));
  floor.name = 'floor';
  floor.rotation.x = -Math.PI / 2;
  floor.position.z = -2;
  const stage = new Mesh(new PlaneGeometry(2, 1));
  stage.name = 'floor_stage';
  stage.rotation.x = -Math.PI / 2;
  stage.position.set(0, 0.4, -2.5);
  scene.add(camera, floor, stage);
  return scene;
}

/** A character with a chest bone carrying `anchor_back` 0.2 m behind it, and a guitar on its back. */
function character(): Group {
  const body = new Group();
  const mesh = new Mesh(new BoxGeometry(0.4, 1, 0.3));
  mesh.position.y = 0.5;
  const head = new Object3D();
  head.name = 'anchor_head';
  head.position.y = 1;
  const chest = new Object3D();
  chest.name = 'chest';
  chest.position.y = 0.8;
  const back = new Object3D();
  back.name = 'anchor_back';
  back.position.z = -0.2;
  chest.add(back);
  // A glTF node of several materials loads as a group of meshes named after it.
  const carried = new Group();
  carried.name = 'carried_guitar';
  const carriedPart = new Mesh(new BoxGeometry(0.3, 0.6, 0.1));
  carriedPart.name = 'carried_guitar_1';
  carried.add(carriedPart);
  const broken = new Mesh(new BoxGeometry(0.3, 0.5, 0.1));
  broken.name = 'carried_broken-guitar';
  const disguise = new Group();
  disguise.name = 'worn_cap-and-glasses';
  const disguisePart = new Mesh(new BoxGeometry(0.2, 0.1, 0.2));
  disguisePart.name = 'worn_cap-and-glasses_1';
  disguise.add(disguisePart);
  body.add(mesh, head, chest, carried, broken, disguise);
  return body;
}

/** A guitar whose grip is 0.2 m up its body, turned so its neck leans 60 degrees to the holder's left. */
function guitar(): Group {
  const object = new Group();
  object.add(new Mesh(new BoxGeometry(0.3, 0.8, 0.08)));
  const grip = new Object3D();
  grip.name = 'anchor_grip';
  grip.position.y = 0.2;
  grip.rotation.z = Math.PI / 3;
  object.add(grip);
  return object;
}

const builders: Record<string, () => Group> = { 'scene/pen': sceneModel, 'character/protagonist': character, 'character/rival': character };
const models = { instance: async (id: ModelId) => builders[id]?.() ?? null } as unknown as Models;

function pen(
  at: FloorPoint,
  rival: FloorPoint = { x: 2, y: -1 },
  carries?: readonly string[],
  wears?: readonly string[],
): Promise<Room> {
  const view: SceneView = {
    room: 'pen',
    model: 'scene/pen' as ModelId,
    units: 'metres',
    walkable: [
      { x: -4, y: -3 },
      { x: 4, y: -3 },
      { x: 4, y: 0 },
      { x: -4, y: 0 },
    ],
    entities: [{ hotspot: 'rival', model: 'character/rival' as ModelId, at: rival, visible: true }],
    player: { model: 'character/protagonist' as ModelId, at, visible: true, ...(carries && { carries }), ...(wears && { wears }) },
  };
  return Room.build(view, models);
}

const playerOf = (room: Room) => room.scene.children.find((o) => o.getObjectByName('anchor_head') && o.position.x < 1)!;

describe('a show on a stage, in 3D', () => {
  it('stands someone over a raised floor on it, and off it on the floor', async () => {
    const r = await pen({ x: 0, y: -2.5 });
    expect(playerOf(r).position.y).toBeCloseTo(0.4);
    r.placePlayer({ x: 0, y: -1 });
    expect(playerOf(r).position.y).toBeCloseTo(0);
  });

  it('picks the raised floor where it is drawn, in metres', async () => {
    const r = await pen({ x: 0, y: -1 });
    const top = new Vector3(0.5, 0.4, -2.5).project(r.view);
    const at = r.floorAt({ x: ((top.x + 1) / 2) * 1280, y: ((1 - top.y) / 2) * 640 })!;
    expect(at.x).toBeCloseTo(0.5, 1);
    expect(at.y).toBeCloseTo(-2.5, 1);
  });

  it("holds a guitar in front by its grip, hides the one on the holder's back, and puts it back", async () => {
    const r = await pen({ x: 0, y: -1 });
    const player = playerOf(r);
    const held = guitar();
    r.hold('player', held, 'object/guitar');
    const grip = held.getObjectByName('anchor_grip')!.getWorldPosition(new Vector3());
    // In front of the chest, as far as anchor_back is behind it, HOLD_DROP lower.
    expect(grip.x).toBeCloseTo(player.position.x);
    expect(grip.y).toBeCloseTo(0.8 - HOLD_DROP);
    expect(grip.z).toBeCloseTo(player.position.z + 0.2);
    // The guitar's neck (its +Y) leans up to the holder's left (+X), 30 degrees over level.
    const neck = new Vector3(0, 1, 0).transformDirection(held.matrixWorld);
    expect(neck.x).toBeCloseTo(Math.cos(Math.PI / 6));
    expect(neck.y).toBeCloseTo(Math.sin(Math.PI / 6));
    expect(player.getObjectByName('carried_guitar')!.visible).toBe(false);
    // It rides the holder: walking carries it along.
    r.placePlayer({ x: 1, y: -1 });
    expect(held.getWorldPosition(new Vector3()).x).toBeGreaterThan(0.5);
    r.hold('player', null, null);
    expect(held.parent).toBeNull();
    expect(player.getObjectByName('carried_guitar')!.visible).toBe(true);
  });

  it("draws on the player's back the guitar they carry: the mended one after mending, held and put away", async () => {
    const mended = (r: Room) => playerOf(r).getObjectByName('carried_guitar')!.visible;
    const broken = (r: Room) => playerOf(r).getObjectByName('carried_broken-guitar')!.visible;
    const r = await pen({ x: 0, y: -1 }, undefined, ['broken-guitar']);
    expect([broken(r), mended(r)]).toEqual([true, false]);
    // Mending it: the broken guitar is taken and the guitar given.
    r.setCarried(['guitar']);
    expect([broken(r), mended(r)]).toEqual([false, true]);
    // The guitar's parts, named after its node by the glTF loader, are drawn with it.
    expect(playerOf(r).getObjectByName('carried_guitar_1')!.visible).toBe(true);
    // Held on the stage, then put away: back on his back, still mended.
    r.hold('player', guitar(), 'object/guitar');
    expect([broken(r), mended(r)]).toEqual([false, false]);
    r.setCarried(['guitar', 'flyer']);
    expect(mended(r)).toBe(false);
    r.hold('player', null, null);
    expect([broken(r), mended(r)]).toEqual([false, true]);
    // The next room is drawn with what he carries.
    const next = await pen({ x: 0, y: -1 }, undefined, ['guitar']);
    expect([broken(next), mended(next)]).toEqual([false, true]);
  });

  it('zooms in on the player on the stage, centred and larger, as on a character, and back out', async () => {
    const r = await pen({ x: -0.3, y: -2.5 });
    /** The player's box on screen, in normalised device coordinates: its centre across and its height. */
    const onScreen = () => {
      const box = new Box3().setFromObject(playerOf(r));
      const corners = [box.min, box.max].flatMap((a) => [box.min, box.max].map((b) => new Vector3(a.x, b.y, a.z).project(r.view)));
      const ys = corners.map((c) => c.y);
      const xs = corners.map((c) => c.x);
      return { x: (Math.min(...xs) + Math.max(...xs)) / 2, height: Math.max(...ys) - Math.min(...ys) };
    };
    r.animate(CUT_MS);
    const before = onScreen();
    r.setZoom('player');
    r.animate(CUT_MS);
    expect(r.zoomed).toBe(true);
    const near = onScreen();
    expect(near.height).toBeGreaterThan(before.height * 1.5);
    expect(Math.abs(near.x)).toBeLessThan(0.2);
    r.setZoom(null);
    expect(r.zoomed).toBe(false);
    // Not while the player is out of the scene.
    r.setVisible('player', false);
    r.setZoom('player');
    expect(r.zoomed).toBe(false);
  });

  it('keeps a character facing the crowd when a close-up comes under a zoom', async () => {
    const r = await pen({ x: 2, y: -0.5 }, { x: 0, y: -2.5 });
    const rival = r.scene.children.find((o) => o.getObjectByName('anchor_head') && Math.abs(o.position.x) < 0.5)!;
    rival.rotation.y = 0;
    r.setZoom('rival');
    r.setCloseUp('rival');
    r.animate(CUT_MS);
    expect(rival.rotation.y).toBe(0);
  });

  it('turns a performer to the crowd as the zoom comes in on them, whichever way they last walked', async () => {
    const r = await pen({ x: 0, y: -2.5 });
    const player = playerOf(r);
    // Their back to the crowd, as after walking up onto the stage.
    player.rotation.y = Math.PI;
    r.setZoom('player');
    r.animate(1000); // they turn round over a few frames (#493)
    const camera = r.scene.getObjectByName('cam_main')?.position ?? new Vector3(0, 2.5, 8);
    const toward = camera.clone().sub(player.position).setY(0).normalize();
    const ahead = new Vector3(Math.sin(player.rotation.y), 0, Math.cos(player.rotation.y));
    expect(ahead.dot(toward)).toBeGreaterThan(0.99);
  });

  it("draws the player's worn_<item> nodes only while the item is worn (#483)", async () => {
    const worn = (r: Room) => playerOf(r).getObjectByName('worn_cap-and-glasses')!.visible;
    const r = await pen({ x: 0, y: -1 }, undefined, ['cap-and-glasses']);
    // Carried is not worn: a view that wears nothing draws none.
    expect(worn(r)).toBe(false);
    r.setWorn(['cap-and-glasses']);
    expect(worn(r)).toBe(true);
    // Its parts, named after it by the glTF loader, are drawn with it.
    expect(playerOf(r).getObjectByName('worn_cap-and-glasses_1')!.visible).toBe(true);
    r.setWorn([]);
    expect(worn(r)).toBe(false);
    // The next room is drawn with what he wears.
    const next = await pen({ x: 0, y: -1 }, undefined, ['cap-and-glasses'], ['cap-and-glasses']);
    expect(worn(next)).toBe(true);
    // An item with no node draws nothing, and breaks nothing.
    expect(() => next.setWorn(['hat'])).not.toThrow();
    expect(worn(next)).toBe(false);
  });
});

/** A stepladder, a placed object whose top step is a raised floor 0.6 m up, 0.4 m across. */
function stepladder(): Group {
  const ladder = new Group();
  ladder.add(new Mesh(new BoxGeometry(0.4, 0.6, 0.4)));
  const top = new Mesh(new PlaneGeometry(0.4, 0.4));
  top.name = 'floor_top';
  top.rotation.x = -Math.PI / 2;
  top.position.y = 0.6;
  ladder.add(top);
  return ladder;
}

describe('a placed object to stand on, in 3D', () => {
  const ladderModels = { instance: async (id: ModelId) => (id === 'object/stepladder' ? stepladder() : (builders[id]?.() ?? null)) } as unknown as Models;
  const shop = (ladderShown: boolean, on: FloorPoint) =>
    Room.build(
      {
        room: 'pen',
        model: 'scene/pen' as ModelId,
        units: 'metres',
        walkable: [
          { x: -4, y: -3 },
          { x: 4, y: -3 },
          { x: 4, y: 0 },
          { x: -4, y: 0 },
        ],
        // The character before the ladder in the room's order: placed on it all the same.
        entities: [
          { hotspot: 'rival', model: 'character/rival' as ModelId, at: on, visible: true },
          { hotspot: 'ladder', model: 'object/stepladder' as ModelId, at: { x: 3, y: -1 }, visible: ladderShown },
        ],
        player: { model: 'character/protagonist' as ModelId, at: { x: -2, y: -1 }, visible: true },
      },
      ladderModels,
    );
  const rivalOf = (r: Room) => r.scene.children.find((o) => o.getObjectByName('anchor_head') && o.position.x > 2)!;

  it("stands a character over a placed object's floor_<name> on it, and off it beside it", async () => {
    expect(rivalOf(await shop(true, { x: 3, y: -1 })).position.y).toBeCloseTo(0.6);
    expect(rivalOf(await shop(true, { x: 3.6, y: -1 })).position.y).toBeCloseTo(0);
  });

  it('stands no one on an object that is not drawn', async () => {
    expect(rivalOf(await shop(false, { x: 3, y: -1 })).position.y).toBeCloseTo(0);
  });
});
