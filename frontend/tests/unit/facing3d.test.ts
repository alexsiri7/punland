import { BoxGeometry, Group, Mesh, Object3D, PerspectiveCamera, PlaneGeometry } from 'three';
import { describe, expect, it } from 'vitest';
import type { ModelId } from '../../src/domain';
import type { SceneView } from '../../src/presentation/renderer';
import type { Models } from '../../src/presentation/three3d/models';
import { Room } from '../../src/presentation/three3d/room';

// The player faces what he came to deal with (a `turned` event): walked up to the map stand from
// its far side, he picks the map up facing the stand, not the way he walked.

function sceneModel(): Group {
  const scene = new Group();
  const camera = new PerspectiveCamera(30);
  camera.name = 'cam_main';
  camera.position.set(0, 1.5, 8);
  camera.lookAt(0, 0.8, 0);
  const floor = new Mesh(new PlaneGeometry(20, 20));
  floor.name = 'floor';
  floor.rotation.x = -Math.PI / 2;
  // A map stand, part of the scene, 1 m to the right of where the player ends up (x = 0).
  const stand = new Mesh(new BoxGeometry(0.4, 1.2, 0.3));
  stand.name = 'hit_map-stand';
  stand.position.set(1, 0.6, 0);
  scene.add(camera, floor, stand);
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
      room: 'station',
      model: 'scene/station',
      units: 'metres',
      entities: [
        { hotspot: 'map-stand', node: 'map-stand', visible: true },
        { hotspot: 'cop', model: 'character/cop', at: { x: -2, y: 0 }, visible: true },
      ],
      player: { model: 'character/protagonist', at: { x: 3, y: 0 }, visible: true },
    } as unknown as SceneView,
    fakeModels({ 'scene/station': sceneModel, 'character/protagonist': character, 'character/cop': character }),
  );
}

const playerOf = (r: Room) => r.scene.children.filter((o) => o.getObjectByName('anchor_head'))[0]!;

describe('the 3D renderer, the player facing what he deals with', () => {
  it('turns the player to a part of the scene he walked past, to pick it up', async () => {
    const r = await room();
    // Walking right to left, from x = 3 to x = 0: he faces left (-x), away from the stand.
    r.placePlayer({ x: 0, y: 0 });
    expect(playerOf(r).rotation.y).toBeCloseTo(-Math.PI / 2, 2);
    r.face('player', 'map-stand');
    // The stand is to his right (+x).
    expect(playerOf(r).rotation.y).toBeCloseTo(Math.PI / 2, 2);
  });

  it('turns the player to a placed character, and leaves him be for a hotspot the room has not', async () => {
    const r = await room();
    r.placePlayer({ x: 0, y: 0 });
    r.face('player', 'map-stand');
    r.face('player', 'cop');
    expect(playerOf(r).rotation.y).toBeCloseTo(-Math.PI / 2, 2);
    r.face('player', 'nowhere');
    expect(playerOf(r).rotation.y).toBeCloseTo(-Math.PI / 2, 2);
  });
});

// Scenes spec, "Characters face a point" (#452): a character placed with `faces` looks at that
// point while idle, turns to the player when dealt with, and back after.

const copOf = (r: Room) => r.scene.children.filter((o) => o.getObjectByName('anchor_head'))[1]!;

function watching(faces?: { x: number; y: number }): Promise<Room> {
  return Room.build(
    {
      room: 'station',
      model: 'scene/station',
      units: 'metres',
      entities: [{ hotspot: 'cop', model: 'character/cop', at: { x: -2, y: 0 }, visible: true, ...(faces && { faces }) }],
      // The player stands 2 m in front of the cop (+z, toward the camera).
      player: { model: 'character/protagonist', at: { x: -2, y: 2 }, visible: true },
    } as unknown as SceneView,
    fakeModels({ 'scene/station': sceneModel, 'character/protagonist': character, 'character/cop': character }),
  );
}

describe('the 3D renderer, a character facing a point', () => {
  it('stands a character with `faces` turned to the point, and one without it to the camera', async () => {
    // The stage is 2 m to the cop's right (+x).
    expect(copOf(await watching({ x: 0, y: 0 })).rotation.y).toBeCloseTo(Math.PI / 2, 2);
    expect(copOf(await watching()).rotation.y).toBeCloseTo(0, 5);
  });

  it('turns it to the player to be dealt with, and back to the point once it stands idle again', async () => {
    const r = await watching({ x: 0, y: 0 });
    r.face('cop', 'player');
    expect(copOf(r).rotation.y).toBeCloseTo(0, 2);
    r.play('cop', 'idle');
    expect(copOf(r).rotation.y).toBeCloseTo(Math.PI / 2, 2);
  });

  it('keeps it turned to the player through a close-up, idle or not, and turns it back after', async () => {
    const r = await watching({ x: 0, y: 0 });
    r.setCloseUp('cop');
    expect(copOf(r).rotation.y).toBeCloseTo(0, 2);
    r.play('cop', 'idle');
    expect(copOf(r).rotation.y).toBeCloseTo(0, 2);
    r.setCloseUp(null);
    expect(copOf(r).rotation.y).toBeCloseTo(Math.PI / 2, 2);
  });

  it('turns it to a new point or the camera (a `face` effect), and lets it be with null (after a `move`)', async () => {
    const r = await watching({ x: 0, y: 0 });
    r.setFacing('cop', { x: -4, y: 0 });
    expect(copOf(r).rotation.y).toBeCloseTo(-Math.PI / 2, 2);
    r.setFacing('cop', 'camera');
    expect(copOf(r).rotation.y).toBeCloseTo(0, 5);
    r.setFacing('cop', { x: 0, y: 0 });
    r.setFacing('cop', null);
    r.face('cop', 'player');
    r.play('cop', 'idle');
    expect(copOf(r).rotation.y).toBeCloseTo(0, 2);
  });
});
