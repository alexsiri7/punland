import { AnimationMixer, type Object3D, PropertyBinding, Vector3 } from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { describe, expect, it } from 'vitest';
import { Actor, upperBones } from '../../src/presentation/three3d/actor';
import { TALK_CLIPS, TALK_DURATIONS, talkClip } from '../../src/presentation/three3d/talk';
import { modelFiles } from './support/files';

async function model(id: string): Promise<Object3D> {
  const gltf = await new GLTFLoader().parseAsync(modelFiles[`models/characters/${id}.glb`]!.slice().buffer, '');
  gltf.scene.animations = gltf.animations;
  return gltf.scene;
}

const at = (object: Object3D, bone: string) => object.getObjectByName(bone)!.getWorldPosition(new Vector3());

describe('procedural personality talk clips', () => {
  it.each(['protagonist', 'bartender', 'cop', 'mayor', 'sheryl-caw'])('%s builds closed upper-body loops for every talk style', async (id) => {
    const object = await model(id);
    const upper = upperBones(object)!;
    const ranges: Record<string, number> = {};

    for (const name of TALK_CLIPS) {
      const clip = talkClip(object, name)!;
      expect(clip).not.toBeNull();
      expect(clip.name).toBe(name);
      expect(clip.duration).toBe(TALK_DURATIONS[name]);
      for (const track of clip.tracks) {
        // Upper-body only: never moves hips or legs, so standing feet stay planted and seated talks layer over `sit`.
        const bone = PropertyBinding.parseTrackName(track.name).nodeName;
        expect(upper.has(bone), `${name}:${bone}`).toBe(true);
        const values = [...track.values];
        expect(values.every(Number.isFinite), track.name).toBe(true);
        const first = values.slice(0, 4);
        const last = values.slice(-4);
        const dot = Math.abs(first.reduce((sum, v, i) => sum + v * last[i]!, 0));
        expect(dot, track.name).toBeCloseTo(1, 4);
      }

      const mixer = new AnimationMixer(object);
      const action = mixer.clipAction(clip).play();
      const handYs: number[] = [];
      for (let i = 0; i < 16; i++) {
        action.time = (i / 16) * clip.duration;
        mixer.update(0);
        object.updateMatrixWorld(true);
        handYs.push(at(object, 'hand_r').y);
      }
      ranges[name] = Math.max(...handYs) - Math.min(...handYs);
      action.stop();
      mixer.uncacheRoot(object);
    }

    // Theatrical `talk_grand` has noticeably broader hand movement than restrained `talk_deadpan`.
    expect(ranges['talk_grand']!).toBeGreaterThan(ranges['talk_deadpan']! * 1.5);
  });

  it('plays personality talk clips seated over sit without lifting hips', async () => {
    const sitting = await model('edgar-caw');
    const talking = await model('edgar-caw');
    const still = new Actor(sitting, 'sit');
    const actor = new Actor(talking, 'sit');
    actor.play('talk_deadpan');
    expect(actor.clip).toBe('sit');
    expect(actor.upper).toBe('talk_deadpan');
    for (let i = 0; i < 20; i++) {
      still.update(1 / 30);
      actor.update(1 / 30);
      sitting.updateMatrixWorld(true);
      talking.updateMatrixWorld(true);
      expect(at(talking, 'hips').y).toBeCloseTo(at(sitting, 'hips').y, 4);
    }
  });
});
