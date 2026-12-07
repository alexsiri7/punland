import { BoxGeometry, Group, Mesh, Object3D, PerspectiveCamera, PlaneGeometry } from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { describe, expect, it } from 'vitest';
import type { ModelId } from '../../src/domain';
import type { SceneView } from '../../src/presentation/renderer';
import type { Models } from '../../src/presentation/three3d/models';
import { Room } from '../../src/presentation/three3d/room';
import { modelFiles } from './support/files';

// Scenes spec, "Gestures and performances" (#498): a character told to perform keeps at its loop
// wherever it would stand idle or talk, until told to stop or moved; a gesture plays once over
// what it plays; the #game mirror reads both from what is drawn, and the notes rise from a performer.

function sceneModel(): Group {
  const scene = new Group();
  const camera = new PerspectiveCamera(30);
  camera.name = 'cam_main';
  camera.position.set(0, 1.5, 8);
  camera.lookAt(0, 0.8, 0);
  const floor = new Mesh(new PlaneGeometry(20, 20));
  floor.name = 'floor';
  floor.rotation.x = -Math.PI / 2;
  scene.add(camera, floor);
  return scene;
}

function box(): Group {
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

async function stage(): Promise<Room> {
  const gltf = await new GLTFLoader().parseAsync(modelFiles['models/characters/rival.glb']!.slice().buffer, '');
  gltf.scene.animations = gltf.animations;
  return Room.build(
    {
      room: 'holding-pen',
      model: 'scene/stage',
      units: 'metres',
      entities: [{ hotspot: 'rival', model: 'character/rival', at: { x: -1, y: 0 }, visible: true }],
      player: { model: 'character/protagonist', at: { x: 1, y: 0 }, visible: true },
    } as unknown as SceneView,
    fakeModels({ 'scene/stage': sceneModel, 'character/protagonist': box, 'character/rival': () => gltf.scene }),
  );
}

describe('the 3D renderer, performing and gesturing', () => {
  it('performs where it would stand idle or talk, with notes rising, until told to stop', async () => {
    const r = await stage();
    r.animate(100);
    expect(r.drawn().clips.rival).toBe('idle');
    r.perform('rival', 'strum');
    // Strumming is all arms: over a standing idle (#496).
    expect(r.drawn().clips.rival).toBe('idle+strum');
    r.play('rival', 'talk');
    expect(r.drawn().clips.rival).toBe('idle+strum');
    r.play('rival', 'idle');
    for (let i = 0; i < 20; i++) r.animate(100);
    expect(r.drawn().clips.rival).toBe('idle+strum');
    expect(r.drawn().notes).toBeGreaterThan(0);
    r.perform('rival', null);
    expect(r.drawn().clips.rival).toBe('idle');
    r.perform('rival', 'sing');
    expect(r.drawn().clips.rival).toBe('sing');
  });

  it('stops performing when a move sends it somewhere', async () => {
    const r = await stage();
    r.perform('rival', 'sing');
    r.moveEntity('rival', { x: -1, y: 0 }, { x: -2, y: 0 }, 500);
    for (let i = 0; i < 10; i++) r.animate(100);
    expect(r.drawn().clips.rival).toBe('idle');
  });

  it('gestures once with the upper body over what it plays, and a model without the clip does nothing', async () => {
    const r = await stage();
    r.gesture('rival', 'look');
    expect(r.drawn().clips.rival).toBe('idle+look');
    for (let i = 0; i < 40; i++) r.animate(100);
    expect(r.drawn().clips.rival).toBe('idle');
    r.gesture('rival', 'clap');
    r.gesture('player', 'look');
    expect(r.drawn().clips.player ?? null).toBeNull();
  });
});
