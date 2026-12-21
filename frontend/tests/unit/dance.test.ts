import { AnimationMixer, type Object3D, Vector3 } from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { describe, expect, it } from 'vitest';
import { Actor } from '../../src/presentation/three3d/actor';
import { DANCE_S, DANCES, danceClip } from '../../src/presentation/three3d/dance';
import { modelFiles } from './support/files';

// Scenes spec, "Leaning and playing in place": any biped dances (schema 1.100) without a clip of its own.

async function model(id: string): Promise<Object3D> {
  const gltf = await new GLTFLoader().parseAsync(modelFiles[`models/characters/${id}.glb`]!.slice().buffer, '');
  gltf.scene.animations = gltf.animations;
  return gltf.scene;
}
const at = (object: Object3D, bone: string) => object.getObjectByName(bone)!.getWorldPosition(new Vector3());

describe('dancing', () => {
  // A cat, two crows (whose legs have a joint more) and a sheep.
  it.each(['protagonist', 'edgar-caw', 'sheryl-caw', 'baa-no'])('%s does every dance, its feet kept to the floor and the loop closed', async (id) => {
    const object = await model(id);
    const mixer = new AnimationMixer(object);
    mixer.clipAction(object.animations.find((c) => c.name === 'idle')!).play();
    mixer.update(0);
    object.updateMatrixWorld(true);
    const floor = at(object, 'foot_l').y;
    const height = at(object, 'hips').y;
    mixer.stopAllAction();
    for (const name of DANCES) {
      const clip = danceClip(object, name)!;
      expect(clip.name).toBe(name);
      expect(clip.duration).toBe(DANCE_S);
      for (const track of clip.tracks) {
        const size = track.getValueSize();
        const values = [...track.values];
        expect(values.every(Number.isFinite), track.name).toBe(true);
        const [first, last] = [values.slice(0, size), values.slice(-size)];
        // A turn and its negative are the same turn.
        const same = size === 4 ? Math.abs(first.reduce((sum, v, i) => sum + v * last[i]!, 0)) : 1 - Math.hypot(...first.map((v, i) => v - last[i]!));
        expect(same, track.name).toBeCloseTo(1, 4);
      }
      const action = mixer.clipAction(clip).play();
      const hands: number[] = [];
      for (let i = 0; i < 16; i++) {
        action.time = (i / 16) * DANCE_S;
        mixer.update(0);
        object.updateMatrixWorld(true);
        const lowest = Math.min(at(object, 'foot_l').y, at(object, 'foot_r').y);
        expect(Math.abs(lowest - floor), `${name} ${i}`).toBeLessThan(0.05 * height);
        hands.push(at(object, 'hand_r').y);
      }
      expect(Math.max(...hands) - Math.min(...hands), name).toBeGreaterThan(name === 'twist' ? 0.03 : 0.15 * height);
      action.stop();
    }
  });

  it('keeps everyone on one beat, whenever each started', async () => {
    const early = new Actor(await model('edgar-caw'), 'disco');
    const late = new Actor(await model('edgar-caw'), undefined, 0.7);
    for (const actor of [early, late]) actor.update(1.3);
    late.play('disco');
    for (const actor of [early, late]) actor.update(0.9);
    // Past the cross-fade, both hands are at the same height.
    for (const actor of [early, late]) actor.object.updateMatrixWorld(true);
    expect(late.clip).toBe('disco');
    expect(at(late.object, 'hand_r').y).toBeCloseTo(at(early.object, 'hand_r').y, 2);
  });
});
