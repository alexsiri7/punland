import { BoxGeometry, Group, Mesh, Object3D, PerspectiveCamera, PlaneGeometry, Vector3 } from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { describe, expect, it } from 'vitest';
import type { ModelId } from '../../src/domain';
import type { SceneView } from '../../src/presentation/renderer';
import type { Models } from '../../src/presentation/three3d/models';
import { Room } from '../../src/presentation/three3d/room';
import { modelFiles } from './support/files';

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

/** The way `of` faces once it has had time to turn (#493: characters turn over a few frames). */
function settled(r: Room, of: (r: Room) => Object3D): number {
  r.animate(1000);
  return of(r).rotation.y;
}

describe('the 3D renderer, the player facing what he deals with', () => {
  it('turns the player to a part of the scene he walked past, to pick it up', async () => {
    const r = await room();
    // Walking right to left, from x = 3 to x = 0: he faces left (-x), away from the stand.
    r.placePlayer({ x: 0, y: 0 });
    expect(settled(r, playerOf)).toBeCloseTo(-Math.PI / 2, 2);
    r.face('player', 'map-stand');
    // The stand is to his right (+x).
    expect(settled(r, playerOf)).toBeCloseTo(Math.PI / 2, 2);
  });

  it('turns the player to a placed character, and leaves him be for a hotspot the room has not', async () => {
    const r = await room();
    r.placePlayer({ x: 0, y: 0 });
    r.face('player', 'map-stand');
    r.face('player', 'cop');
    expect(settled(r, playerOf)).toBeCloseTo(-Math.PI / 2, 2);
    r.face('player', 'nowhere');
    expect(settled(r, playerOf)).toBeCloseTo(-Math.PI / 2, 2);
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
    expect(settled(r, copOf)).toBeCloseTo(0, 2);
    r.play('cop', 'idle');
    expect(settled(r, copOf)).toBeCloseTo(Math.PI / 2, 2);
  });

  it('keeps it turned to the player through a close-up, idle or not, and turns it back after', async () => {
    const r = await watching({ x: 0, y: 0 });
    r.setCloseUp('cop');
    expect(settled(r, copOf)).toBeCloseTo(0, 2);
    r.play('cop', 'idle');
    expect(settled(r, copOf)).toBeCloseTo(0, 2);
    r.setCloseUp(null);
    expect(settled(r, copOf)).toBeCloseTo(Math.PI / 2, 2);
  });

  it('turns it to a new point or the camera (a `face` effect), and lets it be with null (after a `move`)', async () => {
    const r = await watching({ x: 0, y: 0 });
    r.setFacing('cop', { x: -4, y: 0 });
    expect(settled(r, copOf)).toBeCloseTo(-Math.PI / 2, 2);
    r.setFacing('cop', 'camera');
    expect(settled(r, copOf)).toBeCloseTo(0, 5);
    r.setFacing('cop', { x: 0, y: 0 });
    r.setFacing('cop', null);
    r.face('cop', 'player');
    r.play('cop', 'idle');
    expect(settled(r, copOf)).toBeCloseTo(0, 2);
  });
});

// Scenes spec, "Turning" (#493): characters turn over a few frames, the shortest way round, and a
// walker setting off back the way it came turns on the spot before it walks.
describe('the 3D renderer, turning', () => {
  it('turns a reversal over at least a quarter second, never more than 40° a frame', async () => {
    const r = await room();
    r.placePlayer({ x: 0, y: 0 });
    r.animate(1000);
    expect(playerOf(r).rotation.y).toBeCloseTo(-Math.PI / 2, 2);
    // Back the way he came, a step at a time at 1.5 m/s, 60 frames a second.
    let at = 0;
    let ms = 0;
    let last = playerOf(r).rotation.y;
    let biggest = 0;
    while (Math.abs(playerOf(r).rotation.y - Math.PI / 2) > 0.02 && ms < 2000) {
      at += 1.5 / 60;
      r.placePlayer({ x: at, y: 0 });
      r.animate(1000 / 60);
      ms += 1000 / 60;
      const yaw = playerOf(r).rotation.y;
      biggest = Math.max(biggest, Math.abs(yaw - last));
      last = yaw;
    }
    expect(ms).toBeGreaterThanOrEqual(250);
    expect(ms).toBeLessThan(700);
    expect((biggest * 180) / Math.PI).toBeLessThanOrEqual(40);
  });

  it('turns on the spot before walking back the way it came, then catches up', async () => {
    const r = await room();
    r.placePlayer({ x: 0, y: 0 });
    r.animate(1000);
    r.placePlayer({ x: 0.025, y: 0 });
    expect(r.turningOnTheSpot('player')).toBe(true);
    r.animate(1000 / 60);
    expect(playerOf(r).position.x).toBeCloseTo(0, 5);
    let at = 0.025;
    for (let i = 0; i < 120; i++) {
      at = Math.min(1, at + 1.5 / 60);
      r.placePlayer({ x: at, y: 0 });
      r.animate(1000 / 60);
    }
    expect(r.turningOnTheSpot('player')).toBe(false);
    expect(playerOf(r).position.x).toBeCloseTo(1, 5);
  });

  it('walks round a bend without stopping: a turn under 100° is made on the way', async () => {
    const r = await room();
    r.placePlayer({ x: 0, y: 0 });
    r.animate(1000);
    r.placePlayer({ x: -0.02, y: -0.02 });
    expect(r.turningOnTheSpot('player')).toBe(false);
    expect(playerOf(r).position.x).toBeCloseTo(-0.02, 5);
  });

  // Scenes spec, "Turning", scenario "Turning to what he deals with".
  it('Turning to what he deals with: turns round to it over a few frames, not in one', async () => {
    const r = await room();
    r.placePlayer({ x: 0, y: 0 });
    r.animate(1000);
    r.face('player', 'map-stand');
    r.animate(1000 / 60);
    const yaw = playerOf(r).rotation.y;
    expect(yaw).toBeGreaterThan(-Math.PI / 2);
    expect(yaw).toBeLessThan(Math.PI / 2 - 0.5);
    r.animate(1000);
    expect(playerOf(r).rotation.y).toBeCloseTo(Math.PI / 2, 2);
  });

  it('turns the shortest way round', async () => {
    const { turnToward } = await import('../../src/presentation/three3d/room');
    // From just short of a half turn one way to just past it: a few degrees, not a whole turn.
    expect(Math.abs(turnToward(3.1, -3.1, 1000 / 60) - 3.1)).toBeLessThan(0.1);
    expect(turnToward(3.1, -3.1, 1000)).toBe(-3.1);
  });
});

// Scenes spec "Sitting and poses", #496: spoken to, a seated character stays in its seat and turns
// its chest and head to the player, and turns them back once the player is done with it.
describe('the 3D renderer, a seated character turning to the player', () => {
  it('twists its chest and head, not its seat, and back again', async () => {
    const gltf = await new GLTFLoader().parseAsync(modelFiles['models/characters/edgar-caw.glb']!.slice().buffer, '');
    gltf.scene.animations = gltf.animations;
    const r = await Room.build(
      {
        room: 'pub',
        model: 'scene/station',
        units: 'metres',
        entities: [{ hotspot: 'edgar', model: 'character/edgar-caw', at: { x: -2, y: 0 }, pose: 'sit', visible: true }],
        player: { model: 'character/protagonist', at: { x: 0, y: 0 }, visible: true },
      } as unknown as SceneView,
      fakeModels({ 'scene/station': sceneModel, 'character/protagonist': character, 'character/edgar-caw': () => gltf.scene }),
    );
    r.animate(1000);
    const edgar = gltf.scene;
    const seat = edgar.rotation.y;
    const chest = edgar.getObjectByName('chest')!;
    const head = edgar.getObjectByName('head')!;
    const pose = () => [chest.quaternion.clone(), head.quaternion.clone()] as const;
    r.animate(0);
    const [chestBefore, headBefore] = pose();
    r.play('edgar', 'talk');
    r.face('edgar', 'player');
    r.animate(1000);
    r.animate(0);
    // The player is to his right (+x): he twists, his seat stays as placed.
    expect(edgar.rotation.y).toBeCloseTo(seat, 5);
    const [chestTurned, headTurned] = pose();
    expect(chestTurned.angleTo(chestBefore)).toBeGreaterThan(0.2);
    expect(headTurned.angleTo(headBefore)).toBeGreaterThan(0.3);
    r.play('edgar', 'idle');
    r.animate(2000);
    r.animate(0);
    const [chestBack] = pose();
    // Back as it sat (the sit loop breathes a little meanwhile).
    expect(chestBack.angleTo(chestBefore)).toBeLessThan(chestTurned.angleTo(chestBefore) / 3);
  });
});

// Scenes spec "A character sits down" (schema 1.76): the seated player, talked to by the guest
// beside him on the sofa, keeps facing the way the seat faces and twists his chest and head.
describe('the 3D renderer, the seated player turning to whom he talks with', () => {
  it('twists his chest and head to them, not his seat', async () => {
    const gltf = await new GLTFLoader().parseAsync(modelFiles['models/characters/protagonist.glb']!.slice().buffer, '');
    gltf.scene.animations = gltf.animations;
    const withSeat = () => {
      const scene = sceneModel();
      const seat = new Object3D();
      seat.name = 'seat_sofa';
      seat.position.set(0, 0.45, 0.3);
      scene.add(seat);
      return scene;
    };
    const r = await Room.build(
      {
        room: 'flat',
        model: 'scene/station',
        units: 'metres',
        entities: [{ hotspot: 'guest', model: 'character/cop', at: { x: 2, y: 0.3 }, visible: true }],
        player: { model: 'character/protagonist', at: { x: 0, y: 0.6 }, visible: true },
      } as unknown as SceneView,
      fakeModels({ 'scene/station': withSeat, 'character/protagonist': () => gltf.scene, 'character/cop': character }),
    );
    r.sit('player', 'sofa');
    r.animate(3000);
    r.animate(0);
    const cat = gltf.scene;
    expect(cat.rotation.y).toBeCloseTo(0, 2);
    const chest = cat.getObjectByName('chest')!;
    const before = chest.quaternion.clone();
    r.face('player', 'guest');
    r.animate(1000);
    r.animate(0);
    // The guest is to his right (+x): he twists, and still sits facing out from the seat.
    expect(cat.rotation.y).toBeCloseTo(0, 2);
    expect(chest.quaternion.angleTo(before)).toBeGreaterThan(0.2);
  });
});

describe('the 3D renderer, sitting down at the end of a walk (schema 1.76)', () => {
  const withSeat = () => {
    const scene = sceneModel();
    const seat = new Object3D();
    seat.name = 'seat_sofa';
    seat.position.set(0, 0.45, 0.3);
    scene.add(seat);
    return scene;
  };
  async function sofaRoom() {
    const cat = await new GLTFLoader().parseAsync(modelFiles['models/characters/protagonist.glb']!.slice().buffer, '');
    cat.scene.animations = cat.animations;
    const guest = await new GLTFLoader().parseAsync(modelFiles['models/characters/protagonist.glb']!.slice().buffer, '');
    guest.scene.animations = guest.animations;
    const r = await Room.build(
      {
        room: 'flat',
        model: 'scene/station',
        units: 'metres',
        entities: [{ hotspot: 'guest', model: 'character/guest', at: { x: -2, y: -1 }, visible: true }],
        player: { model: 'character/protagonist', at: { x: 2, y: 2 }, visible: true },
      } as unknown as SceneView,
      fakeModels({ 'scene/station': withSeat, 'character/protagonist': () => cat.scene, 'character/guest': () => guest.scene }),
    );
    return { r, cat: cat.scene, guest: guest.scene };
  }

  it('a guest who walks in and is told to sit faces out from the seat, not the way it walked', async () => {
    const { r, guest } = await sofaRoom();
    // In from the back of the room, walking away from the camera, sat before it is there.
    r.through('guest', 'door', 'in', [{ x: -2, y: -1 }, { x: -0.5, y: 0.6 }, { x: 0, y: 0.6 }], 300);
    r.sit('guest', 'sofa');
    for (let i = 0; i < 300; i++) r.animate(50);
    expect(guest.rotation.y).toBeCloseTo(0, 2);
    expect(guest.position.z).toBeCloseTo(0.3, 1);
  });

  // Scenes spec, "The player lies down": Husk talking to him on the office sofa turned him across it.
  it('the player lying on the sofa stays as he lies when somebody talks to him', async () => {
    const { r, cat } = await sofaRoom();
    r.sit('player', 'sofa', true);
    r.face('player', 'guest');
    r.face('guest', 'player');
    for (let i = 0; i < 40; i++) r.animate(50);
    expect(cat.rotation.y).toBeCloseTo(0, 2);
    // Up again, he turns to them.
    r.sit('player', null);
    for (let i = 0; i < 60; i++) r.animate(50);
    r.face('player', 'guest');
    for (let i = 0; i < 40; i++) r.animate(50);
    expect(Math.abs(cat.rotation.y)).toBeGreaterThan(1);
  });

  it.each([['a desktop', 1], ['a phone', 0.4]])("the player lying on the sofa stays as he lies in %s's close-up", async (_, band) => {
    const { r, cat } = await sofaRoom();
    r.sit('player', 'sofa', true);
    r.setBand(band);
    r.setCloseUp('guest');
    for (let i = 0; i < 40; i++) r.animate(50);
    expect(cat.rotation.y).toBeCloseTo(0, 2);
  });

  it('lies on the sofa, back from its edge, and gets up at the edge', async () => {
    const cat = await new GLTFLoader().parseAsync(modelFiles['models/characters/protagonist.glb']!.slice().buffer, '');
    cat.scene.animations = cat.animations;
    const withSofa = () => {
      const scene = withSeat();
      const cushion = new Mesh(new BoxGeometry(2, 0.45, 0.6));
      cushion.position.set(0, 0.225, 0);
      scene.add(cushion);
      return scene;
    };
    const r = await Room.build(
      {
        room: 'flat',
        model: 'scene/station',
        units: 'metres',
        entities: [],
        player: { model: 'character/protagonist', at: { x: 0, y: 0.6 }, visible: true },
      } as unknown as SceneView,
      fakeModels({ 'scene/station': withSofa, 'character/protagonist': () => cat.scene }),
    );
    r.sit('player', 'sofa', true);
    expect(cat.scene.position.z).toBeLessThan(0.15);
    expect(cat.scene.position.y).toBeCloseTo(0.45, 2);
    // Out over the edge before his feet come down, never down through the cushion.
    r.sit('player', null);
    let down = 0;
    for (let i = 0; i < 160; i++) {
      r.animate(25);
      if (cat.scene.position.y > 0.44) continue;
      down++;
      expect(cat.scene.position.z).toBeCloseTo(0.3, 2);
    }
    expect(down).toBeGreaterThan(100);
    expect(cat.scene.position.y).toBeCloseTo(0, 2);
  });

  it('the player who walks to the sofa from behind and sits faces out from it', async () => {
    const { r, cat } = await sofaRoom();
    r.placePlayer({ x: 0, y: 0.6 } as never);
    r.sit('player', 'sofa');
    for (let i = 0; i < 300; i++) r.animate(50);
    expect(cat.rotation.y).toBeCloseTo(0, 2);
  });
});

describe('the 3D renderer, sitting down turned far from the seat', () => {
  it('faces out from the seat, not back to front, when it sits down turned away from it', async () => {
    const cat = await new GLTFLoader().parseAsync(modelFiles['models/characters/protagonist.glb']!.slice().buffer, '');
    cat.scene.animations = cat.animations;
    const withSeat = () => {
      const scene = sceneModel();
      const seat = new Object3D();
      seat.name = 'seat_sofa';
      seat.position.set(0, 0.45, 0.3);
      scene.add(seat);
      return scene;
    };
    const r = await Room.build(
      {
        room: 'flat',
        model: 'scene/station',
        units: 'metres',
        entities: [],
        player: { model: 'character/protagonist', at: { x: 0, y: 0.6 }, visible: true },
      } as unknown as SceneView,
      fakeModels({ 'scene/station': withSeat, 'character/protagonist': () => cat.scene }),
    );
    // Walked up from the front, it faces the wall when it is told to sit (more than a quarter turn).
    cat.scene.rotation.y = 2.2;
    r.sit('player', 'sofa');
    for (let i = 0; i < 100; i++) r.animate(50);
    const at = (name: string) => cat.scene.getObjectByName(name)!.getWorldPosition(new Vector3());
    // Its left (+x seen from the camera) is on its left, and its knees come out towards the room.
    expect(at('thigh_l').x).toBeGreaterThan(at('hips').x);
    expect(at('shin_l').z).toBeGreaterThan(at('hips').z);
  });
});
