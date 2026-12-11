import { BoxGeometry, Group, Mesh, Object3D, PerspectiveCamera, PlaneGeometry, Vector3 } from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { describe, expect, it } from 'vitest';
import type { Registry } from '../../src/assets/registry';
import type { ModelId } from '../../src/domain';
import type { SceneView } from '../../src/presentation/renderer';
import type { Models } from '../../src/presentation/three3d/models';
import { Three3dRenderer } from '../../src/presentation/three3d/renderer';
import { HOLD_DROP, holdingHand, isFrontHeld, Room } from '../../src/presentation/three3d/room';
import { modelFiles } from './support/files';

// Carrying something on the rounds (scenes spec, "Stops on the rounds"): a stop that puts a prop
// away, or holds another, wins over an earlier hold whose model is still loading.

/** A renderer drawing a room that records what each holder is given, with model loads the test resolves. */
function rendererWithLoads() {
  const renderer = new Three3dRenderer({} as unknown as Registry);
  const held = new Map<string, ModelId | null>();
  const loads = new Map<ModelId, (object: Object3D) => void>();
  const internals = renderer as unknown as { room: unknown; models: unknown };
  internals.room = { hold: (who: string, _object: Object3D | null, model: ModelId | null) => held.set(who, model) };
  internals.models = { instance: (id: ModelId) => new Promise<Object3D>((resolve) => loads.set(id, resolve)) };
  const load = async (id: ModelId) => {
    loads.get(id)!(new Object3D());
    await Promise.resolve();
  };
  return { renderer, held, load };
}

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
  scene.add(camera, floor);
  return scene;
}

/** A character rig with chest (`anchor_back`) and right forearm (`anchor_hand_r`, rotated down like real GLB rigs). */
function riggedCharacter(): Group {
  const body = new Group();
  body.add(new Mesh(new BoxGeometry(0.4, 1.4, 0.3)));
  const head = new Object3D();
  head.name = 'anchor_head';
  head.position.y = 1.4;
  const chest = new Object3D();
  chest.name = 'chest';
  chest.position.y = 0.9;
  const back = new Object3D();
  back.name = 'anchor_back';
  back.position.z = -0.18;
  chest.add(back);
  const forearmR = new Object3D();
  forearmR.name = 'forearm_r';
  forearmR.position.set(-0.28, 0.72, 0.08);
  // Real Blender arm bones point downward (~180° around X); held props must stay upright in the holder's frame.
  forearmR.rotation.x = Math.PI;
  const handR = new Object3D();
  handR.name = 'anchor_hand_r';
  handR.position.set(0, 0.06, 0);
  forearmR.add(handR);
  body.add(head, chest, forearmR);
  return body;
}

function propWithGrip(gripY: number): Group {
  const object = new Group();
  object.add(new Mesh(new BoxGeometry(0.14, 0.24, 0.04)));
  const grip = new Object3D();
  grip.name = 'anchor_grip';
  grip.position.set(0, gripY, 0);
  object.add(grip);
  return object;
}

describe('the 3D renderer, holding', () => {
  it('A put-away while the held model is still loading: the model, once loaded, is not put in their hands', async () => {
    const { renderer, held, load } = rendererWithLoads();
    renderer.hold('waitress', 'object/plate' as ModelId);
    renderer.hold('waitress', null);
    await load('object/plate' as ModelId);
    expect(held.get('waitress')).toBeNull();
  });

  it('Two holds, the earlier model loading last: the later one stays in their hands', async () => {
    const { renderer, held, load } = rendererWithLoads();
    renderer.hold('waitress', 'object/plate' as ModelId);
    renderer.hold('waitress', 'object/tray' as ModelId);
    await load('object/tray' as ModelId);
    await load('object/plate' as ModelId);
    expect(held.get('waitress')).toBe('object/tray');
  });

  it("A hold for one holder does not drop another's loading model", async () => {
    const { renderer, held, load } = rendererWithLoads();
    renderer.hold('waitress', 'object/plate' as ModelId);
    renderer.hold('cook', null);
    await load('object/plate' as ModelId);
    expect(held.get('waitress')).toBe('object/plate');
  });

  it('aligns handheld prop anchor_grip cleanly to anchor_hand_r, keeps it upright, and rides the hand bone', async () => {
    const builders: Record<string, () => Group> = {
      'scene/test': sceneModel,
      'character/protagonist': riggedCharacter,
    };
    const models = { instance: async (id: ModelId) => builders[id]?.() ?? null } as unknown as Models;
    const view: SceneView = {
      room: 'test',
      model: 'scene/test' as ModelId,
      units: 'metres',
      entities: [],
      player: { model: 'character/protagonist' as ModelId, at: { x: 0.5, y: -1 }, visible: true },
    };
    const room = await Room.build(view, models);
    const player = room.scene.children.find((o) => o.getObjectByName('anchor_hand_r'))!;
    const hand = player.getObjectByName('anchor_hand_r')!;
    const forearm = player.getObjectByName('forearm_r')!;

    const flyer = propWithGrip(0.125);
    room.hold('player', flyer, 'object/flyer');
    room.scene.updateMatrixWorld(true);

    const expectedHand = hand.getWorldPosition(new Vector3());
    const actualGrip = flyer.getObjectByName('anchor_grip')!.getWorldPosition(new Vector3());
    expect(actualGrip.x).toBeCloseTo(expectedHand.x, 4);
    expect(actualGrip.y).toBeCloseTo(expectedHand.y, 4);
    expect(actualGrip.z).toBeCloseTo(expectedHand.z, 4);

    // Upright in holder frame (+Y stays +Y even though forearm_r is rotated 180° around X).
    const up = new Vector3(0, 1, 0).transformDirection(flyer.matrixWorld);
    expect(up.y).toBeCloseTo(1, 4);

    // Rides the right-hand bone when the arm moves.
    expect(flyer.parent).toBe(forearm);
    forearm.position.y += 0.35;
    room.scene.updateMatrixWorld(true);
    expect(flyer.getObjectByName('anchor_grip')!.getWorldPosition(new Vector3()).y).toBeCloseTo(
      hand.getWorldPosition(new Vector3()).y,
      4,
    );

    // Two-handed guitars still align across the front of the chest (HOLD_DROP below anchor_back).
    const guitar = propWithGrip(0.22);
    room.hold('player', guitar, 'object/guitar');
    room.scene.updateMatrixWorld(true);
    const guitarGrip = guitar.getObjectByName('anchor_grip')!.getWorldPosition(new Vector3());
    expect(guitarGrip.x).toBeCloseTo(player.position.x, 4);
    expect(guitarGrip.y).toBeCloseTo(0.9 - HOLD_DROP, 4);
    expect(guitarGrip.z).toBeCloseTo(player.position.z + 0.18, 4);
    expect(flyer.parent).toBeNull();

    // Putting away removes the prop cleanly.
    room.hold('player', null, null);
    expect(guitar.parent).toBeNull();
  });

  it('carries content-only props in both hands when they declare anchor_grip_front or two_handed', async () => {
    const builders: Record<string, () => Group> = {
      'scene/test': sceneModel,
      'character/protagonist': riggedCharacter,
    };
    const models = { instance: async (id: ModelId) => builders[id]?.() ?? null } as unknown as Models;
    const view: SceneView = {
      room: 'test',
      model: 'scene/test' as ModelId,
      units: 'metres',
      entities: [],
      player: { model: 'character/protagonist' as ModelId, at: { x: 0.5, y: -1 }, visible: true },
    };
    const room = await Room.build(view, models);
    const player = room.scene.children.find((o) => o.getObjectByName('anchor_hand_r'))!;
    const chest = player.getObjectByName('chest')!;
    const forearm = player.getObjectByName('forearm_r')!;

    // 1. A content-only prop with `anchor_grip_front` (model name not in FRONT_HELD).
    const crate = new Group();
    crate.add(new Mesh(new BoxGeometry(0.3, 0.2, 0.3)));
    const frontGrip = new Object3D();
    frontGrip.name = 'anchor_grip_front';
    frontGrip.position.set(0, -0.15, -0.12);
    crate.add(frontGrip);

    expect(isFrontHeld(crate, 'object/crate-of-records')).toBe(true);
    room.hold('player', crate, 'object/crate-of-records');
    room.scene.updateMatrixWorld(true);
    expect(crate.parent).toBe(chest);
    const frontGripWorld = frontGrip.getWorldPosition(new Vector3());
    expect(frontGripWorld.x).toBeCloseTo(player.position.x, 4);
    expect(frontGripWorld.y).toBeCloseTo(0.9 - HOLD_DROP, 4);
    expect(frontGripWorld.z).toBeCloseTo(player.position.z + 0.18, 4);

    // 2. A content-only prop with `two_handed` custom property (glTF extras) on `anchor_grip`.
    const box = propWithGrip(0.1);
    box.getObjectByName('anchor_grip')!.userData = { two_handed: true };
    expect(isFrontHeld(box, 'object/amp-box')).toBe(true);
    room.hold('player', box, 'object/amp-box');
    room.scene.updateMatrixWorld(true);
    expect(box.parent).toBe(chest);

    // 3. A content-only prop with `two_handed` custom property on its mesh/root node.
    const tub = propWithGrip(0.1);
    tub.children[0]!.userData = { two_handed: true };
    expect(isFrontHeld(tub, 'object/wash-tub')).toBe(true);
    room.hold('player', tub, 'object/wash-tub');
    room.scene.updateMatrixWorld(true);
    expect(tub.parent).toBe(chest);

    // 4. Without either declaration (and not a legacy instrument), it stays in the right hand.
    const cup = propWithGrip(0.08);
    expect(isFrontHeld(cup, 'object/tin-cup')).toBe(false);
    room.hold('player', cup, 'object/tin-cup');
    room.scene.updateMatrixWorld(true);
    expect(cup.parent).toBe(forearm);
  });

  it('holds the exported glass-tray and tray models in front with both hands via anchor_grip_front', async () => {
    const loader = new GLTFLoader();
    const loadGlb = async (path: string) => {
      const gltf = await loader.parseAsync(modelFiles[path]!.slice().buffer, '');
      gltf.scene.animations = gltf.animations;
      return gltf.scene;
    };
    const protagonist = await loadGlb('models/characters/protagonist.glb');
    const builders: Record<string, () => Object3D> = {
      'scene/test': sceneModel,
      'character/protagonist': () => protagonist,
    };
    const models = { instance: async (id: ModelId) => builders[id]?.() ?? null } as unknown as Models;
    const view: SceneView = {
      room: 'test',
      model: 'scene/test' as ModelId,
      units: 'metres',
      entities: [],
      player: { model: 'character/protagonist' as ModelId, at: { x: 0, y: -1 }, visible: true },
    };
    const room = await Room.build(view, models);
    const chest = protagonist.getObjectByName('chest')!;

    for (const name of ['glass-tray', 'tray'] as const) {
      const prop = await loadGlb(`models/objects/${name}.glb`);
      expect(prop.getObjectByName('anchor_grip_front')).not.toBeNull();
      // Detected purely from the glb without relying on a hardcoded model name.
      expect(isFrontHeld(prop, 'object/unknown-prop')).toBe(true);
      room.hold('player', prop, `object/${name}`);
      room.scene.updateMatrixWorld(true);
      expect(prop.parent).toBe(chest);
    }
  });
});

describe('the hand a character holds a prop in', () => {
  function hands(busy: boolean): { holder: Group; right: Object3D; left: Object3D } {
    const holder = new Group();
    const right = new Object3D();
    right.name = 'anchor_hand_r';
    if (busy) right.userData = { busy: true };
    const left = new Object3D();
    left.name = 'anchor_hand_l';
    holder.add(right, left);
    return { holder, right, left };
  }

  it('is the right hand', () => {
    const { holder, right } = hands(false);
    expect(holdingHand(holder)).toBe(right);
  });

  it('is the left hand when the right says it is busy (the Song Master and his baton)', () => {
    const { holder, left } = hands(true);
    expect(holdingHand(holder)).toBe(left);
  });

  it('stays the right hand on a rig with no left hand', () => {
    const { holder, right, left } = hands(true);
    holder.remove(left);
    expect(holdingHand(holder)).toBe(right);
  });
});
