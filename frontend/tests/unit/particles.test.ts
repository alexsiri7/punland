import {
  AnimationClip,
  BoxGeometry,
  Group,
  InstancedMesh,
  Matrix4,
  Mesh,
  MeshBasicMaterial,
  MeshToonMaterial,
  NumberKeyframeTrack,
  Object3D,
  PerspectiveCamera,
  PlaneGeometry,
  Raycaster,
  Vector3,
} from 'three';
import { describe, expect, it, vi } from 'vitest';
import type { ModelId } from '../../src/domain';
import type { SceneView } from '../../src/presentation/renderer';
import { palette } from '../../src/presentation/theme';
import type { Models } from '../../src/presentation/three3d/models';
import { ambientThemeForRoom, isPerformanceClip, type PerformanceClip, RoomParticles } from '../../src/presentation/three3d/particles';
import { Room } from '../../src/presentation/three3d/room';

function makeRoomScene(extraNodes: Object3D[] = []): Group {
  const scene = new Group();
  const camera = new PerspectiveCamera(30);
  camera.name = 'cam_main';
  camera.position.set(0, 2.5, 8);
  camera.lookAt(0, 1, 0);
  const floor = new Mesh(new PlaneGeometry(16, 12), new MeshToonMaterial({ color: 0x444444 }));
  floor.name = 'floor';
  floor.rotation.x = -Math.PI / 2;
  const poster = new Mesh(new BoxGeometry(0.6, 0.8, 0.1), new MeshToonMaterial({ color: 0x885533 }));
  poster.name = 'hit_poster';
  poster.position.set(0, 1.2, -1);
  scene.add(camera, floor, poster, ...extraNodes);
  return scene;
}

function makePerformerCharacter(): Group {
  const body = new Group();
  const torso = new Mesh(new BoxGeometry(0.4, 1.0, 0.3), new MeshToonMaterial({ color: 0xd88a4a }));
  torso.name = 'torso';
  torso.position.y = 0.5;
  const head = new Object3D();
  head.name = 'anchor_head';
  head.position.set(0, 1.2, 0);
  const hand = new Object3D();
  hand.name = 'anchor_hand_r';
  hand.position.set(0.2, 0.78, 0.2);
  body.add(torso, head, hand);
  const clips = ['idle', 'walk', 'strum', 'sing', 'drum', 'keys'];
  body.animations = clips.map(
    (name) => new AnimationClip(name, 1, [new NumberKeyframeTrack('torso.position[y]', [0, 0.5, 1], [0.5, 0.54, 0.5])]),
  );
  return body;
}

async function buildRoom(roomId: string, extraNodes: Object3D[] = []): Promise<Room> {
  const fakeModels = {
    instance: async (id: ModelId) => {
      if (id.startsWith('scene/')) return makeRoomScene(extraNodes);
      if (id.startsWith('character/')) return makePerformerCharacter();
      return null;
    },
  } as unknown as Models;

  return Room.build(
    {
      room: roomId,
      model: `scene/${roomId}` as ModelId,
      units: 'metres',
      entities: [
        { hotspot: 'poster', node: 'poster', visible: true },
        { hotspot: 'drummer', model: 'character/drummer' as ModelId, at: { x: 1.2, y: -1.5 }, visible: true },
      ],
      player: { model: 'character/protagonist' as ModelId, at: { x: -0.5, y: -1.5 }, visible: true },
    } as SceneView,
    fakeModels,
  );
}

/** Verifies every mesh in a particle group is non-raycastable, shadow-free, and has finite transforms. */
function assertParticleGroupClean(group: Group): void {
  const raycaster = new Raycaster();
  const mat = new Matrix4();
  const pos = new Vector3();

  group.updateMatrixWorld(true);
  group.traverse((obj) => {
    if (!(obj instanceof Mesh)) return;
    expect(obj.castShadow).toBe(false);
    expect(obj.receiveShadow).toBe(false);

    // Cast a ray directly at the mesh or its first instance — must NEVER hit.
    if (obj instanceof InstancedMesh) {
      for (let i = 0; i < obj.count; i++) {
        obj.getMatrixAt(i, mat);
        for (const el of mat.elements) expect(Number.isFinite(el)).toBe(true);
      }
      obj.getMatrixAt(0, mat);
      pos.setFromMatrixPosition(mat);
    } else {
      expect(Number.isFinite(obj.position.x)).toBe(true);
      expect(Number.isFinite(obj.position.y)).toBe(true);
      expect(Number.isFinite(obj.position.z)).toBe(true);
      pos.copy(obj.position);
    }
    raycaster.set(new Vector3(pos.x, pos.y, pos.z + 2), new Vector3(0, 0, -1));
    expect(raycaster.intersectObject(obj, true)).toEqual([]);
  });
}

describe('ambient room particles & stage performance musical notes', () => {
  it.each([
    ['feed', 'online', ['online_hearts', 'online_diamonds', 'online_dots']],
    ['timeline', 'online', ['online_hearts', 'online_diamonds', 'online_dots']],
    ['inbox', 'online', ['online_hearts', 'online_diamonds', 'online_dots']],
    ['photo-booth', 'online', ['online_hearts', 'online_diamonds', 'online_dots']],
    ['trending', 'online', ['online_hearts', 'online_diamonds', 'online_dots']],
    ['holding-pen', 'holding-pen', ['holding_pen_dust', 'holding_pen_haze_l', 'holding_pen_haze_r']],
    ['kitchen', 'kitchen', ['kitchen_steam']],
    ['dream', 'dream', ['dream_starlight']],
  ] as const)('creates themed non-raycastable particles for %s and animates smoothly without NaN', async (roomId, theme, expectedMeshes) => {
    expect(ambientThemeForRoom(roomId)).toBe(theme);
    const room = await buildRoom(roomId);
    const ps = room.particleSystem;
    expect(ps.theme).toBe(theme);
    expect(ps.ambientCount).toBeGreaterThan(0);

    for (const meshName of expectedMeshes) {
      expect(ps.group.getObjectByName(meshName)).toBeDefined();
    }

    // Snapshot first instance matrix before animating, then advance across several frames.
    const firstInstanced = ps.group.children.find((c): c is InstancedMesh => c instanceof InstancedMesh)!;
    const before = new Matrix4();
    firstInstanced.getMatrixAt(0, before);

    for (let i = 0; i < 30; i++) room.animate(33);
    assertParticleGroupClean(ps.group);

    const after = new Matrix4();
    firstInstanced.getMatrixAt(0, after);
    expect(after.equals(before)).toBe(false);

    // Hotspot picking still works right through the particle field.
    const posterPos = new Vector3(0, 1.2, -1).project(room.view);
    const picked = room.hotspotAt({ x: ((posterPos.x + 1) / 2) * 1280, y: ((1 - posterPos.y) / 2) * 640 });
    expect(picked).toBe('poster');

    room.dispose();
  });

  it('adds zero ambient meshes for rooms without an ambient theme', async () => {
    const room = await buildRoom('opening');
    expect(room.particleSystem.theme).toBeNull();
    expect(room.particleSystem.ambientCount).toBe(0);
    expect(room.particleSystem.group.children).toHaveLength(0);
    // Safe on invalid or edge-case dt values.
    room.animate(0);
    room.animate(-20);
    room.animate(Number.NaN);
    expect(room.particleSystem.activeNoteCount).toBe(0);
    room.dispose();
  });

  it('anchors kitchen steam puffs directly over the scene stove and sink nodes', async () => {
    const stove = new Mesh(new BoxGeometry(1.4, 1.6, 0.7), new MeshToonMaterial({ color: 0x333333 }));
    stove.name = 'stove';
    stove.position.set(-1.5, 0.8, -2.5);
    const sink = new Mesh(new BoxGeometry(1.0, 1.0, 0.6), new MeshToonMaterial({ color: 0x666666 }));
    sink.name = 'sink';
    sink.position.set(2.4, 0.8, -2.5);

    const room = await buildRoom('kitchen', [stove, sink]);
    const steam = room.particleSystem.group.getObjectByName('kitchen_steam') as InstancedMesh;
    expect(steam).toBeInstanceOf(InstancedMesh);

    const mat = new Matrix4();
    const pos = new Vector3();
    let nearStove = 0;
    let nearSink = 0;
    for (let i = 0; i < steam.count; i++) {
      steam.getMatrixAt(i, mat);
      pos.setFromMatrixPosition(mat);
      if (Math.abs(pos.x - -1.5) < 1.0) nearStove++;
      if (Math.abs(pos.x - 2.4) < 1.0) nearSink++;
    }
    expect(nearStove).toBeGreaterThan(5);
    expect(nearSink).toBeGreaterThan(3);
    room.dispose();
  });

  it.each(['strum', 'sing', 'drum', 'keys'] as PerformanceClip[])(
    'emits rising, fading musical notes for %s that expire cleanly once stopped',
    async (clip) => {
      expect(isPerformanceClip(clip)).toBe(true);
      const room = await buildRoom('holding-pen');
      const ps = room.particleSystem;
      expect(ps.activeNoteCount).toBe(0);

      room.play('player', clip);
      room.animate(150);
      expect(ps.activeNoteCount).toBeGreaterThanOrEqual(1);

      const noteMeshes = () =>
        ps.group.children.filter((c): c is Mesh => c instanceof Mesh && c.name.startsWith('musical_note_') && c.visible);
      const firstNote = noteMeshes()[0]!;
      expect(firstNote).toBeDefined();
      expect(firstNote.material).toBeInstanceOf(MeshBasicMaterial);
      const matHex = `#${(firstNote.material as MeshBasicMaterial).color.getHexString().toUpperCase()}`;
      expect([palette.signGold, palette.windowGlow]).toContain(matHex);

      const startY = firstNote.position.y;
      room.animate(250);
      expect(firstNote.position.y).toBeGreaterThan(startY);
      assertParticleGroupClean(ps.group);

      // Stop performing and let all in-flight notes rise, fade out, and expire cleanly.
      room.play('player', 'idle');
      for (let i = 0; i < 40; i++) room.animate(100);
      expect(ps.activeNoteCount).toBe(0);
      expect(noteMeshes()).toHaveLength(0);
      room.dispose();
    },
  );

  it('supports synchronized multi-member band performances and skips hidden actors', async () => {
    const room = await buildRoom('holding-pen');
    room.play('player', 'strum');
    room.play('drummer', 'drum');
    for (let i = 0; i < 12; i++) room.animate(100);
    expect(room.particleSystem.activeNoteCount).toBeGreaterThanOrEqual(4);

    // Hiding both performers stops new spawns; existing notes expire cleanly.
    room.setVisible('player', false);
    room.setVisible('drummer', false);
    for (let i = 0; i < 30; i++) room.animate(100);
    expect(room.particleSystem.activeNoteCount).toBe(0);
    room.dispose();
  });

  it('disposes all owned geometries and materials cleanly on teardown', () => {
    const particles = new RoomParticles('feed');
    // Trigger note pool creation too so both ambient and note resources are exercised.
    particles.update(200, [{ id: 'player', clip: 'strum', origin: new Vector3(0, 1.2, 0) }]);
    expect(particles.ambientCount).toBeGreaterThan(0);
    expect(particles.activeNoteCount).toBeGreaterThan(0);

    const geometries = new Set<object>();
    const materials = new Set<object>();
    const geoSpies: ReturnType<typeof vi.spyOn>[] = [];
    const matSpies: ReturnType<typeof vi.spyOn>[] = [];

    particles.group.traverse((obj) => {
      if (!(obj instanceof Mesh)) return;
      if (!geometries.has(obj.geometry)) {
        geometries.add(obj.geometry);
        geoSpies.push(vi.spyOn(obj.geometry, 'dispose'));
      }
      for (const m of [obj.material].flat()) {
        if (!materials.has(m)) {
          materials.add(m);
          matSpies.push(vi.spyOn(m, 'dispose'));
        }
      }
    });

    expect(geoSpies.length).toBeGreaterThan(0);
    expect(matSpies.length).toBeGreaterThan(0);

    particles.dispose();
    expect(particles.disposed).toBe(true);
    expect(particles.group.children).toHaveLength(0);
    for (const spy of geoSpies) expect(spy).toHaveBeenCalledTimes(1);
    for (const spy of matSpies) expect(spy).toHaveBeenCalledTimes(1);

    // Idempotent second dispose & safe no-op update after dispose.
    particles.dispose();
    particles.update(200, [{ id: 'player', clip: 'sing', origin: new Vector3(0, 1.2, 0) }]);
    expect(particles.activeNoteCount).toBe(0);
  });
});
