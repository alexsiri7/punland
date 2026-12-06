import {
  AnimationClip,
  Box3,
  BoxGeometry,
  Group,
  Mesh,
  MeshBasicMaterial,
  MeshToonMaterial,
  NumberKeyframeTrack,
  Object3D,
  PerspectiveCamera,
  PlaneGeometry,
  SphereGeometry,
  Vector3,
} from 'three';
import { describe, expect, it } from 'vitest';
import type { ModelId } from '../../src/domain';
import type { SceneView } from '../../src/presentation/renderer';
import { Actor } from '../../src/presentation/three3d/actor';
import { addFace, BLINK_MORPH, setBlink, showFace } from '../../src/presentation/three3d/face';
import type { Models } from '../../src/presentation/three3d/models';
import { BLINK_MS, GAZE_MAX_YAW, Room, RUN_RING_MS, WALK_RING_MS } from '../../src/presentation/three3d/room';

function toonMesh(name: string, mat: MeshToonMaterial): Mesh {
  const m = new Mesh(new BoxGeometry(0.4, 0.8, 0.3), mat);
  m.name = name;
  return m;
}

function makeScene(sharedBulbMat: MeshBasicMaterial): Group {
  const scene = new Group();
  const camera = new PerspectiveCamera(30);
  camera.name = 'cam_main';
  camera.position.set(0, 1.5, 8);
  camera.lookAt(0, 0.8, 0);
  const floor = new Mesh(new PlaneGeometry(20, 20), new MeshToonMaterial({ color: 0x444444 }));
  floor.name = 'floor';
  floor.rotation.x = -Math.PI / 2;
  const poster = toonMesh('hit_poster', new MeshToonMaterial({ color: 0x885533 }));
  poster.position.set(1.5, 1.2, 2);
  // Off-origin `hit_stories` carousel (local origin at 0,0,0, mesh baked at x=2.4, z=-3.0 like Blender exports).
  const storiesGeo = new BoxGeometry(0.6, 1.8, 0.6);
  storiesGeo.translate(2.4, 0.9, -3.0);
  const stories = new Mesh(storiesGeo, new MeshToonMaterial({ color: 0xccaa66 }));
  stories.name = 'hit_stories';
  const bulb = new Mesh(new SphereGeometry(0.08, 8, 6), sharedBulbMat);
  bulb.name = 'lamp_bulb';
  bulb.position.set(0, 2.5, -1);
  scene.add(camera, floor, poster, stories, bulb);
  return scene;
}

function makeCharacter(sharedMat: MeshToonMaterial): Group {
  const body = new Group();
  const torso = toonMesh('torso', sharedMat);
  torso.position.y = 0.5;
  const eyesMat = new MeshToonMaterial({ color: 0xffffff });
  eyesMat.name = 'eyes';
  // Single combined eyes mesh spanning -x and +x like glTF exports.
  const eyesGeo = new BoxGeometry(0.22, 0.06, 0.02);
  eyesGeo.translate(0, 1.1, 0.14);
  const eyesMesh = new Mesh(eyesGeo, eyesMat);
  const headBone = new Object3D();
  headBone.name = 'head';
  headBone.position.set(0, 1.15, 0);
  const headAnchor = new Object3D();
  headAnchor.name = 'anchor_head';
  headAnchor.position.y = 1.2;
  body.add(torso, eyesMesh, headBone, headAnchor);
  addFace(body);
  return body;
}

async function buildTestRoom(): Promise<{
  room: Room;
  sharedMat: MeshToonMaterial;
  sharedBulbMat: MeshBasicMaterial;
}> {
  const sharedMat = new MeshToonMaterial({ color: 0x336699 });
  const sharedBulbMat = new MeshBasicMaterial({ color: 0xffe3a0 });
  sharedBulbMat.name = 'bulb';
  const fakeModels = {
    instance: async (id: ModelId) => {
      if (id === 'scene/test') return makeScene(sharedBulbMat);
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
        { hotspot: 'stories', node: 'stories', visible: true },
        { hotspot: 'crow-a', model: 'character/crow', at: { x: -1.5, y: 1.8 }, visible: true },
        { hotspot: 'crow-b', model: 'character/crow', at: { x: 1.5, y: 1.8 }, visible: true },
      ],
      player: { model: 'character/protagonist', at: { x: 0, y: 0 }, visible: true },
    } as unknown as SceneView,
    fakeModels,
  );
  return { room, sharedMat, sharedBulbMat };
}

describe('3D visual feedback: hover highlight, gaze tracking, ambient life, walk ring, blinking, staggered idle', () => {
  it("lifts a hovered clickable prop's colours a touch, breathes gently, keeps its own glow, and puts them back on leave", async () => {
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

    // Advancing time breathes the lift, still a lift.
    const initial = lit.color.getHex();
    room.animate(350);
    expect(lit.color.getHex()).not.toBe(initial);
    for (const c of ['r', 'g', 'b'] as const) expect(lit.color[c]).toBeGreaterThanOrEqual(before[c]);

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

  it('turns the protagonist head bone smoothly toward hovered hotspots and returns to neutral on leave or close-up', async () => {
    const { room } = await buildTestRoom();
    // Player stands at (0,0,0) facing +Z; crow-b is at (+1.5, 0, +1.8) (+X) and crow-a is at (-1.5, 0, +1.8) (-X).
    room.setHover('crow-b');
    for (let i = 0; i < 20; i++) room.animate(40);
    const rightYaw = room.playerGaze.yaw;
    expect(rightYaw).toBeGreaterThan(0.2);
    expect(rightYaw).toBeLessThanOrEqual(GAZE_MAX_YAW + 1e-6);

    // Switching hover to the left character turns the head the opposite way without runaway accumulation.
    room.setHover('crow-a');
    for (let i = 0; i < 30; i++) room.animate(40);
    const leftYaw = room.playerGaze.yaw;
    expect(leftYaw).toBeLessThan(-0.2);
    expect(leftYaw).toBeGreaterThanOrEqual(-GAZE_MAX_YAW - 1e-6);

    // Entering a close-up eases gaze back to neutral even if hover wasn't cleared manually.
    room.setCloseUp('crow-a');
    for (let i = 0; i < 40; i++) room.animate(40);
    expect(Math.abs(room.playerGaze.yaw)).toBeLessThan(0.01);

    // Leaving close-up and clearing hover stays neutral.
    room.setCloseUp(null);
    room.setHover(null);
    for (let i = 0; i < 20; i++) room.animate(40);
    expect(room.playerGaze.yaw).toBe(0);
    expect(room.playerGaze.pitch).toBe(0);
    room.dispose();
  });

  it('clones active glow materials per room and gives them a subtle warm shimmer without mutating templates', async () => {
    const { room, sharedBulbMat } = await buildTestRoom();
    const templateHex = sharedBulbMat.color.getHex();
    const bulb = room.scene.getObjectByName('lamp_bulb') as Mesh;
    const roomBulbMat = bulb.material as MeshBasicMaterial;
    expect(roomBulbMat).not.toBe(sharedBulbMat);

    const samples = new Set<number>();
    for (let i = 0; i < 12; i++) {
      room.animate(200);
      samples.add(Math.round(roomBulbMat.color.r * 10000));
    }
    expect(samples.size).toBeGreaterThan(2);
    // Template color stays untouched.
    expect(sharedBulbMat.color.getHex()).toBe(templateHex);
    room.dispose();
  });

  it('spins the off-origin hit_stories carousel cleanly in place and slows down while hovered', async () => {
    const { room } = await buildTestRoom();
    const stories = room.scene.getObjectByName('hit_stories') as Mesh;
    stories.updateMatrixWorld(true);
    const startCenter = new Box3().setFromObject(stories).getCenter(new Vector3());

    room.animate(1000);
    stories.updateMatrixWorld(true);
    const afterCenter = new Box3().setFromObject(stories).getCenter(new Vector3());
    // Pivots in place around its base rather than orbiting world (0,0,0).
    expect(afterCenter.distanceTo(startCenter)).toBeLessThan(0.05);
    const freeStep = Math.abs(stories.rotation.y);
    expect(freeStep).toBeGreaterThan(0.3);

    // Hovering slows the carousel so it is easy to read and click.
    const beforeHover = stories.rotation.y;
    room.setHover('stories');
    room.animate(1000);
    const hoverStep = Math.abs(stories.rotation.y - beforeHover);
    expect(hoverStep).toBeGreaterThan(0.05);
    expect(hoverStep).toBeLessThan(freeStep * 0.5);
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

    // Running renders a crisp concentric double-ring pulse and hides both rings when done.
    room.showWalkTarget({ x: -1, y: 1 }, true);
    expect(room.walkTargetActive).toBe(true);
    const outer = room.scene.getObjectByName('walk_target_ring_outer') as Mesh;
    expect(outer).toBeDefined();
    expect(ring.visible).toBe(true);
    expect(outer.visible).toBe(true);
    expect(outer.scale.x).toBeGreaterThan(ring.scale.x);

    const outerStart = outer.scale.x;
    room.animate(RUN_RING_MS / 2);
    expect(outer.scale.x).toBeGreaterThan(outerStart);
    expect(room.walkTargetActive).toBe(true);

    room.animate(RUN_RING_MS);
    expect(room.walkTargetActive).toBe(false);
    expect(ring.visible).toBe(false);
    expect(outer.visible).toBe(false);

    // Subsequent normal walk keeps the outer run ring hidden.
    room.showWalkTarget({ x: 0, y: 0 }, false);
    expect(ring.visible).toBe(true);
    expect(outer.visible).toBe(false);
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
