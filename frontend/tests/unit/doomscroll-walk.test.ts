import { AnimationClip, BoxGeometry, Group, Mesh, MeshToonMaterial, NumberKeyframeTrack, Object3D, PerspectiveCamera, PlaneGeometry } from 'three';
import { describe, expect, it } from 'vitest';
import type { ModelId } from '../../src/domain';
import type { AnimationName, SceneView } from '../../src/presentation/renderer';
import type { Models } from '../../src/presentation/three3d/models';
import { Room } from '../../src/presentation/three3d/room';

function corridor(): Group {
  const scene = new Group();
  const camera = new PerspectiveCamera(30);
  camera.name = 'cam_main';
  camera.position.set(0, 2.5, 8);
  camera.lookAt(0, 1, 0);
  const floor = new Mesh(new PlaneGeometry(16, 12), new MeshToonMaterial());
  floor.name = 'floor';
  floor.rotation.x = -Math.PI / 2;
  const chevrons = new Mesh(new BoxGeometry(6, 0.01, 0.5), new MeshToonMaterial());
  chevrons.name = 'belt_chevrons';
  const thread = new Mesh(new BoxGeometry(0.5, 1, 0.3), new MeshToonMaterial());
  thread.name = 'hit_thread';
  thread.position.set(1.2, 0.5, -1.2);
  scene.add(camera, floor, chevrons, thread);
  return scene;
}

function cat(): Group {
  const body = new Group();
  const torso = new Mesh(new BoxGeometry(0.4, 1, 0.3), new MeshToonMaterial());
  torso.name = 'torso';
  const head = new Object3D();
  head.name = 'head';
  head.position.y = 1.2;
  body.add(torso, head);
  body.animations = ['idle', 'walk', 'run', 'look', 'talk'].map(
    (name) => new AnimationClip(name, 1, [new NumberKeyframeTrack('torso.position[y]', [0, 1], [0.5, 0.5])]),
  );
  return body;
}

const build = () =>
  Room.build(
    {
      room: 'timeline',
      model: 'scene/timeline' as ModelId,
      units: 'metres',
      entities: [{ hotspot: 'thread', node: 'thread', visible: true }],
      player: { model: 'character/protagonist' as ModelId, at: { x: 0.8, y: -0.5 }, visible: true },
    } as SceneView,
    { instance: async (id: ModelId) => (id.startsWith('scene/') ? corridor() : cat()) } as unknown as Models,
  );

const run = (room: Room, frames: number) => {
  for (let i = 0; i < frames; i++) room.animate(16);
};
const clipOf = (room: Room) => room.drawn().clips.player?.split('+')[0];

// Annie report cmy4w8y4e000101qtekkewl7u: "when reading, paws stops walking, it should continue walking".
describe('Paws on the Doomscroll belt', () => {
  it('walks on against the belt while he looks at a station and talks about it, his head turned to it', async () => {
    const room = await build();
    run(room, 60);
    room.setDoomWatch('thread');
    room.face('player', 'thread');
    for (const clip of ['look', 'talk', 'idle'] as AnimationName[]) {
      room.play('player', clip);
      expect(clipOf(room)).toBe('walk');
      run(room, 10);
      expect(clipOf(room)).toBe('walk');
      expect(room.motion('player')!.yaw).toBeCloseTo(Math.PI / 2, 2);
    }
    expect(room.playerGaze.yaw).toBeGreaterThan(0.1);
    room.setDoomWatch(null);
    run(room, 120);
    expect(room.playerGaze.yaw).toBe(0);
  });

  it('runs on while reading once the belt is fast', async () => {
    const room = await build();
    room.setDoomSpeed(1.6);
    room.play('player', 'talk');
    run(room, 10);
    expect(clipOf(room)).toBe('run');
  });
});
