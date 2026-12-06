import {
  AnimationClip,
  BoxGeometry,
  Group,
  Mesh,
  MeshToonMaterial,
  NumberKeyframeTrack,
  Object3D,
  PerspectiveCamera,
  PlaneGeometry,
  SphereGeometry,
} from 'three';
import { describe, expect, it } from 'vitest';
import type { ModelId } from '../../src/domain';
import type { SceneView } from '../../src/presentation/renderer';
import { Actor } from '../../src/presentation/three3d/actor';
import { addFace, BLINK_MORPH, setBlink, showFace } from '../../src/presentation/three3d/face';
import type { Models } from '../../src/presentation/three3d/models';
import { BLINK_MS, Room, WALK_RING_MS } from '../../src/presentation/three3d/room';

function toonMesh(name: string, mat: MeshToonMaterial): Mesh {
  const m = new Mesh(new BoxGeometry(0.4, 0.8, 0.3), mat);
  m.name = name;
  return m;
}

function makeScene(): Group {
  const scene = new Group();
  const camera = new PerspectiveCamera(30);
  camera.name = 'cam_main';
  camera.position.set(0, 1.5, 8);
  camera.lookAt(0, 0.8, 0);
  const floor = new Mesh(new PlaneGeometry(20, 20), new MeshToonMaterial({ color: 0x444444 }));
  floor.name = 'floor';
  floor.rotation.x = -Math.PI / 2;
  const poster = toonMesh('hit_poster', new MeshToonMaterial({ color: 0x885533 }));
  poster.position.set(1.5, 1.2, -2);
  scene.add(camera, floor, poster);
  return scene;
}

function makeCharacter(sharedMat: MeshToonMaterial): Group {
  const body = new Group();
  const torso = toonMesh('torso', sharedMat);
  torso.position.y = 0.5;
  const eyes = new Mesh(new SphereGeometry(0.08, 8, 6), new MeshToonMaterial({ color: 0xffffff }));
  eyes.material.name = 'eyes';
  // Left + right eye halves across x = 0 so addFace detects both eyes.
  const leftEye = new Mesh(new BoxGeometry(0.05, 0.05, 0.02), eyes.material);
  leftEye.geometry.translate(-0.08, 1.1, 0.14);
  const rightEye = new Mesh(new BoxGeometry(0.05, 0.05, 0.02), eyes.material);
  rightEye.geometry.translate(0.08, 1.1, 0.14);
  // Single combined eyes mesh spanning -x and +x like glTF exports.
  const eyesGeo = new BoxGeometry(0.22, 0.06, 0.02);
  eyesGeo.translate(0, 1.1, 0.14);
  const eyesMesh = new Mesh(eyesGeo, eyes.material);
  const head = new Object3D();
  head.name = 'anchor_head';
  head.position.y = 1.2;
  body.add(torso, eyesMesh, head);
  addFace(body);
  return body;
}

async function buildTestRoom(): Promise<{ room: Room; sharedMat: MeshToonMaterial }> {
  const sharedMat = new MeshToonMaterial({ color: 0x336699 });
  const fakeModels = {
    instance: async (id: ModelId) => {
      if (id === 'scene/test') return makeScene();
      if (id.startsWith('character/')) return makeCharacter(sharedMat);
      return null;
    },
  } as unknown as Models;
  const room = await Room.build(
    {
      room: 'test',
      model: 'scene/test',
      units: 'metres',
      entities: [
        { hotspot: 'poster', node: 'poster', visible: true },
        { hotspot: 'crow-a', model: 'character/crow', at: { x: -1.5, y: -1 }, visible: true },
        { hotspot: 'crow-b', model: 'character/crow', at: { x: 1.5, y: -1 }, visible: true },
      ],
      player: { model: 'character/protagonist', at: { x: 0, y: 0 }, visible: true },
    } as unknown as SceneView,
    fakeModels,
  );
  return { room, sharedMat };
}

describe('3D visual feedback: hover highlight, walk target ring, natural blinking, staggered idle', () => {
  it("lifts a hovered clickable prop's colours a touch, keeps its own glow, and puts them back on leave", async () => {
    const { room } = await buildTestRoom();
    const poster = room.scene.getObjectByName('hit_poster') as Mesh;
    const before = (poster.material as MeshToonMaterial).color.clone();
    (poster.material as MeshToonMaterial).emissive.setHex(0x221100);

    room.setHover('poster');
    expect(room.hovered).toBe('poster');
    const lit = poster.material as MeshToonMaterial;
    expect(lit.color.getHex()).not.toBe(before.getHex());
    // A lift, not a wash: no channel moves by more than a fifth.
    for (const c of ['r', 'g', 'b'] as const) expect(Math.abs(lit.color[c] - before[c])).toBeLessThan(0.2);
    expect(lit.emissive.getHex()).toBe(0x221100);

    room.setHover(null);
    expect(room.hovered).toBeNull();
    expect((poster.material as MeshToonMaterial).color.getHex()).toBe(before.getHex());
    expect((poster.material as MeshToonMaterial).emissive.getHex()).toBe(0x221100);
    room.dispose();
  });

  it('clones shared materials lazily on hover so sibling instances do not light up', async () => {
    const { room } = await buildTestRoom();
    const crowA = room.scene.children.find((o) => Math.abs(o.position.x + 1.5) < 0.01)!;
    const crowB = room.scene.children.find((o) => Math.abs(o.position.x - 1.5) < 0.01)!;
    const torsoA = () => crowA.getObjectByName('torso') as Mesh;
    const torsoB = () => crowB.getObjectByName('torso') as Mesh;

    const plain = (torsoB().material as MeshToonMaterial).color.getHex();
    room.setHover('crow-a');
    expect((torsoA().material as MeshToonMaterial).color.getHex()).not.toBe(plain);
    expect((torsoB().material as MeshToonMaterial).color.getHex()).toBe(plain);

    // Hiding the hovered hotspot clears the highlight cleanly.
    room.setVisible('crow-a', false);
    expect(room.hovered).toBeNull();
    expect((torsoA().material as MeshToonMaterial).color.getHex()).toBe(plain);
    room.dispose();
  });

  it('pulses a floor walk-target ring where clicked and hides it once finished', async () => {
    const { room } = await buildTestRoom();
    expect(room.walkTargetActive).toBe(false);

    room.showWalkTarget({ x: 2, y: -1 });
    expect(room.walkTargetActive).toBe(true);
    const ring = room.scene.getObjectByName('walk_target_ring') as Mesh;
    expect(ring).toBeDefined();
    expect(ring.visible).toBe(true);
    expect(ring.position.x).toBeCloseTo(2, 2);

    const startScale = ring.scale.x;
    room.animate(WALK_RING_MS / 2);
    expect(ring.scale.x).toBeGreaterThan(startScale);
    expect(room.walkTargetActive).toBe(true);

    room.animate(WALK_RING_MS);
    expect(room.walkTargetActive).toBe(false);
    expect(ring.visible).toBe(false);
    room.dispose();
  });

  it('adds a blink morph alongside surprised, blinks naturally while neutral, and pauses when surprised', async () => {
    const { room } = await buildTestRoom();
    const crowA = room.scene.children.find((o) => Math.abs(o.position.x + 1.5) < 0.01)!;
    const eyes = crowA.children.find(
      (c): c is Mesh => c instanceof Mesh && (c.material as { name?: string }).name === 'eyes',
    )!;
    expect(eyes.morphTargetDictionary?.[BLINK_MORPH]).toBe(1);
    expect(eyes.morphTargetDictionary?.surprised).toBe(0);

    // Direct setBlink works without disturbing surprised.
    showFace(crowA, 'surprised', 0.8);
    setBlink(crowA, 0.5);
    expect(eyes.morphTargetInfluences![0]).toBeCloseTo(0.8, 3);
    expect(eyes.morphTargetInfluences![1]).toBeCloseTo(0.5, 3);
    showFace(crowA, 'neutral', 0);
    setBlink(crowA, 0);

    // Advancing time triggers at least one natural blink within 6 seconds.
    let peakBlink = 0;
    for (let t = 0; t < 6000; t += BLINK_MS / 4) {
      room.animate(BLINK_MS / 4);
      peakBlink = Math.max(peakBlink, eyes.morphTargetInfluences![1]!);
    }
    expect(peakBlink).toBeGreaterThan(0.5);

    // While surprised, blinking is suppressed cleanly to 0.
    room.setExpression('crow-a', 'surprised');
    room.animate(300);
    for (let t = 0; t < 6000; t += 100) {
      room.animate(100);
      expect(eyes.morphTargetInfluences![1]).toBe(0);
    }
    room.dispose();
  });

  it('staggers Actor idle phase when given a phase offset', () => {
    const makeRig = () => {
      const obj = new Group();
      const bone = new Object3D();
      bone.name = 'chest';
      obj.add(bone);
      obj.animations = [new AnimationClip('idle', 2, [new NumberKeyframeTrack('chest.rotation[x]', [0, 1, 2], [0, 1, 0])])];
      return { obj, bone };
    };
    const a = makeRig();
    const b = makeRig();
    new Actor(a.obj, undefined, 0);
    new Actor(b.obj, undefined, 1);
    expect(a.bone.rotation.x).toBeCloseTo(0, 3);
    expect(b.bone.rotation.x).toBeCloseTo(1, 3);
  });
});
